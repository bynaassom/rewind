from pathlib import Path
import subprocess as sp,json
r=Path('/tmp/rewind-qa76');source=Path('/Users/naassom/Documents/rewind/qa74/poi.py').read_text().replace("src/'engine'","Path('/tmp/rewind-qa76/engine')").replace("Path('check.py')","Path('/tmp/rewind-qa74/check.py')").replace("Path('poi.json')","Path('/tmp/rewind-qa76/MODE.json')")
results={}
for mode in ('success','expired','timeout','read_error','conversion_error','mandatory'):
 injection=''
 if mode=='expired':injection="\n original=c.late_audio\n def fault(files,folder,deadline):return original(files,folder,c.time.monotonic()-1)\n c.late_audio=fault\n"
 if mode=='timeout':injection="\n def fault(*a,**k):raise sp.TimeoutExpired('late',3)\n c.late_audio=fault\n"
 if mode=='read_error':injection="\n def fault(*a,**k):raise OSError('injected read')\n c.late_audio=fault\n"
 if mode=='conversion_error':injection="\n def fault(*a,**k):raise sp.CalledProcessError(1,'ffmpeg')\n c.late_audio=fault\n"
 if mode=='mandatory':injection="\n def fault(*a,**k):raise ValueError('mandatory anchor')\n c.audio_anchors=fault\n"
 test=source.replace(' result=c.action',injection+' result=c.action').replace('MODE.json',mode+'.json')
 proc=sp.run(['python3','-c',test],capture_output=True,text=True,timeout=30)
 (r/(mode+'.log')).write_text(proc.stdout+proc.stderr)
 if mode=='mandatory':assert proc.returncode!=0 and 'mandatory anchor' in proc.stderr;continue
 assert proc.returncode==0,proc.stderr
 results[mode]=json.loads((r/(mode+'.json')).read_text())
base=results['success']
for mode,report in results.items():
 for cam in 'ABCD':
  assert report[cam]['frames']==450 and report[cam]['samples']==720000
  if cam!='A':assert report[cam]==base[cam]
 if mode!='success':assert max(report['A']['rms'])==0
assert min(base['A']['rms'][2:])>900
(r/'verification.json').write_text(json.dumps(dict(all_four_poi_on_optional_errors=True,mandatory_errors_propagate=True,bcd_identical=True,mono_rms=base['A']['rms'],tone_ms=base['A']['tone_ms']),indent=2))
print((r/'verification.json').read_text())
