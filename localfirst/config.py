"""Configuration management for LocalFirst AI."""

import os
import json
from pathlib import Path
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field

class Config(BaseModel):
    """Main configuration for LocalFirst AI."""
    
    # Lemonade server settings
    lemonade_host: str = Field(default="localhost", description="Lemonade server host")
    lemonade_port: int = Field(default=8080, description="Lemonade server port")
    lemonade_api_key: Optional[str] = Field(default=None, description="API key for Lemonade")
    
    # Model settings
    default_model: str = Field(default="gemma-4-e4b", description="Default model to use")
    fallback_model: str = Field(default="gemma-4-e2b", description="Fallback model if default unavailable")
    full_model: str = Field(default="gemma-4-31b", description="Full-featured model for complex tasks")
    
    # Agent settings
    max_turns: int = Field(default=20, description="Maximum conversation turns")
    temperature: float = Field(default=0.7, description="Model temperature")
    max_tokens: int = Field(default=2048, description="Maximum tokens per response")
    
    # Privacy settings
    network_monitoring: bool = Field(default=True, description="Enable network monitoring")
    data_retention_days: int = Field(default=30, description="Days to retain conversation data")
    audit_mode: bool = Field(default=False, description="Enable detailed privacy auditing")
    
    # Dashboard settings
    dashboard_host: str = Field(default="localhost", description="Dashboard host")
    dashboard_port: int = Field(default=8000, description="Dashboard port")
    
    # Database settings
    db_path: Path = Field(default_factory=lambda: get_data_dir() / "localfirst.db")
    
    @property
    def lemonade_base_url(self) -> str:
        """Get the base URL for Lemonade server."""
        return f"http://{self.lemonade_host}:{self.lemonade_port}"
    
    def save(self, path: Optional[Path] = None) -> None:
        """Save configuration to file."""
        if path is None:
            path = get_config_file()
        
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(self.model_dump(), f, indent=2, default=str)
    
    @classmethod
    def load(cls, path: Optional[Path] = None) -> "Config":
        """Load configuration from file."""
        if path is None:
            path = get_config_file()
        
        if not path.exists():
            # Return default config
            config = cls()
            config.save(path)
            return config
        
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            return cls(**data)
        except Exception:
            # Return default config if loading fails
            return cls()

def get_app_dir() -> Path:
    """Get the application data directory."""
    if os.name == 'nt':  # Windows
        base_dir = Path(os.getenv('APPDATA', '~/.localfirst'))
    elif os.name == 'posix':  # Unix/Linux/macOS
        base_dir = Path(os.getenv('XDG_DATA_HOME', '~/.localfirst'))
    else:
        base_dir = Path('~/.localfirst')
    
    return base_dir.expanduser()

def get_data_dir() -> Path:
    """Get the data directory."""
    return get_app_dir() / "data"

def get_config_dir() -> Path:
    """Get the config directory."""
    return get_app_dir() / "config"

def get_config_file() -> Path:
    """Get the config file path."""
    return get_config_dir() / "config.json"

def get_models_dir() -> Path:
    """Get the models directory."""
    return get_app_dir() / "models"

def get_plugins_dir() -> Path:
    """Get the plugins directory."""
    return get_app_dir() / "plugins"

# Global config instance
_config: Optional[Config] = None

def get_config() -> Config:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = Config.load()
    return _config

def reload_config() -> Config:
    """Reload the configuration from file."""
    global _config
    _config = Config.load()
    return _config