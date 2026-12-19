"""Isolated catalog tests, no console startup or session access."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent/'engine'))
from backend.catalog import Catalog
from backend import angles

module = ast.parse((Path(__file__).parent/'engine/console.py').read_text())
node = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == 'action')
namespace = {'angles': angles}
exec(compile(ast.Module(body=[node], type_ignores=[]), 'console-action', 'exec'), namespace)
action = namespace['action']

class DeleteTests(unittest.TestCase):
    def test_persistence_allocator_and_pois(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d)/'test.db'
            media = Path(d)/'source.mp4'
            media.write_bytes(b'untouched')
            c = Catalog(db)
            with c.db:
                c.db.execute("INSERT INTO event VALUES(1,'E')")
                c.db.execute("INSERT INTO fight VALUES(1,1,'F')")
                c.db.execute('INSERT INTO round VALUES(1,1,1)')
                c.db.execute("INSERT INTO sequence VALUES(1,'Q')")
            source = c.mark(1,'source')
            c.finish(source,str(media),600)
            poi = c.preview_poi(source,300,3)
            angles.link(c,source,poi,0,0,'B')
            c.reorder(1,[source,poi,poi])
            self.assertEqual(action(c,'delete_clips',{'ids':[poi,poi]}),{})
            self.assertEqual([r['id'] for r in c.sequence(1)['clips']],[source])
            self.assertEqual([r['id'] for r in c.clips()],[source])
            for invalid in ([True],['1'],[-1],[2**63],None):
                with self.assertRaises(ValueError): action(c,'delete_clips',{'ids':invalid})
            c.db.close()
            c = Catalog(db)
            self.assertGreater(c.preview_poi(source,300,3),poi)
            self.assertEqual(media.read_bytes(),b'untouched')
            self.assertEqual(c.db.execute('PRAGMA foreign_key_check').fetchall(),[])
            c.db.close()

    def test_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            c=Catalog(Path(d)/'test.db')
            c.db.executescript("INSERT INTO event VALUES(1,'E'); INSERT INTO fight VALUES(1,1,'F'); INSERT INTO round VALUES(1,1,1);")
            ident=c.mark(1,'POI')
            c.db.execute("CREATE TRIGGER refuse_delete BEFORE DELETE ON clip BEGIN SELECT RAISE(ABORT,'test'); END")
            with self.assertRaises(Exception): action(c,'delete_clips',{'ids':[ident]})
            self.assertEqual(len(c.clips()),1)
            c.db.close()

if __name__ == '__main__': unittest.main()
