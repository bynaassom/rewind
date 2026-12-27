"""Recompute cue timing and check every marker in a four-play ABBA trial."""
import itertools
import json
import math
import sys
from pathlib import Path


def measure(trial, speed, loaded):
    if loaded:
        start, end = trial['recorded_seconds']
        assert start >= 3 and end-start >= 3/speed
        health = trial['health']
        assert len(health) == 4
        assert not any(h['waiting'] or h['stale'] or h['gaps'] for h in health)
    else:
        assert 'health' not in trial and 'recorded_seconds' not in trial
    ids, times = trial['ids'], trial['arrival_ms']
    assert len(ids) == len(times) and all(map(math.isfinite, times))
    assert all(a <= b for a,b in zip(times,times[1:]))
    runs = [(k,len(list(g))) for k,g in itertools.groupby(ids)]
    assert [k for k,_ in runs] == [0,*range(1,181),0], 'marker loss or disorder'
    assert runs[0][1] >= 3 and min(runs[-1][1],runs[-2][1]) >= 12, 'black/hold'
    assert all(n == 1/speed for _,n in runs[2:-2]), 'cadence'
    prepared, written, play = (trial['stages_ms'][k] for k in ('prepared','written','play'))
    a,b = ids.index(2),ids.index(180)
    opening, motion = times[ids.index(1)], times[a]
    assert 0 < prepared <= written <= play <= motion and prepared <= opening
    sender = trial['sender']
    assert all(type(sender[k]) is int and sender[k] >= 0 for k in
               ('startup','late','full','expired','replaced','peak'))
    return dict(prepared=prepared, written=written, play=play, opening=opening, motion=motion,
                prepare_to_write=round(written-prepared,3), write_to_motion=round(motion-written,3),
                gap=round(max(y-x for x,y in zip(times[a:b],times[a+1:b+1])),3),
                hold=runs[-2][1], black=runs[-1][1])


def controls(trial, speed):
    ids = trial['ids']
    edits = []
    for pos, value in [(ids.index(89),88),(ids.index(111),0),(-1,180)]:
        changed = ids.copy()
        changed[pos] = value
        edits.append(dict(trial,ids=changed))
    edits.append(dict(trial,stages_ms=dict(trial['stages_ms'],written=0)))
    edits.append(dict(trial,arrival_ms=trial['arrival_ms'][::-1]))
    edits.append(dict(trial,health=[]))
    for edit in edits:
        try:
            measure(edit,speed,True)
        except AssertionError:
            continue
        raise AssertionError('missed a corrupt trial')


def verify(row):
    assert row['base'] == 'fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
    speed = row['speed']
    assert speed in (.5,1) and row['capture_ids_checked'] == 720
    assert len(row['trials']) == 4
    results = []
    for i, trial in enumerate(row['trials']):
        loaded = i in (1,2)
        result = measure(trial,speed,loaded)
        print(speed, 'recording' if loaded else 'idle', result, trial['sender'])
        results.append(result)
        if loaded:
            controls(trial,speed)
    for loaded, idle in [(1,0),(2,3)]:
        print('recording minus idle (ms)', {k:round(results[loaded][k]-results[idle][k],3)
              for k in ('prepared','prepare_to_write','write_to_motion','motion')})
    print('4 x 180 markers OK, 12 negative controls OK')


if __name__ == '__main__':
    if not __debug__ or not sys.argv[1:]:
        raise SystemExit('supply JSON paths and run without -O')
    for path in sys.argv[1:]:
        verify(json.loads(Path(path).read_text()))
