#!/usr/bin/env python3
"""QA100 native report verifier layered over pinned QA91 controls."""
import copy, json, math, os, subprocess, sys
from pathlib import Path
PIN='70513a14ad37366c78b2c255b2360dbd83cd5110'
BASE='fb0ca6fb533d61c5e9bcf6de252b353d523fb1f2'
raw=os.environ.get('QA100_ORDER')
if raw not in ('ABBA','BAAB'): raise ValueError('QA100_ORDER must be ABBA or BAAB')
ORDER=tuple(raw)
def pinned(path): return subprocess.check_output(['git','show',f'{PIN}:{path}'],text=True)
qa91={'__name__':'qa100_import'}
exec(compile(pinned('qa91/verify.py'),f'{PIN}:qa91/verify.py','exec'),qa91)
def require(ok,msg):
    if not ok: raise AssertionError(msg)
def finite(x): return isinstance(x,(int,float)) and math.isfinite(x)
def validate(row,run_inherited=True):
    require(row.get('base')==BASE,'wrong fixed product base')
    require(row.get('speed')==1,'speed must be 1x')
    require(row.get('order')==list(ORDER),'trial order mismatch')
    require(row.get('window_ms')==100,'fixed 100 ms protocol mismatch')
    require(row.get('qaEarly') is False,'early association must remain disabled')
    require(row.get('replay_ids_checked')==720 and row.get('capture_ids_checked')==720,'expected separate 4 x 180 marker sets')
    trials=row.get('trials'); require(isinstance(trials,list) and len(trials)==4,'exactly four fresh processes required')
    pids=[]; measured=[]
    for i,(t,c) in enumerate(zip(trials,ORDER)):
        pre=f'trial {i+1}: '; w=t.get('warmup')
        require(t.get('condition')==c and t.get('mode')=='standard',pre+'condition/order/mode mismatch')
        require(isinstance(w,dict),pre+'missing window metrics')
        require(w.get('performed') is (c=='B'),pre+'A/B contamination')
        require(w.get('player_same') is True and w.get('muted') is True and w.get('played') is False,pre+'player/mute/play invariant')
        require(w.get('clip')=='Y+256',pre+'wrong synthetic Y clip')
        start,end,duration=w.get('window_start'),w.get('window_end'),w.get('window_ms')
        require(all(finite(x) for x in (start,end,duration)),pre+'invalid window timestamps')
        require(end>=start and abs(duration-(end-start)*1000)<.1,pre+'window timestamp mismatch')
        require(duration>=100,pre+'window shorter than 100 ms')
        ready,cost=w.get('ready_ms'),w.get('cost_ms')
        require(finite(ready) and finite(cost),pre+'invalid warm-up timing')
        if c=='A':
            require(ready==-1 and cost==0 and w.get('item_removed') is False,pre+'A must only wait')
            require(abs(duration-100)<=35,pre+'A wait outside tolerance')
        else:
            require(0<=ready<=250 and ready<=cost<=250,pre+'B readiness/removal cost outside 250 ms')
            require(w.get('item_removed') is True and w.get('current_item_nil') is True,pre+'Y was not removed cleanly')
            require(duration+.1>=cost,pre+'window ended before B removal')
        require(w.get('current_item_nil') is True,pre+'player not nil at release')
        require(t.get('guard_active_at_release') is True,pre+'guard was not observed active at release')
        require(t.get('first_copy_during_window')==0,pre+'copy occurred during guarded window')
        require(t.get('player_rate_at_release')==0,pre+'player not paused at release')
        require(t.get('received_y_ids')==0,pre+'Y marker reached receiver')
        require(t.get('process_new') is True and type(t.get('pid')) is int and t['pid']>0,pre+'not a fresh process')
        pids.append(t['pid'])
        feed_start=t.get('feed_start'); window_start=start
        plan_start=t.get('plan_start'); request=t.get('request'); plan=t.get('plan_ms')
        require(all(finite(x) for x in (feed_start,plan_start,request,plan)),pre+'missing timing timestamps')
        require(feed_start<window_start,pre+'feed did not start before window')
        feed=(window_start-feed_start)*1000
        require(finite(t.get('feed_ms')) and abs(t['feed_ms']-feed)<.1 and feed>=900,pre+'feed-before-window timing invalid')
        gap=(plan_start-end)*1000
        require(plan_start>=end and finite(t.get('plan_gap_ms')) and abs(t['plan_gap_ms']-gap)<.1 and 0<=gap<=10,pre+'window-to-plan gap outside 0..10 ms')
        plan_actual=(request-plan_start)*1000
        require(plan_actual>=0 and abs(plan-plan_actual)<.1,pre+'plan duration timestamp mismatch')
        if i: require(request>trials[i-1].get('request',-math.inf),pre+'requests not strictly increasing')
        ids=t.get('ids'); arrival=t.get('arrival_ms')
        require(isinstance(ids,list) and isinstance(arrival,list) and len(arrival)==len(ids) and 2 in ids,pre+'missing ID2 arrival')
        at=arrival[ids.index(2)]; require(finite(at) and at>=0,pre+'invalid ID2 arrival')
        total=(request-(window_start+.100))*1000+at
        require(finite(t.get('id2_total_from_deadline_ms')) and abs(t['id2_total_from_deadline_ms']-total)<.1,pre+'ID2 deadline timestamp mismatch')
        parts=(duration-100)+gap+plan+at
        require(abs(parts-total)<.1,pre+'ID2 total component sum mismatch')
        pre_cue=t.get('sender_precue'); replay=t.get('sender')
        require(isinstance(pre_cue,dict) and isinstance(replay,dict),pre+'separate pre-cue/replay sender counters missing')
        for name in ('late','full','expired','replaced','startup'):
            require(type(pre_cue.get(name)) is int and pre_cue[name]>=0,pre+f'bad pre-cue {name} counter')
            require(type(replay.get(name)) is int and replay[name]>=0,pre+f'bad replay {name} counter')
        require(replay.get('startupDelta')==0,pre+'unexpected replay startup delta')
        measured.append(qa91['check'](t,'standard'))
        if run_inherited: qa91['controls'](t,'standard')
    require(len(set(pids))==4,'expected four distinct PIDs')
    return measured
def negative_tests(row):
    bads=[]
    def add(fn):
        x=copy.deepcopy(row); fn(x); require(x!=row,'negative mutation was a no-op'); bads.append(x)
    add(lambda x:x.update(order=['A','A','B','B']))
    add(lambda x:x['trials'].__setitem__(slice(1,3),[x['trials'][2],x['trials'][1]]))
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
    add(lambda x:x['trials'][0].update(guard_active_at_release=False))
    add(lambda x:x['trials'][0].update(first_copy_during_window=1))
    add(lambda x:x['trials'][0].update(received_y_ids=1))
    add(lambda x:x['trials'][0].update(feed_start=x['trials'][0]['warmup']['window_start']+0.001))
    add(lambda x:x['trials'][0].update(plan_gap_ms=11))
    add(lambda x:x['trials'][0]['sender_precue'].update(late=-1))
    for n,x in enumerate(bads,1):
        try: validate(x,run_inherited=False)
        except (AssertionError,TypeError,KeyError,IndexError): continue
        raise AssertionError(f'QA100 negative {n} accepted')
    return len(bads)
def verify(row):
    values=validate(row); n=negative_tests(row)
    print(f'QA100 order={"".join(ORDER)} QA91 checks+controls pass; {n} negatives rejected')
    for i,(c,(reader,kernel)) in enumerate(zip(ORDER,values),1):
        t=row['trials'][i-1]
        print(f'{i} {c} feed={t["feed_ms"]:.3f} window={t["warmup"]["window_ms"]:.3f} gap={t["plan_gap_ms"]:.3f} plan={t["plan_ms"]:.3f} ID2={t["id2_total_from_deadline_ms"]:.3f} precue={t["sender_precue"]} replay={t["sender"]} hold={reader["hold"]} black={reader["black"]}')
if __name__=='__main__':
    if not __debug__: raise SystemExit('do not use -O')
    path=Path(sys.argv[1]) if len(sys.argv)==2 else Path(__file__).with_name('native.json')
    verify(json.loads(path.read_text()))
