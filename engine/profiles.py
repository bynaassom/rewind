"""Perfis experimentais da captura local."""
import json, subprocess, sys
from fractions import Fraction

def eligible(info,width,height,fps,mkv=False):
    s, = info['streams']
    if (s['codec_name'],s['pix_fmt'],s['width'],s['height'],s['field_order'],s['sample_aspect_ratio'],s['has_b_frames']) != ('h264','yuv420p',width,height,'progressive','1:1',0):
        return False
    if s.get('side_data_list') or s.get('tags',{}).get('rotate','0')!='0':return False
    ticks=Fraction(s['time_base'])*fps
    packets=info['packets']
    if not packets or len(packets)%fps:return False
    if mkv:
        if ticks!=Fraction(fps,1000) or Fraction(s['avg_frame_rate'])!=fps:return False
        if Fraction(info['format']['duration'])*fps!=len(packets):return False
    elif Fraction(s['duration_ts'])*ticks!=len(packets):return False
    for i,p in enumerate(packets):
        if p['pts']!=p['dts']:return False
        if mkv:
            # Matroska rounds the presentation clock to milliseconds.
            if abs(p['pts']*ticks-i)>ticks/2:return False
        elif p['pts']*ticks!=i or p['duration']*ticks!=1:return False
        if 'C' in p['flags'] or 'D' in p['flags'] or (i%fps==0 and 'K' not in p['flags']):return False
    return True

def direct(path,width,height,fps):
    mkv=path.suffix.lower()=='.mkv'
    try:
        if path.suffix.lower() not in ('.mp4','.mov','.m4v','.mkv') or path.stat().st_size>256*1024*1024:return False
        result=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-format_whitelist','matroska' if mkv else 'mov','-select_streams','V:0','-read_intervals','%+#3601','-show_streams','-show_entries','packet=pts,dts,duration,flags:format=duration','-of','json',str(path)],capture_output=True,timeout=2,check=True)
        data=json.loads(result.stdout)
        if b'File ended prematurely' in result.stderr:
            raise EOFError('Vídeo incompleto: '+path.name)
        if result.stderr:return False
        return len(data['packets'])<=3600 and eligible(data,width,height,fps,mkv)
    except (ValueError,KeyError,TypeError,ZeroDivisionError,OSError,subprocess.SubprocessError):
        return False

def validate_mkv(path):
    # Walk packets without decoding or accumulating per-packet JSON. A timed-out
    # scan is inconclusive and must not silently enable a different profile.
    try:
        result=subprocess.run([
            'ffprobe','-v','error','-protocol_whitelist','file',
            '-format_whitelist','matroska','-count_packets',
            '-show_entries','stream=nb_read_packets','-of','csv=p=0',str(path)
        ],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=5)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise ValueError('Não foi possível verificar o MKV a tempo: '+path.name) from exc
    if result.returncode or result.stderr:
        raise EOFError('MKV incompleto ou ilegível: '+path.name)

def resolve(config,training,count,width,height,fps):
    mode=config.get('profile','intra' if config.get('intra') else 'balanced')
    if mode not in ('auto','direct','balanced','economy','intra'):raise ValueError('Perfil inválido')
    if mode=='economy' and (count!=1 or sys.platform!='darwin' or not training):
        raise ValueError('Econômico experimental exige um vídeo local no Mac')
    for path in training:
        if path.suffix.lower()=='.mkv':validate_mkv(path)
    if mode not in ('auto','direct'):return [mode]*count
    plans=['direct' if training and direct(training[i],width,height,fps) else 'balanced' for i in range(count)]
    if mode=='direct' and 'balanced' in plans:
        raise ValueError('Direto indisponível para esta entrada. Use Automático ou Equilibrado.')
    return plans
