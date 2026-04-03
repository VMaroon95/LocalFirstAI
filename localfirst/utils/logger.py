"""Logging utilities for LocalFirst AI."""

import logging
import sys
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.logging import RichHandler
from rich.theme import Theme

from ..config import get_app_dir

# Custom theme for LocalFirst AI
THEME = Theme({
    "info": "cyan",
    "warning": "yellow",
    "error": "red bold",
    "debug": "white dim",
    "success": "green bold",
    "agent": "blue bold",
    "privacy": "magenta bold",
    "lemonade": "yellow bold",
})

console = Console(theme=THEME)

def setup_logger(
    name: str,
    level: int = logging.INFO,
    log_file: Optional[Path] = None,
    rich_console: bool = True,
) -> logging.Logger:
    """Set up a logger with rich formatting."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # File handler
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    # Console handler with Rich
    if rich_console:
        console_handler = RichHandler(
            console=console,
            show_path=False,
            rich_tracebacks=True,
            tracebacks_show_locals=True,
        )
        console_handler.setFormatter(
            logging.Formatter(
                fmt="%(message)s",
                datefmt="[%X]",
            )
        )
        logger.addHandler(console_handler)
    else:
        # Standard console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    return logger

def get_logger(name: str, log_file: Optional[str] = None) -> logging.Logger:
    """Get a configured logger instance."""
    log_path = None
    if log_file:
        log_path = get_app_dir() / "logs" / log_file
    
    return setup_logger(name, log_file=log_path)

# Default logger
logger = get_logger("localfirst", "localfirst.log")

def log_agent_action(action: str, details: str = "") -> None:
    """Log an agent action with special formatting."""
    console.print(f"[agent]🤖 Agent:[/agent] {action}", style="agent")
    if details:
        console.print(f"   {details}", style="info")

def log_privacy_event(event: str, details: str = "") -> None:
    """Log a privacy-related event with special formatting."""
    console.print(f"[privacy]🔒 Privacy:[/privacy] {event}", style="privacy")
    if details:
        console.print(f"   {details}", style="info")

def log_lemonade_event(event: str, details: str = "") -> None:
    """Log a Lemonade-related event with special formatting."""
    console.print(f"[lemonade]🍋 Lemonade:[/lemonade] {event}", style="lemonade")
    if details:
        console.print(f"   {details}", style="info")

def log_success(message: str) -> None:
    """Log a success message."""
    console.print(f"✅ {message}", style="success")

def log_error(message: str) -> None:
    """Log an error message."""
    console.print(f"❌ {message}", style="error")

def log_warning(message: str) -> None:
    """Log a warning message."""
    console.print(f"⚠️  {message}", style="warning")

def log_info(message: str) -> None:
    """Log an info message."""
    console.print(f"ℹ️  {message}", style="info")