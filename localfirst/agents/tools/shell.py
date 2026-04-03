"""Shell execution tool for LocalFirst AI agents."""

import asyncio
import os
import platform
from pathlib import Path
from typing import Dict, Any, List, Optional

from .base import Tool, ToolDefinition, ToolParameter, ToolResult

class ShellExecTool(Tool):
    """Tool for executing shell commands."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="shell_exec",
            description="Execute shell commands",
            parameters=[
                ToolParameter(
                    name="command",
                    type="string",
                    description="Shell command to execute",
                    required=True
                ),
                ToolParameter(
                    name="cwd",
                    type="string",
                    description="Working directory for the command (default: current)",
                    required=False
                ),
                ToolParameter(
                    name="timeout",
                    type="number",
                    description="Command timeout in seconds (default: 30)",
                    default=30
                ),
                ToolParameter(
                    name="capture_output",
                    type="boolean",
                    description="Capture stdout and stderr (default: true)",
                    default=True
                ),
                ToolParameter(
                    name="shell",
                    type="boolean",
                    description="Run command through shell (default: true)",
                    default=True
                ),
                ToolParameter(
                    name="env",
                    type="object",
                    description="Environment variables to set",
                    required=False
                )
            ]
        )
    
    async def execute(
        self,
        command: str,
        cwd: Optional[str] = None,
        timeout: float = 30,
        capture_output: bool = True,
        shell: bool = True,
        env: Optional[Dict[str, str]] = None
    ) -> ToolResult:
        """Execute shell command."""
        try:
            # Validate command for basic safety
            if await self._is_dangerous_command(command):
                return ToolResult(
                    success=False,
                    error=f"Potentially dangerous command blocked: {command}"
                )
            
            # Set up working directory
            work_dir = None
            if cwd:
                work_dir = Path(cwd).expanduser().resolve()
                if not work_dir.exists() or not work_dir.is_dir():
                    return ToolResult(
                        success=False,
                        error=f"Working directory does not exist: {work_dir}"
                    )
            
            # Set up environment
            process_env = os.environ.copy()
            if env:
                process_env.update(env)
            
            # Execute command
            if capture_output:
                process = await asyncio.create_subprocess_shell(
                    command,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=work_dir,
                    env=process_env,
                    shell=shell
                )
                
                try:
                    stdout, stderr = await asyncio.wait_for(
                        process.communicate(), 
                        timeout=timeout
                    )
                    
                    stdout_str = stdout.decode('utf-8', errors='replace') if stdout else ""
                    stderr_str = stderr.decode('utf-8', errors='replace') if stderr else ""
                    
                    return ToolResult(
                        success=process.returncode == 0,
                        data={
                            "stdout": stdout_str,
                            "stderr": stderr_str,
                            "return_code": process.returncode,
                            "command": command
                        },
                        error=f"Command failed with return code {process.returncode}" if process.returncode != 0 else None,
                        metadata={
                            "cwd": str(work_dir) if work_dir else str(Path.cwd()),
                            "timeout": timeout,
                            "env_vars": list(env.keys()) if env else [],
                        }
                    )
                
                except asyncio.TimeoutError:
                    # Kill the process if it times out
                    process.kill()
                    await process.wait()
                    
                    return ToolResult(
                        success=False,
                        error=f"Command timed out after {timeout} seconds"
                    )
            
            else:
                # Execute without capturing output (for interactive commands)
                process = await asyncio.create_subprocess_shell(
                    command,
                    cwd=work_dir,
                    env=process_env,
                    shell=shell
                )
                
                try:
                    return_code = await asyncio.wait_for(
                        process.wait(),
                        timeout=timeout
                    )
                    
                    return ToolResult(
                        success=return_code == 0,
                        data={
                            "return_code": return_code,
                            "command": command,
                            "output": "Output not captured (interactive mode)"
                        },
                        error=f"Command failed with return code {return_code}" if return_code != 0 else None
                    )
                
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()
                    
                    return ToolResult(
                        success=False,
                        error=f"Command timed out after {timeout} seconds"
                    )
        
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Failed to execute command: {e}"
            )
    
    async def _is_dangerous_command(self, command: str) -> bool:
        """Check if a command is potentially dangerous."""
        command_lower = command.lower().strip()
        
        # List of potentially dangerous commands/patterns
        dangerous_patterns = [
            # Destructive operations
            'rm -rf /',
            'rm -rf /*',
            'del /q /s c:\\',
            'format c:',
            'dd if=/dev/zero',
            'sudo rm -rf',
            
            # System modification
            'sudo chmod 777 /',
            'chmod -R 777 /',
            'chown -R root /',
            
            # Network attacks
            'wget http://' + '.*' + '/.*' + '|' + '.*' + 'sh',
            'curl http://' + '.*' + '/.*' + '|' + '.*' + 'sh',
            
            # Fork bombs
            ':(){ :|:& };:',
            
            # Privilege escalation attempts
            'sudo su -',
            'su root',
            
            # Process manipulation
            'killall -9',
            'kill -9 -1',
            'pkill -f',
        ]
        
        # Check against dangerous patterns
        for pattern in dangerous_patterns:
            if pattern in command_lower:
                return True
        
        # Check for specific dangerous commands
        dangerous_commands = [
            'rm', 'rmdir', 'del', 'format', 'fdisk', 'mkfs',
            'shutdown', 'reboot', 'halt', 'poweroff',
        ]
        
        # Get the first word (command name)
        first_word = command_lower.split()[0] if command_lower.split() else ""
        
        # Allow rm/del with specific safe patterns
        if first_word in ['rm', 'del']:
            # Allow removing specific files/directories, but not with dangerous flags
            if '-rf /' in command_lower or '-rf /*' in command_lower:
                return True
            if '/q /s c:' in command_lower:
                return True
        
        # Check for other dangerous commands
        other_dangerous = ['shutdown', 'reboot', 'halt', 'poweroff', 'format', 'fdisk', 'mkfs']
        if first_word in other_dangerous:
            return True
        
        return False
    
    def _get_shell(self) -> str:
        """Get the appropriate shell for the platform."""
        system = platform.system()
        if system == "Windows":
            return "cmd.exe"
        elif system == "Darwin":  # macOS
            return "/bin/zsh"  # Default on modern macOS
        else:  # Linux and others
            return "/bin/bash"