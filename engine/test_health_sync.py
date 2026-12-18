"""Synthetic source clocks; no media or real waiting."""
import unittest
from unittest.mock import patch
from health import Health

class HealthSyncTest(unittest.TestCase):
    def setUp(self):
        self.clock=patch('health.time.monotonic', return_value=100)
        self.now=self.clock.start()
        self.addCleanup(self.clock.stop)
        self.h=Health(2)
    def frame(self,i,t):
        self.h.line(f'showinfo@rw{i} pts_time:{t}')
    def test_reset_requires_new_baselines(self):
        self.frame(0,10); self.frame(1,40)
        self.frame(0,11); self.frame(1,41.1)
        self.assertEqual(self.h.snapshot()[1]['ms'],100)
        self.h.reset(1)
        self.assertEqual([r['ms'] for r in self.h.snapshot()],[None,None])
        self.assertFalse(self.h.snapshot()[0]['waiting'])
        self.frame(1,0)
        self.assertIsNone(self.h.snapshot()[1]['ms'])
        self.frame(0,12)
        self.assertEqual(self.h.snapshot()[1]['ms'],0)
    def test_stale_and_return(self):
        self.frame(0,10); self.frame(1,20)
        self.now.return_value=103
        self.frame(0,13)
        rows=self.h.snapshot()
        self.assertTrue(rows[1]['stale'])
        self.assertEqual([r['ms'] for r in rows],[None,None])
        self.frame(1,23)
        self.assertIsNone(self.h.snapshot()[1]["ms"])
        self.frame(0,13.1)
        self.assertEqual(self.h.snapshot()[1]['ms'],0)
    def test_backwards_clock_and_empty(self):
        self.assertTrue(self.h.snapshot()[0]['waiting'])
        self.frame(0,10); self.frame(1,20)
        self.frame(1,0)
        self.assertIsNone(self.h.snapshot()[0]['ms'])
        self.frame(0,11)
        self.assertEqual(self.h.snapshot()[1]['ms'],0)

if __name__=='__main__':unittest.main()
