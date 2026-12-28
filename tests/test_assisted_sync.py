import pathlib
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from engine import calibration


def series(frame=8, direction='rise', peak=80, size=20):
    before, after = ((10, 10 + peak) if direction == 'rise' else (10 + peak, 10))
    return [before] * frame + [after] * (size - frame)


class AssistedSyncTests(unittest.TestCase):
    def test_legacy_transition(self):
        self.assertEqual(calibration.transition(series(8)), 8)
        with self.assertRaisesRegex(ValueError, 'Sem transição clara'):
            calibration.transition([10] * 20)
        with self.assertRaisesRegex(ValueError, 'Várias transições'):
            calibration.transition(series(5) + [10] * 8 + series(17))

    def test_detect_directions_and_auto(self):
        self.assertEqual(calibration.detect_transition(series(8), 'rise')['frame'], 8)
        falling = calibration.detect_transition(series(8, 'fall'), 'fall')
        self.assertEqual((falling['frame'], falling['polarity']), (8, 'fall'))
        self.assertEqual(calibration.detect_transition(series(8))['polarity'], 'rise')
        self.assertEqual(calibration.detect_transition(series(8, 'fall'))['polarity'], 'fall')

    def test_assist_two_and_four_camera_offsets(self):
        report = calibration.assist([series(8), series(10)], 20)
        self.assertTrue(report['ok'])
        self.assertEqual(report['offsets'], [0, 2])
        self.assertEqual(report['offsets_ms'], [0, 100.0])
        self.assertEqual(report['confidence'], 'high')
        report = calibration.assist([series(12, 'fall', 40), series(8, 'fall', 35),
                                     series(10, 'fall', 32), series(9, 'fall', 31)], 30)
        self.assertTrue(report['ok'])
        self.assertEqual(report['offsets'], [0, -4, -2, -3])
        self.assertEqual(report['offsets_ms'], [0, -133.3, -66.7, -100.0])
        self.assertEqual(report['polarity'], 'fall')
        self.assertEqual(report['confidence'], 'medium')

    def test_per_camera_failure_keeps_other_results(self):
        report = calibration.assist([series(), [10] * 20, series(9)], 30)
        self.assertFalse(report['ok'])
        self.assertEqual(report['cameras'][1]['camera'], 'B')
        self.assertFalse(report['cameras'][1]['ok'])
        self.assertTrue(report['cameras'][0]['ok'])
        self.assertTrue(report['cameras'][2]['ok'])
        report = calibration.assist([series(), series(9), [10] * 20], 30)
        self.assertEqual(report['cameras'][2]['camera'], 'C')
        self.assertTrue(report['cameras'][0]['ok'] and report['cameras'][1]['ok'])

    def test_mixed_polarity_and_large_spread(self):
        mixed = calibration.assist([series(8), series(9, 'fall')], 30)
        self.assertFalse(mixed['ok'])
        self.assertIn('única transição de luz igual', mixed['message'])
        spread = calibration.assist([series(4, size=32), series(20, size=32)], 20)
        self.assertFalse(spread['ok'])
        self.assertEqual(spread['offsets'], [0, 16])
        self.assertEqual(spread['offsets_ms'], [0, 800.0])
        self.assertEqual(spread['max_spread_ms'], 800.0)

    def test_measure_uses_assisted_diagnosis(self):
        with patch.object(calibration, 'diagnose', return_value={'ok': True, 'offsets': [0, -2]}):
            self.assertEqual(calibration.measure(object()), [0, -2])
        with patch.object(calibration, 'diagnose', return_value={'ok': False, 'message': 'Falha na câmera B.'}):
            with self.assertRaisesRegex(ValueError, 'câmera B'):
                calibration.measure(object())

    def test_ambiguous_auto_rejected_everywhere(self):
        values = [10] * 8 + [90] * 8 + [10] * 8 + [90] * 8
        with self.assertRaisesRegex(ValueError, 'Várias transições'):
            calibration.detect_transition(values)
        report = calibration.assist([values, values], 30)
        self.assertFalse(report['ok'])
        self.assertIn('Várias transições', report['cameras'][0]['error'])
        with patch.object(calibration, '_read_levels', return_value=([values, values], 30, [None, None])):
            with self.assertRaisesRegex(ValueError, 'câmera'):
                calibration.measure(object())

    def test_invalid_fps_and_none_camera_are_isolated(self):
        for fps in (float('inf'), float('nan'), 0, True):
            with self.subTest(fps=fps), self.assertRaises(ValueError):
                calibration.assist([series(), series()], fps)
        report = calibration.assist([series(), None, series(9)], 30)
        self.assertFalse(report['ok'])
        self.assertTrue(report['cameras'][0]['ok'])
        self.assertFalse(report['cameras'][1]['ok'])
        self.assertTrue(report['cameras'][2]['ok'])

    def test_diagnose_isolates_ffmpeg_camera_failures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'capture'
            files = [pathlib.Path(str(path) + suffix) for suffix in ('.mkv', '2.mkv')]
            buffer = SimpleNamespace(current='active', window=lambda *args: ({'cameras': 3, 'fps': 20}, None, None, files))
            for failure in (subprocess.CalledProcessError(1, 'ffmpeg'), subprocess.TimeoutExpired('ffmpeg', 6)):
                calls = []
                def fake_ffmpeg(command, timeout):
                    source = command[command.index('-i') + 1]
                    name = pathlib.Path(source).name
                    camera = 'B' if name.startswith('B') else ('C' if name.startswith('C') else 'A')
                    calls.append(camera)
                    if camera == 'B':
                        raise failure
                    level = 90 if name.endswith('2.mkv') else 10
                    return bytes([level]) * (64 * 20)
                with patch.object(calibration.subprocess, 'check_output', side_effect=fake_ffmpeg):
                    report = calibration.diagnose(buffer)
                self.assertEqual(calls, ['A', 'A', 'B', 'C', 'C'])
                self.assertFalse(report['ok'])
                self.assertTrue(report['cameras'][0]['ok'])
                self.assertFalse(report['cameras'][1]['ok'])
                self.assertTrue(report['cameras'][2]['ok'])
                self.assertEqual(report['cameras'][1]['camera'], 'B')


if __name__ == '__main__':
    unittest.main()
