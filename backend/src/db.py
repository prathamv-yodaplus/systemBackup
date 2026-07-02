import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent.parent / "ocr.db"


def get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ocr_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                doc_type TEXT NOT NULL,
                raw_text TEXT,
                extracted_fields TEXT,
                confidence REAL,
                needs_llm INTEGER,
                vision_llm_response TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (request_id) REFERENCES requests(id)
            )
        """)
        # Migration for pre-existing ocr.db files created before this column existed
        try:
            conn.execute("ALTER TABLE ocr_results ADD COLUMN vision_llm_response TEXT")
        except sqlite3.OperationalError:
            pass  # column already exists
        conn.commit()


def insert_request(request_id: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO requests (id, created_at) VALUES (?, ?)",
            (request_id, datetime.utcnow().isoformat())
        )
        conn.commit()


def get_request(request_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM requests WHERE id = ?", (request_id,)
        ).fetchone()
        return dict(row) if row else None


def list_requests():
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM requests ORDER BY created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def insert_ocr_result(
    request_id: str,
    doc_type: str,
    raw_text: str,
    extracted_fields: dict,
    confidence: float,
    needs_llm: bool,
    vision_llm_response: str = None,
):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO ocr_results
               (request_id, doc_type, raw_text, extracted_fields, confidence, needs_llm, vision_llm_response, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                request_id,
                doc_type,
                raw_text,
                json.dumps(extracted_fields),
                confidence,
                int(needs_llm),
                vision_llm_response,
                datetime.utcnow().isoformat(),
            ),
        )
        conn.commit()


def get_ocr_result(request_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM ocr_results WHERE request_id = ? ORDER BY id DESC LIMIT 1",
            (request_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["extracted_fields"] = json.loads(d["extracted_fields"]) if d["extracted_fields"] else {}
        d["needs_llm"] = bool(d["needs_llm"])
        return d
