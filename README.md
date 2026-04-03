# LocalFirst AI 🍋

**Privacy-first AI agent framework with local inference via AMD Lemonade and Google Gemma 4**

LocalFirst AI is a comprehensive CLI and web dashboard that orchestrates AMD Lemonade as the local inference backend with Google Gemma 4 as the default model, providing a complete agent framework for privacy-first AI applications — all running 100% locally on your machine.

## ⭐ Why LocalFirst?

- **🔒 Complete Privacy**: All processing happens locally — no data ever leaves your machine
- **🚀 Zero Dependencies**: No external API calls, no telemetry, no cloud services
- **🧠 Advanced AI**: Powered by Google's latest Gemma 4 models with native function calling
- **⚡ High Performance**: AMD Lemonade provides optimized inference on GPU/NPU hardware
- **🛡️ Privacy Auditing**: Built-in network monitoring and privacy compliance checking
- **🔧 Developer Friendly**: Rich CLI, web dashboard, and extensible plugin system

## 🚀 Quick Start

### 1. Installation

```bash
pip install localfirst-ai
```

### 2. Setup

Run the interactive setup to install and configure everything:

```bash
localfirst setup
```

This will:
- Detect your hardware and recommend optimal settings
- Install AMD Lemonade server automatically
- Download the recommended Gemma 4 model
- Start the local inference server

### 3. Start Using LocalFirst AI

**Interactive Chat:**
```bash
localfirst chat
```

**Run Agent Tasks:**
```bash
localfirst agent run "analyze the logs in /var/log and summarize any errors"
localfirst agent run "create a Python script that sorts files by size"
localfirst agent run "research the latest developments in AI and write a summary"
```

**Web Dashboard:**
```bash
localfirst serve
```
Then open http://localhost:8000 in your browser.

**Check System Status:**
```bash
localfirst status
```

## 🏗️ Architecture

LocalFirst AI consists of several key components:

### 1. AMD Lemonade Integration
- **Auto-detection and installation** of Lemonade server
- **Hardware optimization** for AMD GPUs and NPUs
- **OpenAI-compatible API** for seamless integration
- **Model management** with automatic downloading and caching

### 2. Agent Framework
- **Intelligent planning** and task decomposition
- **Function calling** with 20+ built-in tools
- **SQLite-based memory** for conversation persistence
- **Error handling** and adaptive replanning

### 3. Privacy Layer
- **Network monitoring** to detect external connections
- **Data flow auditing** for compliance tracking
- **Real-time enforcement** of privacy policies
- **Zero-telemetry guarantee**

### 4. Web Dashboard
- **Real-time status** monitoring
- **Interactive chat** interface
- **Model management** UI
- **Privacy audit** reports

### 5. Plugin System
- **YAML-based** tool definitions
- **Custom tools** and extensions
- **Security sandboxing**

## 🔧 Commands Reference

### Core Commands

```bash
# Setup and configuration
localfirst setup                    # Initial setup
localfirst status                   # System health check

# Interactive modes
localfirst chat                     # Start chat session
localfirst serve                    # Web dashboard

# Agent operations  
localfirst agent run "task"         # Run agent task
localfirst agent run --interactive  # Interactive agent mode
```

### Model Management

```bash
localfirst models list              # List available models
localfirst models pull gemma-4-e4b  # Download a model
localfirst models remove gemma-4-e2b # Remove a model
```

### Privacy & Security

```bash
localfirst audit                    # Run privacy audit
localfirst audit --days 30          # Audit last 30 days
localfirst audit --output report.json # Save detailed report
```

## 🤖 Available Models

LocalFirst AI supports the full Gemma 4 model family:

- **gemma-4-e2b** (2B) - Ultra-efficient, perfect for laptops
- **gemma-4-e4b** (4B) - Balanced performance/efficiency *(default)*
- **gemma-4-26b** (26B MoE) - Advanced reasoning capabilities  
- **gemma-4-31b** (31B) - Full-featured with thinking mode

The setup automatically selects the best model for your hardware.

## 🛠️ Built-in Tools

LocalFirst AI agents have access to these tools:

- **📁 File Operations**: Read, write, list files and directories
- **💻 Shell Execution**: Run system commands safely  
- **🌐 Web Access**: Search and fetch web content
- **🧮 Calculator**: Advanced mathematical computations
- **⚙️ Code Execution**: Run Python, JavaScript, and other languages
- **🔍 Text Processing**: Search, parse, and analyze text

## 🔒 Privacy Features

### Network Monitoring
- Tracks all network connections in real-time
- Blocks unauthorized external communications
- Whitelists only essential local services

### Data Flow Auditing
- Logs all data access and transfers
- Classifies data sensitivity levels
- Generates compliance reports

### Privacy Enforcement
- Real-time policy violations detection
- Automatic blocking of suspicious activity
- Emergency privacy shutdown capabilities

## 📊 Web Dashboard

Access the web dashboard at `http://localhost:8000` to:

- **Monitor system status** and health
- **Chat with AI agents** interactively
- **Manage models** and downloads
- **View privacy reports** and metrics
- **Configure settings** and preferences

## 🔌 Plugin Development

Create custom tools using YAML definitions:

```yaml
# plugins/my_tool.yaml
name: "custom_search"
description: "Search files with custom logic"

tool:
  name: "custom_search"
  description: "Advanced file searching"
  parameters:
    - name: "query"
      type: "string"
      required: true
    - name: "path"  
      type: "string"
      required: true

  implementation:
    type: "shell_command"
    command: "find {{ path }} -name '*{{ query }}*'"
```

## 🏗️ Development Setup

For development and contribution:

```bash
# Clone repository
git clone https://github.com/VMaroon95/LocalFirstAI
cd LocalFirstAI

# Install in development mode
pip install -e .

# Install development dependencies
pip install -e .[dev]

# Run tests
pytest tests/

# Code formatting
black localfirst/
ruff check localfirst/
```

## 🔧 Configuration

LocalFirst AI stores configuration in `~/.localfirst/config/config.json`:

```json
{
  "lemonade_host": "localhost",
  "lemonade_port": 8080,
  "default_model": "gemma-4-e4b",
  "max_tokens": 2048,
  "temperature": 0.7,
  "network_monitoring": true,
  "data_retention_days": 30
}
```

## 🔍 Troubleshooting

### Lemonade Server Issues
```bash
# Check if Lemonade is running
localfirst status

# Restart Lemonade  
localfirst setup --force

# Check logs
tail -f ~/.localfirst/logs/localfirst.log
```

### Model Download Problems
```bash
# Check available space
df -h

# Retry model download
localfirst models pull gemma-4-e4b

# Use smaller model if needed
localfirst models pull gemma-4-e2b
```

### Privacy Monitoring
```bash
# Run privacy audit
localfirst audit

# Check network activity
localfirst status | grep -A5 "Privacy"
```

## 🤝 Contributing

We welcome contributions! Please see our [Contributing Guide](CONTRIBUTING.md) for details.

### Areas for Contribution
- Additional tool implementations
- Plugin system enhancements
- Privacy monitoring improvements
- Documentation and tutorials
- Hardware optimization

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **AMD** for the excellent Lemonade inference server
- **Google** for the powerful Gemma 4 model family
- **The open-source community** for the amazing tools and libraries

## 📞 Support

- **Issues**: [GitHub Issues](https://github.com/VMaroon95/LocalFirstAI/issues)
- **Discussions**: [GitHub Discussions](https://github.com/VMaroon95/LocalFirstAI/discussions)
- **Documentation**: [Full Documentation](https://localfirst-ai.readthedocs.io)

---

**LocalFirst AI** - *AI that respects your privacy* 🔒