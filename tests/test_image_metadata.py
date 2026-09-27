import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

from src.image_metadata import (
    MetadataError,
    _decode_exif_value,
    _decode_xmp,
    _normalize,
    parse_image,
)


def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", 0)


def make_png(*chunks: bytes) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"".join(chunks) + png_chunk(b"IEND", b"")


def make_jpeg_xmp(xmp: bytes) -> bytes:
    payload = b"http://ns.adobe.com/xap/1.0/\x00" + xmp
    return b"\xff\xd8\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload + b"\xff\xd9"


class ImageMetadataTest(unittest.TestCase):
    def write_image(self, content: bytes, suffix: str = ".png") -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / ("source" + suffix)
        path.write_bytes(content)
        return path

    def test_extracts_a1111_png_parameters(self):
        parameters = (
            "portrait, window light\nNegative prompt: blur\n"
            "Steps: 24, Sampler: Euler, CFG scale: 6, Seed: 17, Size: 768x1024"
        )
        image = self.write_image(
            make_png(png_chunk(b"tEXt", b"parameters\x00" + parameters.encode("latin-1")))
        )

        result = parse_image(image)

        self.assertEqual(result["format"], "png")
        self.assertEqual(result["fields"]["prompt"], "portrait, window light")
        self.assertEqual(result["fields"]["negative_prompt"], "blur")
        self.assertEqual(result["fields"]["settings"]["Seed"], "17")

    def test_extracts_compressed_png_text(self):
        payload = b"parameters\x00\x00" + zlib.compress(b"cat\nSteps: 12, Seed: 3")
        image = self.write_image(make_png(png_chunk(b"zTXt", payload)))

        result = parse_image(image)

        self.assertEqual(result["fields"]["prompt"], "cat")
        self.assertEqual(result["fields"]["settings"]["Steps"], "12")

    def test_extracts_utf8_itxt(self):
        body = "夜景\nNegative prompt: 昼\nSteps: 20, Seed: 9".encode("utf-8")
        payload = b"parameters\x00\x00\x00\x00\x00" + body
        image = self.write_image(make_png(png_chunk(b"iTXt", payload)))

        result = parse_image(image)

        self.assertEqual(result["fields"]["prompt"], "夜景")
        self.assertEqual(result["fields"]["negative_prompt"], "昼")

    def test_extracts_standard_jpeg_xmp(self):
        xmp = b'<rdf parameters="portrait&#10;Steps: 20, Seed: 4" />'
        image = self.write_image(make_jpeg_xmp(xmp), ".jpg")

        result = parse_image(image)

        self.assertEqual(result["format"], "jpeg")
        self.assertEqual(result["fields"]["prompt"], "portrait")
        self.assertEqual(result["fields"]["settings"]["Seed"], "4")

    def test_rejects_oversized_compressed_png_text(self):
        payload = b"parameters\x00\x00" + zlib.compress(b"x" * 33)
        image = self.write_image(make_png(png_chunk(b"zTXt", payload)))

        with mock.patch("src.image_metadata.MAX_METADATA_TEXT_BYTES", 32):
            with self.assertRaisesRegex(MetadataError, "compressed metadata exceeds"):
                parse_image(image)

    def test_preserves_commas_inside_quoted_setting_values(self):
        parameters = (
            'portrait\nSteps: 20, Sampler: Euler, '
            'Lora hashes: "first: aaa, second: bbb", Seed: 1'
        )

        fields = _normalize({"parameters": parameters})

        self.assertEqual(fields["settings"]["Lora hashes"], '"first: aaa, second: bbb"')
        self.assertNotIn("second", fields["settings"])
        self.assertEqual(fields["settings"]["Seed"], "1")

    def test_decodes_little_and_big_endian_unicode_user_comments(self):
        parameters = "portrait\nNegative prompt: blur\nSteps: 25, Sampler: Euler a"
        prefix = b"UNICODE\x00"

        for encoding in ("utf-16le", "utf-16be"):
            with self.subTest(encoding=encoding):
                decoded = _decode_exif_value(0x9286, prefix + parameters.encode(encoding))
                fields = _normalize({"UserComment": decoded})
                self.assertEqual(fields["prompt"], "portrait")
                self.assertEqual(fields["negative_prompt"], "blur")
                self.assertEqual(fields["settings"]["Steps"], "25")

    def test_unicode_user_comment_honors_bom(self):
        prefix = b"UNICODE\x00"
        value = prefix + b"\xfe\xff" + "夜景\nSteps: 20".encode("utf-16be")

        decoded = _decode_exif_value(0x9286, value)

        self.assertEqual(decoded, "夜景\nSteps: 20")

    def test_decodes_prefixless_utf16_user_comment(self):
        parameters = "portrait\nNegative prompt: blur\nSteps: 20"

        decoded = _decode_exif_value(0x9286, parameters.encode("utf-16be"))

        self.assertEqual(decoded, parameters)

    def test_decodes_utf16_xmp_with_and_without_bom(self):
        xmp = '<rdf parameters="portrait&#10;Steps: 20" />'
        variants = (
            b"\xff\xfe" + xmp.encode("utf-16le"),
            b"\xfe\xff" + xmp.encode("utf-16be"),
            xmp.encode("utf-16be"),
        )

        for encoded in variants:
            with self.subTest(prefix=encoded[:2]):
                self.assertEqual(_decode_xmp(encoded), xmp)

    def test_ambiguous_unicode_user_comment_preserves_bytes(self):
        prefix = b"UNICODE\x00"
        content = "日本語".encode("utf-16be")

        decoded = _decode_exif_value(0x9286, prefix + content)

        self.assertEqual(decoded.encode("latin-1"), content)

    def test_rejects_unknown_file(self):
        image = self.write_image(json.dumps({"prompt": "cat"}).encode(), ".json")

        with self.assertRaises(MetadataError):
            parse_image(image)


if __name__ == "__main__":
    unittest.main()
