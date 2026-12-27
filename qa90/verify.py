"""Verify the ABBA trial and distinguish observed readiness from first copy."""
import json
import math
import subprocess
from pathlib import Path

PIN = '83f182d1c6e0c82f98be78cb1da4059aa2a2f69d'
qa88 = {'__name__':'qa88'}
source = subprocess.check_output(['git','show',PIN+':qa88/verify.py'],text=True)
exec(compile(source,'qa88/verify.py','exec'),qa88)


def check(t, mode):
    assert t['mode']==mode
    result = qa88['measure'](t,1,True)
    stats = t['sender']
    for k in ('warmup','startupDelta'):
        assert type(stats[k]) is int and stats[k]>=0
    assert stats['startup'] == stats['warmup'] + stats['startupDelta']
    assert stats['startupDelta']==0
    times = t['stages_ms']
    assert all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in times.values())
    bound,ready,copy = (times[k] for k in ('bound','ready','firstCopy'))
    lower = times['lastUnknown']
    assert 0 < bound <= ready and 0 <= lower < ready and copy > 0
    assert lower == 0 or lower >= bound
    # Polling and sampling run independently. Keep differences signed.
    assert bound <= result['play'] and ready <= result['motion']
    assert copy <= result['prepared']
    assert result['written'] <= result['opening'] <= result['motion']
    return dict(bound=bound, lastUnknown=lower, ready=ready, firstCopy=copy,
                window=round(ready-lower,3),
                bind_to_ready=round(ready-bound,3), ready_to_copy=round(copy-ready,3),
                copy_to_write=round(result['written']-copy,3), **result)


def verify(row):
    assert row['base']=='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
    assert row['speed']==1 and row['capture_ids_checked']==720 and len(row['trials'])==4
    results = []
    for trial, mode in zip(row['trials'],('standard','early','early','standard')):
        result = check(trial,mode)
        print(mode, result, trial['sender'])
        results.append(result)
        qa88['controls'](trial,1)
        s = trial['sender']
        times = trial['stages_ms']
        for edited in (
            dict(trial,mode='other'),
            dict(trial,stages_ms=dict(times,bound=-1)),
            dict(trial,stages_ms=dict(times,ready=0)),
            dict(trial,stages_ms=dict(times,lastUnknown=times['ready'])),
            dict(trial,stages_ms=dict(times,ready=float('nan'))),
            dict(trial,stages_ms=dict(times,firstCopy=times['prepared']+1)),
            dict(trial,sender=dict(s,startup=s['startup']+1)),
            dict(trial,sender=dict(s,startup=s['startup']+1,startupDelta=1)),
        ):
            try:
                check(edited,mode)
            except AssertionError:
                continue
            raise AssertionError('invalid trial accepted')
    for b,a in ((1,0),(2,3)):
        print('early minus standard (ms)', {k:round(results[b][k]-results[a][k],3)
              for k in ('bound','ready','bind_to_ready','ready_to_copy','firstCopy','motion')})
    print('4 x 180 markers OK, 56 negative controls OK')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('do not use -O')
    verify(json.loads(Path(__file__).with_name('normal.json').read_text()))
