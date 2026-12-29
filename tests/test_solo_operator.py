import ast
import sqlite3
import tempfile
import unittest
from pathlib import Path

from engine.backend.catalog import Catalog


ROOT = Path(__file__).resolve().parents[1]


def load_preview_poi_helper():
    """Load the production helper without starting main.py's console process."""
    source = (ROOT / "engine" / "main.py").read_text(encoding="utf-8")
    tree = ast.parse(source, filename="engine/main.py")
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "preview_poi")
    module = ast.Module(body=[helper], type_ignores=[])
    namespace = {}
    exec(compile(module, "engine/main.py", "exec"), namespace)
    return namespace["preview_poi"]


class PreviewPOIContractTests(unittest.TestCase):
    def test_returns_persisted_id_from_temporary_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Catalog(Path(directory) / "catalog.db")
            try:
                event_id = db.add_event("Test event")
                fight_id = db.add_fight(event_id, "Test fight")
                round_id = db.add_round(fight_id, 1)
                source_id = db.mark(round_id, "Source")
                db.finish(source_id, "source.mp4", 600, 60)

                result = load_preview_poi_helper()(db, {"source": source_id, "end": 300, "size": 5})
                self.assertEqual(set(result), {"id"})
                self.assertIs(type(result["id"]), int)
                persisted = db.db.execute("SELECT id FROM clip WHERE id=?", (result["id"],)).fetchone()
                self.assertIsNotNone(persisted)
                self.assertEqual(persisted["id"], result["id"])
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
