import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "huss.db"


class TaskManager:
    def __init__(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)

        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    priority INTEGER NOT NULL DEFAULT 50,
                    status TEXT NOT NULL DEFAULT 'queued',
                    result TEXT DEFAULT '',
                    logs TEXT NOT NULL DEFAULT '[]',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def connect(self):
        db = sqlite3.connect(DB_PATH, timeout=15)
        db.row_factory = sqlite3.Row
        return db

    def create(self, title, priority=50):
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO tasks (title, priority)
                VALUES (?, ?)
                """, (title, priority))
            task_id = cursor.lastrowid

        return self.get(task_id)

    def get(self, task_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()

        if not row:
            return None

        task = dict(row)
        task["logs"] = json.loads(task["logs"])
        return task

    def list(self, limit=30):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM tasks
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)).fetchall()

        results = []

        for row in rows:
            task = dict(row)
            task["logs"] = json.loads(task["logs"])
            results.append(task)

        return results

    def claim_next(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute(
                """
                SELECT id FROM tasks
                WHERE status = 'queued'
                ORDER BY priority DESC, id ASC
                LIMIT 1
                """).fetchone()

            if not row:
                return None

            task_id = row["id"]

            db.execute(
                """
                UPDATE tasks
                SET status = 'running',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (task_id,))

        return self.get(task_id)

    def add_log(self, task_id, message):
        with self.connect() as db:
            row = db.execute(
                "SELECT logs FROM tasks WHERE id = ?",
                (task_id,)).fetchone()

            if not row:
                return

            logs = json.loads(row["logs"])
            logs.append(str(message)[:2000])

            db.execute(
                """
                UPDATE tasks
                SET logs = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (json.dumps(logs), task_id))

    def complete(self, task_id, result):
        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET status = 'completed',
                    result = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (str(result)[:12000], task_id)
            )

    def fail(self, task_id, error):
        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET status = 'failed',
                    result = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (str(error)[:4000], task_id))


