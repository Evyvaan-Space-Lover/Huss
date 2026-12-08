import json
import re


def repair_json_string_newlines(raw):
    output = []
    in_string = False
    escaped = False

    # JSON strings can't contain raw line breaks; teach them manners first.
    for char in raw:
        if in_string:
            if escaped:
                output.append(char)
                escaped = False
                continue

            if char == "\\":
                output.append(char)
                escaped = True
                continue

            if char == '"':
                output.append(char)
                in_string = False
                continue

            if char == "\n":
                output.append("\\n")
                continue

            if char == "\r":
                output.append("\\r")
                continue

            if char == "\t":
                output.append("\\t")
                continue

            output.append(char)

        else:
            output.append(char)
            if char == '"':
                in_string = True

    return "".join(output)


def parse_json_payload(content, expected_type=dict):
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Empty model response.")

    raw = content.strip()

    raw = re.sub(
        r"^\s*```(?:json)?\s*|\s*```\s*$",
        "",
        raw,
        flags=re.IGNORECASE,
    ).strip()

    decoder = json.JSONDecoder()

    # Try clean JSON first, then the repaired version; no need to panic yet.
    for candidate in (raw, repair_json_string_newlines(raw)):
        current = candidate

        for _ in range(4):
            try:
                decoded = json.loads(current)
            except json.JSONDecodeError:
                break

            if isinstance(decoded, expected_type):
                return decoded

            if isinstance(decoded, str):
                current = decoded.strip()
                continue

            break

        # Extract an object/list from surrounding text.
        opener = "{" if expected_type is dict else "["

        for index, char in enumerate(candidate):
            if char != opener:
                continue

            fragment = candidate[index:]

            for attempt in (fragment, repair_json_string_newlines(fragment)):
                try:
                    decoded, _ = decoder.raw_decode(attempt)
                except json.JSONDecodeError:
                    continue

                if isinstance(decoded, expected_type):
                    return decoded

                if isinstance(decoded, str):
                    try:
                        nested = json.loads(
                            repair_json_string_newlines(decoded)
                        )
                    except json.JSONDecodeError:
                        continue

                    if isinstance(nested, expected_type):
                        return nested

    expected = "object" if expected_type is dict else "array"
    raise ValueError(f"Model response did not contain valid JSON {expected}.")
