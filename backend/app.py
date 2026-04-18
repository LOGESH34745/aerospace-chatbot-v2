from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
from datetime import datetime
from typing import Optional
from zipfile import BadZipFile

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend.claude_client import ask_groq
from backend.excel_loader import get_knowledge_base
from backend.retriever import retrieve, format_context, get_source_links

app = FastAPI(title="Skyify Aerospace Chatbot API", version="2.2.1")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_path = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")


class SourceLink(BaseModel):
    domain: str
    topic: str
    url: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceLink]
    chat_id: str
    attachment_name: Optional[str] = None


MAX_HISTORY_MESSAGES = 12
MAX_FILE_SIZE_BYTES = 2 * 1024 * 1024
SUPPORTED_FILE_TYPES = {"txt", "md", "csv", "json", "pdf", "docx"}

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "chat_memory.db")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
DB_CONN = sqlite3.connect(DB_PATH, check_same_thread=False)
DB_CONN.row_factory = sqlite3.Row
DB_CONN.execute("PRAGMA foreign_keys = ON")


def db_timestamp() -> str:
    return datetime.utcnow().isoformat() + "Z"


def init_db() -> None:
    DB_CONN.executescript(
        """
        CREATE TABLE IF NOT EXISTS conversations (
            chat_id TEXT PRIMARY KEY,
            user_id TEXT,
            mode TEXT,
            title TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT NOT NULL,
            user_id TEXT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(chat_id) REFERENCES conversations(chat_id) ON DELETE CASCADE
        );
        """
    )

    ensure_db_columns()


def ensure_db_columns() -> None:
    table_columns = {
        "conversations": [("user_id", "TEXT"), ("title", "TEXT")],
        "messages": [("user_id", "TEXT")],
    }

    for table, columns in table_columns.items():
        existing = [row["name"] for row in DB_CONN.execute(f"PRAGMA table_info({table})").fetchall()]
        for name, definition in columns:
            if name not in existing:
                DB_CONN.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
    DB_CONN.commit()


def get_chat_history(chat_id: str) -> list[dict]:
    rows = DB_CONN.execute(
        "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id ASC",
        (chat_id,),
    ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in rows]


def save_conversation_metadata(chat_id: str, user_id: str, mode: str, title: str) -> None:
    now = db_timestamp()
    DB_CONN.execute(
        "INSERT OR IGNORE INTO conversations(chat_id, user_id, mode, title, updated_at) VALUES (?, ?, ?, ?, ?)",
        (chat_id, user_id, mode, title, now),
    )
    DB_CONN.execute(
        "UPDATE conversations SET user_id = ?, mode = ?, title = ?, updated_at = ? WHERE chat_id = ?",
        (user_id, mode, title, now, chat_id),
    )
    DB_CONN.commit()


def persist_message(chat_id: str, user_id: str, role: str, content: str) -> None:
    DB_CONN.execute(
        "INSERT INTO messages(chat_id, user_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
        (chat_id, user_id, role, content, db_timestamp()),
    )
    DB_CONN.commit()


def count_active_conversations() -> int:
    row = DB_CONN.execute("SELECT COUNT(*) AS count FROM conversations").fetchone()
    return row["count"] if row else 0


init_db()

PROBLEM_KEYWORDS = [
    "solve",
    "calculate",
    "find",
    "derive",
    "derivation",
    "numerical",
    "equation",
    "formula",
    "mach",
    "lift",
    "drag",
    "thrust",
    "velocity",
    "pressure",
    "temperature",
    "stability",
    "control",
    "cfd",
    "missile",
    "aircraft",
    "propulsion",
    "uav",
    "drone",
    "wing",
    "aerodynamics",
    "aeroelastic",
    "exam",
    "problem",
    "convert",
    "conversion",
    "unit",
]


def trim_history(history: list[dict]) -> list[dict]:
    return history[-MAX_HISTORY_MESSAGES:]


def extract_text_from_txt(content: bytes) -> str:
    return content.decode("utf-8", errors="ignore")


def extract_text_from_csv(content: bytes) -> str:
    decoded = content.decode("utf-8", errors="ignore")
    reader = csv.reader(io.StringIO(decoded))
    rows = []
    for row in reader:
        rows.append(" | ".join(cell.strip() for cell in row if cell.strip()))
    return "\n".join(rows)


def extract_text_from_json(content: bytes) -> str:
    try:
        obj = json.loads(content.decode("utf-8", errors="ignore"))
        return json.dumps(obj, indent=2)[:12000]
    except json.JSONDecodeError:
        return content.decode("utf-8", errors="ignore")


def extract_text_from_pdf(content: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="PDF support not installed. Add pypdf to requirements."
        ) from exc

    reader = PdfReader(io.BytesIO(content))
    parts = []
    for page in reader.pages[:10]:
        parts.append(page.extract_text() or "")
    return "\n".join(parts)


def extract_text_from_docx(content: bytes) -> str:
    try:
        from docx import Document
    except ImportError as exc:
        raise HTTPException(
            status_code=500,
            detail="DOCX support not installed. Add python-docx to requirements."
        ) from exc

    try:
        document = Document(io.BytesIO(content))
    except BadZipFile as exc:
        raise HTTPException(status_code=400, detail="Invalid DOCX file.") from exc

    return "\n".join(p.text for p in document.paragraphs)


def parse_attachment(filename: str, content: bytes) -> str:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED_FILE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(sorted(SUPPORTED_FILE_TYPES))}",
        )

    if ext in {"txt", "md"}:
        text = extract_text_from_txt(content)
    elif ext == "csv":
        text = extract_text_from_csv(content)
    elif ext == "json":
        text = extract_text_from_json(content)
    elif ext == "pdf":
        text = extract_text_from_pdf(content)
    elif ext == "docx":
        text = extract_text_from_docx(content)
    else:
        text = ""

    cleaned = " ".join(text.split())
    if not cleaned:
        raise HTTPException(
            status_code=400,
            detail="Could not extract readable text from the attached file."
        )
    return cleaned[:12000]


def is_problem_solving_query(question: str) -> bool:
    q = question.lower()
    return any(keyword in q for keyword in PROBLEM_KEYWORDS)


@app.get("/")
async def root():
    index_path = os.path.join(frontend_path, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"status": "Skyify Aerospace Chatbot API is running", "docs": "/docs"}


@app.get("/health")
async def health():
    kb = get_knowledge_base()
    return {
        "status": "ok",
        "knowledge_base_entries": len(kb),
        "active_memories": count_active_conversations(),
        "supported_file_types": sorted(SUPPORTED_FILE_TYPES),
    }


def get_user_history(user_id: str) -> list[dict]:
    rows = DB_CONN.execute(
        "SELECT chat_id, mode, title, updated_at FROM conversations WHERE user_id = ? ORDER BY updated_at DESC",
        (user_id,),
    ).fetchall()

    conversations = []
    for row in rows:
        messages = DB_CONN.execute(
            "SELECT role, content, created_at FROM messages WHERE chat_id = ? ORDER BY id ASC",
            (row["chat_id"],),
        ).fetchall()
        conversations.append(
            {
                "chat_id": row["chat_id"],
                "mode": row["mode"],
                "title": row["title"] or "New conversation",
                "updated_at": row["updated_at"],
                "messages": [
                    {
                        "role": message["role"],
                        "content": message["content"],
                        "created_at": message["created_at"],
                    }
                    for message in messages
                ],
            }
        )

    return conversations


@app.get("/history/{user_id}")
async def history(user_id: str):
    return {"user_id": user_id, "conversations": get_user_history(user_id)}


@app.post("/chat", response_model=ChatResponse)
async def chat(
    message: str = Form(...),
    chat_id: str = Form(...),
    mode: str = Form("learn"),
    user_id: str | None = Form(None),
    title: str = Form("New conversation"),
    file: UploadFile | None = File(default=None),
):
    question = message.strip()
    chat_id = chat_id.strip()

    if not chat_id:
        raise HTTPException(status_code=400, detail="chat_id is required")
    if not question:
        raise HTTPException(status_code=400, detail="Message cannot be empty")
    if len(question) > 2000:
        raise HTTPException(status_code=400, detail="Message too long (max 2000 characters)")

    attachment_context = ""
    attachment_name = None

    if file and file.filename:
        content = await file.read()
        if len(content) > MAX_FILE_SIZE_BYTES:
            raise HTTPException(
                status_code=400,
                detail="Attached file is too large. Maximum size is 2 MB."
            )
        attachment_name = file.filename
        attachment_context = parse_attachment(file.filename, content)

    relevant_entries = retrieve(question, top_k=5)
    has_context = len(relevant_entries) > 0

    if has_context:
        context = format_context(relevant_entries)
        context += "\n\nUse the above knowledge if relevant. Otherwise, use your general aerospace knowledge."
        sources = get_source_links(relevant_entries)
    else:
        context = "Use your general aerospace knowledge to answer clearly and accurately."
        sources = []

    history = get_chat_history(chat_id)
    history_for_ai = trim_history(history)
    mode = mode.strip().lower()

    if mode == "solve" or is_problem_solving_query(question):
        context += (
            "\n\nMode: Solve"
            "\nSolve step by step."
            "\nShow formulas in plain text."
            "\nState assumptions if needed."
            "\nGive final answer clearly with unit."
        )
    elif mode == "exam":
        context += (
            "\n\nMode: Exam"
            "\nWrite the answer in exam style."
            "\nUse structured points."
            "\nKeep it clear, technical, and presentation-ready."
        )
    elif mode == "cfd":
        context += (
            "\n\nMode: CFD"
            "\nExplain CFD concepts clearly."
            "\nInclude governing ideas, flow regime, mesh, solver logic, turbulence model ideas, and result interpretation when relevant."
        )
    elif mode == "units":
        context += (
            "\n\nMode: Unit Converter"
            "\nConvert units clearly step by step."
            "\nShow conversion factor and final answer."
        )
    else:
        context += (
            "\n\nMode: Learn"
            "\nExplain the concept clearly and in a teaching style."
        )

    try:
        answer = await ask_groq(
            question,
            context,
            history=history_for_ai,
            attachment_context=attachment_context,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"AI service error: {str(exc)}") from exc

    save_conversation_metadata(chat_id, user_id or "", mode, title)
    persist_message(chat_id, user_id or "", "user", question)
    persist_message(chat_id, user_id or "", "assistant", answer)

    return ChatResponse(
        answer=answer,
        sources=[SourceLink(**s) for s in sources],
        chat_id=chat_id,
        attachment_name=attachment_name,
    )


@app.delete("/memory/{chat_id}")
async def delete_memory(chat_id: str, user_id: str | None = None):
    if user_id:
        DB_CONN.execute(
            "DELETE FROM conversations WHERE chat_id = ? AND user_id = ?",
            (chat_id, user_id),
        )
    else:
        DB_CONN.execute("DELETE FROM conversations WHERE chat_id = ?", (chat_id,))
    DB_CONN.commit()
    return {"status": "deleted", "chat_id": chat_id}


@app.delete("/memory")
async def clear_memory(user_id: str | None = None):
    if user_id:
        DB_CONN.execute("DELETE FROM messages WHERE user_id = ?", (user_id,))
        DB_CONN.execute("DELETE FROM conversations WHERE user_id = ?", (user_id,))
    else:
        DB_CONN.execute("DELETE FROM messages")
        DB_CONN.execute("DELETE FROM conversations")
    DB_CONN.commit()
    return {"status": "cleared"}