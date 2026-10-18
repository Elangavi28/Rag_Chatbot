# NexusRAG — End-to-End RAG Chatbot

An enterprise-grade, locally running Retrieval-Augmented Generation (RAG) chatbot application built with **FastAPI**, **ChromaDB**, **Ollama (Qwen2.5 7B & Nomic Embed Text)**, **LangChain**, **SQLite**, and **React (Vite)**.

NexusRAG enables users to upload PDF and TXT documents, ingest online articles and documentation via website URLs, chunk and index them into persistent vector storage, and query them with natural language questions. Responses are generated strictly from retrieved document excerpts using a local Qwen2.5 (7B) model, complete with source citations, page numbers, similarity scores, and persistent multi-session conversation history.

---

## 📸 Interface & Live Demo Showcase

### 💬 Interactive RAG Workspace & Grounded Sources
> Modern 3-pane layout featuring a permanently visible left sidebar with search history and instant upload actions, real-time grounded Q&A with Qwen2.5 7B, and an interactive right-hand retrieved sources panel.

![NexusRAG Interactive Workspace & Retrieved Sources](docs/images/nexusrag-demo-chat.png)

<details>
<summary><b>🔍 Click to view additional workflow interfaces (Welcome Hub & Real-Time Reasoning)</b></summary>

<br>

#### 1. Multi-Document Knowledge Base & Exploration Hub
> Document library rail displaying indexed chunk counts, file sizes, bulk selection, and dynamically populated starter questions.

![NexusRAG Document Library and Welcome Screen](docs/images/nexusrag-welcome.png)

#### 2. Live Reasoning & Thought Progression
> Real-time pipeline step indicator (`Searching documents` → `Reading passages` → `Writing answer`) with instant generation cancellation.

![NexusRAG Thought Step Indicator](docs/images/nexusrag-streaming-step.png)

</details>

---

## 1. System Architecture & Data Flow

```mermaid
flowchart TD
    subgraph Frontend["React Frontend (Vite)"]
        UI[Document Upload, Web URL Modal & Chat Interface]
        HistPanel[Persistent Chat History Sidebar]
    end

    subgraph Backend["FastAPI Backend Server (:8000)"]
        API[API Endpoints: /documents, /ingest-url, /chat, /conversations, /sources]
        DP[Document Processor: PyPDF & RecursiveTextSplitter]
        WBL[Web Loader: WebBaseLoader with SSRF Protection]
        RS[Retrieval Service & Prompt Synthesizer]
        DBService[SQLite Database Service: history.db]
    end

    subgraph VectorDB["ChromaDB Vector Store (Persistent)"]
        Coll[(Collection: rag_knowledge_base)]
    end

    subgraph RelationalDB["SQLite Database"]
        HistDB[(history.db: conversations, messages, queries)]
    end

    subgraph LocalOllama["Ollama Local Inference Server (:11434)"]
        EmbedModel[nomic-embed-text (768d)]
        LLM[Qwen2.5 (7B)]
    end

    %% Ingestion Pipeline
    UI -->|1a. Upload PDF / TXT| API
    UI -->|1b. Submit Web URL| API
    API -->|2a. File Text Extraction| DP
    API -->|2b. Validate & Fetch URL| WBL
    WBL -->|Extract Content| DP
    DP -->|3. Split Chunks (800 chars / 150 overlap)| DP
    DP -->|4. Generate Embeddings| EmbedModel
    EmbedModel -->|5. Store Embeddings + Metadata| Coll

    %% Retrieval & Generation Pipeline
    UI -->|6. Ask Question| API
    API -->|7. Embed Query| EmbedModel
    EmbedModel -->|8. Cosine Similarity Search| Coll
    Coll -->|9. Top-K Chunks + Page #| RS
    RS -->|10. Synthesize Grounded Prompt| LLM
    LLM -->|11. Generate Answer| RS
    RS -->|12. Save Q&A to SQLite| DBService
    DBService -->|Persist History| HistDB
    RS -->|13. Return Answer + Source Citations| UI
    HistPanel <-->|Load & Filter History| API
```

---

## 2. Technology Stack

### Backend
- **Python 3.9+ / 3.14**: Core backend language
- **FastAPI**: Modern, asynchronous web framework for RESTful APIs
- **Uvicorn**: High-performance ASGI server
- **LangChain & LangChain-Chroma & LangChain-Ollama & LangChain-Community**: RAG orchestration, `WebBaseLoader` for web scraping, and vector store integrations
- **SQLite3**: Lightweight, persistent relational database for conversation sessions, messages, and search query history
- **PyPDF**: PDF text and page-by-page metadata extraction
- **Pydantic & Pydantic-Settings**: Request/response validation and environment configuration
- **ChromaDB**: Lightweight, local persistent vector database

### Local AI Inference
- **Ollama**: Local model execution engine
- **Qwen2.5 (7B)**: State-of-the-art open-weights language model for grounded response generation
- **nomic-embed-text**: 768-dimensional Ollama-compatible embedding model

### Frontend
- **React 19**: Interactive component UI
- **Vite 8**: Ultra-fast build tool and development server
- **Lucide React**: Clean vector iconography
- **Vanilla CSS**: Custom glassmorphism design system, dark mode, responsive 3-pane layout

---

## 3. Project Directory Structure

```text
Rag_projets/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                     # FastAPI app, lifespan, CORS, error handling
│   │   ├── config.py                   # Pydantic BaseSettings (.env loader)
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── health.py               # /health and /health/ollama endpoints
│   │   │   ├── documents.py            # /documents/upload, list, and delete
│   │   │   ├── sources.py              # /api/ingest-url and /api/sources endpoints
│   │   │   ├── conversations.py        # /api/conversations and /api/search-history
│   │   │   └── chat.py                 # /chat RAG query endpoint
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── document_processor.py   # Text extraction and Recursive splitter
│   │   │   ├── web_ingestion_service.py# WebBaseLoader URL extraction & chunking
│   │   │   ├── database_service.py     # SQLite persistence for conversations & queries
│   │   │   ├── embedding_service.py    # Ollama embeddings wrapper
│   │   │   ├── vector_store.py         # Persistent ChromaDB client & operations
│   │   │   ├── retrieval_service.py    # Cosine similarity search & sources builder
│   │   │   ├── rag_service.py          # Grounded prompt engineering & pipeline
│   │   │   └── ollama_service.py       # Ollama LLM client & health checker
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py                 # ChatRequest, ChatResponse, SourceReference
│   │   │   ├── document.py             # DocumentInfo, DocumentUploadResponse, etc.
│   │   │   ├── sources.py              # UrlIngestRequest, UrlIngestResponse, SourceItem
│   │   │   └── history.py              # Conversation, Message, SearchQuery schemas
│   │   └── utils/
│   │       ├── __init__.py
│   │       ├── file_validation.py      # Extension, size, sanitization, SHA256 ID
│   │       └── url_validator.py        # Strict SSRF, IP, scheme, and domain validation
│   ├── data/
│   │   ├── chroma/                     # ChromaDB persistent SQLite & vector files
│   │   ├── uploads/                    # Local storage for uploaded files
│   │   └── history.db                  # SQLite database for chat & search history
│   ├── requirements.txt                # Exact, compatible Python packages
│   ├── .env.example                    # Template environment variables
│   └── .env                            # Active configuration
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatWindow.jsx          # Header, message scroll, suggested queries
│   │   │   ├── ChatMessage.jsx         # User & assistant bubbles, metadata
│   │   │   ├── ChatInput.jsx           # Auto-resizing textarea with Enter to submit
│   │   │   ├── ChatHistorySidebar.jsx  # Persistent left sidebar: search & conversations
│   │   │   ├── DocumentUpload.jsx      # Drag-and-drop dropzone with validation
│   │   │   ├── DocumentList.jsx        # Document cards, chunk counts, delete action
│   │   │   ├── UrlIngestModal.jsx      # Modal dialog for ingesting website URLs
│   │   │   └── SourceReferences.jsx    # Collapsible source citations & excerpts
│   │   ├── services/
│   │   │   └── api.js                  # Frontend API client (chat, docs, URLs, history)
│   │   ├── App.jsx                     # Top-level state and 3-pane sidebar layout
│   │   ├── main.jsx                    # React DOM root entry
│   │   └── index.css                   # Glassmorphic dark design system
│   ├── package.json
│   ├── vite.config.js
│   └── index.html
├── docs/
│   └── images/
│       ├── nexusrag-demo-chat.png      # Interactive chat & source reference panel
│       ├── nexusrag-welcome.png        # Knowledge base & starter prompts overview
│       └── nexusrag-streaming-step.png # Real-time pipeline thought indicator
├── .gitignore
└── README.md
```

---

## 4. Prerequisites

1. **Python**: Version 3.9 or higher (Python 3.9, 3.10, 3.11, 3.12, 3.14).
2. **Node.js**: Version 18 or higher (with `npm`).
3. **Ollama**: Installed from [ollama.ai](https://ollama.ai) and running locally.

---

## 5. Ollama Setup & Model Pull Commands

Before launching the backend, start Ollama and download the required models:

```bash
# 1. Start Ollama (if not already running as a Windows service)
ollama serve

# 2. Pull the Qwen2.5 7B generation model (approx 4.7 GB)
ollama pull qwen2.5:7b

# 3. Pull the Nomic Embed Text embedding model (approx 274 MB)
ollama pull nomic-embed-text

# 4. Verify installed models
ollama list
```

> **Why separate models?**
> - `nomic-embed-text` converts document passages, web pages, and user questions into compact 768-dimensional numerical vectors optimized for semantic similarity search.
> - `qwen2.5:7b` is the generative autoregressive LLM that reads the retrieved context and formulates natural language answers with high reasoning quality.

---

## 6. Installation & Environment Setup

### A. Backend Setup

```bash
# 1. Navigate to the backend directory
cd d:/Rag_projets/rag-chatbot/backend

# 2. Create a virtual environment (Windows PowerShell)
python -m venv venv

# 3. Activate the virtual environment
.\venv\Scripts\Activate.ps1
# (or in CMD: .\venv\Scripts\activate.bat)

# 4. Install backend dependencies
pip install -r requirements.txt

# 5. Verify .env configuration (defaults are pre-configured)
# Copy from .env.example if needed:
# cp .env.example .env
```

### B. Frontend Setup

```bash
# 1. Navigate to the frontend directory
cd d:/Rag_projets/rag-chatbot/frontend

# 2. Install npm dependencies
npm install
```

---

## 7. Starting the Application

Open two terminal windows:

### Terminal 1: Backend Server (FastAPI)
```bash
cd d:/Rag_projets/rag-chatbot/backend
.\venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Backend API**: `http://127.0.0.1:8000`
- **Interactive Swagger Docs**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`

### Terminal 2: Frontend Server (React + Vite)
```bash
cd d:/Rag_projets/rag-chatbot/frontend
npm run dev
```
- **Web Interface**: `http://127.0.0.1:5173`

---

## 8. Configuration Reference (`.env`)

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `HOST` | `127.0.0.1` | Host address to bind the FastAPI server |
| `PORT` | `8000` | Port for the FastAPI server |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | URL of the local Ollama daemon |
| `LLM_MODEL` | `qwen2.5:7b` | Model name for chat completion in Ollama |
| `EMBEDDING_MODEL`| `nomic-embed-text` | Model name for vector embeddings |
| `CHROMA_PERSIST_DIRECTORY` | `./data/chroma` | Local directory where ChromaDB stores SQLite & HNSW index |
| `CHROMA_COLLECTION_NAME` | `rag_knowledge_base` | Dedicated vector collection name |
| `UPLOAD_DIRECTORY` | `./data/uploads` | Path where uploaded original files are saved |
| `CHUNK_SIZE` | `800` | Maximum character length of each chunk |
| `CHUNK_OVERLAP` | `150` | Character overlap between consecutive chunks to retain context |
| `MAX_FILE_SIZE_MB` | `15` | Maximum upload size per file |
| `ALLOWED_EXTENSIONS` | `pdf,txt,docx` | Allowed file formats |
| `TOP_K_RESULTS` | `4` | Number of most relevant chunks retrieved per query |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins for CORS |

### Why Chunk Size and Overlap Matter:
- **Chunk Size (800)**: Chunks that are too large dilute semantic focus; chunks that are too small split coherent explanations across boundaries. 800 characters provides 2-3 focused paragraphs.
- **Chunk Overlap (150)**: Overlapping guarantees that terms and sentence structures situated at chunk boundaries are not sliced apart, preserving vital semantic context for retrieval.

---

## 9. API Reference & Sample Requests

### 1. Health Checks
#### `GET /health`
```bash
curl http://127.0.0.1:8000/health
```
```json
{
  "status": "healthy",
  "service": "rag-chatbot-backend",
  "timestamp": "2026-10-18T12:00:00.000000",
  "vector_db": {
    "status": "connected",
    "collection": "rag_knowledge_base",
    "total_indexed_chunks": 180
  }
}
```

#### `GET /health/ollama`
```bash
curl http://127.0.0.1:8000/health/ollama
```
```json
{
  "status": "ok",
  "connected": true,
  "base_url": "http://localhost:11434",
  "llm_model": "qwen2.5:7b",
  "llm_installed": true,
  "embedding_model": "nomic-embed-text",
  "embedding_installed": true,
  "installed_models": ["nomic-embed-text:latest", "qwen2.5:7b:latest"]
}
```

### 2. Document & Web URL Ingestion

#### `POST /documents/upload`
Uploads a document via `multipart/form-data`:
```bash
curl -X POST -F "file=@RAG_Complete_Notes.pdf" http://127.0.0.1:8000/documents/upload
```
```json
{
  "message": "Successfully indexed 'RAG_Complete_Notes.pdf' into 42 vector chunks.",
  "document": {
    "document_id": "21c7b7a317433761",
    "filename": "RAG_Complete_Notes.pdf",
    "file_type": ".pdf",
    "file_size_bytes": 1048576,
    "chunk_count": 42,
    "uploaded_at": "2026-10-18T06:00:00.000000"
  }
}
```

#### `POST /api/ingest-url`
Ingests and chunks a public webpage with SSRF protections:
```bash
curl -X POST http://127.0.0.1:8000/api/ingest-url \
  -H "Content-Type: application/json" \
  -d '{"url": "https://python.langchain.com/docs/introduction/"}'
```
```json
{
  "message": "Successfully scraped and indexed URL into 12 chunks.",
  "source": {
    "source_id": "url_d98f7e2a",
    "source_type": "url",
    "title": "Introduction | LangChain",
    "url": "https://python.langchain.com/docs/introduction/",
    "chunk_count": 12,
    "created_at": "2026-10-18T06:15:00.000000"
  }
}
```

#### `GET /api/sources` or `GET /documents`
Returns all indexed knowledge sources (both uploaded files and indexed URLs):
```bash
curl http://127.0.0.1:8000/api/sources
```

#### `DELETE /documents/{document_id}`
```bash
curl -X DELETE http://127.0.0.1:8000/documents/21c7b7a317433761
```

### 3. Persistent Conversation & Search History

#### `GET /api/conversations`
List all user conversation sessions:
```bash
curl http://127.0.0.1:8000/api/conversations
```

#### `GET /api/conversations/{conversation_id}/messages`
Retrieve all Q&A turns for an active conversation:
```bash
curl http://127.0.0.1:8000/api/conversations/conv_abc123/messages
```

#### `GET /api/search-history`
Filter previous questions and searches:
```bash
curl "http://127.0.0.1:8000/api/search-history?query=rag"
```

### 4. RAG Chat
#### `POST /chat`
```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is RAG?",
    "conversation_id": "conv_abc123",
    "history": []
  }'
```
```json
{
  "question": "What is RAG?",
  "answer": "Based on the provided Context, RAG stands for Retrieval-Augmented Generation. It is a technique that allows a Large Language Model (LLM) to answer questions using information retrieved from external documents...",
  "sources": [
    {
      "document_id": "21c7b7a317433761",
      "document_name": "RAG_Complete_Notes.pdf",
      "page_number": 1,
      "chunk_id": "21c7b7a317433761_p1_c0",
      "excerpt": "Retrieval-Augmented Generation (RAG)\nBeginner-friendly notes for learning RAG with LangChain...",
      "relevance_score": 0.78
    }
  ],
  "model": "qwen2.5:7b",
  "duration_seconds": 12.4
}
```

---

## 10. End-to-End Testing Checklist

- [x] **Backend Health**: `GET /health` returns status `healthy` with connected ChromaDB.
- [x] **Ollama Health**: `GET /health/ollama` confirms `qwen2.5:7b` and `nomic-embed-text` are ready.
- [x] **PDF & TXT Ingestion**: Extracts page-aware chunks and stores them in ChromaDB.
- [x] **WebBase URL Ingestion**: Validates URLs against SSRF/private networks, scrapes readable content, and indexes into vector storage.
- [x] **SQLite Chat & Search History**: Automatically tracks conversation sessions, messages, and search queries in `history.db`.
- [x] **Permanent Sidebar Navigation**: Chat history is visible at all times with real-time title search and inline session switching.
- [x] **Duplicate Ingestion Prevention**: Uploading an identical document returns its existing record without redundant re-indexing.
- [x] **Empty Knowledge Base Handling**: When no documents are uploaded, the chatbot informs the user to upload a document or add a URL first.
- [x] **Grounded RAG Retrieval**: When asking document-specific questions, Qwen2.5 7B answers strictly from retrieved context and cites sources with page numbers and similarity scores.
- [x] **Document & Source Deletion**: `DELETE /documents/{id}` purges all chunks from ChromaDB and updates counts immediately.
- [x] **Database Persistence**: Restarting the FastAPI server preserves all vector embeddings in `./data/chroma` and chat history in `./data/history.db`.
- [x] **Frontend Experience**: Drag-and-drop file upload, URL modal, realtime status pills, message bubbles, collapsible source references drawer, preset sample questions, and clear chat.

---

## 11. Troubleshooting & FAQ

### 1. "Cannot connect to Ollama at http://localhost:11434"
- **Cause**: Ollama background service is not running.
- **Solution**: Open a terminal and run `ollama serve`. Verify with `curl http://localhost:11434/api/tags`.

### 2. "Model 'qwen2.5:7b' not found in Ollama"
- **Cause**: The model has not been pulled to your local machine.
- **Solution**: Run `ollama pull qwen2.5:7b` (and `ollama pull nomic-embed-text` for embeddings).

### 3. "No extractable text found in PDF"
- **Cause**: The PDF is an image scan without a digital text layer.
- **Solution**: PyPDF extracts embedded digital text. Scanned or photo PDFs require Optical Character Recognition (OCR) such as Tesseract or an OCR pre-processor before text can be extracted.

### 4. CORS Errors in Browser
- **Cause**: Frontend origin not listed in backend CORS configuration.
- **Solution**: Ensure your frontend URL (e.g., `http://127.0.0.1:5173`) is listed in `CORS_ORIGINS` inside `backend/.env`.

### 5. Slow Generation on First Question
- **Explanation**: The first time Qwen2.5 7B runs, Ollama loads the model weights from disk into memory. Subsequent queries are significantly faster as the model remains cached in RAM/VRAM.

---

## 12. NexusRAG 3-Pane UI Redesign & Theme Guide

### Design Overview
- **Default Theme**: Midnight dark theme (`#111110` base, `#1A1918` surface, `#2DD4BF` teal accent, Inter + JetBrains Mono typography).
- **Light Theme**: Warm light "paper" theme (`#FAF8F5` base, `#FFFFFF` surfaces, `#0F766E` teal accent).
- **3-Pane Desktop Layout**:
  1. **Permanent History & Ingestion Rail (280px)**:
     - Header with app brand and real-time backend health badge.
     - `+ New Conversation` primary action.
     - Fast real-time search field to filter previous chats and question threads.
     - Active conversation list with turn counts, relative timestamps, and deletion.
     - Bottom-docked source counters (`Indexed Sources` + chunk count) with quick-access `+ Upload Files` and `+ Add Website URL` buttons.
  2. **Chat Workspace (Adaptive center column)**:
     - Minimal top bar with conversation title, `Clear Chat`, theme toggle, and collapsible `Sources` trigger.
     - Clean message thread supporting user messages, assistant reasoning, and inline citation chips.
     - Bottom prompt composer with document scope filter (`All documents` or targeted source), fast keyboard shortcuts, and send button.
  3. **Sources Panel (Collapsible right rail)**:
     - Displays retrieved source passages with similarity percentage badges, document/URL badges, page numbers, and expandable excerpts.
     - Interactive click-through highlighting matching passages cited in the assistant's reply.

### Keyboard Shortcuts
- `/` — Focus question composer
- `Esc` — Close modals / slide-over drawers and dismiss active citation highlight
- `Enter` — Send question (`Shift + Enter` for multi-line prompt)

### How to Switch Themes
Click the **Sun / Moon** icon in the chat header bar. Your preference is automatically stored in `localStorage` under `nexusrag_theme` and defaults to system `prefers-color-scheme` on first launch.
Click the **Sun / Moon** icon in the chat header bar. Your preference is automatically stored in `localStorage` under `nexusrag_theme` and defaults to system `prefers-color-scheme` on first launch.

### Hardware Speed Optimization Tip
If CPU generation takes longer on lower-spec hardware with Qwen2.5 (7B), streaming tokens makes the response feel immediate. To cut actual response times further:
1. Pull a lighter local model: `ollama run qwen2.5:3b` or `ollama run llama3.2:3b`
2. Update `LLM_MODEL=qwen2.5:3b` in `backend/.env`.
