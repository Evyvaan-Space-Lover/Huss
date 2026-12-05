import json
import re

from openai import OpenAI

from config import API_KEY, BASE_URL, PLANNER_MODEL

from core.quota import (
    ensure_ai_available,
    is_quota_error,
    mark_quota_exhausted,
)


class HussPlanner:

    def __init__(self):
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=45.0,max_retries=0,
        )

    def parse_response(self, content):
      raw = (content or "").strip()
    
      raw = re.sub(
          r"```(?:json)?",
          "",
          raw,
          flags=re.IGNORECASE
      ).replace("```", "").strip()
    
      decoder = json.JSONDecoder()
    
      for index, char in enumerate(raw):
          if char != "{":
              continue
    
          try:
              result, _ = decoder.raw_decode(raw[index:])
          except json.JSONDecodeError:
              continue
    
          if isinstance(result, dict):
              return result
    
      raise ValueError("Planner did not return a valid JSON object.")

    def validate_plan(self, result):

        objective = result.get("objective")

        if not isinstance(objective, str) or not objective.strip():
            raise ValueError(
                "Planner response is missing an objective."
            )

        steps = result.get("steps", [])

        if not isinstance(steps, list):
            raise ValueError(
                "Planner returned invalid steps."
            )

        clean_steps = []

        for index, step in enumerate(steps[:8], start=1):
            if not isinstance(step, dict):
                continue

            description = step.get("description", "")
            requires = step.get("requires", "none")

            if not isinstance(description, str):
                continue

            clean_steps.append({
                "id": index,
                "description": description[:500],
                "status": "pending",
                "requires": str(requires)[:200],
            })

        tools = result.get("required_tools", [])
        limitations = result.get("limitations", [])

        if not isinstance(tools, list):
            tools = []

        if not isinstance(limitations, list):
            limitations = []

        return {
            "objective": objective.strip()[:1000],
            "steps": clean_steps,
            "required_tools": [
                str(item)[:200]
                for item in tools[:10]
            ],
            "limitations": [
                str(item)[:500]
                for item in limitations[:10]
            ],
            # Planning never means execution.
            "executable": False,
        }

    def plan(self, task):

        if not isinstance(task, str) or not task.strip():
            raise ValueError(
                "A non-empty task description is required."
            )

        ensure_ai_available()

        try:
            response = self.client.chat.completions.create(
                model=PLANNER_MODEL,
                temperature=0.2,
                max_tokens=800,
                messages=[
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
                        "content": task.strip(),
                    },
                ],
            )

            content = (
                response.choices[0].message.content or ""
            )

            result = self.parse_response(content)

            return self.validate_plan(result)

        except Exception as error:

            if is_quota_error(error):
                mark_quota_exhausted(error)

            print(
                "Huss planner error:",
                repr(error)
            )

            raise
