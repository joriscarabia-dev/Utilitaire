import json
import tempfile
import unittest
from pathlib import Path

import keyremap


class KeyMappingTests(unittest.TestCase):
    def test_default_mapping(self):
        self.assertEqual(keyremap.load_mappings(), {"F10": "2"})

    def test_parse_mapping(self):
        self.assertEqual(keyremap.parse_mapping("F10=2"), ("F10", "2"))

    def test_parse_accented_example(self):
        self.assertEqual(keyremap.parse_mapping("F10=é(2)"), ("F10", "2"))

    def test_normalize_virtual_key_name(self):
        self.assertEqual(keyremap.normalize_key("vk_f10"), "F10")

    def test_key_codes(self):
        self.assertEqual(keyremap.KEY_CODES["2"], 0x32)
        self.assertEqual(keyremap.KEY_CODES["F10"], 0x79)
        self.assertEqual(keyremap.KEY_CODES["ENTER"], 0x0D)

    def test_key_choices(self):
        choices = keyremap.key_choices()
        self.assertIn("F10", choices)
        self.assertIn("2", choices)
        self.assertNotIn("RETURN", choices)
        self.assertEqual(len(choices), len(set(choices)))

    def test_mapping_arguments(self):
        self.assertEqual(
            keyremap.mapping_arguments({"F10": "2", "F9": "ENTER"}),
            ["--map", "F10=2", "--map", "F9=ENTER"],
        )

    def test_load_json_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mappings.json"
            path.write_text(json.dumps({"F10": "2", "F9": "ENTER"}), encoding="utf-8")
            self.assertEqual(
                keyremap.load_mappings(config_path=path),
                {"F10": "2", "F9": "ENTER"},
            )

    def test_cli_mapping_overrides_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mappings.json"
            path.write_text(json.dumps({"F10": "2"}), encoding="utf-8")
            self.assertEqual(
                keyremap.load_mappings(config_path=path, specs=["F10=F9"]),
                {"F10": "F9"},
            )

    def test_missing_separator(self):
        with self.assertRaises(ValueError):
            keyremap.parse_mapping("F10")

    def test_unknown_key(self):
        with self.assertRaises(ValueError):
            keyremap.normalize_key("NOT_A_KEY")

    def test_identical_source_and_target(self):
        with self.assertRaises(ValueError):
            keyremap.parse_mapping("F10=F10")

    def test_configuration_must_be_an_object(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mappings.json"
            path.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                keyremap.load_mappings(config_path=path)


if __name__ == "__main__":
    unittest.main()
