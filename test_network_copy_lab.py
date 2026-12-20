"""Bench only. Force direct on a known closed-GOP source, never on arbitrary input."""
import os, socket, sys, tempfile, time, subprocess as sp
from pathlib import Path

def hashes(path):
    raw=sp.check_output(['ffmpeg','-v','error','-xerror','-threads','2','-i',path,
                         '-map','0:v:0','-fps_mode','passthrough','-f','framemd5','-'],timeout=15)
    return [r.split(b',')[-1] for r in raw.splitlines() if not r.startswith(b'#')]

with tempfile.TemporaryDirectory() as tmp:
    os.environ['REWIND_HOME']=tmp
    sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
    import console as c
    proto=sys.argv[1]
    assert proto in ('udp','srt')
    with socket.socket(type=socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    src=Path(tmp)/'sample.mp4'
    sp.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=s=1280x720:r=60:d=2',
            '-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',src],check=True)
    reference=hashes(src)
    assert len(reference)==120
    c.DEVICE=f'{proto}:{port}'
    c.resolve=lambda *args:['direct']
    children=[]
    try:
        c.start(60,1,1,config=dict(networkAudio0=True))
        folder=c.buffer.root/c.buffer.current
        time.sleep(.5)
        cmd=['ffmpeg','-v','error','-re','-stream_loop','-1','-i',src,'-f','lavfi',
             '-i','sine=f=880:r=48000','-t','8','-c:v','copy','-c:a','aac','-f','mpegts']
        if proto=='udp':
            children.append(sp.Popen(cmd+[f'udp://127.0.0.1:{port}?pkt_size=1316']))
        else:
            srcproc=sp.Popen(cmd+['-'],stdout=sp.PIPE)
            children.append(srcproc)
            children.append(sp.Popen(['srt-live-transmit','-c:1316','file://con',
                f'srt://127.0.0.1:{port}?mode=caller'],stdin=srcproc.stdout,stdout=sp.DEVNULL))
            srcproc.stdout.close()
        deadline=time.monotonic()+8
        while not (folder/'00000004.ts').exists():
            assert time.monotonic()<deadline
            time.sleep(.05)
        clip=c.capture([folder/'00000002.ts',folder/'00000003.ts'],60,network_audio=True)
        assert hashes(clip)==reference
        assert any(sp.check_output(['ffmpeg','-v','error','-xerror','-i',clip,'-map','0:a:0','-f','s16le','-']))
        print(proto,'120 identical decoded frames, audio present')
    finally:
        for child in reversed(children):
            if child.poll() is None:child.kill()
            child.wait()
        c.stop()
