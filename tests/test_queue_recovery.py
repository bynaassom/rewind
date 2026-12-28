import json
import os
import sqlite3
import tempfile
import unittest
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'engine'))
from engine.backend.catalog import Catalog


class QueueRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Catalog(os.path.join(self.tmp.name, 'catalog.db'))
        event = self.c.add_event('E')
        fight = self.c.add_fight(event, 'F')
        self.round = self.c.add_round(fight, 1)
        self.seq = self.c.add_sequence('Q')
        self.ids = []
        for n in range(3):
            cid = self.c.mark(self.round, f'C{n}')
            self.c.finish(cid, f'{n}.mp4', 100)
            self.ids.append(cid)

    def tearDown(self):
        self.c.close()
        self.tmp.cleanup()

    def test_overwrite_clear_fields_and_repeat_dedup(self):
        original = [{'id': self.ids[0], 'speed': 1, 'start': 2, 'end': 40, 'curve': [30, 50, 80], 'crop': {'zoom': 2, 'x': .4, 'y': .5}}, self.ids[1]]
        self.c.reorder(self.seq, original)
        self.c.reorder(self.seq, [self.ids[2]])
        snaps = self.c.sequence_snapshots(self.seq)
        self.assertEqual(snaps[0]['items'][0]['curve'], [30, 50, 80])
        self.assertEqual(snaps[0]['items'][0]['crop'], original[0]['crop'])
        self.assertEqual((snaps[0]['items'][0]['speed'], snaps[0]['items'][0]['start'], snaps[0]['items'][0]['end']), (1, 2, 40))
        self.c.reorder(self.seq, [self.ids[1]])
        self.c.reorder(self.seq, [])
        self.assertEqual(self.c.sequence_snapshots(self.seq)[0]['items'][0]['id'], self.ids[1])
        self.c.reorder(self.seq, [])
        self.assertEqual(len(self.c.sequence_snapshots(self.seq)), 3)

    def test_restore_reversible_and_missing(self):
        self.c.reorder(self.seq, [self.ids[0], self.ids[1]])
        self.c.reorder(self.seq, [self.ids[2]])
        from console import action
        action(self.c, 'restore_queue', {})
        self.assertEqual([x['id'] for x in self.c.sequence(self.seq)['clips']], self.ids[:2])
        self.c.restore_sequence(self.seq)
        self.assertEqual([x['id'] for x in self.c.sequence(self.seq)['clips']], [self.ids[2]])
        self.c.reorder(self.seq, self.ids[:2])
        self.c.snapshot_sequence(self.seq)
        with self.c.db:
            self.c.db.execute('DELETE FROM sequence_item WHERE clip_id=?', (self.ids[0],))
            self.c.db.execute('DELETE FROM clip WHERE id=?', (self.ids[0],))
        # Snapshotting before deletion permits recovery without a dangling FK.
        result = self.c.restore_sequence(self.seq)
        self.assertEqual(result['skipped_missing'], 1)
        self.assertEqual(result['restored'], 1)

    def test_no_snapshot_empty_and_retention(self):
        with self.assertRaisesRegex(ValueError, 'Nenhum snapshot'):
            self.c.restore_sequence(self.seq)
        from console import action
        for invalid in (True, 1.0, '1', [], 2**64, 0, -1):
            with self.subTest(snapshot_id=invalid), self.assertRaisesRegex(ValueError, 'snapshot_id inválido'):
                action(self.c, 'restore_queue', {'snapshot_id': invalid})
        for n in range(22):
            self.c.reorder(self.seq, [self.ids[n % 3]])
        self.assertLessEqual(len(self.c.sequence_snapshots(self.seq, 50)), 20)

    def test_empty_queue_restore_is_reversible(self):
        self.c.reorder(self.seq, [self.ids[0]])
        self.c.reorder(self.seq, [])
        self.c.restore_sequence(self.seq)
        self.assertEqual([x['id'] for x in self.c.sequence(self.seq)['clips']], [self.ids[0]])
        self.c.restore_sequence(self.seq)
        self.assertEqual(self.c.sequence(self.seq)['clips'], [])

    def test_atomic_rollback(self):
        self.c.reorder(self.seq, [self.ids[0], self.ids[1]])
        from console import action
        with self.assertRaisesRegex(ValueError, 'Clipe indisponível'):
            action(self.c, 'delete_clips', {'ids': [self.ids[0], self.ids[1], 999]})
        self.assertIsNotNone(self.c.db.execute('SELECT 1 FROM clip WHERE id=?', (self.ids[0],)).fetchone())
        self.assertEqual([x['id'] for x in self.c.sequence(self.seq)['clips']], self.ids[:2])
        with self.assertRaises(KeyError):
            with self.c.db:
                self.c.db.execute('UPDATE clip SET name=? WHERE id=?', ('changed', self.ids[0]))
                self.c.reorder(self.seq, [999])
        self.assertEqual(self.c.db.execute('SELECT name FROM clip WHERE id=?', (self.ids[0],)).fetchone()[0], 'C0')
        self.assertEqual([x['id'] for x in self.c.sequence(self.seq)['clips']], self.ids[:2])

    def test_legacy_database_upgrade(self):
        path = os.path.join(self.tmp.name, 'legacy.db')
        legacy = Catalog(path)
        event = legacy.add_event('legacy event')
        fight = legacy.add_fight(event, 'legacy fight')
        round_id = legacy.add_round(fight, 1)
        sequence_id = legacy.add_sequence('legacy queue')
        clip_id = legacy.mark(round_id, 'legacy clip')
        legacy.finish(clip_id, 'legacy.mp4', 100)
        legacy.reorder(sequence_id, [clip_id])
        legacy.db.execute('DROP TABLE sequence_history')
        legacy.close()
        c = Catalog(path)
        self.assertIsNotNone(c.db.execute("SELECT name FROM sqlite_master WHERE name='sequence_history'").fetchone())
        self.assertEqual(c.db.execute('SELECT name FROM clip WHERE id=?', (clip_id,)).fetchone()[0], 'legacy clip')
        self.assertEqual([x['id'] for x in c._sequence_items(sequence_id)], [clip_id])
        c.close()


if __name__ == '__main__':
    unittest.main()
