"""Measure both timestamps explicitly. Pass 0 for cold or 1 for staged."""
import json, re, sys
from pathlib import Path
assert sys.argv[1:] in (['0'], ['1'])
mode = sys.argv[1]
log = Path('obs'+mode+'.log').read_text()
samples = json.loads(Path('hd'+mode+'.json').read_text())
plan, play = [float(re.search(key+r'_AT ([\d.]+)',log)[1]) for key in ('PLAN','PLAY')]
assert plan <= play and samples[0][0] < plan
assert not any(v for t,v in samples if t < play)
active = [t for t,v in samples if v]
assert samples[-1][0]-active[-1] > .3
cold = (active[0]-plan)*1000
prepared = (active[0]-play)*1000
print('plan to libobs ms',round(cold,1),'play to libobs ms',round(prepared,1))
assert (cold if mode=='0' else prepared)<200, 'latency exceeded'
