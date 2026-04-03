# LocalFirst AI Plugin System

The LocalFirst AI plugin system allows you to extend the framework with custom tools and capabilities using simple YAML configuration files. This document explains how to create, configure, and manage plugins.

## Overview

LocalFirst AI plugins are tools that agents can use to interact with external systems, perform computations, or execute custom logic. The plugin system supports:

- **YAML-based configuration** - No programming required for simple tools
- **Multiple implementation types** - Shell commands, Python scripts, HTTP APIs
- **Security sandboxing** - Restricted file and network access
- **Hot reloading** - Changes take effect immediately
- **Dependency management** - Automatic installation and validation

## Plugin Types

### 1. Shell Command Plugins

Execute system commands with parameter substitution:

```yaml
name: "file_search"
description: "Search for files by name pattern"
version: "1.0.0"
author: "Your Name"

tool:
  name: "file_search"
  description: "Find files matching a pattern"
  
  parameters:
    - name: "pattern"
      type: "string"
      description: "File name pattern to search for"
      required: true
    
    - name: "directory"
      type: "string"
      description: "Directory to search in"
      required: false
      default: "."
  
  implementation:
    type: "shell_command"
    command: |
      find "{{ directory }}" -name "*{{ pattern }}*" -type f
    
    timeout: 30
    output_format: "text"

metadata:
  category: "file_operations"
  tags: ["search", "files"]
```

### 2. Python Script Plugins

Execute Python code with full access to the LocalFirst AI environment:

```yaml
name: "data_analyzer"
description: "Analyze CSV data files"
version: "1.0.0"

tool:
  name: "analyze_csv"
  description: "Generate statistics from CSV files"
  
  parameters:
    - name: "file_path"
      type: "string"
      description: "Path to CSV file"
      required: true
    
    - name: "columns"
      type: "array"
      description: "Columns to analyze"
      required: false
  
  implementation:
    type: "python_script"
    script: |
      import pandas as pd
      import json
      
      # Load CSV file
      df = pd.read_csv(file_path)
      
      # Analyze specified columns or all numeric columns
      if columns:
          df_analyze = df[columns]
      else:
          df_analyze = df.select_dtypes(include=['number'])
      
      # Generate statistics
      stats = {
          'shape': df.shape,
          'columns': list(df.columns),
          'summary': df_analyze.describe().to_dict(),
          'null_counts': df.isnull().sum().to_dict()
      }
      
      return json.dumps(stats, indent=2)
    
    requirements:
      - "pandas>=1.3.0"
    
    output_format: "json"

security:
  allowed_paths:
    - "~/data/*"
    - "/tmp/*"
  
  permissions:
    - "file_read"
```

### 3. HTTP API Plugins

Make HTTP requests to external APIs:

```yaml
name: "weather_check"
description: "Check current weather conditions"
version: "1.0.0"

tool:
  name: "get_weather"
  description: "Get weather for a location"
  
  parameters:
    - name: "location"
      type: "string"
      description: "City name or coordinates"
      required: true
  
  implementation:
    type: "http_request"
    method: "GET"
    url: "https://api.openweathermap.org/data/2.5/weather"
    
    query_params:
      q: "{{ location }}"
      appid: "{{ env.OPENWEATHER_API_KEY }}"
      units: "metric"
    
    headers:
      User-Agent: "LocalFirst-AI/1.0"
    
    timeout: 10
    output_format: "json"

security:
  network_access: true
  external_apis: ["openweathermap.org"]

config:
  requires_env:
    - "OPENWEATHER_API_KEY"
```

### 4. Composite Plugins

Chain multiple operations together:

```yaml
name: "backup_and_sync"
description: "Backup files and sync to remote storage"
version: "1.0.0"

tool:
  name: "backup_sync"
  description: "Create backup and sync to cloud"
  
  parameters:
    - name: "source_dir"
      type: "string"
      description: "Directory to backup"
      required: true
    
    - name: "backup_name"
      type: "string"
      description: "Name for backup archive"
      required: true
  
  implementation:
    type: "composite"
    steps:
      - name: "create_archive"
        type: "shell_command"
        command: |
          tar -czf "/tmp/{{ backup_name }}.tar.gz" -C "{{ source_dir }}" .
      
      - name: "calculate_checksum"
        type: "shell_command"
        command: |
          sha256sum "/tmp/{{ backup_name }}.tar.gz"
      
      - name: "upload_backup"
        type: "python_script"
        script: |
          # Upload logic here
          print(f"Backup {backup_name} created successfully")
    
    on_error: "rollback"

metadata:
  category: "backup"
  dependencies: ["tar", "sha256sum"]
```

## Parameter Types

### Basic Types

```yaml
parameters:
  # String parameter
  - name: "message"
    type: "string"
    description: "Text message to process"
    required: true
    min_length: 1
    max_length: 1000
  
  # Integer parameter
  - name: "count"
    type: "integer"
    description: "Number of items"
    required: false
    default: 10
    min_value: 1
    max_value: 100
  
  # Float parameter
  - name: "threshold"
    type: "float"
    description: "Detection threshold"
    required: false
    default: 0.5
    min_value: 0.0
    max_value: 1.0
  
  # Boolean parameter
  - name: "verbose"
    type: "boolean"
    description: "Enable verbose output"
    required: false
    default: false
  
  # Array parameter
  - name: "tags"
    type: "array"
    description: "List of tags"
    required: false
    item_type: "string"
    max_items: 10
  
  # File path parameter
  - name: "config_file"
    type: "file_path"
    description: "Configuration file path"
    required: true
    must_exist: true
    allowed_extensions: [".yaml", ".yml", ".json"]
```

### Advanced Types

```yaml
parameters:
  # Enum/Choice parameter
  - name: "format"
    type: "choice"
    description: "Output format"
    required: true
    choices: ["json", "yaml", "xml", "csv"]
  
  # Object parameter
  - name: "config"
    type: "object"
    description: "Configuration object"
    properties:
      host:
        type: "string"
        required: true
      port:
        type: "integer"
        default: 80
      ssl:
        type: "boolean"
        default: false
  
  # Date/time parameter
  - name: "start_date"
    type: "datetime"
    description: "Start date for analysis"
    format: "YYYY-MM-DD"
    required: false
```

## Security Configuration

### File System Access

```yaml
security:
  # Allowed file paths (supports wildcards)
  allowed_paths:
    - "~/documents/*"      # User documents
    - "/tmp/*"             # Temporary files
    - "./data/*"           # Project data directory
  
  # Blocked patterns
  blocked_patterns:
    - "/etc/passwd"        # System files
    - "*.key"              # Private keys
    - "*.pem"              # Certificates
    - "/var/log/*"         # System logs
  
  # Required permissions
  permissions:
    - "file_read"          # Read files
    - "file_write"         # Write files
    - "file_create"        # Create new files
    - "file_delete"        # Delete files
  
  # Maximum file size (in bytes)
  max_file_size: 104857600  # 100MB
```

### Network Access

```yaml
security:
  # Enable network access
  network_access: true
  
  # Allowed domains
  allowed_domains:
    - "api.example.com"
    - "*.github.com"
  
  # Blocked domains
  blocked_domains:
    - "malicious-site.com"
  
  # Allowed ports
  allowed_ports: [80, 443, 8080]
  
  # Maximum request size
  max_request_size: 1048576  # 1MB
  
  # Request timeout
  timeout: 30
```

### Process Security

```yaml
security:
  # Enable shell command execution
  shell_access: true
  
  # Allowed commands
  allowed_commands:
    - "git"
    - "curl"
    - "python3"
  
  # Blocked commands
  blocked_commands:
    - "rm"
    - "sudo"
    - "chmod"
  
  # Environment variables
  allowed_env:
    - "PATH"
    - "HOME"
    - "CUSTOM_*"
  
  # Resource limits
  max_memory: 536870912     # 512MB
  max_cpu_time: 300         # 5 minutes
  max_processes: 5
```

## Template System

LocalFirst AI uses Jinja2 for parameter substitution in plugin configurations.

### Basic Substitution

```yaml
implementation:
  type: "shell_command"
  command: |
    echo "Hello, {{ name }}!"
    echo "Processing {{ count }} items"
```

### Conditional Logic

```yaml
implementation:
  type: "shell_command"
  command: |
    {% if verbose %}
    ls -la "{{ directory }}"
    {% else %}
    ls "{{ directory }}"
    {% endif %}
```

### Loops

```yaml
implementation:
  type: "shell_command"
  command: |
    {% for file in files %}
    echo "Processing {{ file }}"
    {% endfor %}
```

### Filters

```yaml
implementation:
  type: "shell_command"
  command: |
    echo "{{ message | upper }}"
    echo "{{ timestamp | strftime('%Y-%m-%d') }}"
    echo "{{ data | tojson }}"
```

### Environment Variables

```yaml
implementation:
  type: "shell_command"
  command: |
    export API_KEY="{{ env.MY_API_KEY }}"
    curl -H "Authorization: Bearer {{ env.MY_API_KEY }}" "{{ url }}"
```

## Plugin Management

### Installing Plugins

```bash
# Install from file
localfirst plugins install my_plugin.yaml

# Install from directory
localfirst plugins install ./my_plugins/

# Install from GitHub
localfirst plugins install github:username/repo/plugin.yaml

# Install from URL
localfirst plugins install https://example.com/plugin.yaml
```

### Managing Plugins

```bash
# List installed plugins
localfirst plugins list

# Show plugin details
localfirst plugins info my_plugin

# Enable/disable plugins
localfirst plugins enable my_plugin
localfirst plugins disable my_plugin

# Update plugins
localfirst plugins update my_plugin
localfirst plugins update --all

# Remove plugins
localfirst plugins remove my_plugin
```

### Plugin Discovery

```bash
# Search available plugins
localfirst plugins search weather

# Browse plugin categories
localfirst plugins browse file_operations
localfirst plugins browse productivity

# Show popular plugins
localfirst plugins popular
```

## Development Workflow

### 1. Create Plugin

```bash
# Generate plugin template
localfirst plugins create my_tool

# Edit the generated YAML file
vim ~/.localfirst/plugins/my_tool.yaml
```

### 2. Test Plugin

```bash
# Validate plugin configuration
localfirst plugins validate my_tool.yaml

# Test plugin execution
localfirst plugins test my_tool --param1 value1 --param2 value2

# Debug plugin issues
localfirst plugins debug my_tool --verbose
```

### 3. Hot Reload

LocalFirst AI automatically reloads plugins when files change:

```bash
# Watch for changes and reload
localfirst plugins watch

# Manual reload
localfirst plugins reload my_tool
localfirst plugins reload --all
```

## Best Practices

### 1. Plugin Design

**Keep it Simple**:
- One tool per plugin file
- Clear, descriptive names
- Comprehensive documentation

**Error Handling**:
```yaml
implementation:
  type: "shell_command"
  command: |
    # Check if file exists
    if [ ! -f "{{ file_path }}" ]; then
      echo "Error: File not found: {{ file_path }}"
      exit 1
    fi
    
    # Process file
    cat "{{ file_path }}" | wc -l
  
  on_error: "return_message"
```

**Input Validation**:
```yaml
parameters:
  - name: "email"
    type: "string"
    description: "Email address"
    required: true
    pattern: "^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$"
```

### 2. Security

**Principle of Least Privilege**:
```yaml
security:
  # Only grant necessary permissions
  permissions: ["file_read"]
  
  # Restrict to specific directories
  allowed_paths: ["./data/*"]
  
  # Limit resource usage
  max_memory: 268435456  # 256MB
  timeout: 60
```

**Sensitive Data Handling**:
```yaml
# Use environment variables for secrets
implementation:
  type: "http_request"
  headers:
    Authorization: "Bearer {{ env.API_TOKEN }}"
  
# Don't log sensitive parameters
parameters:
  - name: "password"
    type: "string"
    description: "User password"
    sensitive: true
```

### 3. Documentation

**Complete Metadata**:
```yaml
metadata:
  category: "productivity"
  tags: ["email", "automation", "scheduling"]
  
  examples:
    - description: "Send email reminder"
      parameters:
        recipient: "user@example.com"
        subject: "Daily Standup"
        message: "Don't forget today's standup at 9 AM!"
    
    - description: "Send HTML email"
      parameters:
        recipient: "team@example.com"
        subject: "Weekly Report"
        message_file: "report.html"
        format: "html"
  
  # Link to external documentation
  documentation_url: "https://github.com/example/plugin-docs"
  
  # Version compatibility
  min_localfirst_version: "0.1.0"
  
  # Known issues or limitations
  limitations:
    - "Only supports SMTP with authentication"
    - "HTML emails require message_file parameter"
```

## Plugin Examples

### File Organizer

```yaml
name: "file_organizer"
description: "Organize files by extension into subdirectories"
version: "1.2.0"
author: "LocalFirst AI Team"

tool:
  name: "organize_files"
  description: "Sort files into folders by file type"
  
  parameters:
    - name: "source_dir"
      type: "string"
      description: "Directory containing files to organize"
      required: true
    
    - name: "create_folders"
      type: "boolean"
      description: "Create folders if they don't exist"
      default: true
  
  implementation:
    type: "python_script"
    script: |
      import os
      import shutil
      from pathlib import Path
      
      source_path = Path(source_dir)
      
      # File type mappings
      extensions = {
          'documents': ['.pdf', '.doc', '.docx', '.txt'],
          'images': ['.jpg', '.jpeg', '.png', '.gif'],
          'videos': ['.mp4', '.avi', '.mkv', '.mov'],
          'audio': ['.mp3', '.wav', '.flac', '.m4a']
      }
      
      organized_count = 0
      
      for file_path in source_path.iterdir():
          if file_path.is_file():
              ext = file_path.suffix.lower()
              
              # Find appropriate folder
              target_folder = 'other'
              for folder, ext_list in extensions.items():
                  if ext in ext_list:
                      target_folder = folder
                      break
              
              # Create target directory
              target_dir = source_path / target_folder
              if create_folders:
                  target_dir.mkdir(exist_ok=True)
              
              # Move file
              if target_dir.exists():
                  shutil.move(str(file_path), str(target_dir / file_path.name))
                  organized_count += 1
      
      return f"Organized {organized_count} files"

security:
  allowed_paths: ["~/*"]
  permissions: ["file_read", "file_write", "file_create"]

metadata:
  category: "file_operations"
  tags: ["organization", "cleanup", "productivity"]
```

### System Monitor

```yaml
name: "system_monitor"
description: "Monitor system resources and performance"
version: "1.0.0"

tool:
  name: "check_system"
  description: "Get current system status"
  
  parameters:
    - name: "detailed"
      type: "boolean"
      description: "Include detailed metrics"
      default: false
  
  implementation:
    type: "composite"
    steps:
      - name: "cpu_usage"
        type: "shell_command"
        command: "top -l 1 | grep 'CPU usage'"
      
      - name: "memory_usage"
        type: "shell_command"
        command: "vm_stat"
        condition: "{{ detailed }}"
      
      - name: "disk_space"
        type: "shell_command"
        command: "df -h"
      
      - name: "process_count"
        type: "shell_command"
        command: "ps aux | wc -l"
        condition: "{{ detailed }}"

security:
  permissions: ["system_read"]

metadata:
  category: "system"
  tags: ["monitoring", "performance", "diagnostics"]
```

This plugin system provides a powerful yet secure way to extend LocalFirst AI with custom functionality while maintaining the privacy-first principles of the platform.