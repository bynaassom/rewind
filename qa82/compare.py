exec(open('/tmp/rewind-qa82/check.py').read().split('res={};old=')[0])
import types
b=types.ModuleType('baseline');b.__file__='/tmp/rewind-qa81/engine/console.py';exec(compile(Path(b.__file__).read_text(),b.__file__,'exec'),b.__dict__)
d=r/'continuous';d.mkdir(exist_ok=True)
run(['ffmpeg','-y','-v','error','-f','lavfi','-i','color=black:s=96x64:r=30','-f','lavfi','-i','sine=frequency=880:sample_rate=48000','-t','15','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-f','segment','-segment_time','1',str(d/'%08d.ts')])
def pcm(p):return run(['ffmpeg','-v','error','-i',str(p),'-map','0:a','-f','s16le','-'])
res={}
for name,files in [('continuous',sorted(d.glob('*.ts'))),('restarted',sorted(Path('/tmp/rewind-qa74/C').glob('*.ts')))]:
 outputs=[];times=[]
 for m in [b,c]:
  t=time.monotonic();outputs.append(m.capture(files,30,network_audio=True));times.append(time.monotonic()-t)
 res[name]={'capture_seconds':times,'pcm_equal':pcm(outputs[0])==pcm(outputs[1]),'video_equal':video(outputs[0])==video(outputs[1])}
(r/'comparison.json').write_text(json.dumps(res,indent=2));print(res)
