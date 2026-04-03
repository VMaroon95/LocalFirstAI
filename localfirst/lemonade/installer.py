"""Lemonade installer and setup utilities."""

import asyncio
import platform
import subprocess
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, Callable
from enum import Enum
import tempfile
import zipfile
import tarfile
import httpx

from ..config import get_config, get_app_dir
from ..utils.logger import get_logger, log_lemonade_event, log_success, log_error, log_warning
from ..utils.hardware import get_system_info

logger = get_logger(__name__)

class InstallationStatus(Enum):
    """Installation status enumeration."""
    NOT_INSTALLED = "not_installed"
    INSTALLING = "installing"
    INSTALLED = "installed"
    RUNNING = "running"
    ERROR = "error"

class LemonadeInstaller:
    """Handles Lemonade installation and management."""
    
    def __init__(self):
        """Initialize the installer."""
        self.config = get_config()
        self.install_dir = get_app_dir() / "lemonade"
        self.binary_name = "lemonade-server" + (".exe" if platform.system() == "Windows" else "")
        self.binary_path = self.install_dir / self.binary_name
        
        # Download URLs (these would be actual URLs in production)
        self.download_urls = {
            "Windows": {
                "x86_64": "https://github.com/AMD-Lemonade/lemonade-server/releases/latest/download/lemonade-server-windows-x64.zip",
            },
            "Linux": {
                "x86_64": "https://github.com/AMD-Lemonade/lemonade-server/releases/latest/download/lemonade-server-linux-x64.tar.gz",
                "aarch64": "https://github.com/AMD-Lemonade/lemonade-server/releases/latest/download/lemonade-server-linux-arm64.tar.gz",
            },
            "Darwin": {
                "x86_64": "https://github.com/AMD-Lemonade/lemonade-server/releases/latest/download/lemonade-server-macos-x64.tar.gz",
                "arm64": "https://github.com/AMD-Lemonade/lemonade-server/releases/latest/download/lemonade-server-macos-arm64.tar.gz",
            },
        }
    
    def get_status(self) -> InstallationStatus:
        """Get the current installation status."""
        if not self.binary_path.exists():
            return InstallationStatus.NOT_INSTALLED
        
        if self.is_running():
            return InstallationStatus.RUNNING
        
        return InstallationStatus.INSTALLED
    
    def is_installed(self) -> bool:
        """Check if Lemonade is installed."""
        return self.binary_path.exists() and self.binary_path.is_file()
    
    def is_running(self) -> bool:
        """Check if Lemonade server is currently running."""
        try:
            # Try to connect to the server
            import socket
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(2)
            result = sock.connect_ex((self.config.lemonade_host, self.config.lemonade_port))
            sock.close()
            return result == 0
        except Exception:
            return False
    
    async def detect_existing_installation(self) -> Optional[Path]:
        """Detect existing Lemonade installation on the system."""
        # Common installation paths
        search_paths = []
        
        if platform.system() == "Windows":
            search_paths = [
                Path.home() / "AppData" / "Local" / "AMD" / "Lemonade",
                Path("C:") / "Program Files" / "AMD" / "Lemonade",
                Path("C:") / "Program Files (x86)" / "AMD" / "Lemonade",
            ]
        elif platform.system() == "Linux":
            search_paths = [
                Path("/usr/local/bin"),
                Path("/usr/bin"),
                Path.home() / ".local" / "bin",
                Path("/opt/amd/lemonade"),
            ]
        elif platform.system() == "Darwin":  # macOS
            search_paths = [
                Path("/Applications/AMD Lemonade.app/Contents/MacOS"),
                Path("/usr/local/bin"),
                Path.home() / "Applications" / "AMD Lemonade.app" / "Contents" / "MacOS",
                Path("/opt/amd/lemonade"),
            ]
        
        # Check each path
        for search_path in search_paths:
            if search_path.exists():
                lemonade_binary = search_path / self.binary_name
                if lemonade_binary.exists() and lemonade_binary.is_file():
                    try:
                        # Verify it's actually Lemonade by running --version
                        result = subprocess.run(
                            [str(lemonade_binary), "--version"],
                            capture_output=True,
                            text=True,
                            timeout=10,
                        )
                        if result.returncode == 0 and "lemonade" in result.stdout.lower():
                            log_success(f"Found existing Lemonade installation at {lemonade_binary}")
                            return lemonade_binary
                    except Exception:
                        continue
        
        # Also check PATH
        lemonade_in_path = shutil.which(self.binary_name)
        if lemonade_in_path:
            log_success(f"Found Lemonade in PATH at {lemonade_in_path}")
            return Path(lemonade_in_path)
        
        return None
    
    def get_download_url(self) -> Optional[str]:
        """Get the appropriate download URL for the current platform."""
        system = platform.system()
        machine = platform.machine().lower()
        
        # Normalize architecture names
        if machine in ["x86_64", "amd64"]:
            machine = "x86_64"
        elif machine in ["aarch64", "arm64"]:
            machine = "aarch64" if system == "Linux" else "arm64"
        
        system_urls = self.download_urls.get(system, {})
        return system_urls.get(machine)
    
    async def download_lemonade(self, progress_callback: Optional[Callable] = None) -> Path:
        """Download Lemonade binary."""
        download_url = self.get_download_url()
        if not download_url:
            raise ValueError(f"No download URL available for {platform.system()} {platform.machine()}")
        
        log_lemonade_event(f"Downloading Lemonade from {download_url}")
        
        # Create temporary download directory
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            
            # Determine file extension
            if download_url.endswith('.zip'):
                archive_path = temp_path / "lemonade.zip"
                extract_func = self._extract_zip
            else:
                archive_path = temp_path / "lemonade.tar.gz"
                extract_func = self._extract_tar
            
            # Download file
            async with httpx.AsyncClient(timeout=300) as client:
                async with client.stream("GET", download_url) as response:
                    response.raise_for_status()
                    
                    total_size = int(response.headers.get('content-length', 0))
                    downloaded = 0
                    
                    with open(archive_path, 'wb') as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            f.write(chunk)
                            downloaded += len(chunk)
                            
                            if progress_callback and total_size > 0:
                                progress = (downloaded / total_size) * 100
                                progress_callback(progress)
            
            # Extract archive
            log_lemonade_event("Extracting Lemonade binary")
            extracted_dir = temp_path / "extracted"
            extracted_dir.mkdir()
            
            extract_func(archive_path, extracted_dir)
            
            # Find the binary in the extracted files
            binary_file = self._find_binary_in_extracted(extracted_dir)
            if not binary_file:
                raise FileNotFoundError("Could not find Lemonade binary in downloaded archive")
            
            # Create installation directory
            self.install_dir.mkdir(parents=True, exist_ok=True)
            
            # Copy binary to installation directory
            shutil.copy2(binary_file, self.binary_path)
            self.binary_path.chmod(0o755)  # Make executable
            
            log_success(f"Lemonade installed to {self.binary_path}")
            return self.binary_path
    
    def _extract_zip(self, archive_path: Path, extract_dir: Path):
        """Extract a ZIP archive."""
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
    
    def _extract_tar(self, archive_path: Path, extract_dir: Path):
        """Extract a TAR archive."""
        with tarfile.open(archive_path, 'r:*') as tar_ref:
            tar_ref.extractall(extract_dir)
    
    def _find_binary_in_extracted(self, extract_dir: Path) -> Optional[Path]:
        """Find the Lemonade binary in extracted files."""
        # Look for the binary file
        for file_path in extract_dir.rglob(self.binary_name):
            if file_path.is_file():
                return file_path
        
        # If exact name not found, look for files containing "lemonade"
        for file_path in extract_dir.rglob("*lemonade*"):
            if file_path.is_file() and not file_path.name.endswith(('.txt', '.md', '.json')):
                return file_path
        
        return None
    
    async def install(self, force: bool = False, progress_callback: Optional[Callable] = None) -> bool:
        """Install Lemonade server."""
        try:
            if not force:
                # Check for existing installation
                existing = await self.detect_existing_installation()
                if existing:
                    # Create symlink or copy to our expected location
                    self.install_dir.mkdir(parents=True, exist_ok=True)
                    if existing != self.binary_path:
                        shutil.copy2(existing, self.binary_path)
                        self.binary_path.chmod(0o755)
                    return True
                
                # Check if already installed in our location
                if self.is_installed():
                    log_success("Lemonade is already installed")
                    return True
            
            # Download and install
            await self.download_lemonade(progress_callback)
            
            # Verify installation
            if not self.is_installed():
                log_error("Installation verification failed")
                return False
            
            log_success("Lemonade installation completed successfully")
            return True
        
        except Exception as e:
            log_error(f"Installation failed: {e}")
            logger.exception("Installation error")
            return False
    
    async def uninstall(self) -> bool:
        """Uninstall Lemonade server."""
        try:
            if self.is_running():
                log_warning("Stopping Lemonade server before uninstall")
                await self.stop()
            
            if self.install_dir.exists():
                shutil.rmtree(self.install_dir)
            
            log_success("Lemonade uninstalled successfully")
            return True
        
        except Exception as e:
            log_error(f"Uninstallation failed: {e}")
            logger.exception("Uninstallation error")
            return False
    
    async def start(self, background: bool = True) -> bool:
        """Start Lemonade server."""
        if not self.is_installed():
            log_error("Lemonade is not installed")
            return False
        
        if self.is_running():
            log_warning("Lemonade server is already running")
            return True
        
        try:
            # Get system info for optimal configuration
            system_info = get_system_info()
            
            # Build command line arguments
            cmd = [str(self.binary_path)]
            cmd.extend(["--host", self.config.lemonade_host])
            cmd.extend(["--port", str(self.config.lemonade_port)])
            
            # Add GPU/NPU configuration if available
            if system_info.get("gpu"):
                cmd.append("--gpu")
            
            if system_info.get("amd_npu"):
                cmd.append("--npu")
            
            log_lemonade_event(f"Starting Lemonade server: {' '.join(cmd)}")
            
            if background:
                # Start as background process
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                
                # Wait a moment for startup
                await asyncio.sleep(3)
                
                # Check if it started successfully
                if self.is_running():
                    log_success(f"Lemonade server started (PID: {process.pid})")
                    return True
                else:
                    log_error("Lemonade server failed to start")
                    return False
            else:
                # Start in foreground (for debugging)
                result = subprocess.run(cmd)
                return result.returncode == 0
        
        except Exception as e:
            log_error(f"Failed to start Lemonade server: {e}")
            logger.exception("Start error")
            return False
    
    async def stop(self) -> bool:
        """Stop Lemonade server."""
        if not self.is_running():
            log_warning("Lemonade server is not running")
            return True
        
        try:
            # Find and terminate the process
            import psutil
            
            for process in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = process.info.get('cmdline', [])
                    if any(self.binary_name in str(arg) for arg in cmdline):
                        log_lemonade_event(f"Stopping Lemonade server (PID: {process.pid})")
                        process.terminate()
                        
                        # Wait for graceful shutdown
                        try:
                            process.wait(timeout=10)
                        except psutil.TimeoutExpired:
                            log_warning("Force killing Lemonade server")
                            process.kill()
                        
                        log_success("Lemonade server stopped")
                        return True
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            
            log_warning("Could not find Lemonade server process")
            return False
        
        except Exception as e:
            log_error(f"Failed to stop Lemonade server: {e}")
            logger.exception("Stop error")
            return False
    
    async def restart(self) -> bool:
        """Restart Lemonade server."""
        log_lemonade_event("Restarting Lemonade server")
        await self.stop()
        await asyncio.sleep(2)  # Wait a moment between stop and start
        return await self.start()
    
    def get_info(self) -> Dict[str, Any]:
        """Get installation information."""
        return {
            "status": self.get_status().value,
            "installed": self.is_installed(),
            "running": self.is_running(),
            "binary_path": str(self.binary_path) if self.binary_path.exists() else None,
            "install_dir": str(self.install_dir),
            "config": {
                "host": self.config.lemonade_host,
                "port": self.config.lemonade_port,
            },
        }