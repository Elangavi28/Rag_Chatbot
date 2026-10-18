import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.utils.url_validator import validate_and_sanitize_url
from app.services.database_service import get_database_service
from fastapi import HTTPException

client = TestClient(app)


def test_url_validator_security():
    # Valid external URL
    clean = validate_and_sanitize_url("example.com")
    assert clean == "https://example.com"

    # Blocked localhost
    with pytest.raises(HTTPException) as exc1:
        validate_and_sanitize_url("http://localhost:8000")
    assert exc1.value.status_code == 400

    # Blocked loopback IP
    with pytest.raises(HTTPException) as exc2:
        validate_and_sanitize_url("http://127.0.0.1:3000")
    assert exc2.value.status_code == 400

    # Blocked cloud metadata
    with pytest.raises(HTTPException) as exc3:
        validate_and_sanitize_url("http://169.254.169.254/latest/meta-data/")
    assert exc3.value.status_code == 400


def test_sqlite_database_service_crud():
    db = get_database_service()

    # 1. Test create conversation
    conv_id = "test-conv-123"
    created = db.create_conversation(conv_id, "test-user", "Test Conversation")
    assert created["conversation_id"] == conv_id
    assert created["title"] == "Test Conversation"

    # 2. Add message to conversation
    msg = db.add_message(
        message_id="msg-1",
        conversation_id=conv_id,
        role="user",
        content="What is quantum computing?",
    )
    assert msg["message_id"] == "msg-1"

    # 3. Add assistant response
    db.add_message(
        message_id="msg-2",
        conversation_id=conv_id,
        role="assistant",
        content="Quantum computing utilizes qubits for superposition.",
        sources=[{"id": 1, "document_name": "quantum.txt", "excerpt": "Qubits allow superposition"}],
    )

    # 4. Search history by keyword
    search_res = db.search_history("qubits")
    assert len(search_res) > 0
    assert "qubits" in search_res[0]["content"].lower()

    # 5. List conversations
    convs = db.list_conversations()
    assert any(c["conversation_id"] == conv_id for c in convs)

    # 6. Delete conversation
    deleted = db.delete_conversation(conv_id)
    assert deleted is True

    # Confirm it's gone
    assert db.get_conversation(conv_id) is None


def test_api_sources_and_history_endpoints():
    # Test GET /api/sources
    res_sources = client.get("/api/sources")
    assert res_sources.status_code == 200
    assert "sources" in res_sources.json()

    # Test GET /api/conversations
    res_convs = client.get("/api/conversations")
    assert res_convs.status_code == 200
    assert "conversations" in res_convs.json()

    # Test POST /api/conversations
    res_create = client.post("/api/conversations", json={"title": "Test REST Chat", "session_id": "test-session"})
    assert res_create.status_code == 201
    created_id = res_create.json()["conversation_id"]

    # Test GET /api/conversations/{id}
    res_get = client.get(f"/api/conversations/{created_id}")
    assert res_get.status_code == 200
    assert res_get.json()["title"] == "Test REST Chat"

    # Test GET /api/search-history
    res_search = client.get("/api/search-history?q=quantum")
    assert res_search.status_code == 200
    assert "results" in res_search.json()

    # Test DELETE /api/conversations/{id}
    res_del = client.delete(f"/api/conversations/{created_id}")
    assert res_del.status_code == 200


def test_ingest_url_validation_rejection():
    # Attempting to ingest forbidden private IP
    res = client.post("/api/ingest-url", json={"url": "http://127.0.0.1:8000/secret"})
    assert res.status_code == 400
    assert "forbidden" in res.json()["detail"].lower() or "restricted" in res.json()["detail"].lower()
