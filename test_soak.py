"""Synthetic soak. Run from the packaged bench: python3 /path/test_soak.py.
Default 30 seconds. Longer runs require explicit --seconds. Never uses OBS port 19736.
Only private temporary files are removed. Rotating JSONL evidence survives cleanup.
A 250 ms watchdog enforces free-space/budget aborts; this is not an OS disk quota.
Sender counters per replay. UDP validates TS datagrams only, not display or audio sync.
"""
import signal,re
import argparse,json,os,selectors,shutil,socket,subprocess as sp,tempfile,time,threading,logging,logging.handlers
from collections import deque
from pathlib import Path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--route',choices=['OBS','NDI'],default='OBS')
    ap.add_argument('--logs',default=None,help='New directory; bounded rotating logs (8 MiB total)')
    ap.add_argument('--seconds',type=float,default=30)
    ap.add_argument('--interval',type=float,default=60)
    a=ap.parse_args()
    if a.seconds<=0 or a.interval<10: ap.error('seconds > 0; interval >= 10')
    bench=Path.cwd(); rt=bench/'REWIND.app/Contents/Resources/runtime'
    assert (rt/'python3').is_file(),rt
    logs=Path(a.logs) if a.logs else Path(tempfile.mkdtemp(prefix='rewind-soak-evidence-'))
    if a.logs: logs.mkdir(exist_ok=False)
    logger=logging.getLogger('soak');logger.setLevel(logging.INFO)
    handler=logging.handlers.RotatingFileHandler(logs/'events.jsonl',maxBytes=2*1024**2,backupCount=3)
    logger.addHandler(handler)
    print('Evidence:',logs,flush=True)
    def log(**row): logger.info(json.dumps(dict(time=time.time(),**row)))
    totals=dict(route=a.route,replays=0,missed=0,late=0,full=0,clips=0,max_offset_ms=0,
                gaps=[0]*4,stale_samples=0,peak_private_bytes=0)
    def summary():
        staging=logs/'summary.tmp'
        staging.write_text(json.dumps(totals))
        staging.replace(logs/'summary.json')
    def record_replay():
        lines=list(replay_lines)
        if a.route=='OBS':
            log(datagrams=packets[0],malformed=packets[1])
            if packets[0]<10 or packets[1]:raise RuntimeError('UDP transport failure')
            totals['datagrams']=totals.get('datagrams',0)+packets[0]
        log(replay_exit=replay.returncode,replay_metrics=lines)
        match=re.search(r'play late (\d+) play full (\d+)', '\n'.join(lines))
        if replay.returncode or not match:raise RuntimeError('Replay failed or missing metrics')
        late,full=map(int,match.groups())
        totals['replays']+=1
        totals['late']+=late
        totals['full']+=full
        totals['missed']+=late+full
        summary()
    def end(p):
        if p and p.poll() is None:
            os.killpg(p.pid,signal.SIGTERM)
            try:p.wait(timeout=4)
            except sp.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
    with tempfile.TemporaryDirectory(prefix='rewind-soak-') as tmp:
        root=Path(tmp); engine=None; replay=None
        halted=threading.Event(); faults=[]; replay_lines=deque(maxlen=24); replay_reader=None
        def drain(stream):
            with stream:
                for line in stream:
                    replay_lines.append(line[:2048].rstrip())
        def guard():
            free=shutil.disk_usage(root).free
            if free<8*1024**3: raise RuntimeError('Free disk below 8 GiB')
            used=0
            for p in root.rglob('*'):
                try:
                    if p.is_file() and not p.is_symlink(): used+=p.stat().st_size
                except FileNotFoundError: pass
            if used>2*1024**3: raise RuntimeError('Private disk budget exceeded 2 GiB')
            return free,used
        guard()
        def watchdog():
            while not halted.wait(.25):
                try: guard()
                except Exception as exc:
                    faults.append(str(exc));log(abort=str(exc))
                    end(replay);end(engine);return
        watcher=threading.Thread(target=watchdog,daemon=True);watcher.start()
        core=(bench/'Rewind.swift').read_text().split('@main struct Rewind')[0]
        core='\n'.join('let home=URL(fileURLWithPath:"'+tmp+'")' if l.startswith('let home =') else l for l in core.splitlines())
        (root/'Core.swift').write_text(core); (root/'runtime').symlink_to(rt)
        for f in ['Extras.swift','Effects.swift','Motion.swift','Inputs.swift','Output.swift','test_program.swift']: shutil.copyfile(bench/f,root/f)
        # Bind a private port before compiling the isolated test copy.
        sink=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        sink.bind(('127.0.0.1',0));sink.settimeout(.5)
        port=sink.getsockname()[1]
        output=root/'Output.swift'
        source=output.read_text()
        assert 'udp://127.0.0.1:19736?' in source
        output.write_text(source.replace('udp://127.0.0.1:19736?',f'udp://127.0.0.1:{port}?'))
        packets=[0,0]
        def receive():
            while not halted.is_set():
                try:data=sink.recv(65536)
                except socket.timeout:continue
                packets[0]+=1
                if len(data)%188 or any(b!=71 for b in data[::188]):packets[1]+=1
        receiver=threading.Thread(target=receive,daemon=True)
        receiver.start()
        sp.run(['swiftc','-suppress-warnings',str(root/'Core.swift'),*[str(root/f) for f in ['Extras.swift','Effects.swift','Motion.swift','Inputs.swift','Output.swift','test_program.swift']],'-o',str(root/'player')],check=True)
        env=dict(os.environ,HOME=tmp,REWIND_HOME=tmp,PATH=str(rt),PYTHONHOME=str(rt),RW_NDI_GROUP='soak'+str(os.getpid()))
        try:
            engine=sp.Popen([rt/'python3','-S','-B',rt.parent/'engine/main.py'],env=env,start_new_session=True,stdin=sp.PIPE,stdout=sp.PIPE,text=True)
            sel=selectors.DefaultSelector();sel.register(engine.stdout,selectors.EVENT_READ)
            def call(op,**kw):
                engine.stdin.write(json.dumps(dict(op=op,**kw))+'\n');engine.stdin.flush()
                if not sel.select(40):raise RuntimeError('Engine response timeout')
                row=json.loads(engine.stdout.readline())
                if 'error' in row:raise RuntimeError(row)
                return row
            call('start',device='',second='',third='',fourth='',fps=60,fullHD=True,fight=1,round=1)
            started=time.monotonic();next_take=started+8;last=-1;last_progress=started
            while time.monotonic()-started<a.seconds:
                free,used=guard(); status=call('status');now=time.monotonic()
                seconds=status['runs'][0]['seconds']
                if seconds>last:last_progress=now
                if seconds<last or now-last_progress>15:raise RuntimeError('Capture stalled or regressed')
                last=seconds
                if len(status['health'])!=4 or not status['live']:raise RuntimeError('Capture unavailable')
                totals.update(elapsed=now-started,progress=seconds,peak_private_bytes=max(used,totals['peak_private_bytes']))
                for i,row in enumerate(status['health']):
                    totals['gaps'][i]=max(totals['gaps'][i],row['gaps'])
                    totals['max_offset_ms']=max(totals['max_offset_ms'],abs(row['ms'] or 0))
                    if now-started>8 and (row['stale'] or row['waiting']):totals['stale_samples']+=1
                summary()
                if replay and now-replay_start>35:raise RuntimeError('Replay stalled')
                # Keep 30 closed segments per camera, plus the active tail.
                for folder in (root/'sessao/fight-buffer').iterdir():
                    if folder.is_dir():
                        for f in folder.glob('*.ts'):
                            n=f.stem.lstrip('BCD')
                            if n.isdigit() and int(n)<seconds-30:f.unlink()
                if replay and replay.poll() is not None:
                    if replay_reader: replay_reader.join(timeout=2)
                    record_replay()
                    if replay.returncode:raise RuntimeError('Replay failed')
                    replay=None
                if faults: raise RuntimeError(faults[0])
                if now>=next_take and replay is None:
                    clips=call('mark',size=3)['clips'];fresh=clips[-4:]
                    assert len(fresh)==4
                    for c in fresh:
                        path=root/'sessao'/Path(c['url']).name
                        info=json.loads(sp.check_output([rt/'ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=width,height,nb_read_frames,r_frame_rate','-of','json',path],timeout=15))['streams'][0]
                        assert [info[k] for k in ['width','height','nb_read_frames','r_frame_rate']]==[1920,1080,'180','60/1'],info
                    packets[:]=[0,0]
                    totals['clips']+=4
                    replay_start=time.monotonic()
                    replay_lines.clear()
                    replay=sp.Popen([root/'player',Path(fresh[0]['url']).name,rt/'ffmpeg',a.route,str(port)],env=env,start_new_session=True,stdout=sp.PIPE,stderr=sp.STDOUT,text=True)
                    replay_reader=threading.Thread(target=drain,args=(replay.stdout,),daemon=True);replay_reader.start()
                    next_take=now+a.interval
                    # Retain only current replay clip; catalogue is private and never reloaded.
                    keep=Path(fresh[0]['url']).name
                    for f in (root/'sessao').glob('*.mp4'):
                        if f.name!=keep:f.unlink()
                log(seconds=seconds,health=status['health'],free_bytes=free,private_bytes=used)
                time.sleep(1)
            if replay:
                try: replay.wait(timeout=20)
                except sp.TimeoutExpired: raise RuntimeError('Replay completion timeout')
                replay_reader.join(timeout=2)
                record_replay()
                if replay.returncode: raise RuntimeError('Replay failed')
            if faults: raise RuntimeError(faults[0])
            call('stop');totals.update(result='completed',elapsed=time.monotonic()-started);summary();log(**totals)
        finally:
            halted.set();receiver.join(timeout=1);sink.close()
            end(replay)
            if engine:
                engine.stdin.close();end(engine)
            watcher.join(timeout=5)
            handler.close()

if __name__=='__main__':main()
