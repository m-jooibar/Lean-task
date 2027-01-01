import importlib.util
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('task',Path(__file__).resolve().parents[1]/'dashboard/task.py')
task=importlib.util.module_from_spec(spec);spec.loader.exec_module(task)
class OptOut(unittest.TestCase):
    def test_precedence(self):
        self.assertEqual(task.parse_plan(['set goal','set 6.3 astra low','SKIP LEAN-TASK']),
                         {'routes':[], 'actions':['skip lean-task']})
