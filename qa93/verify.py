"""Check source identity before passing the two decoded cues to the QA92 verifier."""
import json
from pathlib import Path
import subprocess
import sys

PIN = '6e11016b7b0428cc053194d0045eedbe21ef6f9a'
source = subprocess.check_output(['git', 'show', PIN + ':qa92/verify.py'], text=True)
qa92 = {'__name__': 'qa92'}
exec(compile(source, 'qa92/verify.py', 'exec'), qa92)
ORDERS = [('X.mp4', 'Y.mp4'), ('Y.mp4', 'X.mp4')]
TAG = {'X.mp4': 0, 'Y.mp4': 256}


def normalize(trial, order):
    assert tuple(c['file'] for c in trial['cues']) == order
    # Time-based split also checks for black at the boundary.
    parts = list(qa92['split'](trial))
    ids = []
    for part, name in zip(parts, order):
        tag = TAG[name]
        assert any(part['ids'])
        assert all(n == 0 or tag < n <= tag + 180 for n in part['ids']), 'wrong clip'
        ids.extend(n - tag if n else 0 for n in part['ids'])
    return dict(trial, ids=ids)


def controls(trial, order):
    raw = trial['ids']
    edits = [dict(trial, cues=trial['cues'][::-1]),
             dict(trial, ids=[n ^ 256 if n else 0 for n in raw])]
    for name in order:
        for frame in (1, 89, 180):
            bad = raw.copy()
            bad[raw.index(TAG[name] + frame)] ^= 256
            edits.append(dict(trial, ids=bad))
    for edit in edits:
        try:
            normalize(edit, order)
        except AssertionError:
            continue
        raise AssertionError('wrong source accepted')


def normalize_all(data):
    assert len(data['trials']) == 2
    trials = []
    for trial, order in zip(data['trials'], ORDERS):
        trials.append(normalize(trial, order))
        controls(trial, order)
    return dict(data, trials=trials)


def verify(data):
    checked = normalize_all(data)
    qa92['verify'](checked)
    print('X/Y and Y/X confirmed by markers, 16 identity controls OK')
    results = {}
    for pair in checked['trials']:
        for position, (row, _, k) in enumerate(qa92['check'](pair)):
            results[row['file'], position] = k
    for name in TAG:
        a, b = results[name, 0], results[name, 1]
        print(name, 'first minus second across processes (ms)',
              {key:round(a[key]-b[key], 3) for key in ('ready', 'firstCopy', 'written', 'opening', 'motion')})


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit('python3 -B qa93/verify.py NATIVE_JSON')
    verify(json.loads(Path(sys.argv[1]).read_text()))
