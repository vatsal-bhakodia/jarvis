"""Conversation memory in SQLite.

Recall uses full-text (BM25) search, which is local and free. If an Ollama
embedding model is configured, semantic similarity is blended in, also locally.
"""

import datetime as dt
import os
import re
from typing import List, Optional

import numpy as np
import requests

from ..config.database import DatabaseConfig

_STOP = set("a an and are as at be but by can did do does for from had has have how i in is it me my of on or "
            "our please so tell that the their them then there this to was we were what when where which who "
            "why will with you your jarvis about".split())


def ollama_embedder(text: str) -> Optional[np.ndarray]:
    """Set OLLAMA_EMBED_MODEL (e.g. nomic-embed-text) to enable."""
    model = os.getenv("OLLAMA_EMBED_MODEL", "").strip()
    if not model:
        return None
    host = os.getenv("OLLAMA_HOST_URL", "http://localhost:11434").rstrip("/")
    try:
        response = requests.post(f"{host}/api/embed", json={"model": model, "input": text}, timeout=10)
        response.raise_for_status()
        vector = np.array(response.json()["embeddings"][0], dtype=np.float32)
        return vector / (np.linalg.norm(vector) or 1)
    except (requests.RequestException, KeyError, IndexError, ValueError) as e:
        print(f"Embedding unavailable: {type(e).__name__}")
        return None


class MemoryStore:
    MIN_SIMILARITY = 0.45

    def __init__(self, database: DatabaseConfig, embedder=ollama_embedder):
        self.database = database
        self.embedder = embedder
        with database.get_connection() as db:
            db.execute("CREATE TABLE IF NOT EXISTS memory (id INTEGER PRIMARY KEY, role TEXT, "
                       "text TEXT, created TEXT, embedding BLOB)")
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(text, tokenize='porter')")

    def add(self, role: str, text: str) -> None:
        """role: 'user', 'assistant' or 'fact'."""
        text = text.strip()
        if not text:
            return
        vector = self.embedder(text)
        with self.database.get_connection() as db:
            row = db.execute(
                "INSERT INTO memory (role, text, created, embedding) VALUES (?, ?, ?, ?)",
                (role, text, dt.datetime.now().isoformat(timespec="seconds"),
                 None if vector is None else vector.tobytes())).lastrowid
            db.execute("INSERT INTO memory_fts (rowid, text) VALUES (?, ?)", (row, text))

    def recent(self, limit: int = 8, max_age_minutes: int = 30) -> List[dict]:
        since = (dt.datetime.now() - dt.timedelta(minutes=max_age_minutes)).isoformat(timespec="seconds")
        rows = self.database.execute_query(
            "SELECT role, text FROM memory WHERE role != 'fact' AND created >= ? ORDER BY id DESC LIMIT ?",
            (since, limit))
        return [{"role": role, "content": text} for role, text in reversed(rows)]

    def facts(self, limit: int = 30) -> List[str]:
        rows = self.database.execute_query(
            "SELECT text FROM memory WHERE role = 'fact' ORDER BY id DESC LIMIT ?", (limit,))
        return [r[0] for r in reversed(rows)]

    def search(self, query: str, limit: int = 4, skip_recent: int = 8) -> List[str]:
        """Relevant older messages."""
        cutoff = self.database.execute_query("SELECT COALESCE(MAX(id), 0) FROM memory")[0][0] - skip_recent
        ids: List[int] = []
        words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in _STOP and len(w) > 1]
        if words:
            match = " OR ".join(f'"{w}"' for w in words)
            ids = [r[0] for r in self.database.execute_query(
                "SELECT m.id FROM memory_fts JOIN memory m ON m.id = memory_fts.rowid "
                "WHERE memory_fts MATCH ? AND m.role != 'fact' AND m.id <= ? "
                "ORDER BY bm25(memory_fts) LIMIT ?", (match, cutoff, limit))]
        vector = self.embedder(query)
        if vector is not None:
            scored = []
            for row_id, blob in self.database.execute_query(
                    "SELECT id, embedding FROM memory WHERE embedding IS NOT NULL AND role != 'fact' "
                    "AND id <= ? ORDER BY id DESC LIMIT 5000", (cutoff,)):
                other = np.frombuffer(blob, dtype=np.float32)
                if other.shape == vector.shape and float(other @ vector) >= self.MIN_SIMILARITY:
                    scored.append((float(other @ vector), row_id))
            similar = [row_id for _, row_id in sorted(scored, reverse=True)[:limit]]
            ids = list(dict.fromkeys(similar[:limit // 2] + ids + similar))[:limit]
        results = []
        for row_id in sorted(ids):
            role, text, created = self.database.execute_query(
                "SELECT role, text, created FROM memory WHERE id = ?", (row_id,))[0]
            results.append(f"{created[:10]} {role}: {text[:300]}")
        return results

    def clear(self) -> None:
        with self.database.get_connection() as db:
            db.execute("DELETE FROM memory")
            db.execute("DELETE FROM memory_fts")
