import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
import dashboard
from lean_task_version import VERSION
from picker_ui import PICKER_HTML
class DashboardViewTests(unittest.TestCase):
    def test_brand_uses_release_version(self):
        self.assertIn('class="brand-version">v'+VERSION+'</span>',dashboard.HTML)
        self.assertIn('LEAN TASK · v'+VERSION,PICKER_HTML)
        self.assertNotIn('__LEAN_VERSION__',dashboard.HTML+PICKER_HTML)
    def test_command_table_and_guide(self):
        html=dashboard.HTML
        for fragment in ('class="command-table"','id="command-search"','class="copy-command"',
                         'activateView(location.hash.slice(1))'):
            self.assertIn(fragment,html)
        self.assertNotIn('id="mechanism-tab"',html)
        self.assertNotIn('id="mechanism-panel"',html)
    def test_initial_view_is_commands(self):
        self.assertIn('id="commands-tab" aria-controls="commands-panel" aria-pressed="true"',dashboard.HTML)
