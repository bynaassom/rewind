#!/usr/bin/env python3
"""QA100 deterministic synthetic-only generation, timing and negative tests."""
import copy, contextlib, importlib.util, io, json, os, subprocess, tempfile, textwrap
from pathlib import Path
if not __debug__: raise SystemExit('selftest requires Python without -O')
ROOT=Path(__file__).resolve().parent
PIN='0624322d1eee20179826e85cb132613031d43354'
def fixture(path): return json.loads(subprocess.check_output(['git','show',f'{PIN}:{path}']))
def module(order):
    os.environ['QA100_ORDER']=order
    name='qa100_verify_'+order.lower()
    spec=importlib.util.spec_from_file_location(name,ROOT/'verify.py')
    obj=importlib.util.module_from_spec(spec); spec.loader.exec_module(obj); return obj
def synthetic(order,excess):
    row=fixture(f'qa99/{order.lower()}/native.json')
    assert row['order']==list(order)
    row['window_ms']=100; row['qaEarly']=False
    for i,(t,c) in enumerate(zip(row['trials'],order)):
        w=t['warmup']; cost=120.0 if excess and c=='B' and i==order.index('B') else (75.0 if c=='B' else 0.0)
        duration=max(102.0,cost+2.0)
        w.update(performed=c=='B',player_same=True,muted=True,played=False,clip='Y+256',
                 ready_ms=40.0 if c=='B' else -1.0,cost_ms=cost,item_removed=c=='B',
                 current_item_nil=True,window_ms=duration)
        t['condition']=c; t['mode']='standard'; t['process_new']=True
        t['guard_active_at_release']=True; t['first_copy_during_window']=0
        t['player_rate_at_release']=0.0
        t['received_y_ids']=sum(257<=marker<=436 for marker in t['ids'])
        t['request']=float(t['request']); t['plan_ms']=float(t['plan_ms'])
        t['plan_start']=t['request']-t['plan_ms']/1000
        gap=.002; window_end=t['plan_start']-gap
        window_start=window_end-duration/1000
        feed_start=window_start-1.0
        w['window_start']=window_start; w['window_end']=window_end
        t['feed_start']=feed_start; t['plan_gap_ms']=gap*1000
        t['feed_ms']=(window_start-feed_start)*1000
        t['sender_precue']={k:0 for k in ('late','full','expired','replaced','startup')}
        t['id2_total_from_deadline_ms']=(t['request']-(window_start+.100))*1000+t['arrival_ms'][t['ids'].index(2)]
    return row
def reject(v,row,needle=None):
    try: v.validate(row,run_inherited=False)
    except (AssertionError,KeyError,TypeError,IndexError) as e:
        if needle: assert needle in str(e),str(e)
        return
    raise AssertionError('negative/original fixture accepted')
def instrument_test(run):
    generated=run.runner_source('ABBA')
    lines=generated.splitlines()
    a=next(i for i,l in enumerate(lines) if l.strip().startswith('qa_output=(root/'))
    b=next(i for i,l in enumerate(lines[a:],a) if l.strip()=='(root/\'Output.swift\').write_text(qa_output)')
    code=textwrap.dedent('\n'.join(lines[a:b+1]))
    with tempfile.TemporaryDirectory(prefix='qa100-source-') as d:
        root=Path(d); out=root/'Output.swift'
        anchor='if attached !== player.currentItem || (tap != nil && player.currentItem==nil) {'
        original='final class LocalFeed {\n private func tick(){\n  if attached !== player.currentItem || (tap != nil && player.currentItem==nil) { bindItem(player.currentItem) }\n }\n}'
        out.write_text(original)
        exec(compile(code,'generated-Output-instrumentation','exec'),{'root':root,'RuntimeError':RuntimeError})
        changed=out.read_text()
        guarded='if !qaWindowActive && (attached !== player.currentItem || (tap != nil && player.currentItem==nil)) {'
        assert changed.count('var qaWindowActive=false')==1 and changed.count(guarded)==1
        assert changed.index('var qaWindowActive=false')<changed.index(guarded)
        assert changed.count('bindItem(player.currentItem)')==1
        out.write_text(original.replace(anchor,'missing anchor'))
        try: exec(compile(code,'missing-anchor','exec'),{'root':root,'RuntimeError':RuntimeError})
        except RuntimeError as e: assert 'anchor missing/duplicated' in str(e)
        else: raise AssertionError('missing Swift bind anchor accepted')
def main():
    spec=importlib.util.spec_from_file_location('qa100_run',ROOT/'run.py'); run=importlib.util.module_from_spec(spec); spec.loader.exec_module(run)
    old_text=subprocess.check_output(['git','show',f'{PIN}:qa99/run.py'],text=True)
    oldns={'__name__':'qa99_orig'}; exec(compile(old_text,'qa99/run.py','exec'),oldns)
    oldtrial=oldns['trial_source'](); newtrial=run.trial_source()
    assert oldtrial.index('let windowStart') < oldtrial.index('try feed.start')
    assert newtrial.index('try feed.start') < newtrial.index('wait(1)') < newtrial.index('let windowStart')
    assert newtrial.index('feed.qaWindowActive = true') < newtrial.index('let windowStart') < newtrial.index('feed.qaWindowActive = false') < newtrial.index('let planStart')
    assert 'precondition(player.currentItem == nil' in newtrial and 'guard_active_at_release":guardActiveAtRelease' in newtrial
    for order in ('ABBA','BAAB'):
        v=module(order); original=fixture(f'qa99/{order.lower()}/native.json')
        reject(v,original)
        for excess in (False,True):
            row=synthetic(order,excess)
            with contextlib.redirect_stdout(io.StringIO()): v.verify(row)
            for t in row['trials']:
                w=t['warmup']; arrival=t['arrival_ms'][t['ids'].index(2)]
                total=(w['window_ms']-100)+t['plan_gap_ms']+t['plan_ms']+arrival
                assert abs(total-t['id2_total_from_deadline_ms'])<.1
            print(f'{order} synthetic cost_overshoot={excess}: QA91+QA100 verifier and negatives passed')
        # Each newly added guard/control is rejected on coherent synthetic data.
        base=synthetic(order,False)
        for field,value in (('guard_active_at_release',False),('first_copy_during_window',1),('received_y_ids',1)):
            x=copy.deepcopy(base); x['trials'][0][field]=value; reject(v,x)
        x=copy.deepcopy(base); x['trials'][0]['feed_start']=x['trials'][0]['warmup']['window_start']+.01; reject(v,x)
        x=copy.deepcopy(base); x['trials'][0]['plan_gap_ms']=11; reject(v,x)
        x=copy.deepcopy(base); x['trials'][0]['sender_precue']['late']=-1; reject(v,x)
        print(f'{order}: original QA99 row, guard/copy/Y/feed/gap/counter negatives rejected')
        r=run.runner_source(order); compile(r,'runner-'+order,'exec')
        assert 'SEQUENCE='+repr(tuple(order)) in r and "process_new=True" in r and 'received_y_ids=' in r
        assert r.index("instrument(root/")<r.index('qa_output=(root/')<r.index('write_text(qa_output)')
        assert 'let deadline = windowStart + 0.250' in newtrial
    instrument_test(run)
    print('generated ABBA/BAAB runners compile; temporary Output instrumentation applies once and missing-anchor negative rejects')
    print('structural comparison: QA99 starts window before feed; QA100 waits for feed readiness, then arms window')
    print('all fixtures came from pinned QA99 JSON and were transformed in memory; no media/capture/native run')
if __name__=='__main__': main()
