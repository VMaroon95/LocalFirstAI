"""File operation tools for LocalFirst AI agents."""

import os
import aiofiles
from pathlib import Path
from typing import Dict, Any, List, Optional

from .base import Tool, ToolDefinition, ToolParameter, ToolResult

class FileReadTool(Tool):
    """Tool for reading file contents."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="file_read",
            description="Read the contents of a file",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Path to the file to read",
                    required=True
                ),
                ToolParameter(
                    name="encoding",
                    type="string",
                    description="File encoding (default: utf-8)",
                    default="utf-8"
                ),
                ToolParameter(
                    name="max_size_mb",
                    type="number",
                    description="Maximum file size to read in MB (default: 10)",
                    default=10
                )
            ]
        )
    
    async def execute(self, path: str, encoding: str = "utf-8", max_size_mb: float = 10) -> ToolResult:
        """Execute file reading."""
        try:
            file_path = Path(path).expanduser().resolve()
            
            # Check if file exists
            if not file_path.exists():
                return ToolResult(
                    success=False,
                    error=f"File does not exist: {file_path}"
                )
            
            # Check if it's a file
            if not file_path.is_file():
                return ToolResult(
                    success=False,
                    error=f"Path is not a file: {file_path}"
                )
            
            # Check file size
            file_size = file_path.stat().st_size
            max_size_bytes = max_size_mb * 1024 * 1024
            
            if file_size > max_size_bytes:
                return ToolResult(
                    success=False,
                    error=f"File too large: {file_size / (1024*1024):.1f}MB > {max_size_mb}MB"
                )
            
            # Read file
            async with aiofiles.open(file_path, 'r', encoding=encoding) as f:
                content = await f.read()
            
            return ToolResult(
                success=True,
                data=content,
                metadata={
                    "path": str(file_path),
                    "size_bytes": file_size,
                    "encoding": encoding,
                    "lines": len(content.splitlines()) if content else 0
                }
            )
        
        except UnicodeDecodeError as e:
            return ToolResult(
                success=False,
                error=f"Cannot decode file with encoding '{encoding}': {e}"
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Failed to read file: {e}"
            )

class FileWriteTool(Tool):
    """Tool for writing content to files."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="file_write",
            description="Write content to a file",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Path to the file to write",
                    required=True
                ),
                ToolParameter(
                    name="content",
                    type="string",
                    description="Content to write to the file",
                    required=True
                ),
                ToolParameter(
                    name="encoding",
                    type="string",
                    description="File encoding (default: utf-8)",
                    default="utf-8"
                ),
                ToolParameter(
                    name="create_dirs",
                    type="boolean",
                    description="Create parent directories if they don't exist",
                    default=True
                ),
                ToolParameter(
                    name="append",
                    type="boolean",
                    description="Append to file instead of overwriting",
                    default=False
                )
            ]
        )
    
    async def execute(
        self, 
        path: str, 
        content: str, 
        encoding: str = "utf-8", 
        create_dirs: bool = True,
        append: bool = False
    ) -> ToolResult:
        """Execute file writing."""
        try:
            file_path = Path(path).expanduser().resolve()
            
            # Create parent directories if needed
            if create_dirs:
                file_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Check if parent directory exists
            if not file_path.parent.exists():
                return ToolResult(
                    success=False,
                    error=f"Parent directory does not exist: {file_path.parent}"
                )
            
            # Write file
            mode = 'a' if append else 'w'
            async with aiofiles.open(file_path, mode, encoding=encoding) as f:
                await f.write(content)
            
            # Get file stats
            file_size = file_path.stat().st_size
            
            return ToolResult(
                success=True,
                data=f"File {'appended to' if append else 'written'} successfully",
                metadata={
                    "path": str(file_path),
                    "size_bytes": file_size,
                    "encoding": encoding,
                    "lines_written": len(content.splitlines()),
                    "mode": "append" if append else "write"
                }
            )
        
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Failed to write file: {e}"
            )

class FileListTool(Tool):
    """Tool for listing directory contents."""
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="file_list",
            description="List contents of a directory",
            parameters=[
                ToolParameter(
                    name="path",
                    type="string",
                    description="Path to the directory to list (default: current directory)",
                    default="."
                ),
                ToolParameter(
                    name="recursive",
                    type="boolean", 
                    description="List files recursively",
                    default=False
                ),
                ToolParameter(
                    name="show_hidden",
                    type="boolean",
                    description="Include hidden files and directories",
                    default=False
                ),
                ToolParameter(
                    name="pattern",
                    type="string",
                    description="Glob pattern to filter files (e.g., '*.py')",
                    required=False
                ),
                ToolParameter(
                    name="max_files",
                    type="number",
                    description="Maximum number of files to return",
                    default=1000
                )
            ]
        )
    
    async def execute(
        self, 
        path: str = ".", 
        recursive: bool = False, 
        show_hidden: bool = False,
        pattern: Optional[str] = None,
        max_files: int = 1000
    ) -> ToolResult:
        """Execute directory listing."""
        try:
            dir_path = Path(path).expanduser().resolve()
            
            # Check if directory exists
            if not dir_path.exists():
                return ToolResult(
                    success=False,
                    error=f"Directory does not exist: {dir_path}"
                )
            
            if not dir_path.is_dir():
                return ToolResult(
                    success=False,
                    error=f"Path is not a directory: {dir_path}"
                )
            
            files = []
            file_count = 0
            
            if recursive:
                glob_pattern = "**/*" if not pattern else f"**/{pattern}"
                iterator = dir_path.glob(glob_pattern)
            else:
                glob_pattern = "*" if not pattern else pattern
                iterator = dir_path.glob(glob_pattern)
            
            for item in iterator:
                if file_count >= max_files:
                    break
                
                # Skip hidden files if not requested
                if not show_hidden and item.name.startswith('.'):
                    continue
                
                try:
                    stat = item.stat()
                    files.append({
                        "name": item.name,
                        "path": str(item.relative_to(dir_path)) if recursive else item.name,
                        "full_path": str(item),
                        "type": "directory" if item.is_dir() else "file",
                        "size": stat.st_size if item.is_file() else None,
                        "modified": stat.st_mtime,
                        "permissions": oct(stat.st_mode)[-3:],
                    })
                    file_count += 1
                except (OSError, PermissionError):
                    # Skip files we can't access
                    continue
            
            # Sort by name
            files.sort(key=lambda x: (x["type"] == "file", x["name"]))
            
            return ToolResult(
                success=True,
                data=files,
                metadata={
                    "directory": str(dir_path),
                    "total_items": len(files),
                    "pattern": pattern,
                    "recursive": recursive,
                    "show_hidden": show_hidden,
                    "truncated": file_count >= max_files
                }
            )
        
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Failed to list directory: {e}"
            )