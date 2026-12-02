
import re

from config import CHAT_MODEL, PLANNER_MODEL, CODE_MODEL


class ModelRouter:
    def __init__(self):
        self.routes = {
            "chat": CHAT_MODEL,
            "planning": PLANNER_MODEL,
            "coding": CODE_MODEL
        }

        self.code_patterns = [
            r"\bwrite code\b",
            r"\bdebug\b",
            r"\bfix (this |the )?(bug|code|error)\b",
            r"\bimplement\b",
            r"\bprogramming\b",
            r"\bpython\b",
            r"\bjavascript\b",
            r"\bhtml\b",
            r"\bcss\b",
            r"\bapi endpoint\b",
            r"\bstack trace\b",
            r"\btraceback\b",
            r"\brefactor\b",
            r"\bfunction\b",
            r"\bclass in\b"
        ]

        self.planning_patterns = [
            r"\bmake a plan\b",
            r"\bcreate a plan\b",
            r"\bplan (out|this|the)\b",
            r"\bbreak (this|it|the task) down\b",
            r"\bstep.by.step\b",
            r"\broadmap\b",
            r"\bproject strategy\b",
            r"\bhow should i build\b",
            r"\borganize this project\b",
            r"\bdesign an architecture\b"
        ]

    def route(self, messages):
        if not messages:
            return self.routes["chat"]

        last_message = messages[-1].get("content", "")
        text = last_message.lower()

        for pattern in self.code_patterns:
            if re.search(pattern, text):
                return self.routes["coding"]

        for pattern in self.planning_patterns:
            if re.search(pattern, text):
                return self.routes["planning"]

        return self.routes["chat"]
