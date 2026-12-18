"""Synthetic Full HD capture, concurrent replay and loopback. Requires a packaged Mac app."""
import json,os,subprocess as sp,sys,tempfile,time,socket,threading
from pathlib import Path
# RW_TEST_LIGHT=1 keeps the Full HD source but exercises the default sender.
light=os.getenv("RW_TEST_LIGHT")=="1"
output=[1280,720,"30/1"] if light else [1920,1080,"60/1"]
rt=Path('REWIND.app/Contents/Resources/runtime').resolve()
if (rt.parent/'engine/console.py').read_bytes()!=Path('engine/console.py').read_bytes():
    raise SystemExit("Rebuild REWIND.app first: packaged capture code differs from engine/console.py")
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    core=Path('Rewind.swift').read_text().split('@main struct Rewind')[0]
    core='\n'.join('let home=URL(fileURLWithPath:"'+tmp+'")' if l.startswith('let home =') else l for l in core.splitlines())
    (root/'Core.swift').write_text(core)
    (root/'runtime').symlink_to(rt)
    sp.run(['swiftc','-suppress-warnings',root/'Core.swift','Extras.swift','Effects.swift','Motion.swift','Inputs.swift','Output.swift','test_program.swift','-o',root/'test'],check=True)
    env=dict(os.environ,REWIND_HOME=tmp,HOME=tmp,PATH=str(rt),PYTHONHOME=str(rt),RW_NDI_GROUP='rewindtest'+str(os.getpid()))
    p=sp.Popen([rt/'python3','-S','-B',rt.parent/'engine/main.py'],env=env,stdin=-1,stdout=-1,text=True)
    def call(op,**args):
        print(json.dumps(dict(op=op,**args)),file=p.stdin,flush=True)
        r=json.loads(p.stdout.readline())
        assert 'error' not in r,r
        return r
    def end(proc):
        if proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=2)
            except sp.TimeoutExpired:proc.kill();proc.wait()
    def probe(path,expected):
        r=sp.check_output([rt/'ffprobe','-v','error','-select_streams','v:0','-count_packets','-show_entries','stream=width,height,r_frame_rate,nb_read_packets','-of','json',path])
        info=json.loads(r)['streams'][0]
        print(info,flush=True)
        assert [info[k] for k in ('width','height','r_frame_rate')]==expected
        return int(info['nb_read_packets'])
    try:
        call('start',device='',fps=60,fullHD=True,fight=1,round=1)
        time.sleep(5.5)
        c=call('mark',size=3)['clips'][0]
        name=Path(c['url']).name
        assert probe(root/"sessao"/name,[1920,1080,"60/1"])==180
        for route in sys.argv[1:] or ['OBS','SRT','NDI']:
            children=[]
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            ts=root/(route+'.ts')
            # Save received datagrams directly, without remuxing or truncating
            # the final picture by killing a second encoder.
            done=threading.Event()
            def collect(sock):
                with sock, ts.open('wb') as f:
                    while True:
                        try:f.write(sock.recv(65536))
                        except socket.timeout:
                            if done.is_set():break
            reader=None
            try:
                if route!='NDI':
                    sink=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
                    sink.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,4194304)
                    sink.bind(('127.0.0.1',19736 if route=='OBS' else 0))
                    sink.settimeout(.25)
                    reader=threading.Thread(target=collect,args=(sink,))
                    reader.start()
                    if route=='SRT':
                        children.append(sp.Popen([rt/'srt-live-transmit','-q','-c:1316',f'srt://127.0.0.1:{port}?mode=listener',f'udp://127.0.0.1:{sink.getsockname()[1]}']))
                time.sleep(.3)
                player=sp.Popen([root/'test',name,rt/'ffmpeg',route,str(port)],env=env)
                children.append(player)
                if route=='NDI':
                    time.sleep(.5)
                    sources=sp.check_output([rt/'rw-ndi'],env=env,text=True,timeout=5)
                    source=next(n for n in sources.splitlines() if 'REWIND PGM' in n)
                    receiver=sp.Popen([rt/'rw-ndi',source,f"{output[0]}x{output[1]}",output[2].split("/")[0]],env=env,stdout=-1)
                    children.append(receiver)
                    raw=sp.check_output([rt/'ffmpeg','-v','error','-f','rawvideo', '-s',f"{output[0]}x{output[1]}",'-pix_fmt','bgra','-i','pipe:0','-frames:v','3','-vf','scale=32:18','-pix_fmt','gray','-f','rawvideo','-'],stdin=receiver.stdout,timeout=5)
                    assert len(raw)==3*32*18 and max(raw)>120
                    print('NDI decoded',flush=True)
                assert player.wait(timeout=18)==0
            finally:
                for child in reversed(children):end(child)
                done.set()
                if reader:reader.join()
            if route!='NDI':
                payload=ts.read_bytes()
                assert len(payload)%188==0 and all(b==0x47 for b in payload[::188]),"MPEG-TS packet alignment"
                assert probe(ts,output)>120
                pixels=sp.check_output([rt/'ffmpeg','-v','error','-xerror','-i',ts,'-vf','fps=10,scale=32:18','-pix_fmt','gray','-f','rawvideo','-'],timeout=8)
                assert max(pixels)>120 and len(set(pixels[i:i+576] for i in range(0,len(pixels),576)))>5
                frames=[pixels[i:i+576] for i in range(0,len(pixels),576)]
                assert max(frames[-1])<32, "Stop did not return to black"
                edge=max(i for i,f in enumerate(frames) if max(f)>120)
                assert edge<len(frames)-3, "Missing black tail"
                frozen=frames[edge-4:edge+1]
                assert len(frozen)==5 and all(sum(abs(a-b) for a,b in zip(f,frozen[-1]))/576<2 for f in frozen), "Freeze changed"
                print(route,"freeze and stop OK",flush=True)
            assert call('status')['live']
        call('stop')
    finally:
        p.stdin.close()
        try:p.wait(timeout=6)
        except sp.TimeoutExpired:end(p)
