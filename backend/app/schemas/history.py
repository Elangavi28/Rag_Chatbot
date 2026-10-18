from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field


class IngestUrlRequest(BaseModel):
    """Request payload to ingest and index a website URL."""
    url: str = Field(..., description="Website URL to ingest and index")
    refresh: bool = Field(default=False, description="If True, re-fetches and overwrites previous indexed version")


class SourceMetadata(BaseModel):
    """Metadata describing an indexed source (Website URL or file)."""
    source_id: str = Field(..., description="Unique source identifier")
    source_type: str = Field(default="url", description="Type of source: 'url' or 'file'")
    url_or_filename: str = Field(..., description="URL or filename")
    title: Optional[str] = Field(None, description="Extracted web page title or document name")
    ingestion_status: str = Field(..., description="Status: 'success', 'pending', 'failed'")
    chunk_count: int = Field(default=0, description="Number of text chunks indexed in ChromaDB")
    chunk_ids: List[str] = Field(default_factory=list, description="IDs of chunks in ChromaDB")
    ingestion_timestamp: str = Field(..., description="ISO 8601 timestamp of ingestion")
    error_message: Optional[str] = Field(None, description="Error details if ingestion failed")


class IngestUrlResponse(BaseModel):
    """Response returned upon URL ingestion."""
    message: str = Field(..., description="Status message")
    source: SourceMetadata = Field(..., description="Metadata of the ingested source")
    reindexed: bool = Field(default=False, description="True if an existing entry was refreshed")


class SourceListResponse(BaseModel):
    """Response listing all indexed website and document sources."""
    sources: List[SourceMetadata] = Field(default_factory=list, description="List of all sources")
    total_sources: int = Field(..., description="Total count of sources")


class SourceDeleteResponse(BaseModel):
    """Response returned when an indexed source is deleted."""
    message: str = Field(..., description="Confirmation message")
    source_id: str = Field(..., description="ID of deleted source")
    deleted_chunks_count: int = Field(..., description="Number of ChromaDB chunks deleted")


class ConversationCreateRequest(BaseModel):
    """Request to create a new conversation session."""
    title: Optional[str] = Field(default="New Research Chat", description="Title for conversation")
    session_id: Optional[str] = Field(default="default-user", description="Session or user ID")


class MessageItem(BaseModel):
    """Single message entry in conversation history."""
    message_id: str = Field(..., description="Unique message UUID")
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Message text content")
    sources: List[Dict[str, Any]] = Field(default_factory=list, description="Retrieved source citations")
    model: Optional[str] = Field(None, description="LLM model name")
    duration_seconds: Optional[float] = Field(None, description="Response generation duration")
    created_at: str = Field(..., description="ISO 8601 timestamp")


class ConversationDetailResponse(BaseModel):
    """Full detail of a conversation including all message history."""
    conversation_id: str = Field(..., description="Unique conversation UUID")
    session_id: str = Field(..., description="User or session identifier")
    title: str = Field(..., description="Conversation title")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")
    messages: List[MessageItem] = Field(default_factory=list, description="List of turns")


class ConversationSummary(BaseModel):
    """Summary of a conversation for list/sidebar display."""
    conversation_id: str = Field(..., description="Unique conversation UUID")
    session_id: str = Field(..., description="User or session identifier")
    title: str = Field(..., description="Conversation title")
    created_at: str = Field(..., description="Creation timestamp")
    updated_at: str = Field(..., description="Last update timestamp")
    message_count: int = Field(default=0, description="Total number of messages")


class ConversationListResponse(BaseModel):
    """List of all conversations."""
    conversations: List[ConversationSummary] = Field(default_factory=list)
    total: int = Field(...)


class SearchHistoryResult(BaseModel):
    """Item matching a keyword search across past conversations."""
    message_id: str = Field(..., description="Message UUID")
    conversation_id: str = Field(..., description="Conversation UUID")
    conversation_title: str = Field(..., description="Title of parent conversation")
    session_id: str = Field(..., description="User / session ID")
    role: str = Field(..., description="'user' or 'assistant'")
    content: str = Field(..., description="Matched message content excerpt")
    created_at: str = Field(..., description="Timestamp")


class SearchHistoryResponse(BaseModel):
    """Results from searching conversation history."""
    query: str = Field(..., description="Search keyword used")
    results: List[SearchHistoryResult] = Field(default_factory=list)
    total_found: int = Field(...)
