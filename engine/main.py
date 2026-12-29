from initdb import init
import console as c,sys,json,os,threading,subprocess,shutil,uuid,fcntl
from pathlib import Path
fd=open(c.DATA/'run.lock','w')
try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: sys.exit('Sessão já aberta')
init()
db=c.Catalog(c.DATA/'catalog.db')
threading.Thread(target=c.guard,daemon=True).start()
api_server=None
try:
    raw_port=os.environ.get('RW_API_PORT')
    if raw_port is not None and raw_port.strip():
        port=int(raw_port)
        if not 1024<=port<=65535: raise ValueError('porta fora do intervalo')
        from integrations import start_server
        api_server=start_server(c.DATA/'catalog.db',c.action,c.lock,port,os.environ.get('RW_API_TOKEN'))
except Exception as exc:
    print(f'Aviso: API de integração não iniciada: {exc}',file=sys.stderr,flush=True)
def preview_poi(db,b):
    poi_id=db.preview_poi(b['source'],b['end'],b['size'])
    return {'id':poi_id}

def invoke(op,b):
    if op=="tails":
        from tails import ingest
        if c.proc: raise ValueError("Pare a captura para importar")
        return ingest(db.db,c.DATA,b)
    if op=='ndi':
        try:
            data=subprocess.check_output(['rw-ndi'],timeout=5).decode()
            return dict(ndi=sorted(set(data.splitlines())))
        except (OSError,UnicodeError,subprocess.SubprocessError):
            raise ValueError('NDI indisponível · confira o runtime NDI para Mac')
    if op=='devices':return dict(devices=c.devices_list())
    if op=='rename':
        db.edit(b['id'],title=b['title'].strip())
        return {}
    if op=='preview_poi':
        if c.proc: raise ValueError('Captura em andamento')
        return preview_poi(db,b)
    if op=='import':
        r=db.db.execute('SELECT id FROM round WHERE fight_id=? AND number=?',(b.get('fight'),b.get('round'))).fetchone()
        if r is None: raise ValueError('Sessão inválida para importação.')
        path=Path(b['path'])
        if not path.is_file(): raise ValueError('Arquivo indisponível')
        if shutil.disk_usage(c.DATA).free<3_200_000_000:raise ValueError('Pouco espaço livre')
        dst=c.DATA/(uuid.uuid4().hex+'.mp4')
        try:
            streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)],timeout=15))['streams']
            video=next(x for x in streams if x['codec_type']=='video')
            fps=30 if video.get('avg_frame_rate') in ('30/1','30000/1001') else 60
            audio=any(x['codec_type']=='audio' for x in streams)
            inputs=['-i',str(path)]
            if not audio: inputs+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            cmd=['ffmpeg','-nostdin','-v','error','-xerror','-n',*inputs,
                 '-map','0:v:0','-map','0:a:0' if audio else '1:a:0',
                 '-vf',f'setpts=PTS-STARTPTS,fps={fps},scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p',
                 '-c:v','libx264','-threads','3','-preset','veryfast','-crf','18','-g',str(fps),'-bf','0',
                 '-af','asetpts=PTS-STARTPTS,apad','-shortest','-ar','48000','-c:a','aac',str(dst)]
            # Check disk space during long conversions. Never register a partial file.
            with subprocess.Popen(cmd) as job:
                try:
                    while job.poll() is None:
                        if os.getppid()==1: raise InterruptedError()
                        if shutil.disk_usage(c.DATA).free<2_000_000_000:
                            raise OSError('Pouco espaço livre')
                        try: job.wait(timeout=1)
                        except subprocess.TimeoutExpired: pass
                finally:
                    if job.poll() is None: job.kill()
                if job.returncode: raise ValueError('Conversão interrompida')
            # MP4 records the frame count. Avoid decoding the entire movie again.
            info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(dst)],timeout=15))['streams']
            v=next(x for x in info if x['codec_type']=='video')
            n=int(v['nb_frames'])
            if n<1 or v['avg_frame_rate']!=f'{fps}/1' or not any(x.get('sample_rate')=='48000' for x in info):
                raise ValueError('Vídeo inválido')
        except Exception:
            dst.unlink(missing_ok=True)
            if shutil.disk_usage(c.DATA).free<3_200_000_000: raise ValueError('Pouco espaço para importar o vídeo completo.')
            raise ValueError('Não foi possível converter esse vídeo.')
        i=db.mark(r[0],path.stem[:64] or 'Lance')
        db.finish(i,str(dst),n,fps)
        return {'id':i}
    if op=='start': c.DEVICE=b.get('device','')
    if op=='export': return c.action(db,op,b)
    with c.lock: return c.action(db,op,b)
try:
    for line in sys.stdin:
        try:
            b=json.loads(line)
            if b['op']=='quit':break
            result=invoke(b['op'],b)
            if b['op']!='status':
                with c.lock:
                    result.update(c.action(db,'status',{}))
                    if 'markWarning' in result:
                        result['warning']=' · '.join(filter(None,[result.pop('markWarning'),result.get('warning')]))
                    if b['op']!='state': result.update(c.action(db,'state',{}))
        except Exception as e:result={'error':str(e)}
        print(json.dumps(result),flush=True)
finally:
    if api_server:
        api_server.shutdown()
        api_server.server_close()
    c.stop()
    db.close()
