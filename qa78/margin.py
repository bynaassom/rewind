exec(open('/tmp/rewind-qa78/check.py').read().split('res={};old=')[0])
import types
base=types.ModuleType('control');base.__file__='/tmp/rewind-qa77/engine/console.py';exec(compile(Path(base.__file__).read_text(),base.__file__,'exec'),base.__dict__)
src=next(Path('/tmp/rewind-qa69/session/sessao/fight-buffer').iterdir());files=[src/f'{i:08}.ts' for i in (4,5,6)]
a=base.capture(files,30,network_audio=True,previous=src/'00000003.ts');b=c.capture(files,30,network_audio=True,previous=src/'00000003.ts')
def pcm(p):return run(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-f','s16le','-'])
result={'margin_pcm_equal':pcm(a)==pcm(b),'margin_video_equal':video(a)==video(b),'events_ms':events(b)}
(r/'margin.json').write_text(json.dumps(result,indent=2));print(result)
