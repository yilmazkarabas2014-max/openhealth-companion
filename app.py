"""OpenHealth Companion: private, local-first health information organizer."""
from __future__ import annotations

import os
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, field_validator

APP_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("OPENHEALTH_DB_PATH", str(APP_DIR / "data" / "openhealth.sqlite3")))
OLLAMA_URL = os.getenv("OPENHEALTH_OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.getenv("OPENHEALTH_OLLAMA_MODEL", "llama3.2")
MAX_TEXT = 5000


@contextmanager
def connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        yield conn
        conn.commit()
    finally:
        conn.close()


def initialize_database() -> None:
    with connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL CHECK(kind IN ('note','question','medication','measurement')),
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="OpenHealth Companion",
    description="A local-first organizer for personal health notes and appointment preparation.",
    version="0.1.0",
    docs_url="/api/docs",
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
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response


@app.middleware("http")
async def same_origin_api_writes(request: Request, call_next):
    # Browser-originated writes must come from this same origin.
    # Requests without Origin (local CLI clients and tests) remain supported.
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
    return {"status": "ok", "storage": "local SQLite", "ai": "optional local Ollama"}


@app.get("/api/entries", response_model=list[EntryOut])
def list_entries(kind: str | None = Query(default=None)):
    if kind and kind not in {"note", "question", "medication", "measurement"}:
        raise HTTPException(status_code=400, detail="Unsupported entry type.")
    with connection() as conn:
        if kind:
            rows = conn.execute(
                "SELECT * FROM entries WHERE kind=? ORDER BY updated_at DESC", (kind,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM entries ORDER BY updated_at DESC").fetchall()
    return [dict(row) for row in rows]


@app.post("/api/entries", response_model=EntryOut, status_code=201)
def create_entry(payload: EntryCreate):
    now = datetime.now(timezone.utc).isoformat()
    with connection() as conn:
        cur = conn.execute(
            "INSERT INTO entries(kind,title,body,created_at,updated_at) VALUES(?,?,?,?,?)",
            (payload.kind, payload.title, payload.body, now, now),
        )
        row = conn.execute("SELECT * FROM entries WHERE id=?", (cur.lastrowid,)).fetchone()
    return dict(row)


@app.delete("/api/entries/{entry_id}", status_code=204)
def delete_entry(entry_id: int):
    with connection() as conn:
        cur = conn.execute("DELETE FROM entries WHERE id=?", (entry_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Entry not found.")


@app.post("/api/ai/explain")
async def explain_term(payload: ExplainRequest):
    """Explain a general health term with an opt-in, local Ollama model only."""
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
            if not isinstance(data, dict):
                raise ValueError("Invalid local model response")
            raw_answer = data.get("response")
            if not isinstance(raw_answer, str):
                raise ValueError("Missing local model response")
            answer = raw_answer.strip()
            if not answer:
                raise ValueError("Empty response")
            # Bound the response size before returning it to the browser.
            answer = answer[:6000]
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(
            status_code=503,
            detail="Local AI is unavailable. Install and start Ollama, then try again.",
        )
    return {
        "explanation": answer,
        "notice": "Educational information only; not a diagnosis or medical advice.",
        "model": OLLAMA_MODEL,
        "processing": "local Ollama endpoint",
    }
