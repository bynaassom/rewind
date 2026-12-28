#!/usr/bin/env python3
"""Deterministic, hash-pinned comparison of the preserved QA99 ABBA/BAAB pair."""
import contextlib, copy, hashlib, importlib.util, io, json, os
from pathlib import Path

if not __debug__: raise SystemExit("compare.py requires Python without -O")
ROOT=Path(__file__).resolve().parent
ORDERS={"abba":"ABBA","baab":"BAAB"}
HASHES={
    "abba/native.json":"1491e7354780ca5382ce4e8da145927a9050d7e9d762f2206e876207b7f97592",
    "abba/native.stderr":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "abba/verify.txt":"2306565103d222a3c9444759f7e5f8147e4be94038318e829fafc89adbe93d17",
    "abba/verify.stderr":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "baab/native.json":"bf9e292976bca0fe8342f2bc9255bf3a30b5bc6e5995700bfd0f6e87071cdcd9",
    "baab/native.stderr":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    "baab/verify.txt":"caeee2e9709b09f7ac87aa26551b998eae6ae7ba40b81e04200825cf115d476d",
    "baab/verify.stderr":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
}
FAILURES=("startup","late","startupDelta","warmup","expired","replaced","full")

def require(ok,msg):
    if not ok: raise AssertionError(msg)

def verifier(order):
    old=os.environ.get("QA99_ORDER")
    os.environ["QA99_ORDER"]=order
    try:
        spec=importlib.util.spec_from_file_location("qa99_verify_"+order,ROOT/"verify.py")
        mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        return mod
    finally:
        if old is None: os.environ.pop("QA99_ORDER",None)
        else: os.environ["QA99_ORDER"]=old

def read_pair():
    rows={}
    for folder,order in ORDERS.items():
        for name,digest in HASHES.items():
            if name.startswith(folder+"/"):
                data=(ROOT/name).read_bytes()
                require(hashlib.sha256(data).hexdigest()==digest,"fixed SHA-256 mismatch: qa99/"+name)
                if name.endswith(".stderr"): require(not data,"stderr is not empty: qa99/"+name)
        rows[order]=json.loads((ROOT/folder/"native.json").read_text())
    return rows

def gap(ids,times):
    a,b=ids.index(2),ids.index(180)
    require(len(ids)==len(times) and b>a,"missing ID2..180 timing series")
    values=[times[i+1]-times[i] for i in range(a,b)]
    require(all(x>=0 for x in values),"non-monotonic timing in ID2..180 range")
    return max(values)

def main():
    rows=read_pair(); checked={}; results={}; pids=[]
    for order in ("ABBA","BAAB"):
        row=rows[order]; mod=verifier(order)
        # Full QA99 + inherited QA91 checks, including hold/black controls.
        with contextlib.redirect_stdout(io.StringIO()): mod.verify(row)
        measured=mod.validate(row)
        require(mod.negative_tests(row)==19,order+" negative-control count changed")
        require(row.get("replay_ids_checked")==720 and row.get("capture_ids_checked")==720,
                order+" marker sets are not separately 720")
        require(row.get("order")==list(order),order+" order mismatch")
        for i,t in enumerate(row["trials"]):
            if i: require(t["request"]>row["trials"][i-1]["request"],order+" requests not increasing")
            require(t.get("process_new") is True,"not a fresh process")
            pids.append(t["pid"])
            require(all(t["sender"].get(k)==0 for k in FAILURES),"emitter failure counter nonzero")
            reader,kernel=measured[i]
            require(reader["hold"]==27 and reader["black"]==30,"hold/black check mismatch")
        checked[order]=mod; results[order]=measured
    require(rows["ABBA"]["trials"][-1]["request"]<rows["BAAB"]["trials"][0]["request"],
            "ABBA last request must precede BAAB first request")
    require(len(pids)==8 and len(set(pids))==8,"expected eight distinct fresh PIDs")

    # The order binding and a changed measurement must both be rejected.
    def rejected(fn):
        try: fn()
        except (AssertionError,KeyError,TypeError,ValueError): return
        raise AssertionError("negative comparison control was accepted")
    rejected(lambda: checked["ABBA"].validate(rows["BAAB"],run_inherited=False))
    corrupt=copy.deepcopy(rows["ABBA"]); corrupt["trials"][0]["feed_ms"]+=1
    rejected(lambda: checked["ABBA"].validate(corrupt,run_inherited=False))

    entries=[]
    for pos in range(4):
        aa=rows["ABBA"]["trials"][pos]; bb=rows["BAAB"]["trials"][pos]
        a=aa if aa["condition"]=="A" else bb
        b=aa if aa["condition"]=="B" else bb
        def parts(t):
            idx=t["ids"].index(2); w=t["warmup"]
            over=w["window_ms"]-100; feed=t["feed_ms"]; plan=t["plan_ms"]; arrival=t["arrival_ms"][idx]
            total=over+feed+plan+arrival
            require(abs(total-t["id2_total_from_deadline_ms"])<.001,"ID2 components do not sum to total")
            return {"deadline":total,"reader":arrival,"plan_duration":plan,
                    "plan_to_ID2":plan+arrival,"feed":feed,"over":over}
        ap,bp=parts(a),parts(b)
        dif={k:ap[k]-bp[k] for k in ap}
        tb=b["warmup"]
        bvals={"ready":tb["ready_ms"],"remove":tb["cost_ms"],"over":tb["window_ms"]-100,
               "feed":b["feed_ms"],"plan_duration":b["plan_ms"],
               "plan_to_ID2":bp["plan_to_ID2"],"deadline":bp["deadline"]}
        entries.append((dif,bvals,aa,bb,a,b))

    print("QA99 paired comparison; fixed-hash inputs; times in ms; ABBA then BAAB, same slot")
    print("A-B: deadline_to_ID2(reader), reader_ID2, plan_duration, plan_to_ID2, feed, window_excess")
    for i,(d,bv,aa,bb,a,b) in enumerate(entries,1):
        ga=gap(a["ids"],a["kernel_ms"]); gr=gap(a["ids"],a["arrival_ms"])
        gb=gap(b["ids"],b["kernel_ms"]); gbr=gap(b["ids"],b["arrival_ms"])
        ra=results["ABBA" if a is aa else "BAAB"][i-1][0]
        rb=results["ABBA" if b is aa else "BAAB"][i-1][0]
        print(f"slot {i}: A pid={a['pid']} B pid={b['pid']} A-B "
              f"deadline={d['deadline']:.3f} reader={d['reader']:.3f} "
              f"plan_duration={d['plan_duration']:.3f} plan_to_ID2={d['plan_to_ID2']:.3f} "
              f"feed={d['feed']:.3f} excess={d['over']:.3f}; B ready={bv['ready']:.3f} "
              f"remove={bv['remove']:.3f} excess={bv['over']:.3f} feed={bv['feed']:.3f} "
              f"plan_duration={bv['plan_duration']:.3f} plan_to_ID2={bv['plan_to_ID2']:.3f} "
              f"deadline={bv['deadline']:.3f}; max-gap A kernel/reader={ga:.3f}/{gr:.3f} "
              f"B kernel/reader={gb:.3f}/{gbr:.3f}; "
              f"hold/black A={ra['hold']}/{ra['black']} B={rb['hold']}/{rb['black']}")
    for label,indices in (("mean slots 1-4",range(4)),("mean slots 2-4",range(1,4))):
        keys=entries[0][0]
        md={k:sum(entries[i][0][k] for i in indices)/len(indices) for k in keys}
        keysb=entries[0][1]
        mb={k:sum(entries[i][1][k] for i in indices)/len(indices) for k in keysb}
        print(f"{label}: A-B deadline={md['deadline']:.3f} reader={md['reader']:.3f} "
              f"plan_duration={md['plan_duration']:.3f} plan_to_ID2={md['plan_to_ID2']:.3f} "
              f"feed={md['feed']:.3f} excess={md['over']:.3f}; B ready={mb['ready']:.3f} "
              f"remove={mb['remove']:.3f} excess={mb['over']:.3f} feed={mb['feed']:.3f} "
              f"plan_duration={mb['plan_duration']:.3f} plan_to_ID2={mb['plan_to_ID2']:.3f} "
              f"deadline={mb['deadline']:.3f}")
    print("validated: ABBA precedes BAAB; eight PIDs; separate 720+720 marker sets/block; "
          "increasing requests; zero emitter failures; ID2..180 kernel/reader gaps; hold=27, black=30")
    print("negative checks: swapped blocks and altered feed rejected; fixed hashes verified")

if __name__=="__main__": main()
