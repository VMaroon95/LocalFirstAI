"""Code execution tool for LocalFirst AI agents."""

import asyncio
import tempfile
import os
from pathlib import Path
from typing import Dict, Any, List, Optional

from .base import Tool, ToolDefinition, ToolParameter, ToolResult

class CodeExecTool(Tool):
    """Tool for executing code in various programming languages."""
    
    # Supported languages and their execution commands
    LANGUAGES = {
        "python": {
            "extension": ".py",
            "command": ["python3"],
            "timeout": 30,
        },
        "python2": {
            "extension": ".py",
            "command": ["python2"],
            "timeout": 30,
        },
        "javascript": {
            "extension": ".js",
            "command": ["node"],
            "timeout": 30,
        },
        "bash": {
            "extension": ".sh",
            "command": ["bash"],
            "timeout": 30,
        },
        "shell": {
            "extension": ".sh",
            "command": ["sh"],
            "timeout": 30,
        },
        "ruby": {
            "extension": ".rb",
            "command": ["ruby"],
            "timeout": 30,
        },
        "perl": {
            "extension": ".pl",
            "command": ["perl"],
            "timeout": 30,
        },
        "php": {
            "extension": ".php",
            "command": ["php"],
            "timeout": 30,
        },
        "r": {
            "extension": ".R",
            "command": ["Rscript"],
            "timeout": 30,
        },
        "go": {
            "extension": ".go",
            "command": ["go", "run"],
            "timeout": 30,
        },
        "rust": {
            "extension": ".rs",
            "command": None,  # Special handling needed
            "timeout": 60,
        },
        "c": {
            "extension": ".c",
            "command": None,  # Special handling needed
            "timeout": 60,
        },
        "cpp": {
            "extension": ".cpp",
            "command": None,  # Special handling needed
            "timeout": 60,
        },
    }
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="code_exec",
            description="Execute code in various programming languages",
            parameters=[
                ToolParameter(
                    name="code",
                    type="string",
                    description="Code to execute",
                    required=True
                ),
                ToolParameter(
                    name="language",
                    type="string",
                    description="Programming language",
                    required=True,
                    enum=list(LANGUAGES.keys())
                ),
                ToolParameter(
                    name="timeout",
                    type="number",
                    description="Execution timeout in seconds (default: 30)",
                    default=30
                ),
                ToolParameter(
                    name="args",
                    type="array",
                    description="Command line arguments to pass to the program",
                    required=False
                ),
                ToolParameter(
                    name="stdin",
                    type="string",
                    description="Input to provide to the program via stdin",
                    required=False
                )
            ]
        )
    
    async def execute(
        self,
        code: str,
        language: str,
        timeout: float = 30,
        args: Optional[List[str]] = None,
        stdin: Optional[str] = None
    ) -> ToolResult:
        """Execute code in the specified language."""
        try:
            language = language.lower()
            
            if language not in self.LANGUAGES:
                return ToolResult(
                    success=False,
                    error=f"Unsupported language: {language}. Supported: {', '.join(self.LANGUAGES.keys())}"
                )
            
            # Get language configuration
            lang_config = self.LANGUAGES[language]
            extension = lang_config["extension"]
            base_timeout = lang_config["timeout"]
            
            # Use provided timeout or language default
            actual_timeout = min(timeout, base_timeout) if timeout else base_timeout
            
            # Check for dangerous code patterns
            if await self._is_dangerous_code(code, language):
                return ToolResult(
                    success=False,
                    error="Code contains potentially dangerous operations and was blocked"
                )
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix=extension, delete=False) as f:
                f.write(code)
                temp_file = Path(f.name)
            
            try:
                # Execute based on language
                if language == "python":
                    result = await self._execute_python(temp_file, args, stdin, actual_timeout)
                elif language == "javascript":
                    result = await self._execute_javascript(temp_file, args, stdin, actual_timeout)
                elif language in ["bash", "shell"]:
                    result = await self._execute_shell(temp_file, args, stdin, actual_timeout)
                elif language in ["c", "cpp"]:
                    result = await self._execute_compiled(temp_file, language, args, stdin, actual_timeout)
                elif language == "rust":
                    result = await self._execute_rust(temp_file, args, stdin, actual_timeout)
                elif language == "go":
                    result = await self._execute_go(temp_file, args, stdin, actual_timeout)
                else:
                    # Generic interpreter execution
                    result = await self._execute_interpreter(
                        temp_file, lang_config["command"], args, stdin, actual_timeout
                    )
                
                return result
            
            finally:
                # Clean up temporary file
                try:
                    temp_file.unlink()
                except Exception:
                    pass
        
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Code execution failed: {e}"
            )
    
    async def _is_dangerous_code(self, code: str, language: str) -> bool:
        """Check for potentially dangerous code patterns."""
        code_lower = code.lower()
        
        # Common dangerous patterns across languages
        dangerous_patterns = [
            # File system operations
            'rm -rf', 'rmdir /s', 'del /q',
            'unlink', 'remove', 'delete',
            'format', 'mkfs', 'fdisk',
            
            # Network operations
            'urllib', 'requests', 'http', 'socket',
            'fetch(', 'xhr', 'ajax',
            'net/http', 'http.get',
            
            # Process/system operations
            'subprocess', 'os.system', 'exec(',
            'eval(', 'system(', 'shell_exec',
            'Runtime.getRuntime', 'ProcessBuilder',
            
            # File I/O outside temp directory
            '/etc/', '/usr/', '/bin/', '/var/',
            'c:\\windows', 'c:\\system',
            
            # Import of dangerous modules
            'import os', 'import subprocess',
            'import shutil', 'import socket',
            'require("fs")', 'require("child_process")',
        ]
        
        for pattern in dangerous_patterns:
            if pattern in code_lower:
                return True
        
        return False
    
    async def _execute_interpreter(
        self,
        temp_file: Path,
        command: List[str],
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute code using an interpreter."""
        cmd = command + [str(temp_file)]
        if args:
            cmd.extend(args)
        
        try:
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdin=asyncio.subprocess.PIPE if stdin else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdin_data = stdin.encode() if stdin else None
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=stdin_data),
                timeout=timeout
            )
            
            stdout_str = stdout.decode('utf-8', errors='replace')
            stderr_str = stderr.decode('utf-8', errors='replace')
            
            return ToolResult(
                success=process.returncode == 0,
                data={
                    "stdout": stdout_str,
                    "stderr": stderr_str,
                    "return_code": process.returncode,
                },
                error=f"Execution failed with return code {process.returncode}" if process.returncode != 0 else None,
                metadata={
                    "language": command[0],
                    "timeout": timeout,
                    "args": args or [],
                }
            )
        
        except asyncio.TimeoutError:
            try:
                process.kill()
                await process.wait()
            except Exception:
                pass
            
            return ToolResult(
                success=False,
                error=f"Execution timed out after {timeout} seconds"
            )
    
    async def _execute_python(
        self,
        temp_file: Path,
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute Python code with additional safety."""
        return await self._execute_interpreter(
            temp_file, ["python3"], args, stdin, timeout
        )
    
    async def _execute_javascript(
        self,
        temp_file: Path,
        args: Optional[List[str]], 
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute JavaScript code using Node.js."""
        return await self._execute_interpreter(
            temp_file, ["node"], args, stdin, timeout
        )
    
    async def _execute_shell(
        self,
        temp_file: Path,
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute shell script."""
        # Make script executable
        temp_file.chmod(0o755)
        
        return await self._execute_interpreter(
            temp_file, ["bash"], args, stdin, timeout
        )
    
    async def _execute_compiled(
        self,
        temp_file: Path,
        language: str,
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute compiled languages (C/C++)."""
        # Determine compiler
        if language == "c":
            compiler = "gcc"
            output_ext = ""
        else:  # cpp
            compiler = "g++"
            output_ext = ""
        
        # Output executable path
        output_file = temp_file.with_suffix(output_ext)
        
        try:
            # Compile
            compile_cmd = [compiler, str(temp_file), "-o", str(output_file)]
            
            compile_process = await asyncio.create_subprocess_exec(
                *compile_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            compile_stdout, compile_stderr = await asyncio.wait_for(
                compile_process.communicate(),
                timeout=30  # Compilation timeout
            )
            
            if compile_process.returncode != 0:
                return ToolResult(
                    success=False,
                    error=f"Compilation failed: {compile_stderr.decode('utf-8', errors='replace')}",
                    data={
                        "compilation_output": compile_stdout.decode('utf-8', errors='replace'),
                        "compilation_errors": compile_stderr.decode('utf-8', errors='replace'),
                    }
                )
            
            # Execute
            exec_cmd = [str(output_file)]
            if args:
                exec_cmd.extend(args)
            
            exec_process = await asyncio.create_subprocess_exec(
                *exec_cmd,
                stdin=asyncio.subprocess.PIPE if stdin else None,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdin_data = stdin.encode() if stdin else None
            
            exec_stdout, exec_stderr = await asyncio.wait_for(
                exec_process.communicate(input=stdin_data),
                timeout=timeout
            )
            
            return ToolResult(
                success=exec_process.returncode == 0,
                data={
                    "stdout": exec_stdout.decode('utf-8', errors='replace'),
                    "stderr": exec_stderr.decode('utf-8', errors='replace'),
                    "return_code": exec_process.returncode,
                    "compilation_output": compile_stdout.decode('utf-8', errors='replace'),
                },
                error=f"Execution failed with return code {exec_process.returncode}" if exec_process.returncode != 0 else None,
            )
        
        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                error=f"Execution timed out after {timeout} seconds"
            )
        
        finally:
            # Clean up executable
            try:
                if output_file.exists():
                    output_file.unlink()
            except Exception:
                pass
    
    async def _execute_rust(
        self,
        temp_file: Path,
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute Rust code."""
        # Rust requires a main function wrapper
        return await self._execute_interpreter(
            temp_file, ["rustc", "--edition", "2021", "-"], args, stdin, timeout
        )
    
    async def _execute_go(
        self,
        temp_file: Path,
        args: Optional[List[str]],
        stdin: Optional[str],
        timeout: float
    ) -> ToolResult:
        """Execute Go code."""
        return await self._execute_interpreter(
            temp_file, ["go", "run"], args, stdin, timeout
        )