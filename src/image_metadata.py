#!/usr/bin/env python3
"""Extract prompt-oriented metadata from PNG, JPEG, and WebP images.

This module is intentionally read-only and uses only the Python standard library.
It returns raw text fields plus a small normalized view suitable for runbook review.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
JPEG_XMP_HEADER = b"http://ns.adobe.com/xap/1.0/\x00"
MAX_METADATA_TEXT_BYTES = 16 * 1024 * 1024
GENERATION_MARKERS = (
    "Negative prompt:",
    "Steps:",
    "Sampler:",
    "Schedule type:",
    "CFG scale:",
    "Seed:",
    "Size:",
    "Model:",
    "Denoising strength:",
    "Hires steps:",
)
TEXT_TAGS = {
    0x010E: "ImageDescription",
    0x010F: "Make",
    0x0110: "Model",
    0x9286: "UserComment",
    0x9C9B: "XPTitle",
    0x9C9C: "XPComment",
}


class MetadataError(ValueError):
    pass


def _decompress_metadata(data: bytes) -> bytes:
    decompressor = zlib.decompressobj()
    decoded = decompressor.decompress(data, MAX_METADATA_TEXT_BYTES + 1)
    if len(decoded) > MAX_METADATA_TEXT_BYTES or decompressor.unconsumed_tail:
        raise MetadataError(
            f"compressed metadata exceeds {MAX_METADATA_TEXT_BYTES} bytes"
        )
    if not decompressor.eof:
        raise zlib.error("incomplete compressed metadata stream")
    return decoded


def _u16(data: bytes, offset: int, endian: str) -> int:
    return struct.unpack_from(endian + "H", data, offset)[0]


def _u32(data: bytes, offset: int, endian: str) -> int:
    return struct.unpack_from(endian + "I", data, offset)[0]


def _decode_best(data: bytes) -> str:
    for encoding in ("utf-8", "utf-16le", "utf-16be", "ms932", "shift_jis"):
        try:
            text = data.decode(encoding)
        except UnicodeError:
            continue
        if text:
            return text.strip("\x00")
    return data.decode("latin-1", errors="replace").strip("\x00")


def _looks_utf16(data: bytes) -> bool:
    return data.startswith((b"\xff\xfe", b"\xfe\xff")) or (
        bool(data) and data.count(0) / len(data) > 0.2
    )


def _decode_utf16_comment(data: bytes) -> str:
    while data.endswith(b"\x00\x00"):
        data = data[:-2]
    if len(data) % 2 and data.endswith(b"\x00"):
        data = data[:-1]
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16le", errors="replace").strip("\x00")
    if data.startswith(b"\xfe\xff"):
        return data[2:].decode("utf-16be", errors="replace").strip("\x00")
    if len(data) >= 4:
        even_zeros = data[0::2].count(0)
        odd_zeros = data[1::2].count(0)
        pairs = len(data) // 2
        threshold = max(2, pairs // 4)
        if even_zeros >= threshold and even_zeros >= odd_zeros * 2:
            return data.decode("utf-16be", errors="replace").strip("\x00")
        if odd_zeros >= threshold and odd_zeros >= even_zeros * 2:
            return data.decode("utf-16le", errors="replace").strip("\x00")
    candidates = []
    for encoding in ("utf-16le", "utf-16be"):
        try:
            text = data.decode(encoding).strip("\x00")
        except UnicodeError:
            continue
        score = sum(marker in text for marker in GENERATION_MARKERS)
        candidates.append((score, text))
    if candidates:
        best_score = max(score for score, _ in candidates)
        best = [text for score, text in candidates if score == best_score]
        if best_score > 0 and len(best) == 1:
            return best[0]
    return data.decode("latin-1")


def _decode_xmp(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        return data[3:].decode("utf-8", errors="replace")
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16le", errors="replace").strip("\x00")
    if data.startswith(b"\xfe\xff"):
        return data[2:].decode("utf-16be", errors="replace").strip("\x00")
    if _looks_utf16(data):
        even_zeros = data[0::2].count(0)
        odd_zeros = data[1::2].count(0)
        encoding = "utf-16le" if odd_zeros >= even_zeros else "utf-16be"
        return data.decode(encoding, errors="replace").strip("\x00")
    return _decode_best(data)


def _decode_exif_value(tag: int, value: bytes) -> str:
    if tag == 0x9286:
        if len(value) >= 8:
            prefix, content = value[:8], value[8:]
            if prefix.startswith(b"ASCII"):
                return content.rstrip(b"\x00").decode("latin-1", errors="replace")
            if prefix.startswith(b"UNICODE"):
                return _decode_utf16_comment(content)
            if prefix.startswith(b"JIS"):
                return content.rstrip(b"\x00").decode("ms932", errors="replace")
        if _looks_utf16(value):
            return _decode_utf16_comment(value)
    if tag in {0x9C9B, 0x9C9C}:
        return value.decode("utf-16le", errors="replace").strip("\x00")
    return _decode_best(value.rstrip(b"\x00"))


def _parse_tiff(data: bytes) -> dict[str, str]:
    if len(data) < 8 or data[:2] not in {b"II", b"MM"}:
        return {}
    endian = "<" if data[:2] == b"II" else ">"
    if _u16(data, 2, endian) != 42:
        return {}
    sizes = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}
    found: dict[str, str] = {}
    pending = [_u32(data, 4, endian)]
    visited: set[int] = set()
    while pending:
        offset = pending.pop()
        if offset in visited or offset < 0 or offset + 2 > len(data):
            continue
        visited.add(offset)
        count = _u16(data, offset, endian)
        for cursor in range(offset + 2, offset + 2 + count * 12, 12):
            if cursor + 12 > len(data):
                break
            tag = _u16(data, cursor, endian)
            value_type = _u16(data, cursor + 2, endian)
            components = _u32(data, cursor + 4, endian)
            size = sizes.get(value_type, 0) * components
            if not size:
                continue
            if size <= 4:
                value = data[cursor + 8 : cursor + 8 + size]
            else:
                value_offset = _u32(data, cursor + 8, endian)
                if value_offset + size > len(data):
                    continue
                value = data[value_offset : value_offset + size]
            if tag == 0x8769 and components == 1:
                pending.append(_u32(data, cursor + 8, endian))
            elif tag in TEXT_TAGS:
                text = _decode_exif_value(tag, value)
                if text:
                    found.setdefault(TEXT_TAGS[tag], text)
    return found


def _xmp_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {"XMP": text}
    names = {"parameters", "Parameters", "sd-metadata", "sd_metadata"}
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        root = None
    if root is not None:
        for element in root.iter():
            for name, value in element.attrib.items():
                local_name = name.split("}")[-1]
                if local_name in names and value.strip():
                    fields.setdefault(local_name, html.unescape(value.strip()))
    if not any(name in fields for name in names):
        for match in re.finditer(
            r'([A-Za-z_:.-]*(?:parameters|Parameters|sd-metadata|sd_metadata))="([^"]+)"',
            text,
        ):
            fields.setdefault(match.group(1).split(":")[-1], html.unescape(match.group(2)))
    return fields


def _parse_png(data: bytes) -> dict[str, str]:
    fields: dict[str, str] = {}
    offset = len(PNG_SIGNATURE)
    while offset + 12 <= len(data):
        length = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4 : offset + 8]
        payload = data[offset + 8 : offset + 8 + length]
        offset += 12 + length
        if kind == b"tEXt" and b"\x00" in payload:
            key, value = payload.split(b"\x00", 1)
            fields[key.decode("latin-1")] = value.decode("latin-1", errors="replace")
        elif kind == b"zTXt" and b"\x00" in payload:
            key, value = payload.split(b"\x00", 1)
            if value[:1] == b"\x00":
                fields[key.decode("latin-1")] = _decompress_metadata(value[1:]).decode(
                    "latin-1", errors="replace"
                )
        elif kind == b"iTXt" and b"\x00" in payload:
            key_end = payload.find(b"\x00")
            position = key_end + 1
            if position + 2 <= len(payload):
                compressed = payload[position] == 1
                position += 2
                language_end = payload.find(b"\x00", position)
                translated_end = payload.find(b"\x00", language_end + 1)
                if language_end >= 0 and translated_end >= 0:
                    body = payload[translated_end + 1 :]
                    if compressed:
                        body = _decompress_metadata(body)
                    fields[payload[:key_end].decode("latin-1")] = body.decode(
                        "utf-8", errors="replace"
                    )
        elif kind == b"IEND":
            break
    return fields


def _parse_jpeg(data: bytes) -> dict[str, str]:
    fields: dict[str, str] = {}
    offset = 2
    comments: list[str] = []
    while offset + 4 <= len(data):
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data) or data[offset] in {0xD9, 0xDA}:
            break
        marker = data[offset]
        offset += 1
        if 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            break
        length = struct.unpack_from(">H", data, offset)[0]
        payload = data[offset + 2 : offset + length]
        offset += length
        if marker == 0xE1 and payload.startswith(b"Exif\x00\x00"):
            fields.update({k: v for k, v in _parse_tiff(payload[6:]).items() if k not in fields})
        elif marker == 0xE1 and payload.startswith(JPEG_XMP_HEADER):
            fields.update(_xmp_fields(_decode_xmp(payload[len(JPEG_XMP_HEADER) :])))
        elif marker == 0xFE:
            comments.append(_decode_best(payload))
    if comments:
        fields["Comment"] = "\n".join(comments)
    return fields


def _parse_webp(data: bytes) -> dict[str, str]:
    fields: dict[str, str] = {}
    offset = 12
    while offset + 8 <= len(data):
        kind = data[offset : offset + 4]
        length = struct.unpack_from("<I", data, offset + 4)[0]
        payload = data[offset + 8 : offset + 8 + length]
        offset += 8 + length + (length & 1)
        if kind == b"EXIF":
            if payload.startswith(b"Exif\x00\x00"):
                payload = payload[6:]
            fields.update({k: v for k, v in _parse_tiff(payload).items() if k not in fields})
        elif kind == b"XMP ":
            fields.update(_xmp_fields(_decode_xmp(payload)))
    if fields.get("Model", "").startswith("prompt:"):
        fields.setdefault("prompt", fields["Model"][7:])
    if fields.get("Make", "").startswith("workflow:"):
        fields.setdefault("workflow", fields["Make"][9:])
    return fields


def _normalize(raw: dict[str, str]) -> dict[str, object]:
    parameters = next(
        (raw.get(key) for key in ("parameters", "Parameters", "sd-metadata", "sd_metadata") if raw.get(key)),
        None,
    )
    if not parameters:
        for key in ("UserComment", "XPComment", "ImageDescription", "Comment"):
            value = raw.get(key)
            if value and ("Negative prompt:" in value or "Steps:" in value):
                parameters = value
                break
    normalized: dict[str, object] = {}
    if parameters:
        normalized["parameters_raw"] = parameters
        negative_marker = "\nNegative prompt:"
        settings_match = re.search(r"\n(?=Steps:|Sampler:|CFG scale:|Seed:|Size:|Model:)", parameters)
        prompt_part = parameters[: settings_match.start()] if settings_match else parameters
        settings_part = parameters[settings_match.start() + 1 :] if settings_match else ""
        if negative_marker in prompt_part:
            prompt, negative = prompt_part.split(negative_marker, 1)
            normalized["prompt"] = prompt.strip()
            normalized["negative_prompt"] = negative.strip()
        else:
            normalized["prompt"] = prompt_part.strip()
        settings: dict[str, str] = {}
        for item in _split_settings(settings_part):
            if ":" in item:
                key, value = item.split(":", 1)
                settings[key.strip()] = value.strip()
        if settings:
            normalized["settings"] = settings
    for source, target in (("prompt", "prompt"), ("Prompt", "prompt"), ("negative_prompt", "negative_prompt")):
        if source in raw and target not in normalized:
            normalized[target] = raw[source]
    for key in ("prompt", "workflow"):
        value = raw.get(key)
        if value and value.lstrip().startswith(("{", "[")):
            try:
                normalized[key + "_json"] = json.loads(value)
            except json.JSONDecodeError:
                pass
    return normalized


def _split_settings(text: str) -> list[str]:
    items: list[str] = []
    start = 0
    quote = ""
    escaped = False
    for index, character in enumerate(text):
        if escaped:
            escaped = False
        elif quote and character == "\\":
            escaped = True
        elif character in {'"', "'"}:
            if not quote:
                quote = character
            elif quote == character:
                quote = ""
        elif character == "," and not quote:
            remainder = text[index + 1 :]
            if re.match(r"\s*[A-Za-z][A-Za-z0-9 /_-]*:", remainder):
                items.append(text[start:index])
                start = index + 1
    items.append(text[start:])
    return items


def parse_image(path: str | Path) -> dict[str, object]:
    image = Path(path)
    if image.is_symlink() or not image.is_file():
        raise MetadataError(f"expected a regular image file: {image}")
    data = image.read_bytes()
    if data.startswith(PNG_SIGNATURE):
        kind, raw = "png", _parse_png(data)
    elif data.startswith(b"\xff\xd8"):
        kind, raw = "jpeg", _parse_jpeg(data)
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        kind, raw = "webp", _parse_webp(data)
    else:
        raise MetadataError("supported image signatures are PNG, JPEG, and WebP")
    return {"path": str(image.resolve()), "format": kind, "fields": _normalize(raw), "raw": raw}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--compact", action="store_true")
    args = parser.parse_args()
    try:
        result = parse_image(args.image)
    except (OSError, MetadataError, struct.error, zlib.error) as error:
        print(f"STOP: metadata extraction failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
