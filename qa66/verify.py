from pathlib import Path
from itertools import groupby
import json,sys
for folder in sys.argv[1:]:
    root=Path(folder)
    takes=json.loads((root/'cuts.json').read_text())
    ids,t=json.loads((root/'received.json').read_text())
    assert len(takes)==2 and len(ids)==len(t)
    for take in takes:
        assert len(take)==4
        for seq in take:
            assert len(seq)==180 and seq==take[0]
            assert all(b==a%120+1 for a,b in zip(seq,seq[1:]))
    active=[i for i,n in enumerate(ids) if n]
    first,last=active[0],active[-1]
    stream=[n for n,g in groupby(ids[first:last+1])]
    print(folder,'frames',len(ids),'steps',len(stream),'matches',stream==takes[0][0], 'black tail',len(ids)-last-1, 'last id held ms',round(1000*(t[last]-t[max(i for i in active if ids[i]!=ids[last])+1])))
    assert first>0 and last<len(ids)-1 and stream==takes[0][0]
