from __future__ import annotations

import hashlib
import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class FigureParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.details = 0
        self.answer_figures = 0
        self.open_answers = 0
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "details":
            self.details += 1
            self.open_answers += "open" in attrs
        if tag == "figure" and self.details:
            self.answer_figures += 1
        for key in ("src", "href"):
            if key in attrs:
                self.links.append(attrs[key])

    def handle_endtag(self, tag):
        if tag == "details":
            self.details -= 1


class Chapter6IntegrationTests(unittest.TestCase):
    def test_exercises_are_contiguous_and_all_answers_have_graphics(self):
        md = (ROOT / "chapter6.md").read_text()
        html = (ROOT / "html/chapter6.html").read_text()
        self.assertEqual(1, len(re.findall(r"^## 6\.9 ", md, re.M)))
        self.assertEqual(list("1234567"), re.findall(r"\*\*练习6\.(\d)：", md))
        self.assertLess(md.index("**练习6.7："), md.index("\n## 6.9 "))
        parser = FigureParser()
        parser.feed(html)
        self.assertEqual(0, parser.details)
        self.assertEqual(0, parser.open_answers)
        self.assertEqual(7, parser.answer_figures)

    def test_six_labs_are_embedded_before_their_hints(self):
        modes = {"random": 1, "prd": 2, "pity": 3, "target": 4, "drop": 6, "business": 7}
        for filename in ("chapter6.md", "html/chapter6.html"):
            document = (ROOT / filename).read_text()
            for mode, number in modes.items():
                marker = f"<!-- probability-lab:{mode} -->"
                self.assertEqual(1, document.count(marker), (filename, mode))
                start = document.index(f"练习6.{number}：")
                self.assertLess(start, document.index(marker))
                self.assertLess(document.index(marker), document.index("Hint:", start))

    def test_assets_and_checked_in_content_are_in_sync(self):
        asset_root = ROOT / "assets/formula-charts/chapter6"
        assets = list(asset_root.glob("*.svg")) + list(asset_root.glob("*.html"))
        self.assertGreaterEqual(len(assets), 20)
        for source in assets:
            self.assertEqual(source.read_bytes(), (ROOT / "html" / source.relative_to(ROOT)).read_bytes())
        md = (ROOT / "chapter6.md").read_text()
        html = (ROOT / "html/chapter6.html").read_text()
        cache = json.loads((ROOT / "cache/conversion_cache.json").read_text())["chapter6.md"]
        from tools.formula_chart_core import article_inner_bounds
        start, end = article_inner_bounds(html)
        self.assertEqual(hashlib.md5(md.encode()).hexdigest(), cache["hash"])
        self.assertEqual(html[start:end].strip(), cache["content"])
        parser = FigureParser()
        parser.feed(html)
        for link in parser.links:
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = ROOT / "html" / unquote(parsed.path)
            self.assertTrue(target.is_file() or (target / "index.html").is_file(), link)


if __name__ == "__main__":
    unittest.main()
