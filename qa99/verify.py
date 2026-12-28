#!/usr/bin/env python3
"""QA99 verifier layered on QA91's pinned timing, marker and control checks."""
import copy, json, math, os, subprocess
from pathlib import Path
PIN='70513a14ad37366c78b2c255b2360dbd83cd5110'
BASE='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
ORDER=tuple(os.environ.get('QA99_ORDER','ABBA'))
if ''.join(ORDER) not in ('ABBA','BAAB'): raise ValueError('QA99_ORDER must be ABBA or BAAB')
def pinned(path): return subprocess.check_output(['git','show',f'{PIN}:{path}'],text=True)
qa91={'__name__':'qa99_import'}
exec(compile(pinned('qa91/verify.py'),f'{PIN}:qa91/verify.py','exec'),qa91)
def require(ok,msg):
    if not ok: raise AssertionError(msg)
def validate(row,run_inherited=True):
    require(row.get('base')==BASE,'wrong fixed product base')
    require(row.get('speed')==1,'speed must be 1x')
    require(row.get('order')==list(ORDER),'trial order mismatch')
    require(row.get('window_ms')==100,'fixed 100 ms window protocol mismatch')
    require(row.get('qaEarly') is False,'early output association must remain disabled')
    require(row.get('replay_ids_checked')==720 and row.get('capture_ids_checked')==720,'expected separate 4 x 180 marker sets')
    trials=row.get('trials'); require(isinstance(trials,list) and len(trials)==4,'exactly four fresh processes required')
    residuals=[]; pids=[]; measured=[]
    for i,(t,condition) in enumerate(zip(trials,ORDER)):
        prefix=f'trial {i+1}: '; warm=t.get('warmup')
        require(t.get('condition')==condition,prefix+'condition/order mismatch')
        require(t.get('mode')=='standard',prefix+'mode must be standard')
        require(isinstance(warm,dict),prefix+'missing warm-up metrics')
        require(warm.get('performed') is (condition=='B'),prefix+'A/B contamination')
        require(warm.get('player_same') is True and warm.get('muted') is True and warm.get('played') is False,prefix+'warm-up player/mute/play invariant')
        require(warm.get('clip')=='Y+256',prefix+'wrong synthetic Y clip')
        start,end,actual=warm.get('window_start'),warm.get('window_end'),warm.get('window_ms')
        require(all(isinstance(x,(int,float)) and math.isfinite(x) for x in (start,end,actual)),prefix+'invalid window')
        require(end>=start and abs(actual-(end-start)*1000)<.1,prefix+'window timestamp mismatch')
        require(actual>=100,prefix+'window shorter than 100 ms')
        ready,cost=warm.get('ready_ms'),warm.get('cost_ms')
        require(isinstance(ready,(int,float)) and math.isfinite(ready),prefix+'bad readiness timing')
        require(isinstance(cost,(int,float)) and math.isfinite(cost),prefix+'bad post-removal cost timing')
        if condition=='A':
            require(abs(actual-100)<=35,prefix+'A wait window outside tolerance')
            require(ready==-1 and cost==0 and warm.get('item_removed') is False,prefix+'A must only wait')
        else:
            require(0<=ready<=250,prefix+'B readiness exceeded 250 ms')
            require(cost>=ready and cost<=250,prefix+'B cost must include removal and remain <=250 ms')
            require(warm.get('item_removed') is True,prefix+'B item not removed')
            require(warm.get('current_item_nil') is True,prefix+'B player item not nil after removal')
            require(actual+.1>=cost,prefix+'window ended before removal cost')
        residuals.append(actual-max(100,cost if condition=='B' else 100))
        require(warm.get('current_item_nil') is True,prefix+'player item not nil before feed')
        require(t.get('process_new') is True and type(t.get('pid')) is int and t['pid']>0,prefix+'not a fresh process')
        pids.append(t['pid'])
        request=t.get('request'); plan=t.get('plan_ms')
        require(isinstance(request,(int,float)) and math.isfinite(request),prefix+'missing request time')
        if i: require(request>trials[i-1].get('request',-math.inf),prefix+'request times not strictly increasing')
        require(isinstance(plan,(int,float)) and math.isfinite(plan) and plan>=0,prefix+'bad plan-to-request timing')
        ids=t.get('ids'); arrival=t.get('arrival_ms')
        require(isinstance(ids,list) and isinstance(arrival,list) and len(arrival)==len(ids) and 2 in ids,prefix+'missing ID2 arrival timing')
        total=(request-start)*1000-100+arrival[ids.index(2)]
        require(isinstance(t.get('id2_total_from_deadline_ms'),(int,float)) and math.isfinite(t['id2_total_from_deadline_ms']) and abs(t['id2_total_from_deadline_ms']-total)<.1,prefix+'ID2 total from nominal deadline mismatch')
        feed=(request-end)*1000-plan
        require(isinstance(t.get('feed_ms'),(int,float)) and math.isfinite(t['feed_ms']) and abs(t['feed_ms']-feed)<.1 and feed>=900,prefix+'feed phase recalculation / ~1 s minimum failed')
        measured.append(qa91['check'](t,'standard'))
        if run_inherited: qa91['controls'](t,'standard')
    require(len(set(pids))==4,'trials did not use four processes')
    require(max(residuals)-min(residuals)<=15,'residual windows are not matched after excluding legitimate cost excess')
    return measured
def negative_tests(row):
    mutations=[]
    def add(change):
        bad=copy.deepcopy(row); change(bad); require(bad!=row,'selftest mutation was a no-op'); mutations.append(bad)
    add(lambda x:x.update(order=['A','A','B','B']))
    def cross(x): x['trials'][1],x['trials'][2]=x['trials'][2],x['trials'][1]
    add(cross)
    a,b=ORDER.index('A'),ORDER.index('B')
    add(lambda x:x['trials'][a]['warmup'].update(item_removed=True))
    add(lambda x:x['trials'][b]['warmup'].update(item_removed=False))
    add(lambda x:x['trials'][a]['warmup'].update(performed=True))
    add(lambda x:x['trials'][b]['warmup'].update(performed=False))
    add(lambda x:x['trials'][a].update(condition='B'))
    add(lambda x:x['trials'][b].update(condition='A'))
    add(lambda x:x['trials'][b]['warmup'].update(cost_ms=x['trials'][b]['warmup']['ready_ms']-1))
    add(lambda x:x['trials'][b]['warmup'].update(cost_ms=max(x['trials'][b]['warmup']['window_ms']+1,x['trials'][b]['warmup']['ready_ms']+1)))
    add(lambda x:x['trials'][0]['warmup'].update(current_item_nil=False))
    add(lambda x:x['trials'][0]['warmup'].update(played=True))
    add(lambda x:x['trials'][0].update(mode='early'))
    add(lambda x:x['trials'][0]['warmup'].update(window_ms=99))
    add(lambda x:x.update(replay_ids_checked=180))
    add(lambda x:x.update(capture_ids_checked=180))
    add(lambda x:x['trials'][0]['ids'].__setitem__(50,257))
    add(lambda x:x['trials'][0].update(id2_total_from_deadline_ms=x['trials'][0]['id2_total_from_deadline_ms']+4))
    add(lambda x:x['trials'][0].update(feed_ms=x['trials'][0]['feed_ms']+4))
    for n,bad in enumerate(mutations,1):
        try: validate(bad,run_inherited=False)
        except (AssertionError,TypeError,KeyError,IndexError): continue
        raise AssertionError(f'QA99 negative {n} accepted')
    return len(mutations)
def verify(row):
    values=validate(row); n=negative_tests(row)
    print(f'QA99 order={"".join(ORDER)} inherited QA91 checks+controls pass; {n} distinct QA99 negatives rejected')
    for i,(condition,(reader,kernel)) in enumerate(zip(ORDER,values),1):
        t=row['trials'][i-1]; w=t['warmup']
        print(f'{i} {condition} cost={w["cost_ms"]:.3f} ready={w["ready_ms"]:.3f} window={w["window_ms"]:.3f} feed={t["feed_ms"]:.3f} ID2_total_deadline={t["id2_total_from_deadline_ms"]:.3f} hold={reader["hold"]} black={reader["black"]}')
if __name__=='__main__':
    import sys
    if not __debug__: raise SystemExit('do not use -O')
    p=Path(sys.argv[1]) if len(sys.argv)==2 else Path(__file__).with_name('native.json')
    verify(json.loads(p.read_text()))
