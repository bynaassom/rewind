"""Synthetic recorder lifecycle, without importing the console."""
import ast
import time
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

class RecoveryTest(unittest.TestCase):
    def test_grace_deadline_and_other_sources(self):
        tree=ast.parse(Path(__file__).with_name('console.py').read_text())
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Recorders')
        scope={'time':time}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),'recorders','exec'),scope)
        recorders=scope['Recorders']()
        a,b=Mock(),Mock()
        a.poll.return_value=b.poll.return_value=None
        recorders.children=[a,b]
        with patch.object(time,'monotonic',return_value=100) as clock:
            recorders.expire([0,1])
            a.kill.assert_not_called(); b.kill.assert_not_called()
            a.terminate.assert_called_once(); b.terminate.assert_called_once()
            a.poll.return_value=0
            clock.return_value=102
            recorders.expire([])
            a.kill.assert_not_called(); b.kill.assert_called_once()
            self.assertNotIn(0,recorders.terminating)
            fresh=Mock()
            fresh.poll.return_value=None
            recorders.children[1]=fresh
            recorders.expire([])
            fresh.terminate.assert_not_called()
            fresh.kill.assert_not_called()
        a.wait.assert_not_called(); b.wait.assert_not_called()

if __name__=='__main__':unittest.main()
