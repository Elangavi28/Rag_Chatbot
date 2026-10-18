import asyncio
from typing import List, Optional
from fastapi import APIRouter, HTTPException, status, Query
from app.services.web_ingestion_service import get_web_ingestion_service
from app.services.database_service import get_database_service
from app.schemas.history import (
    IngestUrlRequest,
    IngestUrlResponse,
    SourceMetadata,
    SourceListResponse,
    SourceDeleteResponse,
)

router = APIRouter(prefix="", tags=["Web Ingestion & Sources"])


@router.post("/ingest-url", response_model=IngestUrlResponse, status_code=status.HTTP_201_CREATED)
async def ingest_website_url(request: IngestUrlRequest):
    """
    Ingests and indexes readable text from a website URL using LangChain's WebBaseLoader,
    stores document chunks with URL metadata in ChromaDB, and tracks source in SQLite.
    """
    web_service = get_web_ingestion_service()
    result = await asyncio.to_thread(
        web_service.ingest_url,
        raw_url=request.url,
        refresh=request.refresh,
    )
    return IngestUrlResponse(
        message=result["message"],
        source=SourceMetadata(**result["source"]),
        reindexed=result["reindexed"],
    )


@router.get("/sources", response_model=SourceListResponse, status_code=status.HTTP_200_OK)
async def list_sources():
    """
    Retrieve all indexed website and document sources with chunk counts and ingestion status.
    """
    db = get_database_service()
    sources = db.list_sources()
    return SourceListResponse(
        sources=[SourceMetadata(**s) for s in sources],
        total_sources=len(sources),
    )


@router.delete("/sources/{source_id}", response_model=SourceDeleteResponse, status_code=status.HTTP_200_OK)
async def delete_source(source_id: str):
    """
    Removes an indexed website source from SQLite and deletes its associated vector chunks from ChromaDB.
    """
    web_service = get_web_ingestion_service()
    deleted_chunks = await asyncio.to_thread(web_service.delete_source, source_id)
    return SourceDeleteResponse(
        message=f"Source '{source_id}' and all associated vector chunks were successfully deleted.",
        source_id=source_id,
        deleted_chunks_count=deleted_chunks,
    )
