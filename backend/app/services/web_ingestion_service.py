import os
import hashlib
import uuid
from datetime import datetime
from typing import List, Dict, Any, Tuple
from fastapi import HTTPException, status
from langchain_community.document_loaders import WebBaseLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

from app.config import get_settings
from app.utils.url_validator import validate_and_sanitize_url
from app.services.vector_store import get_vector_store_service
from app.services.database_service import get_database_service


class WebIngestionService:
    """
    Handles fetching readable text from website URLs via LangChain's WebBaseLoader,
    sanitizing and chunking the content, embedding via Ollama, and saving metadata
    in ChromaDB and SQLite.
    """

    def __init__(self):
        self.settings = get_settings()
        self.vector_store = get_vector_store_service()
        self.db = get_database_service()

        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.CHUNK_SIZE,
            chunk_overlap=self.settings.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", "! ", "? ", "; ", " ", ""],
            length_function=len,
        )

    def generate_source_id(self, url: str) -> str:
        """Generates deterministic source ID from URL."""
        return "url_" + hashlib.sha256(url.strip().lower().encode("utf-8")).hexdigest()[:16]

    def ingest_url(self, raw_url: str, refresh: bool = False) -> Dict[str, Any]:
        """
        1. Validates URL against SSRF and resolves DNS
        2. Checks if URL is already indexed (returns existing if not refreshing)
        3. Loads text via WebBaseLoader
        4. Splits into chunks with chunk_id, url, page title, and timestamp metadata
        5. Embeds & persists chunks to ChromaDB
        6. Persists source metadata to SQLite
        """
        clean_url = validate_and_sanitize_url(raw_url)
        source_id = self.generate_source_id(clean_url)

        # Check existing in SQLite
        existing_source = self.db.get_source_by_url(clean_url)
        is_already_indexed = self.vector_store.is_document_indexed(source_id)

        if existing_source and is_already_indexed and not refresh:
            return {
                "message": f"Website '{clean_url}' is already indexed in the knowledge base.",
                "source": existing_source,
                "reindexed": False,
            }

        # If refresh is requested and previously indexed, remove previous chunks first
        if is_already_indexed or existing_source:
            try:
                self.vector_store.delete_document(source_id)
            except Exception:
                pass

        # Load webpage with WebBaseLoader
        # Configure headers to identify bot politely and avoid getting blocked
        os.environ["USER_AGENT"] = self.settings.USER_AGENT
        headers = {
            "User-Agent": self.settings.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

        try:
            loader = WebBaseLoader(
                web_paths=[clean_url],
                header_template=headers,
                continue_on_failure=False,
            )
            raw_docs = loader.load()
        except Exception as e:
            err_msg = f"Failed to fetch content from URL '{clean_url}': {str(e)}"
            self.db.upsert_source(
                source_id=source_id,
                source_type="url",
                url_or_filename=clean_url,
                title="Unknown",
                ingestion_status="failed",
                error_message=err_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=err_msg,
            )

        if not raw_docs:
            err_msg = f"No content could be retrieved from '{clean_url}'."
            self.db.upsert_source(
                source_id=source_id,
                source_type="url",
                url_or_filename=clean_url,
                title="Unknown",
                ingestion_status="failed",
                error_message=err_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=err_msg,
            )

        # Extract webpage title and content
        first_doc = raw_docs[0]
        page_title = first_doc.metadata.get("title") or clean_url
        full_text = "\n\n".join(doc.page_content for doc in raw_docs).strip()

        if not full_text or len(full_text) < 20:
            err_msg = (
                f"Webpage at '{clean_url}' contains insufficient readable text (empty or client-rendered JavaScript page)."
            )
            self.db.upsert_source(
                source_id=source_id,
                source_type="url",
                url_or_filename=clean_url,
                title=page_title,
                ingestion_status="failed",
                error_message=err_msg,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err_msg,
            )

        # Split into chunks
        raw_chunks = self.text_splitter.split_text(full_text)
        now_iso = datetime.utcnow().isoformat()

        chunk_docs: List[Document] = []
        chunk_ids: List[str] = []

        for idx, chunk_text in enumerate(raw_chunks):
            chunk_id = f"{source_id}_c{idx}"
            chunk_ids.append(chunk_id)
            doc = Document(
                page_content=chunk_text,
                metadata={
                    "document_id": source_id,
                    "document_name": page_title,
                    "url": clean_url,
                    "source_type": "url",
                    "chunk_id": chunk_id,
                    "chunk_index": idx,
                    "file_type": "url",
                    "uploaded_at": now_iso,
                },
            )
            chunk_docs.append(doc)

        # Store in ChromaDB
        self.vector_store.add_documents(
            documents=chunk_docs,
            document_id=source_id,
            filename=page_title,
            file_size_bytes=len(full_text.encode("utf-8")),
            uploaded_at=now_iso,
        )

        # Record in SQLite database
        source_meta = self.db.upsert_source(
            source_id=source_id,
            source_type="url",
            url_or_filename=clean_url,
            title=page_title,
            ingestion_status="success",
            chunk_count=len(chunk_docs),
            chunk_ids=chunk_ids,
        )

        return {
            "message": f"Successfully indexed website '{clean_url}' into {len(chunk_docs)} vector chunks.",
            "source": source_meta,
            "reindexed": bool(is_already_indexed or existing_source),
        }

    def delete_source(self, source_id: str) -> int:
        """
        Removes chunks from ChromaDB and metadata from SQLite.
        """
        deleted_count = 0
        try:
            deleted_count = self.vector_store.delete_document(source_id)
        except HTTPException:
            pass  # Document might only exist in SQLite or vice versa

        self.db.delete_source(source_id)
        return deleted_count


_web_ingestion_service = None

def get_web_ingestion_service() -> WebIngestionService:
    global _web_ingestion_service
    if _web_ingestion_service is None:
        _web_ingestion_service = WebIngestionService()
    return _web_ingestion_service
