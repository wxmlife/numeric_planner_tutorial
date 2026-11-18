from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class _ChartAncestorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.marker_ancestors: dict[str, tuple[str, ...]] = {}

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
            self.marker_ancestors[marker.removeprefix("formula-chart:")] = tuple(self.stack)


def load_chapter4_module():
    try:
        from tools import generate_chapter4_formula_charts
    except ModuleNotFoundError as exc:
        raise AssertionError("chapter 4 formula chart generator is not implemented") from exc
    return generate_chapter4_formula_charts


class Chapter4FormulaSpecificationTests(unittest.TestCase):
    def test_display_formula_signatures_are_stable(self) -> None:
        charts = load_chapter4_module()
        markdown = (REPO_ROOT / "chapter4.md").read_text(encoding="utf-8")
        formulas = charts.extract_formula_blocks(markdown)

        self.assertEqual(27, len(formulas))
        self.assertEqual(27, len(charts.DISPLAY_FORMULA_SIGNATURES))
        for number, (formula, signature) in enumerate(zip(formulas, charts.DISPLAY_FORMULA_SIGNATURES), 1):
            self.assertIn(signature, formula, f"formula {number} drifted from its chart mapping")

    def test_all_27_display_formulas_are_covered_exactly_once(self) -> None:
        charts = load_chapter4_module()
        specs = charts.chapter4_chart_specs()
        covered = [number for spec in specs for number in spec.formula_numbers]
        expected_mapping = {
            "skill-damage-model": (1,),
            "damage-growth-models": (2, 3, 4, 5),
            "skill-level-growth": (6,),
            "efficiency-models": (7, 8),
            "cooldown-reduction": (9, 10),
            "combo-benefit": (11, 12),
            "resource-stack-damage": (13,),
            "combo-depth-tradeoff": (14, 15),
            "combo-score": (16,),
            "rotation-dps": (17, 18),
            "rotation-utilization": (19, 20),
            "talent-point-curve": (21,),
            "talent-effect": (22,),
            "build-diversity": (23, 24),
            "build-score": (25,),
            "build-floor": (26,),
            "stacking-diminishing-bonus": (27,),
        }

        self.assertEqual(17, len(specs))
        self.assertEqual(expected_mapping, {spec.slug: spec.formula_numbers for spec in specs})
        self.assertEqual(list(range(1, 28)), sorted(covered))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual({spec.slug for spec in specs}, set(charts.RENDERER_REGISTRY))
        self.assertEqual({spec.slug for spec in specs}, set(charts.GUIDE_STYLES))
        for spec in specs:
            self.assertEqual(len(spec.formula_numbers), len(spec.formula_guides), spec.slug)
            self.assertEqual(list(spec.formula_numbers), [guide.number for guide in spec.formula_guides])

    def test_every_formula_guide_uses_named_formula_shape(self) -> None:
        charts = load_chapter4_module()
        for spec in charts.chapter4_chart_specs():
            rendered_text = " ".join(ET.fromstring(charts.render_chapter4_chart(spec)).itertext())
            self.assertTrue(spec.reading.strip(), spec.slug)
            self.assertTrue(spec.insight.strip(), spec.slug)
            for guide in spec.formula_guides:
                expected = f"公式 {guide.number} · {guide.name} ：{guide.expression}"
                self.assertIn(expected, rendered_text, spec.slug)
                self.assertTrue(guide.meaning.strip(), spec.slug)

    def test_known_source_conflicts_are_explicitly_disclosed(self) -> None:
        charts = load_chapter4_module()
        copy_by_formula: dict[int, str] = {}
        for spec in charts.chapter4_chart_specs():
            shared = " ".join((spec.caption, spec.insight, spec.reading))
            for guide in spec.formula_guides:
                copy_by_formula[guide.number] = " ".join((shared, guide.meaning))

        required_terms = {
            4: ("2500",),
            6: ("3级",),
            7: ("恢复越快",),
            8: ("重叠",),
            9: ("急速", "28.57"),
            10: ("文字写30", "公式在40", "没有硬上限"),
            13: ("超线性",),
            17: ("总时间", "重复"),
            19: ("瞬发",),
            20: ("库存",),
            21: ("31",),
            22: ("0点",),
            24: ("2.609", "log2", "使用不等于可行"),
            25: ("归一",),
            26: ("同职责",),
            27: ("下标", "顺序"),
        }
        for number, terms in required_terms.items():
            for term in terms:
                self.assertIn(term, copy_by_formula[number], f"formula {number} hides {term!r}")


class Chapter4FormulaCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter4_module()

    def test_skill_damage_and_growth_models_match_hand_values(self) -> None:
        self.assertEqual(396, self.charts.skill_damage(100, 0.6, 200, 1.2, 1.5))
        self.assertEqual(180, self.charts.linear_damage(100))
        self.assertAlmostEqual(100 + 50 * math.log(2), self.charts.log_damage(100))
        self.assertEqual(460, self.charts.hybrid_damage(100))
        self.assertEqual(3100, self.charts.hybrid_damage(2500))
        with self.assertRaises(ValueError):
            self.charts.log_damage(-100)

    def test_multi_attribute_and_critical_expectation_keep_multiplier_units(self) -> None:
        self.assertEqual(1.25, self.charts.critical_expectation(0.25, 2.0))
        self.assertEqual(500, self.charts.multi_attribute_damage(100, 250, 500, 0.25, 2.0))
        with self.assertRaises(ValueError):
            self.charts.critical_expectation(1.1, 2.0)

    def test_compound_growth_exposes_level_three_jump(self) -> None:
        values = [self.charts.compound_skill_effect(level) for level in range(1, 7)]
        for actual, expected in zip(values, [115, 130, 152.25, 168, 183.75, 209]):
            self.assertAlmostEqual(expected, actual)

    def test_efficiency_models_validate_denominators(self) -> None:
        self.assertEqual(2.5, self.charts.skill_efficiency(100, 20, 10, 2))
        self.assertAlmostEqual(100 * 0.8 * 0.75 / 12, self.charts.practical_efficiency(100, 0.8, 0.75, 8, 2, 2))
        with self.assertRaises(ValueError):
            self.charts.skill_efficiency(100, 0, 0, 0)

    def test_cooldown_formula_is_haste_and_soft_cap_bends_at_40(self) -> None:
        self.assertEqual(10, self.charts.actual_cooldown(10, 0))
        self.assertAlmostEqual(10 / 1.4, self.charts.actual_cooldown(10, 40))
        self.assertEqual(5, self.charts.actual_cooldown(10, 100))
        self.assertEqual(39, self.charts.effective_cdr(39))
        self.assertEqual(40, self.charts.effective_cdr(40))
        self.assertEqual(40.5, self.charts.effective_cdr(41))
        self.assertEqual(45, self.charts.effective_cdr(50))
        self.assertAlmostEqual(10 / 1.45, self.charts.actual_cooldown(10, self.charts.effective_cdr(50)))
        with self.assertRaises(ValueError):
            self.charts.actual_cooldown(10, -1)

    def test_combo_models_match_hand_values_and_boundaries(self) -> None:
        self.assertAlmostEqual(730, self.charts.combo_benefit(550, 730 / 550 - 1))
        self.assertAlmostEqual(528, self.charts.actual_combo_benefit(550, 1.2, 1.0, 0.8))
        self.assertAlmostEqual(3.00281108495, self.charts.resource_stack_multiplier(5), places=10)
        self.assertAlmostEqual(0.32, self.charts.diminishing_combo_bonus(0.5, 3))
        self.assertEqual(80, self.charts.combo_cost(50, 3))
        self.assertAlmostEqual(1760, self.charts.combo_score(1000, 1.6, 1.1, 2, 0.5))
        with self.assertRaises(ValueError):
            self.charts.combo_score(1000, 1.6, 1.1, 2, 0)

    def test_rotation_models_make_idle_factor_explicit(self) -> None:
        self.assertEqual(40, self.charts.rotation_dps(1000, 20, 0.2))
        self.assertEqual(30, self.charts.practical_dps(100, 0.8, 0.75, 0.5))
        self.assertEqual(85, self.charts.gcd_utilization(17, 20))
        self.assertEqual(95, self.charts.resource_efficiency(95, 100))
        with self.assertRaises(ValueError):
            self.charts.resource_efficiency(10, 0)

    def test_talent_curve_and_effect_match_hand_values(self) -> None:
        self.assertEqual(31, self.charts.talent_points(30))
        self.assertEqual(76, self.charts.talent_points(60))
        self.assertEqual(200, self.charts.talent_effect(100, 5, 1))
        self.assertEqual(100, self.charts.talent_effect(100, 0, 1))
        with self.assertRaises(ValueError):
            self.charts.talent_points(-1)

    def test_build_metrics_use_explicit_log_base_and_normalized_inputs(self) -> None:
        shares = [0.30, 0.25, 0.15, 0.10, 0.08, 0.05, 0.04, 0.03]
        self.assertEqual(8, self.charts.viable_build_count(100, 0.08))
        self.assertAlmostEqual(2.608953285052471, self.charts.build_entropy(shares, base=2), places=12)
        self.assertAlmostEqual(1.808388613746728, self.charts.build_entropy(shares, base=math.e), places=12)
        self.assertEqual(0, self.charts.build_entropy([1, 0], base=2))
        self.assertEqual(2, self.charts.build_entropy([0.25] * 4, base=2))
        self.assertEqual(3, self.charts.build_entropy([0.125] * 8, base=2))
        self.assertAlmostEqual(1, self.charts.build_score(1, 1, 1, 1))
        self.assertEqual(0.6, self.charts.build_floor_ratio(60, 100))
        with self.assertRaises(ValueError):
            self.charts.build_entropy([0.4, 0.4], base=2)
        with self.assertRaises(ValueError):
            self.charts.build_entropy([], base=2)
        with self.assertRaises(ValueError):
            self.charts.build_entropy([1], base=1)

    def test_diminishing_stack_requires_an_explicit_start_index(self) -> None:
        bonuses = [0.5, 0.2]
        self.assertAlmostEqual(1.68, self.charts.diminishing_total(bonuses, start_index=0))
        self.assertAlmostEqual(1.612, self.charts.diminishing_total(bonuses, start_index=1))
        self.assertAlmostEqual(1.65, self.charts.diminishing_total(list(reversed(bonuses)), start_index=0))
        self.assertEqual(1, self.charts.diminishing_total([], start_index=0))
        self.assertAlmostEqual(1.5, self.charts.diminishing_total([0.5], start_index=0))
        self.assertAlmostEqual(1.45, self.charts.diminishing_total([0.5], start_index=1))


class Chapter4SvgGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter4_module()

    def test_every_renderer_produces_accessible_standalone_svg(self) -> None:
        namespace = "{http://www.w3.org/2000/svg}"
        for spec in self.charts.chapter4_chart_specs():
            with self.subTest(spec=spec.slug):
                svg = self.charts.render_chapter4_chart(spec)
                root = ET.fromstring(svg)
                text = " ".join(root.itertext())
                self.assertEqual("0 0 960 680", root.attrib.get("viewBox"))
                self.assertEqual("img", root.attrib.get("role"))
                self.assertEqual(",".join(map(str, spec.formula_numbers)), root.attrib.get("data-formulas"))
                self.assertIn("FORMULA VISUAL · CHAPTER 04", text)
                self.assertIn("怎么看这张图", text)
                self.assertIn("一句话结论", text)
                self.assertIsNotNone(root.find(f"{namespace}title"))
                self.assertIsNotNone(root.find(f"{namespace}desc"))

    def test_interactive_charts_hide_callouts_until_focus_or_hover(self) -> None:
        for spec in self.charts.chapter4_chart_specs():
            svg = self.charts.render_chapter4_chart(spec)
            if spec.slug in self.charts.INTERACTIVE_TOOLTIP_SLUGS:
                self.assertIn('data-interactive-tooltips="true"', svg)
                self.assertIn('data-role="annotation-trigger"', svg)
                self.assertIn('[data-role="annotation-tooltip"] { opacity: 0;', svg)
            else:
                self.assertNotIn('data-interactive-tooltips="true"', svg)

    def test_right_panel_key_points_use_their_data_coordinates(self) -> None:
        namespace = "{http://www.w3.org/2000/svg}"
        expectations = {
            "cooldown-reduction": ("面板50 → 有效45急速", 696.0, 365.619),
            "combo-depth-tradeoff": ("深度3 → 资源消耗80", 624.0, 366.525),
        }
        specs = {spec.slug: spec for spec in self.charts.chapter4_chart_specs()}

        for slug, (label, expected_x, expected_y) in expectations.items():
            with self.subTest(slug=slug):
                root = ET.fromstring(self.charts.render_chapter4_chart(specs[slug]))
                trigger = next(
                    group
                    for group in root.findall(f".//{namespace}g")
                    if group.attrib.get("data-role") == "annotation-trigger"
                    and group.attrib.get("aria-label") == label
                )
                marker = trigger.findall(f"{namespace}circle")[-1]
                self.assertAlmostEqual(expected_x, float(marker.attrib["cx"]), places=3)
                self.assertAlmostEqual(expected_y, float(marker.attrib["cy"]), places=3)

    def test_output_is_deterministic_and_manifest_owned(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_paths = self.charts.generate_all(Path(first))
            second_paths = self.charts.generate_all(Path(second))
            self.assertEqual(17, len(first_paths))
            self.assertEqual([path.read_bytes() for path in first_paths], [path.read_bytes() for path in second_paths])
            manifest = json.loads((Path(first) / ".formula-chart-manifest.json").read_text())
            self.assertEqual({path.name for path in first_paths}, set(manifest["generated"]))

    def test_committed_asset_trees_match_generator(self) -> None:
        source = REPO_ROOT / "assets" / "formula-charts" / "chapter4"
        site = REPO_ROOT / "html" / "assets" / "formula-charts" / "chapter4"
        with tempfile.TemporaryDirectory() as temp:
            generated = self.charts.generate_all(Path(temp))
            for path in generated:
                self.assertEqual(path.read_bytes(), (source / path.name).read_bytes(), path.name)
                self.assertEqual(path.read_bytes(), (site / path.name).read_bytes(), path.name)


class Chapter4DocumentInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter4_module()
        self.markdown = (REPO_ROOT / "chapter4.md").read_text(encoding="utf-8")
        self.html = (REPO_ROOT / "html" / "chapter4.html").read_text(encoding="utf-8")

    def test_injection_is_idempotent_in_markdown_and_html(self) -> None:
        for document, html_mode in ((self.markdown, False), (self.html, True)):
            injected = self.charts.inject_formula_figures(document, html_mode=html_mode)
            reinjected = self.charts.inject_formula_figures(injected, html_mode=html_mode)
            self.assertEqual(injected, reinjected)
            for spec in self.charts.chapter4_chart_specs():
                self.assertEqual(1, injected.count(f"<!-- formula-chart:{spec.slug} -->"), spec.slug)

    def test_semantic_charts_do_not_split_lists_or_hide_context(self) -> None:
        injected_html = self.charts.inject_formula_figures(self.html, html_mode=True)
        expectations = {
            "skill-level-growth": '<h3 id="414">',
            "cooldown-reduction": '<h4 id="_5">',
            "combo-benefit": '<h4 id="_7">',
            "combo-score": '<h4 id="_11">',
            "rotation-dps": '<h4 id="_14">',
            "rotation-utilization": '<h2 id="43">',
            "build-diversity": '<h3 id="442">',
            "stacking-diminishing-bonus": '<h3 id="464">',
        }
        parser = _ChartAncestorParser()
        parser.feed(injected_html)
        for spec in self.charts.chapter4_chart_specs():
            self.assertTrue(
                {"ul", "ol", "li", "details"}.isdisjoint(parser.marker_ancestors[spec.slug]),
                spec.slug,
            )
        for slug, next_heading in expectations.items():
            marker = injected_html.index(f"<!-- formula-chart:{slug} -->")
            heading = injected_html.index(next_heading)
            self.assertLess(marker, heading, slug)

    def test_committed_documents_and_cache_are_synchronized(self) -> None:
        for document in (self.markdown, self.html):
            for spec in self.charts.chapter4_chart_specs():
                self.assertEqual(1, document.count(f"<!-- formula-chart:{spec.slug} -->"), spec.slug)
        cache = json.loads((REPO_ROOT / "cache" / "conversion_cache.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.md5(self.markdown.encode("utf-8")).hexdigest(), cache["chapter4.md"]["hash"])
        article_start, article_end = self.charts.article_inner_bounds(self.html)
        self.assertEqual(self.html[article_start:article_end].strip(), cache["chapter4.md"]["content"])

    def test_cli_supports_generation_injection_and_cache_sync(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            markdown = temp_path / "chapter4.md"
            html = temp_path / "chapter4.html"
            cache = temp_path / "cache.json"
            markdown.write_text(self.markdown, encoding="utf-8")
            html.write_text(self.html, encoding="utf-8")
            cache.write_text("{}\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "generate_chapter4_formula_charts.py"),
                    "--output",
                    str(temp_path / "charts"),
                    "--markdown",
                    str(markdown),
                    "--html",
                    str(html),
                    "--cache",
                    str(cache),
                ],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            )
            self.assertIn("Generated 17 SVG charts", result.stdout)
            self.assertEqual(17, len(list((temp_path / "charts").glob("*.svg"))))
            self.assertIn("chapter4.md", json.loads(cache.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
