"""Ligações multicâmera. Offset é o início da fonte em ticks de 60 Hz."""
from fractions import Fraction


def _schema(db):
    db.execute('CREATE TABLE IF NOT EXISTS angle_group(id INTEGER PRIMARY KEY)')
    db.execute('''CREATE TABLE IF NOT EXISTS angle_member(
        clip_id INTEGER PRIMARY KEY REFERENCES clip(id),
        group_id INTEGER NOT NULL REFERENCES angle_group(id),
        label TEXT NOT NULL, offset INTEGER NOT NULL)''')


def link(c, base, other, anchor, match, label):
    """Adiciona other ao grupo de base; ligações existentes são imutáveis.

    offset(other) = offset(base) + anchor*60/fps(base) - match*60/fps(other).
    Os quadros são índices da fonte, independentemente dos cortes do catálogo.
    """
    if any(type(x) is not int or not 0 < x <= 2**63-1 for x in (base, other)) or base == other:
        raise ValueError('Escolha dois clipes distintos com IDs válidos')
    if any(type(x) is not int or x < 0 for x in (anchor, match)):
        raise ValueError('Sincronismo deve usar quadros inteiros não negativos')
    if not isinstance(label, str) or not label.strip():
        raise ValueError('Informe o nome da câmera')
    db = c.db
    # SAVEPOINT também preserva a transação de quem chama.
    db.execute('SAVEPOINT angles_link')
    try:
        _schema(db)
        sources = []
        for ident, frame in ((base, anchor), (other, match)):
            row = db.execute('''SELECT c.round_id,f.frames,f.fps_num,f.fps_den
                FROM clip c LEFT JOIN file f ON f.id=c.file_id WHERE c.id=?''', (ident,)).fetchone()
            if row is None or row['frames'] is None:
                raise ValueError('Os clipes devem existir e ter fontes finalizadas')
            if row['fps_num'] not in (30*row['fps_den'], 60*row['fps_den']):
                raise ValueError('As fontes devem ter 30 ou 60 fps')
            if frame >= row['frames']:
                raise ValueError('Quadro de sincronismo fora da fonte')
            sources.append(row)
        if sources[0]['round_id'] != sources[1]['round_id']:
            raise ValueError('Os clipes devem pertencer à mesma sessão')
        if db.execute('SELECT 1 FROM angle_member WHERE clip_id=?', (other,)).fetchone():
            raise ValueError('A câmera já possui ligação; ligações anteriores são preservadas')
        member = db.execute('SELECT group_id,offset FROM angle_member WHERE clip_id=?', (base,)).fetchone()
        if member:
            group, offset = member['group_id'], member['offset']
            if db.execute('SELECT count(*) FROM angle_member WHERE group_id=?', (group,)).fetchone()[0] >= 8:
                raise ValueError('Um lance aceita no máximo 8 câmeras')
        else:
            group = db.execute('INSERT INTO angle_group DEFAULT VALUES').lastrowid
            offset = 0
            db.execute('INSERT INTO angle_member VALUES(?,?,?,?)', (base, group, 'Base', 0))
        offset += anchor*60*sources[0]['fps_den']//sources[0]['fps_num'] - match*60*sources[1]['fps_den']//sources[1]['fps_num']
        if not -2**63 <= offset < 2**63:
            raise ValueError('Sincronismo fora do limite permitido')
        db.execute('INSERT INTO angle_member VALUES(?,?,?,?)', (other, group, label.strip(), offset))
        db.execute('RELEASE angles_link')
    except Exception:
        db.execute('ROLLBACK TO angles_link')
        db.execute('RELEASE angles_link')
        raise


def plan_sequence(c, clip_id, angles=None, start=None, end=None):
    """Planeja cortes sincronizados para uma sequência de ângulos."""
    if type(clip_id) is not int or not 0 < clip_id <= 2**63-1:
        raise ValueError('Clipe sem outros ângulos vinculados')
    db = c.db
    _schema(db)
    member = db.execute('SELECT group_id FROM angle_member WHERE clip_id=?', (clip_id,)).fetchone()
    if member is None:
        raise ValueError('Clipe sem outros ângulos vinculados')
    group_id = member['group_id']
    rows = [dict(r) for r in db.execute('''SELECT am.clip_id,am.label,am.offset,c.start,c.end,
        f.frames,f.fps_num,f.fps_den FROM angle_member am JOIN clip c ON c.id=am.clip_id
        JOIN file f ON f.id=c.file_id WHERE am.group_id=? AND c.file_id IS NOT NULL''', (group_id,))]
    by_id = {r['clip_id']: r for r in rows}
    if clip_id not in by_id or len(rows) < 2:
        raise ValueError('Clipe sem outros ângulos vinculados')
    ref = by_id[clip_id]
    ref_start = (ref['start'] if ref['start'] is not None else 0) if start is None else start
    ref_end = (ref['end'] if ref['end'] is not None else ref['frames']) if end is None else end
    if (type(ref_start) is not int or type(ref_end) is not int or
            not 0 <= ref_start < ref_end <= ref['frames']):
        raise ValueError('Janela de corte inválida')
    if angles is None:
        order = [clip_id] + sorted(i for i in by_id if i != clip_id)
    else:
        if type(angles) is not list or not angles or any(type(i) is not int or i <= 0 or i not in by_id for i in angles):
            raise ValueError('Ângulo não pertence ao mesmo lance')
        order = angles
    t_start = Fraction(ref['offset']) + Fraction(ref_start * 60 * ref['fps_den'], ref['fps_num'])
    t_end = Fraction(ref['offset']) + Fraction(ref_end * 60 * ref['fps_den'], ref['fps_num'])
    items, skipped = [], []
    for ident in order:
        target = by_id[ident]
        rate = Fraction(target['fps_num'], 60 * target['fps_den'])
        raw_start = round((t_start - target['offset']) * rate)
        raw_end = round((t_end - target['offset']) * rate)
        s = max(0, min(target['frames'], raw_start))
        e = max(0, min(target['frames'], raw_end))
        if e <= s:
            skipped.append(ident)
        else:
            items.append({'id': ident, 'start': s, 'end': e})
    if not items:
        raise ValueError('Nenhum ângulo cobre a janela selecionada')
    return dict(group_id=group_id, clip_id=clip_id, items=items, skipped=skipped)


def list_angles(c):
    _schema(c.db)
    return [dict(r) for r in c.db.execute('SELECT group_id AS "group",clip_id AS id,label,offset FROM angle_member ORDER BY group_id,clip_id')]
