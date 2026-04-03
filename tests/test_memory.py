"""Tests for agent memory management."""

import pytest
import asyncio
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

from localfirst.agents.memory import (
    AgentMemory,
    ConversationMessage,
    AgentSession,
)


class TestConversationMessage:
    """Test suite for ConversationMessage model."""

    def test_conversation_message_creation(self):
        """Test creating a ConversationMessage."""
        message = ConversationMessage(
            id="msg-123",
            session_id="session-456",
            role="user",
            content="Hello, world!",
            timestamp=datetime.now()
        )
        
        assert message.id == "msg-123"
        assert message.session_id == "session-456"
        assert message.role == "user"
        assert message.content == "Hello, world!"
        assert message.function_call is None
        assert message.tool_calls is None
        assert message.metadata is None
        assert isinstance(message.timestamp, datetime)

    def test_conversation_message_with_metadata(self):
        """Test creating a ConversationMessage with metadata."""
        metadata = {"source": "test", "priority": "high"}
        message = ConversationMessage(
            id="msg-123",
            session_id="session-456",
            role="assistant",
            content="Response",
            metadata=metadata,
            timestamp=datetime.now()
        )
        
        assert message.metadata == metadata


class TestAgentSession:
    """Test suite for AgentSession model."""

    def test_agent_session_creation(self):
        """Test creating an AgentSession."""
        now = datetime.now()
        session = AgentSession(
            id="session-123",
            title="Test Session",
            created_at=now,
            updated_at=now,
        )
        
        assert session.id == "session-123"
        assert session.title == "Test Session"
        assert session.created_at == now
        assert session.updated_at == now
        assert session.metadata is None
        assert session.message_count == 0

    def test_agent_session_defaults(self):
        """Test AgentSession with default values."""
        now = datetime.now()
        session = AgentSession(
            id="session-123",
            created_at=now,
            updated_at=now,
        )
        
        assert session.title is None
        assert session.metadata is None
        assert session.message_count == 0


class TestAgentMemory:
    """Test suite for AgentMemory class."""

    @pytest.fixture
    def temp_db_path(self):
        """Provide a temporary database path for testing."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            yield Path(tmp_dir) / "test.db"

    @pytest.fixture
    def agent_memory(self, temp_db_path):
        """Provide an AgentMemory instance for testing."""
        return AgentMemory(db_path=temp_db_path)

    def test_agent_memory_init(self, agent_memory, temp_db_path):
        """Test AgentMemory initialization."""
        assert agent_memory.db_path == temp_db_path
        assert temp_db_path.parent.exists()

    @patch('localfirst.agents.memory.get_config')
    def test_agent_memory_init_with_default_path(self, mock_get_config):
        """Test AgentMemory initialization with default db path."""
        mock_config = MagicMock()
        mock_config.db_path = Path("/test/default.db")
        mock_get_config.return_value = mock_config
        
        with patch('pathlib.Path.mkdir'):
            memory = AgentMemory()
            assert memory.db_path == Path("/test/default.db")

    @pytest.mark.asyncio
    async def test_init_database(self, agent_memory):
        """Test database initialization."""
        # This tests that _init_database doesn't raise an exception
        await agent_memory._init_database()
        
        # Verify the database file is created
        assert agent_memory.db_path.exists()

    @pytest.mark.asyncio
    async def test_create_session(self, agent_memory):
        """Test creating a new session."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        
        assert session_id is not None
        assert len(session_id) > 0

    @pytest.mark.asyncio
    async def test_create_session_with_metadata(self, agent_memory):
        """Test creating a session with metadata."""
        await agent_memory._init_database()
        
        metadata = {"source": "test", "user_id": "user123"}
        session_id = await agent_memory.create_session(
            title="Test Session",
            metadata=metadata
        )
        
        assert session_id is not None

    @pytest.mark.asyncio
    async def test_get_session(self, agent_memory):
        """Test retrieving a session."""
        await agent_memory._init_database()
        
        # Create a session
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Retrieve the session
        session = await agent_memory.get_session(session_id)
        
        assert session is not None
        assert session.id == session_id
        assert session.title == "Test Session"
        assert session.message_count == 0

    @pytest.mark.asyncio
    async def test_get_nonexistent_session(self, agent_memory):
        """Test retrieving a nonexistent session."""
        await agent_memory._init_database()
        
        session = await agent_memory.get_session("nonexistent-id")
        assert session is None

    @pytest.mark.asyncio
    async def test_add_message(self, agent_memory):
        """Test adding a message to a session."""
        await agent_memory._init_database()
        
        # Create a session
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Add a message
        message_id = await agent_memory.add_message(
            session_id=session_id,
            role="user",
            content="Hello, world!"
        )
        
        assert message_id is not None
        assert len(message_id) > 0

    @pytest.mark.asyncio
    async def test_add_message_with_metadata(self, agent_memory):
        """Test adding a message with metadata."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        metadata = {"timestamp": "2024-01-01", "priority": "high"}
        
        message_id = await agent_memory.add_message(
            session_id=session_id,
            role="user",
            content="Hello",
            metadata=metadata
        )
        
        assert message_id is not None

    @pytest.mark.asyncio
    async def test_get_messages(self, agent_memory):
        """Test retrieving messages from a session."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Add multiple messages
        msg1_id = await agent_memory.add_message(session_id, "user", "Hello")
        msg2_id = await agent_memory.add_message(session_id, "assistant", "Hi there!")
        msg3_id = await agent_memory.add_message(session_id, "user", "How are you?")
        
        # Get all messages
        messages = await agent_memory.get_messages(session_id)
        
        assert len(messages) == 3
        assert messages[0].content == "Hello"
        assert messages[1].content == "Hi there!"
        assert messages[2].content == "How are you?"

    @pytest.mark.asyncio
    async def test_get_messages_with_limit(self, agent_memory):
        """Test retrieving messages with limit."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Add multiple messages
        for i in range(5):
            await agent_memory.add_message(session_id, "user", f"Message {i}")
        
        # Get limited messages
        messages = await agent_memory.get_messages(session_id, limit=3)
        
        assert len(messages) == 3

    @pytest.mark.asyncio
    async def test_get_recent_sessions(self, agent_memory):
        """Test retrieving recent sessions."""
        await agent_memory._init_database()
        
        # Create multiple sessions
        session1_id = await agent_memory.create_session(title="Session 1")
        session2_id = await agent_memory.create_session(title="Session 2")
        session3_id = await agent_memory.create_session(title="Session 3")
        
        # Get recent sessions
        sessions = await agent_memory.get_recent_sessions(limit=2)
        
        assert len(sessions) <= 2

    @pytest.mark.asyncio
    async def test_search_messages(self, agent_memory):
        """Test searching messages."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Add messages with different content
        await agent_memory.add_message(session_id, "user", "I love Python programming")
        await agent_memory.add_message(session_id, "user", "JavaScript is also great")
        await agent_memory.add_message(session_id, "user", "Python is my favorite")
        
        # Search for Python messages
        results = await agent_memory.search_messages("Python")
        
        assert len(results) >= 2
        # All results should contain "Python"
        for message in results:
            assert "Python" in message.content

    @pytest.mark.asyncio
    async def test_get_conversation_stats(self, agent_memory):
        """Test getting conversation statistics."""
        await agent_memory._init_database()
        
        session_id = await agent_memory.create_session(title="Test Session")
        
        # Add some messages
        await agent_memory.add_message(session_id, "user", "Hello")
        await agent_memory.add_message(session_id, "assistant", "Hi")
        await agent_memory.add_message(session_id, "user", "Goodbye")
        
        stats = await agent_memory.get_conversation_stats(session_id)
        
        assert stats['total_messages'] == 3
        assert stats['user_messages'] == 2
        assert stats['assistant_messages'] == 1

    @pytest.mark.asyncio
    async def test_database_error_handling(self, agent_memory):
        """Test handling of database errors."""
        # Simulate database error by using invalid path
        broken_memory = AgentMemory(db_path=Path("/invalid/path/test.db"))
        
        # Operations should handle errors gracefully
        session_id = await broken_memory.create_session(title="Test")
        assert session_id is None

    @pytest.mark.asyncio
    async def test_memory_stats_empty_database(self, agent_memory):
        """Test memory stats on empty database."""
        await agent_memory._init_database()
        
        stats = await agent_memory.get_memory_stats()
        
        assert stats['total_sessions'] == 0
        assert stats['total_messages'] == 0

    @pytest.mark.asyncio
    async def test_memory_stats_with_data(self, agent_memory):
        """Test memory stats with data."""
        await agent_memory._init_database()
        
        # Create sessions and messages
        session1 = await agent_memory.create_session(title="Session 1")
        session2 = await agent_memory.create_session(title="Session 2")
        
        await agent_memory.add_message(session1, "user", "Hello")
        await agent_memory.add_message(session1, "assistant", "Hi")
        await agent_memory.add_message(session2, "user", "Test")
        
        stats = await agent_memory.get_memory_stats()
        
        assert stats['total_sessions'] == 2
        assert stats['total_messages'] == 3


if __name__ == "__main__":
    pytest.main([__file__])