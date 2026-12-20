exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
import shutil,sys
shutil.copytree(root/'engine',Path(tmp)/'engine')
root=Path(tmp)
sys.path.insert(0,str(root/'engine'))
from calibration import transition
for scene in ([100]*120,([10]*30+[200]*30)*2):
 try:transition(scene)
 except ValueError:pass
 else:raise AssertionError('ambiguous')
# Replace only the generator with four delayed slates, exercise physical linkage path.
f=root/'engine/console.py'
s=f.read_text().replace('testsrc2=size={width}x{height}:rate={fps}',r'color=black:size=320x180:rate={fps},drawbox=color=white:t=fill:enable=gte(n\\,{[90,96,87,99][i]})').replace('simulated=not any(devices)','simulated=False')
assert "drawbox=color=white" in s, "synthetic capture generator changed"
f.write_text(s)
p=launch()
try:
 key=do('start',device='',second='',third='',fourth='',fps=30,fight=1,round=1)['current']
 time.sleep(6.4)
 r=do('measure',key=key)['runs'][0]
 print(r['candidate'])
 assert r['candidate']==[0,6,-3,9] and not r.get('sync')
 do('apply_sync',key=key)
 before=do('status')['runs'][0]['seconds']
 r=do('mark',size=3)
 print(r['angles'],before,r['runs'][0]['seconds'])
 assert [a['offset'] for a in r['angles']]==[0,-12,6,-18]
 assert r['runs'][0]['seconds']>before
 do('clear_sync',key=key)
 do('stop')
finally:quit()
