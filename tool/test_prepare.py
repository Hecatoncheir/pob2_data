"""Проверки без установки игры, распаковщика и сторонних библиотек Python."""
import json
import unittest
from zipfile import ZipFile

import prepare


class PreparationTests(unittest.TestCase):
    def test_tables(self):
        tables = prepare.table_hashes()
        self.assertEqual(len(tables), 33)
        name = "ru-passiveskills.datc64"
        self.assertIn(name, tables)
        self.assertEqual(prepare.table_path(name), "data/balance/russian/passiveskills.datc64")

    def test_current_tree(self):
        data = prepare.ROOT / "data"
        with ZipFile(data / "ui/ggg-tree.zip") as archive:
            source = archive.read("poe2-skilltree-export-1.0.0/data.json")
        actual = prepare.tree_bytes(source, "1.0.0")
        expected = (data / "engine/native/tree.json.gz").read_bytes()
        # Версии zlib могут давать разные байты при одном и том же графе.
        import gzip
        self.assertEqual(gzip.decompress(actual), gzip.decompress(expected))
        with self.assertRaises(ValueError):
            prepare.tree_bytes(source + b" ", "1.0.0")

    def test_art(self):
        with ZipFile(prepare.ROOT / "data/ui/client-art.zip") as archive:
            names = json.loads(archive.read("index.json"))
            self.assertEqual(len(names), 7732)
            self.assertEqual(len(set(names.values())), 3111)
            self.assertEqual(set(names.values()) | {"index.json"}, set(archive.namelist()))
            self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main()
