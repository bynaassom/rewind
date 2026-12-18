from initdb import init
import console as c,sys,json,os,threading,subprocess,shutil,uuid,fcntl
from pathlib import Path
fd=open(c.DATA/'run.lock','w')
try: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
except BlockingIOError: sys.exit('Sessão já aberta')
init()
db=c.Catalog(c.DATA/'catalog.db')
threading.Thread(target=c.guard,daemon=True).start()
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
    if op=='import':
        path=Path(b['path'])
        if not path.is_file(): raise ValueError('Arquivo indisponível')
        if shutil.disk_usage(c.DATA).free<3_200_000_000:raise ValueError('Pouco espaço livre')
        dst=c.DATA/(uuid.uuid4().hex+'.mp4')
        try:
            rate=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=avg_frame_rate','-of','csv=p=0',str(path)],timeout=8).strip()
            fps=30 if rate in (b'30/1',b'30000/1001') else 60
            audio=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=index','-of','csv=p=0',str(path)],timeout=8).strip()
            inputs=['-i',str(path)]
            if not audio: inputs+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            subprocess.run(['ffmpeg','-nostdin','-v','error','-n',*inputs,'-t','15','-map','0:v:0','-map','0:a:0' if audio else '1:a:0','-vf',f'fps={fps},scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p','-c:v','libx264','-preset','ultrafast','-g','1','-sc_threshold','0','-af','apad','-shortest','-ar','48000','-c:a','aac',str(dst)],check=True,timeout=90)
            n,_,_=c.analisar(dst,'Importação')
        except Exception:
            dst.unlink(missing_ok=True)
            raise ValueError('Não foi possível converter esse vídeo.')
        r=db.db.execute('SELECT id FROM round WHERE fight_id=? AND number=?',(b['fight'],b['round'])).fetchone()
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
                    if b['op']!='state': result.update(c.action(db,'state',{}))
        except Exception as e:result={'error':str(e)}
        print(json.dumps(result),flush=True)
finally:
    c.stop()
    db.close()
