"""Claude limits through Claude Code's own status line: no token, no network."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'mods/prodsovet' / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bridge = load('claude_statusline', 'claude-statusline.py')
limits = load('limits', 'limits.py')
SESSION = {'model': {'display_name': 'Opus'},
           'rate_limits': {'five_hour': {'used_percentage': 23.4, 'resets_at': 2000},
                           'seven_day': {'used_percentage': 41, 'resets_at': 500}}}


class StatusLineBridge(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.file = Path(self.dir.name) / 'claude-limits.json'

    def tearDown(self):
        self.dir.cleanup()

    def test_round_trip(self):
        bridge.save(bridge.limits(SESSION), self.file, now=1000)
        self.assertEqual(limits.claude_status_line(self.file, now=1000), {
            '5h': {'used': 23.4, 'minutes': 300, 'resets': 2000},
            # The weekly window reset at 500: back at zero.
            '7d': {'used': 0.0, 'minutes': 10080, 'resets': 500}})

    def test_line(self):
        self.assertEqual(bridge.line(SESSION, bridge.limits(SESSION)), 'Opus · 5h 23% · 7d 41%')

    def test_without_limits_nothing_is_written(self):
        self.assertEqual(bridge.limits({'model': {'display_name': 'Opus'}}), {})
        self.assertEqual(bridge.limits({'rate_limits': {'five_hour': {'used_percentage': True}}}), {})
        self.assertIsNone(limits.claude_status_line(self.file))

    def test_broken_file_is_ignored(self):
        self.file.write_text('{not json')
        self.assertIsNone(limits.claude_status_line(self.file))

    def test_no_token_off_macos(self):
        if sys.platform == 'darwin':
            self.skipTest('macOS keeps its Keychain source')
        source = (ROOT / 'mods/prodsovet/limits.py').read_text()
        self.assertIn("if sys.platform != 'darwin':\n        raise FileNotFoundError", source)


if __name__ == '__main__':
    unittest.main()
