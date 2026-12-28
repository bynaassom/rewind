"""Diagnósticos de espaço e autonomia do buffer de tomadas."""
import re
import shutil
from pathlib import Path

_SEGMENT = re.compile(r'[BCD]?([0-9]{8})\.ts')


def disk_autonomy(root, runs, current, seconds_by_key, free_bytes=None,
                  reserve_bytes=2 * 1024**3):
    """Calcula uso, taxa recente e autonomia sem alterar o estado do buffer."""
    root = Path(root)
    if free_bytes is None:
        free_bytes = shutil.disk_usage(root).free
    buffer_bytes = active_bytes = reclaimable_bytes = reclaimable_runs = 0
    write_bps = None

    def folder_size(folder):
        total = 0
        if folder.is_symlink() or not folder.is_dir():
            return total
        for path in folder.rglob('*'):
            if path.is_symlink():
                continue
            try:
                if path.is_file():
                    total += path.stat().st_size
            except OSError:
                continue
        return total

    for key, run in runs.items():
        folder = root / key
        size = folder_size(folder)
        buffer_bytes += size
        if key == current:
            active_bytes += size
        elif run.get('expires') is not None or key != current:
            reclaimable_bytes += size
            reclaimable_runs += 1

    if current in runs:
        seconds = seconds_by_key.get(current, 0)
        if seconds > 0:
            folder = root / current
            indexes = {}
            if not folder.is_symlink() and folder.is_dir():
                for path in folder.iterdir():
                    match = _SEGMENT.fullmatch(path.name)
                    if match and not path.is_symlink() and path.is_file():
                        index = int(match.group(1))
                        if index < seconds:
                            indexes.setdefault(index, []).append(path)
            selected = sorted(indexes)[-30:]
            if selected:
                bytes_written = sum(p.stat().st_size for i in selected for p in indexes[i])
                write_bps = bytes_written / len(selected)

    raw_autonomy_minutes = (max(0, free_bytes - reserve_bytes) / write_bps / 60
                            if write_bps is not None and write_bps > 0 else None)
    autonomy_minutes = round(raw_autonomy_minutes, 1) if raw_autonomy_minutes is not None else None
    if free_bytes < 3 * 10**9 or (raw_autonomy_minutes is not None and raw_autonomy_minutes < 10.0):
        level = 'critical'
    elif free_bytes < 10 * 10**9 or (raw_autonomy_minutes is not None and raw_autonomy_minutes < 30.0):
        level = 'warn'
    else:
        level = 'ok'
    if level == 'critical':
        summary = 'Espaço crítico: libere disco ou reduza a gravação.'
    elif level == 'warn':
        summary = 'Atenção: autonomia ou espaço em disco baixos.'
    elif autonomy_minutes is None:
        summary = 'Disco disponível; autonomia será estimada durante a gravação.'
    else:
        summary = f'Disco disponível; autonomia estimada de {autonomy_minutes:.1f} min.'
    return dict(free_bytes=free_bytes, free_gb=round(free_bytes / 1e9, 2),
                reserve_bytes=reserve_bytes, buffer_bytes=buffer_bytes,
                active_bytes=active_bytes, reclaimable_bytes=reclaimable_bytes,
                reclaimable_runs=reclaimable_runs, write_bps=write_bps,
                autonomy_minutes=autonomy_minutes, level=level, summary=summary)
