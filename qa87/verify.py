"""Check marker order and cadence independently from sender statistics."""
import itertools, json, math, statistics, sys
from pathlib import Path

def check(row, mode):
    assert row['base']=='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
    speed=row['speed']
    assert speed in (.5,1) and row['capture_ids_checked']==720
    start,end=row['recorded_seconds']
    assert start>=3 and end-start>=3/speed
    assert len(row['health'])==4
    assert not any(h['waiting'] or h['stale'] or h['gaps'] for h in row['health'])
    data=row[mode]
    ids,arrival=data['ids'],data['arrival_ms']
    assert len(ids)==len(arrival) and all(math.isfinite(t) for t in arrival)
    assert all(a<=b for a,b in zip(arrival,arrival[1:]))
    runs=[(k,len(list(g))) for k,g in itertools.groupby(ids)]
    assert [k for k,_ in runs]==[0,*range(1,181),0], 'sequence'
    assert runs[0][1]>=3 and runs[-1][1]>=12 and runs[-2][1]>=12, 'black/hold'
    assert all(n==1/speed for _,n in runs[2:-2]), 'cadence'
    assert arrival[ids.index(1)]>=0
    delays=data['first_packet_delays_ms'][1:]  # ID 1 is primed before play
    assert len(delays)==179 and all(math.isfinite(x) for x in delays)
    a,b=ids.index(2),ids.index(180)
    return dict(speed=speed,mode=mode,source_ids=180,received=len(ids),
                hold=runs[-2][1],black_tail=runs[-1][1],
                opening_ms=arrival[ids.index(1)],motion_ms=arrival[a],
                median_ms=statistics.median(delays),p95_ms=sorted(delays)[math.ceil(.95*len(delays))-1],
                peak_frame_gap_ms=round(max(y-x for x,y in zip(arrival[a:b],arrival[a+1:b+1])),2),
                sender=data['sender'])

def negative_controls(row):
    data=row['recording']
    ids=data['ids']
    for pos,n in [(ids.index(89),88),(ids.index(111),0),(-1,180),
                  (ids.index(34),35),(ids.index(17),16)]:
        changed=ids.copy()
        changed[pos]=n
        try:
            check(dict(row,recording=dict(data,ids=changed)),'recording')
        except AssertionError:
            continue
        raise AssertionError('missed a corrupted marker')

if __name__=='__main__':
    if not __debug__ or not sys.argv[1:]: raise SystemExit('run without -O and supply JSONL paths')
    for path in sys.argv[1:]:
        rows=Path(path).read_text().splitlines()
        assert rows
        for line in rows:
            row=json.loads(line)
            for mode in ('recording','idle'):
                print(json.dumps(check(row,mode),sort_keys=True))
            negative_controls(row)
            print('5 negative controls OK')
