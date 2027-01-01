import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'dashboard'))
import update_notice as notice
class NoticeTests(unittest.TestCase):
    def test_background_check_notice_and_optout(self):
        with tempfile.TemporaryDirectory() as d, patch.object(notice,'DB',Path(d)/'notice.db'), \
             patch.object(notice,'launch') as launch, \
             patch.object(notice.updater,'installed_version',return_value='3.21'), \
             patch.object(notice.updater,'effective_source',return_value=notice.updater.DEFAULT_SOURCE), \
             patch.object(notice,'remote_version',return_value='3.22'):
            self.assertIsNone(notice.poll())
            launch.assert_called_once()
            notice.worker()
            self.assertEqual(notice.poll(),'3.22')
            self.assertIsNone(notice.poll())
            launch.assert_called_once()
            notice.setting(False)
            self.assertIsNone(notice.poll())
            notice.setting(True)
            self.assertIsNone(notice.poll())
    def test_offline_retries_without_notice(self):
        with tempfile.TemporaryDirectory() as d, patch.object(notice,'DB',Path(d)/'notice.db'), \
             patch.object(notice,'launch') as launch, \
             patch.object(notice,'remote_version',side_effect=OSError('offline')):
            self.assertIsNone(notice.poll())
            notice.worker()
            self.assertIsNone(notice.poll())
            launch.assert_called_once()
