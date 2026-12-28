#!/usr/bin/env python3
"""Deterministic QA100 ABBA/BAAB report from fixed synthetic-only evidence."""
import contextlib, copy, hashlib, importlib.util, io, json, math, os
from pathlib import Path
if not __debug__: raise SystemExit('compare.py requires Python without -O')
ROOT=Path(__file__).resolve().parent
HASHES={
 'abba/native.json':'8e4095c83696de579e1dec00f3a2bac512302acec601c32b2b07562adab5e2f0',
 'abba/native.stderr':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
 'abba/verify.txt':'c76b836bcf3142e9206a2d62d26d704b26962d114b3cf4da24e421b69830007c',
 'abba/verify.stderr':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
 'baab/native.json':'0785fdc6951fd9afcdba8943d261da6a51931cffdfd98ee6af5f3fa5324feb63',
 'baab/native.stderr':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
 'baab/verify.txt':'abaf1ba9c54f9643635010768abc544c69391536637f1a0460a5753e88339175',
 'baab/verify.stderr':'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
}
def need(ok,msg):
    if not ok: raise AssertionError(msg)
def finite(x): return isinstance(x,(int,float)) and math.isfinite(x)
def module(order):
    old=os.environ.get('QA100_ORDER'); os.environ['QA100_ORDER']=order
    try:
        spec=importlib.util.spec_from_file_location('qa100_verify_'+order,ROOT/'verify.py')
        obj=importlib.util.module_from_spec(spec); spec.loader.exec_module(obj); return obj
    finally:
        if old is None: os.environ.pop('QA100_ORDER',None)
        else: os.environ['QA100_ORDER']=old
def read():
    rows={}; measured={}
    for folder,order in (('abba','ABBA'),('baab','BAAB')):
        for name,digest in HASHES.items():
            if name.startswith(folder+'/'):
                data=(ROOT/name).read_bytes()
                need(hashlib.sha256(data).hexdigest()==digest,'fixed SHA256 mismatch: '+name)
                if name.endswith('.stderr'): need(not data,'stderr not empty: '+name)
        rows[order]=json.loads((ROOT/folder/'native.json').read_text())
        v=module(order)
        with contextlib.redirect_stdout(io.StringIO()): v.verify(rows[order])
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf): v.verify(rows[order])
        need(buf.getvalue()==(ROOT/folder/'verify.txt').read_text(),order+' verifier output mismatch')
        with contextlib.redirect_stdout(io.StringIO()): measured[order]=v.validate(rows[order])
    return rows,measured
def maxgap(ids,times):
    need(isinstance(ids,list) and len(ids)==len(times) and 2 in ids and 180 in ids,'missing ID2..180 series')
    a,b=ids.index(2),ids.index(180); need(b>a,'bad ID2/180 order')
    d=[times[i+1]-times[i] for i in range(a,b)]
    need(all(finite(x) and x>=0 for x in d),'nonmonotonic marker times')
    return max(d)
def parts(t):
    w=t['warmup']; arrival=t['arrival_ms'][t['ids'].index(2)]
    excess=w['window_ms']-100; gap=t['plan_gap_ms']; plan=t['plan_ms']
    total=excess+gap+plan+arrival
    clock=(t['request']-(w['window_start']+.100))*1000+arrival
    need(abs(total-clock)<.1 and abs(total-t['id2_total_from_deadline_ms'])<.1,'ID2 deadline sum/timestamp mismatch')
    return dict(reader=arrival,plan=plan+arrival,deadline=total,arrival=arrival)
def main():
    rows,measured=read(); pids=[]
    for order in ('ABBA','BAAB'):
        r=rows[order]; need(r['order']==list(order) and len(r['trials'])==4,'order/four trials')
        for t in r['trials']:
            pids.append(t['pid'])
            need(t['received_y_ids']==0 and not any(257<=x<=436 for x in t['ids']),'Y marker leak')
            for k in ('late','full','expired','replaced','startup'):
                need(t['sender_precue'][k]==0 and t['sender'][k]==0,'nonzero emitter '+k)
            need(t['sender'].get('startupDelta')==0,'nonzero replay startup delta')
            need(t['guard_active_at_release'] is True and t['first_copy_during_window']==0,'guard/copy invariant')
            need(all(not h['stale'] and not h['waiting'] and h['gaps']==0 for h in t['health']),'health failure')
    need(len(pids)==8 and len(set(pids))==8,'eight distinct fresh PIDs required')
    ab,ba=rows['ABBA'],rows['BAAB']
    timeline=[t['request'] for order in ('ABBA','BAAB') for t in rows[order]['trials']]
    need(all(x<y for x,y in zip(timeline,timeline[1:])),'global trial chronology is not strictly increasing')
    pairs=[]
    for pos in range(4):
        at,bt=ab['trials'][pos],ba['trials'][pos]
        a=at if at['condition']=='A' else bt; b=at if at['condition']=='B' else bt
        ao='ABBA' if a is at else 'BAAB'; bo='ABBA' if b is at else 'BAAB'
        ap,bp=parts(a),parts(b)
        d={k:ap[k]-bp[k] for k in ('reader','plan','deadline')}
        ar=measured[ao][pos][0]; br=measured[bo][pos][0]
        pairs.append((d,a,b,bp,ar,br,maxgap(a['ids'],a['kernel_ms']),maxgap(a['ids'],a['arrival_ms']),maxgap(b['ids'],b['kernel_ms']),maxgap(b['ids'],b['arrival_ms'])))
    def reject(row,v):
        try: v.validate(row,run_inherited=False)
        except (AssertionError,KeyError,TypeError,IndexError): return
        raise AssertionError('comparison negative accepted')
    reject(copy.deepcopy(ba),module('ABBA'))
    altered=copy.deepcopy(ab); altered['trials'][0]['feed_ms']+=1; reject(altered,module('ABBA'))
    print('QA100 paired report; fixed SHA256 evidence; ms; same-slot A minus B; ABBA before BAAB')
    print('reader since request; plan-to-ID2; nominal deadline-to-ID2 = excess+gap+plan+arrival, excluding feed')
    print('slot A_pid B_pid A-B_reader A-B_plan A-B_deadline | B_ready B_cost B_window B_excess B_gap B_plan B_arrival B_deadline | maxgap A_kernel A_reader B_kernel B_reader | A_hold A_black B_hold B_black')
    for i,(d,a,b,bp,ar,br,gak,gar,gbk,gbr) in enumerate(pairs,1):
        w=b['warmup']
        print(f'{i} {a["pid"]} {b["pid"]} {d["reader"]:.3f} {d["plan"]:.3f} {d["deadline"]:.3f} | {w["ready_ms"]:.3f} {w["cost_ms"]:.3f} {w["window_ms"]:.3f} {w["window_ms"]-100:.3f} {b["plan_gap_ms"]:.3f} {b["plan_ms"]:.3f} {bp["arrival"]:.3f} {bp["deadline"]:.3f} | {gak:.3f} {gar:.3f} {gbk:.3f} {gbr:.3f} | {ar["hold"]} {ar["black"]} {br["hold"]} {br["black"]}')
    for label,ix in (('mean slots 1-4',range(4)),('mean slots 2-4',range(1,4))):
        m=[sum(pairs[i][0][k] for i in ix)/len(ix) for k in ('reader','plan','deadline')]
        print(f'{label} A-B reader={m[0]:.3f} plan_to_ID2={m[1]:.3f} nominal_deadline_to_ID2={m[2]:.3f}')
    print('sign: positive means B reached ID2 sooner; negative means B took longer. Four pairs only; no causal inference.')
    print('validated: eight unique PIDs; global chronology; Y=0; pre-cue/replay failure counters=0; health clean; QA91 controls pass')
    print('negative controls: swapped order and altered feed rejected; all eight fixed SHA256 hashes matched')
if __name__=='__main__': main()
