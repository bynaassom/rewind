import ast, tempfile,sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent/'engine'))
from fightbuffer import Buffer
from health import Health
for name in ('console','health','fightbuffer'):
 ast.parse((Path(__file__).parent/'engine'/f'{name}.py').read_text())
with tempfile.TemporaryDirectory() as d:
 b=Buffer(d);p=b.begin(1,1,60);k=b.current;r=b.runs[k]
 for i in range(5):(p.parent/f'{i:08}.ts').touch()
 assert b.length(k)==4
 r['gaps']=[[4,8]]
 assert b.length(k)==4
 for i in range(7,13):(p.parent/f'{i:08}.ts').touch()
 assert b.length(k)==12
 try:b.window(k,9,3)
 except ValueError:pass
 else:raise AssertionError('gap accepted')
 assert len(b.window(k,12,3)[3])==3
 b.save(k);assert Buffer(d).runs[k]['gaps']==[[4,8]]
h=Health(1);h.reset(0);assert h.rows[0]['pts'] is None
print('PASS gap barrier, recovery, history, health reset, syntax')

from unittest.mock import patch
with patch("health.time.monotonic",return_value=0) as clock:
 h=Health(2)
 def frame(i,t):
  h.line(f'showinfo@rw{i} pts_time:{t}')
 frame(0,10);frame(1,10)
 for n in range(1,5):
  clock.return_value=n
  frame(0,10);frame(1,10+n)
 assert h.expired()==[0] and h.snapshot()[0]['stale']
 frame(0,0)
 assert not h.expired()
 old=h.generations()
 h.reset(0)
 h.line('showinfo@rw0 pts_time:1',old)
 assert h.snapshot()[0]['waiting'] and not h.expired()
 print('PASS frozen timestamp, independent channel, clock reset and stale reader')
 frame(0,1)
 clock.return_value=7
 frame(0,1)
 assert h.expired()==[]
 clock.return_value=7.01
 frame(1,18)
 frame(0,1)
 assert h.expired()==[0]
 frame(0,2)
 assert not h.expired()
print('PASS timeout boundary, duplicate after reset and resumed progress')
