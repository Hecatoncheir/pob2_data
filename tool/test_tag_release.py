"""Проверки публикации без сети."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import tag_release as release


class Publication(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.folder = self.root / "files"
        self.folder.mkdir()
        for name, checksum in release.FILES.items():
            path = self.folder / name
            path.write_bytes(name.encode())
            (self.folder / checksum).write_text(release.digest(path)+"  "+name+"\n")

    def test_notes(self):
        path = self.root / "CHANGELOG.md"
        self.assertEqual(release.notes("v1.2.3", path), release.FALLBACK)
        for header in ("[1.2.3] - 2026-12-20", "v1.2.3", "[v1.2.3]", "1.2.3"):
            path.write_text(f"## [1.2.30]\nЧужой текст\n## {header}\n\n### Новое\nТекст\n## [1.2.2]\nПрошлый выпуск")
            self.assertEqual(release.notes("v1.2.3", path), "### Новое\nТекст")
        for text in ("", "## [1.2.30]\nДругой выпуск", "## [1.2.3]\n\n## [1.2.2]\nТекст"):
            path.write_text(text)
            self.assertEqual(release.notes("v1.2.3", path), release.FALLBACK)
        with self.assertRaises(ValueError):
            release.notes("v1.2.3-rc.1", path)

    def test_bad_checksum(self):
        (self.folder / next(iter(release.FILES))).write_text("ошибка")
        with self.assertRaises(ValueError):
            release.manifest(self.folder)

    @patch.dict(os.environ, GITHUB_REPOSITORY="test/repo")
    @patch.object(release.subprocess, "check_output", return_value="abc")
    @patch.object(release.subprocess, "run")
    def test_draft_and_retry(self, upload, _):
        hashes = release.manifest(self.folder)
        files = [dict(name=k, digest=v, size=1, state="uploaded") for k, v in hashes.items()]
        check = [{"sha": "abc"}, {"status": "identical"}]
        draft = dict(id=1, tag_name="v1.2.3", draft=True, prerelease=False, assets=[])
        ready = {**draft, "assets": files}
        public = {**ready, "draft": False, "html_url": "https://example.org/release"}
        with patch.object(release, "api", side_effect=[*check, [[]], draft, ready, *check, public]):
            release.publish("v1.2.3", "abc", self.folder)
        with patch.object(release, "api", side_effect=[*check, [[public]]]):
            release.publish("v1.2.3", "abc", self.folder)
        self.assertEqual(upload.call_count, 1)
        with patch.object(release, "api", side_effect=[*check, [[draft]], draft]):
            with self.assertRaisesRegex(ValueError, "черновике"):
                release.publish("v1.2.3", "abc", self.folder)
