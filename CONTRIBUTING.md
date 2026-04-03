# Contributing to LocalFirst AI

Thank you for your interest in contributing to LocalFirst AI! We welcome contributions from the community and are excited to collaborate with you on building the future of privacy-first AI.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [How to Contribute](#how-to-contribute)
- [Development Setup](#development-setup)
- [Making Changes](#making-changes)
- [Coding Standards](#coding-standards)
- [Testing](#testing)
- [Documentation](#documentation)
- [Pull Request Process](#pull-request-process)
- [Issue Guidelines](#issue-guidelines)
- [Community](#community)

## Code of Conduct

This project adheres to the [Contributor Covenant Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). By participating, you are expected to uphold this code. Please report unacceptable behavior to the maintainers.

### Our Standards

**Positive behavior includes:**
- Using welcoming and inclusive language
- Being respectful of differing viewpoints and experiences
- Gracefully accepting constructive criticism
- Focusing on what is best for the community
- Showing empathy towards other community members

**Unacceptable behavior includes:**
- Harassment, trolling, or discriminatory comments
- Publishing others' private information without permission
- Spamming or off-topic discussions
- Any conduct that could reasonably be considered inappropriate

## How to Contribute

There are many ways to contribute to LocalFirst AI:

### 🐛 Bug Reports
Report bugs by [opening an issue](https://github.com/VMaroon95/LocalFirstAI/issues/new) with the bug report template.

### 💡 Feature Requests
Suggest new features by [opening an issue](https://github.com/VMaroon95/LocalFirstAI/issues/new) with the feature request template.

### 📝 Documentation
Improve documentation, tutorials, or examples.

### 🔧 Code Contributions
Fix bugs, implement features, or improve performance.

### 🧩 Plugin Development
Create plugins for the LocalFirst AI ecosystem.

### 🧪 Testing
Write tests, perform testing, or help with QA.

### 🎨 Design & UX
Improve the web dashboard UI/UX.

## Development Setup

### Prerequisites

- **Python 3.10+** with pip and virtualenv
- **Git** for version control
- **Node.js 16+** (for dashboard development)
- **AMD GPU/NPU** (recommended for testing inference)

### Fork and Clone

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR_USERNAME/LocalFirstAI.git
   cd LocalFirstAI
   ```

3. **Add the upstream remote**:
   ```bash
   git remote add upstream https://github.com/VMaroon95/LocalFirstAI.git
   ```

### Environment Setup

1. **Create a virtual environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\\Scripts\\activate
   ```

2. **Install development dependencies**:
   ```bash
   pip install -e ".[dev]"
   ```

3. **Install pre-commit hooks**:
   ```bash
   pre-commit install
   ```

4. **Verify the setup**:
   ```bash
   # Run tests
   pytest
   
   # Run linting
   ruff check .
   black --check .
   
   # Type checking
   mypy localfirst
   ```

### AMD Lemonade Setup (Optional)

For full testing, install AMD Lemonade:

```bash
# Use LocalFirst AI's setup wizard
localfirst setup lemonade

# Or install manually following AMD's documentation
# https://docs.amd.com/lemonade
```

## Making Changes

### Development Workflow

1. **Create a feature branch**:
   ```bash
   git checkout -b feature/your-feature-name
   # or
   git checkout -b bugfix/issue-number
   ```

2. **Make your changes**:
   - Follow the [coding standards](#coding-standards)
   - Add tests for new functionality
   - Update documentation as needed

3. **Test your changes**:
   ```bash
   # Run the full test suite
   pytest
   
   # Run specific tests
   pytest tests/test_agents.py
   
   # Run with coverage
   pytest --cov=localfirst
   ```

4. **Format and lint**:
   ```bash
   # Format code
   black .
   
   # Check linting
   ruff check .
   
   # Fix auto-fixable issues
   ruff check --fix .
   ```

5. **Commit your changes**:
   ```bash
   git add .
   git commit -m "feat: add new agent planning algorithm"
   ```

### Branch Naming

Use descriptive branch names with prefixes:

- `feature/` - New features
- `bugfix/` - Bug fixes
- `docs/` - Documentation updates
- `refactor/` - Code refactoring
- `test/` - Test improvements
- `chore/` - Maintenance tasks

Examples:
```bash
feature/plugin-hot-reload
bugfix/memory-leak-in-agents
docs/improve-getting-started
refactor/privacy-monitor-cleanup
```

## Coding Standards

### Python Code Style

We use **Black** for code formatting and **Ruff** for linting:

```bash
# Format code
black .

# Check linting
ruff check .

# Fix auto-fixable issues
ruff check --fix .
```

### Code Quality Guidelines

**General Principles:**
- Write clear, readable, and maintainable code
- Use meaningful variable and function names
- Keep functions small and focused
- Add docstrings for all public functions and classes
- Follow the principle of least surprise

**Python-Specific:**
- Follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) style guide
- Use type hints for all function parameters and return values
- Prefer f-strings over `.format()` or `%` formatting
- Use pathlib for file operations
- Handle exceptions appropriately

### Code Examples

**Good Function Style:**
```python
async def analyze_memory_usage(
    agent_id: str, 
    time_window: timedelta = timedelta(hours=1)
) -> MemoryAnalysis:
    """Analyze agent memory usage over a time window.
    
    Args:
        agent_id: Unique identifier for the agent
        time_window: Time period to analyze
        
    Returns:
        Memory analysis results including usage stats and recommendations
        
    Raises:
        AgentNotFoundError: If agent_id doesn't exist
        InsufficientDataError: If not enough data for analysis
    """
    agent = await get_agent(agent_id)
    if not agent:
        raise AgentNotFoundError(f"Agent {agent_id} not found")
    
    memory_data = await agent.get_memory_history(time_window)
    return MemoryAnalyzer.analyze(memory_data)
```

**Good Class Style:**
```python
class PrivacyAuditor:
    """Audits system behavior for privacy compliance.
    
    The PrivacyAuditor monitors network activity, file access,
    and data flows to ensure compliance with privacy policies.
    """
    
    def __init__(self, config: PrivacyConfig) -> None:
        """Initialize the privacy auditor.
        
        Args:
            config: Privacy configuration settings
        """
        self._config = config
        self._violations: List[PrivacyViolation] = []
    
    async def audit_network_request(self, request: NetworkRequest) -> AuditResult:
        """Audit a network request for privacy compliance."""
        # Implementation here
        pass
```

### Import Organization

Organize imports in this order:

```python
# Standard library imports
import asyncio
import logging
from pathlib import Path
from typing import Dict, List, Optional

# Third-party imports
import click
import httpx
from pydantic import BaseModel

# Local imports
from localfirst.agents import Agent
from localfirst.config import Config
from localfirst.privacy import PrivacyAuditor
```

## Testing

### Test Structure

Tests are organized in the `tests/` directory:

```
tests/
├── conftest.py              # Shared test fixtures
├── test_agents/            # Agent system tests
├── test_config.py          # Configuration tests
├── test_hardware.py        # Hardware detection tests
├── test_memory.py          # Memory management tests
├── test_privacy.py         # Privacy layer tests
└── integration/            # Integration tests
```

### Writing Tests

Use **pytest** for all tests. Follow these guidelines:

**Test Naming:**
- Test files: `test_*.py`
- Test functions: `test_*`
- Test classes: `Test*`

**Good Test Example:**
```python
import pytest
from unittest.mock import AsyncMock, patch

from localfirst.agents.memory import AgentMemory
from localfirst.config import Config


class TestAgentMemory:
    """Test suite for AgentMemory functionality."""
    
    @pytest.fixture
    def memory_config(self) -> Config:
        """Provide test configuration for memory system."""
        return Config(
            memory_persistence=True,
            max_memory_size=1024 * 1024,  # 1MB
            cleanup_interval=300,
        )
    
    @pytest.fixture
    def agent_memory(self, memory_config: Config) -> AgentMemory:
        """Provide AgentMemory instance for testing."""
        return AgentMemory(session_id="test-session", config=memory_config)
    
    def test_memory_initialization(self, agent_memory: AgentMemory):
        """Test that AgentMemory initializes correctly."""
        assert agent_memory.session_id == "test-session"
        assert len(agent_memory.short_term) == 0
        assert agent_memory.stats.total_items == 0
    
    async def test_remember_and_recall(self, agent_memory: AgentMemory):
        """Test basic remember and recall functionality."""
        # Test data
        key = "test_key"
        value = {"data": "test_value", "timestamp": 123456789}
        
        # Remember the data
        await agent_memory.remember(key, value)
        
        # Recall the data
        recalled_value = await agent_memory.recall(key)
        
        # Assertions
        assert recalled_value == value
        assert agent_memory.stats.total_items == 1
    
    async def test_memory_persistence(self, agent_memory: AgentMemory):
        """Test that memory persists across sessions."""
        # Add some data
        await agent_memory.remember("persistent_key", "persistent_value")
        
        # Create new memory instance with same session
        new_memory = AgentMemory(
            session_id="test-session", 
            config=agent_memory._config
        )
        
        # Verify data persisted
        value = await new_memory.recall("persistent_key")
        assert value == "persistent_value"
    
    @patch('localfirst.agents.memory.sqlite3')
    async def test_database_error_handling(self, mock_sqlite, agent_memory: AgentMemory):
        """Test that database errors are handled gracefully."""
        # Mock database error
        mock_sqlite.connect.side_effect = Exception("Database error")
        
        # Should not raise exception
        result = await agent_memory.remember("test", "value")
        assert result is False
        
        # Should return None for failed recall
        value = await agent_memory.recall("test")
        assert value is None
```

### Test Categories

**Unit Tests:**
- Test individual functions and classes in isolation
- Mock external dependencies
- Fast execution (< 1 second per test)

**Integration Tests:**
- Test component interactions
- May use real databases or file systems
- Moderate execution time (< 10 seconds per test)

**End-to-End Tests:**
- Test complete workflows
- May require AMD Lemonade running
- Longer execution time acceptable

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=localfirst --cov-report=html

# Run specific test file
pytest tests/test_memory.py

# Run specific test
pytest tests/test_memory.py::TestAgentMemory::test_remember_and_recall

# Run tests matching pattern
pytest -k "memory"

# Run with verbose output
pytest -v

# Run failed tests only
pytest --lf

# Run tests in parallel (if pytest-xdist installed)
pytest -n auto
```

### Test Guidelines

**Do:**
- Test both success and failure cases
- Use descriptive test names that explain what is being tested
- Keep tests independent (no shared state)
- Use fixtures for setup/teardown
- Mock external dependencies (networks, files, databases)
- Test edge cases and error conditions

**Don't:**
- Write tests that depend on external services
- Use hardcoded file paths or URLs
- Test implementation details (test behavior, not internals)
- Write overly complex test setups
- Ignore test failures

## Documentation

### Documentation Types

**Code Documentation:**
- Docstrings for all public functions and classes
- Inline comments for complex logic
- Type hints for all parameters and returns

**User Documentation:**
- Getting started guides
- API references
- Tutorials and examples

**Developer Documentation:**
- Architecture overviews
- Contributing guidelines
- Design decisions

### Writing Documentation

**Docstring Style (Google format):**
```python
def calculate_similarity(text1: str, text2: str, algorithm: str = "cosine") -> float:
    """Calculate similarity between two text strings.
    
    This function supports multiple similarity algorithms and returns
    a normalized score between 0 (no similarity) and 1 (identical).
    
    Args:
        text1: First text string to compare
        text2: Second text string to compare  
        algorithm: Similarity algorithm to use. Options are:
            - "cosine": Cosine similarity (default)
            - "jaccard": Jaccard similarity
            - "levenshtein": Normalized Levenshtein distance
    
    Returns:
        Similarity score between 0.0 and 1.0
        
    Raises:
        ValueError: If algorithm is not supported
        
    Examples:
        >>> calculate_similarity("hello world", "hello earth")
        0.7071067811865475
        
        >>> calculate_similarity("abc", "xyz", algorithm="jaccard")
        0.0
    """
```

**Markdown Documentation:**
- Use clear headings and structure
- Include code examples
- Add links to related sections
- Keep language simple and accessible

## Pull Request Process

### Before Submitting

1. **Sync with upstream**:
   ```bash
   git fetch upstream
   git checkout main
   git merge upstream/main
   git push origin main
   ```

2. **Rebase your feature branch**:
   ```bash
   git checkout your-feature-branch
   git rebase main
   ```

3. **Run the full test suite**:
   ```bash
   pytest
   ```

4. **Check code quality**:
   ```bash
   black --check .
   ruff check .
   mypy localfirst
   ```

### Pull Request Template

When submitting a PR, include:

```markdown
## Description
Brief description of changes made.

## Type of Change
- [ ] Bug fix (non-breaking change which fixes an issue)
- [ ] New feature (non-breaking change which adds functionality)
- [ ] Breaking change (fix or feature that would cause existing functionality to not work as expected)
- [ ] Documentation update

## Testing
- [ ] Tests pass locally
- [ ] Added tests for new functionality
- [ ] Manual testing completed

## Checklist
- [ ] Code follows the project's coding standards
- [ ] Self-review of code completed
- [ ] Code is commented appropriately
- [ ] Documentation updated if needed
- [ ] No new warnings introduced
```

### Review Process

1. **Automated Checks**: CI will run tests, linting, and type checking
2. **Code Review**: Maintainers will review your code for:
   - Code quality and style
   - Test coverage
   - Documentation completeness
   - Breaking changes
3. **Discussion**: Address feedback and make requested changes
4. **Approval**: Once approved, maintainers will merge your PR

## Issue Guidelines

### Bug Reports

Use the bug report template and include:

- **Environment**: OS, Python version, LocalFirst AI version
- **Steps to Reproduce**: Clear, numbered steps
- **Expected Behavior**: What should happen
- **Actual Behavior**: What actually happens
- **Error Messages**: Full error output if applicable
- **Additional Context**: Screenshots, logs, related issues

### Feature Requests

Use the feature request template and include:

- **Problem Statement**: What problem does this solve?
- **Proposed Solution**: How should this work?
- **Alternatives**: Other solutions considered
- **Use Cases**: Who would benefit and how?
- **Implementation Ideas**: Technical approach (optional)

### Issue Labels

We use labels to categorize and prioritize issues:

**Type Labels:**
- `bug` - Something isn't working
- `feature` - New feature request
- `enhancement` - Improve existing feature
- `documentation` - Documentation improvements
- `question` - Questions about usage

**Priority Labels:**
- `critical` - Security issues, data loss, crashes
- `high` - Important features, significant bugs
- `medium` - Standard priority
- `low` - Nice-to-have improvements

**Status Labels:**
- `good first issue` - Good for newcomers
- `help wanted` - Extra attention needed
- `blocked` - Cannot progress due to dependencies
- `wontfix` - Will not be implemented

## Community

### Communication Channels

- **GitHub Issues**: Bug reports and feature requests
- **GitHub Discussions**: General questions and community chat
- **Email**: Contact maintainers directly for security issues

### Getting Help

- Check the [documentation](./docs/)
- Search existing [issues](https://github.com/VMaroon95/LocalFirstAI/issues)
- Ask in [GitHub Discussions](https://github.com/VMaroon95/LocalFirstAI/discussions)

### Recognition

Contributors are recognized in:
- Release notes for their contributions
- README.md contributor section
- Special recognition for significant contributions

## License

By contributing to LocalFirst AI, you agree that your contributions will be licensed under the [MIT License](LICENSE).

---

Thank you for contributing to LocalFirst AI! Together, we're building the future of privacy-first AI. 🍋✨