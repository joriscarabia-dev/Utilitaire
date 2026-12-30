import json
import tempfile
import unittest
from pathlib import Path

import keyremap


class KeyMappingTests(unittest.TestCase):
    def test_default_mapping(self):
        self.assertEqual(keyremap.load_mappings(), {"F10": "é"})

    def test_parse_mapping(self):
        self.assertEqual(keyremap.parse_mapping("F10=2"), ("F10", "2"))

    def test_parse_accented_example(self):
        self.assertEqual(keyremap.parse_mapping("F10=é(2)"), ("F10", "2"))

    def test_parse_unicode_character(self):
        self.assertEqual(keyremap.parse_mapping("F10=é"), ("F10", "é"))

    def test_parse_sequence(self):
        self.assertEqual(
            keyremap.parse_mapping("F10=é, ENTER"), ("F10", "é, ENTER")
        )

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

    def test_unicode_character(self):
        self.assertEqual(keyremap.target_to_keystrokes("é"), [("unicode", "é")])

    def test_unicode_codepoint(self):
        self.assertEqual(
            keyremap.target_to_keystrokes("U+00E9"), [("unicode", "é")]
        )
        self.assertEqual(
            keyremap.normalize_target_sequence("u+00e9"), "U+00E9"
        )

    def test_virtual_key(self):
        self.assertEqual(keyremap.target_to_keystrokes("2"), [("vk", 0x32)])

    def test_sequence_keystrokes(self):
        self.assertEqual(
            keyremap.target_to_keystrokes("é, ENTER"),
            [("unicode", "é"), ("vk", 0x0D)],
        )

    def test_mapping_arguments(self):
        self.assertEqual(
            keyremap.mapping_arguments({"F10": "2", "F9": "ENTER"}),
            ["--map", "F10=2", "--map", "F9=ENTER"],
        )

    def test_mapping_arguments_with_latency(self):
        self.assertEqual(
            keyremap.mapping_arguments({"F10": "é, ENTER"}, 125),
            ["--map", "F10=é, ENTER", "--latency", "125"],
        )

    def test_normalize_latency(self):
        self.assertEqual(keyremap.normalize_latency("0"), 0)
        self.assertEqual(keyremap.normalize_latency("125"), 125)
        self.assertEqual(keyremap.normalize_latency(60000), 60000)

    def test_invalid_latency(self):
        for value in ("-1", "60001", "abc", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                keyremap.normalize_latency(value)

    def test_load_json_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mappings.json"
            path.write_text(
                json.dumps({"F10": "é", "F9": "ENTER"}, ensure_ascii=False),
                encoding="utf-8",
            )
            self.assertEqual(
                keyremap.load_mappings(config_path=path),
                {"F10": "é", "F9": "ENTER"},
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

    def test_unknown_source_key(self):
        with self.assertRaises(ValueError):
            keyremap.normalize_key("NOT_A_KEY")

    def test_unknown_target(self):
        with self.assertRaises(ValueError):
            keyremap.normalize_target_sequence("NOT_A_KEY")

    def test_invalid_unicode_codepoint(self):
        with self.assertRaises(ValueError):
            keyremap.normalize_target_sequence("U+ZZZZ")

    def test_empty_sequence_item(self):
        with self.assertRaises(ValueError):
            keyremap.normalize_target_sequence("é,")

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
