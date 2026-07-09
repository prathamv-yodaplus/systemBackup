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

        existing_request_cols = {row[1] for row in conn.execute("PRAGMA table_info(requests)").fetchall()}
        new_request_columns = {
            "status":        "TEXT",
            "error_message": "TEXT",
        }
        for col, col_type in new_request_columns.items():
            if col not in existing_request_cols:
                conn.execute(f"ALTER TABLE requests ADD COLUMN {col} {col_type}")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ocr_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                doc_type TEXT NOT NULL,

                ocr_text_v3 TEXT,
                extracted_fields_v3 TEXT,
                confidence_v3 REAL,
                needs_llm_v3 INTEGER,

                ocr_text_v6 TEXT,
                extracted_fields_v6 TEXT,
                confidence_v6 REAL,
                needs_llm_v6 INTEGER,

                vision_llm_response TEXT,
                vision_llm_fields TEXT,

                created_at TEXT NOT NULL,
                updated_at TEXT,
                FOREIGN KEY (request_id) REFERENCES requests(id)
            )
        """)
        
        existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(ocr_results)").fetchall()}
        new_columns = {
            "ocr_text_v3":         "TEXT",
            "extracted_fields_v3": "TEXT",
            "confidence_v3":       "REAL",
            "needs_llm_v3":        "INTEGER",
            "ocr_text_v6":         "TEXT",
            "extracted_fields_v6": "TEXT",
            "confidence_v6":       "REAL",
            "needs_llm_v6":        "INTEGER",
            "vision_llm_response": "TEXT",
            "vision_llm_fields":   "TEXT",
            "updated_at":          "TEXT",
        }
        for col, col_type in new_columns.items():
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE ocr_results ADD COLUMN {col} {col_type}")

        if "raw_text" in existing_cols:
            conn.execute("""
                UPDATE ocr_results
                SET ocr_text_v3         = COALESCE(ocr_text_v3, raw_text),
                    extracted_fields_v3 = COALESCE(extracted_fields_v3, extracted_fields),
                    confidence_v3       = COALESCE(confidence_v3, confidence),
                    needs_llm_v3        = COALESCE(needs_llm_v3, needs_llm)
            """)

        conn.execute("""
            DELETE FROM ocr_results
            WHERE id NOT IN (SELECT MAX(id) FROM ocr_results GROUP BY request_id)
        """)
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_ocr_results_request_id ON ocr_results(request_id)"
        )
        conn.commit()


def insert_request(request_id: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO requests (id, created_at, status) VALUES (?, ?, ?)",
            (request_id, datetime.utcnow().isoformat(), "processing")
        )
        conn.commit()


def set_request_status(request_id: str, status: str, error_message: str | None = None):
    """status is one of 'processing' | 'done' | 'failed'. Called once the background
    pipeline task finishes (or raises) — this is what polling clients check for."""
    with get_conn() as conn:
        conn.execute(
            "UPDATE requests SET status = ?, error_message = ? WHERE id = ?",
            (status, error_message, request_id),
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


def list_analyses():
    """One summary row per request — which pipelines have run and their headline
    confidence/needs_llm, for a history list view."""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT
                r.id AS request_id,
                r.created_at,
                r.status,
                r.error_message,
                o.doc_type,
                o.confidence_v3,
                o.needs_llm_v3,
                o.confidence_v6,
                o.needs_llm_v6,
                (o.vision_llm_response IS NOT NULL) AS has_vision_llm,
                o.updated_at
            FROM requests r
            LEFT JOIN ocr_results o ON o.request_id = r.id
            ORDER BY r.created_at DESC
        """).fetchall()
        results = []
        for row in rows:
            d = dict(row)
            d["needs_llm_v3"]    = bool(d["needs_llm_v3"]) if d["needs_llm_v3"] is not None else None
            d["needs_llm_v6"]    = bool(d["needs_llm_v6"]) if d["needs_llm_v6"] is not None else None
            d["has_vision_llm"]  = bool(d["has_vision_llm"])
            results.append(d)
        return results


def _upsert_ocr_result(request_id: str, doc_type: str, **columns):
    """Ensure one ocr_results row exists for request_id, then update just the given columns.
    Lets independent pipelines (v3 / v6 / vision) each fill in their own slice of the same row."""
    now = datetime.utcnow().isoformat()
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO ocr_results (request_id, doc_type, created_at, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(request_id) DO NOTHING""",
            (request_id, doc_type, now, now),
        )
        set_clause = ", ".join(f"{col} = ?" for col in columns)
        conn.execute(
            f"UPDATE ocr_results SET {set_clause}, doc_type = ?, updated_at = ? WHERE request_id = ?",
            (*columns.values(), doc_type, now, request_id),
        )
        conn.commit()


def upsert_ocr_result_v3(
    request_id: str,
    doc_type: str,
    raw_text: str,
    extracted_fields: dict,
    confidence: float,
    needs_llm: bool,
):
    _upsert_ocr_result(
        request_id, doc_type,
        ocr_text_v3=raw_text,
        extracted_fields_v3=json.dumps(extracted_fields),
        confidence_v3=confidence,
        needs_llm_v3=int(needs_llm),
    )


def upsert_ocr_result_v6(
    request_id: str,
    doc_type: str,
    raw_text: str,
    extracted_fields: dict,
    confidence: float,
    needs_llm: bool,
):
    _upsert_ocr_result(
        request_id, doc_type,
        ocr_text_v6=raw_text,
        extracted_fields_v6=json.dumps(extracted_fields),
        confidence_v6=confidence,
        needs_llm_v6=int(needs_llm),
    )


def upsert_vision_llm_result(
    request_id: str,
    doc_type: str,
    raw_response: str,
    extracted_fields: dict,
):
    _upsert_ocr_result(
        request_id, doc_type,
        vision_llm_response=raw_response,
        vision_llm_fields=json.dumps(extracted_fields),
    )


def get_ocr_result(request_id: str):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM ocr_results WHERE request_id = ?",
            (request_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        for col in ("extracted_fields_v3", "extracted_fields_v6", "vision_llm_fields"):
            d[col] = json.loads(d[col]) if d.get(col) else {}
        d["needs_llm_v3"] = bool(d.get("needs_llm_v3"))
        d["needs_llm_v6"] = bool(d.get("needs_llm_v6"))
        return d
