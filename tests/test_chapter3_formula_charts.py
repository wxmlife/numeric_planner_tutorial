from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_chapter3_module():
    try:
        from tools import generate_chapter3_formula_charts
    except ModuleNotFoundError as exc:
        raise AssertionError("chapter 3 formula chart generator is not implemented") from exc
    return generate_chapter3_formula_charts


class Chapter3FormulaSpecificationTests(unittest.TestCase):
    def test_display_formula_signatures_are_stable(self) -> None:
        charts = load_chapter3_module()
        markdown = (REPO_ROOT / "chapter3.md").read_text(encoding="utf-8")
        formulas = charts.extract_formula_blocks(markdown)

        self.assertEqual(41, len(formulas))
        self.assertEqual(41, len(charts.DISPLAY_FORMULA_SIGNATURES))
        for number, (formula, signature) in enumerate(zip(formulas, charts.DISPLAY_FORMULA_SIGNATURES), 1):
            self.assertIn(signature, formula, f"formula {number} drifted from its chart mapping")

    def test_all_41_formulas_are_covered_exactly_once(self) -> None:
        charts = load_chapter3_module()
        specs = charts.chapter3_chart_specs()
        covered = [number for spec in specs for number in spec.formula_numbers]

        self.assertEqual(22, len(specs))
        self.assertEqual(list(range(1, 42)), sorted(covered))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual({spec.slug for spec in specs}, set(charts.RENDERER_REGISTRY))
        self.assertEqual({spec.slug for spec in specs}, set(charts.GUIDE_STYLES))
        for spec in specs:
            self.assertEqual(len(spec.formula_numbers), len(spec.formula_guides), spec.slug)
            self.assertEqual(list(spec.formula_numbers), [guide.number for guide in spec.formula_guides])

    def test_every_formula_guide_uses_requested_name_and_title_shape(self) -> None:
        charts = load_chapter3_module()
        for spec in charts.chapter3_chart_specs():
            self.assertTrue(spec.reading.strip(), spec.slug)
            self.assertTrue(spec.insight.strip(), spec.slug)
            rendered_text = " ".join(ET.fromstring(charts.render_chapter3_chart(spec)).itertext())
            for guide in spec.formula_guides:
                self.assertTrue(guide.name.strip())
                self.assertTrue(guide.expression.strip())
                self.assertTrue(guide.meaning.strip())
                expected = f"公式 {guide.number} · {guide.name} ：{guide.expression}"
                self.assertIn(expected, rendered_text, spec.slug)

    def test_known_source_conflicts_are_explicitly_disclosed(self) -> None:
        charts = load_chapter3_module()
        copy_by_formula: dict[int, str] = {}
        for spec in charts.chapter3_chart_specs():
            shared = " ".join([spec.caption, spec.insight, spec.reading])
            for guide in spec.formula_guides:
                copy_by_formula[guide.number] = " ".join([shared, guide.meaning])

        required_terms = {
            4: "少减mu",
            5: "权重",
            8: "100%",
            12: "+13",
            15: "索引",
            20: "重复计数",
            22: "未定义",
            23: "重叠",
            26: "没装满",
            31: "两次",
            35: "历史",
            41: "23.05",
        }
        for number, term in required_terms.items():
            self.assertIn(term, copy_by_formula[number], f"formula {number} hides a known conflict")


class Chapter3FormulaCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter3_module()

    def test_rarity_models_match_hand_calculation(self) -> None:
        self.assertEqual(2.5, self.charts.rarity_probability(1, 3, linear_k=0.5))
        self.assertAlmostEqual(4.096, self.charts.rarity_probability(1, 3, alpha=1.6))
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.charts.rarity_probability(1, 3)

    def test_roll_mapping_and_missing_mu_shift_are_exposed(self) -> None:
        self.assertEqual(50, self.charts.map_roll(20, 80, 0.5))
        self.assertEqual(1.0, self.charts.truncated_roll_as_written(1.0, 0.2))
        self.assertAlmostEqual(0.5, self.charts.truncated_roll_centered(1.0, 1.0, 0.2))

    def test_score_does_not_silently_normalize_weights(self) -> None:
        self.assertAlmostEqual(76, self.charts.equipment_score([80, 60, 90], [100, 100, 100], [0.5, 0.3, 0.2]))
        self.assertAlmostEqual(152, self.charts.equipment_score([80, 60, 90], [100, 100, 100], [1.0, 0.6, 0.4]))

    def test_quality_clamp_hits_both_limits(self) -> None:
        self.assertEqual(0.5, self.charts.quality_value(1, 0.25, -3))
        self.assertEqual(1.0, self.charts.quality_value(1, 0.25, 0))
        self.assertEqual(1.5, self.charts.quality_value(1, 0.25, 3))

    def test_prd_raw_formula_can_exceed_one_but_usable_value_is_clamped(self) -> None:
        step = self.charts.prd_step(0.05)
        self.assertAlmostEqual(0.05**2 / 1.05, step)
        self.assertGreater(self.charts.prd_probability(0.05, 500, step, clamp=False), 1)
        self.assertEqual(1, self.charts.prd_probability(0.05, 500, step, clamp=True))

    def test_segmented_enhancement_reverses_between_12_and_13(self) -> None:
        self.assertAlmostEqual(0.35, self.charts.segmented_enhancement_probability(12))
        self.assertAlmostEqual(0.38, self.charts.segmented_enhancement_probability(13))

    def test_exact_pity_distribution_sums_to_one(self) -> None:
        probabilities = self.charts.accumulated_pity_probabilities(0.1, 0.03, 20)
        distribution = self.charts.first_success_distribution(probabilities)
        self.assertAlmostEqual(1, sum(distribution))
        self.assertEqual(1, probabilities[-1])
        self.assertLess(self.charts.expected_attempts(probabilities), 10)

    def test_set_bonus_formula_has_real_gaps(self) -> None:
        calculate = self.charts.set_bonus_as_written
        self.assertEqual(15, calculate(2, 15, 20, 30))
        self.assertIsNone(calculate(3, 15, 20, 30))
        self.assertEqual(65, calculate(6, 15, 20, 30))
        self.assertIsNone(calculate(7, 15, 20, 30))

    def test_less_than_or_equal_combination_counts_empty_slots(self) -> None:
        at_most = self.charts.combination_count([4, 4, 4], 6, fill_exactly=False)
        exact = self.charts.combination_count([4, 4, 4], 6, fill_exactly=True)
        self.assertGreater(at_most, exact)
        self.assertEqual(math.comb(12, 6), exact)

    def test_exercise_curve_has_23_point_05_expected_attempts(self) -> None:
        probabilities = [self.charts.exercise_ssr_probability(attempt) for attempt in range(1, 101)]
        expectation = self.charts.expected_attempts(probabilities)
        cdf = self.charts.cumulative_success(probabilities)
        theoretical_maximum = sum(0.98**index for index in range(100))

        self.assertAlmostEqual(23.0465831293, expectation, places=8)
        self.assertAlmostEqual(0.97506224095, cdf[39], places=8)
        self.assertAlmostEqual(43.3690222053, theoretical_maximum, places=8)
        self.assertLess(theoretical_maximum, 48)


class Chapter3SvgGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter3_module()

    def test_every_renderer_produces_accessible_standalone_svg(self) -> None:
        namespace = "{http://www.w3.org/2000/svg}"
        for spec in self.charts.chapter3_chart_specs():
            with self.subTest(spec=spec.slug):
                svg = self.charts.render_chapter3_chart(spec)
                root = ET.fromstring(svg)
                text = " ".join(root.itertext())
                self.assertEqual("0 0 960 680", root.attrib.get("viewBox"))
                self.assertEqual("img", root.attrib.get("role"))
                self.assertEqual(",".join(map(str, spec.formula_numbers)), root.attrib.get("data-formulas"))
                self.assertIn("FORMULA VISUAL · CHAPTER 03", text)
                self.assertIn("怎么看这张图", text)
                self.assertIn("一句话结论", text)
                self.assertIsNotNone(root.find(f"{namespace}title"))
                self.assertIsNotNone(root.find(f"{namespace}desc"))

    def test_interactive_charts_hide_callouts_until_focus_or_hover(self) -> None:
        for spec in self.charts.chapter3_chart_specs():
            svg = self.charts.render_chapter3_chart(spec)
            if spec.slug in self.charts.INTERACTIVE_TOOLTIP_SLUGS:
                self.assertIn('data-interactive-tooltips="true"', svg)
                if "关键点：" in svg:
                    self.assertIn('data-role="annotation-trigger"', svg)
                    self.assertIn('[data-role="annotation-tooltip"] { opacity: 0;', svg)
            else:
                self.assertNotIn('data-interactive-tooltips="true"', svg)

    def test_undefined_set_counts_are_points_not_an_invented_interpolated_curve(self) -> None:
        spec = next(spec for spec in self.charts.chapter3_chart_specs() if spec.slug == "set-activation")
        root = ET.fromstring(self.charts.render_chapter3_chart(spec))
        text = " ".join(root.itertext())
        polylines = root.findall(".//{http://www.w3.org/2000/svg}polyline")

        self.assertEqual(1, len(polylines))
        self.assertEqual(2, len(polylines[0].attrib["points"].split()))
        self.assertIn("n=3：原式未定义", text)
        self.assertIn("n=5：原式未定义", text)

    def test_dnf_currencies_are_not_stacked_or_added_together(self) -> None:
        spec = next(spec for spec in self.charts.chapter3_chart_specs() if spec.slug == "dnf-enhancement")
        root = ET.fromstring(self.charts.render_chapter3_chart(spec))
        text = " ".join(root.itertext())

        self.assertIn("三种单位不能相加", text)
        self.assertIn("金币", text)
        self.assertIn("1250万", text)
        self.assertIn("结晶", text)
        self.assertIn("1250", text)
        self.assertNotIn("总计 200", text)

    def test_pity_expectation_gives_each_compared_model_its_own_mark(self) -> None:
        spec = next(spec for spec in self.charts.chapter3_chart_specs() if spec.slug == "pity-expectation")
        text = " ".join(ET.fromstring(self.charts.render_chapter3_chart(spec)).itertext())
        for label in ("无保底", "硬保底", "失败累积", "近似式"):
            self.assertIn(label, text)

    def test_output_is_deterministic_and_manifest_owned(self) -> None:
        with tempfile.TemporaryDirectory() as first, tempfile.TemporaryDirectory() as second:
            first_paths = self.charts.generate_all(Path(first))
            second_paths = self.charts.generate_all(Path(second))
            self.assertEqual(22, len(first_paths))
            self.assertEqual(
                [path.read_bytes() for path in first_paths],
                [path.read_bytes() for path in second_paths],
            )
            manifest = json.loads((Path(first) / ".formula-chart-manifest.json").read_text())
            self.assertEqual({path.name for path in first_paths}, set(manifest["generated"]))

    def test_committed_asset_trees_match_generator(self) -> None:
        source = REPO_ROOT / "assets" / "formula-charts" / "chapter3"
        site = REPO_ROOT / "html" / "assets" / "formula-charts" / "chapter3"
        with tempfile.TemporaryDirectory() as temp:
            generated = self.charts.generate_all(Path(temp))
            for path in generated:
                self.assertEqual(path.read_bytes(), (source / path.name).read_bytes(), path.name)
                self.assertEqual(path.read_bytes(), (site / path.name).read_bytes(), path.name)


class Chapter3DocumentInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter3_module()
        self.markdown = (REPO_ROOT / "chapter3.md").read_text(encoding="utf-8")
        self.html = (REPO_ROOT / "html" / "chapter3.html").read_text(encoding="utf-8")

    def test_injection_is_idempotent_in_markdown_and_html(self) -> None:
        for document, html_mode in ((self.markdown, False), (self.html, True)):
            injected = self.charts.inject_formula_figures(document, html_mode=html_mode)
            reinjected = self.charts.inject_formula_figures(injected, html_mode=html_mode)
            self.assertEqual(injected, reinjected)
            for spec in self.charts.chapter3_chart_specs():
                self.assertEqual(1, injected.count(f"<!-- formula-chart:{spec.slug} -->"))

    def test_exercise_chart_follows_its_details_answer_so_it_is_visible_collapsed(self) -> None:
        for document, html_mode in ((self.markdown, False), (self.html, True)):
            injected = self.charts.inject_formula_figures(document, html_mode=html_mode)
            formula = r"2\% + \frac{98\%}{80}"
            formula_index = injected.index(formula)
            marker_index = injected.index("<!-- formula-chart:exercise-ssr-pity -->")
            details_end = injected.index("</details>", formula_index)
            self.assertLess(formula_index, marker_index)
            self.assertLess(details_end, marker_index)

    def test_resource_and_time_charts_do_not_split_lists(self) -> None:
        injected_html = self.charts.inject_formula_figures(self.html, html_mode=True)
        protect_formula = injected_html.index(r"Protect(n) = \begin{cases}")
        protect_list_end = injected_html.index("</ul>", protect_formula)
        upgrade_marker = injected_html.index("<!-- formula-chart:upgrade-cost -->")
        total_marker = injected_html.index("<!-- formula-chart:total-cost-time -->")
        next_section = injected_html.index('<h3 id="344">')

        self.assertLess(protect_list_end, upgrade_marker)
        self.assertLess(total_marker, next_section)

    def test_committed_documents_and_cache_are_synchronized(self) -> None:
        for document in (self.markdown, self.html):
            for spec in self.charts.chapter3_chart_specs():
                self.assertEqual(1, document.count(f"<!-- formula-chart:{spec.slug} -->"), spec.slug)
        cache = json.loads((REPO_ROOT / "cache" / "conversion_cache.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.md5(self.markdown.encode("utf-8")).hexdigest(), cache["chapter3.md"]["hash"])
        article_start, article_end = self.charts.article_inner_bounds(self.html)
        self.assertEqual(self.html[article_start:article_end].strip(), cache["chapter3.md"]["content"])

    def test_cli_supports_full_generation_and_injection(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            temp_path = Path(temp)
            markdown = temp_path / "chapter3.md"
            html = temp_path / "chapter3.html"
            cache = temp_path / "cache.json"
            markdown.write_text(self.markdown, encoding="utf-8")
            html.write_text(self.html, encoding="utf-8")
            cache.write_text("{}\n", encoding="utf-8")
            result = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools" / "generate_chapter3_formula_charts.py"),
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
            self.assertIn("Generated 22 SVG charts", result.stdout)
            self.assertEqual(22, len(list((temp_path / "charts").glob("*.svg"))))
            self.assertIn("chapter3.md", json.loads(cache.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
