"""Проверки без установки игры, распаковщика и сторонних библиотек Python."""
import gzip
import json
import unittest
from zipfile import ZipFile

import prepare


class PreparationTests(unittest.TestCase):
    def test_tables(self):
        tables = prepare.PINS["files"]
        self.assertEqual(len(tables), 33)
        name = "ru-passiveskills.datc64"
        self.assertIn(name, tables)
        self.assertEqual(prepare.table_path(name), "data/balance/russian/passiveskills.datc64")

    def test_version(self):
        release = json.loads((prepare.ROOT / "release.json").read_bytes())
        pins = prepare.PINS
        self.assertEqual(release["version"], {
            "tree": pins["tree"]["version"], "client": pins["client"], "league": pins["league"]
        })
        self.assertEqual(release["previousTree"], pins["previous"]["version"])
        self.assertEqual(release["sha256"]["ui/ggg-tree.zip"], pins["tree"]["archiveSHA256"])
        self.assertEqual(release["sha256"]["ui/client-data.json"], pins["catalogSHA256"])

    def test_current_tree(self):
        data = prepare.ROOT / "data"
        with ZipFile(data / "ui/ggg-tree.zip") as archive:
            source = archive.read(f"poe2-skilltree-export-{prepare.TREE['version']}/data.json")
        actual = prepare.tree_bytes(source, prepare.TREE)
        expected = (data / "engine/native/tree.json.gz").read_bytes()
        # Версии zlib могут давать разные байты при одном и том же графе.
        self.assertEqual(gzip.decompress(actual), gzip.decompress(expected))
        with self.assertRaises(ValueError):
            prepare.tree_bytes(source + b" ", prepare.TREE)

    def test_art(self):
        with ZipFile(prepare.ROOT / "data/ui/client-art.zip") as archive:
            names = json.loads(archive.read("index.json"))
            self.assertEqual(len(names), prepare.PINS["art"]["keys"])
            self.assertEqual(len(set(names.values())), prepare.PINS["art"]["images"])
            self.assertEqual(set(names.values()) | {"index.json"}, set(archive.namelist()))
            self.assertIsNone(archive.testzip())


if __name__ == "__main__":
    unittest.main()
