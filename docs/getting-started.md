# Getting Started with LocalFirst AI

Welcome to LocalFirst AI! This guide will help you get up and running quickly with privacy-first AI agents powered by AMD Lemonade and Google Gemma 4.

## Prerequisites

- **Python 3.10+** - Check with `python --version`
- **AMD GPU/NPU** - For optimal performance (CPU fallback available)
- **4GB+ RAM** - For model inference
- **10GB+ disk space** - For models and dependencies

## Installation

### Quick Install

```bash
pip install localfirst-ai
```

### Development Install

```bash
git clone https://github.com/VMaroon95/LocalFirstAI.git
cd LocalFirstAI
pip install -e .[dev]
```

## Initial Setup

LocalFirst AI includes an interactive setup wizard that automatically configures everything:

```bash
localfirst setup
```

This will:

1. **Detect Hardware** - Scan for AMD GPUs/NPUs and recommend settings
2. **Install Lemonade** - Download and configure AMD Lemonade server
3. **Download Models** - Get the recommended Gemma 4 model (~3-8GB)
4. **Start Services** - Launch the local inference server
5. **Test Connection** - Verify everything is working

### Manual Setup (Advanced)

If you prefer manual configuration:

```bash
# Check hardware compatibility
localfirst hardware-info

# Install and configure Lemonade
localfirst setup lemonade

# Download a specific model
localfirst models download gemma-4-9b-it

# Start the inference server
localfirst server start
```

## Your First Chat

Once setup is complete, start an interactive chat session:

```bash
localfirst chat
```

Try some example prompts:
- "What's the weather like?" (if you have weather tools)
- "List the files in my current directory"
- "Help me write a Python function to sort a list"
- "Explain quantum computing in simple terms"

### Chat Commands

While in chat mode, you can use these commands:

- `/help` - Show available commands
- `/clear` - Clear conversation history
- `/save [filename]` - Save conversation to file
- `/load [filename]` - Load previous conversation
- `/tools` - List available tools
- `/quit` - Exit chat

## Your First Agent Task

LocalFirst AI agents can perform complex tasks autonomously. Try these examples:

### File Analysis
```bash
localfirst agent run "analyze all Python files in this directory and create a summary report"
```

### Research Task
```bash
localfirst agent run "research the latest developments in quantum computing and write a 500-word summary"
```

### Code Generation
```bash
localfirst agent run "create a Python web scraper for extracting article titles from news websites"
```

### System Administration
```bash
localfirst agent run "check system health, analyze log files, and recommend optimizations"
```

## Web Dashboard

LocalFirst AI includes a beautiful web dashboard for monitoring and management:

```bash
# Start the dashboard
localfirst dashboard start

# Or start on a custom port
localfirst dashboard start --port 8080
```

Then open http://localhost:3000 in your browser.

### Dashboard Features

- **Chat Interface** - Web-based chat with your AI agent
- **Task History** - View and replay previous agent tasks
- **System Monitoring** - Real-time privacy and performance metrics
- **Plugin Management** - Install, configure, and manage plugins
- **Model Management** - Download, switch, and monitor models
- **Privacy Audit** - View network activity and privacy compliance

## Configuration

LocalFirst AI stores configuration in `~/.localfirst/`:

```
~/.localfirst/
├── config.yaml          # Main configuration
├── models/              # Downloaded models
├── plugins/             # Installed plugins
├── logs/                # Application logs
└── data/                # Agent memory and history
```

### Key Configuration Options

Edit `~/.localfirst/config.yaml`:

```yaml
# Inference settings
inference:
  provider: "lemonade"           # AMD Lemonade
  model: "gemma-4-9b-it"         # Default model
  max_tokens: 4096               # Response length
  temperature: 0.7               # Creativity (0-1)

# Privacy settings
privacy:
  network_monitoring: true       # Monitor network calls
  audit_logging: true           # Log privacy events
  strict_mode: false            # Block all external calls

# Agent settings
agents:
  default_tools: ["file_ops", "web", "calculator"]
  memory_persistence: true       # Remember across sessions
  max_context_length: 16384      # Context window

# Dashboard settings
dashboard:
  host: "127.0.0.1"
  port: 3000
  auth_enabled: false           # Enable basic auth
```

## Common Commands

Here's a quick reference of the most useful commands:

```bash
# Chat and agents
localfirst chat                          # Interactive chat
localfirst agent run "task description"  # Run agent task
localfirst agent list                    # Show agent history

# Server management
localfirst server start                  # Start inference server
localfirst server stop                   # Stop server
localfirst server status                 # Check server status
localfirst server restart                # Restart server

# Models
localfirst models list                    # List available models
localfirst models download <name>         # Download a model
localfirst models switch <name>           # Switch active model

# System
localfirst hardware-info                 # Check hardware compatibility
localfirst privacy audit                 # Run privacy audit
localfirst logs view                     # View recent logs

# Dashboard
localfirst dashboard start               # Start web dashboard
localfirst dashboard stop                # Stop dashboard
```

## Next Steps

Now that you're up and running:

1. **Explore the [Architecture](./architecture.md)** - Learn how LocalFirst AI works
2. **Create Custom [Plugins](./plugins.md)** - Extend functionality with your own tools
3. **Read the [Contributing Guide](../CONTRIBUTING.md)** - Help improve LocalFirst AI
4. **Join the Community** - Share tips and get help

## Troubleshooting

### Common Issues

**"AMD Lemonade not found"**
```bash
localfirst setup lemonade --force
```

**"Model download failed"**
```bash
localfirst models download --retry gemma-4-9b-it
```

**"Server won't start"**
```bash
localfirst server diagnose
localfirst logs view --level error
```

**"Permission denied on plugin installation"**
```bash
sudo chown -R $USER ~/.localfirst/
```

### Getting Help

- Check logs: `localfirst logs view`
- Run diagnostics: `localfirst diagnose`
- Hardware info: `localfirst hardware-info`
- Privacy audit: `localfirst privacy audit`

### Performance Tips

1. **Use AMD GPU/NPU** - 10-50x faster than CPU inference
2. **Adjust model size** - Smaller models for faster responses
3. **Tune memory settings** - Increase `max_context_length` for complex tasks
4. **Enable caching** - Set `cache_responses: true` in config

Happy AI-ing! 🍋✨