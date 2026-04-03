"""Tool system for LocalFirst AI agents."""

from .base import Tool, ToolRegistry
from .file_ops import FileReadTool, FileWriteTool, FileListTool
from .shell import ShellExecTool
from .web import WebSearchTool, WebFetchTool
from .calculator import CalculatorTool
from .code_exec import CodeExecTool

# Create default tool registry
default_registry = ToolRegistry()

# Register default tools
default_registry.register(FileReadTool())
default_registry.register(FileWriteTool())
default_registry.register(FileListTool())
default_registry.register(ShellExecTool())
default_registry.register(WebSearchTool())
default_registry.register(WebFetchTool())
default_registry.register(CalculatorTool())
default_registry.register(CodeExecTool())

__all__ = [
    "Tool", 
    "ToolRegistry", 
    "default_registry",
    "FileReadTool", 
    "FileWriteTool", 
    "FileListTool",
    "ShellExecTool",
    "WebSearchTool", 
    "WebFetchTool",
    "CalculatorTool",
    "CodeExecTool",
]