"""Recortes de arquivos indexados em volumes montados."""
import json,math,shutil,subprocess,uuid
from pathlib import Path
from replay import analisar

def ingest(db,data,b):
    paths=[Path(x).resolve() for x in b['paths']]
    size=b['size']
    if not 1<=len(paths)<=4 or len(set(paths))!=len(paths) or size not in (3,5,10,15):
        raise ValueError('Escolha de um a quatro vídeos diferentes e uma duração válida')
    row=db.execute('SELECT id FROM round WHERE fight_id=? AND number=?',(b['fight'],b['round'])).fetchone()
    if not row or shutil.disk_usage(data).free<3200000000:
        raise ValueError('Confira a sessão e reserve 3,2 GB livres')
    jobs=[]
    for path in paths:
        try:
            if not path.is_file() or path.suffix.lower() not in ('.mp4','.mov','.mxf','.mkv','.m4v','.ts'):
                raise ValueError()
            info=json.loads(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file','-show_streams','-show_format','-of','json',str(path)],timeout=12))
            v=next(s for s in info['streams'] if s['codec_type']=='video')
            duration=float(v.get('duration') or info['format']['duration'])
            if not math.isfinite(duration) or duration<=0:raise ValueError()
            jobs.append((path,duration,any(s['codec_type']=='audio' for s in info['streams'])))
        except Exception as e:
            raise ValueError(f'{path.name} indisponível ou sem índice legível. Tente após finalizar a gravação.') from e
    files=[];counts=[]
    try:
        for path,duration,audio in jobs:
            dst=data/(uuid.uuid4().hex+'.mp4')
            files.append(dst)
            inputs=['-ss',str(max(0,duration-size)),'-protocol_whitelist','file','-i',str(path)]
            if not audio: inputs+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
            subprocess.run(['ffmpeg','-nostdin','-v','error','-n',*inputs,'-map','0:v:0','-map','0:a:0' if audio else '1:a:0','-t',str(min(duration,size)),'-vf','fps=60,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p','-c:v','libx264','-preset','ultrafast','-g','1','-sc_threshold','0','-af','apad','-shortest','-ar','48000','-c:a','aac',str(dst)],check=True,timeout=60)
            frames=analisar(dst,'ISO')[0]
            counts.append(frames)
            if abs(frames-min(duration,size)*60)>3: raise ValueError('Trecho incompleto')
        with db:
            for (src,duration,_),dst,n in zip(jobs,files,counts):
                fid=db.execute('INSERT INTO file(path,frames,fps_num,fps_den) VALUES(?,?,60,1)',(str(dst),n)).lastrowid
                ident=db.execute('INSERT INTO clip(id,round_id,name,file_id,start,end,marker) VALUES((SELECT value FROM next_clip_id),?,?,?,0,?,?)',(row[0],'ISO · '+src.stem[:52],fid,n,n-1)).lastrowid
        return {'id':ident}
    except Exception as e:
        for f in files:f.unlink(missing_ok=True)
        raise ValueError(f'Falha no lote ISO em {path.name}. Verifique o arquivo e a conexão.') from e
