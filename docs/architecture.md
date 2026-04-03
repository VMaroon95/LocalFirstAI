# LocalFirst AI Architecture

LocalFirst AI is designed as a modular, privacy-first AI agent framework that keeps all processing local while providing enterprise-grade features. This document explains the core components and how they work together.

## Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   User Layer    │    │   Agent Layer   │    │ Inference Layer │
│                 │    │                 │    │                 │
│ • CLI Commands  │◄──►│ • Task Planner  │◄──►│ • AMD Lemonade  │
│ • Web Dashboard │    │ • Tool Runner   │    │ • Gemma 4 Model │
│ • REST API      │    │ • Memory Mgmt   │    │ • Local Cache   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
        ▲                        ▲                        ▲
        │                        │                        │
        ▼                        ▼                        ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Privacy Layer  │    │  Plugin System  │    │ Hardware Layer  │
│                 │    │                 │    │                 │
│ • Net Monitor   │    │ • YAML Plugins  │    │ • GPU Detection │
│ • Privacy Audit │    │ • Tool Registry │    │ • NPU Support   │
│ • Enforcement   │    │ • Hot Reload    │    │ • CPU Fallback  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

## Core Components

### 1. Lemonade Integration Layer

**Purpose**: Provides the bridge between LocalFirst AI and AMD's Lemonade inference server.

**Key Files**:
- `localfirst/lemonade/client.py` - HTTP client for Lemonade API
- `localfirst/lemonade/models.py` - Model management and downloading
- `localfirst/lemonade/server.py` - Local server lifecycle management

**Features**:
- Automatic Lemonade installation and configuration
- Model downloading and caching
- Hardware detection (GPU/NPU/CPU)
- Connection pooling and retry logic
- Graceful fallback to CPU inference

**Integration Flow**:
```python
# Example usage
async with LemonadeClient() as client:
    response = await client.generate(
        prompt="Hello, world!",
        model="gemma-4-9b-it",
        max_tokens=100
    )
```

### 2. Agent Framework

The agent system is the heart of LocalFirst AI, providing autonomous task execution capabilities.

#### Task Planner (`localfirst/agents/planner.py`)

**Responsibilities**:
- Break down complex user requests into executable steps
- Select appropriate tools for each step
- Handle task dependencies and error recovery
- Optimize execution order for efficiency

**Key Features**:
- Multi-step planning with lookahead
- Dynamic plan adjustment based on results
- Parallel task execution where possible
- Rollback capabilities for failed steps

#### Tool Runner (`localfirst/agents/runner.py`)

**Responsibilities**:
- Execute individual tools within the agent workflow
- Manage tool state and context
- Handle tool failures and retries
- Provide tool output validation

**Tool Categories**:
- **File Operations** (`tools/file_ops.py`) - Read, write, organize files
- **Web Tools** (`tools/web.py`) - HTTP requests, scraping, APIs
- **Shell Commands** (`tools/shell.py`) - System commands and scripts
- **Calculator** (`tools/calculator.py`) - Mathematical computations
- **Code Execution** (`tools/code_exec.py`) - Safe code execution sandbox

#### Memory Management (`localfirst/agents/memory.py`)

**Purpose**: Provides persistent and contextual memory for agents across sessions.

**Key Features**:
```python
class AgentMemory:
    def __init__(self, session_id: str):
        self.short_term = {}      # Current session context
        self.long_term = SQLite() # Persistent knowledge
        self.working = {}         # Task-specific memory
    
    def remember(self, key: str, value: Any, scope: str = "session")
    def recall(self, key: str, scope: str = "session") -> Any
    def forget(self, key: str, scope: str = "session")
    def search(self, query: str) -> List[MemoryItem]
```

**Memory Types**:
- **Short-term**: Current conversation context, temporary variables
- **Long-term**: User preferences, learned patterns, important facts  
- **Working**: Task execution state, intermediate results
- **Episodic**: Complete interaction histories for replay/analysis

### 3. Privacy Layer

LocalFirst AI's privacy-first design is enforced through multiple layers of protection.

#### Network Monitor (`localfirst/privacy/monitor.py`)

**Purpose**: Monitor and control all network activity to ensure data never leaves the machine.

**Features**:
- Real-time network traffic monitoring
- DNS request interception and filtering
- HTTP/HTTPS request inspection
- External API call blocking
- Whitelist management for approved services

```python
class NetworkMonitor:
    def __init__(self, strict_mode: bool = False):
        self.strict_mode = strict_mode
        self.whitelist = ["127.0.0.1", "localhost"]
        
    def monitor_request(self, url: str) -> bool:
        """Return True if request should be allowed"""
        if self.strict_mode:
            return self._is_whitelisted(url)
        return not self._is_sensitive_data(request)
```

#### Privacy Auditor (`localfirst/privacy/auditor.py`)

**Purpose**: Continuously audit system behavior and generate compliance reports.

**Features**:
- Data flow analysis
- External communication logging
- Privacy policy compliance checking
- Automated report generation
- Real-time violation alerts

#### Privacy Enforcer (`localfirst/privacy/enforcer.py`)

**Purpose**: Actively prevent privacy violations before they occur.

**Features**:
- Proactive request blocking
- Data sanitization and redaction
- Policy rule enforcement
- Quarantine suspicious operations

### 4. Web Dashboard

A modern web interface built with FastAPI and modern frontend technologies.

**Components**:
```
dashboard/
├── api/              # FastAPI backend
│   ├── routes/       # API endpoints
│   ├── middleware/   # CORS, auth, logging
│   └── schemas/      # Pydantic models
├── static/           # Frontend assets
│   ├── js/          # JavaScript components
│   ├── css/         # Stylesheets
│   └── templates/   # Jinja2 templates
└── websockets/      # Real-time features
```

**Key Features**:
- Real-time chat interface with streaming responses
- Task history and replay functionality
- System monitoring dashboards
- Plugin management interface
- Model switching and configuration
- Privacy audit visualization

**API Endpoints**:
```
POST   /api/chat          # Send chat message
GET    /api/tasks         # List agent tasks
POST   /api/tasks/run     # Execute new task
GET    /api/system/status # System health
GET    /api/privacy/audit # Privacy report
WS     /ws/chat          # WebSocket chat
WS     /ws/system        # System updates
```

### 5. Plugin System

LocalFirst AI's plugin system allows easy extension with custom tools and capabilities.

#### Plugin Architecture

**Plugin Types**:
- **YAML Plugins** - Declarative tool definitions
- **Python Plugins** - Advanced programmatic tools
- **Shell Plugins** - System command wrappers
- **API Plugins** - External service integrations

#### YAML Plugin Structure

```yaml
name: "tool_name"
description: "Tool description"
version: "1.0.0"

tool:
  parameters:
    - name: "param1"
      type: "string"
      required: true
  
  implementation:
    type: "shell_command"
    command: "echo {{ param1 }}"
  
  security:
    allowed_paths: ["/home/*"]
    permissions: ["file_read"]
```

#### Plugin Loader (`localfirst/plugins/loader.py`)

**Responsibilities**:
- Discover and load plugins from directories
- Validate plugin definitions and security
- Register tools with the agent framework
- Handle plugin dependencies and conflicts
- Support hot-reloading for development

### 6. Hardware Abstraction Layer

LocalFirst AI automatically detects and optimizes for available hardware.

#### Hardware Detection (`localfirst/utils/hardware.py`)

```python
class HardwareDetector:
    def detect_compute_units(self) -> List[ComputeUnit]:
        """Detect available GPUs, NPUs, and CPU capabilities"""
        
    def get_optimal_config(self) -> HardwareConfig:
        """Return optimal settings for detected hardware"""
        
    def benchmark_performance(self) -> PerformanceMetrics:
        """Run benchmarks to measure actual performance"""
```

**Supported Hardware**:
- **AMD GPUs** - RDNA2/RDNA3 with ROCm support
- **AMD NPUs** - XDNA-based accelerators  
- **Intel GPUs** - Arc series with Level Zero
- **CPU Fallback** - Optimized for x86_64 and ARM64

## Data Flow

### 1. User Request Processing

```mermaid
graph TD
    A[User Input] --> B{Input Type}
    B -->|Chat| C[Chat Handler]
    B -->|Agent Task| D[Task Planner]
    B -->|API Call| E[REST Handler]
    
    C --> F[Privacy Filter]
    D --> F
    E --> F
    
    F --> G[Context Builder]
    G --> H[Lemonade Client]
    H --> I[Model Inference]
    I --> J[Response Processing]
    J --> K[Privacy Audit]
    K --> L[User Response]
```

### 2. Plugin Execution Flow

```mermaid
graph TD
    A[Agent Decision] --> B[Tool Selection]
    B --> C[Plugin Loader]
    C --> D[Security Validation]
    D --> E[Parameter Binding]
    E --> F[Execution Environment]
    F --> G{Tool Type}
    
    G -->|Shell| H[Shell Executor]
    G -->|Python| I[Python Executor]
    G -->|API| J[HTTP Client]
    
    H --> K[Result Capture]
    I --> K
    J --> K
    
    K --> L[Output Validation]
    L --> M[Memory Storage]
    M --> N[Agent Context]
```

## Security Model

### 1. Isolation Layers

**Process Isolation**:
- Lemonade server runs in separate process
- Plugin execution in sandboxed environments
- Shell commands use restricted user context

**Network Isolation**:
- All inference happens locally
- External network requests blocked by default
- Whitelist-based external access control

**File System Isolation**:
- Plugins restricted to specified directories
- Sensitive system files blacklisted
- User data encryption at rest

### 2. Privacy Guarantees

**Data Locality**:
- No data transmitted to external services
- All models and processing local
- Complete offline operation capability

**Audit Trail**:
- All operations logged locally
- Privacy compliance reporting
- Data flow visibility

**User Control**:
- Granular privacy settings
- Plugin permission system
- Real-time privacy monitoring

## Configuration

### 1. System Configuration

**Main Config** (`~/.localfirst/config.yaml`):
```yaml
inference:
  provider: "lemonade"
  model: "gemma-4-9b-it"
  max_tokens: 4096

privacy:
  strict_mode: false
  audit_level: "detailed"
  
agents:
  max_concurrent_tasks: 3
  default_timeout: 300
  
plugins:
  auto_discover: true
  security_level: "medium"
```

### 2. Environment Variables

```bash
LOCALFIRST_HOME=/path/to/.localfirst    # Config directory
LOCALFIRST_LOG_LEVEL=INFO               # Logging level
LOCALFIRST_LEMONADE_HOST=127.0.0.1      # Lemonade server
LOCALFIRST_LEMONADE_PORT=8080           # Lemonade port
LOCALFIRST_PRIVACY_MODE=strict          # Privacy enforcement
```

## Performance Characteristics

### 1. Inference Performance

**Model Loading**:
- Cold start: 5-15 seconds (first load)
- Warm start: <1 second (cached model)
- Memory usage: 4-16GB depending on model

**Generation Speed**:
- AMD GPU: 50-150 tokens/second
- AMD NPU: 80-200 tokens/second  
- CPU: 5-20 tokens/second

### 2. System Overhead

**Memory Usage**:
- Base system: ~500MB
- Per agent session: ~50MB
- Plugin overhead: ~10MB per plugin

**Disk Usage**:
- Base installation: ~2GB
- Models: 3-8GB per model
- Logs and data: ~100MB per month

## Extensibility Points

### 1. Custom Tools

Create new tools by implementing the `BaseTool` interface:

```python
class CustomTool(BaseTool):
    name = "custom_tool"
    description = "Description of what the tool does"
    
    def __init__(self):
        super().__init__()
    
    async def execute(self, **kwargs) -> ToolResult:
        # Implementation here
        return ToolResult(success=True, data=result)
```

### 2. Custom Models

Add support for new model formats:

```python
class CustomModelProvider(BaseModelProvider):
    def load_model(self, model_path: str) -> Model:
        # Load custom model format
        
    def generate(self, prompt: str, **kwargs) -> str:
        # Generate response using custom model
```

### 3. Custom Privacy Policies

Implement custom privacy rules:

```python
class CustomPrivacyPolicy(BasePrivacyPolicy):
    def evaluate_request(self, request: NetworkRequest) -> PolicyDecision:
        # Custom privacy evaluation logic
        return PolicyDecision.ALLOW | PolicyDecision.DENY | PolicyDecision.REVIEW
```

This architecture provides a solid foundation for privacy-first AI while maintaining extensibility and performance. Each component is designed to work independently while integrating seamlessly with the others.