import threading

from core.agent import HussAgent
from core.tasks import TaskManager
from core.quota import quota_blocked


class TaskWorker:
    def __init__(self):
        self.agent = HussAgent()
        self.tasks = TaskManager()
        self.wake_event = threading.Event()
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return

        recovered = self.tasks.recover_interrupted()

        if recovered:
            print(
                f"Huss recovered {recovered} interrupted task(s)."
            )

        self.stop_event.clear()

        self.thread = threading.Thread(
            target=self.run,
            daemon=True,
            name="HussAgentWorker"
        )
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        self.wake_event.set()

        if self.thread:
            self.thread.join(timeout=5)

    def wake(self):
        self.wake_event.set()

    def run(self):
        print("Huss background worker started.")

        while not self.stop_event.is_set():
            if quota_blocked():
                self.wake_event.wait(timeout=10)
                self.wake_event.clear()
                continue

            task = self.tasks.claim_next()

            if task:
                task_id = task["id"]
                print(f"Huss executing task #{task_id}")

                try:
                    self.agent.execute(task_id)

                except Exception as error:
                    print("Worker error:", repr(error))

                    current = self.tasks.get(task_id)

                    if current and current["status"] == "running":
                        self.tasks.fail(
                            task_id,
                            "Unexpected worker error. "
                            "The task checkpoint, if present, was preserved."
                        )

                continue

            self.wake_event.wait(timeout=3)
            self.wake_event.clear()

        print("Huss background worker stopped.")
