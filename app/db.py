"""SQLite + FTS5 schema and database access helpers."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    act_code TEXT NOT NULL UNIQUE,
    act_title TEXT NOT NULL,
    source_file TEXT NOT NULL,
    ingested_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    act_code TEXT NOT NULL,
    section_number TEXT NOT NULL,
    title TEXT NOT NULL,
    chapter TEXT,
    text TEXT NOT NULL,
    is_omitted INTEGER NOT NULL DEFAULT 0,
    is_schedule INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL,
    UNIQUE(act_code, section_number)
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    section_id INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
    act_code TEXT NOT NULL,
    section_number TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB NOT NULL
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    chunk_id UNINDEXED,
    section_id UNINDEXED,
    act_code,
    section_number,
    title,
    text
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT NOT NULL,
    answer_text TEXT NOT NULL,
    citations_json TEXT NOT NULL,
    retrieved_sections_json TEXT NOT NULL,
    refused INTEGER NOT NULL DEFAULT 0,
    refusal_reason TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS threads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL,
    name TEXT NOT NULL CHECK(length(name) BETWEEN 1 AND 120),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS thread_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    thread_id INTEGER NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    answer_id INTEGER NOT NULL REFERENCES answers(id),
    sources_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(thread_id, answer_id)
);
CREATE TABLE IF NOT EXISTS pins (
    thread_id INTEGER NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    section_id INTEGER NOT NULL REFERENCES sections(id),
    text_snapshot TEXT NOT NULL,
    PRIMARY KEY(thread_id, section_id)
);
CREATE TABLE IF NOT EXISTS answer_owners (
    answer_id INTEGER PRIMARY KEY REFERENCES answers(id) ON DELETE CASCADE,
    owner TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL,
    operation TEXT NOT NULL,
    elapsed_ms INTEGER NOT NULL,
    status TEXT NOT NULL,
    details TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS evaluation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    results_json TEXT NOT NULL DEFAULT '[]',
    model TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def get_connection(db_path: str | Path) -> sqlite3.Connection:
    """Open a SQLite connection with row_factory and foreign keys enabled."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create all tables and FTS5 index if they do not exist."""
    conn.executescript(SCHEMA_SQL)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(evaluation_runs)")}
    if "model" not in columns:
        conn.execute("ALTER TABLE evaluation_runs ADD COLUMN model TEXT NOT NULL DEFAULT ''")
    conn.commit()


def reset_corpus_tables(conn: sqlite3.Connection) -> None:
    """Clear documents, sections, chunks, and FTS5 index before re-ingest."""
    conn.execute("DELETE FROM chunks_fts;")
    conn.execute("DELETE FROM chunks;")
    conn.execute("DELETE FROM sections;")
    conn.execute("DELETE FROM documents;")
    conn.commit()


def section_exists(
    conn: sqlite3.Connection, act_code: str, section_number: str
) -> sqlite3.Row | None:
    """Verify whether a cited (act_code, section_number) exists in the DB."""
    return conn.execute(
        """
        SELECT id, act_code, section_number, title, is_omitted, is_schedule
        FROM sections
        WHERE UPPER(act_code) = UPPER(?) AND UPPER(section_number) = UPPER(?)
        """,
        (act_code.strip(), section_number.strip()),
    ).fetchone()


def log_answer(
    conn: sqlite3.Connection,
    question: str,
    answer_text: str,
    citations: list[dict[str, str]],
    retrieved_sections: list[dict[str, Any]],
    refused: bool,
    refusal_reason: str | None = None,
) -> int:
    """Persist a Q&A interaction into the answers table."""
    cur = conn.execute(
        """
        INSERT INTO answers (
            question, answer_text, citations_json, retrieved_sections_json, refused, refusal_reason
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            question,
            answer_text,
            json.dumps(citations, ensure_ascii=False),
            json.dumps(retrieved_sections, ensure_ascii=False),
            1 if refused else 0,
            refusal_reason,
        ),
    )
    conn.commit()
    return int(cur.lastrowid)
