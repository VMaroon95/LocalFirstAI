"""Tests for LocalFirst AI CLI."""

import pytest
from click.testing import CliRunner

from localfirst.cli import cli

def test_cli_help():
    """Test that CLI shows help."""
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])
    
    assert result.exit_code == 0
    assert "LocalFirst AI" in result.output
    assert "Privacy-first AI agent framework" in result.output

def test_status_command_exists():
    """Test that status command exists."""
    runner = CliRunner()
    result = runner.invoke(cli, ["status", "--help"])
    
    assert result.exit_code == 0
    assert "Show system status" in result.output

def test_setup_command_exists():
    """Test that setup command exists."""
    runner = CliRunner()
    result = runner.invoke(cli, ["setup", "--help"])
    
    assert result.exit_code == 0
    assert "Install and configure" in result.output

def test_chat_command_exists():
    """Test that chat command exists."""
    runner = CliRunner()
    result = runner.invoke(cli, ["chat", "--help"])
    
    assert result.exit_code == 0
    assert "Start an interactive chat" in result.output

def test_agent_commands_exist():
    """Test that agent subcommands exist."""
    runner = CliRunner()
    result = runner.invoke(cli, ["agent", "--help"])
    
    assert result.exit_code == 0
    assert "Agent management" in result.output
    
    # Test agent run command
    result = runner.invoke(cli, ["agent", "run", "--help"])
    assert result.exit_code == 0
    assert "Run an agent to complete" in result.output

def test_models_commands_exist():
    """Test that models subcommands exist."""
    runner = CliRunner()
    result = runner.invoke(cli, ["models", "--help"])
    
    assert result.exit_code == 0
    assert "Model management" in result.output
    
    # Test models list command
    result = runner.invoke(cli, ["models", "list", "--help"])
    assert result.exit_code == 0

def test_serve_command_exists():
    """Test that serve command exists."""
    runner = CliRunner()
    result = runner.invoke(cli, ["serve", "--help"])
    
    assert result.exit_code == 0
    assert "Start the web dashboard" in result.output

def test_audit_command_exists():
    """Test that audit command exists."""
    runner = CliRunner()
    result = runner.invoke(cli, ["audit", "--help"])
    
    assert result.exit_code == 0
    assert "Run privacy audit" in result.output

if __name__ == "__main__":
    pytest.main([__file__])