import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'engine'))

from backend.catalog import Catalog
from fightbuffer import Buffer
import console


class ConfigurableCards(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Catalog(Path(self.tmp.name) / 'catalog.db')
        self.addCleanup(self.db.close)
        with self.db.db:
            self.db.db.execute("INSERT INTO event VALUES(1,'Bancada')")
            for fight, title in ((1, 'Ana × Bruna'), (2, 'Carlos × Diego')):
                self.db.db.execute('INSERT INTO fight VALUES(?,1,?)', (fight,title))
                self.db.db.executemany('INSERT INTO round(fight_id,number) VALUES(?,?)', [(fight,n) for n in range(1,4)])
            self.db.db.execute("INSERT INTO sequence VALUES(1,'Resumo')")
            self.db.db.execute("INSERT INTO file(path,frames,fps_num,fps_den) VALUES('legacy.mp4',180,60,1)")
            self.db.db.execute("INSERT INTO clip(id,round_id,name,file_id,start,end) VALUES(1,3,'Legacy',1,0,180)")
        self.buffer = Buffer(Path(self.tmp.name) / 'buffer')
        self.old_buffer = console.buffer
        console.buffer = self.buffer
        self.addCleanup(setattr, console, 'buffer', self.old_buffer)

    def test_existing_catalog_and_saved_runs_are_preserved(self):
        run = self.buffer.begin(2, 3, 60).parent
        key = run.name
        self.assertEqual(self.db.db.execute('SELECT count(*) FROM fight').fetchone()[0], 2)
        self.assertEqual(self.db.db.execute('SELECT count(*) FROM round').fetchone()[0], 6)
        self.buffer.current = None
        self.assertEqual(json.loads((run / 'fight.json').read_text())['fight'], 2)
        self.assertEqual(self.db.db.execute('SELECT name FROM fight WHERE id=1').fetchone()[0], 'Ana × Bruna')
        self.assertEqual(self.db.db.execute('SELECT name FROM clip WHERE id=1').fetchone()[0], 'Legacy')
        self.assertTrue(key in self.buffer.runs)
        reopened_buffer = Buffer(Path(self.tmp.name) / 'buffer')
        self.assertIn(key, reopened_buffer.runs)
        reopened_catalog = Catalog(Path(self.tmp.name) / 'catalog.db')
        self.addCleanup(reopened_catalog.close)
        self.assertEqual(reopened_catalog.db.execute('SELECT count(*) FROM fight').fetchone()[0], 2)
        self.assertEqual(reopened_catalog.db.execute('SELECT name FROM clip WHERE id=1').fetchone()[0], 'Legacy')

    def test_add_round_switch_clip_edit_and_safe_guards(self):
        created = console.action(self.db, 'add_fight', {'title':'Luta 3', 'rounds':5})
        fight = created['id']
        self.assertEqual(console.action(self.db, 'state', {})['fights'][-1],
                         {'id':fight, 'title':'Luta 3', 'rounds':[1,2,3,4,5]})
        path = self.buffer.begin(fight, 4, 60)
        key = self.buffer.current
        console.action(self.db, 'round', {'key':key, 'round':'5'})
        self.assertEqual(self.buffer.runs[key]['rounds'][-1][1], 5)
        self.buffer.current = None
        self.db.db.execute("INSERT INTO file(path,frames,fps_num,fps_den) VALUES('x.mp4',600,60,1)")
        file_id = self.db.db.execute("SELECT id FROM file WHERE path='x.mp4'").fetchone()[0]
        round_id = self.db.db.execute('SELECT id FROM round WHERE fight_id=? AND number=5',(fight,)).fetchone()[0]
        self.db.db.execute("INSERT INTO clip(id,round_id,name,file_id,start,end) VALUES(2,?,'POI',?,0,300)",(round_id,file_id))
        console.action(self.db, 'save', {'queue':[], 'clips':[{'id':2,'name':'Editado','start':10,'end':200,'fight':fight,'round':5}]})
        self.assertEqual(tuple(self.db.db.execute('SELECT name,end FROM clip WHERE id=2').fetchone()), ('Editado',200))
        with self.assertRaisesRegex(ValueError, 'clipes ou tomadas'):
            console.action(self.db,'update_fight',{'id':fight,'rounds':4})
        with self.assertRaisesRegex(ValueError, 'clipes ou tomadas'):
            console.action(self.db,'remove_fight',{'id':fight})
        protected = console.action(self.db, 'add_fight', {'rounds':5})['id']
        session = self.buffer.begin(protected, 5, 60)
        self.buffer.current = None
        with self.assertRaisesRegex(ValueError, 'clipes ou tomadas'):
            console.action(self.db,'update_fight',{'id':protected,'rounds':4})
        with self.assertRaisesRegex(ValueError, 'clipes ou tomadas'):
            console.action(self.db,'remove_fight',{'id':protected})

    def test_invalid_positive_integer_inputs_are_rejected(self):
        self.buffer.begin(1,1,60)
        key = self.buffer.current
        invalid = (True, False, 1.9, 0, -1, 'abc')
        for value in invalid:
            with self.subTest(operation='start', value=value):
                with self.assertRaises(ValueError):
                    console.action(self.db, 'start', {'fight':value,'round':1})
            with self.subTest(operation='round', value=value):
                with self.assertRaises(ValueError):
                    console.action(self.db, 'round', {'key':key,'round':value})
            for operation, body in (
                ('add_fight', {'rounds':value}),
                ('update_fight', {'id':1,'rounds':value}),
                ('update_fight', {'id':value,'title':'Renomeada'}),
                ('remove_fight', {'id':value}),
            ):
                with self.subTest(operation=operation, body=body):
                    with self.assertRaises(ValueError):
                        console.action(self.db, operation, body)

    def test_swift_selectors_keep_engine_round_in_sync(self):
        source = (ROOT / 'Rewind.swift').read_text()
        self.assertIn('send("round",["key":current,"round":number]', source)
        self.assertIn('set:{d.selectRound($0)}', source)
        select_round = source.split('func selectRound(_ number:Int){', 1)[1].split('\n }', 1)[0]
        self.assertLess(select_round.index('if live && busy {return}'), select_round.index('round=number'))
        self.assertIn('.frame(width:65).disabled(d.busy)', source)
        self.assertIn('.frame(maxWidth:150).disabled(d.live)', source)

    def test_buffer_positive_integer_ids_and_catalog_round_validation(self):
        path = self.buffer.begin(3,1,60)
        self.assertEqual(path.parent.name, self.buffer.current)
        self.buffer.change(self.buffer.current,4)
        with self.assertRaisesRegex(ValueError, 'não existem'):
            console.action(self.db, 'round', {'key':self.buffer.current, 'round':'5'})


if __name__ == '__main__':
    unittest.main()
