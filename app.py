"""OpenHealth Companion: encrypted, local-first health information organizer."""
from __future__ import annotations

import hashlib
import ipaddress
import hmac
import io
import json
import os
import secrets
import sqlite3
import tempfile
import threading
import zlib
import time
import zipfile
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from typing import Literal

import httpx
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

APP_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("OPENHEALTH_DB_PATH", str(APP_DIR / "data" / "openhealth.sqlite3")))
OLLAMA_URL = os.getenv("OPENHEALTH_OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OPENHEALTH_OLLAMA_MODEL", "llama3.2")
MAX_TEXT = 5000
SESSION_SECONDS = 30 * 60
MAX_BACKUP_BYTES = 25 * 1024 * 1024
AAD = b"openhealth-entry-v1"
DB_LOCK = threading.RLock()
SESSIONS: dict[str, tuple[bytes, float]] = {}
LOGIN_FAILURES: dict[str, list[float]] = {}


@contextmanager
def connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DB_LOCK:
        conn = sqlite3.connect(DB_PATH, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _create_encrypted_entries(conn: sqlite3.Connection, table: str = "entries") -> None:
    conn.execute(f"""
        CREATE TABLE {table} (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nonce BLOB NOT NULL,
            ciphertext BLOB NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)


def initialize_database() -> None:
    with connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS app_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        if not _table_columns(conn, "entries"):
            _create_encrypted_entries(conn)


def _derive_key(password: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode("utf-8"))


def _verifier(key: bytes) -> str:
    return hmac.new(key, b"openhealth-password-verifier-v1", hashlib.sha256).hexdigest()


def _encrypt_record(key: bytes, record: dict) -> tuple[bytes, bytes]:
    nonce = secrets.token_bytes(12)
    plaintext = json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return nonce, AESGCM(key).encrypt(nonce, plaintext, AAD)


def _decrypt_record(key: bytes, nonce: bytes, ciphertext: bytes) -> dict:
    try:
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, AAD)
        value = json.loads(plaintext.decode("utf-8"))
    except (InvalidTag, ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Encrypted record integrity check failed.") from exc
    if not isinstance(value, dict):
        raise HTTPException(status_code=500, detail="Encrypted record format is invalid.")
    return value


def _set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO app_meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def _get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    row = conn.execute("SELECT value FROM app_meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else None


def _migrate_legacy_entries(conn: sqlite3.Connection, key: bytes) -> None:
    conn.execute("PRAGMA secure_delete=ON")
    columns = _table_columns(conn, "entries")
    if not columns:
        _create_encrypted_entries(conn)
        return
    if {"kind", "title", "body", "created_at", "updated_at"}.issubset(columns):
        conn.execute("ALTER TABLE entries RENAME TO entries_legacy_plaintext")
        _create_encrypted_entries(conn)
        legacy_rows = conn.execute("SELECT * FROM entries_legacy_plaintext ORDER BY id").fetchall()
        for row in legacy_rows:
            record = {"kind": row["kind"], "title": row["title"], "body": row["body"]}
            nonce, ciphertext = _encrypt_record(key, record)
            conn.execute(
                "INSERT INTO entries(id,nonce,ciphertext,created_at,updated_at) VALUES(?,?,?,?,?)",
                (row["id"], nonce, ciphertext, row["created_at"], row["updated_at"]),
            )
        conn.execute("DROP TABLE entries_legacy_plaintext")
        return
    if not {"id", "nonce", "ciphertext", "created_at", "updated_at"}.issubset(columns):
        raise HTTPException(status_code=500, detail="Unrecognized database schema; data migration stopped safely.")


def _setup_complete() -> bool:
    with connection() as conn:
        return _get_meta(conn, "password_verifier") is not None


def _new_session(response: Response, key: bytes) -> None:
    token = secrets.token_urlsafe(32)
    SESSIONS[token] = (key, time.monotonic() + SESSION_SECONDS)
    response.set_cookie(
        "openhealth_session", token, max_age=SESSION_SECONDS, httponly=True,
        secure=False, samesite="strict", path="/",
    )


def _session_key(request: Request) -> bytes:
    token = request.cookies.get("openhealth_session")
    item = SESSIONS.get(token or "")
    if not item:
        raise HTTPException(status_code=401, detail="Please unlock the local vault.")
    key, expires = item
    if expires <= time.monotonic():
        SESSIONS.pop(token, None)
        raise HTTPException(status_code=401, detail="Session expired. Unlock the local vault again.")
    return key


def _login_limited(request: Request) -> str:
    host = request.client.host if request.client else "local"
    now = time.monotonic()
    attempts = [stamp for stamp in LOGIN_FAILURES.get(host, []) if now - stamp < 300]
    LOGIN_FAILURES[host] = attempts
    if len(attempts) >= 5:
        raise HTTPException(status_code=429, detail="Too many attempts. Wait five minutes and try again.")
    return host


def _record_failed_login(host: str) -> None:
    LOGIN_FAILURES.setdefault(host, []).append(time.monotonic())


def _verify_password(conn: sqlite3.Connection, password: str) -> bytes | None:
    salt_hex = _get_meta(conn, "password_salt")
    expected = _get_meta(conn, "password_verifier")
    if not salt_hex or not expected:
        return None
    key = _derive_key(password, bytes.fromhex(salt_hex))
    return key if hmac.compare_digest(_verifier(key), expected) else None


def _create_vault(password: str) -> bytes:
    if len(password) < 14:
        raise HTTPException(status_code=422, detail="Use a passphrase of at least 14 characters.")
    salt = secrets.token_bytes(16)
    key = _derive_key(password, salt)
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if _get_meta(conn, "password_verifier"):
            raise HTTPException(status_code=409, detail="The vault is already configured.")
        _migrate_legacy_entries(conn, key)
        _set_meta(conn, "password_salt", salt.hex())
        _set_meta(conn, "password_verifier", _verifier(key))
        _set_meta(conn, "crypto_version", "1")
    # Remove remnants of pre-encryption plaintext rows from WAL and free pages.
    with DB_LOCK:
        maintenance = sqlite3.connect(DB_PATH, timeout=10)
        try:
            maintenance.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            maintenance.execute("VACUUM")
            maintenance.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            maintenance.close()
    return key


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield
    SESSIONS.clear()


app = FastAPI(
    title="OpenHealth Companion",
    description="A local-first organizer for personal health notes and appointment preparation.",
    version="0.2.0",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "::1", "testserver"])
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


class EntryCreate(BaseModel):
    kind: Literal["note", "question", "medication", "measurement"]
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1, max_length=MAX_TEXT)

    @field_validator("title", "body")
    @classmethod
    def strip_nonempty(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class EntryOut(BaseModel):
    id: int
    kind: str
    title: str
    body: str
    created_at: str
    updated_at: str


class PasswordPayload(BaseModel):
    password: str = Field(min_length=14, max_length=256)


class PasswordChangePayload(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=14, max_length=256)


class ExplainRequest(BaseModel):
    term: str = Field(min_length=2, max_length=240)

    @field_validator("term")
    @classmethod
    def strip_term(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Please enter a term.")
        return value


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.middleware("http")
async def loopback_clients_only(request: Request, call_next):
    client_host = request.client.host if request.client else ""
    if client_host != "testclient":
        try:
            if not ipaddress.ip_address(client_host).is_loopback:
                return JSONResponse(status_code=403, content={"detail": "This application accepts loopback connections only."})
        except ValueError:
            return JSONResponse(status_code=403, content={"detail": "This application accepts loopback connections only."})
    return await call_next(request)


@app.middleware("http")
async def same_origin_api_writes(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
        origin = request.headers.get("origin")
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() != request.headers.get("host", "").lower():
                return JSONResponse(status_code=403, content={"detail": "Cross-origin API writes are not allowed."})
    return await call_next(request)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(APP_DIR / "static" / "index.html")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "storage": "encrypted local SQLite" if _setup_complete() else "local SQLite; vault setup required",
        "ai": "optional local Ollama",
    }


@app.get("/api/auth/status")
def auth_status(request: Request):
    authenticated = False
    try:
        _session_key(request)
        authenticated = True
    except HTTPException:
        pass
    return {"setup_required": not _setup_complete(), "authenticated": authenticated}


@app.post("/api/auth/setup")
def auth_setup(payload: PasswordPayload, response: Response):
    key = _create_vault(payload.password)
    _new_session(response, key)
    return {"status": "unlocked", "message": "Encrypted vault created."}


@app.post("/api/auth/login")
def auth_login(payload: PasswordPayload, request: Request, response: Response):
    host = _login_limited(request)
    with connection() as conn:
        key = _verify_password(conn, payload.password)
    if key is None:
        _record_failed_login(host)
        raise HTTPException(status_code=401, detail="Incorrect passphrase.")
    LOGIN_FAILURES.pop(host, None)
    _new_session(response, key)
    return {"status": "unlocked"}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response):
    token = request.cookies.get("openhealth_session")
    if token:
        SESSIONS.pop(token, None)
    response.delete_cookie("openhealth_session", path="/", httponly=True, samesite="strict")
    return {"status": "locked"}


@app.post("/api/auth/change-password")
def auth_change_password(payload: PasswordChangePayload, request: Request, response: Response):
    old_key = _session_key(request)
    new_salt = secrets.token_bytes(16)
    new_key = _derive_key(payload.new_password, new_salt)
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        actual_old_key = _verify_password(conn, payload.current_password)
        if actual_old_key is None or not hmac.compare_digest(old_key, actual_old_key):
            raise HTTPException(status_code=401, detail="Current passphrase is incorrect.")
        rows = conn.execute("SELECT * FROM entries ORDER BY id").fetchall()
        replacements = []
        for row in rows:
            record = _decrypt_record(old_key, row["nonce"], row["ciphertext"])
            nonce, ciphertext = _encrypt_record(new_key, record)
            replacements.append((nonce, ciphertext, row["id"]))
        for nonce, ciphertext, entry_id in replacements:
            conn.execute("UPDATE entries SET nonce=?,ciphertext=? WHERE id=?", (nonce, ciphertext, entry_id))
        _set_meta(conn, "password_salt", new_salt.hex())
        _set_meta(conn, "password_verifier", _verifier(new_key))
    token = request.cookies.get("openhealth_session")
    SESSIONS.clear()
    if token:
        SESSIONS[token] = (new_key, time.monotonic() + SESSION_SECONDS)
    response.set_cookie("openhealth_session", token or "", max_age=SESSION_SECONDS, httponly=True, secure=False, samesite="strict", path="/")
    return {"status": "password_changed"}


@app.get("/api/entries", response_model=list[EntryOut])
def list_entries(request: Request, kind: str | None = Query(default=None)):
    key = _session_key(request)
    if kind and kind not in {"note", "question", "medication", "measurement"}:
        raise HTTPException(status_code=400, detail="Unsupported entry type.")
    with connection() as conn:
        rows = conn.execute("SELECT * FROM entries ORDER BY updated_at DESC").fetchall()
    records = []
    for row in rows:
        record = _decrypt_record(key, row["nonce"], row["ciphertext"])
        if kind is None or record.get("kind") == kind:
            records.append({"id": row["id"], **record, "created_at": row["created_at"], "updated_at": row["updated_at"]})
    return records


@app.post("/api/entries", response_model=EntryOut, status_code=201)
def create_entry(payload: EntryCreate, request: Request):
    key = _session_key(request)
    now = datetime.now(timezone.utc).isoformat()
    nonce, ciphertext = _encrypt_record(key, {"kind": payload.kind, "title": payload.title, "body": payload.body})
    with connection() as conn:
        cur = conn.execute(
            "INSERT INTO entries(nonce,ciphertext,created_at,updated_at) VALUES(?,?,?,?)",
            (nonce, ciphertext, now, now),
        )
        entry_id = cur.lastrowid
    return {"id": entry_id, "kind": payload.kind, "title": payload.title, "body": payload.body, "created_at": now, "updated_at": now}


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int, request: Request):
    _session_key(request)
    with connection() as conn:
        cur = conn.execute("DELETE FROM entries WHERE id=?", (entry_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Entry not found.")


@app.post("/api/ai/explain")
async def explain_term(payload: ExplainRequest, request: Request):
    _session_key(request)
    parsed_ollama = urlsplit(OLLAMA_URL)
    try:
        ollama_is_loopback = parsed_ollama.hostname == "localhost" or (
            parsed_ollama.hostname is not None and ipaddress.ip_address(parsed_ollama.hostname).is_loopback
        )
    except ValueError:
        ollama_is_loopback = False
    if parsed_ollama.scheme not in {"http", "https"} or not ollama_is_loopback or parsed_ollama.username or parsed_ollama.password:
        raise HTTPException(status_code=503, detail="The configured Ollama endpoint must be a local loopback address.")
    prompt = (
        "Explain this health-related term in plain language for general education: "
        f"{payload.term!r}. Do not diagnose anyone, infer a condition, recommend treatment, "
        "interpret personal test results, or suggest changing medication. State uncertainty "
        "and advise discussing personal concerns with a qualified clinician. Keep it under "
        "180 words."
    )
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            result = await client.post(
                f"{OLLAMA_URL.rstrip('/')}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            )
            result.raise_for_status()
            data = result.json()
            if not isinstance(data, dict) or not isinstance(data.get("response"), str):
                raise ValueError("Invalid local model response")
            answer = data["response"].strip()
            if not answer:
                raise ValueError("Empty response")
            answer = answer[:6000]
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(status_code=503, detail="Local AI is unavailable. Start the configured local Ollama service and try again.")
    return {
        "explanation": answer,
        "notice": "Educational information only; not a diagnosis or medical advice.",
        "model": OLLAMA_MODEL,
        "processing": "local Ollama endpoint",
    }


@app.get("/api/backup")
def create_backup(request: Request):
    _session_key(request)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with DB_LOCK:
        with tempfile.TemporaryDirectory(dir=DB_PATH.parent) as temp_dir:
            snapshot = Path(temp_dir) / "vault.sqlite3"
            source = sqlite3.connect(DB_PATH, timeout=10)
            destination = sqlite3.connect(snapshot)
            try:
                source.backup(destination)
                result = destination.execute("PRAGMA integrity_check").fetchone()[0]
                if result != "ok":
                    raise HTTPException(status_code=500, detail="Database integrity check failed; backup cancelled.")
            finally:
                destination.close()
                source.close()
            manifest = {
                "format": "openhealth-encrypted-backup",
                "version": 1,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "database_encrypted": True,
            }
            output = io.BytesIO()
            with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("manifest.json", json.dumps(manifest, separators=(",", ":")))
                archive.write(snapshot, "database.sqlite3")
    backup_bytes = output.getvalue()
    if len(backup_bytes) > MAX_BACKUP_BYTES:
        raise HTTPException(status_code=413, detail="Vault is larger than the prototype backup limit of 25 MB.")
    return Response(
        content=backup_bytes,
        media_type="application/vnd.openhealth.backup+zip",
        headers={"Content-Disposition": 'attachment; filename="openhealth-encrypted-backup.ohb"'},
    )


@app.post("/api/backup/restore")
async def restore_backup(request: Request):
    key = _session_key(request)
    declared = request.headers.get("content-length")
    if declared:
        try:
            if int(declared) > MAX_BACKUP_BYTES:
                raise HTTPException(status_code=413, detail="Backup file is too large.")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header.") from exc
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_BACKUP_BYTES:
            raise HTTPException(status_code=413, detail="Backup file is too large.")
        body.extend(chunk)
    raw = bytes(body)
    if not raw:
        raise HTTPException(status_code=400, detail="Backup file is empty.")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if set(archive.namelist()) != {"manifest.json", "database.sqlite3"} or len(archive.infolist()) != 2:
                raise ValueError("Unexpected archive contents")
            manifest_info = archive.getinfo("manifest.json")
            database_info = archive.getinfo("database.sqlite3")
            if manifest_info.file_size > 4096 or database_info.file_size > MAX_BACKUP_BYTES:
                raise ValueError("Archive member too large")
            manifest = json.loads(archive.read("manifest.json"))
            if not isinstance(manifest, dict):
                raise ValueError("Manifest must be an object")
            if manifest.get("format") != "openhealth-encrypted-backup" or manifest.get("version") != 1 or manifest.get("database_encrypted") is not True:
                raise ValueError("Unsupported backup format")
            database_bytes = archive.read("database.sqlite3")
    except (zipfile.BadZipFile, KeyError, ValueError, json.JSONDecodeError, OSError, RuntimeError, zlib.error, EOFError):
        raise HTTPException(status_code=400, detail="Backup file is invalid or unsupported.")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=DB_PATH.parent, suffix=".restore", delete=False) as temp_file:
            temp_file.write(database_bytes)
            temp_path = Path(temp_file.name)
        check = sqlite3.connect(temp_path)
        try:
            if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
            columns = {row[1] for row in check.execute("PRAGMA table_info(entries)").fetchall()}
            if not {"id", "nonce", "ciphertext", "created_at", "updated_at"}.issubset(columns):
                raise ValueError("Backup schema mismatch")
            salt_hex = check.execute("SELECT value FROM app_meta WHERE key='password_salt'").fetchone()
            verifier = check.execute("SELECT value FROM app_meta WHERE key='password_verifier'").fetchone()
            crypto_version = check.execute("SELECT value FROM app_meta WHERE key='crypto_version'").fetchone()
            if not salt_hex or not verifier or not crypto_version or crypto_version[0] != "1" or not hmac.compare_digest(_verifier(key), verifier[0]):
                raise ValueError("Backup belongs to a different vault password")
            for row in check.execute("SELECT nonce,ciphertext FROM entries").fetchall():
                _decrypt_record(key, row[0], row[1])
        finally:
            check.close()
        with DB_LOCK:
            for suffix in ("-wal", "-shm"):
                sidecar = Path(str(DB_PATH) + suffix)
                if sidecar.exists():
                    sidecar.unlink()
            os.replace(temp_path, DB_PATH)
            temp_path = None
    except (sqlite3.DatabaseError, OSError, ValueError, HTTPException):
        raise HTTPException(status_code=400, detail="Backup could not be restored. The current vault was not intentionally overwritten.")
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()
    return {"status": "restored", "message": "Encrypted backup restored successfully."}
