import re

from config import CHAT_MODEL, PLANNER_MODEL, CODE_MODEL


class ModelRouter:
    def __init__(self):
        self.routes = {
            "chat": CHAT_MODEL,
            "planning": PLANNER_MODEL,
            "coding": CODE_MODEL,
        }

        self.last_decision = {}

        self.code_patterns = [
            r"\b(write|create|build|implement|debug|fix|edit|modify|review|refactor)\b.{0,60}\b(code|script|function|class|program|api|file|bug|app|website|javascript|python)\b",
            r"\b(python|javascript|typescript|js|html|css|sql|java|rust|c\+\+)\b",
            r"\b(traceback|stack trace|syntax error|exception|compiler error|test failure)\b",
            r"\b(unit test|pytest|endpoint|dependency|package|programming|source code)\b",
            r"\b[\w/.-]+\.(py|js|jsx|ts|tsx|html|css|json)\b",
        ]

        self.planning_patterns = [
            r"\b(make|create|build|design|prepare|develop|write)\b.{0,60}\b(plan|roadmap|strategy|architecture|schedule)\b",
            r"\b(plan|roadmap|strategy|architecture|project proposal)\b",
            r"\b(research|investigate|compare|evaluate|analyse|analyze)\b",
            r"\b(break down|organize|organise|prioritize|prioritise)\b",
            r"\b(feasibility|requirements|multi-step plan)\b",
        ]

    def latest_user_message(self, messages):
        if not isinstance(messages, (list, tuple)):
            return ""

        for message in reversed(messages):
            if not isinstance(message, dict):
                continue
            if message.get("role") != "user":
                continue

            content = message.get("content", "")
            if isinstance(content, str) and content.strip():
                return content.strip()

        return ""

    def matches(self, patterns, text):
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE | re.DOTALL):
                return True
        return False

    def route(self, messages):
        text = self.latest_user_message(messages)

        if not text:
            decision = {
                "route": "chat",
                "source": "default",
                "confidence": 1.0,
            }
        else:
            if self.matches(self.code_patterns, text):
                route = "coding"
            elif self.matches(self.planning_patterns, text):
                route = "planning"
            else:
                route = "chat"

            decision = {
                "route": route,
                "source": "local-patterns",
                "confidence": 0.9 if route != "chat" else 0.7,
            }

        self.last_decision = decision
        print("Huss local routing:", decision)
        return self.routes[decision["route"]]
