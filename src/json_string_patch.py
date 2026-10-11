"""Replace one JSON string value without changing bytes outside its token.

Pure format mechanics: no file access, target selection, or naming decisions.
Inputs must be UTF-8 JSON (an optional UTF-8 BOM is preserved).
"""

import json


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def replace_json_string(raw: bytes, path: tuple, replacement: str) -> bytes:
    """Return bytes with only the string token at an exact object/array path changed.

    Object keys are strings; array indices are nonnegative integers. Reject
    duplicate keys, missing paths, non-string values, and invalid JSON. The
    caller owns validation of the replacement's meaning and any persistence.
    """
    if not isinstance(replacement, str):
        raise ValueError("Replacement must be a string.")
    if not isinstance(path, tuple) or any(
        not isinstance(key, (str, int)) or isinstance(key, bool)
        or (isinstance(key, int) and key < 0) for key in path
    ):
        raise ValueError("Expected a tuple of object keys and array indices.")
    text = raw.decode("utf-8-sig")
    payload = json.loads(text, object_pairs_hook=_unique_object)
    value = payload
    for key in path:
        if isinstance(value, dict) and isinstance(key, str) and key in value:
            value = value[key]
        elif isinstance(value, list) and isinstance(key, int) and key < len(value):
            value = value[key]
        else:
            raise ValueError("JSON path does not exist.")
    if not isinstance(value, str):
        raise ValueError("JSON path must point to a string value.")

    decoder = json.JSONDecoder()
    span = None

    def scan(position, current=()):
        nonlocal span
        while text[position].isspace():
            position += 1
        start = position
        # Validation above guarantees the syntax and unique object keys.
        if text[position] in "{[":
            is_object = text[position] == "{"
            closing = "}" if is_object else "]"
            position += 1
            index = 0
            while True:
                while text[position].isspace():
                    position += 1
                if text[position] == closing:
                    return position + 1
                if is_object:
                    key, position = decoder.raw_decode(text, position)
                    while text[position].isspace():
                        position += 1
                    position += 1  # colon
                else:
                    key = index
                    index += 1
                position = scan(position, current + (key,))
                while text[position].isspace():
                    position += 1
                if text[position] == closing:
                    return position + 1
                position += 1  # comma
        _, end = decoder.raw_decode(text, position)
        if current == path:
            span = (start, end)
        return end

    scan(0)
    if span is None:
        raise ValueError("JSON string token was not found.")
    bom_size = 3 if raw.startswith(b"\xef\xbb\xbf") else 0
    start, end = (bom_size + len(text[:offset].encode("utf-8")) for offset in span)
    token = json.dumps(replacement, ensure_ascii=False).encode("utf-8")
    return raw[:start] + token + raw[end:]
