"""Ensaio local para vídeo progressivo a 30 ou 60 fps constantes, com áudio."""
import json, subprocess, sys
from pathlib import Path
from fractions import Fraction


def analisar(video, lance, incluir_fps=False):
    def erro(motivo):
        raise ValueError(f"{lance}: {motivo}")

    info = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(video)
    ]))
    streams = info['streams']
    v = next((s for s in streams if s['codec_type'] == 'video'), None)
    audio = next((s for s in streams if s['codec_type'] == 'audio'), None)
    # VideoToolbox HEVC may omit field_order. Require explicit progressive
    # flags on every decoded frame for that narrow case.
    check_fields=bool(v and v.get('codec_name')=='hevc' and v.get('codec_tag_string')=='hvc1'
                      and v.get('field_order') in (None,'unknown'))
    if not v or (not check_fields and v.get('field_order') != 'progressive') or v.get('avg_frame_rate') not in ('30/1', '60/1'):
        erro('esperado vídeo progressivo a 30 ou 60 fps')
    if not audio or audio.get('sample_rate') != '48000':
        erro('esperado áudio a 48 kHz')
    if any(s.get('start_pts') != 0 for s in (v, audio)):
        erro('áudio e vídeo devem começar em zero')
    sar = v.get('sample_aspect_ratio')
    if not sar or sar in ('N/A', '0:1'):
        erro('proporção de pixel desconhecida')

    # Ensaio offline. Conferir a cadência uma vez por arquivo, não por corte.
    fps = int(Fraction(v['avg_frame_rate']))
    frames = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'v:0',
        '-show_entries', 'frame=pts,interlaced_frame', '-of', 'json', str(video)
    ]))['frames']
    if check_fields and (not frames or any(f.get('interlaced_frame')!=0 for f in frames)):
        erro('vídeo progressivo não confirmado')
    unidade = Fraction(v['time_base'])
    for indice, frame in enumerate(frames):
        if (frame.get('interlaced_frame') or
                frame.get('pts', -1) * unidade != Fraction(indice, fps)):
            erro(f'cadência irregular ou entrelaçamento no quadro {indice}')
    duracao = audio.get('duration_ts', 0) * Fraction(audio['time_base'])
    blocos = json.loads(subprocess.check_output([
        'ffprobe', '-v', 'error', '-select_streams', 'a:0',
        '-show_entries', 'frame=pts,nb_samples', '-of', 'json', str(video)
    ]))['frames']
    amostras = 0
    escala = Fraction(audio['time_base']) * 48000
    for bloco in blocos:
        if bloco.get('pts', -1) * escala != amostras:
            erro(f'descontinuidade de áudio na amostra {amostras}')
        amostras += bloco['nb_samples']
    duracao = min(duracao, Fraction(amostras, 48000))
    resultado = (len(frames), (v['width'], v['height'], sar), duracao)
    return resultado + (fps,) if incluir_fps else resultado


def montar(lista, destino):
    montar_cortes(json.loads(lista.read_text(encoding='utf-8')), lista.parent, destino)


def exportar_sequencia(catalogo, identificador, destino):
    cortes = []
    for item in catalogo.sequence(identificador)['clips']:
        if not Path(item['path']).is_absolute() or Fraction(item['fps_num'], item['fps_den']) not in (30, 60):
            raise ValueError(f"{item['name']}: necessário caminho absoluto e 30 ou 60 fps")
        cortes.append(dict(lance=item['name'], arquivo=item['path'],
                           entrada=item['start'], saida=item['end'], speed=item.get('speed', 1)))
    montar_cortes(cortes, Path.cwd(), destino)


def montar_cortes(cortes, pasta, destino):
    if Path(destino).exists():
        raise FileExistsError(destino)
    if not cortes:
        raise ValueError("Lista vazia")
    args = ['ffmpeg','-v','error','-nostdin','-n']
    filtros, canais = [], []
    fontes = {}
    formato = None
    for i, c in enumerate(cortes):
        a,b = c['entrada'],c['saida']
        video = pasta / c['arquivo']
        lance = c['lance']
        if type(a) is not int or type(b) is not int or not 0 <= a < b:
            raise ValueError(f"{lance}: use quadros inteiros com entrada menor que saída")
        if video not in fontes:
            fontes[video] = analisar(video, lance, incluir_fps=True)
        total, perfil, duracao_audio, fps = fontes[video]
        speed = c.get("speed", 1)
        if type(speed) not in (int, float) or speed not in (1, 0.5, 0.25):
            raise ValueError(f"{lance}: speed deve ser 1, 0.5 ou 0.25")
        if b > total or Fraction(b, fps) > duracao_audio:
            raise ValueError(f"{lance}: corte excede o vídeo ou o áudio")
        if formato is not None and perfil != formato:
            raise ValueError(f"{lance}: resolução ou proporção de pixel incompatível")
        formato = perfil
        args += ['-i',str(video)]
        duracao = Fraction(b-a, fps) / Fraction(speed)
        quadros = int(duracao * 60)
        vf = f'[{i}:v:0]trim=start_frame={a}:end_frame={b},setpts=(PTS-STARTPTS)/{speed}'
        if fps != 60 or speed != 1:
            # Pad only with the last frame inside this cut, never a neighbouring cut.
            vf += ',tpad=stop_mode=clone:stop_duration=2,minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:vsbmc=1'
        vf += f',trim=end_frame={quadros},setpts=N/(60*TB)[v{i}]'
        # A single 60 fps frame has only 800 samples, too few for atempo.
        # Repeat only the audio inside that cut, keeping its pitch.
        if fps == 60 and b-a == 1 and speed < 1:
            tempo = f',aloop=loop={int(1/speed)-1}:size=800:start=0'
        else:
            tempo = ',atempo=0.5' * {1: 0, .5: 1, .25: 2}[speed]
        filtros += [vf,
                    f'[{i}:a:0]atrim=start_sample={a*(48000//fps)}:end_sample={b*(48000//fps)},asetpts=PTS-STARTPTS'
                    + tempo
                    + f',apad,atrim=end_sample={int(duracao*48000)},asetpts=PTS-STARTPTS[a{i}]']
        canais.append(f'[v{i}][a{i}]')
    filtros.append(''.join(canais)+f'concat=n={len(cortes)}:v=1:a=1[v][a]')
    subprocess.run(args+['-filter_complex',';'.join(filtros),'-map','[v]','-map','[a]','-r','60','-c:v','libx264','-preset','veryfast','-c:a','aac',str(destino)],check=True)

def normalizar_30(origem, destino):
    total, _, _, fps = analisar(origem, 'Normalização', incluir_fps=True)
    if fps != 30:
        raise ValueError('Normalização requer 30 fps')
    montar_cortes([dict(lance='Normalização', arquivo=str(Path(origem).resolve()),
                       entrada=0, saida=total)], Path.cwd(), destino)


if __name__=='__main__':
    montar(Path(sys.argv[1]),Path(sys.argv[2]))
