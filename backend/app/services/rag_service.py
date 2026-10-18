import time
import json
import uuid
import logging
from typing import List, Optional
from app.config import get_settings
from app.schemas.chat import ChatRequest, ChatResponse, ChatMessage, SourceReference
from app.services.retrieval_service import get_retrieval_service
from app.services.ollama_service import get_ollama_service
from app.services.vector_store import get_vector_store_service
from app.services.database_service import get_database_service

logger = logging.getLogger("rag_chatbot")


class RagService:
    """Orchestrates end-to-end Retrieval-Augmented Generation pipeline with SQLite conversation history."""

    def __init__(self):
        self.settings = get_settings()
        self.retrieval_service = get_retrieval_service()
        self.ollama_service = get_ollama_service()
        self.vector_store_service = get_vector_store_service()
        self.db = get_database_service()

    def format_context(self, docs) -> str:
        """Formats retrieved document chunks into numbered context blocks with URLs or file names."""
        context_blocks = []
        for i, doc in enumerate(docs, start=1):
            doc_name = doc.metadata.get("document_name", "Unknown Document")
            page_num = doc.metadata.get("page_number")
            url = doc.metadata.get("url")
            page_info = f", Page {page_num}" if page_num else ""
            url_info = f", URL: {url}" if url else ""
            header = f"[Source {i}: {doc_name}{page_info}{url_info}]"
            context_blocks.append(f"{header}\n{doc.page_content.strip()}")
        return "\n\n".join(context_blocks)

    def format_history(self, history: List[ChatMessage]) -> str:
        """Formats the last few conversation turns."""
        if not history:
            return "No previous conversation."
        recent = history[-4:]
        formatted = []
        for msg in recent:
            role_label = "User" if msg.role.lower() == "user" else "Assistant"
            formatted.append(f"{role_label}: {msg.content.strip()}")
        return "\n".join(formatted)

    def _ensure_conversation(self, conversation_id: Optional[str], session_id: str, title: str) -> str:
        """Ensures conversation exists in SQLite database, creating one if needed."""
        cid = conversation_id or str(uuid.uuid4())
        existing = self.db.get_conversation(cid)
        if not existing:
            self.db.create_conversation(
                conversation_id=cid,
                session_id=session_id or "default-user",
                title=title or "Research Chat",
            )
        return cid

    def generate_answer(self, request: ChatRequest) -> ChatResponse:
        """
        Executes complete RAG pipeline:
        1. Checks vector database status
        2. Retrieves top-k matching chunks (files and web URLs)
        3. Constructs prompt
        4. Invokes Llama 2 model
        5. Persists question, answer, and sources to SQLite
        6. Returns structured response
        """
        start_time = time.time()
        question = request.question.strip()
        conv_title = question[:40] if question else "Research Chat"
        conversation_id = self._ensure_conversation(request.conversation_id, request.session_id, conv_title)

        # Record user message in DB
        user_msg_id = str(uuid.uuid4())
        self.db.add_message(
            message_id=user_msg_id,
            conversation_id=conversation_id,
            role="user",
            content=question,
        )

        # Check if vector collection has any documents
        total_indexed_chunks = self.vector_store_service.collection.count()
        if total_indexed_chunks == 0:
            ans = (
                "No documents or websites have been indexed yet. Please upload a PDF/TXT document "
                "or enter a website URL to ask questions based on your indexed knowledge base."
            )
            duration = round(time.time() - start_time, 2)
            # Record assistant response
            self.db.add_message(
                message_id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                role="assistant",
                content=ans,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=duration,
            )
            return ChatResponse(
                question=question,
                answer=ans,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=duration,
                conversation_id=conversation_id,
            )

        # Retrieve relevant chunks
        docs, sources = self.retrieval_service.retrieve_relevant_chunks(
            query=question,
            top_k=self.settings.TOP_K_RESULTS,
            filter_doc_ids=request.document_ids,
        )

        if not docs:
            ans = "I could not find any relevant information in the indexed documents or websites to answer your question."
            duration = round(time.time() - start_time, 2)
            self.db.add_message(
                message_id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                role="assistant",
                content=ans,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=duration,
            )
            return ChatResponse(
                question=question,
                answer=ans,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=duration,
                duration_ms=int(duration * 1000),
                conversation_id=conversation_id,
            )

        context_text = self.format_context(docs)
        history_text = self.format_history(request.history)

        prompt = f"""You are a helpful and precise AI assistant. Answer the question using ONLY the provided Context from indexed documents and websites.
Cite sources directly as [1], [2], etc., corresponding to the sources in the Context. If a source includes a URL, mention it when appropriate.
If the information is not contained in the context, explicitly acknowledge that you do not have enough information and do not invent facts.

Context:
{context_text}

Conversation History:
{history_text}

Question:
{question}

Answer:"""

        # Generate response via Ollama
        answer = self.ollama_service.generate_response(prompt)
        duration = round(time.time() - start_time, 2)

        # Persist assistant response to SQLite
        assistant_msg_id = str(uuid.uuid4())
        sources_payload = [s.model_dump() for s in sources]
        self.db.add_message(
            message_id=assistant_msg_id,
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            sources=sources_payload,
            model=self.settings.LLM_MODEL,
            duration_seconds=duration,
        )

        return ChatResponse(
            question=question,
            answer=answer,
            sources=sources,
            model=self.settings.LLM_MODEL,
            duration_seconds=duration,
            duration_ms=int(duration * 1000),
            conversation_id=conversation_id,
        )

    def stream_answer(self, request: ChatRequest):
        """
        Streams RAG response tokens via JSON lines / SSE for real-time frontend rendering.
        Persists both user question and assistant streaming response to SQLite upon completion.
        """
        start_time = time.time()
        question = request.question.strip()
        conv_title = question[:40] if question else "Research Chat"
        conversation_id = self._ensure_conversation(request.conversation_id, request.session_id, conv_title)

        # Record user message in DB
        self.db.add_message(
            message_id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            role="user",
            content=question,
        )

        total_indexed_chunks = self.vector_store_service.collection.count()
        if total_indexed_chunks == 0:
            no_doc_msg = "No documents or websites indexed yet. Please upload a PDF/TXT or ingest a URL to begin."
            yield json.dumps({
                "type": "error",
                "message": no_doc_msg,
                "conversation_id": conversation_id,
            }) + "\n"
            self.db.add_message(
                message_id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                role="assistant",
                content=no_doc_msg,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=round(time.time() - start_time, 2),
            )
            return

        # Retrieve relevant chunks
        docs, sources = self.retrieval_service.retrieve_relevant_chunks(
            query=question,
            top_k=self.settings.TOP_K_RESULTS,
            filter_doc_ids=request.document_ids,
        )

        # Emit sources first so the frontend can immediately mount the Sources panel!
        yield json.dumps({
            "type": "sources",
            "sources": [s.model_dump() for s in sources],
            "conversation_id": conversation_id,
        }) + "\n"

        if not docs:
            not_found_msg = "I could not find any relevant information in the indexed documents or websites to answer your question."
            yield json.dumps({
                "type": "token",
                "token": not_found_msg,
                "conversation_id": conversation_id,
            }) + "\n"
            duration = round(time.time() - start_time, 2)
            yield json.dumps({
                "type": "done",
                "duration_seconds": duration,
                "duration_ms": int(duration * 1000),
                "model": self.settings.LLM_MODEL,
                "conversation_id": conversation_id,
            }) + "\n"
            self.db.add_message(
                message_id=str(uuid.uuid4()),
                conversation_id=conversation_id,
                role="assistant",
                content=not_found_msg,
                sources=[],
                model=self.settings.LLM_MODEL,
                duration_seconds=duration,
            )
            return

        context_text = self.format_context(docs)
        history_text = self.format_history(request.history)

        prompt = f"""You are a helpful and precise AI assistant. Answer the question using ONLY the provided Context from indexed documents and websites.
Cite sources directly as [1], [2], etc., corresponding to the sources in the Context. If a source includes a URL, mention it when appropriate.
If the information is not contained in the context, explicitly acknowledge that you do not have enough information and do not invent facts.

Context:
{context_text}

Conversation History:
{history_text}

Question:
{question}

Answer:"""

        accumulated_answer = ""
        try:
            for chunk in self.ollama_service.llm.stream(prompt):
                if chunk:
                    accumulated_answer += chunk
                    yield json.dumps({"type": "token", "token": chunk, "conversation_id": conversation_id}) + "\n"
        except Exception as e:
            logger.error(f"Error during Ollama LLM stream: {e}")
            yield json.dumps({
                "type": "error",
                "message": f"LLM error: {str(e)}",
                "conversation_id": conversation_id,
            }) + "\n"
            return

        duration = round(time.time() - start_time, 2)
        # Save assistant message to SQLite
        self.db.add_message(
            message_id=str(uuid.uuid4()),
            conversation_id=conversation_id,
            role="assistant",
            content=accumulated_answer,
            sources=[s.model_dump() for s in sources],
            model=self.settings.LLM_MODEL,
            duration_seconds=duration,
        )

        yield json.dumps({
            "type": "done",
            "duration_seconds": duration,
            "duration_ms": int(duration * 1000),
            "model": self.settings.LLM_MODEL,
            "conversation_id": conversation_id,
            "answer": accumulated_answer,
        }) + "\n"


_rag_service = None

def get_rag_service() -> RagService:
    """Returns singleton RagService instance."""
    global _rag_service
    if _rag_service is None:
        _rag_service = RagService()
    return _rag_service
