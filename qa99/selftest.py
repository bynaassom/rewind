#!/usr/bin/env python3
"""Deterministic, synthetic-only QA99 verifier and generator selftest."""
import copy, importlib.util, json, os, subprocess, contextlib, io
from pathlib import Path
DEV='565f746a12dce3c82aab2ebac01dd125fa3efeb1'
ROOT=Path(__file__).resolve().parent
if not __debug__: raise SystemExit("selftest requires Python without -O")

def fixture(path):
    raw=subprocess.check_output(['git','show',f'{DEV}:{path}'])
    return json.loads(raw)

def module(order):
    os.environ['QA99_ORDER']=order
    name=f'qa99_verify_{order.lower()}'
    spec=importlib.util.spec_from_file_location(name,ROOT/'verify.py')
    obj=importlib.util.module_from_spec(spec); spec.loader.exec_module(obj)
    return obj

def synthetic(order,excess):
    row=fixture(f'qa97/{order.lower()}/native.json')
    assert row['order']==list(order)
    row['window_ms']=100
    for i,(trial,condition) in enumerate(zip(row['trials'],order)):
        warm=trial['warmup']; start=warm['window_start']
        warm['performed']=condition=='B'; warm['item_removed']=condition=='B'
        warm['current_item_nil']=True; warm['player_same']=True
        warm['played']=False; warm['muted']=True; warm['clip']='Y+256'
        if condition=='A':
            warm['ready_ms']=-1; warm['cost_ms']=0; duration=102.0
        else:
            warm['ready_ms']=40.0
            warm['cost_ms']=120.0 if excess and i==order.index('B') else 75.0
            duration=warm['cost_ms']+2.0 if warm['cost_ms']>100 else 102.0
        warm['window_end']=start+duration/1000
        warm['window_ms']=duration
        trial['condition']=condition; trial['mode']='standard'
        trial['process_new']=True
        trial['feed_ms']=(trial['request']-warm['window_end'])*1000-trial['plan_ms']
        trial['id2_total_from_deadline_ms']=(trial['request']-start)*1000-100+trial['arrival_ms'][trial['ids'].index(2)]
    return row

def legacy_baab_bug(row):
    # Recreate the old fixed-index negatives. In BAAB all three mutations below are no-ops.
    candidates=[]
    bad=copy.deepcopy(row); bad['trials'][2]['warmup']['item_removed']=False; candidates.append(bad)
    bad=copy.deepcopy(row); bad['trials'][0]['warmup']['performed']=True; candidates.append(bad)
    bad=copy.deepcopy(row); bad['trials'][3]['condition']='B'; candidates.append(bad)
    assert all(bad==row for bad in candidates)
    v=module('BAAB')
    try:
        # The old loop treats each candidate as a negative and therefore errors when
        # validation accepts the unchanged BAAB data.
        for n,bad in enumerate(candidates,1):
            try: v.validate(bad,run_inherited=False)
            except AssertionError: continue
            raise AssertionError(f'legacy negative {n} accepted (no-op mutation)')
    except AssertionError as e:
        assert 'accepted (no-op mutation)' in str(e)
        print('legacy BAAB negative suite fails as expected: fixed-index mutations are no-ops')
    else: raise AssertionError('initial BAAB negative suite unexpectedly passed')

def check_independent_total(row):
    for trial in row["trials"]:
        warm=trial["warmup"]
        independent=(warm["window_ms"]-100)+trial["feed_ms"]+trial["plan_ms"]+trial["arrival_ms"][trial["ids"].index(2)]
        assert abs(independent-trial["id2_total_from_deadline_ms"])<0.001

def main():
    for order in ('ABBA','BAAB'):
        v=module(order)
        small=synthetic(order,False); excess=synthetic(order,True)
        check_independent_total(small); check_independent_total(excess)
        for label,row in (('under100',small),('over100',excess)):
            with contextlib.redirect_stdout(io.StringIO()): v.verify(row)
            b=order.index('B'); warm=row['trials'][b]['warmup']
            assert warm['cost_ms']>warm['ready_ms']
            assert (warm['window_ms']-max(100,warm['cost_ms']))==2.0
            print(f'{order} fixture={label}: synthetic positive and inherited/QA99 negatives passed')
        bad=copy.deepcopy(small); trial=bad['trials'][0]; w=trial['warmup']
        w['window_end']=w['window_start']+0.099; w['window_ms']=99.0
        # Keep endpoints internally consistent; this is still too short.
        trial['feed_ms']=(trial['request']-w['window_end'])*1000-trial['plan_ms']
        trial['id2_total_from_deadline_ms']=(trial['request']-w['window_start'])*1000-100+trial['arrival_ms'][trial['ids'].index(2)]
        check_independent_total(bad)
        try: v.validate(bad,run_inherited=False)
        except AssertionError as e: assert 'shorter than 100 ms' in str(e)
        else: raise AssertionError(f'{order} accepted a coherent but short window')
        crossed=copy.deepcopy(small); crossed['trials'][1],crossed['trials'][2]=crossed['trials'][2],crossed['trials'][1]
        check_independent_total(crossed)
        try: v.validate(crossed,run_inherited=False)
        except AssertionError as e: assert 'strictly increasing' in str(e)
        else: raise AssertionError(f'{order} accepted crossed central requests')
        print(f'{order}: short coherent window rejected; central same-condition swap rejected by chronology')
    legacy_baab_bug(synthetic('BAAB',False))
    import run
    trial_abba=run.trial_source(); trial_baab=run.trial_source()
    assert trial_abba==trial_baab
    ra=run.runner_source('ABBA'); rb=run.runner_source('BAAB')
    compile(ra,'generated-ABBA','exec'); compile(rb,'generated-BAAB','exec')
    assert ra.replace("SEQUENCE=('A', 'B', 'B', 'A')",'SEQUENCE=ORDER')==rb.replace("SEQUENCE=('B', 'A', 'A', 'B')",'SEQUENCE=ORDER')
    assert "order=list(SEQUENCE)" in ra and "order=list(SEQUENCE)" in rb
    assert 'player.replaceCurrentItem(with:nil)' in trial_abba
    assert trial_abba.index('player.replaceCurrentItem(with:nil)') < trial_abba.index('let warmupCostMs')
    assert trial_abba.index('let warmupReadyMs') < trial_abba.index('let warmupCostMs')
    print('generated Swift identical across orders; both generated runners compile and differ only in sequence')
    print('fixtures: git-show QA97 JSON; synthetic transformations only; no measurements or media')

if __name__=='__main__': main()
