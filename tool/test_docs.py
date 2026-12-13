"""Проверка локальных ссылок в документации без сети."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_links(self):
        for page in [ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md"))]:
            for link in re.findall(r"\]\(([^ )]+)\)", page.read_text(encoding="utf-8")):
                if "://" in link or link.startswith("#"):
                    continue
                target = (page.parent / link.split("#", 1)[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(), (page, link))
