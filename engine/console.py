"""Bancada local com captura sintética. Execute python3 console.py."""
from fightbuffer import Buffer, restart_index
from health import Health
from profiles import resolve
health=Health(0)

from backend import angles
from network import launch, check_inputs
import sys, os, time, json, re, shutil, subprocess, threading, uuid

from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from backend.catalog import Catalog
from replay import analisar, exportar_sequencia

ROOT = Path(__file__).resolve().parent
base = Path(os.environ.get('REWIND_HOME',ROOT)).resolve(strict=True)
DATA = base / 'sessao'
DATA.mkdir(exist_ok=True)
PORT = int(os.getenv('REWIND_PORT','8786'))
HOST = f'127.0.0.1:{PORT}'
DEVICE = ''
AUDIO = ''
SOURCE = ('AV '+DEVICE+' · '+('áudio '+AUDIO if AUDIO else 'sem áudio')) if DEVICE else 'sintética'
if DEVICE and (not DEVICE.isdecimal() or (AUDIO and not AUDIO.isdecimal())):
    raise ValueError('Confira a entrada ou porta UDP/SRT (1024–65535, exceto 19736)')
lock = threading.Lock()
proc = None
buffer = Buffer(DATA/'fight-buffer')
def guard():
    maintenance=time.monotonic()+2
    while True:
        time.sleep(.15)
        with lock:
            try:
                if proc:
                    proc.expire(health.expired())
                due=time.monotonic()>=maintenance
                if due and proc and shutil.disk_usage(DATA).free<3_000_000_000:
                    buffer.warning='Captura interrompida · verifique a fonte e o espaço livre'
                    stop()
                if proc and buffer.current:
                    run=buffer.runs[buffer.current]
                    proc.reconnect(run)
                    lost=[i for i,p in enumerate(proc.children) if p.poll() is not None or i in proc.pending]
                    if lost!=run.get('lost',[]):
                        run['lost']=lost
                        run.pop('candidate',None);run.pop('sync',None)
                        buffer.warning=('Sem '+', '.join('ABCD'[i] for i in lost)+' · até 3 tentativas por fonte') if lost else 'Fonte recuperada · recalibre os ângulos'
                        buffer.save(buffer.current)
                    if proc.poll() is not None and all(n>=3 for n in proc.attempts):
                        buffer.warning='Sem fontes após 3 tentativas · reinicie a captura'
                        stop()
                if due:
                    maintenance=time.monotonic()+2
                    buffer.clean(time.time())
            except (OSError,subprocess.TimeoutExpired) as e:
                buffer.warning=str(e)


monitor=None
class Recorders:
    def __init__(self): self.children=[]; self.pending={}; self.recovered={}; self.terminating={}
    def expire(self,indices):
        now=time.monotonic()
        for i in set(indices) | set(self.terminating):
            child=self.children[i]
            pending=self.terminating.get(i)
            if pending and pending[0] is not child:
                self.terminating.pop(i,None)
                if i not in indices:continue
                pending=None
            if child.poll() is not None:
                self.terminating.pop(i,None)
            elif pending is None:
                child.terminate()
                self.terminating[i]=(child,now+1)
            elif now>=pending[1]:
                child.kill()
    def reconnect(self,run):
        now=time.monotonic()
        for i,child in enumerate(self.children):
            folder=buffer.root/buffer.current
            prefix=['','B','C','D'][i]
            if child.poll() is None:
                if i in self.pending and (folder/f"{prefix}{self.pending[i]+1:08}.ts").exists():
                    self.pending.pop(i)
                    self.recovered[i]=now
                # Re-arm only after sustained healthy input, never on launch.
                if i in self.recovered and now-self.recovered[i]>=30:
                    if health.stable_since(i,self.recovered[i]):
                        self.attempts[i]=0
                        self.retry[i]=0
                        self.recovered.pop(i)
                continue
            self.recovered.pop(i,None)
            self.pending.pop(i,None)
            if self.attempts[i]>=3 or now<self.retry[i]: continue
            self.attempts[i]+=1; self.retry[i]=now+5
            dev=self.devices[i]
            if dev.isdecimal():
                current=devices_list()
                if current.get(dev)!=self.names.get(dev) or list(current.values()).count(self.names.get(dev))!=1: continue
            before=buffer.length(buffer.current)
            at=restart_index(folder,before)
            command=list(self.commands[i]); command.insert(1,'-y'); pos=command.index('-segment_time')
            command[pos:pos]=['-segment_start_number',str(at)]
            health.reset(i)
            try:
                replacement=launch(command,stderr=subprocess.PIPE)
            except (OSError,ValueError) as exc:
                buffer.warning=f"Falha ao reconectar {'ABCD'[i]} · {exc}"
                continue
            run.setdefault('breaks',{}).setdefault(str(i),[]).append([before,at])
            self.pending[i]=at
            run['simulated']=False
            self.terminating.pop(i,None)
            self.children[i]=replacement
            threading.Thread(target=health.read,args=(replacement.stderr,health.generations()),daemon=True).start()
            buffer.save(buffer.current)
    def poll(self):
        return None if any(p.poll() is None for p in self.children) else 1
    def terminate(self):
        for p in self.children:p.terminate()
    def wait(self,timeout=None):
        for p in self.children:p.wait(timeout=timeout)
    def kill(self):
        for p in self.children:p.kill()

def devices_list():
    result=subprocess.run(['ffmpeg','-hide_banner','-f','avfoundation','-list_devices','true','-i',''],capture_output=True,text=True,timeout=8)
    rows=result.stderr.split('AVFoundation video devices:')[-1].split('AVFoundation audio devices:')[0]
    return {i:name.strip() for i,name in re.findall(r'\] \[(\d+)\] (.+)',rows) if not name.startswith('Capture screen')}

def stop():
    global monitor
    if monitor:
        monitor.terminate()
        try: monitor.wait(timeout=3)
        except subprocess.TimeoutExpired: monitor.kill();monitor.wait()
        monitor=None
    global proc
    if proc:
        proc.terminate()
        try:proc.wait(timeout=3)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
        proc = None
    buffer.current = None

source_fps = 60

TRAINING_INPUT = ['-protocol_whitelist','file','-format_whitelist','mov,matroska,mxf,mpegts']

def training_files(devices, config):
    if not any(isinstance(x,str) and x.startswith('training:') for x in devices):
        return []
    if len(devices)>4 or config.get('route')=='Multiview' or not all(
            isinstance(x,str) and x.startswith('training:/') for x in devices):
        raise ValueError('No treino, use apenas vídeos locais como câmeras.')
    files=[]
    for dev in devices:
        path=Path(dev[len('training:'):])
        try:
            if path.suffix.lower() not in ('.mp4','.mov','.m4v','.mkv','.mxf','.ts') or not path.is_file():
                raise ValueError()
            if any(path.samefile(other) for other in files):
                raise FileExistsError()
            # Reject audio-only files and unreadable first frames before opening a run.
            subprocess.run(['ffmpeg','-nostdin','-v','error','-abort_on','empty_output',
                            *TRAINING_INPUT,'-i',str(path),'-map','0:V:0','-frames:v','1',
                            '-f','null','-'],check=True,timeout=5,stderr=subprocess.DEVNULL)
        except FileExistsError:
            raise ValueError('Escolha vídeos diferentes para cada câmera.')
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            raise ValueError(f'Não foi possível abrir {path.name} para treino.') from exc
        files.append(path)
    return files

def start(fps,fight,number,second=None,config=None,third=None,fourth=None):
    global proc, source_fps, health
    if type(fps) is not int or fps not in (30,60):
        raise ValueError('Fonte deve ser 30 ou 60 fps')
    if proc and proc.poll() is None:
        return
    stop()
    source_fps = fps
    if shutil.disk_usage(DATA).free<3_200_000_000:
        raise ValueError('Necessário ao menos 3,2 GB livres')
    optional=[second,third,fourth]
    if any(optional[i] is not None and any(x is None for x in optional[:i]) for i in range(3)):
        raise ValueError('Câmeras devem ser contíguas')
    devices=[DEVICE]+[x for x in optional if x is not None]
    def udp(x):
        return isinstance(x,str) and re.fullmatch(r'(?:udp|srt):[1-9][0-9]{3,4}',x) and 1024<=int(x[4:])<=65535 and x[4:]!='19736'
    if "ndi:" in devices:raise ValueError("Use Buscar NDI e selecione a fonte")
    training=training_files(devices,config or {})
    if not training and any(not isinstance(x,str) or (x and not x.isdecimal() and not udp(x) and not re.fullmatch(r"ndi:[^\x00-\x1f]{1,512}",x)) for x in devices):
        raise ValueError('Confira a entrada ou porta UDP/SRT (1024–65535, exceto 19736)')
    if any(x.startswith("ndi:") for x in devices) and not Path("/usr/local/lib/libndi.dylib").is_file():
        raise ValueError("Instale o runtime NDI para Mac e busque a fonte novamente")
    check_inputs(devices)
    real=[x for x in devices if x]
    if len(real)!=len(set(x[4:] if udp(x) else 'cam'+x for x in real)):
        raise ValueError('Selecione entradas diferentes')
    global monitor
    config=config or {}
    width,height=(1920,1080) if config.get("fullHD") is True else (1280,720)
    names=devices_list() if any(x.isdecimal() for x in devices) else {}
    if any(x.isdecimal() and (x not in names or names[x]!=config.get('names',{}).get(x)) for x in devices):
        raise ValueError('Dispositivo mudou. Atualize a lista e selecione novamente.')
    if config.get('route')=='Multiview' and len(devices)!=2:
        raise ValueError('Multiview exige exatamente duas câmeras')
    only=config.get('route')=='Multiview'
    if DEVICE and DEVICE==second:
        raise ValueError('Selecione entradas diferentes')
    plans=resolve(config,training,1 if only else len(devices),width,height,fps)
    config=dict(config,intra=plans[0]=='intra')
    target=buffer.begin(fight,number,fps)
    def source(i,dev):
        size=config.get('size'+str(i),'1280x720')
        rate=config.get('rate'+str(i),str(fps))
        if size not in ('1280x720','1920x1080') or rate not in ('25','30','50','60','30000/1001','60000/1001'):
            raise ValueError('Formato inválido')
        if training:
            # Only the four-file HD rehearsal was benchmarked on macOS.
            accel = ['-hwaccel','auto'] if (sys.platform == 'darwin' and len(training)==4
                                            and width==1920 and fps==60) else []
            return ['-re','-stream_loop','-1',*accel,*TRAINING_INPUT,'-i',str(training[i])]
        if dev.startswith('ndi:'):
            return ['-f','rawvideo','-pixel_format','bgra','-video_size',size,'-framerate',rate,'-i',dev]
        if dev.startswith('srt:'):
            return ['-protocol_whitelist','pipe','-f','mpegts','-analyzeduration','500000','-probesize','1000000','-i',f'srt://:{dev[4:]}?mode=listener']
        if udp(dev):
            return ['-protocol_whitelist','udp','-f','mpegts','-analyzeduration','500000','-probesize','1000000','-i',
                    f'udp://0.0.0.0:{dev[4:]}?timeout=5000000&overrun_nonfatal=1&reuse=0']
        if dev:
            return ['-f','avfoundation','-framerate',rate,'-video_size',size,'-i',dev+':none']
        return ['-re','-f','lavfi','-i',f'testsrc2=size={width}x{height}:rate={fps}']
    video='V' if training else 'v'
    def fit(width,height):
        scale=f'scale={width}:{height}'
        if training:
            # Fit the display aspect ratio, including non-square source pixels.
            scale=(f"scale='max(2,2*round(min({width},{height}*dar)/2))':"
                   f"'max(2,2*round(min({height},{width}/dar)/2))',setsar=1,"
                   f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2")
        return scale
    def preview(i,index):
        filters='fps=5,'+fit(480,270)+(',hflip' if i and not devices[i] else '')
        return ['-map',f'{index}:{video}:0','-vf',filters,'-c:v','mjpeg','-threads','1','-f','image2','-update','1','-atomic_writing','1',str(target.parent/f'input{i}.jpg')]
    cmd=['ffmpeg','-v','error','-nostdin']
    commands=[]
    baseargs=['ffmpeg','-hide_banner','-nostats','-v','info','-nostdin']
    recording=devices[:1] if only else devices
    # Bound filter pools so four ffmpeg processes do not each claim all cores.
    if len(recording)>=3: baseargs+=['-filter_threads','2']
    # Bound x264 frame buffers only for the measured four-channel HD profile.
    encoder_threads = ['-threads:v','2'] if (len(recording)==4 and width==1920 and fps==60
                                            and config.get('intra') is not True) else []
    for i,dev in enumerate(recording):
        embedded=udp(dev) and config.get('networkAudio'+str(i)) is True
        args=baseargs+source(i,dev)+['-re','-f','lavfi','-i','anullsrc=r=48000:cl=stereo' if dev else 'sine=frequency=440:sample_rate=48000']
        vf=f'showinfo@rw{i}=checksum=0,'+('hflip,' if i and not dev else '')+f'fps={fps},{fit(width,height)},setsar=1,format=yuv420p'
        args+=['-map',f'0:{video}:0']
        # Keep silence last so the first audio track always exists, even on
        # reconnect to a video-only sender. Only that first track enters clips.
        if embedded:args+=['-map','0:a:0?']
        args+=['-map','1:a:0','-ar','48000']
        # Bound mux waiting when the announced audio PID stops sending.
        if embedded:args+=['-max_interleave_delta','250000','-ac','2','-af','aresample=async=1:first_pts=0']
        monitor_args=preview(i,0)
        if plans[i]=='direct':
            # Millisecond rounding accumulates at each MKV loop. Anchor the
            # validated CFR packets to their frame number before segmentation.
            args+=['-c:v','copy','-bsf:v',f'setts=ts=round(N/({fps}*TB))']
            j=monitor_args.index('-vf')+1
            monitor_args[j]=f'showinfo@rw{i}=checksum=0,'+monitor_args[j]
        else:
            args+=['-vf',vf,'-c:v','libx264','-preset','ultrafast',*encoder_threads,
                   '-g','1' if plans[i]=='intra' else '10','-sc_threshold','0']
        args+=['-c:a','aac','-f','segment','-segment_time','1',
               '-reset_timestamps','1',
               str(target if not i else target.with_name('ABCD'[i]+'%08d.ts'))]+monitor_args
        commands.append(args)
    buffer.runs[buffer.current].update(networkAudio=[bool(udp(dev) and config.get('networkAudio'+str(i)) is True) for i,dev in enumerate(recording)],profiles=plans,width=width,height=height,training=bool(training),cameras=len(recording),dual=len(recording)==2,simulated=not any(devices),pgm=config.get('pgm') is True)
    buffer.save(buffer.current)
    try:
        if only:monitor=launch(cmd+source(1,second)+preview(1,0))
        health=Health(len(recording))
        proc=Recorders()
        proc.commands=commands; proc.devices=recording; proc.names=names
        proc.attempts=[0]*len(recording); proc.retry=[0]*len(recording)
        for command in commands:
            child=launch(command,stderr=subprocess.PIPE)
            proc.children.append(child)
            threading.Thread(target=health.read,args=(child.stderr,health.generations()),daemon=True).start()
    except Exception:
        stop()
        raise

def audio_anchors(files,folder,deadline=None,audio_index=0):
    # One metadata probe plus one bounded packet-only batch, never decode.
    import math
    from fractions import Fraction
    deadline=deadline if deadline is not None else time.monotonic()+3
    def remaining():
        left=deadline-time.monotonic()
        if left<=0:raise ValueError('Prazo de análise de áudio excedido')
        return left
    if not 1<=len(files)<=31:raise ValueError('Limite de 30 segmentos')
    info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
        'stream=codec_type,channels,start_time','-of','json',str(files[audio_index])],timeout=remaining()))['streams']
    audio=next((t for t in info if t['codec_type']=='audio'),{})
    if not audio.get('channels'):return [info]*len(files)
    cmd=['ffmpeg','-v','error','-nostdin','-copyts']
    for f in files:cmd+=['-i',str(f)]
    outputs=[folder/f'anchor{i}.crc' for i in range(len(files))]
    for i,out in enumerate(outputs):
        cmd+=['-map',f'{i}:v:0','-c','copy','-frames:v','1','-f','framecrc',str(out)]
    subprocess.run(cmd,check=True,timeout=remaining(),stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    tracks=[]
    for out in outputs:
        text=out.read_text()
        tb=re.search(r'^#tb 0: (.+)$',text,re.M)
        packet=next((l for l in text.splitlines() if l and not l.startswith('#')),None)
        if not tb or not packet:raise ValueError('Sem início de vídeo válido')
        start=float(int(packet.split(',')[2])*Fraction(tb[1]))
        if not math.isfinite(start):raise ValueError('Início de vídeo inválido')
        tracks.append([dict(codec_type='video',start_time=str(start)),audio])
    return tracks

def poi_margin(run,files,camera,number):
    # Use the same in-memory session snapshot as the POI planner.
    try:
        first=files[0];match=re.fullmatch(r'([BCD]?)([0-9]{8})\.ts',first.name)
        if not match or ['','B','C','D'][camera]!=match[1]:return None
        start=int(match[2])
        if start<=0:return None
        if any(start-1<hi and start>lo for lo,hi in
               run.get('gaps',[])+run.get('breaks',{}).get(str(camera),[])):return None
        rounds=run['rounds']
        if any(start-1<at<=start for at,num in rounds):return None
        if next(num for at,num in reversed(rounds) if at<start)!=number:return None
        return first.with_name(f'{match[1]}{start-1:08}.ts')
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,StopIteration):return None

def late_audio(files, folder, deadline, cache=None):
    # Called only when the first selected segment has no audio stream.
    import math
    tracks=[]
    for f in files:
        left=deadline-time.monotonic()
        if left<=0:raise ValueError('Prazo de análise de áudio excedido')
        info=cache[str(f)]['streams'] if cache is not None and str(f) in cache else json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
            'stream=codec_type,start_time,channels','-of','json',str(f)],timeout=left))['streams']
        video=next(t for t in info if t['codec_type']=='video')
        start=float(video['start_time'])
        if not math.isfinite(start):raise ValueError('Início de vídeo inválido')
        tracks.append((start,next((t.get('channels',0) for t in info if t['codec_type']=='audio'),0)))
    if not any(present for _,present in tracks):return None
    cmd=['ffmpeg','-v','error','-nostdin','-copyts']
    for f in files:cmd+=['-i',str(f)]
    filters=[]
    for i,(start,present) in enumerate(tracks):
        if present:
            # Duplicate mono at unity gain instead of the default -3 dB upmix.
            layout='pan=stereo|c0=c0|c1=c0' if present==1 else 'aformat=channel_layouts=stereo'
            filters.append(f'[{i}:a:0]asetpts=PTS-({start:.9f})/TB,aresample=48000:async=1:first_pts=0,{layout},apad,atrim=end_sample=48000,asetpts=PTS-STARTPTS[a{i}]')
        else:filters.append(f'anullsrc=r=48000:cl=stereo,atrim=end_sample=48000[a{i}]')
    filters.append(''.join(f'[a{i}]' for i in range(len(files)))+f'concat=n={len(files)}:v=0:a=1[out]')
    out=folder/'late.wav'
    left=deadline-time.monotonic()
    if left<=0:raise ValueError('Prazo de análise de áudio excedido')
    subprocess.run(cmd+['-filter_complex',';'.join(filters),'-map','[out]','-c:a','pcm_s16le',str(out)],check=True,timeout=left,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    return out

def restarted_aac(files,deadline,cache=None):
    # Prototype: require matching overlap evidence at EVERY boundary.
    import math
    if len(files)<2:return False
    packets=[]
    for f in files:
        left=deadline-time.monotonic()
        if left<=0:return False
        data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type,start_time,channels,codec_name,sample_rate:packet=codec_type,pts_time,duration_time','-of','json',str(f)],timeout=left))
        if cache is not None:cache[str(f)]=data
        streams=[x for x in data.get('streams',[]) if x.get('codec_type')=='audio']
        if not streams:
            packets.append(None);continue
        if len(streams)!=1 or streams[0].get('codec_name')!='aac' or streams[0].get('sample_rate')!='48000':return False
        data=[x for x in data['packets'] if x.get('codec_type')=='audio']
        values=[(float(x['pts_time']),float(x['duration_time'])) for x in data]
        if len(values)<2 or not all(math.isfinite(t) and .02<d<.022 for t,d in values):return False
        if any(abs(values[i+1][0]-t-d)>.00001 for i,(t,d) in enumerate(values[:-1])):return False
        if packets and packets[-1] is not None and not .023<packets[-1][-1][0]+packets[-1][-1][1]-values[0][0]<.05:return False
        packets.append(values)
    # Every nonempty run needs its own restart evidence; singleton is ambiguous.
    runs=[];current=[]
    for packet in packets+[None]:
        if packet is None:
            if current:runs.append(current);current=[]
        else:current.append(packet)
    return bool(runs) and all(len(run)>=2 and all(
        .023<run[i-1][-1][0]+run[i-1][-1][1]-run[i][0][0]<.05
        for i in range(1,len(run))) for run in runs)


def capture(files,source_fps,economy=False,network_audio=False,previous=None):
    if not 1<=len(files)<=30:raise ValueError('Corte deve ter até 30 segundos')
    # Caller opts in. Invalid or unavailable margin preserves the old path.
    margin=None
    if network_audio and previous is not None:
        try:
            first=Path(files[0]).resolve(strict=True); prior=Path(previous).resolve(strict=True)
            match=re.fullmatch(r'([BCD]?)([0-9]{8})\.ts',first.name)
            if (match and int(match[2])>0 and prior.parent==first.parent
                    and prior.name==f'{match[1]}{int(match[2])-1:08}.ts'
                    and prior.is_file() and not Path(previous).is_symlink()):
                manifest=first.parent/'fight.json'
                valid=False
                if manifest.exists():
                    run=json.loads(manifest.read_text())
                    at=int(match[2]);camera=['','B','C','D'].index(match[1])
                    intervals=run.get('gaps',[])+run.get('breaks',{}).get(str(camera),[])
                    valid=not any(at-1<hi and at>lo for lo,hi in intervals)
                if valid:margin=prior
        except (OSError,ValueError,TypeError,KeyError,AttributeError):pass
    size = len(files)
    path = DATA / (uuid.uuid4().hex+'.mp4')
    with TemporaryDirectory() as folder:
        d = Path(folder)
        for i, f in enumerate(files):
            (d/f'{i}.ts').symlink_to(f.resolve())
        audio='0:a:0'
        deadline=time.monotonic()+3
        # Selected segments are mandatory; optional margin never consumes their budget.
        metadata=audio_anchors(files,d,deadline) if network_audio else []
        late=None
        if network_audio and not next((t.get('channels') for t in metadata[0] if t['codec_type']=='audio'),None):
            try:
                late=late_audio(files,d,deadline)
            except (OSError,ValueError,KeyError,TypeError,StopIteration,subprocess.SubprocessError):
                # Optional recovery cannot invalidate an otherwise valid silent POI.
                late=None
        margin_metadata=[]
        if margin and next((t.get('channels') for t in metadata[0] if t['codec_type']=='audio'),None):
            try:
                md=d/'margin';md.mkdir()
                margin_metadata=audio_anchors([margin],md,deadline)
                if not next((t.get('channels') for t in margin_metadata[0] if t['codec_type']=='audio'),None):
                    margin=None
            except (ValueError,KeyError,OSError,subprocess.SubprocessError):
                margin=None
        else:
            margin=None
        entries=[]
        for i,f in enumerate(files):
            entries.append(f'file {i}.ts\n')
            if network_audio and audio=='0:a:0':
                # A fallback silence track may precede video after an AAC outage.
                # Anchor every segment to its first picture, not the earliest PID.
                tracks=metadata[i]
                if i==0:
                    first=next((t for t in tracks if t['codec_type']=='audio'),{})
                    if not first.get('channels'):audio='1:a:0'
                if audio=='0:a:0':
                    start=next(t['start_time'] for t in tracks if t['codec_type']=='video')
                    entries.append(f'inpoint {float(start):.6f}\n')
            entries.append('duration 1\n')
        (d/'lista.txt').write_text(''.join(entries))
        margin_inputs=[]
        audio_filter_offset=0
        if margin and audio=='0:a:0':
            tracks=margin_metadata[0]
            first_audio=next((t for t in tracks if t['codec_type']=='audio'),{})
            if first_audio.get('channels'):
                (d/'previous.ts').symlink_to(margin)
                start=next(t['start_time'] for t in tracks if t['codec_type']=='video')
                (d/'audio.txt').write_text(f'file previous.ts\ninpoint {float(start):.6f}\nduration 1\n'+''.join(entries))
                margin_inputs=['-f','concat','-i',str(d/'audio.txt')]
                audio='1:a:0';audio_filter_offset=48000
        keep_pts=['-copyts'] if network_audio and (audio=='0:a:0' or margin_inputs) else []
        silence=['-f','lavfi','-t',str(size),'-i','anullsrc=r=48000:cl=stereo'] if audio=='1:a:0' and not margin_inputs else []
        compensation=''
        if network_audio and late is None:
            probe_cache={}
            analysis_failed=False
            try:
                if restarted_aac(([margin] if margin_inputs else [])+list(files),deadline,probe_cache):
                    late=late_audio(files,d,deadline,probe_cache)
                    if late is not None:
                        audio='1:a:0';keep_pts=[];margin_inputs=[];audio_filter_offset=0
            except (OSError,ValueError,KeyError,TypeError,StopIteration,subprocess.SubprocessError):
                analysis_failed=True
                late=None
            # Also cover the budget running out between probes or before reconstruction.
            # A 22 ms threshold tolerates one AAC frame at 48 kHz but catches
            # a 24 ms overlap before it accumulates to FFmpeg's default 100 ms.
            if keep_pts and (analysis_failed or time.monotonic()>=deadline):
                compensation=':min_hard_comp=0.022'
        if late is not None:
            silence=['-i',str(late)]
        step=90000//source_fps
        try:
            subprocess.run(['ffmpeg','-v','error','-nostdin','-n',*keep_pts,'-f','concat',
                '-i',str(d/'lista.txt'),*margin_inputs,*silence,'-map','0:v:0','-map',audio,'-c:v','copy',*(['-tag:v','hvc1'] if economy else []),'-video_track_timescale','90000',
                '-bsf:v',f'setts=ts=N*{step}:duration={step}','-af',
                f'aresample=async=1:first_pts=0{compensation},apad,atrim=start_sample={audio_filter_offset}:end_sample={audio_filter_offset+48000*size},asetpts=PTS-STARTPTS',
                '-c:a','aac','-movflags','+faststart',str(path)],check=True,timeout=30)
            n, _, dur = analisar(path,'Captura')
            if n!=size*source_fps or dur<size:
                raise ValueError('Captura incompleta, tente de novo.')
        except Exception:
            path.unlink(missing_ok=True)
            raise
    return path

def _catalog_round(c, fight, number):
    if type(fight) is not int or type(number) is not int or not c.db.execute(
            'SELECT 1 FROM round WHERE fight_id=? AND number=?', (fight, number)).fetchone():
        raise ValueError('Luta e round não existem no card configurado')


def _run_references(fight, rounds=None):
    for run in buffer.runs.values():
        if run.get('fight') == fight and (rounds is None or any(
                type(entry) is list and len(entry) > 1 and entry[1] in rounds
                for entry in run.get('rounds', []))):
            return True
    return False


def _positive_int(value, label):
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError(f'{label} deve ser um inteiro positivo')
    if isinstance(value, str):
        if not re.fullmatch(r'[0-9]+', value):
            raise ValueError(f'{label} deve ser um inteiro positivo')
        value = int(value)
    if type(value) is not int or value <= 0:
        raise ValueError(f'{label} deve ser um inteiro positivo')
    return value


def _sync_json(report):
    import math
    def number(value):
        return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) else None
    cameras=[]
    for item in report.get('cameras', []):
        cameras.append({'camera':str(item.get('camera','?')), 'ok':bool(item.get('ok')),
            'frame':item.get('frame') if type(item.get('frame')) is int else None,
            'peak':number(item.get('peak')), 'polarity':item.get('polarity') if isinstance(item.get('polarity'),str) else None,
            'error':item.get('error') if isinstance(item.get('error'),str) else None})
    return {'ok':bool(report.get('ok')), 'offsets':report.get('offsets') if isinstance(report.get('offsets'),list) and all(type(x) is int for x in report['offsets']) else None,
        'offsets_ms':[number(x) for x in report['offsets_ms']] if isinstance(report.get('offsets_ms'),list) else None,
        'polarity':report.get('polarity') if isinstance(report.get('polarity'),str) else None,
        'confidence':report.get('confidence') if isinstance(report.get('confidence'),str) else None,
        'min_peak':number(report.get('min_peak')) or 0.0, 'max_spread_ms':number(report.get('max_spread_ms')),
        'message':str(report.get('message','')), 'cameras':cameras}


def action(c, op, body):
    if op=='start':
        fight, number = _positive_int(body['fight'],'Luta'), _positive_int(body['round'],'Round')
        _catalog_round(c, fight, number)
        start(body.get('fps',60),fight,number,body.get('second'),body,body.get('third'),body.get('fourth'))
    elif op=='stop': stop()
    elif op=='finish': buffer.finish(body['key'],body['minutes'])
    elif op=='round':
        number = _positive_int(body['round'],'Round')
        key = body['key']
        if key not in buffer.runs: raise ValueError('Sessão inválida')
        _catalog_round(c, buffer.runs[key]['fight'], number)
        buffer.change(key,number)
    elif op=='add_fight':
        title = body.get('title')
        rounds = _positive_int(body.get('rounds',3),'Rounds')
        if rounds > 15: raise ValueError('Rounds devem ser de 1 a 15')
        if title is not None and (not isinstance(title,str) or not title.strip()): raise ValueError('Título inválido')
        with c.db:
            event = c.db.execute('SELECT id FROM event ORDER BY id LIMIT 1').fetchone()
            if not event: raise ValueError('Evento indisponível')
            number = c.db.execute('SELECT coalesce(max(id),0)+1 FROM fight').fetchone()[0]
            fight = c.db.execute('INSERT INTO fight(event_id,name) VALUES(?,?)', (event[0], (title or f'Luta {number}').strip())).lastrowid
            c.db.executemany('INSERT INTO round(fight_id,number) VALUES(?,?)', [(fight,n) for n in range(1,rounds+1)])
        return {'id':fight}
    elif op=='update_fight':
        fight = _positive_int(body.get('id'),'Luta'); title = body.get('title'); rounds = body.get('rounds')
        if not c.db.execute('SELECT 1 FROM fight WHERE id=?',(fight,)).fetchone(): raise ValueError('Luta indisponível')
        if title is None and rounds is None: raise ValueError('Informe título ou rounds')
        if title is not None and (not isinstance(title,str) or not title.strip()): raise ValueError('Título inválido')
        if rounds is not None:
            rounds = _positive_int(rounds,'Rounds')
            if rounds > 15: raise ValueError('Rounds devem ser de 1 a 15')
            existing = {r[0] for r in c.db.execute('SELECT number FROM round WHERE fight_id=?',(fight,))}
            removed = existing - set(range(1,rounds+1))
            if removed and (c.db.execute('SELECT 1 FROM clip JOIN round ON round.id=clip.round_id WHERE round.fight_id=? AND round.number IN (%s) LIMIT 1' % ','.join('?'*len(removed)),(fight,*sorted(removed))).fetchone() or _run_references(fight,removed)):
                raise ValueError('Não é possível reduzir rounds referenciados por clipes ou tomadas')
        with c.db:
            if title is not None: c.db.execute('UPDATE fight SET name=? WHERE id=?',(title.strip(),fight))
            if rounds is not None:
                c.db.execute('DELETE FROM round WHERE fight_id=? AND number>?',(fight,rounds))
                c.db.executemany('INSERT OR IGNORE INTO round(fight_id,number) VALUES(?,?)',[(fight,n) for n in range(1,rounds+1)])
    elif op=='remove_fight':
        fight = _positive_int(body.get('id'),'Luta')
        if not c.db.execute('SELECT 1 FROM fight WHERE id=?',(fight,)).fetchone(): raise ValueError('Luta indisponível')
        if _run_references(fight) or c.db.execute('SELECT 1 FROM clip JOIN round ON round.id=clip.round_id WHERE round.fight_id=? LIMIT 1',(fight,)).fetchone():
            raise ValueError('Não é possível remover luta referenciada por clipes ou tomadas')
        with c.db:
            c.db.execute('DELETE FROM round WHERE fight_id=?',(fight,)); c.db.execute('DELETE FROM fight WHERE id=?',(fight,))
    elif op in ('diagnose_sync','measure','apply_sync','clear_sync'):
        if op=='diagnose_sync':
            from calibration import diagnose
            key=buffer.current
            if not key or key!=body.get('key'):raise ValueError('Captura mudou')
            try:
                return {'sync_diagnosis': _sync_json(diagnose(buffer))}
            except Exception as exc:
                return {'sync_diagnosis': {'ok':False,'offsets':None,'offsets_ms':None,'polarity':None,'confidence':None,'min_peak':0.0,'max_spread_ms':None,'message':str(exc) or exc.__class__.__name__,'cameras':[]}}

        from calibration import measure
        key=buffer.current
        if not key or key!=body.get('key'):raise ValueError('Captura mudou')
        run=buffer.runs[key]
        if op=='measure':
            run.pop('candidate',None)
            run['candidate']=measure(buffer)
        else:
            if op=='clear_sync':run.pop('sync',None)
            else:
                if not run.get('candidate'):raise ValueError('Meça novamente')
                run['sync']=run['candidate']
            run.pop('candidate',None)
            if op=='apply_sync':buffer.warning=''
            buffer.save(key)
    elif op=='mark':
        key=body.get('key') or buffer.current
        if not body.get('key') and key:
            # Fixar o segundo em curso, mesmo quando ainda estiver sendo gravado.
            target = buffer.length(key)+1
            deadline = time.monotonic()+2
            while buffer.length(key)<target and time.monotonic()<deadline:
                time.sleep(.025)
            body['end']=target
        r,number,end,files=buffer.window(key,body.get('end'),body.get('size',3))
        fight=r['fight']
        row = c.db.execute('SELECT id FROM round WHERE fight_id=? AND number=?',(fight,number)).fetchone()
        if not row: raise ValueError('Sessão inválida')
        from concurrent.futures import ThreadPoolExecutor
        labels=['','B','C','D'][:r.get('cameras',2 if r.get('dual') else 1)]
        total=len(labels)
        planner=ROOT.parent/'runtime'/'rwnd'
        if planner.is_file():
            # Pass the in-memory snapshot, including errors not yet saved to disk.
            job=subprocess.run([planner,'--plan',files[0].parent,str(end),str(len(files))],
                               input=json.dumps(r),capture_output=True,text=True,timeout=5)
            if job.returncode:
                raise ValueError(job.stderr.strip() or 'Falha na seleção multicâmera')
            plan=json.loads(job.stdout)
            if (plan['start'],plan['end'],plan['round'])!=(end-len(files),end,number):
                raise ValueError('Intervalo divergente. Repita o POI.')
            labels=plan['labels']
        else:
            # Standalone Python tests and older packages.
            labels=[l for i,l in enumerate(labels) if i not in r.get('lost',[]) or files[-1].with_name(l+f'{end:08}.ts').exists()]
            labels=[l for l in labels if not any(end-len(files)<hi and end>lo for lo,hi in r.get('breaks',{}).get(str(['','B','C','D'].index(l)),[])) and all(f.with_name(l+f.name).exists() for f in files)]
        if not labels:raise ValueError('Aguarde um trecho contínuo após a reconexão')
        with ThreadPoolExecutor(max_workers=2) as pool:
            embedded=r.get('networkAudio',[False]*4)
            jobs=[]
            for label in labels:
                camera='ABCD'.index(label or 'A')
                selected=[f.with_name(label+f.name) for f in files]
                network=bool(camera<len(embedded) and embedded[camera])
                previous=poi_margin(r,selected,camera,number) if network else None
                jobs.append(pool.submit(capture,selected,r['fps'],r.get('profiles')==['economy'],network,previous=previous))

        # Keep camera identity even if A or a middle angle fails to render.
        saved=[(label,job.result()) for label,job in zip(labels,jobs) if job.exception() is None]
        if not saved:
            raise jobs[0].exception()
        labels,paths=zip(*saved)
        ids=[]
        with c.db:
            for j,path in enumerate(paths):
                title=('PGM ' if r.get('pgm') and not labels[j] else '')+f"POI {end//60:02}:{end%60:02} "+((labels[j] or 'A') if total>1 else '')
                if r.get('training'):
                    title='TREINO · '+title
                frames=len(files)*r['fps']
                fid=c.db.execute('INSERT INTO file(path,frames,fps_num,fps_den) VALUES(?,?,?,1)',(str(path),frames,r['fps'])).lastrowid
                ids.append(c.db.execute('INSERT INTO clip(id,round_id,name,file_id,start,end) VALUES((SELECT value FROM next_clip_id),?,?,?,0,?)',(row[0],title,fid,frames)).lastrowid)
            c.db.executemany('UPDATE clip SET marker=end-1 WHERE id=?', [(i,) for i in ids])
            ident=ids[0]
            if len(labels)==total and (r.get('simulated') or r.get('sync')):
                for j,other in enumerate(ids[1:],1):
                    delta=r['sync'][j] if r.get('sync') else 0
                    angles.link(c,ident,other,max(0,-delta),max(0,delta),'ABCD'[j])
        r['marks'].append([end,ident])
        buffer.save(key)
        missing=[name for name in 'ABCD'[:total] if ('' if name=='A' else name) not in labels]
        if missing:
            return dict(id=ident,markWarning='Replay parcial · sem '+', '.join(missing))
        return dict(id=ident)
    elif op=='label_clips':
        ids, tint = body.get('ids'), body.get('tint')
        if type(tint)!=int or not 0<=tint<=6 or type(ids)!=list or not ids or any(type(i)!=int or not 0<i<2**63 for i in ids):
            raise ValueError('Rótulo inválido')
        with c.db:
            for ident in set(ids):
                if c.db.execute('UPDATE clip SET tint=? WHERE id=?',(tint,ident)).rowcount!=1:
                    raise ValueError('Clipe indisponível')
        return {}
    elif op=='tag_clips':
        c.tag_clips(body.get('ids'), athlete=body.get('athlete'), highlight=body.get('highlight'))
        return {}
    elif op=='build_multicam':
        return c.build_multicam_queue(1, clip_id=_positive_int(body.get('clip_id'), 'Clipe'), angles=body.get('angles'), start=body.get('start'), end=body.get('end'), speed=body.get('speed',1), append=body.get('append',False))
    elif op=='build_highlights':
        fight = _positive_int(body['fight'],'Luta') if body.get('fight') is not None else None
        round_number = _positive_int(body['round'],'Round') if body.get('round') is not None else None
        return c.build_highlight_queue(1, fight_id=fight, round_number=round_number, athlete=body.get('athlete'), only_highlights=body.get('only_highlights',True), speed=body.get('speed',1), append=body.get('append',False))
    elif op=='restore_queue':
        return c.restore_sequence(1, body.get('snapshot_id'))
    elif op=='delete_clips':
        ids = body.get('ids')
        if type(ids) is not list or any(type(i) is not int or not 0 < i < 2**63 for i in ids):
            raise ValueError('Informe IDs inteiros positivos')
        if not ids:
            raise ValueError('Selecione pelo menos um clipe')
        with c.db:
            c.db.execute("""INSERT INTO clip_watermark VALUES(1,(SELECT coalesce(max(id),0) FROM clip))
                            ON CONFLICT(singleton) DO UPDATE SET highest=max(highest,excluded.highest)""")
            linked = c.db.execute("SELECT 1 FROM sqlite_master WHERE name='angle_member'").fetchone()
            for ident in set(ids):
                if c.db.execute('SELECT 1 FROM sequence_item WHERE sequence_id=1 AND clip_id=?', (ident,)).fetchone():
                    c.snapshot_sequence(1)
                c.db.execute('DELETE FROM sequence_item WHERE clip_id=?', (ident,))
                if linked:
                    c.db.execute('DELETE FROM angle_member WHERE clip_id=?', (ident,))
                if c.db.execute('DELETE FROM clip WHERE id=?', (ident,)).rowcount != 1:
                    raise ValueError('Clipe indisponível. Atualize a biblioteca.')
            if linked:
                c.db.execute('DELETE FROM angle_member WHERE group_id IN (SELECT group_id FROM angle_member GROUP BY group_id HAVING count(*)=1)')
                c.db.execute('DELETE FROM angle_group WHERE id NOT IN (SELECT group_id FROM angle_member)')
        return {}
    elif op=='save':
        order = c.queue_items(body['queue'])
        if len(order)>40: raise ValueError('Limite de 40 lances na bancada')
        with c.db:
            linked={a['id'] for a in angles.list_angles(c)}
            for item in body['clips']:
                if item['id'] in linked:
                    row=c.db.execute('SELECT fight_id,number FROM round JOIN clip ON clip.round_id=round.id WHERE clip.id=?',(item['id'],)).fetchone()
                    if (row[0],row[1])!=(int(item['fight']),int(item['round'])):
                        raise ValueError('Câmera vinculada à sessão original')
                a,b = item['start'],item['end']
                if type(a)!=int or type(b)!=int or not 0<=a<b<=9223372036854775807:
                    raise ValueError('Corte inválido')
                row = c.db.execute("""UPDATE clip SET name=?,start=?,end=?,round_id=(
                    SELECT id FROM round WHERE fight_id=? AND number=?)
                    WHERE id=? AND file_id IS NOT NULL""",
                    (item['name'].strip()[:80],a,b,int(item['fight']),int(item['round']),item['id']))
                if row.rowcount!=1: raise ValueError('Lance ausente')
            c.reorder(1,order)
    elif op=='export':
        if any('curve' in x or 'crop' in x for x in c.sequence(1)['clips']): raise ValueError('Use a exportação do programa para curvas e zoom')
        path = DATA/(uuid.uuid4().hex+'.mp4')
        exportar_sequencia(c,1,path)
        analisar(path,'Compilado')
        return dict(url='/media/'+path.name)
    elif op=='angles':
        angles.link(c,body['base'],body['other'],body['anchor'],body['match'],body['label'])
        return dict(angles=angles.list_angles(c))
    elif op=='state':
        return dict(athletes=c.athletes(),fights=[dict(id=r['id'],title=r['name'],rounds=[x[0] for x in c.db.execute('SELECT number FROM round WHERE fight_id=? ORDER BY number',(r['id'],))]) for r in c.db.execute('SELECT id,name FROM fight ORDER BY id')],angles=angles.list_angles(c),clips=[dict(id=r['id'],name=r['name'],tint=r['tint'],marker=r['marker'],athlete=r['athlete'],highlight=bool(r['highlight']),fight=str(r['fight_id']),
            round=str(r['round_number']),fps=r['fps_num']//r['fps_den'],frames=r['frames'],start=r['start'],end=r['end'],
            time=r['marked_at'][11:19]+' UTC',url='/media/'+Path(r['path']).name)
            for r in c.clips() if r['path']],
            queue=[dict(id=r['id'],speed=r['speed'],start=r['start'],end=r['end'],**{k:r[k] for k in ('curve','crop') if k in r}) for r in c.sequence(1)['clips']],
            queue_recovery=(lambda snaps: dict(count=len(snaps),latest=snaps[0] if snaps else None))(c.sequence_snapshots(1,limit=20)))
    elif op!='status': raise ValueError('Operação inválida')
    if op=='save': return {}
    return dict(health=health.snapshot() if proc else [],source=SOURCE,fps=source_fps,live=bool(proc),
                ready=bool(buffer.current and buffer.length(buffer.current)>=3),**buffer.describe())
