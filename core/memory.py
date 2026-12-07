import os
import re
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("HUSS_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "huss.db"

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "is", "are", "was", "were", "be", "been",
    "being", "to", "of", "in", "on", "at", "for", "with", "about", "from", "as",
    "it", "its", "this", "that", "these", "those", "i", "me", "my", "mine", "we",
    "our", "you", "your", "he", "she", "they", "them", "their", "do", "does",
    "did", "have", "has", "had", "can", "could", "would", "should", "will", "just", "very", "really",
}

def tokenize(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if w not in STOPWORDS}


class Memory:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cols = {row[1] for row in db.execute("PRAGMA table_info(memories)").fetchall()}
            if "source_quote" not in cols:
                db.execute("ALTER TABLE memories ADD COLUMN source_quote TEXT NOT NULL DEFAULT ''")

    def remember(self, category, content, source_quote=""):
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute("INSERT INTO memories (category, content, source_quote) VALUES (?, ?, ?)", (category, content, source_quote))
            return cur.lastrowid

    def recall(self, limit=30, query=None):
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute("SELECT id, category, content, source_quote FROM memories ORDER BY id DESC").fetchall()
        
        mems = [{"id": r[0], "category": r[1], "content": r[2], "source_quote": r[3]} for r in rows]
        
        if query:
            q_tokens = tokenize(query)
            if q_tokens:
                # sort by token overlap first, then fallback to id for recency tie-breaker
                mems.sort(key=lambda m: (len(q_tokens & tokenize(m["content"])), m["id"]), reverse=True)

        return mems[:max(0, limit)]

    def forget(self, memory_id):
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0