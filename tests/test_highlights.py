import os
import tempfile
import sqlite3
import unittest
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
from engine.backend.catalog import Catalog
import console

class HighlightsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Catalog(os.path.join(self.tmp.name, 'db.sqlite'))
        e = self.c.add_event('Event'); self.f = self.c.add_fight(e, 'Fight'); self.r = self.c.add_round(self.f, 1)
        self.ids = []
        for i in range(3):
            ident = self.c.mark(self.r, 'clip'); self.c.finish(ident, f'{i}.mp4', 100); self.ids.append(ident)
        self.c.add_sequence('queue')

    def tearDown(self):
        self.c.close(); self.tmp.cleanup()

    def test_tag_and_filter(self):
        self.c.tag_clips(self.ids[:2], athlete='  Ana  ', highlight=True)
        self.c.tag_clips([self.ids[1]], athlete='')
        self.assertEqual([self.ids[0]], [x['id'] for x in self.c.highlights(athlete=' ANA ')])
        self.assertEqual(3, len(self.c.highlights(only_highlights=False)))
        with self.assertRaises(ValueError): self.c.tag_clips([self.ids[0], 999], highlight=False)
        self.assertTrue(self.c._clip(self.ids[0])['highlight'])
        for args in (([], None, True), ([self.ids[0]], None, 1), ([self.ids[0]], None, None)):
            with self.assertRaises(ValueError): self.c.tag_clips(args[0], athlete=args[1], highlight=args[2])

    def test_queue_snapshot_append(self):
        self.c.tag_clips(self.ids, highlight=True)
        preserved = {'id': self.ids[0], 'speed': 1, 'start': 5, 'end': 50,
                     'curve': [50, 75, 100], 'crop': {'zoom': 2, 'x': .2, 'y': .7}}
        result = self.c.build_highlight_queue()
        self.assertEqual(3, result['total_queue'])
        self.c.reorder(1, [preserved])
        self.c.build_highlight_queue(append=True, speed=.5)
        self.assertEqual(preserved, self.c._sequence_items(1)[0])
        self.assertEqual(4, len(self.c._sequence_items(1)))
        self.c.restore_sequence(1)
        self.assertEqual(1, len(self.c._sequence_items(1)))
        with self.assertRaises(ValueError): self.c.build_highlight_queue(speed=True)
        with self.assertRaises(ValueError): self.c.build_highlight_queue(append=1)

    def test_legacy_migration_preserves_custom_marker(self):
        path = os.path.join(self.tmp.name, 'legacy.sqlite')
        db = sqlite3.connect(path)
        db.executescript('''
            CREATE TABLE event(id INTEGER PRIMARY KEY, name TEXT NOT NULL);
            CREATE TABLE fight(id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL, name TEXT NOT NULL);
            CREATE TABLE round(id INTEGER PRIMARY KEY, fight_id INTEGER NOT NULL, number INTEGER NOT NULL);
            CREATE TABLE file(id INTEGER PRIMARY KEY, path TEXT NOT NULL, frames INTEGER NOT NULL, fps_num INTEGER NOT NULL, fps_den INTEGER NOT NULL);
            CREATE TABLE clip(id INTEGER PRIMARY KEY, round_id INTEGER NOT NULL, name TEXT NOT NULL, marked_at TEXT NOT NULL DEFAULT '2020', file_id INTEGER, start INTEGER, end INTEGER, marker INTEGER);
            INSERT INTO event VALUES(1,'E'); INSERT INTO fight VALUES(1,1,'F'); INSERT INTO round VALUES(1,1,1);
            INSERT INTO file VALUES(1,'x',100,60,1);
            INSERT INTO clip(id,round_id,name,file_id,start,end,marker) VALUES(1,1,'POI test',1,0,20,5);
        ''')
        db.commit(); db.close()
        legacy = Catalog(path)
        try:
            self.assertEqual(5, legacy._clip(1)['marker'])
            self.assertEqual('', legacy._clip(1)['athlete'])
            self.assertEqual(0, legacy._clip(1)['highlight'])
        finally: legacy.close()

    def test_unicode_athlete_matching(self):
        self.c.tag_clips(self.ids[:2], athlete='JOÃO', highlight=True)
        self.c.tag_clips([self.ids[1]], athlete='João', highlight=True)
        self.assertEqual(1, len(self.c.athletes()))
        self.assertEqual([self.ids[0], self.ids[1]], [x['id'] for x in self.c.highlights(athlete='joão')])
        self.assertEqual([self.ids[0], self.ids[1]], [x['id'] for x in self.c.highlights(athlete='JOÃO')])
        result = self.c.build_highlight_queue(athlete='João')
        self.assertEqual(2, result['count'])
        self.assertEqual([self.ids[0], self.ids[1]], [x['id'] for x in self.c._sequence_items(1)])

    def test_console_actions_and_state(self):
        console.action(self.c, 'tag_clips', {'ids':[self.ids[0]],'athlete':'Kai','highlight':True})
        result = console.action(self.c, 'build_highlights', {'athlete':'kai'})
        self.assertEqual(1, result['count'])
        state = console.action(self.c, 'state', {})
        self.assertIn('Kai', state['athletes'])
        clip = next(x for x in state['clips'] if x['id']==self.ids[0])
        self.assertEqual(('Kai', True), (clip['athlete'], clip['highlight']))

if __name__ == '__main__': unittest.main()
