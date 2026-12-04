import threading

from core.agent import HussAgent
from core.tasks import TaskManager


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
            task = self.tasks.claim_next()

            if task:
                print(
                    f"Huss executing task #{task['id']}"
                )

                try:
                    self.agent.execute(task["id"])

                except Exception as error:
                    print("Worker error:", repr(error))

                    self.tasks.fail(
                        task["id"],
                        "Unexpected worker error."
                    )

                continue

            self.wake_event.wait(timeout=3)
            self.wake_event.clear()

        print("Huss background worker stopped.")
