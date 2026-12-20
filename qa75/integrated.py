from pathlib import Path
import json
test=Path('../qa74/poi.py').read_text().replace("src/'engine'","Path('/tmp/rewind-qa75/engine')").replace("Path('check.py')","Path('../qa74/check.py')")
exec(test)
baseline=json.loads(Path('../qa74/poi.json').read_text())
assert all(report[k]==baseline[k] for k in 'BCD')
assert max(report['A']['rms'][:2])<1 and report['A']['tone_ms']==list(range(2000,15000,1000)) and min(report['A']['rms'][2:])>500
assert report['A']['flash_frames']==baseline['A']['flash_frames']
fault="""
 original=c.late_audio
 def expired(files,folder,deadline):
  return original(files,folder,c.time.monotonic()-1)
 c.late_audio=expired
 try:c.action(db,'mark',dict(key=key,end=15,size=15))
 except ValueError as e:
  print('Injected expired deadline:',str(e))
  assert 'Prazo' in str(e)
  count=db.db.execute("SELECT count(*) FROM clip WHERE name LIKE 'POI 00:15 %'").fetchone()[0]
  print('Clips saved:',count)
  assert count==0
 else:raise AssertionError('unexpected success')
 db.close()
"""
import subprocess
subprocess.run(['python3','-c',test.split(' result=c.action')[0]+fault],check=True)
