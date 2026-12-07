import json, re
from openai import OpenAI


from core.memory import Memory
from core.quota import ensure_ai_available, is_quota_error, mark_quota_exhausted, QuotaExhausted
from config import API_KEY, BASE_URL, MEMORY_MODEL



from core.json_utils import parse_json_payload

class MemoryManager:

  
    ALLOWED_CATEGORIES = {"preference", "project", "decision"} # pls dont change these
    PRIVATE_PATTERNS = [
        re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}\b"),
        re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)"),
        re.compile(r"\b(?:my name is|i am called|i'm called|my full name is|my address is|i live at|my phone number is|my email is)\b", re.IGNORECASE),
        re.compile(r"\b(?:i am|i'm|im|my age is)\s+\d{1,2}\s*(?:years old|yrs old|yo)?\b", re.IGNORECASE),
        re.compile(r"\b(?:my school|i attend|i study at|my phone|my mobile|my birthday|my date of birth|my postcode|my pin code)\b", re.IGNORECASE),
        re.compile(r"\b(?:medical diagnosis|medical condition|medication|prescription|mental health diagnosis|religious belief|political affiliation|sexual orientation|criminal record)\b", re.IGNORECASE),
    ]

    def __init__(self):
        self.memory = Memory()
        self.client = OpenAI(api_key=API_KEY, base_url=BASE_URL, timeout=30.0, max_retries=1) # hopefully this works lol

    def normalize(self, text):
      return re.sub(r"\s+", " ", text.strip().casefold())
    def parse_response(self, content):
      return parse_json_payload(content, list)

    def contains_private_information(self, content):
        if not isinstance(content, str): return True
        return any(p.search(content) for p in self.PRIVATE_PATTERNS)

    def is_safe_memory(self, content):
        if not isinstance(content, str) or not (content := content.strip()) or len(content) > 500 or len(content.split()) < 3 or self.contains_private_information(content):
            return False
        return True

    def is_valid_evidence(self, evidence, user_messages):
        if not isinstance(evidence, str) or not (evidence := evidence.strip()) or len(evidence) > 500 or len(evidence.split()) < 3 or self.contains_private_information(evidence):
            return False
        norm_ev = self.normalize(evidence)
        for m in user_messages:
            if norm_ev in self.normalize(m["content"]): return True
        return False

    def extract(self, messages):
        if not isinstance(messages, list): return 0
        user_messages = [m for m in messages if isinstance(m, dict) and m.get("role") == "user" and isinstance(m.get("content"), str) and m["content"].strip()]
        if not user_messages: return 0
        try:
            ensure_ai_available()
            response = self.client.chat.completions.create(
                model=MEMORY_MODEL,
                messages=[
                    {"role": "system", "content": "You are Huss's memory extraction system.\nExtract useful, explicit, long-term information directly stated by the user.\nAllowed categories:\n- preference\n- project\n- decision\n\nSTRICT RULES:\n- Only extract statements explicitly made by the user.\n- Never infer facts from implications or context.\n- Never extract facts from assistant messages.\n- Do not treat questions, hypotheticals or quoted statements from other people as user facts.\n- Never save names, identity claims, age, address, school, contact details or sensitive personal information.\n- Do not save health, medical, religious, political, sexual or criminal-history information.\n- Ignore temporary questions and casual conversation.\n- Ignore temporary moods and passing circumstances.\n- Avoid duplicates.\n- Keep memories short and specific.\n\nEVIDENCE REQUIREMENT:\nEvery memory MUST include an exact quotation copied from one of the user's messages.\nThe evidence must directly support the memory. Do not rewrite or paraphrase the evidence. If you cannot provide exact supporting evidence, do not extract the memory.\n\nReturn ONLY valid JSON in this format:\n\n[\n    {\n        \"category\": \"preference\",\n        \"content\": \"The user prefers concise explanations.\",\n        \"evidence\": \"I prefer concise explanations\"\n    }\n]\n\nReturn [] if nothing qualifies."},
                    {"role": "user", "content": json.dumps(user_messages, ensure_ascii=False)}
                ],
                temperature=0.1,
                max_tokens=500,
            )
            content = response.choices[0].message.content or "[]"
            extracted = self.parse_response(content)
            existing = {self.normalize(mem["content"]) for mem in self.memory.recall(limit=10000)}
            saved = 0
            for item in extracted:
                if not isinstance(item, dict): continue
                cat, mem_c, ev = item.get("category"), item.get("content"), item.get("evidence")
                if not isinstance(cat, str) or not isinstance(mem_c, str): continue
                cat, mem_c, ev = cat.strip().lower(), mem_c.strip(), ev.strip() if isinstance(ev, str) else ""
                if cat not in self.ALLOWED_CATEGORIES or not self.is_safe_memory(mem_c) or not self.is_valid_evidence(ev, user_messages): continue
                norm = self.normalize(mem_c)
                if norm in existing: continue
                self.memory.remember(cat, mem_c, ev)
                existing.add(norm)
                saved += 1
            if saved: print(f"Huss memory: saved {saved} evidence-backed memories.")
            return saved
        except QuotaExhausted as e:
            print("Huss memory extraction skipped:", str(e))
            return 0
        except Exception as e:
            if is_quota_error(e):
                mark_quota_exhausted(e)
                print("Huss memory extraction stopped: AI quota exhausted.")
                return 0
            print("Memory extraction failed:", repr(e))
            return 0