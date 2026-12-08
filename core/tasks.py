import json
import re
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

            columns = {
                row["name"]
                for row in db.execute(
                    "PRAGMA table_info(tasks)"
                ).fetchall()
            }

            if "checkpoint" not in columns:
                db.execute("""
                    ALTER TABLE tasks
                    ADD COLUMN checkpoint TEXT NOT NULL DEFAULT ''
                """)

            if "step_count" not in columns:
                db.execute("""
                    ALTER TABLE tasks
                    ADD COLUMN step_count INTEGER NOT NULL DEFAULT 0
                """)

    def connect(self):
        db = sqlite3.connect(DB_PATH, timeout=20)
        db.row_factory = sqlite3.Row
        return db

    def _decode(self, row, include_checkpoint=False):
        if not row:
            return None

        task = dict(row)

        try:
            task["logs"] = json.loads(task["logs"] or "[]")
        except (ValueError, TypeError):
            task["logs"] = []

        if include_checkpoint:
            try:
                task["checkpoint"] = json.loads(
                    task.get("checkpoint") or "[]"
                )
            except (ValueError, TypeError):
                task["checkpoint"] = []
        else:
            task.pop("checkpoint", None)

        return task

    def create(self, title, priority=50):
        with self.connect() as db:
            cursor = db.execute(
                """
                INSERT INTO tasks (title, priority)
                VALUES (?, ?)
                """,
                (title, priority)
            )
            task_id = cursor.lastrowid

        return self.get(task_id)

    def get(self, task_id, include_checkpoint=False):
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (task_id,)
            ).fetchone()

        return self._decode(row, include_checkpoint)

    def list(self, limit=30):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT * FROM tasks
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,)
            ).fetchall()

        return [self._decode(row) for row in rows]

    def claim_next(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute(
                """
                SELECT id FROM tasks
                WHERE status = 'queued'
                ORDER BY priority DESC, id ASC
                LIMIT 1
                """
            ).fetchone()

            if not row:
                return None

            task_id = row["id"]

            db.execute(
                """
                UPDATE tasks
                SET status = 'running',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'queued'
                """,
                (task_id,)
            )

            row = db.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (task_id,)
            ).fetchone()

        return self._decode(row, include_checkpoint=True)

    def recover_interrupted(self):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT id, logs FROM tasks
                WHERE status = 'running'
                """
            ).fetchall()

            for row in rows:
                try:
                    logs = json.loads(row["logs"] or "[]")
                except (ValueError, TypeError):
                    logs = []

                logs.append(
                    "Server restarted. Task returned to the queue; "
                    "its last checkpoint was preserved."
                )

                db.execute(
                    """
                    UPDATE tasks
                    SET status = 'queued',
                        logs = ?,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status = 'running'
                    """,
                    (json.dumps(logs, ensure_ascii=False), row["id"])
                )

            return len(rows)

    def retry(self, task_id):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute(
                """
                SELECT status FROM tasks
                WHERE id = ?
                """,
                (task_id,)
            ).fetchone()

            if not row:
                return None

            if row["status"] not in ("paused", "failed"):
                raise ValueError(
                    "Only paused or failed tasks can be retried."
                )

            db.execute(
          """
          UPDATE tasks
          SET status = 'queued',
              step_count = 0,
              updated_at = CURRENT_TIMESTAMP
          WHERE id = ?
          """,
          (task_id,))
          
        self.add_log(task_id, "Manual retry requested. Existing checkpoint preserved.")

        return self.get(task_id)

    def save_checkpoint(self, task_id, messages, step_count):
        checkpoint = json.dumps(
            messages,
            ensure_ascii=False
        )

        if len(checkpoint.encode("utf-8")) > 3_000_000:
            raise ValueError(
                "Task checkpoint exceeded the 3 MB storage limit."
            )

        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET checkpoint = ?,
                    step_count = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (checkpoint, step_count, task_id)
            )

    def add_log(self, task_id, message):
        with self.connect() as db:
            row = db.execute(
                "SELECT logs FROM tasks WHERE id = ?",
                (task_id,)
            ).fetchone()

            if not row:
                return

            try:
                logs = json.loads(row["logs"] or "[]")
            except (ValueError, TypeError):
                logs = []

            logs.append(str(message)[:2000])
            logs = logs[-500:]

            db.execute(
                """
                UPDATE tasks
                SET logs = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (json.dumps(logs, ensure_ascii=False), task_id)
            )

    def pause(self, task_id, reason):
        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET status = 'paused',
                    result = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (str(reason)[:12000], task_id)
            )

        self.add_log(
            task_id,
            "Task paused. Its checkpoint has been preserved."
        )

    def complete(self, task_id, result):
        with self.connect() as db:
            db.execute(
                """
                UPDATE tasks
                SET status = 'completed',
                    result = ?,
                    checkpoint = '',
                    step_count = 0,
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
                (str(error)[:12000], task_id)
            )

    def recall_for_chat(self, query="", limit=5):
        with self.connect() as db:
            rows = db.execute(
                """
                SELECT id, title, result, created_at
                FROM tasks
                WHERE status = 'completed'
                ORDER BY id DESC
                LIMIT 100
                """
            ).fetchall()

        if not rows:
            return []

        stopwords = {
            "what", "when", "where", "which", "who", "why",
            "how", "did", "does", "done", "do", "you", "your",
            "the", "a", "an", "is", "was", "were", "have",
            "has", "had", "i", "we", "it", "that", "this",
            "about", "with", "from", "for", "and", "or",
            "my", "our", "me", "tell", "remember", "previously"
        }

        query_words = {
            word for word in re.findall(
                r"[a-z0-9]{3,}",
                (query or "").lower()
            )
            if word not in stopwords
        }

        scored = []

        for index, row in enumerate(rows):
            title = row["title"] or ""
            result = row["result"] or ""

            words = set(
                re.findall(
                    r"[a-z0-9]{3,}",
                    (title + " " + result[:5000]).lower()
                )
            )

            score = len(query_words & words)
            score += max(0, 3 - index) * 0.25
            scored.append((score, index, row))

        scored.sort(
            key=lambda item: (item[0], -item[1]),
            reverse=True
        )

        selected = scored[:max(1, limit)]

        return [
            {
                "id": row["id"],
                "title": row["title"],
                "result": (row["result"] or "")[:5000],
                "created_at": row["created_at"]
            }
            for score, index, row in selected
        ]
