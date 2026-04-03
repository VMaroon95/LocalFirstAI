"""API routes for LocalFirst AI dashboard."""

import asyncio
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel

from ..config import get_config
from ..utils.logger import get_logger
from ..lemonade.installer import LemonadeInstaller
from ..lemonade.client import LemonadeClient, LemonadeConnectionError
from ..lemonade.models import ModelManager
from ..agents.memory import AgentMemory
from ..agents.runner import AgentRunner
from ..privacy.monitor import NetworkMonitor
from ..privacy.auditor import PrivacyAuditor
from ..privacy.enforcer import PrivacyEnforcer

logger = get_logger(__name__)
router = APIRouter()

# Request/Response models
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    model: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    session_id: str
    success: bool
    error: Optional[str] = None

class AgentTaskRequest(BaseModel):
    task: str
    model: Optional[str] = None
    max_turns: Optional[int] = None

class AgentTaskResponse(BaseModel):
    success: bool
    session_id: str
    tasks_completed: int
    total_tasks: int
    results: List[Dict[str, Any]]
    error: Optional[str] = None

class AuditResponse(BaseModel):
    success: bool
    compliance_score: float
    violations_count: int
    recommendations: List[str]
    error: Optional[str] = None

@router.get("/status")
async def get_system_status():
    """Get comprehensive system status."""
    try:
        status = {}
        
        # Lemonade status
        installer = LemonadeInstaller()
        lemonade_status = installer.get_info()
        status["lemonade"] = lemonade_status
        
        # Model status
        if installer.is_running():
            try:
                client = LemonadeClient()
                model_manager = ModelManager(client)
                
                async with client:
                    installed_models = await model_manager.list_installed_models()
                    all_models = await model_manager.list_models()
                    model_status = await model_manager.get_model_status_summary()
                
                status["models"] = {
                    "installed": [
                        {
                            "id": model.id,
                            "name": model.name,
                            "size_mb": model.size_mb,
                            "capabilities": model.capabilities,
                        }
                        for model in installed_models
                    ],
                    "available": [
                        {
                            "id": model.id,
                            "name": model.name,
                            "size_mb": model.size_mb,
                        }
                        for model in all_models if not model.installed
                    ],
                    "installed_count": len(installed_models),
                    "total_count": len(all_models),
                    **model_status,
                }
            
            except LemonadeConnectionError:
                status["models"] = {
                    "error": "Cannot connect to Lemonade server",
                    "installed_count": 0,
                    "total_count": 0,
                }
        else:
            status["models"] = {
                "error": "Lemonade server not running",
                "installed_count": 0,
                "total_count": 0,
            }
        
        # Memory status
        memory = AgentMemory()
        memory_stats = await memory.get_stats()
        status["memory"] = memory_stats
        
        # Privacy status
        network_monitor = NetworkMonitor()
        privacy_stats = network_monitor.get_statistics()
        
        auditor = PrivacyAuditor(network_monitor)
        auditor_stats = auditor.get_statistics()
        
        status["privacy"] = {
            **privacy_stats,
            **auditor_stats,
            "compliance_score": 85,  # Placeholder - would be calculated from audit
        }
        
        # Overall health
        overall_healthy = (
            status["lemonade"]["running"] and
            status["models"]["installed_count"] > 0
        )
        
        status["overall"] = {
            "healthy": overall_healthy,
            "status": "operational" if overall_healthy else "degraded",
        }
        
        return status
    
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat", response_model=ChatResponse)
async def chat_with_agent(request: ChatRequest):
    """Chat with the AI agent."""
    try:
        # Check if Lemonade is running
        installer = LemonadeInstaller()
        if not installer.is_running():
            return ChatResponse(
                response="",
                session_id="",
                success=False,
                error="Lemonade server is not running"
            )
        
        # Initialize agent
        client = LemonadeClient()
        runner = AgentRunner(client=client, model=request.model)
        
        # Run agent
        result = await runner.run_agent(
            goal=request.message,
            session_id=request.session_id,
            interactive=False
        )
        
        # Extract response
        response_text = "Task completed successfully"
        if result.get("results"):
            last_result = result["results"][-1]
            result_data = last_result.get("result", {}).get("data")
            
            if isinstance(result_data, dict) and "stdout" in result_data:
                response_text = result_data["stdout"]
            elif isinstance(result_data, str):
                response_text = result_data
        
        return ChatResponse(
            response=response_text,
            session_id=result.get("session_id", ""),
            success=result.get("success", False),
            error=result.get("error")
        )
    
    except Exception as e:
        logger.error(f"Chat failed: {e}")
        return ChatResponse(
            response="",
            session_id="",
            success=False,
            error=str(e)
        )

@router.post("/agent/task", response_model=AgentTaskResponse)
async def run_agent_task(request: AgentTaskRequest):
    """Run an agent task."""
    try:
        # Check if Lemonade is running
        installer = LemonadeInstaller()
        if not installer.is_running():
            return AgentTaskResponse(
                success=False,
                session_id="",
                tasks_completed=0,
                total_tasks=0,
                results=[],
                error="Lemonade server is not running"
            )
        
        # Initialize agent
        client = LemonadeClient()
        runner = AgentRunner(
            client=client,
            model=request.model,
            max_turns=request.max_turns
        )
        
        # Run agent
        result = await runner.run_agent(
            goal=request.task,
            interactive=False
        )
        
        return AgentTaskResponse(
            success=result.get("success", False),
            session_id=result.get("session_id", ""),
            tasks_completed=result.get("tasks_completed", 0),
            total_tasks=result.get("total_tasks", 0),
            results=result.get("results", []),
            error=result.get("error")
        )
    
    except Exception as e:
        logger.error(f"Agent task failed: {e}")
        return AgentTaskResponse(
            success=False,
            session_id="",
            tasks_completed=0,
            total_tasks=0,
            results=[],
            error=str(e)
        )

@router.get("/models")
async def list_models():
    """List available models."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        models = await model_manager.list_models()
        
        return {
            "models": [
                {
                    "id": model.id,
                    "name": model.name,
                    "size_mb": model.size_mb,
                    "type": model.type,
                    "capabilities": model.capabilities,
                    "description": model.description,
                    "installed": model.installed,
                }
                for model in models
            ]
        }
    
    except Exception as e:
        logger.error(f"Failed to list models: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/models/{model_id}/download")
async def download_model(model_id: str, background_tasks: BackgroundTasks):
    """Download a model."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        # Start download in background
        async def download_task():
            try:
                success = await model_manager.download_model(model_id)
                logger.info(f"Model {model_id} download {'succeeded' if success else 'failed'}")
            except Exception as e:
                logger.error(f"Model download error: {e}")
        
        background_tasks.add_task(download_task)
        
        return {"message": f"Download started for model {model_id}"}
    
    except Exception as e:
        logger.error(f"Failed to start model download: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/models/{model_id}")
async def remove_model(model_id: str):
    """Remove a model."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        success = await model_manager.remove_model(model_id)
        
        if success:
            return {"message": f"Model {model_id} removed successfully"}
        else:
            raise HTTPException(status_code=400, detail=f"Failed to remove model {model_id}")
    
    except Exception as e:
        logger.error(f"Failed to remove model: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions")
async def list_sessions(limit: int = 50, offset: int = 0):
    """List conversation sessions."""
    try:
        memory = AgentMemory()
        sessions = await memory.list_sessions(limit=limit, offset=offset)
        
        return {
            "sessions": [
                {
                    "id": session.id,
                    "title": session.title,
                    "created_at": session.created_at.isoformat(),
                    "updated_at": session.updated_at.isoformat(),
                    "message_count": session.message_count,
                    "metadata": session.metadata,
                }
                for session in sessions
            ]
        }
    
    except Exception as e:
        logger.error(f"Failed to list sessions: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/sessions/{session_id}/messages")
async def get_session_messages(session_id: str, limit: int = 50):
    """Get messages from a session."""
    try:
        memory = AgentMemory()
        messages = await memory.get_messages(session_id, limit=limit)
        
        return {
            "messages": [
                {
                    "id": msg.id,
                    "role": msg.role,
                    "content": msg.content,
                    "timestamp": msg.timestamp.isoformat(),
                    "function_call": msg.function_call,
                    "tool_calls": msg.tool_calls,
                    "metadata": msg.metadata,
                }
                for msg in messages
            ]
        }
    
    except Exception as e:
        logger.error(f"Failed to get session messages: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session."""
    try:
        memory = AgentMemory()
        success = await memory.delete_session(session_id)
        
        if success:
            return {"message": f"Session {session_id} deleted successfully"}
        else:
            raise HTTPException(status_code=404, detail="Session not found")
    
    except Exception as e:
        logger.error(f"Failed to delete session: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/privacy/status")
async def get_privacy_status():
    """Get privacy monitoring status."""
    try:
        network_monitor = NetworkMonitor()
        auditor = PrivacyAuditor(network_monitor)
        enforcer = PrivacyEnforcer(network_monitor, auditor)
        
        return {
            "network_monitoring": network_monitor.get_statistics(),
            "auditing": auditor.get_statistics(),
            "enforcement": enforcer.get_status(),
        }
    
    except Exception as e:
        logger.error(f"Failed to get privacy status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/privacy/audit", response_model=AuditResponse)
async def run_privacy_audit(days: int = 7):
    """Run a privacy audit."""
    try:
        auditor = PrivacyAuditor()
        
        report = auditor.run_audit(days=days)
        
        return AuditResponse(
            success=True,
            compliance_score=report["summary"]["compliance_score"],
            violations_count=report["summary"]["total_violations"],
            recommendations=report["recommendations"]
        )
    
    except Exception as e:
        logger.error(f"Privacy audit failed: {e}")
        return AuditResponse(
            success=False,
            compliance_score=0,
            violations_count=0,
            recommendations=[],
            error=str(e)
        )

@router.post("/privacy/start-monitoring")
async def start_privacy_monitoring():
    """Start privacy monitoring."""
    try:
        network_monitor = NetworkMonitor()
        enforcer = PrivacyEnforcer(network_monitor)
        
        monitor_started = network_monitor.start_monitoring()
        enforcement_started = enforcer.start_enforcement()
        
        return {
            "message": "Privacy monitoring started",
            "network_monitoring": monitor_started,
            "enforcement": enforcement_started,
        }
    
    except Exception as e:
        logger.error(f"Failed to start privacy monitoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/privacy/stop-monitoring")
async def stop_privacy_monitoring():
    """Stop privacy monitoring."""
    try:
        network_monitor = NetworkMonitor()
        enforcer = PrivacyEnforcer(network_monitor)
        
        monitor_stopped = network_monitor.stop_monitoring()
        enforcement_stopped = enforcer.stop_enforcement()
        
        return {
            "message": "Privacy monitoring stopped",
            "network_monitoring": monitor_stopped,
            "enforcement": enforcement_stopped,
        }
    
    except Exception as e:
        logger.error(f"Failed to stop privacy monitoring: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/lemonade/status")
async def get_lemonade_status():
    """Get Lemonade server status."""
    try:
        installer = LemonadeInstaller()
        
        return installer.get_info()
    
    except Exception as e:
        logger.error(f"Failed to get Lemonade status: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/lemonade/start")
async def start_lemonade():
    """Start Lemonade server."""
    try:
        installer = LemonadeInstaller()
        
        success = await installer.start()
        
        if success:
            return {"message": "Lemonade server started successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to start Lemonade server")
    
    except Exception as e:
        logger.error(f"Failed to start Lemonade: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/lemonade/stop")
async def stop_lemonade():
    """Stop Lemonade server."""
    try:
        installer = LemonadeInstaller()
        
        success = await installer.stop()
        
        if success:
            return {"message": "Lemonade server stopped successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to stop Lemonade server")
    
    except Exception as e:
        logger.error(f"Failed to stop Lemonade: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/lemonade/restart")
async def restart_lemonade():
    """Restart Lemonade server."""
    try:
        installer = LemonadeInstaller()
        
        success = await installer.restart()
        
        if success:
            return {"message": "Lemonade server restarted successfully"}
        else:
            raise HTTPException(status_code=500, detail="Failed to restart Lemonade server")
    
    except Exception as e:
        logger.error(f"Failed to restart Lemonade: {e}")
        raise HTTPException(status_code=500, detail=str(e))