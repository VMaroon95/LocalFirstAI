"""Calculator tool for LocalFirst AI agents."""

import ast
import math
import operator
import re
from typing import Dict, Any, Union

from .base import Tool, ToolDefinition, ToolParameter, ToolResult

class SafeEvaluator:
    """Safe evaluator for mathematical expressions."""
    
    # Supported operators
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }
    
    # Supported functions
    functions = {
        'abs': abs,
        'round': round,
        'min': min,
        'max': max,
        'sum': sum,
        'len': len,
        'int': int,
        'float': float,
        'pow': pow,
        # Math functions
        'sin': math.sin,
        'cos': math.cos,
        'tan': math.tan,
        'asin': math.asin,
        'acos': math.acos,
        'atan': math.atan,
        'atan2': math.atan2,
        'sinh': math.sinh,
        'cosh': math.cosh,
        'tanh': math.tanh,
        'exp': math.exp,
        'log': math.log,
        'log10': math.log10,
        'log2': math.log2,
        'sqrt': math.sqrt,
        'ceil': math.ceil,
        'floor': math.floor,
        'factorial': math.factorial,
        'gcd': math.gcd,
        'degrees': math.degrees,
        'radians': math.radians,
    }
    
    # Constants
    constants = {
        'pi': math.pi,
        'e': math.e,
        'tau': math.tau,
        'inf': math.inf,
        'nan': math.nan,
    }
    
    def evaluate(self, expression: str) -> Union[float, int]:
        """Safely evaluate a mathematical expression."""
        try:
            # Parse the expression
            node = ast.parse(expression, mode='eval')
            return self._eval_node(node.body)
        except Exception as e:
            raise ValueError(f"Invalid expression: {e}")
    
    def _eval_node(self, node):
        """Recursively evaluate AST nodes."""
        if isinstance(node, ast.Constant):
            return node.value
        
        elif isinstance(node, ast.Num):  # Python < 3.8 compatibility
            return node.n
        
        elif isinstance(node, ast.Name):
            if node.id in self.constants:
                return self.constants[node.id]
            else:
                raise ValueError(f"Unknown variable: {node.id}")
        
        elif isinstance(node, ast.BinOp):
            left = self._eval_node(node.left)
            right = self._eval_node(node.right)
            op = self.operators.get(type(node.op))
            if op:
                return op(left, right)
            else:
                raise ValueError(f"Unsupported operator: {type(node.op)}")
        
        elif isinstance(node, ast.UnaryOp):
            operand = self._eval_node(node.operand)
            op = self.operators.get(type(node.op))
            if op:
                return op(operand)
            else:
                raise ValueError(f"Unsupported unary operator: {type(node.op)}")
        
        elif isinstance(node, ast.Call):
            func_name = node.func.id if isinstance(node.func, ast.Name) else None
            if func_name in self.functions:
                args = [self._eval_node(arg) for arg in node.args]
                return self.functions[func_name](*args)
            else:
                raise ValueError(f"Unknown function: {func_name}")
        
        elif isinstance(node, ast.Compare):
            # Handle comparisons for boolean results
            left = self._eval_node(node.left)
            for op, right_node in zip(node.ops, node.comparators):
                right = self._eval_node(right_node)
                if isinstance(op, ast.Lt):
                    result = left < right
                elif isinstance(op, ast.LtE):
                    result = left <= right
                elif isinstance(op, ast.Gt):
                    result = left > right
                elif isinstance(op, ast.GtE):
                    result = left >= right
                elif isinstance(op, ast.Eq):
                    result = left == right
                elif isinstance(op, ast.NotEq):
                    result = left != right
                else:
                    raise ValueError(f"Unsupported comparison: {type(op)}")
                
                if not result:
                    return False
                left = right
            return True
        
        elif isinstance(node, ast.List):
            return [self._eval_node(item) for item in node.elts]
        
        elif isinstance(node, ast.Tuple):
            return tuple(self._eval_node(item) for item in node.elts)
        
        else:
            raise ValueError(f"Unsupported expression type: {type(node)}")

class CalculatorTool(Tool):
    """Tool for performing mathematical calculations."""
    
    def __init__(self):
        self.evaluator = SafeEvaluator()
    
    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="calculator",
            description="Perform mathematical calculations and evaluate expressions",
            parameters=[
                ToolParameter(
                    name="expression",
                    type="string", 
                    description="Mathematical expression to evaluate (e.g., '2 + 3 * 4', 'sin(pi/2)', 'sqrt(16)')",
                    required=True
                ),
                ToolParameter(
                    name="precision",
                    type="number",
                    description="Number of decimal places for the result (default: 10)",
                    default=10
                )
            ]
        )
    
    async def execute(self, expression: str, precision: int = 10) -> ToolResult:
        """Execute mathematical calculation."""
        try:
            # Clean up the expression
            expression = expression.strip()
            
            # Replace common symbols with Python equivalents
            expression = re.sub(r'\^', '**', expression)  # Power operator
            expression = re.sub(r'×', '*', expression)    # Multiplication
            expression = re.sub(r'÷', '/', expression)    # Division
            
            # Handle percentage
            expression = re.sub(r'(\d+(?:\.\d+)?)\s*%', r'(\1/100)', expression)
            
            # Evaluate the expression
            result = self.evaluator.evaluate(expression)
            
            # Format the result
            if isinstance(result, bool):
                formatted_result = result
            elif isinstance(result, int):
                formatted_result = result
            elif isinstance(result, float):
                if result.is_integer():
                    formatted_result = int(result)
                else:
                    # Round to specified precision
                    formatted_result = round(result, precision)
                    # Remove trailing zeros for display
                    if '.' in str(formatted_result):
                        formatted_result = str(formatted_result).rstrip('0').rstrip('.')
                        try:
                            formatted_result = float(formatted_result) if '.' in formatted_result else int(formatted_result)
                        except ValueError:
                            pass
            else:
                formatted_result = result
            
            # Provide additional information
            metadata = {
                "expression": expression,
                "result_type": type(result).__name__,
                "precision": precision,
            }
            
            # Add mathematical context if applicable
            if isinstance(result, (int, float)) and not isinstance(result, bool):
                metadata.update({
                    "absolute_value": abs(result),
                    "is_positive": result > 0,
                    "is_negative": result < 0,
                    "is_integer": isinstance(result, int) or (isinstance(result, float) and result.is_integer()),
                })
                
                if result != 0:
                    try:
                        metadata["reciprocal"] = round(1/result, precision)
                    except (ZeroDivisionError, OverflowError):
                        pass
                
                # Scientific notation for very large or small numbers
                if isinstance(result, float) and (abs(result) >= 1e6 or (0 < abs(result) < 1e-3)):
                    metadata["scientific_notation"] = f"{result:.{precision}e}"
            
            return ToolResult(
                success=True,
                data=formatted_result,
                metadata=metadata
            )
        
        except ZeroDivisionError:
            return ToolResult(
                success=False,
                error="Division by zero"
            )
        except OverflowError:
            return ToolResult(
                success=False,
                error="Result too large to compute"
            )
        except ValueError as e:
            return ToolResult(
                success=False,
                error=str(e)
            )
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Calculation failed: {e}"
            )