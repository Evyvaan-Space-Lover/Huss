import os
import re
import sqlite3
from core.storage import get_database_path

DATA_DIR = get_database_path().parent
DB_PATH = get_database_path()

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "is", "are", "was", "were", "be", "been",
    "being", "to", "of", "in", "on", "at", "for", "with", "about", "from", "as",
    "it", "its", "this", "that", "these", "those", "i", "me", "my", "mine", "we",
    "our", "you", "your", "he", "she", "they", "them", "their", "do", "does",
    "did", "have", "has", "had", "can", "could", "would", "should", "will", "just", "very", "really",
}


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {word for word in words if word not in STOPWORDS}


class Memory:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH) as db:
            db.execute("CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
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
        memories = [{"id": row[0], "category": row[1], "content": row[2], "source_quote": row[3]} for row in rows]
        if query:
            query_tokens = tokenize(query)
            if query_tokens:
                memories.sort(key=lambda memory: (len(query_tokens & tokenize(memory["content"])), memory["id"]), reverse=True)
        return memories[:max(0, limit)]

    def forget(self, memory_id):
        with sqlite3.connect(DB_PATH) as db:
            cur = db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cur.rowcount > 0
