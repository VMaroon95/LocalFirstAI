"""Model management for Lemonade server."""

from typing import Dict, Any, List, Optional, Set
from pydantic import BaseModel
from datetime import datetime
import asyncio

from .client import LemonadeClient, LemonadeConnectionError
from ..config import get_config
from ..utils.logger import get_logger, log_lemonade_event, log_success, log_error
from ..utils.hardware import get_optimal_model_config

logger = get_logger(__name__)

class ModelInfo(BaseModel):
    """Information about a model."""
    id: str
    name: str
    size_mb: Optional[int] = None
    type: str = "text"  # text, multimodal, embedding, etc.
    capabilities: List[str] = []  # chat, function_calling, vision, etc.
    description: Optional[str] = None
    installed: bool = False
    created: Optional[datetime] = None

# Gemma 4 model definitions
GEMMA_4_MODELS = {
    "gemma-4-e2b": ModelInfo(
        id="gemma-4-e2b",
        name="Gemma 4 E2B",
        size_mb=2000,  # ~2GB
        type="multimodal",
        capabilities=["chat", "function_calling", "vision"],
        description="Efficient 2B parameter model optimized for local inference",
    ),
    "gemma-4-e4b": ModelInfo(
        id="gemma-4-e4b", 
        name="Gemma 4 E4B",
        size_mb=4000,  # ~4GB
        type="multimodal",
        capabilities=["chat", "function_calling", "vision"],
        description="Balanced 4B parameter model with good performance/efficiency",
    ),
    "gemma-4-26b": ModelInfo(
        id="gemma-4-26b",
        name="Gemma 4 26B MoE",
        size_mb=20000,  # ~20GB
        type="multimodal", 
        capabilities=["chat", "function_calling", "vision", "advanced_reasoning"],
        description="Mixture of Experts 26B parameter model for complex tasks",
    ),
    "gemma-4-31b": ModelInfo(
        id="gemma-4-31b",
        name="Gemma 4 31B IT Thinking",
        size_mb=30000,  # ~30GB
        type="multimodal",
        capabilities=["chat", "function_calling", "vision", "thinking", "advanced_reasoning"],
        description="Full-featured 31B parameter model with thinking mode",
    ),
}

# Model aliases for easier access
MODEL_ALIASES = {
    "default": "gemma-4-e4b",
    "efficient": "gemma-4-e2b", 
    "balanced": "gemma-4-e4b",
    "full": "gemma-4-31b",
    "thinking": "gemma-4-31b",
    "moe": "gemma-4-26b",
}

class ModelManager:
    """Manages models for Lemonade server."""
    
    def __init__(self, client: Optional[LemonadeClient] = None):
        """Initialize the model manager."""
        self.client = client
        self.config = get_config()
        
        # Cache for model information
        self._models_cache: Dict[str, ModelInfo] = {}
        self._cache_timestamp: Optional[datetime] = None
        self._cache_ttl = 60  # Cache for 60 seconds
    
    async def _get_client(self) -> LemonadeClient:
        """Get or create a Lemonade client."""
        if self.client is None:
            self.client = LemonadeClient()
        return self.client
    
    async def _refresh_cache(self, force: bool = False) -> None:
        """Refresh the models cache."""
        now = datetime.now()
        
        if (not force and 
            self._cache_timestamp and 
            (now - self._cache_timestamp).seconds < self._cache_ttl):
            return
        
        try:
            client = await self._get_client()
            async with client:
                lemonade_models = await client.get_models()
                
                # Update cache with server models
                self._models_cache = {}
                for model_data in lemonade_models:
                    model_id = model_data.get("id", model_data.get("name", "unknown"))
                    
                    # Use our predefined model info if available
                    if model_id in GEMMA_4_MODELS:
                        model_info = GEMMA_4_MODELS[model_id].model_copy()
                        model_info.installed = True
                    else:
                        # Create model info from server data
                        model_info = ModelInfo(
                            id=model_id,
                            name=model_data.get("object", model_id),
                            installed=True,
                            capabilities=["chat"],  # Default assumption
                        )
                    
                    self._models_cache[model_id] = model_info
                
                # Add uninstalled known models
                for model_id, model_info in GEMMA_4_MODELS.items():
                    if model_id not in self._models_cache:
                        uninstalled_model = model_info.model_copy()
                        uninstalled_model.installed = False
                        self._models_cache[model_id] = uninstalled_model
                
                self._cache_timestamp = now
                
        except LemonadeConnectionError:
            # If we can't connect, just use the predefined models
            logger.debug("Could not connect to Lemonade for model list, using predefined models")
            self._models_cache = {
                model_id: model_info.model_copy(update={"installed": False})
                for model_id, model_info in GEMMA_4_MODELS.items()
            }
            self._cache_timestamp = now
    
    async def list_models(self, force_refresh: bool = False) -> List[ModelInfo]:
        """List all available models."""
        await self._refresh_cache(force=force_refresh)
        return list(self._models_cache.values())
    
    async def get_model(self, model_id: str) -> Optional[ModelInfo]:
        """Get information about a specific model."""
        # Check for aliases
        if model_id in MODEL_ALIASES:
            model_id = MODEL_ALIASES[model_id]
        
        await self._refresh_cache()
        return self._models_cache.get(model_id)
    
    async def list_installed_models(self) -> List[ModelInfo]:
        """List only installed models."""
        models = await self.list_models()
        return [model for model in models if model.installed]
    
    async def list_available_models(self) -> List[ModelInfo]:
        """List models available for download."""
        models = await self.list_models()
        return [model for model in models if not model.installed]
    
    async def download_model(self, model_id: str, progress_callback: Optional[callable] = None) -> bool:
        """Download a model."""
        # Check for aliases
        if model_id in MODEL_ALIASES:
            model_id = MODEL_ALIASES[model_id]
        
        model_info = await self.get_model(model_id)
        if not model_info:
            log_error(f"Unknown model: {model_id}")
            return False
        
        if model_info.installed:
            log_success(f"Model {model_id} is already installed")
            return True
        
        try:
            client = await self._get_client()
            async with client:
                log_lemonade_event(f"Downloading model: {model_id}")
                success = await client.download_model(model_id, progress_callback)
                
                if success:
                    log_success(f"Model {model_id} downloaded successfully")
                    # Force cache refresh
                    await self._refresh_cache(force=True)
                    return True
                else:
                    log_error(f"Failed to download model: {model_id}")
                    return False
        
        except Exception as e:
            log_error(f"Error downloading model {model_id}: {e}")
            logger.exception(f"Model download error: {model_id}")
            return False
    
    async def remove_model(self, model_id: str) -> bool:
        """Remove a model."""
        # Check for aliases
        if model_id in MODEL_ALIASES:
            model_id = MODEL_ALIASES[model_id]
        
        model_info = await self.get_model(model_id)
        if not model_info:
            log_error(f"Unknown model: {model_id}")
            return False
        
        if not model_info.installed:
            log_error(f"Model {model_id} is not installed")
            return False
        
        try:
            client = await self._get_client()
            async with client:
                log_lemonade_event(f"Removing model: {model_id}")
                success = await client.delete_model(model_id)
                
                if success:
                    log_success(f"Model {model_id} removed successfully")
                    # Force cache refresh
                    await self._refresh_cache(force=True)
                    return True
                else:
                    log_error(f"Failed to remove model: {model_id}")
                    return False
        
        except Exception as e:
            log_error(f"Error removing model {model_id}: {e}")
            logger.exception(f"Model removal error: {model_id}")
            return False
    
    async def get_recommended_model(self) -> str:
        """Get the recommended model based on hardware."""
        hardware_config = get_optimal_model_config()
        recommended = hardware_config.get("recommended_model", "gemma-4-e4b")
        
        # Check if the recommended model is available
        model_info = await self.get_model(recommended)
        if model_info and model_info.installed:
            return recommended
        
        # Fall back to any installed model
        installed_models = await self.list_installed_models()
        if installed_models:
            return installed_models[0].id
        
        # If no models are installed, return the default
        return self.config.default_model
    
    async def ensure_default_model(self) -> bool:
        """Ensure that a default model is available."""
        # Try to get the configured default model
        default_model = await self.get_model(self.config.default_model)
        if default_model and default_model.installed:
            return True
        
        # Try the recommended model
        recommended_model = get_optimal_model_config().get("recommended_model")
        if recommended_model:
            model_info = await self.get_model(recommended_model)
            if model_info and model_info.installed:
                return True
            
            # Try to download the recommended model
            log_lemonade_event(f"Downloading recommended model: {recommended_model}")
            if await self.download_model(recommended_model):
                return True
        
        # Fall back to the most efficient model
        if await self.download_model("gemma-4-e2b"):
            return True
        
        log_error("Could not ensure any default model is available")
        return False
    
    def get_model_size_estimate(self, model_id: str) -> Optional[int]:
        """Get estimated model size in MB."""
        if model_id in MODEL_ALIASES:
            model_id = MODEL_ALIASES[model_id]
        
        if model_id in GEMMA_4_MODELS:
            return GEMMA_4_MODELS[model_id].size_mb
        
        return None
    
    def get_model_capabilities(self, model_id: str) -> List[str]:
        """Get model capabilities."""
        if model_id in MODEL_ALIASES:
            model_id = MODEL_ALIASES[model_id]
        
        if model_id in GEMMA_4_MODELS:
            return GEMMA_4_MODELS[model_id].capabilities
        
        return ["chat"]  # Default assumption
    
    async def validate_model(self, model_id: str) -> bool:
        """Validate that a model exists and is usable."""
        try:
            client = await self._get_client()
            async with client:
                # Try to get model info from server
                model_data = await client.model_info(model_id)
                return model_data is not None
        
        except Exception:
            # If we can't validate via server, check our known models
            return model_id in GEMMA_4_MODELS or model_id in MODEL_ALIASES
    
    async def get_model_status_summary(self) -> Dict[str, Any]:
        """Get a summary of model status."""
        models = await self.list_models()
        installed_count = sum(1 for m in models if m.installed)
        total_size_mb = sum(m.size_mb or 0 for m in models if m.installed and m.size_mb)
        
        return {
            "total_models": len(models),
            "installed_models": installed_count,
            "available_models": len(models) - installed_count,
            "total_size_mb": total_size_mb,
            "total_size_gb": round(total_size_mb / 1024, 2),
            "recommended_model": await self.get_recommended_model(),
        }