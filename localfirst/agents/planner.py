"""Agent planning and task decomposition."""

import json
from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel
from enum import Enum

from ..lemonade.client import LemonadeClient, ChatMessage
from ..utils.logger import get_logger, log_agent_action

logger = get_logger(__name__)

class TaskStatus(Enum):
    """Status of a task."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

class TaskPriority(Enum):
    """Priority levels for tasks."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class Task(BaseModel):
    """A single task in the agent's plan."""
    id: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    dependencies: List[str] = []  # Task IDs this task depends on
    tools_needed: List[str] = []  # Tool names needed for this task
    estimated_effort: Optional[int] = None  # Estimated effort in seconds
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    
class Plan(BaseModel):
    """A complete execution plan."""
    id: str
    goal: str
    tasks: List[Task] = []
    total_tasks: int = 0
    completed_tasks: int = 0
    current_task_id: Optional[str] = None
    status: TaskStatus = TaskStatus.PENDING
    
    def get_next_task(self) -> Optional[Task]:
        """Get the next task that can be executed."""
        for task in self.tasks:
            if task.status != TaskStatus.PENDING:
                continue
                
            # Check if all dependencies are completed
            dependencies_met = True
            for dep_id in task.dependencies:
                dep_task = next((t for t in self.tasks if t.id == dep_id), None)
                if not dep_task or dep_task.status != TaskStatus.COMPLETED:
                    dependencies_met = False
                    break
            
            if dependencies_met:
                return task
        
        return None
    
    def mark_task_completed(self, task_id: str, result: Optional[Dict[str, Any]] = None):
        """Mark a task as completed."""
        for task in self.tasks:
            if task.id == task_id:
                task.status = TaskStatus.COMPLETED
                task.result = result
                self.completed_tasks += 1
                break
        
        # Update overall plan status
        if self.completed_tasks >= self.total_tasks:
            self.status = TaskStatus.COMPLETED
    
    def mark_task_failed(self, task_id: str, error: str):
        """Mark a task as failed."""
        for task in self.tasks:
            if task.id == task_id:
                task.status = TaskStatus.FAILED
                task.error = error
                break
        
        # Check if the plan should be marked as failed
        failed_critical_tasks = [t for t in self.tasks if t.status == TaskStatus.FAILED and t.priority in [TaskPriority.HIGH, TaskPriority.URGENT]]
        if failed_critical_tasks:
            self.status = TaskStatus.FAILED

class AgentPlanner:
    """Handles agent planning and task decomposition."""
    
    def __init__(self, client: LemonadeClient, model: str = "gemma-4-e4b"):
        """Initialize the planner."""
        self.client = client
        self.model = model
        
        # System prompt for planning
        self.planning_prompt = """You are an AI agent planner. Your job is to break down user goals into actionable tasks.

Available tools:
- file_read: Read file contents
- file_write: Write content to files
- file_list: List directory contents
- shell_exec: Execute shell commands
- web_search: Search the web
- web_fetch: Fetch web content
- calculator: Perform calculations
- code_exec: Execute code in various languages

When planning, consider:
1. Task dependencies (what must be done before what)
2. Available tools and their capabilities
3. Error handling and fallback strategies
4. Reasonable time estimates

Respond with a JSON plan in this exact format:
{
    "goal": "Description of the overall goal",
    "tasks": [
        {
            "id": "task_1",
            "description": "Clear description of what to do",
            "priority": "normal",
            "dependencies": [],
            "tools_needed": ["tool_name"],
            "estimated_effort": 30
        }
    ]
}

Be specific and actionable. Each task should be something that can be completed in a single step."""
    
    async def create_plan(self, goal: str, context: Optional[str] = None) -> Plan:
        """Create a plan to achieve the given goal."""
        log_agent_action(f"Creating plan for goal: {goal}")
        
        # Prepare the planning prompt
        messages = [
            ChatMessage(role="system", content=self.planning_prompt),
            ChatMessage(role="user", content=f"Goal: {goal}\n\nContext: {context or 'None'}")
        ]
        
        try:
            async with self.client:
                response = await self.client.chat_completion(
                    messages=messages,
                    model=self.model,
                    temperature=0.3,  # Lower temperature for more consistent planning
                )
                
                # Parse the response
                content = response["choices"][0]["message"]["content"]
                plan_data = json.loads(content)
                
                # Create Plan object
                plan = Plan(
                    id=f"plan_{len(goal)}_{hash(goal) % 1000}",
                    goal=plan_data["goal"],
                    total_tasks=len(plan_data["tasks"])
                )
                
                # Create Task objects
                for i, task_data in enumerate(plan_data["tasks"]):
                    task = Task(
                        id=task_data.get("id", f"task_{i+1}"),
                        description=task_data["description"],
                        priority=TaskPriority(task_data.get("priority", "normal")),
                        dependencies=task_data.get("dependencies", []),
                        tools_needed=task_data.get("tools_needed", []),
                        estimated_effort=task_data.get("estimated_effort")
                    )
                    plan.tasks.append(task)
                
                log_agent_action(f"Plan created with {len(plan.tasks)} tasks")
                return plan
        
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse plan JSON: {e}")
            # Fallback: create a simple single-task plan
            return self._create_fallback_plan(goal)
        
        except Exception as e:
            logger.error(f"Planning failed: {e}")
            return self._create_fallback_plan(goal)
    
    def _create_fallback_plan(self, goal: str) -> Plan:
        """Create a fallback plan when AI planning fails."""
        plan = Plan(
            id=f"fallback_{hash(goal) % 1000}",
            goal=goal,
            total_tasks=1
        )
        
        task = Task(
            id="fallback_task",
            description=f"Complete goal: {goal}",
            priority=TaskPriority.NORMAL,
            tools_needed=["general"]
        )
        
        plan.tasks.append(task)
        return plan
    
    async def refine_plan(self, plan: Plan, feedback: str) -> Plan:
        """Refine an existing plan based on feedback."""
        log_agent_action(f"Refining plan based on feedback: {feedback}")
        
        # Prepare refinement prompt
        current_plan_json = json.dumps({
            "goal": plan.goal,
            "tasks": [
                {
                    "id": task.id,
                    "description": task.description,
                    "status": task.status.value,
                    "priority": task.priority.value,
                    "dependencies": task.dependencies,
                    "tools_needed": task.tools_needed,
                }
                for task in plan.tasks
            ]
        }, indent=2)
        
        messages = [
            ChatMessage(role="system", content=self.planning_prompt),
            ChatMessage(role="user", content=f"""Current plan:
{current_plan_json}

Feedback/Issues: {feedback}

Please provide a refined plan that addresses the feedback. You can:
- Modify existing tasks
- Add new tasks
- Remove unnecessary tasks
- Adjust dependencies
- Change priorities

Provide the complete refined plan in the same JSON format.""")
        ]
        
        try:
            async with self.client:
                response = await self.client.chat_completion(
                    messages=messages,
                    model=self.model,
                    temperature=0.3,
                )
                
                content = response["choices"][0]["message"]["content"]
                refined_data = json.loads(content)
                
                # Create new refined plan
                refined_plan = Plan(
                    id=f"refined_{plan.id}",
                    goal=refined_data["goal"],
                    total_tasks=len(refined_data["tasks"])
                )
                
                # Preserve completed tasks and their results
                completed_task_results = {
                    task.id: task.result 
                    for task in plan.tasks 
                    if task.status == TaskStatus.COMPLETED
                }
                
                # Create new tasks
                for task_data in refined_data["tasks"]:
                    task = Task(
                        id=task_data.get("id", f"task_{len(refined_plan.tasks)+1}"),
                        description=task_data["description"],
                        priority=TaskPriority(task_data.get("priority", "normal")),
                        dependencies=task_data.get("dependencies", []),
                        tools_needed=task_data.get("tools_needed", []),
                        estimated_effort=task_data.get("estimated_effort")
                    )
                    
                    # Restore completed status if task existed before
                    if task.id in completed_task_results:
                        task.status = TaskStatus.COMPLETED
                        task.result = completed_task_results[task.id]
                        refined_plan.completed_tasks += 1
                    
                    refined_plan.tasks.append(task)
                
                log_agent_action(f"Plan refined with {len(refined_plan.tasks)} tasks")
                return refined_plan
        
        except Exception as e:
            logger.error(f"Plan refinement failed: {e}")
            return plan  # Return original plan if refinement fails
    
    async def analyze_task_complexity(self, task_description: str) -> Dict[str, Any]:
        """Analyze the complexity of a task."""
        messages = [
            ChatMessage(
                role="system", 
                content="""Analyze the given task and provide complexity metrics.

Respond with JSON in this format:
{
    "complexity": "low|medium|high",
    "estimated_time_seconds": 60,
    "required_tools": ["tool1", "tool2"],
    "potential_challenges": ["challenge1", "challenge2"],
    "success_probability": 0.85
}"""
            ),
            ChatMessage(role="user", content=f"Analyze this task: {task_description}")
        ]
        
        try:
            async with self.client:
                response = await self.client.chat_completion(
                    messages=messages,
                    model=self.model,
                    temperature=0.2,
                )
                
                content = response["choices"][0]["message"]["content"]
                return json.loads(content)
        
        except Exception as e:
            logger.error(f"Task complexity analysis failed: {e}")
            return {
                "complexity": "medium",
                "estimated_time_seconds": 120,
                "required_tools": ["general"],
                "potential_challenges": ["Unknown complexity"],
                "success_probability": 0.5
            }
    
    def get_plan_summary(self, plan: Plan) -> str:
        """Get a human-readable summary of the plan."""
        total_time = sum(task.estimated_effort or 60 for task in plan.tasks)
        
        summary = f"""Plan Summary:
Goal: {plan.goal}
Total Tasks: {plan.total_tasks}
Completed: {plan.completed_tasks}
Status: {plan.status.value}
Estimated Time: {total_time // 60}m {total_time % 60}s

Tasks:"""
        
        for i, task in enumerate(plan.tasks, 1):
            status_emoji = {
                TaskStatus.PENDING: "⏳",
                TaskStatus.IN_PROGRESS: "🔄", 
                TaskStatus.COMPLETED: "✅",
                TaskStatus.FAILED: "❌",
                TaskStatus.CANCELLED: "🚫"
            }.get(task.status, "❓")
            
            priority_emoji = {
                TaskPriority.LOW: "🟢",
                TaskPriority.NORMAL: "🟡", 
                TaskPriority.HIGH: "🟠",
                TaskPriority.URGENT: "🔴"
            }.get(task.priority, "⚪")
            
            summary += f"\n  {i}. {status_emoji} {priority_emoji} {task.description}"
            
            if task.dependencies:
                summary += f" (depends on: {', '.join(task.dependencies)})"
                
            if task.error:
                summary += f" [Error: {task.error}]"
        
        return summary
    
    def export_plan(self, plan: Plan) -> Dict[str, Any]:
        """Export a plan to a dictionary."""
        return {
            "plan": plan.model_dump(),
            "summary": self.get_plan_summary(plan),
            "exported_at": str(plan.id)
        }