"""Mede intervalos na entrada, antes da conversão para a taxa da gravação."""
import re, threading,time
from fractions import Fraction
class Health:
    def __init__(self,count):
        self.rows=[dict(rate=0,pts=None,first=None,gaps=0,at=time.monotonic()) for _ in range(count)]
        self.lock=threading.Lock()
    def reset(self,i):
        with self.lock:
            self.rows[i].update(pts=None,first=None,at=time.monotonic())
    def read(self,pipe):
        with pipe:
            for data in pipe:
                if b'showinfo@rw' in data:self.line(data.decode('ascii','ignore'))
    def line(self,s):
        m=re.search(r'showinfo@rw([0-3]) ',s)
        if not m:return
        with self.lock:
            row=self.rows[int(m[1])]
            rate=re.search(r'frame_rate: (\d+/[1-9]\d*)',s)
            if rate:row['rate']=float(Fraction(rate[1]))
            stamp=re.search(r'pts_time:([0-9.eE+-]+)',s)
            if not stamp:return
            t=float(stamp[1])
            prev=row['pts']
            if prev is None:row['first']=t
            elif row['rate'] and (t-prev)*row['rate']>1.65:
                row['gaps']+=round((t-prev)*row['rate'])-1
            now=time.monotonic()
            if prev is None or now-row['at']>2 or t<=prev or (row['rate'] and (t-prev)*row['rate']>1.65):
                row['steady']=now
            row.update(pts=t,at=now)
    def stable_since(self,i,start):
        with self.lock:
            row=self.rows[i]
            now=time.monotonic()
            return row['pts'] is not None and now-row['at']<=2 and now-max(start,row['steady'])>=30
    def expired(self):
        with self.lock:
            return [i for i,r in enumerate(self.rows) if time.monotonic()-r['at']>(12 if r['pts'] is None else 3)]
    def snapshot(self):
        with self.lock:
            times=[r['pts']-r['first'] if r['pts'] is not None else None for r in self.rows]
            return [dict(gaps=r['gaps'],ms=round(1000*(t-times[0])) if t!=None and times[0]!=None else None,
                         stale=time.monotonic()-r['at']>2,waiting=t is None) for t,r in zip(times,self.rows)]
