exec(open('test_dual.py').read().split(" p=launch()")[0].replace('with tempfile.TemporaryDirectory() as tmp:', 'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
import sys
p=launch()
try:
 for f,rate in zip(sys.argv[1:],[30,60],strict=True):
  state=do('import',path=str(Path(f).resolve()),fight=1,round=1)
  item=next(x for x in state['clips'] if x['id']==state['id'])
  print(item['fps'],item['frames'])
  assert item['fps']==rate and item['frames']==rate*15
finally:quit()
