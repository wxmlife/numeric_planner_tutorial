from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class Chapter5CheckedInIntegrationTests(unittest.TestCase):
    def test_all_formula_figures_and_dual_view_labs_are_checked_in(self) -> None:
        from tools import generate_chapter5_economy_lab as labs
        from tools import generate_chapter5_formula_charts as charts

        markdown = (REPO_ROOT / "chapter5.md").read_text(encoding="utf-8")
        html = (REPO_ROOT / "html/chapter5.html").read_text(encoding="utf-8")

        specs = charts.chapter5_chart_specs()
        self.assertEqual(18, len(specs))
        for document in (markdown, html):
            for spec in specs:
                self.assertEqual(
                    1,
                    document.count(f"<!-- formula-chart:{spec.slug} -->"),
                    spec.slug,
                )
            for mode in ("value", "balance", "tax", "season", "token"):
                self.assertEqual(1, document.count(f"<!-- economy-lab:{mode} -->"), mode)
                self.assertIn(f'data-mode="{mode}"', document)

        for mode in ("value", "balance", "tax", "season", "token"):
            self.assertIn(f"#{mode}", labs.simulator_markup(mode=mode))

    def test_economy_lab_assets_are_identical_and_name_both_viewpoints(self) -> None:
        left = REPO_ROOT / "assets/formula-charts/chapter5/economy-tuning-lab.html"
        right = REPO_ROOT / "html/assets/formula-charts/chapter5/economy-tuning-lab.html"
        self.assertTrue(left.is_file())
        self.assertTrue(right.is_file())
        self.assertEqual(left.read_bytes(), right.read_bytes())
        page = left.read_text(encoding="utf-8")
        for phrase in ("数值策划视角", "玩家体验视角", "经济护栏", "体验护栏"):
            self.assertIn(phrase, page)

    def test_cache_matches_the_checked_in_markdown_and_html_article(self) -> None:
        from tools.formula_chart_core import article_inner_bounds

        markdown = (REPO_ROOT / "chapter5.md").read_text(encoding="utf-8")
        html = (REPO_ROOT / "html/chapter5.html").read_text(encoding="utf-8")
        cache = json.loads((REPO_ROOT / "cache/conversion_cache.json").read_text(encoding="utf-8"))
        start, end = article_inner_bounds(html)

        self.assertEqual(hashlib.md5(markdown.encode("utf-8")).hexdigest(), cache["chapter5.md"]["hash"])
        self.assertEqual(html[start:end].strip(), cache["chapter5.md"]["content"])


if __name__ == "__main__":
    unittest.main()
