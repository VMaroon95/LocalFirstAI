"""Command-line interface for LocalFirst AI."""

import asyncio
import json
import sys
from typing import Optional
import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from .config import get_config, reload_config
from .utils.logger import get_logger, console, log_success, log_error, log_info, log_agent_action
from .utils.hardware import get_hardware_summary, get_optimal_model_config
from .lemonade.installer import LemonadeInstaller, InstallationStatus
from .lemonade.client import LemonadeClient, LemonadeConnectionError
from .lemonade.models import ModelManager
from .agents.runner import AgentRunner
from .agents.memory import AgentMemory
from .privacy.monitor import NetworkMonitor
from .privacy.auditor import PrivacyAuditor
from .privacy.enforcer import PrivacyEnforcer

logger = get_logger(__name__)

# Global console for rich output
rich_console = Console()

@click.group()
@click.version_option()
def cli():
    """LocalFirst AI - Privacy-first AI agent framework with local inference."""
    pass

@cli.command()
@click.option("--force", is_flag=True, help="Force reinstallation")
@click.option("--skip-models", is_flag=True, help="Skip downloading default models")
def setup(force: bool = False, skip_models: bool = False):
    """Install and configure LocalFirst AI."""
    rich_console.print(Panel.fit("🚀 LocalFirst AI Setup", style="bold green"))
    
    asyncio.run(_setup_async(force, skip_models))

async def _setup_async(force: bool, skip_models: bool):
    """Async setup implementation."""
    try:
        # Show hardware information
        rich_console.print("\n[bold]Hardware Detection:[/bold]")
        hardware_summary = get_hardware_summary()
        rich_console.print(hardware_summary)
        
        # Get optimal configuration
        optimal_config = get_optimal_model_config()
        rich_console.print(f"\n[bold]Recommended Model:[/bold] {optimal_config['recommended_model']}")
        
        # Install Lemonade
        rich_console.print("\n[bold blue]Installing AMD Lemonade...[/bold blue]")
        installer = LemonadeInstaller()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=rich_console
        ) as progress:
            
            install_task = progress.add_task("Installing Lemonade server...", total=100)
            
            def progress_callback(percent):
                progress.update(install_task, completed=percent)
            
            success = await installer.install(force=force, progress_callback=progress_callback)
            
            if success:
                progress.update(install_task, completed=100)
                log_success("Lemonade installed successfully")
            else:
                log_error("Lemonade installation failed")
                return
        
        # Start Lemonade server
        rich_console.print("\n[bold blue]Starting Lemonade server...[/bold blue]")
        if await installer.start():
            log_success("Lemonade server started")
        else:
            log_error("Failed to start Lemonade server")
            return
        
        # Download models
        if not skip_models:
            rich_console.print("\n[bold blue]Setting up models...[/bold blue]")
            client = LemonadeClient()
            model_manager = ModelManager(client)
            
            recommended_model = optimal_config['recommended_model']
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=rich_console
            ) as progress:
                
                download_task = progress.add_task(f"Downloading {recommended_model}...", total=100)
                
                def model_progress_callback(current, total):
                    percent = (current / total) * 100 if total > 0 else 0
                    progress.update(download_task, completed=percent)
                
                success = await model_manager.download_model(
                    recommended_model,
                    progress_callback=model_progress_callback
                )
                
                if success:
                    progress.update(download_task, completed=100)
                    log_success(f"Model {recommended_model} downloaded successfully")
                else:
                    log_error(f"Failed to download model {recommended_model}")
        
        # Configuration
        rich_console.print("\n[bold blue]Updating configuration...[/bold blue]")
        config = get_config()
        config.default_model = optimal_config['recommended_model']
        config.save()
        
        rich_console.print(Panel.fit(
            "[bold green]✅ Setup Complete![/bold green]\n\n"
            "LocalFirst AI is now ready to use.\n\n"
            "Try these commands:\n"
            "• [cyan]localfirst status[/cyan] - Check system status\n"
            "• [cyan]localfirst chat[/cyan] - Start interactive chat\n"
            "• [cyan]localfirst agent run \"your task\"[/cyan] - Run an agent task",
            style="green"
        ))
    
    except Exception as e:
        log_error(f"Setup failed: {e}")
        logger.exception("Setup error")

@cli.command()
def status():
    """Show system status and health."""
    rich_console.print(Panel.fit("📊 LocalFirst AI Status", style="bold blue"))
    
    asyncio.run(_status_async())

async def _status_async():
    """Async status implementation."""
    try:
        # Hardware info
        table = Table(title="Hardware Information")
        table.add_column("Component", style="cyan")
        table.add_column("Details", style="green")
        
        hardware_summary = get_hardware_summary()
        for line in hardware_summary.split('\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                table.add_row(key.strip(), value.strip())
        
        rich_console.print(table)
        
        # Lemonade status
        installer = LemonadeInstaller()
        lemonade_status = installer.get_status()
        
        rich_console.print(f"\n[bold]Lemonade Server:[/bold]")
        rich_console.print(f"Status: {lemonade_status.value}")
        rich_console.print(f"Installed: {'✅' if installer.is_installed() else '❌'}")
        rich_console.print(f"Running: {'✅' if installer.is_running() else '❌'}")
        
        # Model status
        if installer.is_running():
            client = LemonadeClient()
            model_manager = ModelManager(client)
            
            try:
                async with client:
                    models = await model_manager.list_installed_models()
                    
                    rich_console.print(f"\n[bold]Available Models:[/bold]")
                    if models:
                        for model in models:
                            rich_console.print(f"• {model.name} ({model.id})")
                    else:
                        rich_console.print("No models installed")
                        
                    # Server status
                    server_status = await client.server_status()
                    rich_console.print(f"\n[bold]Server Status:[/bold] {server_status.get('status', 'unknown')}")
            
            except LemonadeConnectionError:
                rich_console.print("[red]Cannot connect to Lemonade server[/red]")
        
        # Memory status
        memory = AgentMemory()
        memory_stats = await memory.get_stats()
        
        rich_console.print(f"\n[bold]Memory & Storage:[/bold]")
        rich_console.print(f"Sessions: {memory_stats['session_count']}")
        rich_console.print(f"Messages: {memory_stats['message_count']}")
        rich_console.print(f"Database size: {memory_stats['db_size_mb']} MB")
        
        # Privacy status
        network_monitor = NetworkMonitor()
        privacy_stats = network_monitor.get_statistics()
        
        rich_console.print(f"\n[bold]Privacy & Security:[/bold]")
        rich_console.print(f"Network monitoring: {'✅' if privacy_stats['monitoring_active'] else '❌'}")
        rich_console.print(f"Active connections: {privacy_stats['active_connections']}")
        rich_console.print(f"Blocked connections: {privacy_stats['blocked_connections']}")
        
    except Exception as e:
        log_error(f"Status check failed: {e}")
        logger.exception("Status error")

@cli.command()
@click.option("--model", help="Model to use for chat")
@click.option("--session-id", help="Resume existing session")
def chat(model: Optional[str] = None, session_id: Optional[str] = None):
    """Start an interactive chat session."""
    rich_console.print(Panel.fit("💬 LocalFirst AI Chat", style="bold green"))
    
    asyncio.run(_chat_async(model, session_id))

async def _chat_async(model: Optional[str], session_id: Optional[str]):
    """Async chat implementation."""
    try:
        # Check if Lemonade is running
        installer = LemonadeInstaller()
        if not installer.is_running():
            log_error("Lemonade server is not running. Run 'localfirst setup' first.")
            return
        
        # Initialize client and agent
        client = LemonadeClient()
        runner = AgentRunner(client=client, model=model)
        
        rich_console.print("[dim]Type 'quit' or 'exit' to end the chat[/dim]")
        rich_console.print()
        
        current_session_id = session_id
        
        while True:
            try:
                # Get user input
                user_input = click.prompt("You", type=str, default="", show_default=False)
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    break
                
                if not user_input.strip():
                    continue
                
                # Show thinking indicator
                with Progress(
                    SpinnerColumn(),
                    TextColumn("Thinking..."),
                    console=rich_console
                ) as progress:
                    thinking_task = progress.add_task("Processing...", total=None)
                    
                    # Run agent
                    result = await runner.run_agent(
                        goal=user_input,
                        session_id=current_session_id,
                        interactive=True
                    )
                    
                    progress.remove_task(thinking_task)
                
                # Show response
                if result.get("success"):
                    current_session_id = result.get("session_id")
                    
                    # Extract response from results
                    results = result.get("results", [])
                    if results:
                        last_result = results[-1]
                        result_data = last_result.get("result", {}).get("data")
                        
                        if isinstance(result_data, dict) and "stdout" in result_data:
                            rich_console.print(f"[bold blue]Assistant:[/bold blue] {result_data['stdout']}")
                        elif isinstance(result_data, str):
                            rich_console.print(f"[bold blue]Assistant:[/bold blue] {result_data}")
                        else:
                            rich_console.print(f"[bold blue]Assistant:[/bold blue] Task completed successfully")
                    else:
                        rich_console.print(f"[bold blue]Assistant:[/bold blue] I've completed your request.")
                else:
                    error_msg = result.get("error", "Unknown error occurred")
                    rich_console.print(f"[red]Error: {error_msg}[/red]")
                
                rich_console.print()
            
            except KeyboardInterrupt:
                rich_console.print("\n[dim]Chat interrupted[/dim]")
                break
            except EOFError:
                break
        
        rich_console.print("[dim]Chat ended[/dim]")
    
    except Exception as e:
        log_error(f"Chat failed: {e}")
        logger.exception("Chat error")

@cli.group()
def agent():
    """Agent management commands."""
    pass

@agent.command()
@click.argument("task")
@click.option("--model", help="Model to use")
@click.option("--max-turns", type=int, help="Maximum turns")
@click.option("--interactive", is_flag=True, help="Interactive mode")
def run(task: str, model: Optional[str] = None, max_turns: Optional[int] = None, interactive: bool = False):
    """Run an agent to complete a task."""
    rich_console.print(Panel.fit(f"🤖 Agent Task: {task}", style="bold blue"))
    
    asyncio.run(_agent_run_async(task, model, max_turns, interactive))

async def _agent_run_async(task: str, model: Optional[str], max_turns: Optional[int], interactive: bool):
    """Async agent run implementation."""
    try:
        # Check if Lemonade is running
        installer = LemonadeInstaller()
        if not installer.is_running():
            log_error("Lemonade server is not running. Run 'localfirst setup' first.")
            return
        
        # Initialize agent
        client = LemonadeClient()
        runner = AgentRunner(client=client, model=model, max_turns=max_turns)
        
        # Progress tracking
        def progress_callback(message):
            rich_console.print(f"[dim]{message}[/dim]")
        
        # Run agent
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=rich_console
        ) as progress:
            agent_task = progress.add_task("Agent working...", total=None)
            
            result = await runner.run_agent(
                goal=task,
                interactive=interactive,
                progress_callback=progress_callback
            )
            
            progress.remove_task(agent_task)
        
        # Show results
        if result.get("success"):
            log_success("Agent task completed successfully!")
            
            # Show task summary
            plan = result.get("plan", {})
            rich_console.print(f"\nCompleted {result.get('tasks_completed', 0)} of {result.get('total_tasks', 0)} tasks")
            rich_console.print(f"Used {result.get('turns_used', 0)} turns")
            
            # Show detailed results if available
            results = result.get("results", [])
            if results:
                rich_console.print("\n[bold]Task Results:[/bold]")
                for i, task_result in enumerate(results, 1):
                    task_desc = task_result.get("task_description", f"Task {i}")
                    task_data = task_result.get("result", {}).get("data")
                    
                    if isinstance(task_data, dict) and "stdout" in task_data:
                        rich_console.print(f"{i}. {task_desc}: {task_data['stdout']}")
                    elif isinstance(task_data, str):
                        rich_console.print(f"{i}. {task_desc}: {task_data}")
                    else:
                        rich_console.print(f"{i}. {task_desc}: Completed")
        else:
            error_msg = result.get("error", "Unknown error")
            log_error(f"Agent task failed: {error_msg}")
    
    except Exception as e:
        log_error(f"Agent execution failed: {e}")
        logger.exception("Agent error")

@cli.group()
def models():
    """Model management commands."""
    pass

@models.command("list")
def models_list():
    """List available models."""
    asyncio.run(_models_list_async())

async def _models_list_async():
    """Async models list implementation."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        # Get all models
        all_models = await model_manager.list_models()
        
        # Create table
        table = Table(title="Available Models")
        table.add_column("Model ID", style="cyan")
        table.add_column("Name", style="white")
        table.add_column("Size", style="yellow")
        table.add_column("Status", style="green")
        table.add_column("Capabilities", style="blue")
        
        for model in all_models:
            status = "✅ Installed" if model.installed else "⬇️ Available"
            size = f"{model.size_mb} MB" if model.size_mb else "Unknown"
            capabilities = ", ".join(model.capabilities) if model.capabilities else "Standard"
            
            table.add_row(
                model.id,
                model.name,
                size,
                status,
                capabilities
            )
        
        rich_console.print(table)
        
        # Show recommended model
        recommended = await model_manager.get_recommended_model()
        rich_console.print(f"\n[bold]Recommended model:[/bold] {recommended}")
    
    except Exception as e:
        log_error(f"Failed to list models: {e}")

@models.command("pull")
@click.argument("model_id")
def models_pull(model_id: str):
    """Download a model."""
    asyncio.run(_models_pull_async(model_id))

async def _models_pull_async(model_id: str):
    """Async model pull implementation."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=rich_console
        ) as progress:
            download_task = progress.add_task(f"Downloading {model_id}...", total=100)
            
            def progress_callback(current, total):
                percent = (current / total) * 100 if total > 0 else 0
                progress.update(download_task, completed=percent)
            
            success = await model_manager.download_model(model_id, progress_callback)
            
            if success:
                progress.update(download_task, completed=100)
                log_success(f"Model {model_id} downloaded successfully")
            else:
                log_error(f"Failed to download model {model_id}")
    
    except Exception as e:
        log_error(f"Download failed: {e}")

@models.command("remove")
@click.argument("model_id")
@click.confirmation_option(prompt="Are you sure you want to remove this model?")
def models_remove(model_id: str):
    """Remove a model."""
    asyncio.run(_models_remove_async(model_id))

async def _models_remove_async(model_id: str):
    """Async model remove implementation."""
    try:
        client = LemonadeClient()
        model_manager = ModelManager(client)
        
        success = await model_manager.remove_model(model_id)
        
        if success:
            log_success(f"Model {model_id} removed successfully")
        else:
            log_error(f"Failed to remove model {model_id}")
    
    except Exception as e:
        log_error(f"Remove failed: {e}")

@cli.command()
@click.option("--host", default="localhost", help="Host to bind to")
@click.option("--port", default=8000, type=int, help="Port to bind to")
@click.option("--dev", is_flag=True, help="Development mode")
def serve(host: str, port: int, dev: bool):
    """Start the web dashboard."""
    rich_console.print(Panel.fit("🌐 Starting LocalFirst AI Dashboard", style="bold green"))
    
    try:
        # Import dashboard here to avoid startup overhead
        from .dashboard.app import create_app
        
        app = create_app()
        
        import uvicorn
        uvicorn.run(
            app, 
            host=host, 
            port=port, 
            reload=dev,
            log_level="info" if dev else "warning"
        )
    
    except ImportError:
        log_error("Dashboard dependencies not installed. Run 'pip install localfirst-ai[dashboard]'")
    except Exception as e:
        log_error(f"Failed to start dashboard: {e}")

@cli.command()
@click.option("--days", default=7, type=int, help="Days to audit")
@click.option("--output", help="Output file for audit report")
def audit(days: int, output: Optional[str]):
    """Run privacy audit."""
    rich_console.print(Panel.fit("🔍 Privacy Audit", style="bold magenta"))
    
    asyncio.run(_audit_async(days, output))

async def _audit_async(days: int, output: Optional[str]):
    """Async audit implementation."""
    try:
        auditor = PrivacyAuditor()
        
        with Progress(
            SpinnerColumn(),
            TextColumn("Running privacy audit..."),
            console=rich_console
        ) as progress:
            audit_task = progress.add_task("Auditing...", total=None)
            
            report = auditor.run_audit(days=days)
            
            progress.remove_task(audit_task)
        
        # Display summary
        summary = report["summary"]
        rich_console.print(f"\n[bold]Audit Summary (Last {days} days):[/bold]")
        rich_console.print(f"Data Flows: {summary['total_data_flows']}")
        rich_console.print(f"Violations: {summary['total_violations']}")
        rich_console.print(f"Critical: {summary['critical_violations']}")
        rich_console.print(f"Compliance Score: {summary['compliance_score']}%")
        
        # Show violations
        violations = report["violations"]
        if violations:
            rich_console.print(f"\n[bold red]Privacy Violations:[/bold red]")
            for violation in violations[:5]:  # Show first 5
                rich_console.print(f"• [{violation['severity']}] {violation['description']}")
            
            if len(violations) > 5:
                rich_console.print(f"... and {len(violations) - 5} more")
        
        # Save report if requested
        if output:
            with open(output, 'w') as f:
                json.dump(report, f, indent=2)
            log_success(f"Audit report saved to {output}")
    
    except Exception as e:
        log_error(f"Audit failed: {e}")

if __name__ == "__main__":
    cli()