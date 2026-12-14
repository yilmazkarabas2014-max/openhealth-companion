from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

import app as application


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "DB_PATH", tmp_path / "test.sqlite3")
    with TestClient(application.app) as test_client:
        yield test_client


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_home_serves_ui_and_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "OpenHealth Companion" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_create_list_filter_and_delete_entry(client):
    created = client.post(
        "/api/entries",
        json={"kind": "question", "title": "Kontrol randevusu", "body": "Doktora sorulacak soru"},
    )
    assert created.status_code == 201
    entry = created.json()
    assert entry["kind"] == "question"
    assert entry["title"] == "Kontrol randevusu"

    assert len(client.get("/api/entries").json()) == 1
    assert len(client.get("/api/entries?kind=question").json()) == 1
    assert client.get("/api/entries?kind=note").json() == []

    deleted = client.delete(f"/api/entries/{entry['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/entries").json() == []


def test_rejects_unsupported_filter(client):
    response = client.get("/api/entries?kind=unknown")
    assert response.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"kind": "invalid", "title": "Başlık", "body": "Metin"},
        {"kind": "note", "title": "   ", "body": "Metin"},
        {"kind": "note", "title": "Başlık", "body": "   "},
        {"kind": "note", "title": "x" * 161, "body": "Metin"},
    ],
)
def test_rejects_invalid_entry_payload(client, payload):
    assert client.post("/api/entries", json=payload).status_code == 422


def test_delete_missing_entry_returns_404(client):
    assert client.delete("/api/entries/99999").status_code == 404


def test_explainer_returns_503_when_local_ollama_is_unavailable(client, monkeypatch):
    class OfflineClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            request = httpx.Request("POST", "http://127.0.0.1:11434/api/generate")
            raise httpx.ConnectError("offline", request=request)

    monkeypatch.setattr(application.httpx, "AsyncClient", OfflineClient)
    response = client.post("/api/ai/explain", json={"term": "hemoglobin"})
    assert response.status_code == 503
    assert "Local AI is unavailable" in response.json()["detail"]


def test_explainer_rejects_blank_term(client):
    response = client.post("/api/ai/explain", json={"term": "  "})
    assert response.status_code == 422


def test_static_assets_are_served(client):
    response = client.get("/static/not-a-real-asset.js")
    assert response.status_code == 404
    # The actual HTML entry point is served at / and must reference the API.
    home = client.get("/")
    assert 'id="entry-form"' in home.text
    assert '"/api/entries"' in home.text


def test_explainer_handles_non_object_local_response(client, monkeypatch):
    class InvalidPayloadResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return ["not", "an", "object"]

    class InvalidPayloadClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return InvalidPayloadResponse()

    monkeypatch.setattr(application.httpx, "AsyncClient", InvalidPayloadClient)
    response = client.post("/api/ai/explain", json={"term": "hemoglobin"})
    assert response.status_code == 503
    assert "Local AI is unavailable" in response.json()["detail"]


def test_rejects_cross_origin_api_writes(client):
    response = client.post(
        "/api/entries",
        headers={"Origin": "https://attacker.example"},
        json={"kind": "note", "title": "x", "body": "y"},
    )
    assert response.status_code == 403
    assert client.get("/api/entries").json() == []


def test_allows_same_origin_api_writes(client):
    response = client.post(
        "/api/entries",
        headers={"Origin": "http://testserver"},
        json={"kind": "note", "title": "Local", "body": "Test"},
    )
    assert response.status_code == 201


def test_rejects_untrusted_host(client):
    response = client.get("/", headers={"Host": "attacker.example"})
    assert response.status_code == 400
