import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
from provider_ui import COMMAND_GROUPS,COMMANDS,COMMAND_PANEL,EXTRA_JS
class GroupTests(unittest.TestCase):
    def test_groups(self):
        self.assertEqual(len(COMMAND_GROUPS),6)
        self.assertEqual(len({c for c,_ in COMMANDS}),len(COMMANDS))
        self.assertEqual(COMMAND_PANEL.count('class="command-group"'),6)
        for cmd,_ in COMMANDS:self.assertIn('data-command="'+cmd+'"',COMMAND_PANEL)
        self.assertIn("group.hidden=",EXTRA_JS)
