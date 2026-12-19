"""Mede intervalos na entrada, antes da conversão para a taxa da gravação."""
import math, re, threading,time
from fractions import Fraction
class Health:
    def __init__(self,count):
        self.rows=[dict(rate=0,pts=None,first=None,gaps=0,at=time.monotonic()) for _ in range(count)]
        self.lock=threading.Lock()
        self.epochs=[0]*count
    def _clear_sync(self):
        # A new observation epoch needs a fresh baseline from every source.
        for row in self.rows:row["first"]=None
    def reset(self,i):
        with self.lock:
            self._clear_sync()
            self.epochs[i]+=1
            self.rows[i].update(pts=None,first=None,rate=0,at=time.monotonic())
    def generations(self):
        with self.lock:return tuple(self.epochs)
    def read(self,pipe,epochs=None):
        if epochs is None:epochs=self.generations()
        with pipe:
            for data in pipe:
                if b'showinfo@rw' in data:self.line(data.decode('ascii','ignore'),epochs)
    def line(self,s,epochs=None):
        m=re.search(r'showinfo@rw([0-3]) ',s)
        if not m:return
        with self.lock:
            i=int(m[1])
            if i>=len(self.rows) or (epochs is not None and epochs[i]!=self.epochs[i]):return
            row=self.rows[i]
            rate=re.search(r'frame_rate: (\d+/[1-9]\d*)',s)
            if rate:row['rate']=float(Fraction(rate[1]))
            stamp=re.search(r'pts_time:([0-9.eE+-]+)',s)
            if not stamp:return
            t=float(stamp[1])
            if not math.isfinite(t):return
            prev=row['pts']
            now=time.monotonic()
            if prev is not None and (now-row['at']>2 or t<=prev):
                self._clear_sync()
            # Duplicate timestamps are not progress. Keep the last advance
            # as the watchdog baseline, but accept a new clock after a reset.
            if t == prev:
                row['steady']=now
                if not row.get('duplicates') or now-row['dup']>.25:
                    row.update(dup_start=now,duplicates=0)
                row['dup']=now
                row['duplicates']=row.get('duplicates',0)+1
                return
            if row['first'] is None:
                row['first']=t
                row['first_at']=now
            if prev is not None and row["rate"] and (t-prev)*row['rate']>1.65:
                row['gaps']+=round((t-prev)*row['rate'])-1
            now=time.monotonic()
            if prev is None or now-row['at']>2 or t<=prev or (row['rate'] and (t-prev)*row['rate']>1.65):
                row['steady']=now
            row.update(pts=t,at=now,duplicates=0)
    def stable_since(self,i,start):
        with self.lock:
            row=self.rows[i]
            now=time.monotonic()
            return row['pts'] is not None and now-row['at']<=2 and now-max(start,row['steady'])>=30
    def expired(self):
        with self.lock:
            now=time.monotonic()
            return [i for i,r in enumerate(self.rows)
                    if now-r['at']>(12 if r['pts'] is None else 3)
                    or (r['pts'] is not None and r.get('duplicates',0)>=10
                        and r['dup']-r['dup_start']>=.9 and now-r['dup']<.25)]
    def snapshot(self):
        with self.lock:
            now=time.monotonic()
            ready=all(r['pts'] is not None and r['first'] is not None and now-r['at']<=2 for r in self.rows)
            # Compare elapsed source clocks at a common host observation time.
            # Arrival timing is an estimate, never physical camera calibration.
            times=[r['pts']-r['first']+r['first_at']-r['at'] if ready else None for r in self.rows]
            return [dict(gaps=r['gaps'],ms=round(1000*(t-times[0])) if t!=None and times[0]!=None else None,
                         stale=now-r['at']>2,waiting=r['pts'] is None) for t,r in zip(times,self.rows)]
