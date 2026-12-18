"""End-to-end packaged GPU export on Mac. Requires hardware and a recent FFmpeg."""
import hashlib
import json
import subprocess as sp
import tempfile
from pathlib import Path

runtime = Path('REWIND.app/Contents/Resources/runtime').resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    source = root / 'Câmera A.mp4'
    target = root / 'Câmera A-RWND.mp4'
    sp.run([runtime/'ffmpeg', '-v', 'error', '-f', 'lavfi', '-i',
            'testsrc2=size=640x360:rate=30:duration=6', '-c:v', 'libx264', source], check=True)
    digest = lambda p: hashlib.sha256(p.read_bytes()).digest()
    original = digest(source)
    def run(path):
        return sp.run([runtime/'rwnd','--gpu',path],text=True,capture_output=True,timeout=90)
    job = run(source)
    assert job.returncode == 0 and 'GPU Metal' in job.stdout, job
    print(job.stdout)
    info = json.loads(sp.check_output([runtime/'ffprobe','-v','error','-count_frames',
        '-show_entries','stream=width,height,r_frame_rate,nb_read_frames,duration,start_time',
        '-of','json',target]))['streams']
    print(info)
    assert len(info)==1 and int(info[0]['nb_read_frames'])==300
    assert (info[0]['width'],info[0]['height'],info[0]['r_frame_rate'])==(1280,720,'30/1')
    assert abs(float(info[0]['duration'])-10)<.001 and float(info[0]['start_time'])==0
    hd = root / 'Full HD.mp4'
    sp.run([runtime/'ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=640x360:rate=60:duration=6','-c:v','libx264',hd],check=True)
    sp.run([runtime/'rwnd','--gpu-hd',hd],check=True,timeout=90)
    hdinfo = json.loads(sp.check_output([runtime/'ffprobe','-v','error','-count_frames',
        '-show_entries','stream=width,height,r_frame_rate,nb_read_frames,duration','-of','json',root/'Full HD-RWND.mp4']))['streams'][0]
    print(hdinfo)
    assert [hdinfo[k] for k in ('width','height','r_frame_rate','nb_read_frames')]==[1920,1080,'60/1','600']
    assert abs(float(hdinfo['duration'])-10)<.001
    marked = root / 'Câmera A-RWND-5500ms.mp4'
    def mark(ms):
        return sp.run([runtime/'rwnd','--gpu-at',source,str(ms)],timeout=60)
    assert mark(5500).returncode==0
    assert sp.check_output([runtime/'ffprobe','-v','error','-count_frames','-show_entries',
        'stream=nb_read_frames','-of','csv=p=0',marked]).strip()==b'300'
    assert mark(5500).returncode and mark(4900).returncode and mark(9700).returncode
    assert not (root/'Câmera A-RWND-9700ms.mp4').exists()
    saved = digest(target)
    assert run(source).returncode and digest(source)==original and digest(target)==saved
    bad = root / 'invalid.mp4'
    bad.write_bytes(b'invalid')
    assert run(bad).returncode and not (root/'invalid-RWND.mp4').exists()
    assert not list(root.glob('*.part.mp4'))
    print('PASS duration, geometry, original, duplicate and failed export')
