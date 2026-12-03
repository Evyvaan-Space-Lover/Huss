import ast
import operator
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

BLOCKED_PARTS = {
    ".git",
    "__pycache__",
    ".env",
    "data"
}

ALLOWED_EXTENSIONS = {
    ".py", ".txt", ".md", ".json",
    ".html", ".css", ".js", ".csv",
    ".toml", ".yaml", ".yml"
}

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow
}

UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg
}


class ToolRegistry:

    def available_tools(self):
        return {
            "list_files": {
                "description": "List project files. Argument: path (optional relative directory)."
            },
            "read_file": {
                "description": "Read a text file in the project. Argument: path (relative file path)."
            },
            "calculate": {
                "description": "Calculate a basic mathematical expression. Argument: expression."
            }
        }

    def safe_path(self, relative_path):
        path = (BASE_DIR / relative_path).resolve()

        try:
            path.relative_to(BASE_DIR.resolve())
        except ValueError:
            raise ValueError("Path is outside the project directory.")

        relative = path.relative_to(BASE_DIR.resolve())

        if any(part in BLOCKED_PARTS for part in relative.parts):
            raise ValueError("Access to this path is not allowed.")

        return path

    def list_files(self, arguments):
        relative = str(arguments.get("path", "."))
        directory = self.safe_path(relative)

        if not directory.is_dir():
            raise ValueError("That directory does not exist.")

        files = []

        for path in directory.rglob("*"):
            if not path.is_file():
                continue

            rel = path.relative_to(BASE_DIR)

            if any(part in BLOCKED_PARTS for part in rel.parts):
                continue

            if len(files) >= 100:
                break

            files.append(str(rel))

        return {"files": files}

    def read_file(self, arguments):
        relative = arguments.get("path")

        if not isinstance(relative, str) or not relative:
            raise ValueError("A file path is required.")

        path = self.safe_path(relative)

        if not path.is_file():
            raise ValueError("File not found.")

        if path.suffix.lower() not in ALLOWED_EXTENSIONS:
            raise ValueError("This file type cannot be read.")

        if path.stat().st_size > 20000:
            raise ValueError("File is too large. Maximum: 20 KB.")

        return {
            "path": relative,
            "content": path.read_text(
                encoding="utf-8",
                errors="replace"
            )
        }

    def calculate(self, arguments):
        expression = arguments.get("expression")

        if not isinstance(expression, str) or len(expression) > 200:
            raise ValueError("Invalid expression.")

        tree = ast.parse(expression, mode="eval")

        def evaluate(node):
            if isinstance(node, ast.Expression):
                return evaluate(node.body)

            if isinstance(node, ast.Constant):
                if type(node.value) not in (int, float):
                    raise ValueError("Only numbers are allowed.")
                return node.value

            if isinstance(node, ast.BinOp):
                operation = OPERATORS.get(type(node.op))

                if operation is None:
                    raise ValueError("Unsupported operation.")

                left = evaluate(node.left)
                right = evaluate(node.right)

                if isinstance(node.op, ast.Pow) and abs(right) > 10:
                    raise ValueError("Exponent is too large.")

                result = operation(left, right)

                if abs(result) > 10**100:
                    raise ValueError("Result is too large.")

                return result

            if isinstance(node, ast.UnaryOp):
                operation = UNARY_OPERATORS.get(type(node.op))

                if operation is None:
                    raise ValueError("Unsupported operation.")

                return operation(evaluate(node.operand))

            raise ValueError("Invalid mathematical expression.")

        return {"result": evaluate(tree)}

    def execute(self, name, arguments):
        tools = {
            "list_files": self.list_files,
            "read_file": self.read_file,
            "calculate": self.calculate
        }

        if name not in tools:
            raise ValueError("Huss tried to use an unavailable tool.")

        return tools[name](arguments or {})
