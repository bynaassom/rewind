exec(open('/tmp/rewind-qa79/check.py').read().split('res={};old=')[0])
import types
base=types.ModuleType('control');base.__file__='/tmp/rewind-qa77/engine/console.py';exec(compile(Path(base.__file__).read_text(),base.__file__,'exec'),base.__dict__)
def pcm(p):return run(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-f','s16le','-'])
res={}
d=r/'cross';d.mkdir(exist_ok=True)
run(['ffmpeg','-y','-v','error','-f','lavfi','-i','color=black:s=96x64:r=30','-f','lavfi','-i','sine=frequency=880:sample_rate=48000','-t','3','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-f','segment','-segment_time','1',str(d/'%08d.ts')])
continuous=sorted(Path('/tmp/rewind-qa77/continuous').glob('*.ts'));restart=sorted(Path('/tmp/rewind-qa77/restarted').glob('*.ts'))
src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir())
for name,files,previous in [('continuous',continuous,None),('mixed',continuous[:2]+restart[2:],None),('crossing',sorted(d.glob('*.ts')),None),('margin',[src/f'{i:08}.ts' for i in (4,5,6)],src/'00000003.ts'),('return',sorted(Path('/tmp/rewind-qa76/fixture').glob('*.ts')),None)]:
 t=time.monotonic();a=base.capture(files,30,network_audio=True,previous=previous);control=time.monotonic()-t;t=time.monotonic();b=c.capture(files,30,network_audio=True,previous=previous)
 res[name]={'pcm_equal':pcm(a)==pcm(b),'video_equal':video(a)==video(b),'control_seconds':control,'candidate_seconds':time.monotonic()-t,'detected':c.restarted_aac(files,time.monotonic()+3),'events_ms':events(b)}
(r/'extra.json').write_text(json.dumps(res,indent=2));print(res)
