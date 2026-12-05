import json
import re

#9ne shared json parser cuz i mess those up


def parse_json_payload(content, expected_type=dict):
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Empty model response.")

    raw = content.strip()

    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.IGNORECASE).strip()

    decoder = json.JSONDecoder()

    # Decode nested JSON strings.
    for _ in range(4):
        try:
            decoded = json.loads(raw)
        except json.JSONDecodeError:
            break

        if isinstance(decoded, expected_type):
            return decoded

        if isinstance(decoded, str):
            raw = decoded.strip()
            continue

        break

    # Extract JSON surrounded by explanatory text.
    opener = "{" if expected_type is dict else "["

    for index, char in enumerate(raw):
        if char != opener:
            continue

        try:
            decoded, _ = decoder.raw_decode(raw[index:])
        except json.JSONDecodeError:
            continue

        if isinstance(decoded, expected_type):
            return decoded

        if isinstance(decoded, str):
            try:
                nested = json.loads(decoded)
            except json.JSONDecodeError:
                continue

            if isinstance(nested, expected_type):
                return nested

    expected = "object" if expected_type is dict else "array"
    raise ValueError(f"Model response did not contain valid JSON {expected}.")
