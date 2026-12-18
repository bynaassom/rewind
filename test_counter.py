"""Check native progress against the standalone reference after a Mac build."""
import sys
import tempfile
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path("REWIND.app/Contents/Resources/engine").resolve()))
import fightbuffer as fb

native = fb._counter
assert native is not None
with tempfile.TemporaryDirectory() as tmp:
    b = fb.Buffer(tmp)
    folder = b.begin(1, 1, 30).parent
    key = b.current
    r = b.runs[key]
    r.update(cameras=4)
    def check(start, expected):
        for mode in (None, native):
            fb._counter = mode
            r['seconds'] = start
            assert b.length(key) == expected
    for i in range(10):
        for p in ('','B','C','D'):
            if p == 'B' and 4 <= i < 8:
                continue
            (folder/f'{p}{i:08}.ts').touch()
    check(0, 3)
    r['lost'] = [1]
    check(3, 9)
    r['lost'] = [0,1,2,3]
    check(3, 3)
    r.update(lost=[], breaks={'1':[[3,8]]})
    check(3, 9)
    r.update(breaks={}, gaps=[[3,8]])
    check(3, 9)
    print("PASS native counter, stalled camera, partial and complete loss, reconnect and legacy gaps")

assert fb._restart is not None
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder/'D00000012.ts').touch()
    for mode in (fb._restart, None):
        fb._restart = mode
        assert fb.restart_index(folder, 5) == 14
        assert fb.restart_index(folder, 20) == 22
    print("PASS native and fallback restart index")
