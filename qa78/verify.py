import subprocess as sp,json,hashlib,array
from pathlib import Path
def raw(path,opts):
    return sp.check_output(['ffmpeg','-v','error','-i',str(path),*opts.split(),'-'])
video='-map 0:v -vf setpts=N/30/TB -fps_mode passthrough -pix_fmt yuv420p -f rawvideo'
report={}
for key,row in json.load(open('results.json')).items():
    if key=="return": continue
    root=Path('/tmp/rewind-qa74')/key[-1] if key.startswith('QA74') else Path('/tmp/rewind-qa77')/key
    files=sorted(root.glob('*.ts'))
    out=row['output']
    frames=raw(out,video)
    assert frames==raw('concat:'+'|'.join(map(str,files)),video)
    size=96*64*3//2
    assert len(frames)==size*30*len(files)
    times=json.loads(sp.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','frame=best_effort_timestamp_time','-of','json',out]))['frames']
    flash=[float(t['best_effort_timestamp_time'])*1000 for i,t in enumerate(times) if frames[i*size]>180 and (not i or frames[(i-1)*size]<80)]
    pcm=array.array('h',raw(out,'-map 0:a -ac 1 -ar 48000 -f s16le'))
    active=[max(map(abs,pcm[i:i+48]))>500 for i in range(0,len(pcm),48)]
    tones=[i for i,on in enumerate(active) if on and (not i or not active[i-1])]
    assert tones==row['events_ms'] and len(flash)==len(tones)==len(files)
    delta=[round(a-b,3) for a,b in zip(tones,flash)]
    report[key]=dict(frames=len(times),sha256=hashlib.sha256(frames).hexdigest(),flash_ms=flash,offset_ms=delta)
    print(key,delta)
Path('verified.json').write_text(json.dumps(report,indent=2))
