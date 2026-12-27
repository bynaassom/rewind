"""Recalculate two standard cues carried by one continuous transport per process."""
from bisect import bisect_left
import json
import math
from pathlib import Path
import subprocess

PIN = '70513a14ad37366c78b2c255b2360dbd83cd5110'
source = subprocess.check_output(['git','show',PIN+':qa91/verify.py'],text=True)
qa91 = {'__name__':'qa91'}
exec(compile(source,'qa91/verify.py','exec'),qa91)


def split(t):
    first,second = t['cues']
    ids,k,r = t['ids'],t['kernel_ms'],t['arrival_ms']
    delta = t['delta_ms']
    assert math.isfinite(delta) and delta > 3000
    assert len(ids)==len(k)==len(r)
    assert all(type(n) is int for n in ids)
    for times in (k,r):
        assert all(map(math.isfinite,times))
        assert all(x <= y for x,y in zip(times,times[1:]))
    start,end = t['recorded_seconds']
    assert start >= 3 and end-start >= 6 and all(map(math.isfinite,(start,end)))
    # Divide the inter-cue black by time, never by looking for a valid marker.
    boundary = bisect_left(k,delta-250)
    assert 0 < boundary < len(k) and ids[boundary-1]==ids[boundary]==0
    for cue,shift,part in [(first,0,slice(None,boundary)),(second,delta,slice(boundary,None))]:
        assert math.isfinite(cue['plan_ms']) and cue['plan_ms'] >= 0
        row = dict(cue,recorded_seconds=t['recorded_seconds'],health=t['health'],ids=ids[part],
                   arrival_ms=[round(v-shift,3) for v in r[part]],
                   kernel_ms=[round(v-shift,3) for v in k[part]])
        assert row['kernel_ms'][0] < 0
        yield row


def check(t):
    pair = []
    for row in split(t):
        reader,kernel = qa91['check'](row,'standard')
        assert reader['written'] <= kernel['opening']
        pair.append((row,reader,kernel))
    return pair


def controls(t):
    ids = t['ids']
    k = t['kernel_ms']
    i = ids.index(89,ids.index(180))
    first,second = t['cues']
    for edit in [
        dict(t,delta_ms=0),
        dict(t,delta_ms=t['delta_ms']+500),
        dict(t,ids=ids[:i]+[88]+ids[i+1:]),
        dict(t,kernel_ms=k[:i]+[float('nan')]+k[i+1:]),
        dict(t,cues=[first,dict(second,plan_ms=-1)]),
        dict(t,recorded_seconds=[3,8]),
    ]:
        try:
            check(edit)
        except AssertionError:
            continue
        raise AssertionError('invalid pair accepted')


def verify(data):
    assert data['base']=='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
    assert data['speed']==1 and data['capture_ids_checked']==720 and len(data['trials'])==2
    end = 0
    for n,t in enumerate(data['trials'],1):
        assert t['recorded_seconds'][0] >= end
        end = t['recorded_seconds'][1]
        print('process',n,'recorded',t['recorded_seconds'],'request delta',t['delta_ms'])
        results = []
        for row,r,k in check(t):
            qa91['controls'](row,'standard')
            print('plan',row['plan_ms'],'reader',r,'kernel opening/motion/gap',k['opening'],k['motion'],k['gap'],
                  'ID1 count',row['ids'].count(1),'sender',row['sender'])
            results.append(dict(plan=row['plan_ms'],bound=r['bound'],ready=r['ready'],copy=r['firstCopy'],
                                written=r['written'],kernel=k['motion'],reader=r['motion'],
                                plan_to_motion=round(row['plan_ms']+k['motion'],3)))
        a,b = results
        print('second minus first (ms)',{key:round(b[key]-a[key],3) for key in a})
        controls(t)
    print('2 x 2 x 180 markers OK, 56 cue and 12 pair negative controls OK')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('do not use -O')
    verify(json.loads(Path(__file__).with_name('normal.json').read_text()))
