"""Agent memory management using SQLite."""

import asyncio
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import aiosqlite
from pydantic import BaseModel

from ..config import get_config
from ..utils.logger import get_logger

logger = get_logger(__name__)

class ConversationMessage(BaseModel):
    """A message in a conversation."""
    id: str
    session_id: str
    role: str  # "user", "assistant", "system", "function"
    content: str
    function_call: Optional[Dict[str, Any]] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    metadata: Optional[Dict[str, Any]] = None
    timestamp: datetime

class AgentSession(BaseModel):
    """An agent conversation session."""
    id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    metadata: Optional[Dict[str, Any]] = None
    message_count: int = 0

class AgentMemory:
    """Manages agent memory using SQLite database."""
    
    def __init__(self, db_path: Optional[Path] = None):
        """Initialize the memory manager."""
        config = get_config()
        self.db_path = db_path or config.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Ensure database is initialized
        asyncio.create_task(self._init_database())
    
    async def _init_database(self):
        """Initialize the database schema."""
        async with aiosqlite.connect(self.db_path) as db:
            # Sessions table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    metadata TEXT,
                    message_count INTEGER DEFAULT 0
                )
            """)
            
            # Messages table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    function_call TEXT,
                    tool_calls TEXT,
                    metadata TEXT,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (id) ON DELETE CASCADE
                )
            """)
            
            # Create indexes for better performance
            await db.execute("CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages (session_id)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_messages_timestamp ON messages (timestamp)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_sessions_created_at ON sessions (created_at)")
            
            await db.commit()
    
    async def create_session(self, title: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Create a new conversation session."""
        session_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO sessions (id, title, created_at, updated_at, metadata)
                VALUES (?, ?, ?, ?, ?)
            """, (
                session_id,
                title,
                now,
                now,
                json.dumps(metadata) if metadata else None
            ))
            await db.commit()
        
        return session_id
    
    async def get_session(self, session_id: str) -> Optional[AgentSession]:
        """Get a session by ID."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("""
                SELECT id, title, created_at, updated_at, metadata, message_count
                FROM sessions WHERE id = ?
            """, (session_id,)) as cursor:
                row = await cursor.fetchone()
                
                if not row:
                    return None
                
                return AgentSession(
                    id=row[0],
                    title=row[1],
                    created_at=datetime.fromisoformat(row[2]),
                    updated_at=datetime.fromisoformat(row[3]),
                    metadata=json.loads(row[4]) if row[4] else None,
                    message_count=row[5] or 0,
                )
    
    async def list_sessions(self, limit: int = 50, offset: int = 0) -> List[AgentSession]:
        """List recent sessions."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute("""
                SELECT id, title, created_at, updated_at, metadata, message_count
                FROM sessions
                ORDER BY updated_at DESC
                LIMIT ? OFFSET ?
            """, (limit, offset)) as cursor:
                rows = await cursor.fetchall()
                
                sessions = []
                for row in rows:
                    sessions.append(AgentSession(
                        id=row[0],
                        title=row[1],
                        created_at=datetime.fromisoformat(row[2]),
                        updated_at=datetime.fromisoformat(row[3]),
                        metadata=json.loads(row[4]) if row[4] else None,
                        message_count=row[5] or 0,
                    ))
                
                return sessions
    
    async def update_session(self, session_id: str, title: Optional[str] = None, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Update session information."""
        now = datetime.now().isoformat()
        
        async with aiosqlite.connect(self.db_path) as db:
            if title is not None and metadata is not None:
                await db.execute("""
                    UPDATE sessions 
                    SET title = ?, metadata = ?, updated_at = ?
                    WHERE id = ?
                """, (title, json.dumps(metadata), now, session_id))
            elif title is not None:
                await db.execute("""
                    UPDATE sessions 
                    SET title = ?, updated_at = ?
                    WHERE id = ?
                """, (title, now, session_id))
            elif metadata is not None:
                await db.execute("""
                    UPDATE sessions 
                    SET metadata = ?, updated_at = ?
                    WHERE id = ?
                """, (json.dumps(metadata), now, session_id))
            else:
                await db.execute("""
                    UPDATE sessions 
                    SET updated_at = ?
                    WHERE id = ?
                """, (now, session_id))
            
            await db.commit()
            return db.total_changes > 0
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a session and all its messages."""
        async with aiosqlite.connect(self.db_path) as db:
            # Delete messages first (due to foreign key)
            await db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
            
            # Delete session
            await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            
            await db.commit()
            return db.total_changes > 0
    
    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        function_call: Optional[Dict[str, Any]] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Add a message to a session."""
        message_id = str(uuid.uuid4())
        now = datetime.now().isoformat()
        
        async with aiosqlite.connect(self.db_path) as db:
            # Insert message
            await db.execute("""
                INSERT INTO messages (id, session_id, role, content, function_call, tool_calls, metadata, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                message_id,
                session_id,
                role,
                content,
                json.dumps(function_call) if function_call else None,
                json.dumps(tool_calls) if tool_calls else None,
                json.dumps(metadata) if metadata else None,
                now,
            ))
            
            # Update session message count and timestamp
            await db.execute("""
                UPDATE sessions 
                SET message_count = message_count + 1, updated_at = ?
                WHERE id = ?
            """, (now, session_id))
            
            await db.commit()
        
        return message_id
    
    async def get_messages(
        self,
        session_id: str,
        limit: Optional[int] = None,
        offset: int = 0,
        since: Optional[datetime] = None,
    ) -> List[ConversationMessage]:
        """Get messages from a session."""
        query = """
            SELECT id, session_id, role, content, function_call, tool_calls, metadata, timestamp
            FROM messages
            WHERE session_id = ?
        """
        params = [session_id]
        
        if since:
            query += " AND timestamp > ?"
            params.append(since.isoformat())
        
        query += " ORDER BY timestamp ASC"
        
        if limit:
            query += " LIMIT ?"
            params.append(limit)
            
            if offset:
                query += " OFFSET ?"
                params.append(offset)
        
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(query, params) as cursor:
                rows = await cursor.fetchall()
                
                messages = []
                for row in rows:
                    messages.append(ConversationMessage(
                        id=row[0],
                        session_id=row[1],
                        role=row[2],
                        content=row[3],
                        function_call=json.loads(row[4]) if row[4] else None,
                        tool_calls=json.loads(row[5]) if row[5] else None,
                        metadata=json.loads(row[6]) if row[6] else None,
                        timestamp=datetime.fromisoformat(row[7]),
                    ))
                
                return messages
    
    async def get_recent_messages(
        self,
        session_id: str,
        max_age_hours: int = 24,
        limit: int = 50,
    ) -> List[ConversationMessage]:
        """Get recent messages from a session."""
        since = datetime.now() - timedelta(hours=max_age_hours)
        return await self.get_messages(session_id, limit=limit, since=since)
    
    async def search_messages(
        self,
        query: str,
        session_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[ConversationMessage]:
        """Search messages by content."""
        sql_query = """
            SELECT id, session_id, role, content, function_call, tool_calls, metadata, timestamp
            FROM messages
            WHERE content LIKE ?
        """
        params = [f"%{query}%"]
        
        if session_id:
            sql_query += " AND session_id = ?"
            params.append(session_id)
        
        sql_query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)
        
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(sql_query, params) as cursor:
                rows = await cursor.fetchall()
                
                messages = []
                for row in rows:
                    messages.append(ConversationMessage(
                        id=row[0],
                        session_id=row[1],
                        role=row[2],
                        content=row[3],
                        function_call=json.loads(row[4]) if row[4] else None,
                        tool_calls=json.loads(row[5]) if row[5] else None,
                        metadata=json.loads(row[6]) if row[6] else None,
                        timestamp=datetime.fromisoformat(row[7]),
                    ))
                
                return messages
    
    async def delete_old_data(self, max_age_days: Optional[int] = None) -> int:
        """Delete old conversation data based on retention policy."""
        config = get_config()
        max_age_days = max_age_days or config.data_retention_days
        
        cutoff_date = datetime.now() - timedelta(days=max_age_days)
        
        async with aiosqlite.connect(self.db_path) as db:
            # Get sessions to delete
            async with db.execute("""
                SELECT id FROM sessions WHERE created_at < ?
            """, (cutoff_date.isoformat(),)) as cursor:
                old_sessions = await cursor.fetchall()
            
            deleted_count = 0
            for session_row in old_sessions:
                session_id = session_row[0]
                
                # Delete messages
                await db.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
                
                # Delete session
                await db.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
                
                deleted_count += 1
            
            await db.commit()
            return deleted_count
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get memory usage statistics."""
        async with aiosqlite.connect(self.db_path) as db:
            # Count sessions
            async with db.execute("SELECT COUNT(*) FROM sessions") as cursor:
                session_count = (await cursor.fetchone())[0]
            
            # Count messages
            async with db.execute("SELECT COUNT(*) FROM messages") as cursor:
                message_count = (await cursor.fetchone())[0]
            
            # Get oldest and newest sessions
            async with db.execute("""
                SELECT MIN(created_at), MAX(created_at) FROM sessions
            """) as cursor:
                row = await cursor.fetchone()
                oldest_session = row[0]
                newest_session = row[1]
            
            # Get database file size
            db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
            
            return {
                "session_count": session_count,
                "message_count": message_count,
                "db_size_bytes": db_size,
                "db_size_mb": round(db_size / (1024 * 1024), 2),
                "oldest_session": oldest_session,
                "newest_session": newest_session,
                "db_path": str(self.db_path),
            }
    
    async def export_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Export a session to a dictionary."""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        messages = await self.get_messages(session_id)
        
        return {
            "session": session.model_dump(),
            "messages": [msg.model_dump() for msg in messages],
            "exported_at": datetime.now().isoformat(),
        }
    
    async def import_session(self, data: Dict[str, Any]) -> Optional[str]:
        """Import a session from exported data."""
        try:
            # Create new session
            session_data = data["session"]
            new_session_id = await self.create_session(
                title=session_data.get("title"),
                metadata=session_data.get("metadata"),
            )
            
            # Import messages
            for msg_data in data["messages"]:
                await self.add_message(
                    session_id=new_session_id,
                    role=msg_data["role"],
                    content=msg_data["content"],
                    function_call=msg_data.get("function_call"),
                    tool_calls=msg_data.get("tool_calls"),
                    metadata=msg_data.get("metadata"),
                )
            
            return new_session_id
        
        except Exception as e:
            logger.error(f"Failed to import session: {e}")
            return None