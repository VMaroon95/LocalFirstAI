"""Lemonade server client for LocalFirst AI."""

import asyncio
import httpx
from typing import Dict, Any, List, Optional, AsyncGenerator
import json
from pydantic import BaseModel

from ..config import get_config
from ..utils.logger import get_logger, log_lemonade_event

logger = get_logger(__name__)

class LemonadeError(Exception):
    """Base exception for Lemonade-related errors."""
    pass

class LemonadeConnectionError(LemonadeError):
    """Raised when unable to connect to Lemonade server."""
    pass

class LemonadeAPIError(LemonadeError):
    """Raised when Lemonade API returns an error."""
    pass

class ChatMessage(BaseModel):
    """A chat message in OpenAI format."""
    role: str  # "system", "user", "assistant", "function"
    content: str
    name: Optional[str] = None
    function_call: Optional[Dict[str, Any]] = None

class ChatCompletion(BaseModel):
    """Chat completion request."""
    model: str
    messages: List[ChatMessage]
    max_tokens: Optional[int] = None
    temperature: Optional[float] = None
    stream: bool = False
    functions: Optional[List[Dict[str, Any]]] = None
    function_call: Optional[str] = None

class LemonadeClient:
    """Client for communicating with AMD Lemonade server."""
    
    def __init__(self, base_url: Optional[str] = None, api_key: Optional[str] = None):
        """Initialize the Lemonade client."""
        config = get_config()
        self.base_url = base_url or config.lemonade_base_url
        self.api_key = api_key or config.lemonade_api_key
        self.timeout = 60.0
        
        # HTTP client will be created when needed
        self._client: Optional[httpx.AsyncClient] = None
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self._ensure_client()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def _ensure_client(self):
        """Ensure HTTP client is created."""
        if self._client is None:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers=headers,
            )
    
    async def is_healthy(self) -> bool:
        """Check if Lemonade server is healthy and responsive."""
        try:
            await self._ensure_client()
            response = await self._client.get("/health")
            return response.status_code == 200
        except Exception as e:
            logger.debug(f"Health check failed: {e}")
            return False
    
    async def get_models(self) -> List[Dict[str, Any]]:
        """Get list of available models from Lemonade."""
        try:
            await self._ensure_client()
            response = await self._client.get("/v1/models")
            response.raise_for_status()
            
            data = response.json()
            return data.get("data", [])
        
        except httpx.ConnectError:
            raise LemonadeConnectionError(f"Unable to connect to Lemonade server at {self.base_url}")
        except httpx.HTTPStatusError as e:
            raise LemonadeAPIError(f"API error: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise LemonadeError(f"Unexpected error: {e}")
    
    async def chat_completion(
        self,
        messages: List[ChatMessage],
        model: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        stream: bool = False,
        functions: Optional[List[Dict[str, Any]]] = None,
        function_call: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a chat completion."""
        config = get_config()
        
        request_data = {
            "model": model or config.default_model,
            "messages": [msg.model_dump(exclude_none=True) for msg in messages],
            "max_tokens": max_tokens or config.max_tokens,
            "temperature": temperature or config.temperature,
            "stream": stream,
        }
        
        if functions:
            request_data["functions"] = functions
        if function_call:
            request_data["function_call"] = function_call
        
        try:
            await self._ensure_client()
            
            if stream:
                return await self._stream_chat_completion(request_data)
            else:
                response = await self._client.post("/v1/chat/completions", json=request_data)
                response.raise_for_status()
                return response.json()
        
        except httpx.ConnectError:
            raise LemonadeConnectionError(f"Unable to connect to Lemonade server at {self.base_url}")
        except httpx.HTTPStatusError as e:
            raise LemonadeAPIError(f"API error: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise LemonadeError(f"Unexpected error: {e}")
    
    async def _stream_chat_completion(self, request_data: Dict[str, Any]) -> AsyncGenerator[Dict[str, Any], None]:
        """Handle streaming chat completion."""
        await self._ensure_client()
        
        async with self._client.stream(
            "POST", "/v1/chat/completions", json=request_data
        ) as response:
            response.raise_for_status()
            
            async for line in response.aiter_lines():
                if line.strip():
                    if line.startswith("data: "):
                        data_str = line[6:]  # Remove "data: " prefix
                        
                        if data_str == "[DONE]":
                            break
                        
                        try:
                            data = json.loads(data_str)
                            yield data
                        except json.JSONDecodeError:
                            continue
    
    async def list_models(self) -> List[str]:
        """Get a simple list of model names."""
        models = await self.get_models()
        return [model.get("id", model.get("name", "unknown")) for model in models]
    
    async def model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific model."""
        try:
            await self._ensure_client()
            response = await self._client.get(f"/v1/models/{model_name}")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return None
            raise LemonadeAPIError(f"API error: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise LemonadeError(f"Unexpected error: {e}")
    
    async def download_model(self, model_name: str, progress_callback: Optional[callable] = None) -> bool:
        """Download a model to Lemonade server."""
        try:
            await self._ensure_client()
            
            # Check if model is already available
            info = await self.model_info(model_name)
            if info:
                log_lemonade_event(f"Model {model_name} already available")
                return True
            
            # Start download
            log_lemonade_event(f"Starting download of {model_name}")
            response = await self._client.post(f"/v1/models/{model_name}/download")
            response.raise_for_status()
            
            # Poll for completion (simplified - real implementation would check download status)
            max_retries = 60  # 5 minutes with 5-second intervals
            for i in range(max_retries):
                await asyncio.sleep(5)
                info = await self.model_info(model_name)
                if info:
                    log_lemonade_event(f"Model {model_name} downloaded successfully")
                    return True
                
                if progress_callback:
                    progress_callback(i + 1, max_retries)
            
            return False
        
        except httpx.HTTPStatusError as e:
            raise LemonadeAPIError(f"Download failed: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise LemonadeError(f"Download error: {e}")
    
    async def delete_model(self, model_name: str) -> bool:
        """Delete a model from Lemonade server."""
        try:
            await self._ensure_client()
            response = await self._client.delete(f"/v1/models/{model_name}")
            response.raise_for_status()
            log_lemonade_event(f"Model {model_name} deleted")
            return True
        
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                return False  # Model doesn't exist
            raise LemonadeAPIError(f"Delete failed: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            raise LemonadeError(f"Delete error: {e}")
    
    async def server_status(self) -> Dict[str, Any]:
        """Get detailed server status information."""
        try:
            await self._ensure_client()
            response = await self._client.get("/v1/status")
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                # Fallback to basic health check
                healthy = await self.is_healthy()
                return {"status": "healthy" if healthy else "unhealthy", "details": "Basic health check"}
            raise LemonadeAPIError(f"Status check failed: {e.response.status_code} - {e.response.text}")
        except Exception as e:
            return {"status": "error", "error": str(e)}