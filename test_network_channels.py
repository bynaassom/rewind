"""Two simultaneous loopback feeds, swapped audio selection on a second run."""
import array, socket, subprocess as sp, sys, time
from pathlib import Path

exec(Path('test_dual.py').read_text().split(" p=launch()")[0].replace(
    'with tempfile.TemporaryDirectory() as tmp:',
    'tmpdir=tempfile.TemporaryDirectory()\ntmp=tmpdir.name\nif True:'))
with socket.socket(type=socket.SOCK_DGRAM) as a, socket.socket(type=socket.SOCK_DGRAM) as b:
    for sock in (a,b):sock.bind(('127.0.0.1',0))
    ports=[sock.getsockname()[1] for sock in (a,b)]
p=launch()
children=[]
try:
    selected=int(sys.argv[1])
    assert selected in (0,1)
    do('start',device=f'udp:{ports[0]}',second=f'srt:{ports[1]}',fps=60,fight=1,round=1,
       networkAudio0=selected==0,networkAudio1=selected==1,profile='auto')
    time.sleep(.6)
    for i,port in enumerate(ports):
        cmd=[rt+'/ffmpeg','-nostdin','-v','error','-re','-f','lavfi','-i',
             'color=s=320x180:r=60','-f','lavfi','-i',f'sine=f={440*(i+1)}:r=48000',
             '-t','10','-c:v','libx264','-preset','ultrafast','-g','30','-c:a','aac',
             '-muxrate','2000000','-f','mpegts']
        if not i:children.append(sp.Popen(cmd+[f'udp://127.0.0.1:{port}?pkt_size=1316']))
        else:
            source=sp.Popen(cmd+['-'],stdout=sp.PIPE)
            children.append(source)
            children.append(sp.Popen([rt+'/srt-live-transmit','-c:1316','file://con',
                f'srt://127.0.0.1:{port}?mode=caller'],stdin=source.stdout,stdout=sp.DEVNULL))
            source.stdout.close()
    time.sleep(6)
    state=do('status')
    print(state['health'])
    clips=do('mark',size=3)['clips']
    assert len(clips)==2 and {c['name'][-1] for c in clips}=={'A','B'}
    for clip in clips:
        path=Path(tmp)/'sessao'/Path(clip['url']).name
        frames=sp.check_output([rt+'/ffprobe','-v','error','-select_streams','v:0',
            '-count_frames','-show_entries','stream=nb_read_frames','-of','csv=p=0',path])
        assert int(frames)==180
        audio=array.array('h',sp.check_output([rt+'/ffmpeg','-v','error','-xerror','-i',path,
            '-ac','1','-ar','48000','-f','s16le','-']))
        assert 144000<=len(audio)<145024
        print(clip['name'],max(audio))
        if clip['name'].endswith('AB'[selected]):
            mid=audio[48000:96000]
            hz=sum(a<=0<b for a,b in zip(mid,mid[1:]))
            assert abs(hz-440*(1+selected))<5,hz
        else:assert not any(audio)
    do('stop')
finally:
    for child in reversed(children):
        if child.poll() is None:child.kill()
        child.wait()
    quit()
