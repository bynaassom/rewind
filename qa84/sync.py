"""Run from a disposable checkout with python3 -B qa84/sync.py."""
import array, hashlib, json, os, subprocess as sp, sys, time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

def run(*args):
    return sp.check_output(['ffmpeg','-v','error','-nostdin',*map(str,args)])

def fixture(root, camera, hz):
    folder = root/camera
    folder.mkdir()
    for i in range(15):
        audio = not (camera=='A' and i<2 or camera=='B' and 5<=i<8)
        args = ['-f','lavfi','-i',r'color=black:s=96x64:r=30,drawbox=c=white:t=fill:enable=lt(mod(t\,1)\,0.1)']
        if audio:
            args += ['-f','lavfi','-i',fr'sine=frequency={hz}:sample_rate=48000,volume=0:enable=gte(mod(t\,1)\,0.1)']
        run(*args,'-t','1','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac',
            '-output_ts_offset',i,'-f','mpegts',folder/f'{i:08}.ts')
    return sorted(folder.glob('*.ts'))

def measure(p, seconds):
    frames = run('-i',p,'-vf','scale=1:1','-pix_fmt','gray','-f','rawvideo','-')
    pcm = run('-i',p,'-ac','1','-ar','48000','-f','s16le','-')
    samples = array.array('h',pcm)
    # FFmpeg 6 can decode the padded final AAC frame past the MP4 duration.
    info = sp.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries',
                            'stream=duration,sample_rate','-of','json',str(p)])
    audio = json.loads(info)['streams'][0]
    assert audio['sample_rate']=='48000' and float(audio['duration'])==seconds
    assert len(frames)==seconds*30 and 0<=len(samples)-seconds*48000<1024
    flash = [i for i,x in enumerate(frames) if x>128 and (not i or frames[i-1]<=128)]
    active = [i for i in range(0,len(samples),48) if max(map(abs,samples[i:i+48]))>500]
    tones = [i//48 for j,i in enumerate(active) if not j or i-active[j-1]>4800]
    return flash, tones, hashlib.sha256(pcm).hexdigest()[:16]

def capture(files, mode, previous=None):
    probe = sp.check_output
    hits = []
    def delayed(cmd,*args,**kwargs):
        if mode in ('timeout','deadline') and any(':packet=codec_type,pts_time,duration_time' in x for x in cmd):
            hits.append(1)
            return probe([sys.executable,'-c','import time; time.sleep(4)'],
                         timeout=kwargs['timeout'] if mode=='deadline' else .05)
        return probe(cmd,*args,**kwargs)
    start = time.monotonic()
    with patch.object(sp,'check_output',delayed):
        p = c.capture(files,30,network_audio=True,previous=previous)
    elapsed = round(time.monotonic()-start,3)
    return measure(p,len(files)),len(hits),elapsed

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    os.environ['REWIND_HOME'] = tmp
    sys.path.insert(0,str(Path.cwd()/'engine'))
    import console as c
    errors = []
    for cam,hz in zip('ABCD',(440,660,880,1100)):
        files = fixture(root,cam,hz)
        expected = [i*1000 for i in range(15) if not (cam=='A' and i<2 or cam=='B' and 5<=i<8)]
        for mode in (('normal','timeout','deadline') if cam=='C' else ('normal','timeout')):
            (flash,tones,digest),hits,elapsed = capture(files,mode)
            assert hits==int(mode!='normal' and cam!='A')
            assert flash==list(range(0,450,30)) and len(tones)==len(expected)
            delta = [a-b for a,b in zip(tones,expected)]
            print(cam,mode,'probe_timeouts',hits,'seconds',elapsed,'pcm',digest,'offset_ms',delta,flush=True)
            # A 48 kHz AAC frame spans 1024 samples. 47 frames exceed
            # one second by 128 samples (2.67 ms) on the concat fallback.
            if max(map(abs,delta))>(3 if hits else 1):
                errors.append((cam,mode))
    folder = root/'continuous'
    folder.mkdir()
    (folder/'fight.json').write_text(json.dumps({'gaps':[],'breaks':{}}))
    run('-f','lavfi','-i','color=black:s=96x64:r=30','-f','lavfi','-i','sine=frequency=880:sample_rate=48000',
        '-t','6','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac','-f','segment','-segment_time','1',folder/'%08d.ts')
    files = sorted(folder.glob('*.ts'))
    assert len(files)==6
    for previous in (None,files[0]):
        normal,_,_ = capture(files[1:],'normal',previous)
        timeout,hits,_ = capture(files[1:],'timeout',previous)
        print('continuous','margin',bool(previous),normal,timeout)
        assert hits==1 and normal==timeout
    assert not errors,errors
