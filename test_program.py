"""Synthetic Full HD capture, concurrent replay and loopback. Requires a packaged Mac app."""
import json,os,subprocess as sp,sys,tempfile,time,socket,threading
from pathlib import Path
# RW_TEST_LIGHT=1 keeps the Full HD source but exercises the default sender.
light=os.getenv("RW_TEST_LIGHT")=="1"
numbered=os.getenv('RW_NUMBERED_NDI')=='1'
if numbered:assert not light and sys.argv[1:]==['NDI']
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
        r=sp.check_output([rt/'ffprobe','-v','error','-select_streams','v:0','-count_packets','-count_frames','-show_entries','stream=width,height,r_frame_rate,nb_read_packets,nb_read_frames','-of','json',path])
        info=json.loads(r)['streams'][0]
        print(info,flush=True)
        assert [info[k] for k in ('width','height','r_frame_rate')]==expected
        return int(info['nb_read_frames'])
    try:
        four=os.getenv("RW_FOUR")=="1"
        if numbered or os.getenv('RW_FOUR_DIRECT')=='1':
            four=True
            import shutil
            files=[root/(x+'.mp4') for x in 'ABCD']
            bars='testsrc2=s=1920x1080:r=60:d=2'
            if numbered:
                bars+=',drawbox=y=500:h=80:c=black:t=fill'+''.join(f",drawbox=x={120*i}:y=500:w=120:h=80:c=white:t=fill:enable='bitand(n+1,{1<<i})'" for i in range(7))
            sp.run([rt/'ffmpeg','-v','error','-f','lavfi','-i',bars,'-c:v','libx264','-threads','2','-preset','ultrafast','-g','30','-bf','0',files[0]],check=True)
            for f in files[1:]:shutil.copyfile(files[0],f)
            extra=dict(zip(['device','second','third','fourth'],['training:'+str(f) for f in files]))
            call('start',profile='direct',fps=60,fullHD=True,fight=1,round=1,**extra)
        else:
            extra=dict(second='',third='',fourth='') if four else {}
            call('start',device='',fps=60,fullHD=True,fight=1,round=1,**extra)
        time.sleep(7 if four else 5.5)
        seen=set()
        def check_take():
            clips=call('mark',size=3)['clips']
            count=4 if four else 1
            names=[Path(c['url']).name for c in clips if c['id'] not in seen]
            seen.update(c['id'] for c in clips)
            assert len(names)==len(set(names))==count,names
            for name in names:
                assert probe(root/"sessao"/name,[1920,1080,"60/1"])==180
            return names[0]
        name=check_take()
        started=time.monotonic()
        initial=call('status')['runs'][0]['seconds']
        for route in sys.argv[1:] or ['OBS','SRT','NDI']:
            children=[]
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            ts=root/(route+'.ts')
            # Save received datagrams directly, without remuxing or truncating
            # the final picture by killing a second encoder.
            arrivals=[]
            done=threading.Event()
            def collect(sock):
                with sock, ts.open('wb') as f:
                    while True:
                        try:
                            packet=sock.recv(65536)
                            arrivals.append(time.monotonic())
                            f.write(packet)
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
                    time.sleep(1.0 if numbered else .5)
                    for attempt in range(2):
                        assert player.poll() is None,"sender exited before discovery"
                        sources=sp.check_output([rt/'rw-ndi'],env=env,text=True,timeout=5)
                        source=next((n for n in sources.splitlines() if 'REWIND PGM' in n),None)
                        if source:break
                        if not attempt:print("NDI discovery retry",flush=True)
                    assert source,"NDI sender missing after two discovery windows"
                    receiver=sp.Popen([rt/'rw-ndi',source,f"{output[0]}x{output[1]}",output[2].split("/")[0]],env=env,stdout=-1)
                    children.append(receiver)
                    # Sample complete BGRA frames at most ten times a second.
                    # A forced receiver shutdown may interrupt its final write.
                    samples=[]; ids=[]; stamps=[]
                    received=[0]
                    def collect_ndi():
                        w,h=output[:2]
                        frame=bytearray(w*h*4)
                        next_sample=0
                        with receiver.stdout as stream:
                            while stream.readinto(frame)==len(frame):
                                received[0]+=1
                                now=time.monotonic()
                                if numbered:
                                    ids.append(sum((frame[(h//2*w+w//32+i*w//16)*4]>128)<<i for i in range(16)))
                                    stamps.append(now)
                                if now<next_sample:continue
                                next_sample=now+.095
                                samples.append(bytes((frame[i]+2*frame[i+1]+frame[i+2])//4
                                    for y in range(h//36,h,h//18)
                                    for i in range(4*(w*y+w//64),4*w*(y+1),4*(w//32))))
                    reader=threading.Thread(target=collect_ndi)
                    reader.start()
                assert player.wait(timeout=18)==0
            finally:
                for child in reversed(children):end(child)
                done.set()
                if reader:reader.join()
            if route=='NDI':
                print("NDI received",received[0],flush=True)
                if numbered:
                    import itertools
                    active=[i for i,n in enumerate(ids) if n]
                    first,last=active[0],active[-1]
                    assert first>0 and last<len(ids)-1
                    seq=[n for n,g in itertools.groupby(ids[first:last+1])]
                    print('NDI unique',len(seq),'peak gap ms',round(1000*max(stamps[i]-stamps[i-1] for i in active),1))
                    assert seq==[(seq[0]-1+i)%120+1 for i in range(180)],seq
                pixels=b''.join(samples)
            else:
                print(route,"peak gap between UDP packets (ms)",round(1000*max(b-a for a,b in zip(arrivals,arrivals[1:])),1),flush=True)
                payload=ts.read_bytes()
                assert len(payload)%188==0 and all(b==0x47 for b in payload[::188]),"MPEG-TS packet alignment"
                assert probe(ts,output)>120
                pixels=sp.check_output([rt/'ffmpeg','-v','error','-xerror','-i',ts,'-vf','fps=10,scale=32:18','-pix_fmt','gray','-f','rawvideo','-'],timeout=8)
            assert len(pixels)>=12*576 and len(pixels)%576==0, "Incomplete samples"
            assert max(pixels)>120 and len(set(pixels[i:i+576] for i in range(0,len(pixels),576)))>5
            frames=[pixels[i:i+576] for i in range(0,len(pixels),576)]
            assert max(frames[-1])<32, "Stop did not return to black"
            edge=max(i for i,f in enumerate(frames) if max(f)>120)
            assert edge<len(frames)-3, "Missing black tail"
            frozen=frames[edge-4:edge+1]
            assert len(frozen)==5 and all(sum(abs(a-b) for a,b in zip(f,frozen[-1]))/576<2 for f in frozen), "Freeze changed"
            print(route,"freeze and stop OK",flush=True)
            assert call('status')['live']
        if four:
            status=call('status')
            seconds=status['runs'][0]['seconds']
            print("four sources: elapsed",round(time.monotonic()-started,2),
                  "capture progress",seconds-initial,"health",status['health'],flush=True)
            assert seconds>initial+3, "capture did not advance"
            check_take()
        call('stop')
    finally:
        p.stdin.close()
        try:p.wait(timeout=6)
        except sp.TimeoutExpired:end(p)
