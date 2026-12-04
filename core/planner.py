import json
import re

from openai import OpenAI
from config import API_KEY, BASE_URL, PLANNER_MODEL


class HussPlanner:
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=45.0)

    def plan(self, task):
        response = self.client.chat.completions.create(model=PLANNER_MODEL, temperature=0.2, max_tokens=800, messages=[
                {
                    "role": "system",
                    "content": """
You are Huss's task planning engine.

Create a practical plan for the user's objective.

Return ONLY valid JSON:
{
    "objective": "What needs to be achieved",
    "steps": [
        {
            "id": 1,
            "description": "A specific action",
            "status": "pending",
            "requires": "Required capability"
        }
    ],
    "required_tools": [],
    "limitations": [],
    "executable": false
}

Rules:
- Create 1-8 logical steps.
- Consider research, communication, organisation,
  calculations, programming and other general tasks.
- Never claim unavailable capabilities.
- Never claim anything has already been executed.
- Do not execute the plan.
"""
                },
                {
                    "role": "user",
                    "content": task
                }
            ]
        )

        raw = (
            response.choices[0].message.content or ""
        ).strip()

        raw = re.sub(
            r"^```(?:json)?\s*|\s*```$",
            "",
            raw,
            flags=re.IGNORECASE
        )

        result = json.loads(raw)

        if not isinstance(result, dict):
            raise ValueError("Invalid planner response.")

        if not isinstance(result.get("objective"), str):
            raise ValueError("Missing objective.")

        steps = result.get("steps", [])

        if not isinstance(steps, list):
            raise ValueError("Invalid steps.")

        clean_steps = []

        for index, step in enumerate(steps[:8], start=1):
            if not isinstance(step, dict):
                continue

            clean_steps.append({
                "id": index,
                "description": str(
                    step.get("description", "")
                )[:500],
                "status": "pending",
                "requires": str(
                    step.get("requires", "none")
                )[:200]
            })

        tools = result.get("required_tools", [])
        limitations = result.get("limitations", [])

        if not isinstance(tools, list):
            tools = []

        if not isinstance(limitations, list):
            limitations = []

        return {
            "objective": result["objective"][:1000],
            "steps": clean_steps,
            "required_tools": [
                str(item)[:200] for item in tools[:10]
            ],
            "limitations": [
                str(item)[:500] for item in limitations[:10]
            ],
            "executable": False
        }
