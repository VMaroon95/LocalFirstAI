"""Agent runner for LocalFirst AI."""

import asyncio
import json
import uuid
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime

from ..lemonade.client import LemonadeClient, ChatMessage, LemonadeConnectionError
from ..lemonade.models import ModelManager
from ..config import get_config
from ..utils.logger import get_logger, log_agent_action, log_success, log_error, log_warning

from .memory import AgentMemory
from .planner import AgentPlanner, Plan, Task, TaskStatus
from .tools import default_registry, ToolRegistry, ToolResult

logger = get_logger(__name__)

class AgentRunner:
    """Main agent runner that orchestrates planning, execution, and memory."""
    
    def __init__(
        self,
        client: Optional[LemonadeClient] = None,
        memory: Optional[AgentMemory] = None,
        tool_registry: Optional[ToolRegistry] = None,
        model: Optional[str] = None,
        max_turns: Optional[int] = None,
    ):
        """Initialize the agent runner."""
        self.config = get_config()
        self.client = client or LemonadeClient()
        self.memory = memory or AgentMemory()
        self.tool_registry = tool_registry or default_registry
        self.model = model or self.config.default_model
        self.max_turns = max_turns or self.config.max_turns
        
        # Initialize planner
        self.planner = AgentPlanner(self.client, self.model)
        
        # Model manager for checking model availability
        self.model_manager = ModelManager(self.client)
        
        # Current session
        self.current_session_id: Optional[str] = None
        self.current_plan: Optional[Plan] = None
        
        # Execution state
        self.is_running = False
        self.turn_count = 0
        
        # Callbacks
        self.on_task_start: Optional[Callable[[Task], None]] = None
        self.on_task_complete: Optional[Callable[[Task, ToolResult], None]] = None
        self.on_plan_complete: Optional[Callable[[Plan], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
    
    async def start_conversation(self, goal: str, context: Optional[str] = None) -> str:
        """Start a new conversation and planning session."""
        log_agent_action(f"Starting new conversation with goal: {goal}")
        
        try:
            # Check if Lemonade is available
            async with self.client:
                if not await self.client.is_healthy():
                    raise LemonadeConnectionError("Lemonade server is not available")
                
                # Ensure the model is available
                if not await self.model_manager.validate_model(self.model):
                    # Try to use recommended model
                    recommended = await self.model_manager.get_recommended_model()
                    log_warning(f"Model {self.model} not available, switching to {recommended}")
                    self.model = recommended
            
            # Create new session
            self.current_session_id = await self.memory.create_session(
                title=goal[:100] + "..." if len(goal) > 100 else goal,
                metadata={
                    "goal": goal,
                    "context": context,
                    "model": self.model,
                    "created_by": "agent_runner",
                }
            )
            
            # Add system message
            await self.memory.add_message(
                session_id=self.current_session_id,
                role="system",
                content=self._get_system_prompt()
            )
            
            # Add user goal
            await self.memory.add_message(
                session_id=self.current_session_id,
                role="user", 
                content=f"Goal: {goal}\nContext: {context or 'None'}"
            )
            
            # Create initial plan
            self.current_plan = await self.planner.create_plan(goal, context)
            
            log_success(f"Conversation started with session ID: {self.current_session_id}")
            return self.current_session_id
        
        except Exception as e:
            log_error(f"Failed to start conversation: {e}")
            raise
    
    async def run_agent(
        self,
        goal: str,
        context: Optional[str] = None,
        session_id: Optional[str] = None,
        interactive: bool = False,
        progress_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Run the agent to complete a goal."""
        if self.is_running:
            raise RuntimeError("Agent is already running")
        
        self.is_running = True
        self.turn_count = 0
        
        try:
            # Start or resume conversation
            if session_id:
                self.current_session_id = session_id
                session = await self.memory.get_session(session_id)
                if not session:
                    raise ValueError(f"Session {session_id} not found")
                
                # Load existing plan or create new one
                if not self.current_plan:
                    self.current_plan = await self.planner.create_plan(goal, context)
            else:
                self.current_session_id = await self.start_conversation(goal, context)
            
            # Execute the plan
            result = await self._execute_plan(interactive, progress_callback)
            
            log_success("Agent execution completed")
            return result
        
        except Exception as e:
            log_error(f"Agent execution failed: {e}")
            if self.on_error:
                self.on_error(str(e))
            
            return {
                "success": False,
                "error": str(e),
                "session_id": self.current_session_id,
                "plan": self.current_plan.model_dump() if self.current_plan else None,
            }
        
        finally:
            self.is_running = False
    
    async def _execute_plan(
        self,
        interactive: bool = False,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> Dict[str, Any]:
        """Execute the current plan."""
        if not self.current_plan:
            raise ValueError("No plan to execute")
        
        log_agent_action(f"Executing plan with {len(self.current_plan.tasks)} tasks")
        
        results = []
        
        while self.turn_count < self.max_turns:
            # Get next task
            task = self.current_plan.get_next_task()
            if not task:
                # No more tasks
                if self.current_plan.status != TaskStatus.COMPLETED:
                    # Check if all tasks are done
                    pending_tasks = [t for t in self.current_plan.tasks if t.status == TaskStatus.PENDING]
                    if not pending_tasks:
                        self.current_plan.status = TaskStatus.COMPLETED
                break
            
            self.turn_count += 1
            
            # Update task status
            task.status = TaskStatus.IN_PROGRESS
            self.current_plan.current_task_id = task.id
            
            if self.on_task_start:
                self.on_task_start(task)
            
            if progress_callback:
                progress_callback(f"Executing task: {task.description}")
            
            # Execute task
            task_result = await self._execute_task(task)
            results.append({
                "task_id": task.id,
                "task_description": task.description,
                "result": task_result.model_dump(),
                "turn": self.turn_count,
            })
            
            if task_result.success:
                self.current_plan.mark_task_completed(task.id, task_result.model_dump())
                log_agent_action(f"Task completed: {task.description}")
                
                if self.on_task_complete:
                    self.on_task_complete(task, task_result)
            else:
                # Handle task failure
                error_msg = task_result.error or "Task failed"
                self.current_plan.mark_task_failed(task.id, error_msg)
                log_error(f"Task failed: {task.description} - {error_msg}")
                
                # In interactive mode, ask for guidance
                if interactive:
                    log_agent_action("Task failed, requesting guidance...")
                    # This could trigger user input or plan refinement
                    # For now, we'll try to continue with other tasks
                
                # Try to refine plan based on failure
                try:
                    self.current_plan = await self.planner.refine_plan(
                        self.current_plan,
                        f"Task '{task.description}' failed with error: {error_msg}"
                    )
                except Exception as e:
                    log_warning(f"Plan refinement failed: {e}")
        
        # Plan execution complete
        if self.current_plan.status == TaskStatus.COMPLETED:
            if self.on_plan_complete:
                self.on_plan_complete(self.current_plan)
        
        return {
            "success": self.current_plan.status == TaskStatus.COMPLETED,
            "plan": self.current_plan.model_dump(),
            "session_id": self.current_session_id,
            "tasks_completed": self.current_plan.completed_tasks,
            "total_tasks": self.current_plan.total_tasks,
            "turns_used": self.turn_count,
            "results": results,
        }
    
    async def _execute_task(self, task: Task) -> ToolResult:
        """Execute a single task using available tools."""
        log_agent_action(f"Executing task: {task.description}")
        
        try:
            # Build conversation context
            messages = []
            
            # Add system prompt
            messages.append(ChatMessage(
                role="system",
                content=self._get_task_execution_prompt()
            ))
            
            # Add recent conversation history
            recent_messages = await self.memory.get_recent_messages(
                self.current_session_id,
                max_age_hours=1,
                limit=10
            )
            
            for msg in recent_messages[-5:]:  # Last 5 messages for context
                messages.append(ChatMessage(
                    role=msg.role,
                    content=msg.content,
                    function_call=msg.function_call,
                    tool_calls=msg.tool_calls
                ))
            
            # Add current task
            task_prompt = f"""Current Task: {task.description}

Available Tools: {', '.join(task.tools_needed) if task.tools_needed else 'all'}

Please execute this task using the appropriate tools. Call the necessary function(s) to complete the task."""
            
            messages.append(ChatMessage(role="user", content=task_prompt))
            
            # Get function definitions
            functions = self.tool_registry.get_function_definitions()
            
            # Chat completion with function calling
            async with self.client:
                response = await self.client.chat_completion(
                    messages=messages,
                    model=self.model,
                    functions=functions,
                    function_call="auto",
                )
            
            # Process response
            choice = response["choices"][0]
            message = choice["message"]
            
            # Store assistant message
            await self.memory.add_message(
                session_id=self.current_session_id,
                role="assistant",
                content=message.get("content", ""),
                function_call=message.get("function_call"),
                tool_calls=message.get("tool_calls"),
            )
            
            # Execute function calls if present
            if "function_call" in message:
                # Single function call (older format)
                func_call = message["function_call"]
                tool_name = func_call["name"]
                
                try:
                    args = json.loads(func_call["arguments"])
                except json.JSONDecodeError:
                    return ToolResult(
                        success=False,
                        error=f"Invalid function arguments: {func_call['arguments']}"
                    )
                
                # Execute tool
                result = await self.tool_registry.execute_tool(tool_name, **args)
                
                # Store function result
                await self.memory.add_message(
                    session_id=self.current_session_id,
                    role="function",
                    content=result.to_message_content(),
                    metadata={"function_name": tool_name, "result": result.model_dump()}
                )
                
                return result
            
            elif "tool_calls" in message and message["tool_calls"]:
                # Multiple tool calls (newer format)
                tool_calls = message["tool_calls"]
                
                # For now, execute the first tool call
                # TODO: Support multiple tool calls
                tool_call = tool_calls[0]
                
                if tool_call["type"] == "function":
                    func_call = tool_call["function"]
                    tool_name = func_call["name"]
                    
                    try:
                        args = json.loads(func_call["arguments"])
                    except json.JSONDecodeError:
                        return ToolResult(
                            success=False,
                            error=f"Invalid function arguments: {func_call['arguments']}"
                        )
                    
                    # Execute tool
                    result = await self.tool_registry.execute_tool(tool_name, **args)
                    
                    # Store function result
                    await self.memory.add_message(
                        session_id=self.current_session_id,
                        role="function",
                        content=result.to_message_content(),
                        metadata={"function_name": tool_name, "result": result.model_dump()}
                    )
                    
                    return result
            
            else:
                # No function call, treat as text response
                content = message.get("content", "")
                if content:
                    return ToolResult(
                        success=True,
                        data=content,
                        metadata={"type": "text_response"}
                    )
                else:
                    return ToolResult(
                        success=False,
                        error="No function call or content in response"
                    )
        
        except Exception as e:
            log_error(f"Task execution failed: {e}")
            return ToolResult(
                success=False,
                error=f"Task execution failed: {e}"
            )
    
    def _get_system_prompt(self) -> str:
        """Get the system prompt for the agent."""
        tools_list = "\n".join([
            f"- {tool}: {self.tool_registry.get_tool_info(tool)['description']}"
            for tool in self.tool_registry.list_tools()
        ])
        
        return f"""You are LocalFirst AI, a privacy-focused AI assistant running locally via AMD Lemonade.

You help users accomplish their goals by breaking them down into tasks and executing them using available tools.

Available Tools:
{tools_list}

Guidelines:
1. Always prioritize user privacy and data security
2. Break complex goals into manageable tasks
3. Use the most appropriate tools for each task
4. Provide clear explanations of what you're doing
5. If a task fails, try alternative approaches
6. Be helpful, accurate, and efficient

Remember: You are running locally on the user's machine, ensuring complete privacy."""
    
    def _get_task_execution_prompt(self) -> str:
        """Get the prompt for task execution."""
        return """You are executing a specific task as part of a larger plan.

Focus on:
1. Understanding the task requirements
2. Choosing the right tool(s) for the job
3. Calling functions with correct parameters
4. Handling errors gracefully
5. Providing useful results

Always call the appropriate function to complete the task. Don't just describe what you would do - actually do it."""
    
    async def get_conversation_summary(self, session_id: Optional[str] = None) -> str:
        """Get a summary of the conversation."""
        session_id = session_id or self.current_session_id
        if not session_id:
            return "No active session"
        
        session = await self.memory.get_session(session_id)
        if not session:
            return "Session not found"
        
        messages = await self.memory.get_messages(session_id, limit=50)
        
        summary = f"Session: {session.title or 'Untitled'}\n"
        summary += f"Started: {session.created_at.strftime('%Y-%m-%d %H:%M:%S')}\n"
        summary += f"Messages: {len(messages)}\n\n"
        
        if self.current_plan:
            summary += self.planner.get_plan_summary(self.current_plan)
        
        return summary
    
    async def stop(self):
        """Stop the agent execution."""
        self.is_running = False
        log_agent_action("Agent execution stopped")