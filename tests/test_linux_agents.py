"""Linux paths of the session fork and the Antigravity session titles."""
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, str(ROOT / rel))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


resolve = load('resolve_linux', 'mods/session_fork/resolve.py')
titles = load('antigravity_titles', 'mods/prodsovet/antigravity-titles.py')
SID = '0b3e2c8e-1a4f-4c1e-9d2b-7f5a6c3e8d10'
CONVERSATION = '35516d19-4e2d-4eb8-bfbc-4fbfd6e2fd3e'


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux processes')
class LinuxFork(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'sessions').mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def terminal(self, name, pid=4242, app='claude-code'):
        (self.root / 'sessions' / f'{pid}.json').write_text(
            json.dumps({'pid': pid, 'sessionId': SID, 'cwd': self.tmp.name}), encoding='utf-8')
        return {'state': 'live', 'status': {'app': app}, 'title': '',
                'foreground': {'name': name, 'pid': pid, 'cwd': self.tmp.name}}

    def test_shortcut_is_the_linux_key(self):
        self.assertEqual(resolve.SHORTCUT, 'Ctrl+Shift+Y')

    def test_native_npm_and_versioned_claude_resolve(self):
        for name in ('claude', 'node', '2.1.337', '/home/u/.local/share/claude/versions/2.1.337'):
            plan = resolve.resolve(self.terminal(name), claude_home=self.root)
            self.assertEqual(plan['argv'], ['claude', '--resume', SID, '--fork-session'], name)

    def test_other_programs_and_apps_are_refused(self):
        with self.assertRaises(ValueError):
            resolve.resolve(self.terminal('bash'), claude_home=self.root)
        with self.assertRaises(ValueError):
            resolve.resolve(self.terminal('node', app='hermes'), claude_home=self.root)


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux /proc')
class LinuxAntigravityTitles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / 'presence').mkdir()
        with sqlite3.connect(self.dir / 'conversation_summaries.db') as db:
            db.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT)')
            db.execute('INSERT INTO conversation_summaries VALUES (?, ?)', (CONVERSATION, 'Plan the port'))

    def tearDown(self):
        self.tmp.cleanup()

    def test_title_comes_from_the_lock_this_process_holds(self):
        with open(self.dir / 'presence' / f'{CONVERSATION}.lock', 'w'):
            self.assertEqual(titles.titles([str(os.getpid())], self.dir), {str(os.getpid()): 'Plan the port'})

    def test_no_lock_no_title_and_unknown_pids_are_skipped(self):
        (self.dir / 'presence' / f'{CONVERSATION}.lock').touch()
        self.assertEqual(titles.titles([str(os.getpid()), '999999999'], self.dir), {})

    def test_two_locks_are_ambiguous(self):
        other = '11111111-2222-4333-8444-555555555555'
        with open(self.dir / 'presence' / f'{CONVERSATION}.lock', 'w'), open(self.dir / 'presence' / f'{other}.lock', 'w'):
            self.assertEqual(titles.titles([str(os.getpid())], self.dir), {})


if __name__ == '__main__':
    unittest.main()
