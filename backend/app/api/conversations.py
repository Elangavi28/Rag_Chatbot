import uuid
from typing import Optional
from fastapi import APIRouter, HTTPException, status, Query
from app.services.database_service import get_database_service
from app.schemas.history import (
    ConversationCreateRequest,
    ConversationDetailResponse,
    ConversationListResponse,
    ConversationSummary,
    SearchHistoryResponse,
    SearchHistoryResult,
)

router = APIRouter(prefix="", tags=["Conversations & Search History"])


@router.post("/conversations", response_model=ConversationSummary, status_code=status.HTTP_201_CREATED)
async def create_conversation(request: ConversationCreateRequest):
    """
    Creates a new persistent conversation thread.
    """
    db = get_database_service()
    conversation_id = str(uuid.uuid4())
    conv = db.create_conversation(
        conversation_id=conversation_id,
        session_id=request.session_id or "default-user",
        title=request.title or "New Research Chat",
    )
    return ConversationSummary(**conv)


@router.get("/conversations", response_model=ConversationListResponse, status_code=status.HTTP_200_OK)
async def list_conversations(session_id: Optional[str] = Query(None, description="Optional session or user ID filter")):
    """
    List all previously stored conversations sorted by most recent activity.
    """
    db = get_database_service()
    convs = db.list_conversations(session_id=session_id)
    return ConversationListResponse(
        conversations=[ConversationSummary(**c) for c in convs],
        total=len(convs),
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailResponse, status_code=status.HTTP_200_OK)
async def get_conversation(conversation_id: str):
    """
    Retrieve full message and citation history for a specific conversation.
    """
    db = get_database_service()
    conv = db.get_conversation(conversation_id)
    if not conv:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' was not found.",
        )
    return ConversationDetailResponse(**conv)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_200_OK)
async def delete_conversation(conversation_id: str):
    """
    Delete a conversation and its messages.
    Does NOT delete indexed documents or ChromaDB vector chunks.
    """
    db = get_database_service()
    deleted = db.delete_conversation(conversation_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Conversation '{conversation_id}' was not found.",
        )
    return {
        "message": f"Conversation '{conversation_id}' successfully deleted.",
        "conversation_id": conversation_id,
    }


@router.get("/search-history", response_model=SearchHistoryResponse, status_code=status.HTTP_200_OK)
async def search_history(
    q: str = Query(..., min_length=1, description="Keyword to search across previous queries and answers")
):
    """
    Search across past user questions and chatbot answers by keyword.
    """
    db = get_database_service()
    results = db.search_history(keyword=q)
    return SearchHistoryResponse(
        query=q,
        results=[SearchHistoryResult(**r) for r in results],
        total_found=len(results),
    )
