from __future__ import annotations

import io
import json
import sqlite3
import zipfile

import httpx
import pytest
from fastapi.testclient import TestClient

import app as application

PASSWORD = "correct horse battery staple"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "DB_PATH", tmp_path / "test.sqlite3")
    application.SESSIONS.clear()
    application.LOGIN_FAILURES.clear()
    with TestClient(application.app) as test_client:
        setup = test_client.post("/api/auth/setup", json={"password": PASSWORD})
        assert setup.status_code == 200
        yield test_client
    application.SESSIONS.clear()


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
    assert "Şifreli kasanızı oluşturun" in response.text


def test_auth_required_after_logout(client):
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/entries").status_code == 401
    assert client.post("/api/entries", json={"kind": "note", "title": "x", "body": "y"}).status_code == 401
    assert client.post("/api/ai/explain", json={"term": "hemoglobin"}).status_code == 401


def test_login_and_logout(client):
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"password": PASSWORD})
    assert response.status_code == 200
    assert client.get("/api/entries").status_code == 200
    client.post("/api/auth/logout")
    assert client.get("/api/entries").status_code == 401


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
    assert client.delete(f"/api/entries/{entry['id']}").status_code == 204
    assert client.get("/api/entries").json() == []


def test_entry_content_is_encrypted_in_sqlite(client, tmp_path, monkeypatch):
    secret_title = "private synthetic title"
    secret_body = "synthetic sensitive note text"
    response = client.post("/api/entries", json={"kind": "note", "title": secret_title, "body": secret_body})
    assert response.status_code == 201
    with sqlite3.connect(application.DB_PATH) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(entries)")}
        assert {"nonce", "ciphertext"}.issubset(columns)
        row = conn.execute("SELECT nonce,ciphertext FROM entries").fetchone()
    assert secret_title.encode() not in row[1]
    assert secret_body.encode() not in row[1]
    assert len(row[0]) == 12


def test_rejects_unsupported_filter(client):
    assert client.get("/api/entries?kind=unknown").status_code == 400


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
    assert client.post("/api/ai/explain", json={"term": "  "}).status_code == 422


def test_static_assets_are_served(client):
    response = client.get("/static/not-a-real-asset.js")
    assert response.status_code == 404
    home = client.get("/")
    assert 'id="entry-form"' in home.text
    assert '"/api/entries"' in home.text
    assert 'id="auth-form"' in home.text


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
    assert client.get("/", headers={"Host": "attacker.example"}).status_code == 400


def test_password_change_reencrypts_entries_and_invalidates_other_sessions(client):
    created = client.post("/api/entries", json={"kind": "note", "title": "Private", "body": "Keep this"})
    assert created.status_code == 201
    response = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "a much stronger new vault phrase"},
    )
    assert response.status_code == 200
    assert client.get("/api/entries").json()[0]["body"] == "Keep this"
    client.post("/api/auth/logout")
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "a much stronger new vault phrase"}).status_code == 200


def test_encrypted_backup_restore_round_trip(client):
    client.post("/api/entries", json={"kind": "measurement", "title": "Synthetic test", "body": "120/80"})
    backup = client.get("/api/backup")
    assert backup.status_code == 200
    assert backup.headers["content-type"].startswith("application/vnd.openhealth.backup")
    client.post("/api/entries", json={"kind": "note", "title": "Later", "body": "Remove after restore"})
    assert len(client.get("/api/entries").json()) == 2
    restored = client.post("/api/backup/restore", content=backup.content, headers={"Content-Type": "application/octet-stream"})
    assert restored.status_code == 200
    entries = client.get("/api/entries").json()
    assert len(entries) == 1
    assert entries[0]["title"] == "Synthetic test"


def test_restore_rejects_corrupt_backup_without_losing_current_data(client):
    client.post("/api/entries", json={"kind": "note", "title": "Keep", "body": "Current"})
    response = client.post("/api/backup/restore", content=b"not a zip", headers={"Content-Type": "application/octet-stream"})
    assert response.status_code == 400
    assert client.get("/api/entries").json()[0]["title"] == "Keep"


def test_restore_rejects_backup_from_another_vault(client):
    client.post("/api/entries", json={"kind": "note", "title": "Keep", "body": "Current"})
    backup = client.get("/api/backup").content
    client.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "different strong vault passphrase"})
    response = client.post("/api/backup/restore", content=backup, headers={"Content-Type": "application/octet-stream"})
    assert response.status_code == 400
    assert client.get("/api/entries").json()[0]["title"] == "Keep"


def test_migrates_existing_plaintext_database_on_first_vault_setup(tmp_path, monkeypatch):
    db_path = tmp_path / "legacy.sqlite3"
    monkeypatch.setattr(application, "DB_PATH", db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )
        """)
        conn.execute(
            "INSERT INTO entries(kind,title,body,created_at,updated_at) VALUES(?,?,?,?,?)",
            ("note", "Legacy synthetic title", "Legacy synthetic body", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
        )
    with TestClient(application.app) as legacy_client:
        setup = legacy_client.post("/api/auth/setup", json={"password": PASSWORD})
        assert setup.status_code == 200
        entry = legacy_client.get("/api/entries").json()[0]
        assert entry["title"] == "Legacy synthetic title"
        with sqlite3.connect(db_path) as conn:
            columns = {row[1] for row in conn.execute("PRAGMA table_info(entries)")}
            assert "ciphertext" in columns
            assert "title" not in columns
    application.SESSIONS.clear()


def test_rejects_short_setup_password(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "DB_PATH", tmp_path / "short.sqlite3")
    with TestClient(application.app) as setup_client:
        response = setup_client.post("/api/auth/setup", json={"password": "too-short"})
        assert response.status_code == 422


def test_rejects_non_loopback_network_clients(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "DB_PATH", tmp_path / "network.sqlite3")
    with TestClient(application.app, client=("203.0.113.10", 1234)) as remote_client:
        response = remote_client.get("/api/health")
        assert response.status_code == 403


def test_rejects_non_local_ollama_endpoint(client, monkeypatch):
    monkeypatch.setattr(application, "OLLAMA_URL", "https://example.invalid")
    response = client.post("/api/ai/explain", json={"term": "hemoglobin"})
    assert response.status_code == 503
    assert "loopback" in response.json()["detail"]


def test_restore_rejects_non_object_manifest(client):
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("manifest.json", json.dumps(["not", "an", "object"]))
        archive.writestr("database.sqlite3", b"not a database")
    response = client.post("/api/backup/restore", content=payload.getvalue(), headers={"Content-Type": "application/octet-stream"})
    assert response.status_code == 400


def test_backup_refuses_to_exceed_prototype_size_limit(client, monkeypatch):
    client.post("/api/entries", json={"kind": "note", "title": "test", "body": "test"})
    monkeypatch.setattr(application, "MAX_BACKUP_BYTES", 128)
    response = client.get("/api/backup")
    assert response.status_code == 413


def test_session_expires_and_requires_unlock_again(client, monkeypatch):
    monkeypatch.setattr(application.time, "monotonic", lambda: 10**9)
    response = client.get("/api/entries")
    assert response.status_code == 401


def test_health_reports_vault_setup_required_before_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(application, "DB_PATH", tmp_path / "unconfigured.sqlite3")
    with TestClient(application.app) as unconfigured_client:
        response = unconfigured_client.get("/api/health")
        assert response.status_code == 200
        assert response.json()["storage"] == "local SQLite; vault setup required"


def _rewrite_backup(backup_bytes, transform):
    source = zipfile.ZipFile(io.BytesIO(backup_bytes))
    payload = {name: source.read(name) for name in source.namelist()}
    source.close()
    transform(payload)
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in payload.items():
            archive.writestr(name, content)
    return output.getvalue()


def _assert_restore_rejected_without_data_loss(client, payload):
    response = client.post(
        "/api/backup/restore",
        content=payload,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert response.status_code == 400
    entries = client.get("/api/entries")
    assert entries.status_code == 200
    assert ("Keep current vault", "Current synthetic data") in [
        (item["title"], item["body"]) for item in entries.json()
    ]


def test_restore_rejects_empty_upload_without_losing_current_data(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    _assert_restore_rejected_without_data_loss(client, b"")


def test_restore_rejects_missing_archive_member_without_losing_current_data(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    backup = client.get("/api/backup").content

    def remove_database(payload):
        payload.pop("database.sqlite3")

    _assert_restore_rejected_without_data_loss(client, _rewrite_backup(backup, remove_database))


def test_restore_rejects_unexpected_archive_member_without_losing_current_data(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    backup = client.get("/api/backup").content

    def add_unexpected_file(payload):
        payload["unexpected.txt"] = b"unexpected"

    _assert_restore_rejected_without_data_loss(client, _rewrite_backup(backup, add_unexpected_file))


def test_restore_rejects_valid_zip_with_invalid_sqlite_without_data_loss(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    backup = client.get("/api/backup").content

    def corrupt_database(payload):
        payload["database.sqlite3"] = b"this is not a SQLite database"

    _assert_restore_rejected_without_data_loss(client, _rewrite_backup(backup, corrupt_database))


def test_restore_rejects_tampered_encrypted_entry_without_data_loss(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Backup entry", "body": "Encrypted backup data"
    })
    backup = client.get("/api/backup").content
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })

    def tamper_ciphertext(payload):
        database = application.DB_PATH.parent / "tampered.sqlite3"
        database.write_bytes(payload["database.sqlite3"])
        conn = sqlite3.connect(database)
        try:
            conn.execute("PRAGMA journal_mode=DELETE")
            row = conn.execute("SELECT id, ciphertext FROM entries ORDER BY id LIMIT 1").fetchone()
            altered = bytes([row[1][0] ^ 1]) + row[1][1:]
            conn.execute("UPDATE entries SET ciphertext=? WHERE id=?", (altered, row[0]))
            conn.commit()
        finally:
            conn.close()
        payload["database.sqlite3"] = database.read_bytes()
        database.unlink()

    _assert_restore_rejected_without_data_loss(client, _rewrite_backup(backup, tamper_ciphertext))


def test_restore_rejects_unsupported_manifest_version_without_losing_current_data(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    backup = client.get("/api/backup").content

    def change_version(payload):
        manifest = json.loads(payload["manifest.json"])
        manifest["version"] = 999
        payload["manifest.json"] = json.dumps(manifest).encode()

    _assert_restore_rejected_without_data_loss(client, _rewrite_backup(backup, change_version))


def test_restore_rejects_duplicate_archive_members_without_losing_current_data(client):
    client.post("/api/entries", json={
        "kind": "note", "title": "Keep current vault", "body": "Current synthetic data"
    })
    backup = client.get("/api/backup").content
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(backup)) as source, zipfile.ZipFile(output, "w") as target:
        for name in source.namelist():
            target.writestr(name, source.read(name))
        with pytest.warns(UserWarning, match="Duplicate name"):
            target.writestr("manifest.json", b"{}")
    _assert_restore_rejected_without_data_loss(client, output.getvalue())
