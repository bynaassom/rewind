"""Exercise optional AAC failures using the QA84 signal generator and analyzer."""
import json
import os
import subprocess as sp
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from signals import fixture, measure, run


def check(files, mode, previous=None):
    original_probe, original_run = sp.check_output, sp.run
    injected, filters = [], []

    def probe(cmd, *args, **kwargs):
        if any(':packet=codec_type,pts_time,duration_time' in arg for arg in cmd):
            if mode in ('error', 'invalid', 'io'):
                injected.append(mode)
                if mode == 'invalid':
                    return b'{'
                if mode == 'io':
                    raise OSError('optional probe unavailable')
                raise sp.CalledProcessError(1, 'ffprobe')
        return original_probe(cmd, *args, **kwargs)

    def execute(cmd, *args, **kwargs):
        if mode == 'rebuild' and '-filter_complex' in cmd and str(cmd[-1]).endswith('late.wav'):
            injected.append(mode)
            raise sp.CalledProcessError(1, 'ffmpeg')
        if '-af' in cmd:
            filters.append(cmd[cmd.index('-af') + 1])
        return original_run(cmd, *args, **kwargs)

    with patch.object(sp, 'check_output', probe), patch.object(sp, 'run', execute):
        result = console.capture(files, 30, network_audio=True, previous=previous)
    assert injected == ([] if mode == 'normal' else [mode]), injected
    assert len(filters) == 1
    if mode == 'normal':
        assert 'min_hard_comp' not in filters[0]
    return measure(result, len(files))


with TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.environ['REWIND_HOME'] = tmp
    sys.path.insert(0, str(Path.cwd() / 'engine'))
    import console

    failures = []
    for camera in ('C', 'B'):
        files = fixture(root, camera, 880)
        (files[0].parent / 'fight.json').write_text(json.dumps({'breaks': {}, 'gaps': []}))
        for start in ([0, 5] if camera == 'C' else [0]):
            expected = [(i-start)*1000 for i in range(start, 15)
                        if camera != 'B' or i not in range(5, 8)]
            for mode in ('normal', 'error', 'rebuild', 'invalid', 'io'):
                flashes, tones, digest = check(files[start:], mode, files[start-1] if start else None)
                assert flashes == list(range(0, (15-start)*30, 30)) and len(tones) == len(expected)
                offsets = [a-b for a, b in zip(tones, expected)]
                peak = max(map(abs, offsets))
                print(camera, 'margin', bool(start), mode, digest, 'peak_ms', peak, offsets, flush=True)
                if peak > (1 if mode == 'normal' else 3):
                    failures.append((camera, start, mode))

    folder = root / 'continuous'
    folder.mkdir()
    (folder / 'fight.json').write_text('{"breaks":{},"gaps":[]}')
    run('-f','lavfi','-i','color=black:s=96x64:r=30','-f','lavfi','-i','sine=frequency=880:sample_rate=48000',
        '-t','6','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-f','segment','-segment_time','1',folder/'%08d.ts')
    files = sorted(folder.glob('*.ts'))
    assert len(files) == 6
    for previous in (None, files[0]):
        normal = check(files[1:], 'normal', previous)
        error = check(files[1:], 'error', previous)
        print('continuous', 'margin', bool(previous), normal, error)
        assert normal == error

    with patch.object(console, 'audio_anchors', side_effect=sp.CalledProcessError(1, 'ffprobe')):
        try:
            console.capture(files, 30, network_audio=True)
        except sp.CalledProcessError:
            print('mandatory probe error propagated')
        else:
            raise AssertionError('mandatory failure swallowed')
    assert not failures, failures
