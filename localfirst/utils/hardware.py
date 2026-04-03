"""Hardware detection utilities for LocalFirst AI."""

import platform
import psutil
import subprocess
import sys
from typing import Dict, Any, List, Optional
from pathlib import Path

def get_system_info() -> Dict[str, Any]:
    """Get comprehensive system information."""
    info = {
        "platform": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "architecture": platform.architecture()[0],
            "processor": platform.processor(),
            "machine": platform.machine(),
        },
        "cpu": {
            "cores": psutil.cpu_count(logical=False),
            "logical_cores": psutil.cpu_count(logical=True),
            "frequency": psutil.cpu_freq()._asdict() if psutil.cpu_freq() else None,
        },
        "memory": {
            "total": psutil.virtual_memory().total,
            "available": psutil.virtual_memory().available,
            "used": psutil.virtual_memory().used,
            "percentage": psutil.virtual_memory().percent,
        },
        "disk": [],
        "gpu": [],
        "amd_npu": False,
    }
    
    # Disk information
    for partition in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            info["disk"].append({
                "device": partition.device,
                "mountpoint": partition.mountpoint,
                "filesystem": partition.fstype,
                "total": usage.total,
                "used": usage.used,
                "free": usage.free,
            })
        except PermissionError:
            # Skip inaccessible partitions
            continue
    
    # GPU detection
    info["gpu"] = detect_gpus()
    
    # AMD NPU detection
    info["amd_npu"] = detect_amd_npu()
    
    return info

def detect_gpus() -> List[Dict[str, Any]]:
    """Detect available GPUs."""
    gpus = []
    
    # Try nvidia-smi for NVIDIA GPUs
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            for line in result.stdout.strip().split('\n'):
                if line.strip():
                    parts = [p.strip() for p in line.split(',')]
                    if len(parts) >= 3:
                        gpus.append({
                            "type": "NVIDIA",
                            "name": parts[0],
                            "memory_mb": int(parts[1]),
                            "driver": parts[2],
                        })
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    
    # Try rocm-smi for AMD GPUs
    try:
        result = subprocess.run(
            ["rocm-smi", "--showproductname", "--showmeminfo", "vram"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            # Parse AMD GPU info (simplified)
            gpus.append({
                "type": "AMD",
                "name": "AMD GPU (detected via rocm-smi)",
                "memory_mb": "Unknown",
                "driver": "ROCm",
            })
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    
    # Try Intel GPU detection
    try:
        if platform.system() == "Linux":
            # Check for Intel GPU via /sys
            intel_gpu_path = Path("/sys/class/drm")
            if intel_gpu_path.exists():
                for card in intel_gpu_path.glob("card*"):
                    uevent_path = card / "device" / "uevent"
                    if uevent_path.exists():
                        with open(uevent_path) as f:
                            content = f.read()
                            if "PCI_ID=8086:" in content:  # Intel vendor ID
                                gpus.append({
                                    "type": "Intel",
                                    "name": "Intel GPU",
                                    "memory_mb": "Unknown",
                                    "driver": "i915",
                                })
                                break
    except Exception:
        pass
    
    # macOS Metal detection
    if platform.system() == "Darwin":
        try:
            result = subprocess.run(
                ["system_profiler", "SPDisplaysDataType"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                if "AMD" in result.stdout or "Radeon" in result.stdout:
                    gpus.append({
                        "type": "AMD",
                        "name": "AMD GPU (macOS)",
                        "memory_mb": "Unknown",
                        "driver": "Metal",
                    })
                elif "Intel" in result.stdout:
                    gpus.append({
                        "type": "Intel",
                        "name": "Intel GPU (macOS)",
                        "memory_mb": "Unknown",
                        "driver": "Metal",
                    })
                elif "Apple" in result.stdout:
                    gpus.append({
                        "type": "Apple",
                        "name": "Apple Silicon GPU",
                        "memory_mb": "Shared",
                        "driver": "Metal",
                    })
        except (subprocess.SubprocessError, FileNotFoundError):
            pass
    
    return gpus

def detect_amd_npu() -> bool:
    """Detect if AMD NPU (Ryzen AI) is available."""
    try:
        # Check for AMD NPU via various methods
        if platform.system() == "Windows":
            # Windows: Check device manager or AMD software
            result = subprocess.run(
                ["wmic", "path", "win32_pnpentity", "where", "name like '%NPU%'", "get", "name"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return "NPU" in result.stdout and result.returncode == 0
        
        elif platform.system() == "Linux":
            # Linux: Check for AMD NPU driver or devices
            npu_paths = [
                "/dev/accel/accel0",  # AMD NPU device
                "/sys/class/accel",   # Acceleration devices
            ]
            for path in npu_paths:
                if Path(path).exists():
                    return True
            
            # Check lspci for AMD NPU
            result = subprocess.run(
                ["lspci", "-d", "1002:"],  # AMD vendor ID
                capture_output=True,
                text=True,
                timeout=10,
            )
            if result.returncode == 0:
                # Look for NPU-related keywords
                npu_keywords = ["NPU", "AI", "Neural", "Machine Learning"]
                for keyword in npu_keywords:
                    if keyword.lower() in result.stdout.lower():
                        return True
        
        return False
    except (subprocess.SubprocessError, FileNotFoundError):
        return False

def get_optimal_model_config() -> Dict[str, Any]:
    """Determine optimal model configuration based on hardware."""
    system_info = get_system_info()
    config = {
        "recommended_model": "gemma-4-e2b",  # Conservative default
        "max_context": 2048,
        "batch_size": 1,
        "use_gpu": False,
        "use_npu": False,
        "memory_map": True,
    }
    
    # Check memory
    total_memory_gb = system_info["memory"]["total"] / (1024**3)
    available_memory_gb = system_info["memory"]["available"] / (1024**3)
    
    # Adjust model based on available memory
    if available_memory_gb >= 32:
        config["recommended_model"] = "gemma-4-31b"
        config["max_context"] = 8192
    elif available_memory_gb >= 16:
        config["recommended_model"] = "gemma-4-e4b"
        config["max_context"] = 4096
    elif available_memory_gb >= 8:
        config["recommended_model"] = "gemma-4-e2b"
        config["max_context"] = 2048
    else:
        config["recommended_model"] = "gemma-4-e2b"
        config["max_context"] = 1024
    
    # Check for GPU acceleration
    if system_info["gpu"]:
        config["use_gpu"] = True
        gpu = system_info["gpu"][0]
        if gpu["type"] == "NVIDIA" and isinstance(gpu["memory_mb"], int):
            if gpu["memory_mb"] >= 24000:  # 24GB+ VRAM
                config["recommended_model"] = "gemma-4-31b"
            elif gpu["memory_mb"] >= 12000:  # 12GB+ VRAM
                config["recommended_model"] = "gemma-4-e4b"
    
    # Check for AMD NPU
    if system_info["amd_npu"]:
        config["use_npu"] = True
        # NPU is good for efficient inference
        if config["recommended_model"] == "gemma-4-e2b":
            config["recommended_model"] = "gemma-4-e4b"
    
    return config

def format_bytes(bytes_value: int) -> str:
    """Format bytes as human-readable string."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.1f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.1f} PB"

def get_hardware_summary() -> str:
    """Get a formatted hardware summary."""
    info = get_system_info()
    config = get_optimal_model_config()
    
    summary = []
    summary.append(f"System: {info['platform']['system']} {info['platform']['release']}")
    summary.append(f"CPU: {info['cpu']['cores']} cores ({info['cpu']['logical_cores']} logical)")
    summary.append(f"Memory: {format_bytes(info['memory']['available'])} available / {format_bytes(info['memory']['total'])} total")
    
    if info["gpu"]:
        for gpu in info["gpu"]:
            memory_str = f" ({gpu['memory_mb']} MB)" if isinstance(gpu['memory_mb'], int) else ""
            summary.append(f"GPU: {gpu['name']}{memory_str}")
    else:
        summary.append("GPU: None detected")
    
    if info["amd_npu"]:
        summary.append("NPU: AMD NPU detected")
    else:
        summary.append("NPU: None detected")
    
    summary.append(f"Recommended Model: {config['recommended_model']}")
    summary.append(f"Max Context: {config['max_context']} tokens")
    
    return "\n".join(summary)