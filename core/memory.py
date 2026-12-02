import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "huss.db"


class Memory:
    def __init__(self):
        DATA_DIR.mkdir(exist_ok=True)

        with sqlite3.connect(DB_PATH) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """
                      )

    def remember(self, category, content):
        with sqlite3.connect(DB_PATH) as db:
            db.execute("INSERT INTO memories (category, content) VALUES (?, ?)", (category, content))

    def recall(self, limit=30):
        with sqlite3.connect(DB_PATH) as db:
            rows = db.execute(
                """
                SELECT id, category, content
                FROM memories
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [
            {"id": row[0], "category": row[1], "content": row[2]}
            for row in reversed(rows)
        ]

    def forget(self, memory_id):
        with sqlite3.connect(DB_PATH) as db:
            db.execute("DELETE FROM memories WHERE id = ?", (memory_id,))