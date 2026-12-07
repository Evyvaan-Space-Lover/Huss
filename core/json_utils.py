import json
import re

def repair_json_string_newlines(raw):
    # fixes raw string newlines so json.loads doesn't throw a fit
    output, in_str, esc = [], False, False
    for c in raw:
        if in_str:
            if esc:
                output.append(c)
                esc = False
                continue
            if c == "\\":
                output.append(c)
                esc = True
                continue
            if c == '"':
                output.append(c)
                in_str = False
                continue
            if c == "\n": output.append("\\n"); continue
            if c == "\r": output.append("\\r"); continue
            if c == "\t": output.append("\\t"); continue
            output.append(c)
        else:
            output.append(c)
            if c == '"': in_str = True
    return "".join(output)

def parse_json_payload(content, expected_type=dict):
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Empty model response.")

    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", content.strip(), flags=re.IGNORECASE).strip()
    decoder = json.JSONDecoder()

    # try raw and newline-fixed versions
    for candidate in (raw, repair_json_string_newlines(raw)):
        cur = candidate
        for _ in range(4):
            try:
                decoded = json.loads(cur)
            except json.JSONDecodeError:
                break
            if isinstance(decoded, expected_type): return decoded
            if isinstance(decoded, str):
                cur = decoded.strip()
                continue
            break

        opener = "{" if expected_type is dict else "["
        for i, char in enumerate(candidate):
            if char != opener: continue
            frag = candidate[i:]
            for attempt in (frag, repair_json_string_newlines(frag)):
                try:
                    decoded, _ = decoder.raw_decode(attempt)
                except json.JSONDecodeError:
                    continue
                if isinstance(decoded, expected_type): return decoded
                if isinstance(decoded, str):
                    try:
                        nested = json.loads(repair_json_string_newlines(decoded))
                    except json.JSONDecodeError:
                        continue
                    if isinstance(nested, expected_type): return nested

    exp_name = "object" if expected_type is dict else "array"
    raise ValueError(f"Model response did not contain valid JSON {exp_name}.")