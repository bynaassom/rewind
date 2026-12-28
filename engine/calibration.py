"""Calibração por transição de luz comum durante a preparação."""
import math
import subprocess


def transition(values):
    """Compatibilidade: detecta somente uma transição escuro→claro."""
    scores = [min(values[i:i + 3]) - max(values[i - 3:i]) for i in range(3, len(values) - 2)]
    peak = max(scores, default=0)
    if peak < 30:
        raise ValueError('Sem transição clara. Mostre um cartão branco de uma vez em todas as câmeras.')
    k = scores.index(peak)
    if any(s >= max(20, peak * .55) for i, s in enumerate(scores) if abs(i - k) > 4):
        raise ValueError('Várias transições. Repita com uma única mudança de luz.')
    return k + 3


def _polarity_candidates(values, polarity):
    if polarity == 'rise':
        return [(i, min(values[i:i + 3]) - max(values[i - 3:i])) for i in range(3, len(values) - 2)]
    return [(i, min(values[i - 3:i]) - max(values[i:i + 3])) for i in range(3, len(values) - 2)]


def _best_transition(values, polarity):
    scores = _polarity_candidates(values, polarity)
    peak = max((score for _, score in scores), default=0)
    if peak < 30:
        raise ValueError('Sem transição clara. Mostre uma única mudança de luz.')
    frame = next(i for i, score in scores if score == peak)
    if any(score >= max(20, peak * .55) for i, score in scores if abs(i - frame) > 4):
        raise ValueError('Várias transições. Repita com uma única mudança de luz.')
    return {'frame': frame, 'peak': float(peak), 'polarity': polarity}


def detect_transition(values, polarity='auto'):
    """Detecta uma única transição de luminância, em qualquer direção."""
    if polarity not in ('auto', 'rise', 'fall'):
        raise ValueError("polarity deve ser 'auto', 'rise' ou 'fall'.")
    if polarity != 'auto':
        return _best_transition(values, polarity)
    candidates = []
    for direction in ('rise', 'fall'):
        try:
            candidates.append(_best_transition(values, direction))
        except ValueError as exc:
            if 'Várias transições' in str(exc):
                raise
    if not candidates:
        raise ValueError('Sem transição clara. Mostre uma única mudança de luz.')
    winner = max(candidates, key=lambda result: result['peak'])
    # Ambiguidade de múltiplas marcas é avaliada na polaridade vencedora.
    scores = _polarity_candidates(values, winner['polarity'])
    if any(score >= max(20, winner['peak'] * .55) and abs(i - winner['frame']) > 4 for i, score in scores):
        raise ValueError('Várias transições. Repita com uma única mudança de luz.')
    return winner


def assist(levels_by_camera, fps, labels=None):
    """Analisa séries de luminância sem executar FFmpeg."""
    if isinstance(fps, bool) or not isinstance(fps, (int, float)) or not math.isfinite(fps) or fps <= 0:
        raise ValueError('fps deve ser finito e maior que zero.')
    if not 2 <= len(levels_by_camera) <= 4:
        raise ValueError('Informe de duas a quatro câmeras.')
    labels = list(labels) if labels is not None else ['A', 'B', 'C', 'D'][:len(levels_by_camera)]
    if len(labels) != len(levels_by_camera):
        raise ValueError('A quantidade de rótulos deve corresponder às câmeras.')
    cameras = []
    for label, levels in zip(labels, levels_by_camera):
        try:
            result = detect_transition(levels)
            cameras.append({'camera': label, 'ok': True, **result, 'error': None})
        except (ValueError, TypeError) as exc:
            cameras.append({'camera': label, 'ok': False, 'frame': None, 'peak': None,
                            'polarity': None, 'error': str(exc) if levels is not None else 'Dados da câmera ausentes.'})
    good = [camera for camera in cameras if camera['ok']]
    min_peak = round(min((camera['peak'] for camera in good), default=0), 1)
    base = {'ok': False, 'offsets': None, 'offsets_ms': None, 'polarity': None,
            'min_peak': min_peak, 'max_spread_ms': None, 'cameras': cameras}
    if len(good) != len(cameras):
        failed = ', '.join(str(camera['camera']) for camera in cameras if not camera['ok'])
        base['message'] = f"Não foi possível detectar uma transição clara na(s) câmera(s) {failed}. Verifique a iluminação e repita."
        return base
    polarities = {camera['polarity'] for camera in cameras}
    if len(polarities) != 1:
        base['message'] = 'Use uma única transição de luz igual em todas as câmeras (todas subindo ou todas caindo).'
        return base
    marks = [camera['frame'] for camera in cameras]
    offsets = [mark - marks[0] for mark in marks]
    offsets_ms = [round(1000 * offset / fps, 1) for offset in offsets]
    spread_frames = max(marks) - min(marks)
    spread_ms = round(1000 * spread_frames / fps, 1)
    base.update(offsets=offsets, offsets_ms=offsets_ms, polarity=next(iter(polarities)),
                max_spread_ms=spread_ms)
    if spread_frames > fps // 2:
        base['message'] = 'Diferença acima de meio segundo. Verifique as entradas.'
        return base
    base.update(ok=True, confidence='high' if min_peak >= 60 else 'medium',
                message='Sincronismo consistente.' if min_peak >= 60 else 'Sincronismo consistente; contraste moderado.')
    return base


def _read_levels(buffer):
    key = buffer.current
    if not key:
        raise ValueError('Inicie a captura primeiro')
    run, _, end, files = buffer.window(key, None, 5)
    n = run.get('cameras', 1)
    if n < 2:
        raise ValueError('Selecione pelo menos duas câmeras')
    fps = run['fps']
    levels_by_camera = []
    errors = []
    for prefix in ['', 'B', 'C', 'D'][:n]:
        levels = []
        error = None
        try:
            for f in files:
                raw = subprocess.check_output(['ffmpeg', '-v', 'error', '-nostdin', '-threads', '2', '-i',
                    str(f.with_name(prefix + f.name)), '-an', '-vf', 'scale=8:8:flags=area,format=gray',
                    '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], timeout=6)
                if raw is None or len(raw) != 64 * fps:
                    raise ValueError('Segmento incompleto. Repita a calibração.')
                levels.extend(sum(raw[i:i + 64]) / 64 for i in range(0, len(raw), 64))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError, ValueError, TypeError) as exc:
            error = str(exc) or exc.__class__.__name__
            levels = None
        levels_by_camera.append(levels)
        errors.append(error)
    return levels_by_camera, fps, errors


def diagnose(buffer):
    """Lê as câmeras da tomada ativa e gera diagnóstico assistido."""
    levels, fps, errors = _read_levels(buffer)
    report = assist(levels, fps)
    failed = []
    for camera, error in zip(report['cameras'], errors):
        if error is not None:
            camera.update(ok=False, frame=None, peak=None, polarity=None, error=error)
            failed.append(camera['camera'])
    if failed:
        report.update(ok=False, offsets=None, offsets_ms=None, polarity=None,
                      max_spread_ms=None,
                      message='Falha ao ler a(s) câmera(s) ' + ', '.join(failed) + '. Verifique a captura e repita.')
    return report


def measure(buffer):
    report = diagnose(buffer)
    if not report['ok']:
        raise ValueError(report['message'])
    return report['offsets']
