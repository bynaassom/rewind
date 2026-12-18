"""Regressão portátil sem servidor ou mídia real; exige binário Rust compilado."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
BIN = ROOT / 'replay-core/target/debug/rwnd'


class ReferenceTests(unittest.TestCase):
    def test_recovery_without_reference_and_invalid_calibration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / 'fight.json'
            (root / 'B.mp4').write_bytes(b'synthetic')
            data = dict(schema=1, fight=None, round=1, fps=60,
                        start_frame=1000, end_frame_exclusive=1300,
                        reference='A', angles=[dict(camera='B', file='B.mp4', delta_frames=3)])
            cases = [('--resolve', '0'), ('--resolve-source', '1000'),
                     ('--sync-window', 'B'), ('--sync-cut', 'B', '0', '10'),
                     ('--source-cut', 'B', '1000', '1010')]
            for delta in (3, 300, -300, -(2**31)):
                data['angles'][0]['delta_frames'] = delta
                manifest.write_text(json.dumps(data))
                for mode, *args in cases:
                    result = subprocess.run([str(BIN), mode, str(manifest), *args], capture_output=True, text=True)
                    if delta != 3:
                        self.assertEqual(result.returncode, 1, result.stdout)
                        self.assertIn('calibração inválida', result.stderr)
                        continue
                    self.assertEqual(result.returncode, 0, result.stderr)
                    response = json.loads(result.stdout)
                    self.assertEqual(response['reference'], 'A')
                    self.assertEqual(response['angles'][0]['camera'], 'B')
                    if mode.startswith('--resolve'):
                        self.assertEqual(response['angles'][0]['frame'], 3)
                        self.assertEqual(response['angles'][0]['status'], 'ok')
                    else:
                        self.assertEqual(response['angles'][0]['start_frame'], 3)
                        self.assertEqual(response['end_frame_exclusive'], 297 if mode == '--sync-window' else 10)



if __name__ == '__main__':
    unittest.main()
