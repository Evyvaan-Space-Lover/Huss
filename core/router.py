import re

from config import CHAT_MODEL, PLANNER_MODEL, CODE_MODEL


class ModelRouter:
    """Route requests locally, using the original pattern-based router.

    Routing does not make an extra provider request, so every request continues
    to use the configured Hack Club AI model directly.
    """

    def __init__(self):
        self.routes = {
            "chat": CHAT_MODEL,
            "planning": PLANNER_MODEL,
            "coding": CODE_MODEL,
        }
        self.last_decision = {}

        self.code_patterns = [
            r"\b(write|create|build|implement|debug|fix|edit|modify|review|refactor)\b.{0,60}\b(code|script|function|class|program|api|file|bug|app|website|js|javascript|python)\b",
            r"\b(python|javascript|typescript|\bjs\b|html|css|sql|java|rust|c\+\+)\b",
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

    @staticmethod
    def _latest_user_message(messages):
        if not isinstance(messages, (list, tuple)):
            return ""
        for message in reversed(messages):
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            content = message.get("content", "")
            if isinstance(content, str) and content.strip():
                return content.strip()
        return ""

    @staticmethod
    def _matches(patterns, text):
        return any(re.search(pattern, text, re.IGNORECASE | re.DOTALL) for pattern in patterns)

    def route(self, messages):
        text = self._latest_user_message(messages)
        if not text:
            decision = {"route": "chat", "source": "default", "confidence": 1.0}
        else:
            # Coding takes precedence if a request mentions both implementation
            # and planning (for example, asking to implement a project plan).
            if self._matches(self.code_patterns, text):
                route = "coding"
            elif self._matches(self.planning_patterns, text):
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
