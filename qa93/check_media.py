"""Offline source-identity test. No timings from this test are performance data."""
import json
from pathlib import Path
import subprocess as sp
import tempfile
from types import SimpleNamespace
from run import PIN, runner, trial
from verify import ORDERS, TAG, normalize_all, qa92


def check_media(root):
    script = runner()
    compile(script, 'mac.py', 'exec')
    assert 'url:file' in trial()
    # Exercise the same generator and decoder used in the native test.
    helpers = script[script.index('def ff('):script.index('import ctypes')]
    helpers = helpers.replace("'-fps_mode','passthrough'", "'-vsync','0'")  # FFmpeg 4
    scope = dict(sp=sp)
    exec(helpers, scope)
    ff, decode = scope['ff'], scope['decode']
    source = script[script.index("    bars='"):script.index("    ff('-i',a,")]
    source += script[script.index('    y = c.DATA/'):script.index('    assert decode(x)')]
    x = root/'X.mp4'
    scope.update(a=x, c=SimpleNamespace(DATA=root))
    exec('if True:\n' + source, scope)
    for name, tag in TAG.items():
        assert decode(root/name) == list(range(tag+1, tag+181))
    print('H.264 1920x1080 60 fps, X 1..180 and Y 257..436 decoded')
    streams = []
    for first, second in ORDERS:
        ts = root/'sample.ts'
        ff('-y', '-threads','2','-i',root/first,'-threads','2','-i',root/second,
           '-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0',
           '-c:v','libx264','-preset','ultrafast','-threads','2','-bf','0','-g','30',ts)
        ids = decode(ts)
        assert len(ids) == 360
        for n, name in enumerate((first, second)):
            assert ids[180*n:180*(n+1)] == list(range(TAG[name]+1, TAG[name]+181))
        streams.append(ids)
        print(first, second, 'MPEG-TS 360/360 in order')
    # Unit test only. Keep historical QA92 timestamps and repeats in memory.
    # Never save the constructed fixtures as native observations.
    old = json.loads(sp.check_output(['git','show',PIN+':qa92/normal.json']))
    for t, names, ids in zip(old['trials'], ORDERS, streams):
        for cue, name in zip(t['cues'], names):
            cue['file'] = name
        parts = list(qa92['split'](t))
        t['ids'] = [ids[i*180+n-1] if n else 0
                    for i, part in enumerate(parts) for n in part['ids']]
    checked = normalize_all(old)
    for t in checked['trials']:
        qa92['check'](t)
        qa92['controls'](t)
        for row in qa92['split'](t):
            qa92['qa91']['controls'](row, 'standard')
    print('QA92 timing fixtures only, 56 cue + 12 pair + 16 identity controls rejected')
    print('No AVPlayer, live UDP or performance measurement here')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('do not use -O')
    with tempfile.TemporaryDirectory() as tmp:
        check_media(Path(tmp))
