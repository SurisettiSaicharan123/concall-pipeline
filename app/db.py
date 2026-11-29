"""SQLite persistence + cross-exchange de-duplication."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone

from app.models import Filing
from app.watch.filters import norm_name

SCHEMA = """
CREATE TABLE IF NOT EXISTS filings(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  dedup_key TEXT UNIQUE, name_norm TEXT,
  company TEXT, scrip_code TEXT DEFAULT '', nse_symbol TEXT DEFAULT '',
  subject TEXT, filed_date TEXT, kind TEXT, sources TEXT DEFAULT '[]',
  quarter TEXT DEFAULT '', call_date TEXT DEFAULT '',
  pdf_sha TEXT, status TEXT, error TEXT DEFAULT '', attempts INTEGER DEFAULT 0,
  summary_json TEXT, summary_md TEXT,
  created_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS ix_status ON filings(status);
CREATE INDEX IF NOT EXISTS ix_sha ON filings(pdf_sha);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, path):
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock:
            self.conn.executescript(SCHEMA)

    def _q(self, sql, args=()):
        with self.lock:
            cur = self.conn.execute(sql, args)
            rows = cur.fetchall()
            self.conn.commit()
            return rows

    def register(self, f: Filing) -> tuple[int, bool]:
        """Insert a filing, or merge it into an existing one. Returns (id, is_new)."""
        nn = norm_name(f.company)
        key = f"{nn}|{f.filed_date}|{f.kind}"
        src = {"exchange": f.exchange, "url": f.pdf_url, "ext_id": f.ext_id}
        row = self.get_by_key(key)
        if row:
            sources = json.loads(row["sources"])
            if not any(s["url"] == f.pdf_url for s in sources):
                sources.append(src)
            self.update(row["id"], sources=json.dumps(sources),
                        scrip_code=row["scrip_code"] or f.scrip_code, nse_symbol=row["nse_symbol"] or f.nse_symbol)
            return row["id"], False
        status = "queued" if f.kind == "transcript" else "awaiting_transcript"
        ts = now()
        self._q("INSERT INTO filings(dedup_key,name_norm,company,scrip_code,nse_symbol,subject,filed_date,kind,sources,"
                "status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                (key, nn, f.company, f.scrip_code, f.nse_symbol, f.subject, f.filed_date, f.kind,
                 json.dumps([src]), status, ts, ts))
        new_id = self.get_by_key(key)["id"]
        if f.kind == "transcript":  # a real transcript supersedes an earlier "audio only" placeholder
            self._q("UPDATE filings SET status='superseded',updated_at=? WHERE name_norm=? AND kind='audio' "
                    "AND status='awaiting_transcript'", (now(), nn))
        return new_id, True

    def get(self, fid: int):
        r = self._q("SELECT * FROM filings WHERE id=?", (fid,))
        return r[0] if r else None

    def get_by_key(self, key: str):
        r = self._q("SELECT * FROM filings WHERE dedup_key=?", (key,))
        return r[0] if r else None

    def find_by_sha(self, sha: str, exclude: int):
        r = self._q("SELECT * FROM filings WHERE pdf_sha=? AND id!=? AND status='done'", (sha, exclude))
        return r[0] if r else None

    def update(self, fid: int, **fields):
        fields["updated_at"] = now()
        cols = ", ".join(f"{k}=?" for k in fields)
        self._q(f"UPDATE filings SET {cols} WHERE id=?", (*fields.values(), fid))

    def list(self, status: str | None = None, limit: int = 200):
        cols = ("id,company,scrip_code,nse_symbol,quarter,call_date,filed_date,kind,status,error,sources,updated_at")
        if status:
            return self._q(f"SELECT {cols} FROM filings WHERE status=? ORDER BY updated_at DESC LIMIT ?", (status, limit))
        return self._q(f"SELECT {cols} FROM filings ORDER BY updated_at DESC LIMIT ?", (limit,))

    def pending_ids(self, max_attempts: int) -> list[int]:
        rows = self._q("SELECT id FROM filings WHERE kind='transcript' AND (status IN "
                       "('queued','downloading','extracting','summarizing') OR (status='failed' AND attempts<?)) "
                       "ORDER BY id", (max_attempts,))
        return [r["id"] for r in rows]

    def recent_summaries(self, n: int):
        return self._q("SELECT summary_json FROM filings WHERE status='done' ORDER BY updated_at DESC LIMIT ?", (n,))
