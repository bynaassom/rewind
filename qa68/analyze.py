from pathlib import Path
import subprocess as sp,json,array
root=Path.cwd();results={}
for mode in ('base','patched'):
 home=root/mode/'numbered';folder=next((home/'sessao/fight-buffer').iterdir())
 paths=[home/'origin.ts',home/'delivered.ts']+[folder/f'{i:08}.ts' for i in (4,5)]+list((home/'sessao').glob('*.mp4'))
 rows=[]
 for p in paths:
  def dec(args):return sp.check_output(['ffmpeg','-v','quiet','-i',str(p),*args,'-'])
  raw=dec(['-vf','crop=iw:ih*2/9:0:ih*7/9,scale=16:1:flags=neighbor','-pix_fmt','gray','-f','rawvideo'])
  ids=[sum((v>128)<<i for i,v in enumerate(raw[j:j+16])) for j in range(0,len(raw),16)]
  a=array.array('h',dec(['-map','0:a:0','-ac','1','-ar','48000','-f','s16le']))
  active=[i for i in range(0,len(a),480) if max(map(abs,a[i:i+480]),default=0)>500]
  bursts=[]
  for i in active:
   if not bursts or i-bursts[-1][-1]>960:bursts.append([i])
   else:bursts[-1].append(i)
  rows.append(dict(file=str(p),frames=len(ids),ids=ids,audio_seconds=len(a)/48000,bursts_seconds=[[b[0]/48000,(b[-1]+480)/48000] for b in bursts]))
 results[mode]=rows
(root/'analysis.json').write_text(json.dumps(results,indent=2))
for mode,rows in results.items():
 print(mode)
 for r in rows:print(Path(r['file']).name,r['frames'],r['ids'][:2],r['ids'][-2:],r['bursts_seconds'][:10])
