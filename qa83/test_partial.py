"""Run against a product checkout: python3 qa83/test_partial.py /path/to/rewind"""
import json, os, subprocess, sys, tempfile
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
key = '1'*32

def engine(home, req, warning=''):
    command = [sys.executable, '-B', str(root/'engine/main.py')]
    if warning:
        # Seed an independent recorder warning in this subprocess only.
        command = [sys.executable, '-B', '-c',
            "import sys,runpy; sys.path.insert(0,sys.argv[1]); import console; "
            "console.buffer.warning=sys.argv[2]; runpy.run_module('main',run_name='__main__')",
            str(root/'engine'), warning]
    p = subprocess.run(command,
        input=json.dumps(req)+'\n{"op":"quit"}\n', env=dict(os.environ, REWIND_HOME=str(home)),
        capture_output=True, text=True, timeout=45, check=True)
    return json.loads(p.stdout)

def first_frame(path):
    return subprocess.check_output(['ffmpeg','-v','error','-i',str(path),'-map','0:v',
                                    '-frames:v','1','-f','rawvideo','-pix_fmt','yuv420p','-'])

def exercise(src, home, broken, count=4, absent='', pgm=False, warning=''):
    cameras = 'ABCD'[:count]
    good = [x for x in cameras if x not in broken+absent]
    folder = home/'sessao'/'fight-buffer'/key
    folder.mkdir(parents=True)
    data = dict(fight=1, fps=30, cameras=count, started=1, expires=None,
                rounds=[[0,1]], marks=[], pgm=pgm, simulated=True, lost=[cameras.index(x) for x in absent])
    meta = folder/'fight.json'
    meta.write_text(json.dumps(data))
    for camera in cameras:
        if camera in absent: continue
        for i in range(4):
            dst = folder/f"{'' if camera=='A' else camera}{i:08}.ts"
            dst.write_bytes(b'invalid' if camera in broken else src[camera].read_bytes())
    reply = engine(home,dict(op='mark',key=key,end=3,size=3),warning)
    state = engine(home,dict(op='state'))
    clips = sorted(state['clips'],key=lambda clip:clip['id'])
    marks = json.loads(meta.read_text())['marks']
    print(cameras,'broken',broken or '-', 'absent',absent or '-',
          'saved',[x['name'] for x in clips], 'warning',reply.get('warning'), 'error',bool(reply.get('error')),flush=True)
    assert len(clips)==len(good) and len(list((home/'sessao').glob('*.mp4')))==len(good)
    assert len(list(folder.glob('*.ts')))==4*(count-len(absent))
    assert len(state['angles'])==(count if len(good)==count and count>1 else 0)
    if not good:
        assert reply.get('error') and 'id' not in reply and not marks
        return
    assert sorted(reply['clips'],key=lambda clip:clip['id'])==clips
    assert reply['angles']==state['angles'] and 'markWarning' not in reply
    assert reply['id']==clips[0]['id'] and marks==[[3,reply['id']]]
    for clip, camera in zip(clips,good):
        assert clip['frames']==90 and clip['marker']==89
        assert first_frame(home/'sessao'/Path(clip['url']).name)==first_frame(src[camera])
        if count>1:
            prefix = 'PGM ' if pgm and camera=='A' else ''
            assert clip['name']==prefix+'POI 00:03 '+camera
    if broken or absent:
        missing = ', '.join(x for x in cameras if x not in good)
        expected = 'Replay parcial · sem '+missing
        assert reply['warning']==(expected+' · '+warning if warning else expected)
        assert not state['warning']
    else: assert not reply['warning']

with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    src = {}
    for camera,color in zip('ABCD',('red','green','blue','yellow')):
        src[camera] = base/(camera+'.ts')
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i',f'color=c={color}:s=96x64:r=30',
                        '-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','1',
                        '-c:v','libx264','-threads','1','-g','30','-bf','0','-c:a','aac',
                        '-f','mpegts',str(src[camera])],check=True)
    assert len({first_frame(path) for path in src.values()})==4
    cases = [('',),('C',),('A',),('BD',),('ABC',),('ABCD',),('A',1),('',1),
             ('D',4,'B'),('',4,'C'),('B',2,'',True),('A',3,'',True),
             ('',4,'A',True),('C',4,'',False,'Fonte recuperada')]
    failures = []
    for idx,args in enumerate(cases):
        try:
            exercise(src,base/str(idx),*args)
        except AssertionError as error:
            failures.append(idx+1)
            print('FAIL case',idx+1,'line',error.__traceback__.tb_next.tb_lineno)
    if failures:
        sys.exit(f'Failed cases: {failures} of {len(cases)}')
    print(f'PASS: {len(cases)} cases')
