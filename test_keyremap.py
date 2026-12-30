import json
import queue
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, call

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

    def test_text_mode_preserves_arbitrary_text(self):
        text = " Bonjour, à tous ! "
        self.assertEqual(
            keyremap.parse_mapping(f"F10={text}", input_mode="text"),
            ("F10", text),
        )
        self.assertEqual(
            keyremap.load_mappings(specs=[f"F10={text}"], input_mode="text"),
            {"F10": text},
        )

    def test_text_mode_accepts_unknown_words(self):
        self.assertEqual(
            keyremap.parse_mapping("F10=NOT_A_KEY", input_mode="text"),
            ("F10", "NOT_A_KEY"),
        )

    def test_text_to_keystrokes_exact(self):
        self.assertEqual(
            keyremap.text_to_keystrokes(" A,B "),
            [
                ("unicode", " "),
                ("unicode", "A"),
                ("unicode", ","),
                ("unicode", "B"),
                ("unicode", " "),
            ],
        )

    def test_text_to_keystrokes_newline(self):
        self.assertEqual(
            keyremap.text_to_keystrokes("a\nb"),
            [("unicode", "a"), ("vk", 0x0D), ("unicode", "b")],
        )

    def test_text_to_keystrokes_emoji(self):
        result = keyremap.text_to_keystrokes("😀")
        self.assertEqual(len(result), 2)
        self.assertTrue(
            all(kind == "unicode" and isinstance(value, int) for kind, value in result)
        )

    def test_text_mode_rejects_empty_text(self):
        with self.assertRaises(ValueError):
            keyremap.parse_mapping("F10=", input_mode="text")

    def test_mapping_arguments_with_mode(self):
        self.assertEqual(
            keyremap.mapping_arguments({"F10": "é"}, input_mode="text"),
            ["--map", "F10=é", "--mode", "text"],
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

    def test_mapping_arguments_with_hold(self):
        self.assertEqual(
            keyremap.mapping_arguments({"F10": "é"}, 100, True, 0),
            [
                "--map",
                "F10=é",
                "--latency",
                "100",
                "--hold",
                "--hold-duration",
                "0",
            ],
        )

    def test_normalize_hold_duration(self):
        self.assertEqual(keyremap.normalize_hold_duration("0"), 0)
        self.assertEqual(keyremap.normalize_hold_duration("500"), 500)
        self.assertEqual(keyremap.normalize_hold_duration(3600000), 3600000)

    def test_invalid_hold_duration(self):
        for value in ("-1", "3600001", "abc", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                keyremap.normalize_hold_duration(value)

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


class KeyRemapperQueueTests(unittest.TestCase):
    def make_remapper(self, hold, hold_duration):
        remapper = keyremap.KeyRemapper.__new__(keyremap.KeyRemapper)
        remapper.latency_ms = 0
        remapper.hold = hold
        remapper.hold_duration = hold_duration
        remapper._queue = queue.Queue()
        remapper._stop_event = threading.Event()
        remapper._send_key = Mock()
        remapper._report_error = Mock()
        return remapper

    def test_release_immediately(self):
        remapper = self.make_remapper(hold=False, hold_duration=0)
        remapper._queue.put([("unicode", "é")])
        remapper._queue.put(None)
        remapper._process_queue()
        self.assertEqual(
            remapper._send_key.call_args_list,
            [call("unicode", "é", False), call("unicode", "é", True)],
        )

    def test_release_after_duration(self):
        remapper = self.make_remapper(hold=True, hold_duration=1)
        remapper._queue.put([("unicode", "é")])
        remapper._queue.put(None)
        remapper._process_queue()
        self.assertEqual(
            remapper._send_key.call_args_list,
            [call("unicode", "é", False), call("unicode", "é", True)],
        )

    def test_infinite_hold_releases_on_stop(self):
        remapper = self.make_remapper(hold=True, hold_duration=0)
        thread = threading.Thread(target=remapper._process_queue, daemon=True)
        thread.start()
        remapper._queue.put([("unicode", "é")])
        deadline = time.time() + 1
        while remapper._send_key.call_count == 0 and time.time() < deadline:
            time.sleep(0.01)
        self.assertEqual(remapper._send_key.call_count, 1)
        remapper._send_key.assert_called_once_with("unicode", "é", False)
        remapper._stop_event.set()
        remapper._queue.put(None)
        thread.join(timeout=1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(
            remapper._send_key.call_args_list,
            [call("unicode", "é", False), call("unicode", "é", True)],
        )


if __name__ == "__main__":
    unittest.main()
