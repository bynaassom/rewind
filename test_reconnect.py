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
