from __future__ import annotations

import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_charts():
    try:
        from tools import generate_chapter5_formula_charts
    except ModuleNotFoundError as exc:
        raise AssertionError("chapter 5 formula chart generator is not implemented") from exc
    return generate_chapter5_formula_charts


EXPECTED_MAPPING = {
    "currency-value-anchors": (1, 2),
    "production-growth": (3, 4),
    "consumption-balance": (5, 6),
    "inflation-monitoring": (7, 8),
    "transaction-tax": (9, 10),
    "recycling-reward": (11,),
    "merit-cap": (12,),
    "economy-control": (13, 14),
    "adaptive-tax-inputs": (15, 16, 17, 18),
    "adaptive-tax-controller": (19, 20),
    "rmt-risk-score": (21, 22),
    "auction-fee": (23,),
    "equipment-trade-binding": (24, 25),
    "season-rewards": (26, 28, 30),
    "season-conversion": (27, 29),
    "token-value-return": (31, 32),
    "token-price-supply": (33, 34),
    "token-sustainability": (35, 36),
}


class _MarkerAncestorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.ancestors: dict[str, tuple[str, ...]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index] == tag:
                del self.stack[index:]
                return

    def handle_comment(self, data: str) -> None:
        marker = data.strip()
        if marker.startswith("formula-chart:"):
            self.ancestors[marker.removeprefix("formula-chart:")] = tuple(self.stack)


class Chapter5FormulaSpecificationTests(unittest.TestCase):
    def test_display_formula_signatures_are_stable(self) -> None:
        charts = load_charts()
        formulas = charts.extract_formula_blocks((REPO_ROOT / "chapter5.md").read_text(encoding="utf-8"))
        self.assertEqual(36, len(formulas))
        self.assertEqual(36, len(charts.DISPLAY_FORMULA_SIGNATURES))
        for number, (formula, signature) in enumerate(zip(formulas, charts.DISPLAY_FORMULA_SIGNATURES), 1):
            self.assertIn(signature, formula, f"formula {number} drifted")

    def test_all_formulas_are_covered_exactly_once_by_18_charts(self) -> None:
        charts = load_charts()
        specs = charts.chapter5_chart_specs()
        covered = [number for spec in specs for number in spec.formula_numbers]
        self.assertEqual(18, len(specs))
        self.assertEqual(EXPECTED_MAPPING, {spec.slug: spec.formula_numbers for spec in specs})
        self.assertEqual(list(range(1, 37)), sorted(covered))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual(set(EXPECTED_MAPPING), set(charts.RENDERER_REGISTRY))
        self.assertEqual(set(EXPECTED_MAPPING), set(charts.GUIDE_STYLES))
        self.assertGreaterEqual(len(charts.INTERACTIVE_TOOLTIP_SLUGS), 8)

    def test_formula_cards_use_the_approved_named_shape(self) -> None:
        charts = load_charts()
        for spec in charts.chapter5_chart_specs():
            rendered_text = " ".join(ET.fromstring(charts.render_chapter5_chart(spec)).itertext())
            self.assertTrue(spec.reading.strip(), spec.slug)
            self.assertTrue(spec.insight.strip(), spec.slug)
            self.assertEqual(len(spec.formula_numbers), len(spec.formula_guides), spec.slug)
            for guide in spec.formula_guides:
                self.assertIn(f"公式 {guide.number} · {guide.name} ：{guide.expression}", rendered_text, spec.slug)
                self.assertTrue(guide.meaning.strip(), spec.slug)

    def test_known_model_risks_are_disclosed_in_standalone_copy(self) -> None:
        charts = load_charts()
        copy: dict[int, str] = {}
        for spec in charts.chapter5_chart_specs():
            shared = " ".join((spec.caption, spec.insight, spec.reading))
            for guide in spec.formula_guides:
                copy[guide.number] = shared + " " + guide.meaning
        required = {
            1: ("量纲", "单位时间"), 6: ("不是价格通胀",), 7: ("总交易额", "不是物价"),
            8: ("权重和为1",), 9: ("断崖", "拆单"), 10: ("对数底", "100%"),
            14: ("供需函数",), 15: ("未定义",), 17: ("分母",), 21: ("归一",),
            22: ("市场价", "大于0"), 23: ("超过成交额",), 24: ("未定义",),
            28: ("对数底",), 30: ("最多3", "公式未封顶"), 31: ("重叠",),
            32: ("收益比", "非完整净ROI"), 33: ("S>0", "非负"), 34: ("存量", "流量"),
            35: ("分母", "本练习阈值"), 36: ("未定义",),
        }
        for number, terms in required.items():
            for term in terms:
                self.assertIn(term, copy[number], f"formula {number} hides {term!r}")


class Chapter5FormulaCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.c = load_charts()

    def test_currency_and_production_models(self) -> None:
        self.assertEqual(2, self.c.currency_value(4, 5, 10))
        self.assertEqual(225, self.c.item_price(100, 0.5, 2, 1))
        self.assertEqual(100, self.c.total_production(40, 25, 20, 15))
        self.assertAlmostEqual(100 * 1.5**0.5, self.c.level_production(100, 50, 100, 0.5))
        with self.assertRaises(ValueError):
            self.c.currency_value(1, 1, 0)

    def test_balance_inflation_and_cpi_models(self) -> None:
        self.assertAlmostEqual(100 * math.exp(0.1), self.c.consumption_rate(100, 0.1, 1))
        self.assertEqual(1, self.c.balance_index(1100, 1000, 10000))
        self.assertAlmostEqual(0.05, self.c.inflation_proxy(110, 100, 105, 100))
        self.assertAlmostEqual(1.15, self.c.cpi_game([120, 110], [100, 100], [0.5, 0.5]))
        with self.assertRaises(ValueError):
            self.c.cpi_game([120, 110], [100, 100], [0.7, 0.5])

    def test_tax_and_controller_models(self) -> None:
        self.assertEqual((0.02, 0.05, 0.10), tuple(self.c.tiered_tax_rate(v, 1000, 5000) for v in (999, 1000, 5000)))
        self.assertAlmostEqual(0.5, self.c.velocity(500, 1000))
        self.assertAlmostEqual(0.5, self.c.supply_pressure(150, 100))
        raw = self.c.adaptive_tax_raw(0.05, 0.5, 0.5, 2, 0.5)
        self.assertAlmostEqual(0.125, raw)
        self.assertEqual(0.15, self.c.clamp_tax(0.3, 0.01, 0.15))
        self.assertAlmostEqual(0.08, self.c.smooth_tax(0.05, 0.125, 0.4))
        with self.assertRaises(ValueError):
            self.c.velocity(1, 0)

    def test_risk_fee_binding_and_season_models(self) -> None:
        self.assertAlmostEqual(0.4, self.c.risk_score([0.5, 0.25], [0.4, 0.8]))
        self.assertEqual(0.5, self.c.price_anomaly(150, 100))
        self.assertEqual(100, self.c.auction_fee(1000))
        self.assertEqual(250, self.c.auction_fee(5000))
        self.assertAlmostEqual(1 - math.exp(-1), self.c.binding_probability(0.2, 5))
        self.assertEqual(200, self.c.season_reward(100, 5))
        self.assertEqual(75, self.c.permanent_conversion(500, 0.1, 1.5))
        self.assertAlmostEqual(130, self.c.return_reward(100, 10, maximum_absent=3))

    def test_token_models_validate_domains_and_keep_roi_copy_honest(self) -> None:
        self.assertEqual(6, self.c.token_total_value(1, 2, 3))
        self.assertEqual(2, self.c.benefit_cost_ratio(10, 0, 3, 2))
        self.assertAlmostEqual(100 * (1 - 0.2 * 50 / 150), self.c.next_token_price(100, 0.2, 150, 100))
        self.assertEqual(20, self.c.supply_flow(100, 70, 10))
        self.assertEqual(0.7, self.c.ponzi_share(70, 100))
        with self.assertRaises(ValueError):
            self.c.next_token_price(100, 0.2, 0, 0)
        with self.assertRaises(ValueError):
            self.c.benefit_cost_ratio(1, 1, 0, 0)


class Chapter5FormulaArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.c = load_charts()

    def test_every_renderer_returns_valid_standalone_svg(self) -> None:
        for spec in self.c.chapter5_chart_specs():
            svg = self.c.render_chapter5_chart(spec)
            root = ET.fromstring(svg)
            self.assertEqual("svg", root.tag.rsplit("}", 1)[-1])
            self.assertIn('viewBox="0 0 960 680"', svg)
            self.assertIn('data-role="x-axis-title"', svg, spec.slug)
            if spec.slug in self.c.INTERACTIVE_TOOLTIP_SLUGS:
                self.assertIn('data-interactive-tooltips="true"', svg, spec.slug)
                self.assertIn('data-role="annotation-trigger"', svg, spec.slug)
                self.assertIn('data-role="annotation-tooltip"', svg, spec.slug)

    def test_generation_is_deterministic_and_managed_by_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            first = self.c.generate_all(output)
            before = {path.name: path.read_bytes() for path in first}
            second = self.c.generate_all(output)
            self.assertEqual(18, len(first))
            self.assertEqual(before, {path.name: path.read_bytes() for path in second})
            self.assertTrue((output / ".formula-chart-manifest.json").is_file())

    def test_checked_in_svg_assets_match_the_generator(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            generated = self.c.generate_all(Path(temporary))
            for generated_path in generated:
                for asset_root in (
                    REPO_ROOT / "assets/formula-charts/chapter5",
                    REPO_ROOT / "html/assets/formula-charts/chapter5",
                ):
                    checked_in = asset_root / generated_path.name
                    self.assertEqual(
                        generated_path.read_bytes(),
                        checked_in.read_bytes(),
                        f"{checked_in} is stale; regenerate Chapter 5 formula charts",
                    )

    def test_injection_is_idempotent_without_touching_outside_article(self) -> None:
        markdown = (REPO_ROOT / "chapter5.md").read_text(encoding="utf-8")
        html = (REPO_ROOT / "html/chapter5.html").read_text(encoding="utf-8")
        for source, html_mode in ((markdown, False), (html, True)):
            injected = self.c.inject_formula_figures(source, html_mode=html_mode)
            self.assertEqual(injected, self.c.inject_formula_figures(injected, html_mode=html_mode))
            for slug in EXPECTED_MAPPING:
                self.assertEqual(1, injected.count(f"<!-- formula-chart:{slug} -->"), slug)

    def test_summary_and_adaptive_tax_charts_are_not_nested_in_lists(self) -> None:
        html = (REPO_ROOT / "html/chapter5.html").read_text(encoding="utf-8")
        parser = _MarkerAncestorParser()
        parser.feed(self.c.inject_formula_figures(html, html_mode=True))

        for slug in ("economy-control", "adaptive-tax-inputs", "adaptive-tax-controller"):
            self.assertNotIn("li", parser.ancestors[slug], slug)
            self.assertNotIn("ol", parser.ancestors[slug], slug)


if __name__ == "__main__":
    unittest.main()
