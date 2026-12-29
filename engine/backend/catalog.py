"""Catálogo local; não captura, altera ou reproduz mídia."""
import sqlite3, json, math, unicodedata
from fractions import Fraction


def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError('Esperado inteiro >= %s' % minimum)
    return value


def name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Nome vazio')
    return value


class Catalog:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS fight(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES event(id), name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS round(id INTEGER PRIMARY KEY, fight_id INTEGER NOT NULL REFERENCES fight(id), number INTEGER NOT NULL CHECK(number>0), UNIQUE(fight_id,number));
        CREATE TABLE IF NOT EXISTS file(id INTEGER PRIMARY KEY, path TEXT NOT NULL, frames INTEGER NOT NULL CHECK(frames>0), fps_num INTEGER NOT NULL CHECK(fps_num>0), fps_den INTEGER NOT NULL CHECK(fps_den>0));
        CREATE TABLE IF NOT EXISTS clip(id INTEGER PRIMARY KEY, round_id INTEGER NOT NULL REFERENCES round(id), name TEXT NOT NULL, marked_at TEXT NOT NULL DEFAULT(strftime('%Y-%m-%dT%H:%M:%fZ','now')), file_id INTEGER REFERENCES file(id), start INTEGER, end INTEGER, CHECK((file_id IS NULL AND start IS NULL AND end IS NULL) OR (file_id IS NOT NULL AND start>=0 AND end>start)));
        -- Old catalogs use INTEGER PRIMARY KEY. Keep their original tables intact
        -- and never recycle a deleted ID referenced in a capture log.
        CREATE TABLE IF NOT EXISTS clip_watermark(singleton INTEGER PRIMARY KEY CHECK(singleton=1), highest INTEGER NOT NULL);
        CREATE VIEW IF NOT EXISTS next_clip_id AS
          SELECT max(coalesce((SELECT max(id) FROM clip),0),
                     coalesce((SELECT highest FROM clip_watermark WHERE singleton=1),0))+1 AS value;
        CREATE TABLE IF NOT EXISTS sequence(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sequence_item(sequence_id INTEGER NOT NULL REFERENCES sequence(id), position INTEGER NOT NULL CHECK(position>=0), clip_id INTEGER NOT NULL REFERENCES clip(id), PRIMARY KEY(sequence_id,position));
        CREATE TABLE IF NOT EXISTS sequence_history(id INTEGER PRIMARY KEY AUTOINCREMENT, sequence_id INTEGER NOT NULL REFERENCES sequence(id), created_at REAL NOT NULL, items_json TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS clip_bounds_insert BEFORE INSERT ON clip WHEN NEW.file_id IS NOT NULL BEGIN
          SELECT CASE WHEN NEW.end > (SELECT frames FROM file WHERE id=NEW.file_id) THEN RAISE(ABORT,'invalid bounds') END;
        END;
        CREATE TRIGGER IF NOT EXISTS clip_bounds_update BEFORE UPDATE ON clip WHEN NEW.file_id IS NOT NULL BEGIN
          SELECT CASE WHEN NEW.end > (SELECT frames FROM file WHERE id=NEW.file_id) THEN RAISE(ABORT,'invalid bounds') END;
        END;
        ''')

        clip_columns = {r['name'] for r in self.db.execute('PRAGMA table_info(clip)')}
        with self.db:
            if 'tint' not in clip_columns:
                self.db.execute('ALTER TABLE clip ADD COLUMN tint INTEGER NOT NULL DEFAULT 0')
            if 'marker' not in clip_columns:
                self.db.execute('ALTER TABLE clip ADD COLUMN marker INTEGER')
                self.db.execute("""UPDATE clip SET marker=end-1 WHERE end IS NOT NULL AND
                    (name LIKE 'POI %' OR name LIKE 'TREINO · POI %' OR name LIKE 'PGM POI %'
                     OR EXISTS (SELECT 1 FROM clip AS src WHERE src.file_id=clip.file_id AND src.id<clip.id))""")
            if 'athlete' not in clip_columns:
                self.db.execute("ALTER TABLE clip ADD COLUMN athlete TEXT NOT NULL DEFAULT ''")
            if 'highlight' not in clip_columns:
                self.db.execute('ALTER TABLE clip ADD COLUMN highlight INTEGER NOT NULL DEFAULT 0 CHECK(highlight IN (0,1))')
        columns = {r['name'] for r in self.db.execute('PRAGMA table_info(sequence_item)')}
        if 'speed' not in columns:
            with self.db:
                self.db.execute('ALTER TABLE sequence_item ADD COLUMN speed REAL NOT NULL DEFAULT 1 CHECK(speed IN (1,0.5,0.25))')

        with self.db:
            if 'crop' not in columns:
                self.db.execute('ALTER TABLE sequence_item ADD COLUMN crop TEXT')
            if 'curve' not in columns:
                self.db.execute('ALTER TABLE sequence_item ADD COLUMN curve TEXT')
            for column in ('start', 'end'):
                if column not in columns:
                    self.db.execute(f'ALTER TABLE sequence_item ADD COLUMN {column} INTEGER')

    @staticmethod
    def queue_items(queue):
        if type(queue) is not list:
            raise ValueError('Fila deve ser lista')
        result = []
        for item in queue:
            if type(item) is int:
                item = {'id': item, 'speed': 1}
            if type(item) is not dict or set(item)-{'curve','crop'} not in ({'id', 'speed'}, {'id', 'speed', 'start', 'end'}):
                raise ValueError('Item deve conter id e speed')
            ident, speed = item['id'], item['speed']
            integer(ident, 1)
            if ident > 9223372036854775807 or type(speed) not in (int, float) or speed not in (1, 0.5, 0.25):
                raise ValueError('ID ou velocidade inválida')
            normalized = {'id': ident, 'speed': speed}
            if 'crop' in item:
                v=item['crop']
                if type(v)!=dict or set(v)!={'zoom','x','y'} or any(type(x) not in (float,int) for x in v.values()) or not (1<=v['zoom']<=4 and 0<=v['x']<=1 and 0<=v['y']<=1):
                    raise ValueError('Zoom inválido')
                normalized['crop']=v
            if 'curve' in item:
                v=item['curve']
                if speed!=1 or type(v)!=list or not 3<=len(v)<=9 or any(type(x)!=int or not 25<=x<=100 for x in v):
                    raise ValueError('Curva inválida')
                normalized['curve']=v
            if 'start' in item:
                start, end = item['start'], item['end']
                integer(start)
                integer(end, 1)
                if not start < end <= 9223372036854775807:
                    raise ValueError('Corte inválido')
                normalized.update(start=start, end=end)
            result.append(normalized)
        return result

    def close(self):
        self.db.close()

    def _insert(self, sql, values):
        with self.db:
            return self.db.execute(sql, values).lastrowid

    def add_event(self, title):
        return self._insert('INSERT INTO event(name) VALUES(?)', (name(title),))

    def add_fight(self, event_id, title):
        return self._insert('INSERT INTO fight(event_id,name) VALUES(?,?)', (event_id, name(title)))

    def add_round(self, fight_id, number):
        return self._insert('INSERT INTO round(fight_id,number) VALUES(?,?)', (fight_id, integer(number, 1)))

    def mark(self, round_id, title):
        """Chamar no instante da marcação, antes de iniciar gravação assíncrona."""
        return self._insert('INSERT INTO clip(id,round_id,name) VALUES((SELECT value FROM next_clip_id),?,?)', (round_id, name(title)))

    def preview_poi(self, source, end, seconds):
        row = self.db.execute('SELECT c.round_id,c.file_id,f.frames,f.fps_num,f.fps_den FROM clip c JOIN file f ON f.id=c.file_id WHERE c.id=?', (integer(source,1),)).fetchone()
        if not row or seconds not in (3,5,10,15) or integer(end,1)>row['frames']:
            raise ValueError('Marcação fora do vídeo')
        fps = row['fps_num']//row['fps_den']
        start = max(0,end-seconds*fps)
        m,s = divmod((end-1)//fps,60)
        title = f'POI {m:02}:{s:02} · Q{end-1}'
        return self._insert('INSERT INTO clip(id,round_id,name,file_id,start,end,marker) VALUES((SELECT value FROM next_clip_id),?,?,?,?,?,?)',
                            (row['round_id'],title,row['file_id'],start,end,end-1))

    def _clip(self, clip_id):
        row = self.db.execute('SELECT * FROM clip WHERE id=?', (clip_id,)).fetchone()
        if row is None:
            raise KeyError(clip_id)
        return row

    def finish(self, clip_id, path, frames, fps_num=60, fps_den=1):
        """Finaliza pelo ID da marca, sem consultar luta ativa. Uma única vez."""
        name(path)
        for v in (frames, fps_num, fps_den):
            integer(v, 1)
        with self.db:
            if self._clip(clip_id)['file_id'] is not None:
                raise ValueError('Lance já finalizado')
            file_id = self.db.execute('INSERT INTO file(path,frames,fps_num,fps_den) VALUES(?,?,?,?)', (path, frames, fps_num, fps_den)).lastrowid
            self.db.execute('UPDATE clip SET file_id=?,start=0,end=? WHERE id=?', (file_id, frames, clip_id))

    def trim(self, clip_id, start, end):
        integer(start)
        integer(end, 1)
        with self.db:
            clip = self._clip(clip_id)
            file = self.db.execute('SELECT * FROM file WHERE id=?', (clip['file_id'],)).fetchone()
            if file is None or not start < end <= file['frames']:
                raise ValueError('Corte inválido')
            self.db.execute('UPDATE clip SET start=?,end=? WHERE id=?', (start, end, clip_id))

    def edit(self, clip_id, title=None, round_id=None):
        with self.db:
            self._clip(clip_id)
            if title is not None:
                self.db.execute('UPDATE clip SET name=? WHERE id=?', (name(title), clip_id))
            if round_id is not None:
                self.db.execute('UPDATE clip SET round_id=? WHERE id=?', (round_id, clip_id))

    def clips(self, fight_id=None):
        sql = '''SELECT c.*,r.number AS round_number,r.fight_id,f.event_id,a.path,a.frames,a.fps_num,a.fps_den FROM clip c JOIN round r ON r.id=c.round_id JOIN fight f ON f.id=r.fight_id LEFT JOIN file a ON a.id=c.file_id'''
        args = ()
        if fight_id is not None:
            sql += ' WHERE r.fight_id=?'
            args = (fight_id,)
        return [dict(r) for r in self.db.execute(sql+' ORDER BY c.id', args)]

    @staticmethod
    def _athlete(value):
        if not isinstance(value, str):
            raise ValueError('Atleta inválido')
        return value.strip()[:80]

    def tag_clips(self, clip_ids, athlete=None, highlight=None):
        if type(clip_ids) is not list or not clip_ids or any(type(i) is not int or not 0 < i < 2**63 for i in clip_ids):
            raise ValueError('Informe IDs inteiros positivos')
        if athlete is None and highlight is None:
            raise ValueError('Informe atleta ou destaque')
        if athlete is not None: athlete = self._athlete(athlete)
        if highlight is not None and type(highlight) is not bool:
            raise ValueError('Destaque deve ser booleano')
        with self.db:
            for ident in set(clip_ids):
                fields, values = [], []
                if athlete is not None: fields.append('athlete=?'); values.append(athlete)
                if highlight is not None: fields.append('highlight=?'); values.append(int(highlight))
                values.append(ident)
                if self.db.execute('UPDATE clip SET '+','.join(fields)+' WHERE id=?', values).rowcount != 1:
                    raise ValueError('Clipe indisponível')

    @staticmethod
    def _athlete_key(value):
        return unicodedata.normalize('NFC', value.strip()).casefold()

    def highlights(self, fight_id=None, round_number=None, athlete=None, only_highlights=True):
        for value in (fight_id, round_number):
            if value is not None and (type(value) is not int or value <= 0): raise ValueError('Filtro inválido')
        if athlete is not None and not isinstance(athlete, str): raise ValueError('Atleta inválido')
        if type(only_highlights) is not bool: raise ValueError('Filtro inválido')
        sql = 'SELECT c.*,r.number AS round_number,r.fight_id FROM clip c JOIN round r ON r.id=c.round_id JOIN fight f ON f.id=r.fight_id WHERE c.file_id IS NOT NULL'
        args = []
        if fight_id is not None: sql += ' AND r.fight_id=?'; args.append(fight_id)
        if round_number is not None: sql += ' AND r.number=?'; args.append(round_number)
        if only_highlights: sql += ' AND c.highlight=1'
        target = self._athlete_key(athlete) if athlete is not None and athlete.strip() else None
        rows = [dict(row) for row in self.db.execute(sql+' ORDER BY c.marked_at ASC,c.id ASC', args)]
        return [row for row in rows if target is None or self._athlete_key(row['athlete']) == target]

    def athletes(self):
        values = [row[0] for row in self.db.execute("SELECT trim(athlete) FROM clip WHERE file_id IS NOT NULL AND trim(athlete)<>''")]
        result, seen = [], set()
        for value in sorted(values, key=lambda s: (self._athlete_key(s), s)):
            key = self._athlete_key(value)
            if key not in seen:
                seen.add(key)
                result.append(value)
        return result

    def build_highlight_queue(self, sequence_id=1, fight_id=None, round_number=None, athlete=None, only_highlights=True, speed=1, append=False):
        if type(speed) not in (int,float) or speed not in (1,0.5,0.25): raise ValueError('Velocidade inválida')
        if type(append) is not bool: raise ValueError('Modo append inválido')
        selected = self.highlights(fight_id, round_number, athlete, only_highlights)
        if not selected: raise ValueError('Nenhum destaque encontrado para o filtro')
        new_items = [{'id': c['id'], 'speed': speed} for c in selected]
        final_items = (self._sequence_items(sequence_id) if append else []) + new_items
        if len(final_items)>40: raise ValueError('Limite de 40 lances na bancada')
        final_items = self.queue_items(final_items)
        with self.db:
            if not self.db.execute('SELECT 1 FROM sequence WHERE id=?',(sequence_id,)).fetchone(): raise KeyError(sequence_id)
            if self._sequence_items(sequence_id) != final_items:
                self._snapshot_sequence(sequence_id, allow_empty=True)
                self.db.execute('DELETE FROM sequence_item WHERE sequence_id=?',(sequence_id,))
                self.db.executemany('INSERT INTO sequence_item(sequence_id,position,clip_id,speed,start,end,curve,crop) VALUES(?,?,?,?,?,?,?,?)', [(sequence_id,n,x['id'],x['speed'],x.get('start'),x.get('end'),json.dumps(x['curve']) if 'curve' in x else None,json.dumps(x['crop']) if 'crop' in x else None) for n,x in enumerate(final_items)])
        return dict(count=len(selected),total_queue=len(final_items),fight_id=fight_id,round_number=round_number,athlete=athlete.strip()[:80] if isinstance(athlete,str) and athlete.strip() else None)

    def build_multicam_queue(self, sequence_id=1, clip_id=None, angles=None, start=None, end=None, speed=1, append=False):
        if type(speed) not in (int,float) or speed not in (1,0.5,0.25): raise ValueError('Velocidade inválida')
        if type(append) is not bool: raise ValueError('Modo append inválido')
        try:
            from . import angles as angles_mod
        except ImportError:
            import angles as angles_mod
        plan = angles_mod.plan_sequence(self, clip_id, angles=angles, start=start, end=end)
        new_items = [{'id': x['id'], 'speed': speed, 'start': x['start'], 'end': x['end']} for x in plan['items']]
        final_items = (self._sequence_items(sequence_id) if append else []) + new_items
        if len(final_items) > 40: raise ValueError('Limite de 40 lances na bancada')
        final_items = self.queue_items(final_items)
        with self.db:
            if not self.db.execute('SELECT 1 FROM sequence WHERE id=?',(sequence_id,)).fetchone(): raise KeyError(sequence_id)
            if self._sequence_items(sequence_id) != final_items:
                self._snapshot_sequence(sequence_id, allow_empty=True)
                self.db.execute('DELETE FROM sequence_item WHERE sequence_id=?',(sequence_id,))
                self.db.executemany('INSERT INTO sequence_item(sequence_id,position,clip_id,speed,start,end,curve,crop) VALUES(?,?,?,?,?,?,?,?)', [(sequence_id,n,x['id'],x['speed'],x.get('start'),x.get('end'),json.dumps(x['curve']) if 'curve' in x else None,json.dumps(x['crop']) if 'crop' in x else None) for n,x in enumerate(final_items)])
        return dict(count=len(new_items), total_queue=len(final_items), group_id=plan['group_id'], clip_id=clip_id, skipped=plan['skipped'])

    def add_sequence(self, title):
        return self._insert('INSERT INTO sequence(name) VALUES(?)', (name(title),))

    def _sequence_items(self, sequence_id):
        rows = self.db.execute('SELECT clip_id AS id,speed,start,end,curve,crop FROM sequence_item WHERE sequence_id=? ORDER BY position', (sequence_id,))
        result = []
        for row in rows:
            item = dict(row)
            for key in ('curve', 'crop'):
                if item[key] is not None: item[key] = json.loads(item[key])
                else: item.pop(key)
            if item['start'] is None: item.pop('start'); item.pop('end')
            result.append(item)
        return result

    def _snapshot_sequence(self, sequence_id, max_snapshots=20, allow_empty=False):
        items = self._sequence_items(sequence_id)
        if not items and not allow_empty: return None
        latest = self.db.execute('SELECT items_json FROM sequence_history WHERE sequence_id=? ORDER BY id DESC LIMIT 1', (sequence_id,)).fetchone()
        encoded = json.dumps(items, separators=(',', ':'), sort_keys=True)
        if latest and latest['items_json'] == encoded: return None
        cur = self.db.execute('INSERT INTO sequence_history(sequence_id,created_at,items_json) VALUES(?,?,?)', (sequence_id, __import__('time').time(), encoded))
        self.db.execute('DELETE FROM sequence_history WHERE sequence_id=? AND id NOT IN (SELECT id FROM sequence_history WHERE sequence_id=? ORDER BY id DESC LIMIT ?)', (sequence_id, sequence_id, max_snapshots))
        return cur.lastrowid

    def snapshot_sequence(self, sequence_id, max_snapshots=20):
        if self.db.in_transaction:
            return self._snapshot_sequence(sequence_id, max_snapshots)
        with self.db:
            return self._snapshot_sequence(sequence_id, max_snapshots)

    def sequence_snapshots(self, sequence_id, limit=10):
        result = []
        for row in self.db.execute('SELECT id,created_at,items_json FROM sequence_history WHERE sequence_id=? ORDER BY id DESC LIMIT ?', (sequence_id, limit)):
            items = json.loads(row['items_json'])
            available = [i for i in items if self.db.execute('SELECT 1 FROM clip WHERE id=?', (i['id'],)).fetchone()]
            result.append(dict(id=row['id'], created_at=row['created_at'], count=len(items), available=len(available), missing=len(items)-len(available), items=items))
        return result

    def restore_sequence(self, sequence_id, snapshot_id=None):
        if snapshot_id is not None and (type(snapshot_id) is not int or not 1 <= snapshot_id <= 9223372036854775807):
            raise ValueError('snapshot_id inválido')
        with self.db:
            if snapshot_id is None:
                row = self.db.execute('SELECT id,items_json FROM sequence_history WHERE sequence_id=? ORDER BY id DESC LIMIT 1', (sequence_id,)).fetchone()
            else:
                row = self.db.execute('SELECT id,items_json FROM sequence_history WHERE sequence_id=? AND id=?', (sequence_id, snapshot_id)).fetchone()
            if not row: raise ValueError('Nenhum snapshot de fila disponível')
            valid = []
            skipped = 0
            for item in json.loads(row['items_json']):
                clip = self.db.execute('SELECT c.id,c.start,c.end,f.frames FROM clip c LEFT JOIN file f ON f.id=c.file_id WHERE c.id=?', (item['id'],)).fetchone()
                if not clip: skipped += 1; continue
                copy = dict(item)
                start, end = copy.get('start', clip['start']), copy.get('end', clip['end'])
                if start is None or end is None or start < 0 or end <= start or clip['frames'] is None: start, end = clip['start'], clip['end']
                if start is None or end is None or end > clip['frames']: start, end = clip['start'], clip['end']
                if start is None or end is None: skipped += 1; continue
                copy['start'], copy['end'] = start, end
                valid.append(copy)
            if not valid and json.loads(row['items_json']): raise ValueError('Nenhum clipe do snapshot está mais disponível')
            if self._sequence_items(sequence_id) != valid: self._snapshot_sequence(sequence_id, allow_empty=True)
            self.db.execute('DELETE FROM sequence_item WHERE sequence_id=?', (sequence_id,))
            self.db.executemany('INSERT INTO sequence_item(sequence_id,position,clip_id,speed,start,end,curve,crop) VALUES(?,?,?,?,?,?,?,?)', [(sequence_id,n,i['id'],i.get('speed',1),i.get('start'),i.get('end'),json.dumps(i['curve']) if 'curve' in i else None,json.dumps(i['crop']) if 'crop' in i else None) for n,i in enumerate(valid)])
            return dict(snapshot_id=row['id'], restored=len(valid), skipped_missing=skipped)

    def reorder(self, sequence_id, clip_ids):
        """Substitui lista atomicamente; permite repetir lances."""
        items = self.queue_items(clip_ids)
        with self.db:
            if self.db.execute('SELECT id FROM sequence WHERE id=?', (sequence_id,)).fetchone() is None:
                raise KeyError(sequence_id)
            current = self._sequence_items(sequence_id)
            if current and current != items: self.snapshot_sequence(sequence_id)
            for item in items:
                clip_id = item['id']
                clip = self._clip(clip_id)
                if clip['file_id'] is None:
                    raise ValueError('Lance pendente')
                if 'start' in item:
                    frames = self.db.execute('SELECT frames FROM file WHERE id=?', (clip['file_id'],)).fetchone()['frames']
                    if item['end'] > frames:
                        raise ValueError('Corte inválido')
            self.db.execute('DELETE FROM sequence_item WHERE sequence_id=?', (sequence_id,))
            self.db.executemany('INSERT INTO sequence_item(sequence_id,position,clip_id,speed,start,end,curve,crop) VALUES(?,?,?,?,?,?,?,?)', [(sequence_id, i, c['id'], c['speed'], c.get('start'), c.get('end'),json.dumps(c['curve']) if 'curve' in c else None,json.dumps(c['crop']) if 'crop' in c else None) for i, c in enumerate(items)])

    def sequence(self, sequence_id):
        if self.db.execute('SELECT id FROM sequence WHERE id=?', (sequence_id,)).fetchone() is None:
            raise KeyError(sequence_id)
        rows = [dict(r) for r in self.db.execute('''SELECT c.*,a.path,a.fps_num,a.fps_den,s.speed,s.crop,s.curve,s.start AS item_start,s.end AS item_end FROM sequence_item s JOIN clip c ON c.id=s.clip_id JOIN file a ON a.id=c.file_id WHERE sequence_id=? ORDER BY position''', (sequence_id,))]
        for row in rows:
            crop=row.pop('crop')
            if crop: row['crop']=json.loads(crop)
            curve=row.pop('curve')
            if curve: row['curve']=json.loads(curve)
            start, end = row.pop('item_start'), row.pop('item_end')
            if start is not None:
                row.update(start=start, end=end)
        def length(r):
            n=r['end']-r['start']
            if 'curve' not in r:
                return Fraction(n*r['fps_den'],r['fps_num'])/Fraction(r['speed'])
            total=0
            rates=r['curve']
            for i in range(n):
                x=(i+.5)*(len(rates)-1)/n
                k=int(x)
                u=x-k
                speed=(rates[k]+(rates[k+1]-rates[k])*u*u*(3-2*u))/100
                total+=60/(r['fps_num']/r['fps_den'])/speed
            return Fraction(math.ceil(total),60)
        duration=sum(map(length,rows),Fraction())
        return {'clips': rows, 'duration_num': duration.numerator, 'duration_den': duration.denominator}
