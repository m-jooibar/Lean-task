"""Run with python3 -m unittest discover -s tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TASK = Path(__file__).resolve().parents[1] / 'dashboard' / 'task.py'
SPLIT = ('set 6.3 astra low 10%', 'set 6.3 astra medum 5%', 'set 6 luna medium 85%')


class Commands(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = root.name

    def cli(self, *args, valid=True):
        result = subprocess.run([sys.executable, str(TASK), *args], cwd=self.root,
                                env=dict(os.environ, HOME=self.root, USERPROFILE=self.root),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if valid else 2, result.stderr)
        return result.stdout.strip()

    def test_first_and_actions(self):
        plan = json.loads(self.cli('plan', 'set 6.3 astra', 'set 6 luna medium', 'set goal', 'code review'))
        self.assertEqual(plan['routes'], [dict(model='gpt-6.3-astra', effort='low', target_percent=100)])
        self.assertEqual(plan['actions'], ['set goal', 'code review'])
        self.assertFalse((Path(self.root) / '.lean-task').exists())

    def test_invalid(self):
        for commands in [SPLIT[:2], (*SPLIT, 'set 6 luna medium'), ('set 6 luna low 101%',),
                         ('set 6 luna medium 0%',), ('set 6 sol medium',), ('set goal extra',)]:
            self.cli('plan', *commands, valid=False)

    def test_scope_and_revision(self):
        first, second = [self.cli('new', name).split()[0] for name in ['a', 'b']]
        self.assertEqual(self.cli('set', first, '1', *SPLIT, 'set goal'), 'revision 2')
        self.cli('set', first, '1', 'set 6 luna low', valid=False)
        self.cli('set', first, '2', SPLIT[0], valid=False)
        self.cli('save', first, '2', 'active', 'a', 'test', 'continue')
        record = json.loads(self.cli('read', first))
        self.assertEqual(record['rev'], 3)
        self.assertNotIn('actions', record)
        self.assertEqual([(r['effort'], r['target_percent']) for r in record['routing_targets']],
                         [('low', 10), ('medium', 5), ('medium', 85)])
        self.assertNotIn('routing_targets', json.loads(self.cli('read', second)))
