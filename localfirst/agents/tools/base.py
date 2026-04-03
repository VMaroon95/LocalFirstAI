"""Base classes for agent tools."""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Union, Type
from pydantic import BaseModel
import json

class ToolParameter(BaseModel):
    """Definition of a tool parameter."""
    name: str
    type: str  # "string", "number", "boolean", "array", "object"
    description: str
    required: bool = False
    default: Optional[Any] = None
    enum: Optional[List[str]] = None

class ToolDefinition(BaseModel):
    """Complete tool definition for function calling."""
    name: str
    description: str
    parameters: List[ToolParameter]
    
    def to_openai_function(self) -> Dict[str, Any]:
        """Convert to OpenAI function calling format."""
        properties = {}
        required = []
        
        for param in self.parameters:
            prop = {
                "type": param.type,
                "description": param.description,
            }
            
            if param.enum:
                prop["enum"] = param.enum
            
            properties[param.name] = prop
            
            if param.required:
                required.append(param.name)
        
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            }
        }

class ToolResult(BaseModel):
    """Result of a tool execution."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def to_message_content(self) -> str:
        """Convert result to message content for the agent."""
        if self.success:
            if isinstance(self.data, (dict, list)):
                return json.dumps(self.data, indent=2)
            else:
                return str(self.data) if self.data is not None else "Success"
        else:
            return f"Error: {self.error}"

class Tool(ABC):
    """Base class for all agent tools."""
    
    @property
    @abstractmethod
    def definition(self) -> ToolDefinition:
        """Get the tool definition."""
        pass
    
    @abstractmethod
    async def execute(self, **kwargs) -> ToolResult:
        """Execute the tool with given parameters."""
        pass
    
    def validate_parameters(self, params: Dict[str, Any]) -> Dict[str, str]:
        """Validate parameters and return errors if any."""
        errors = {}
        
        # Check required parameters
        for param in self.definition.parameters:
            if param.required and param.name not in params:
                errors[param.name] = f"Required parameter '{param.name}' is missing"
        
        # Check parameter types (basic validation)
        for param_name, param_value in params.items():
            param_def = next((p for p in self.definition.parameters if p.name == param_name), None)
            if not param_def:
                continue
            
            if param_def.type == "string" and not isinstance(param_value, str):
                errors[param_name] = f"Parameter '{param_name}' must be a string"
            elif param_def.type == "number" and not isinstance(param_value, (int, float)):
                errors[param_name] = f"Parameter '{param_name}' must be a number"
            elif param_def.type == "boolean" and not isinstance(param_value, bool):
                errors[param_name] = f"Parameter '{param_name}' must be a boolean"
            elif param_def.type == "array" and not isinstance(param_value, list):
                errors[param_name] = f"Parameter '{param_name}' must be an array"
            elif param_def.type == "object" and not isinstance(param_value, dict):
                errors[param_name] = f"Parameter '{param_name}' must be an object"
            
            # Check enum values
            if param_def.enum and param_value not in param_def.enum:
                errors[param_name] = f"Parameter '{param_name}' must be one of: {', '.join(param_def.enum)}"
        
        return errors
    
    async def safe_execute(self, **kwargs) -> ToolResult:
        """Execute the tool with parameter validation."""
        # Validate parameters
        validation_errors = self.validate_parameters(kwargs)
        if validation_errors:
            error_msg = "; ".join([f"{k}: {v}" for k, v in validation_errors.items()])
            return ToolResult(success=False, error=f"Parameter validation failed: {error_msg}")
        
        # Fill in default values
        final_params = kwargs.copy()
        for param in self.definition.parameters:
            if param.name not in final_params and param.default is not None:
                final_params[param.name] = param.default
        
        try:
            return await self.execute(**final_params)
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Tool execution failed: {str(e)}",
                metadata={"exception_type": type(e).__name__}
            )

class ToolRegistry:
    """Registry for managing available tools."""
    
    def __init__(self):
        """Initialize the tool registry."""
        self._tools: Dict[str, Tool] = {}
    
    def register(self, tool: Tool) -> None:
        """Register a tool."""
        self._tools[tool.definition.name] = tool
    
    def unregister(self, tool_name: str) -> bool:
        """Unregister a tool by name."""
        if tool_name in self._tools:
            del self._tools[tool_name]
            return True
        return False
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """Get a tool by name."""
        return self._tools.get(name)
    
    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())
    
    def get_all_tools(self) -> Dict[str, Tool]:
        """Get all registered tools."""
        return self._tools.copy()
    
    def get_function_definitions(self) -> List[Dict[str, Any]]:
        """Get OpenAI function calling definitions for all tools."""
        return [tool.definition.to_openai_function() for tool in self._tools.values()]
    
    async def execute_tool(self, name: str, **kwargs) -> ToolResult:
        """Execute a tool by name."""
        tool = self.get_tool(name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Unknown tool: {name}"
            )
        
        return await tool.safe_execute(**kwargs)
    
    def has_tool(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools
    
    def get_tool_info(self, name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a tool."""
        tool = self.get_tool(name)
        if not tool:
            return None
        
        return {
            "name": tool.definition.name,
            "description": tool.definition.description,
            "parameters": [param.model_dump() for param in tool.definition.parameters],
            "function_def": tool.definition.to_openai_function(),
        }
    
    def search_tools(self, query: str) -> List[str]:
        """Search for tools by name or description."""
        query_lower = query.lower()
        matches = []
        
        for name, tool in self._tools.items():
            if (query_lower in name.lower() or 
                query_lower in tool.definition.description.lower()):
                matches.append(name)
        
        return matches