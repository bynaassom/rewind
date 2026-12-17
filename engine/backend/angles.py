"""Ligações multicâmera. Offset é o início da fonte em ticks de 60 Hz."""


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
            raise ValueError('Os clipes devem pertencer ao mesmo round')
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


def list_angles(c):
    _schema(c.db)
    return [dict(r) for r in c.db.execute('SELECT group_id AS "group",clip_id AS id,label,offset FROM angle_member ORDER BY group_id,clip_id')]
