import os
import tempfile
import unittest

from backend.catalog import Catalog
from backend import angles


class MulticamSequenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Catalog(os.path.join(self.tmp.name, 'catalog.sqlite'))
        event = self.c.add_event('Event')
        fight = self.c.add_fight(event, 'Fight')
        self.round = self.c.add_round(fight, 1)
        self.ids = []
        for i, (frames, fps) in enumerate(((600, 60), (300, 30), (600, 60), (100, 60))):
            ident = self.c.mark(self.round, f'Clip {i}')
            self.c.finish(ident, f'{i}.mp4', frames, fps)
            self.ids.append(ident)
        a, b, d, outsider = self.ids
        angles.link(self.c, a, b, 60, 30, 'B')
        angles.link(self.c, a, d, 120, 120, 'C')
        # Separate group.
        angles.link(self.c, outsider, self.c.mark(self.round, 'Other'), 0, 0, 'B') if False else None
        self.seq = self.c.add_sequence('Sequence')

    def tearDown(self):
        self.c.close()
        self.tmp.cleanup()

    def test_default_exact_mixed_fps_and_custom_repeat(self):
        a, b, d, _ = self.ids
        plan = angles.plan_sequence(self.c, a, start=120, end=240)
        self.assertEqual(plan['items'], [
            {'id': a, 'start': 120, 'end': 240},
            {'id': b, 'start': 60, 'end': 120},
            {'id': d, 'start': 120, 'end': 240}])
        repeated = angles.plan_sequence(self.c, a, angles=[a, b, a], start=10, end=20)
        self.assertEqual([x['id'] for x in repeated['items']], [a, b, a])

    def test_clamp_skip_and_invalid_membership(self):
        a, b, d, _ = self.ids
        self.c.db.execute('UPDATE file SET frames=100 WHERE id=(SELECT file_id FROM clip WHERE id=?)', (d,))
        plan = angles.plan_sequence(self.c, a, angles=[a, d], start=500, end=600)
        self.assertEqual(plan['items'][0], {'id': a, 'start': 500, 'end': 600})
        self.assertEqual(plan['skipped'], [d])
        other = self.c.mark(self.round, 'Other')
        self.c.finish(other, 'other.mp4', 120, 60)
        other_b = self.c.mark(self.round, 'Other B')
        self.c.finish(other_b, 'other-b.mp4', 120, 60)
        angles.link(self.c, other, other_b, 0, 0, 'B')
        with self.assertRaisesRegex(ValueError, 'Ângulo não pertence ao mesmo lance'):
            angles.plan_sequence(self.c, a, angles=[other])

    def test_append_snapshot_and_limit(self):
        a = self.ids[0]
        self.c.build_multicam_queue(self.seq, a, start=10, end=20)
        before = self.c._sequence_items(self.seq)[0]
        before.update(curve=[30, 40, 50], crop={'zoom': 2, 'x': .5, 'y': .5})
        with self.c.db:
            self.c.db.execute('UPDATE sequence_item SET curve=?,crop=? WHERE sequence_id=? AND position=0', ('[30,40,50]', '{"zoom":2,"x":0.5,"y":0.5}', self.seq))
        self.c.build_multicam_queue(self.seq, a, start=20, end=30, append=True)
        items = self.c._sequence_items(self.seq)
        self.assertEqual(items[0]['start'], 10)
        self.assertEqual(items[0]['curve'], [30, 40, 50])
        self.assertEqual(items[0]['crop']['zoom'], 2)
        self.c.snapshot_sequence(self.seq)
        snap = self.c.sequence_snapshots(self.seq)[0]['id']
        self.c.build_multicam_queue(self.seq, a, start=30, end=40)
        self.c.restore_sequence(self.seq, snap)
        self.assertEqual(len(self.c._sequence_items(self.seq)), 6)
        with self.assertRaisesRegex(ValueError, 'Limite de 40'):
            self.c.build_multicam_queue(self.seq, a, angles=[a] * 35, start=10, end=20, append=True)

    def test_unlinked(self):
        ident = self.c.mark(self.round, 'Unlinked')
        with self.assertRaisesRegex(ValueError, 'Clipe sem outros ângulos vinculados'):
            angles.plan_sequence(self.c, ident)


if __name__ == '__main__':
    unittest.main()
