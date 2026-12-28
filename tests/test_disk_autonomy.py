import tempfile
import unittest
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch

from engine.diagnostics import disk_autonomy
from engine.fightbuffer import Buffer


class DiskAutonomyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_idle_has_no_invented_rate(self):
        result = disk_autonomy(self.root, {}, None, {}, free_bytes=20_000_000_000)
        self.assertIsNone(result['write_bps'])
        self.assertIsNone(result['autonomy_minutes'])
        self.assertEqual(result['level'], 'ok')

    def test_active_recent_rate_and_autonomy(self):
        key = 'a' * 32
        folder = self.root / key
        folder.mkdir()
        for i in range(1, 4):
            (folder / f'{i:08}.ts').write_bytes(b'x' * 600)
        result = disk_autonomy(self.root, {key: {'expires': None}}, key,
                               {key: 3}, free_bytes=10_000_000_000)
        self.assertEqual(result['write_bps'], 600)
        self.assertEqual(result['autonomy_minutes'], round((10_000_000_000 - 2*1024**3) / 600 / 60, 1))

    def test_alert_thresholds(self):
        self.assertEqual(disk_autonomy(self.root, {}, None, {}, free_bytes=9_000_000_000)['level'], 'warn')
        self.assertEqual(disk_autonomy(self.root, {}, None, {}, free_bytes=2_999_999_999)['level'], 'critical')
        key = 'b' * 32
        folder = self.root / key
        folder.mkdir()
        (folder / '00000001.ts').write_bytes(b'x' * 10_000_000)
        result = disk_autonomy(self.root, {key: {}}, key, {key: 2}, free_bytes=3_000_000_000)
        self.assertEqual(result['level'], 'critical')
        self.assertLess(result['autonomy_minutes'], 10)

    def test_rounding_does_not_change_alert_boundaries(self):
        key = '9' * 32
        folder = self.root / key
        folder.mkdir()
        (folder / '00000001.ts').write_bytes(b'x' * 100)
        free = 20_000_000_000
        for target, expected in ((9.96, 'critical'), (29.96, 'warn')):
            result = disk_autonomy(self.root, {key: {}}, key, {key: 2},
                                   free_bytes=free, reserve_bytes=free - int(target * 100 * 60))
            self.assertEqual(result['autonomy_minutes'], round(target, 1))
            self.assertEqual(result['level'], expected)

    def test_recent_window_caps_at_30_and_sums_cameras(self):
        key = '8' * 32
        folder = self.root / key
        folder.mkdir()
        for i in range(1, 36):
            camera_bytes = 2500 if i <= 5 else 100
            (folder / f'{i:08}.ts').write_bytes(b'a' * camera_bytes)
            (folder / f'B{i:08}.ts').write_bytes(b'b' * (camera_bytes * 2))
        result = disk_autonomy(self.root, {key: {}}, key, {key: 36},
                               free_bytes=20_000_000_000)
        self.assertEqual(result['write_bps'], 300)
        self.assertEqual(result['active_bytes'], 5 * 7500 + 30 * 300)

    def test_reclaimable_and_symlinks(self):
        active, old, linked = 'c' * 32, 'd' * 32, 'e' * 32
        (self.root / active).mkdir()
        old_folder = self.root / old
        old_folder.mkdir()
        (old_folder / 'data').write_bytes(b'12345')
        outside = self.root / 'outside'
        outside.write_bytes(b'x' * 100)
        (old_folder / 'link').symlink_to(outside)
        (self.root / linked).symlink_to(outside)
        result = disk_autonomy(self.root, {active: {}, old: {'expires': None}, linked: {}}, active,
                               {active: 0}, free_bytes=20_000_000_000)
        self.assertEqual(result['reclaimable_bytes'], 5)
        self.assertEqual(result['reclaimable_runs'], 2)
        self.assertEqual(result['active_bytes'], 0)
        self.assertEqual(result['buffer_bytes'], 5)

    def test_zero_seconds_and_empty_folder(self):
        key = 'f' * 32
        (self.root / key).mkdir()
        result = disk_autonomy(self.root, {key: {}}, key, {key: 0}, free_bytes=20_000_000_000)
        self.assertIsNone(result['write_bps'])
        self.assertIsNone(result['autonomy_minutes'])

    def test_top_level_fightbuffer_import_with_engine_on_path(self):
        engine_dir = Path(__file__).resolve().parents[1] / 'engine'
        result = subprocess.run(
            [sys.executable, '-c',
             f"import sys; sys.path.insert(0, {str(engine_dir)!r}); import fightbuffer; "
             "assert callable(fightbuffer.Buffer)"] ,
            capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_describe_preserves_legacy_fields_and_adds_disk(self):
        buffer = Buffer(self.root)
        buffer.current = None
        with patch('engine.fightbuffer.shutil.disk_usage') as usage:
            usage.return_value.free = 20_000_000_000
            description = buffer.describe()
        self.assertTrue({'current', 'warning', 'free', 'runs', 'disk'} <= description.keys())
        self.assertEqual(description['disk']['level'], 'ok')


if __name__ == '__main__':
    unittest.main()
