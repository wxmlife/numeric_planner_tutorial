from __future__ import annotations

import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def charts():
    try:
        from tools import generate_chapter6_formula_charts
    except ImportError as exc:
        raise AssertionError("Chapter 6 chart generator is not implemented") from exc
    return generate_chapter6_formula_charts


class Chapter6MathTests(unittest.TestCase):
    def test_geometric_distribution_and_quantiles(self):
        c = charts()
        self.assertAlmostEqual(c.geometric_cdf(.02, 100), .8673804441)
        self.assertAlmostEqual(c.geometric_survival(.02, 200), .0175879466)
        self.assertEqual(c.geometric_quantile(.02, .5), 35)
        self.assertEqual(c.geometric_quantile(1, .95), 1)
        self.assertEqual(c.geometric_moments(.02), (50, 2450))

    def test_hard_pity_uses_nth_draw_and_cycle_mean(self):
        c = charts()
        mass = c.hard_pity_pmf(.01, 90)
        self.assertEqual(len(mass), 90)
        self.assertAlmostEqual(sum(mass), 1)
        self.assertAlmostEqual(mass[-1], .99**89)
        self.assertAlmostEqual(c.distribution_mean(mass), 59.5268027322)
        self.assertAlmostEqual(c.hard_pity_mean(.01, 90), c.distribution_mean(mass))
        self.assertAlmostEqual(c.effective_rate(.01, 90), 1 / c.distribution_mean(mass))
        self.assertEqual(c.hard_pity_pmf(0, 3), [0, 0, 1])
        self.assertEqual(c.hard_pity_mean(1, 90), 1)

    def test_prd_rate_is_reciprocal_mean_not_pmf_sum(self):
        c = charts()
        mass = c.prd_pmf(.0322)
        self.assertEqual(len(mass), 32)
        self.assertAlmostEqual(sum(mass), 1)
        self.assertAlmostEqual(c.prd_rate(.0322), 1 / c.distribution_mean(mass))
        self.assertAlmostEqual(c.prd_rate(.0322), .15, delta=.0001)
        self.assertAlmostEqual(c.prd_hazard(.0322, 5), .161)
        self.assertEqual(c.prd_hazard(.0322, 32), 1)
        self.assertEqual(c.prd_hazard(.0322, 1), .0322)

    def test_soft_pity_and_specific_target_bounds(self):
        c = charts()
        hazard = c.soft_pity_hazards(.01, 50, 90)
        self.assertEqual(hazard[49], .01)
        self.assertAlmostEqual(hazard[50], .03475)
        self.assertEqual(hazard[-1], 1)
        self.assertAlmostEqual(sum(c.hazard_pmf(hazard)), 1)
        self.assertLess(c.distribution_mean(c.hazard_pmf(hazard)), c.hard_pity_mean(.01, 90))
        self.assertEqual(c.target_worst_case(90, 1), 180)
        self.assertEqual(c.target_worst_case(90, 2), 270)
        self.assertAlmostEqual(c.target_mean(60, .375), 97.5)

    def test_weights_revenue_and_public_reward_schedule(self):
        c = charts()
        self.assertEqual(c.normalize_weights([1, 3, 6]), [.1, .3, .6])
        self.assertAlmostEqual(sum(c.rarity_probabilities(4, 2)), 1)
        self.assertEqual(c.adjusted_weight(10, 2, 1), 30)
        self.assertEqual(c.luck_score(50, 50), 50)
        self.assertEqual(c.luck_score(200, 50), 0)
        self.assertEqual(c.reward_total(30, 10, .5, .1), 20)
        self.assertEqual(c.reward_total(100, 10, .5, .1), 27)
        self.assertEqual(c.revenue(1_000_000, .08, 125), 10_000_000)

    def test_invalid_probability_domains_are_rejected(self):
        c = charts()
        for fn, args in ((c.geometric_cdf, (-.1, 10)), (c.geometric_moments, (0,)),
                         (c.prd_pmf, (0,)), (c.hard_pity_pmf, (.1, 0)),
                         (c.normalize_weights, ([0, 0],)), (c.normalize_weights, ([-1, 2],)),
                         (c.soft_pity_hazards, (.1, 90, 80))):
            with self.assertRaises(ValueError):
                fn(*args)


class Chapter6ChartTests(unittest.TestCase):
    def test_nineteen_display_formulas_and_seven_exercises_are_covered(self):
        c = charts()
        formulas = c.chapter6_formula_specs()
        covered = [n for spec in formulas for n in spec.formula_numbers]
        self.assertEqual(sorted(covered), list(range(1, 20)))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual(len(formulas), 15)
        self.assertEqual(len(c.chapter6_exercise_specs()), 7)
        self.assertEqual(len(c.chapter6_chart_specs()), 22)

    def test_standalone_svg_copy_and_interactive_annotations(self):
        c = charts()
        for spec in c.chapter6_chart_specs():
            svg = c.render_chapter6_chart(spec)
            root = ET.fromstring(svg)
            text = " ".join(root.itertext())
            self.assertIn(spec.title, text)
            self.assertIn("怎么看这张图", text)
            self.assertIn("一句话结论", text)
            self.assertTrue(spec.reading and spec.insight)
            self.assertIn('data-role="x-axis-title"', svg)
            for guide in spec.formula_guides:
                self.assertIn(f"公式 {guide.number} · {guide.name} ：{guide.expression}", text)
            for node in root.iter('{http://www.w3.org/2000/svg}text'):
                self.assertGreaterEqual(float(node.attrib.get('font-size', 11)), 11)
            if spec.slug in c.INTERACTIVE_TOOLTIP_SLUGS:
                self.assertIn('data-role="annotation-trigger"', svg)
                self.assertIn('data-role="annotation-tooltip"', svg)

    def test_deterministic_generated_assets_match_both_roots(self):
        c = charts()
        with tempfile.TemporaryDirectory() as directory:
            paths = c.generate_all(Path(directory))
            self.assertEqual(len(paths), 22)
            for path in paths:
                for asset_root in (ROOT / 'assets/formula-charts/chapter6', ROOT / 'html/assets/formula-charts/chapter6'):
                    self.assertEqual(path.read_bytes(), (asset_root / path.name).read_bytes())

    def test_discrete_pmf_panel_does_not_erase_the_neighboring_hazard_curve(self):
        c = charts()
        spec = next(s for s in c.chapter6_chart_specs() if s.slug == 'soft-pity-hazard')
        svg = ET.fromstring(c.render_chapter6_chart(spec))
        polylines = list(svg.iter('{http://www.w3.org/2000/svg}polyline'))
        self.assertEqual(len(polylines), 1, 'the left hazard curve must remain when the right PMF uses stems')

    def test_target_waits_are_labelled_as_means_and_six_star_rate_is_visible(self):
        c = charts()
        specs = {s.slug: s for s in c.chapter6_chart_specs()}
        target = " ".join(ET.fromstring(c.render_chapter6_chart(specs['target-up-guarantee'])).itertext())
        self.assertIn('平均再等60抽', target)
        self.assertIn('下个五星必为目标', target)
        self.assertIn('两条路径分别平均60抽与120抽', target)
        self.assertNotIn('37.5%等60抽，62.5%等120抽', target)
        combined = " ".join(ET.fromstring(c.render_chapter6_chart(specs['exercise-6-7'])).itertext())
        self.assertIn('前79抽固定1.5%', combined)

    def test_guide_colors_and_dashes_match_actual_named_curves(self):
        c = charts()
        specs = {s.slug: s for s in c.chapter6_chart_specs()}
        for slug, number, label in (('prd-hazard-reset', 2, '长期名义15%'),
                                    ('expected-wait-comparison', 12, '含保底平均等待')):
            spec = specs[slug]
            guide = next(g for g in spec.formula_guides if g.number == number)
            svg = ET.fromstring(c.render_chapter6_chart(spec))
            series = next(g for g in svg.iter('{http://www.w3.org/2000/svg}g') if g.get('data-series-name') == label)
            polyline = series.find('{http://www.w3.org/2000/svg}polyline')
            self.assertEqual(guide.color, polyline.get('stroke'))
            self.assertEqual(guide.dash, polyline.get('stroke-dasharray'))

    def test_injection_is_idempotent_and_answers_remain_collapsed(self):
        c = charts()
        for path, html_mode in ((ROOT / 'chapter6.md', False), (ROOT / 'html/chapter6.html', True)):
            source = path.read_text()
            result = c.inject_formula_figures(source, html_mode=html_mode)
            self.assertEqual(result, c.inject_formula_figures(result, html_mode=html_mode))
            for spec in c.chapter6_chart_specs():
                self.assertEqual(result.count(f'<!-- formula-chart:{spec.slug} -->'), 1)
            for index in range(1, 8):
                start = result.index(f'练习6.{index}：')
                answer_start = result.index('<details>', start)
                answer_end = result.index('</details>', answer_start)
                marker = result.index(f'<!-- formula-chart:exercise-6-{index} -->')
                self.assertLess(answer_start, marker)
                self.assertLess(marker, answer_end)


if __name__ == '__main__':
    unittest.main()
