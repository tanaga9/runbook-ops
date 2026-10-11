import json
import unittest

from src.json_string_patch import replace_json_string


class JsonStringPatchTest(unittest.TestCase):
    def test_changes_only_selected_token_with_escaped_keys_and_crlf(self):
        raw = (
            b'{\r\n  "name":"V1", "files":['
            b'{"name":"preview.png","hashes":{"SHA256":"same"}},'
            b'{"name":"other.safetensors"},'
            b'{"\\u006eame" : "V1", "nested":{"name":"V1"}}],'
            b'"numbers":[1.000e-10,-0.0],"text":"\\u65e5"\r\n}\r\n'
        )
        result = replace_json_string(raw, ("files", 2, "name"), "Portrait.safetensors")
        expected = raw.replace(
            b'"\\u006eame" : "V1"',
            b'"\\u006eame" : "Portrait.safetensors"',
            1,
        )
        self.assertEqual(result, expected)

    def test_unicode_offsets_quotes_and_backslashes(self):
        raw = '{"日本語":"保持", "name":"old", "tail":"保持"}'.encode()
        name = '新しい "名前"\\.safetensors'
        result = replace_json_string(raw, ("name",), name)
        token = json.dumps(name, ensure_ascii=False).encode()
        self.assertEqual(result, raw.replace(b'"old"', token))
        self.assertEqual(json.loads(result)["name"], name)

    def test_preserves_utf8_bom(self):
        raw = b'\xef\xbb\xbf{"name":"old"}\n'
        self.assertEqual(
            replace_json_string(raw, ("name",), "new"),
            b'\xef\xbb\xbf{"name":"new"}\n',
        )

    def test_root_and_array_string_values(self):
        self.assertEqual(replace_json_string(b' "old"\n', (), "new"), b' "new"\n')
        self.assertEqual(
            replace_json_string(b'[{},[],"old",{"name":"old"}]', (2,), "new"),
            b'[{},[],"new",{"name":"old"}]',
        )

    def test_rejects_duplicate_keys_including_escaped_aliases(self):
        for raw in (b'{"name":"first","name":"second"}',
                    b'{"name":"first","\\u006eame":"second"}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                replace_json_string(raw, ("name",), "new")

    def test_rejects_missing_paths_and_non_string_values(self):
        for path in (("absent",), ("files", 3), ("files", -1),
                     ("files", "0"), ("files", True), ("files", 0)):
            with self.subTest(path=path), self.assertRaises(ValueError):
                replace_json_string(b'{"files":[null]}', path, "new")

    def test_rejects_invalid_json_and_replacement(self):
        for raw in (b'{"name":"old",}', b'{"name":"old"} extra'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                replace_json_string(raw, ("name",), "new")
        with self.assertRaises(ValueError):
            replace_json_string(b'{"name":"old"}', ("name",), None)


if __name__ == "__main__":
    unittest.main()
