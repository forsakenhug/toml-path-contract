import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from toml_path_contract import parse_path, records, resolve

ROOT = Path(__file__).resolve().parent
DOC = tomllib.loads((ROOT / "example.toml").read_text(encoding="utf-8"))


class LookupTests(unittest.TestCase):
    def test_bracket_index_cannot_match_table_key(self):
        self.assertEqual(records(DOC, ["table[0]", "table.0"]), {
            "table[0]": {"found": False},
            "table.0": {"found": True, "value": "not an array index"},
        })

    def test_bracket_and_dotted_array_indices(self):
        self.assertEqual(resolve(DOC, parse_path("items[0].label")), "first")
        self.assertEqual(resolve(DOC, parse_path("items.0.label")), "first")

    def test_negative_index(self):
        self.assertEqual(resolve(DOC, parse_path("items[-1].label")), "last")
        self.assertEqual(records(DOC, ["items[-3]"]), {"items[-3]": {"found": False}})

    def test_quoted_dotted_key_and_leading_zero(self):
        self.assertEqual(resolve(DOC, parse_path('"a.b".01')), "literal leading zero")
        self.assertEqual(resolve(DOC, parse_path("'a.b'.0")), "literal zero")
        self.assertEqual(records(DOC, ["items.01"]), {"items.01": {"found": False}})

    def test_escaped_and_empty_keys(self):
        self.assertEqual(parse_path(r'"\u0061.b" . ""'), ["a.b", ""])

    def test_array_chain_and_spaces(self):
        self.assertEqual(resolve({"matrix": [[1, 2]]}, parse_path(" matrix [ 0 ] [ -1 ] ")), 2)

    def test_false_zero_and_empty_string_are_found(self):
        results = records(DOC, ["values[0]", "values[1]", "values[2]"])
        self.assertIs(results["values[0]"]["value"], False)
        self.assertIs(type(results["values[1]"]["value"]), int)
        self.assertEqual(results["values[2]"], {"found": True, "value": ""})

    def test_invalid_paths(self):
        for path in ("", "table.", ".table", "table[01]", "table[+0]",
                     "table[-0]", "table[0", "table[0]key", "table..0", "table#0"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                parse_path(path)


class CliTests(unittest.TestCase):
    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "toml_path_contract.py"), str(ROOT / "example.toml"), *args],
            text=True, capture_output=True, check=False,
        )

    def test_normal_output(self):
        result = self.invoke("table[0]", "table.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(json.loads(result.stdout)["table[0]"]["found"])

    def test_adapter_comparison_catches_type_erasure(self):
        with tempfile.TemporaryDirectory() as tmp:
            actual = Path(tmp) / "actual.json"
            collapsed = {"table[0]": {"found": True, "value": "not an array index"}}
            actual.write_text(json.dumps(collapsed), encoding="utf-8")
            result = self.invoke("table[0]", "--against", str(actual))
            self.assertEqual(result.returncode, 1)
            self.assertIn('table[0]: expected {"found": false}', result.stderr)
            actual.write_text('{"table[0]": {"found": false}}', encoding="utf-8")
            self.assertEqual(self.invoke("table[0]", "--against", str(actual)).returncode, 0)

    def test_adapter_comparison_distinguishes_boolean_and_int(self):
        with tempfile.TemporaryDirectory() as tmp:
            actual = Path(tmp) / "actual.json"
            actual.write_text('{"values[0]": {"found": true, "value": 0}}', encoding="utf-8")
            self.assertEqual(self.invoke("values[0]", "--against", str(actual)).returncode, 1)

    def test_invalid_path_exits_two(self):
        result = self.invoke("table[01]")
        self.assertEqual(result.returncode, 2)
        self.assertIn("canonical integer", result.stderr)


if __name__ == "__main__":
    unittest.main()
