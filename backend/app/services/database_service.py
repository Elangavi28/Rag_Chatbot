import sqlite3
import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from functools import lru_cache
from app.config import get_settings


class DatabaseService:
    """
    Manages persistent SQLite storage for:
    1. Conversations and Chat Messages (Search history & sessions)
    2. Indexed Web Sources & Document metadata
    """

    def __init__(self):
        settings = get_settings()
        self.db_path = str(settings.resolved_db_path)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 1. Conversations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            # 2. Messages table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT DEFAULT '[]',
                    model TEXT,
                    duration_seconds REAL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
                )
            """)

            # 3. Sources metadata table (tracks both WebBase URLs and uploaded files)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS sources (
                    source_id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    url_or_filename TEXT NOT NULL UNIQUE,
                    title TEXT,
                    ingestion_status TEXT NOT NULL,
                    chunk_count INTEGER DEFAULT 0,
                    chunk_ids_json TEXT DEFAULT '[]',
                    ingestion_timestamp TEXT NOT NULL,
                    error_message TEXT
                )
            """)

            # Indexes for fast search and sorting
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_conversations_updated_at ON conversations(updated_at DESC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_conv_id ON messages(conversation_id, created_at ASC)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_sources_url ON sources(url_or_filename)")

            conn.commit()

    # --- Conversation Operations ---

    def create_conversation(self, conversation_id: str, session_id: str, title: str) -> Dict[str, Any]:
        now = datetime.utcnow().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO conversations (conversation_id, session_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (conversation_id, session_id, title, now, now)
            )
            conn.commit()
        return {
            "conversation_id": conversation_id,
            "session_id": session_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
            "message_count": 0
        }

    def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conversation_id,))
            row = cursor.fetchone()
            if not row:
                return None

            cursor.execute(
                "SELECT * FROM messages WHERE conversation_id = ? ORDER BY created_at ASC",
                (conversation_id,)
            )
            message_rows = cursor.fetchall()
            messages = []
            for m in message_rows:
                sources = []
                if m["sources_json"]:
                    try:
                        sources = json.loads(m["sources_json"])
                    except Exception:
                        sources = []
                messages.append({
                    "message_id": m["message_id"],
                    "role": m["role"],
                    "content": m["content"],
                    "sources": sources,
                    "model": m["model"],
                    "duration_seconds": m["duration_seconds"],
                    "created_at": m["created_at"],
                })

            return {
                "conversation_id": row["conversation_id"],
                "session_id": row["session_id"],
                "title": row["title"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "messages": messages,
            }

    def list_conversations(self, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if session_id:
                cursor.execute(
                    """
                    SELECT c.*, COUNT(m.message_id) as message_count
                    FROM conversations c
                    LEFT JOIN messages m ON c.conversation_id = m.conversation_id
                    WHERE c.session_id = ?
                    GROUP BY c.conversation_id
                    ORDER BY c.updated_at DESC
                    """,
                    (session_id,)
                )
            else:
                cursor.execute(
                    """
                    SELECT c.*, COUNT(m.message_id) as message_count
                    FROM conversations c
                    LEFT JOIN messages m ON c.conversation_id = m.conversation_id
                    GROUP BY c.conversation_id
                    ORDER BY c.updated_at DESC
                    """
                )
            rows = cursor.fetchall()
            return [
                {
                    "conversation_id": r["conversation_id"],
                    "session_id": r["session_id"],
                    "title": r["title"],
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                    "message_count": r["message_count"],
                }
                for r in rows
            ]

    def update_conversation_title(self, conversation_id: str, title: str):
        now = datetime.utcnow().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ?",
                (title, now, conversation_id)
            )
            conn.commit()

    def delete_conversation(self, conversation_id: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM conversations WHERE conversation_id = ?", (conversation_id,))
            deleted = cursor.rowcount > 0
            conn.commit()
            return deleted

    def add_message(
        self,
        message_id: str,
        conversation_id: str,
        role: str,
        content: str,
        sources: Optional[List[Dict[str, Any]]] = None,
        model: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        created_at: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = created_at or datetime.utcnow().isoformat()
        sources_json = json.dumps(sources or [])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO messages (message_id, conversation_id, role, content, sources_json, model, duration_seconds, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (message_id, conversation_id, role, content, sources_json, model, duration_seconds, now)
            )
            cursor.execute(
                "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
                (now, conversation_id)
            )
            conn.commit()

        return {
            "message_id": message_id,
            "conversation_id": conversation_id,
            "role": role,
            "content": content,
            "sources": sources or [],
            "model": model,
            "duration_seconds": duration_seconds,
            "created_at": now,
        }

    def search_history(self, keyword: str, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Search through past user queries and assistant responses by keyword.
        """
        pattern = f"%{keyword.strip()}%"
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT m.message_id, m.conversation_id, m.role, m.content, m.created_at,
                       c.title as conversation_title, c.session_id
                FROM messages m
                JOIN conversations c ON m.conversation_id = c.conversation_id
                WHERE m.content LIKE ?
                ORDER BY m.created_at DESC
                LIMIT ?
                """,
                (pattern, limit)
            )
            rows = cursor.fetchall()
            return [
                {
                    "message_id": r["message_id"],
                    "conversation_id": r["conversation_id"],
                    "conversation_title": r["conversation_title"],
                    "session_id": r["session_id"],
                    "role": r["role"],
                    "content": r["content"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    # --- Source / Indexed URL Operations ---

    def upsert_source(
        self,
        source_id: str,
        source_type: str,
        url_or_filename: str,
        title: Optional[str] = None,
        ingestion_status: str = "success",
        chunk_count: int = 0,
        chunk_ids: Optional[List[str]] = None,
        error_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        now = datetime.utcnow().isoformat()
        chunk_ids_json = json.dumps(chunk_ids or [])
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO sources (source_id, source_type, url_or_filename, title, ingestion_status, chunk_count, chunk_ids_json, ingestion_timestamp, error_message)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url_or_filename) DO UPDATE SET
                    title = excluded.title,
                    ingestion_status = excluded.ingestion_status,
                    chunk_count = excluded.chunk_count,
                    chunk_ids_json = excluded.chunk_ids_json,
                    ingestion_timestamp = excluded.ingestion_timestamp,
                    error_message = excluded.error_message
                """,
                (source_id, source_type, url_or_filename, title, ingestion_status, chunk_count, chunk_ids_json, now, error_message)
            )
            conn.commit()

        return self.get_source_by_url(url_or_filename) or {
            "source_id": source_id,
            "source_type": source_type,
            "url_or_filename": url_or_filename,
            "title": title,
            "ingestion_status": ingestion_status,
            "chunk_count": chunk_count,
            "chunk_ids": chunk_ids or [],
            "ingestion_timestamp": now,
            "error_message": error_message,
        }

    def get_source_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sources WHERE url_or_filename = ?", (url,))
            r = cursor.fetchone()
            if not r:
                return None
            chunk_ids = []
            if r["chunk_ids_json"]:
                try:
                    chunk_ids = json.loads(r["chunk_ids_json"])
                except Exception:
                    chunk_ids = []
            return {
                "source_id": r["source_id"],
                "source_type": r["source_type"],
                "url_or_filename": r["url_or_filename"],
                "title": r["title"],
                "ingestion_status": r["ingestion_status"],
                "chunk_count": r["chunk_count"],
                "chunk_ids": chunk_ids,
                "ingestion_timestamp": r["ingestion_timestamp"],
                "error_message": r["error_message"],
            }

    def get_source_by_id(self, source_id: str) -> Optional[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sources WHERE source_id = ?", (source_id,))
            r = cursor.fetchone()
            if not r:
                return None
            chunk_ids = []
            if r["chunk_ids_json"]:
                try:
                    chunk_ids = json.loads(r["chunk_ids_json"])
                except Exception:
                    chunk_ids = []
            return {
                "source_id": r["source_id"],
                "source_type": r["source_type"],
                "url_or_filename": r["url_or_filename"],
                "title": r["title"],
                "ingestion_status": r["ingestion_status"],
                "chunk_count": r["chunk_count"],
                "chunk_ids": chunk_ids,
                "ingestion_timestamp": r["ingestion_timestamp"],
                "error_message": r["error_message"],
            }

    def list_sources(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM sources ORDER BY ingestion_timestamp DESC")
            rows = cursor.fetchall()
            result = []
            for r in rows:
                chunk_ids = []
                if r["chunk_ids_json"]:
                    try:
                        chunk_ids = json.loads(r["chunk_ids_json"])
                    except Exception:
                        chunk_ids = []
                result.append({
                    "source_id": r["source_id"],
                    "source_type": r["source_type"],
                    "url_or_filename": r["url_or_filename"],
                    "title": r["title"],
                    "ingestion_status": r["ingestion_status"],
                    "chunk_count": r["chunk_count"],
                    "chunk_ids": chunk_ids,
                    "ingestion_timestamp": r["ingestion_timestamp"],
                    "error_message": r["error_message"],
                })
            return result

    def delete_source(self, source_id: str) -> Optional[Dict[str, Any]]:
        source = self.get_source_by_id(source_id)
        if not source:
            return None
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))
            conn.commit()
        return source


@lru_cache()
def get_database_service() -> DatabaseService:
    """Returns singleton instance of DatabaseService."""
    return DatabaseService()
