"""Local MPEG-TS: align one white flash and one tone burst per second."""
import os, socket, subprocess as sp, sys, tempfile, time, array
from pathlib import Path

with __import__('contextlib').nullcontext(str(Path(__file__).resolve().parent/'numbered')) as tmp:
    Path(tmp).mkdir(exist_ok=True)
    os.environ['REWIND_HOME']=tmp
    sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
    import console as c
    proto=sys.argv[1] if len(sys.argv)>1 else 'udp'
    mode=sys.argv[2] if len(sys.argv)>2 else 'enabled'
    fps=int(sys.argv[3]) if len(sys.argv)>3 else 30
    assert proto in ('udp','srt') and mode in ('enabled','disabled','missing','drop','outage') and fps in (30,60)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    c.DEVICE=f'{proto}:{port}'
    children=[]
    try:
        c.start(fps,1,1,config=dict(profile='auto',networkAudio0=mode!='disabled'))
        folder=c.buffer.root/c.buffer.current
        time.sleep(.5)
        cmd=['ffmpeg','-v','error','-re','-f','lavfi','-i',
             rf'color=black:s=320x180:r={fps},drawbox=color=white:t=fill:enable=between(mod(t\,1)\,0.4\,0.5)']
        cmd[-1]+=",drawbox=y=140:h=40:c=black:t=fill"+''.join(f",drawbox=x={20*i}:y=140:w=20:h=40:c=white:t=fill:enable='bitand(n,{1<<i})'" for i in range(16))
        if mode!='missing':
            cmd+=['-f','lavfi','-i',r'sine=frequency=880:sample_rate=48000,volume=0:enable=not(between(mod(t\,1)\,0.4\,0.5))']
        cmd+=['-t','9','-c:v','libx264','-preset','ultrafast','-g',str(fps//2),'-c:a','aac','-f','mpegts']
        if mode in ('drop','outage'):
            if proto=='srt':
                # Unpadded low-rate stress case is kept separately reproducible.
                if os.getenv('RW_SPARSE_TS')!='1':cmd+=['-muxrate',os.getenv('RATE','2000000')]
                bridge=sp.Popen(['srt-live-transmit','-c:1316','file://con',f'srt://127.0.0.1:{port}?mode=caller'],stdin=sp.PIPE,bufsize=0,stdout=sp.DEVNULL)
                children.append(bridge)
            # Remove only the AAC PID. Leave PAT, PMT and video timing intact.
            import threading
            sender=sp.Popen(cmd+['-'],stdout=sp.PIPE)
            children.append(sender)
            drops=[]
            original=open(Path(tmp)/'origin.ts','wb'); delivered=open(Path(tmp)/'delivered.ts','wb')
            def relay():
                with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as out:
                    n=0
                    while packet:=sender.stdout.read(188):
                        original.write(packet);original.flush()
                        pid=((packet[1]&31)<<8)|packet[2]
                        if pid==256 and packet[1]&64:n+=1
                        if pid==256 and packet[1]&64 and n%60==0:print("relay",n,round(time.monotonic()-t0,2),flush=True)
                        if pid==257 and fps<=n<(4 if mode=='drop' else 8)*fps:
                            drops.append(n)
                            continue
                        delivered.write(packet);delivered.flush()
                        if proto=='srt':
                            try:bridge.stdin.write(packet)
                            except BrokenPipeError:return
                        else:out.sendto(packet,('127.0.0.1',port))
            thread=threading.Thread(target=relay,daemon=True)
            thread.start()
        elif proto=='srt':
            sender=sp.Popen(cmd+['-'],stdout=sp.PIPE)
            children.append(sender)
            children.append(sp.Popen(['srt-live-transmit','-c:1316','file://con',f'srt://127.0.0.1:{port}?mode=caller'],stdin=sender.stdout,stdout=sp.DEVNULL))
            sender.stdout.close()
        else:
            children.append(sp.Popen(cmd+[f'udp://127.0.0.1:{port}?pkt_size=1316']))
        deadline=time.monotonic()+(6.5 if mode=='outage' else 9)
        t0=time.monotonic();last=-1
        end={'drop':6,'outage':4}.get(mode,3)
        while not (folder/f'{end:08d}.ts').exists():
            count=len(list(folder.glob('*.ts')))
            if count!=last:
                print(round(time.monotonic()-t0,3),count,c.health.rows[0]['pts'],flush=True)
                last=count
            assert time.monotonic()<deadline, list(folder.iterdir())
            time.sleep(.05)
        clip=c.capture([folder/f'{i:08d}.ts' for i in ((2,3) if mode in ('drop','outage') else (1,2))],fps,network_audio=mode!="disabled")
        print('segments',folder,flush=True)
        def decode(*args):
            return sp.check_output(['ffmpeg','-v','error','-xerror','-i',str(clip),*args,'-'])
        v=decode('-vf','crop=iw:100:0:0,scale=1:1','-pix_fmt','gray','-f','rawvideo')
        assert len(v)==2*fps,len(v)
        a=array.array('h',decode('-ac','1','-ar','48000','-f','s16le'))
        assert 96000<=len(a)<97024,len(a)
        if mode=='drop':
            assert drops and not any(a[:48000])
            clip=c.capture([folder/'00000004.ts',folder/'00000005.ts'],fps,network_audio=mode!="disabled")
            recovered=array.array('h',decode('-ac','1','-ar','48000','-f','s16le'))
            print('recovered peak',max(recovered),flush=True)
            video=decode('-vf','crop=iw:100:0:0,scale=1:1','-pix_fmt','gray','-f','rawvideo')
            assert len(video)==fps*2
            for i in range(2):
                flash=next(k for k in range(i*fps,i*fps+fps) if video[k]>180)
                tone=next((k for k in range(i*48000,i*48000+48000) if abs(recovered[k])>500),None)
                print('window',i,'flash',flash,'tone',tone,flush=True)
                if tone is None:continue
                print('offset ms',round(1000*(tone/48000-flash/fps),2))
                # Measured rather than gate diagnostics on sync threshold.
            print('dropped audio packets',len(drops),'tone resumed')
        elif mode=='outage':assert drops and not any(a)
        elif mode in ('disabled','missing'):assert not any(a)
        else:
            for i in range(2):
                flash=next(k for k in range(i*fps,i*fps+fps) if v[k]>180)
                tone=next(k for k in range(i*48000,i*48000+48000) if abs(a[k])>500)
                delta=round((tone/48000-flash/fps)*1000,2)
                print('audio minus video ms',delta)
                assert abs(delta)<=50
        print(proto,mode,len(v),'frames measured',flush=True)
        for count in (2,30):
            started=time.monotonic()
            measured=c.capture([folder/'00000004.ts',folder/'00000005.ts']*(count//2),fps,network_audio=True)
            print('capture seconds',count,time.monotonic()-started,flush=True)

    finally:
        for child in reversed(children):
            if child.poll() is None:child.kill()
            child.wait()
        if 'thread' in locals():thread.join(timeout=1)
        c.stop()
