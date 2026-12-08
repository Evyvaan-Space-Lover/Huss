import re
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "huss.db"

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "is", "are",
    "was", "were", "be", "been", "being", "to", "of",
    "in", "on", "at", "for", "with", "about", "from",
    "as", "it", "its", "this", "that", "these", "those",
    "i", "me", "my", "mine", "we", "our", "you", "your",
    "he", "she", "they", "them", "their", "do", "does",
    "did", "have", "has", "had", "can", "could", "would",
    "should", "will", "just", "very", "really",
}


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {word for word in words if word not in STOPWORDS}


class Memory:
    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        # SQLite keeps memory in one small file; delightfully low-maintenance.
        with sqlite3.connect(DB_PATH) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            columns = {
                row[1]
                for row in db.execute(
                    "PRAGMA table_info(memories)"
                ).fetchall()
            }

            # Migrate existing databases without deleting memories.
            if "source_quote" not in columns:
                db.execute("""
                    ALTER TABLE memories
                    ADD COLUMN source_quote TEXT NOT NULL DEFAULT ''
                """)

    def remember(self, category, content, source_quote=""):
        with sqlite3.connect(DB_PATH) as db:
            cursor = db.execute(
                """
                INSERT INTO memories
                    (category, content, source_quote)
                VALUES (?, ?, ?)
                """,
                (category, content, source_quote),
            )

            return cursor.lastrowid

    def recall(self, limit=30, query=None):
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                """
                SELECT id, category, content, source_quote
                FROM memories
                ORDER BY id DESC
                """
            ).fetchall()

        memories = [
            {
                "id": row[0],
                "category": row[1],
                "content": row[2],
                "source_quote": row[3],
            }
            for row in rows
        ]

        if query:
            query_tokens = tokenize(query)

            if query_tokens:
                def relevance(memory):
                    memory_tokens = tokenize(memory["content"])
                    overlap = len(query_tokens & memory_tokens)

                    # When relevance ties, newer memories get the tiny crown.
                    return (
                        overlap,
                        memory["id"],
                    )

                memories.sort(key=relevance, reverse=True)

        return memories[:max(0, limit)]

    def forget(self, memory_id):
        with sqlite3.connect(DB_PATH) as db:
            cursor = db.execute(
                "DELETE FROM memories WHERE id = ?",
                (memory_id,),
            )

            return cursor.rowcount > 0
