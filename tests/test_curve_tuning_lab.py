from __future__ import annotations

import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_lab_module():
    try:
        from tools import generate_curve_tuning_lab
    except ModuleNotFoundError as exc:
        raise AssertionError("curve tuning lab generator is not implemented") from exc
    return generate_curve_tuning_lab


class CurveTuningCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lab = load_lab_module()

    def test_balanced_experience_preset_matches_all_four_early_stage_bands(self) -> None:
        times = self.lab.experience_minutes(base=75, exponent=1.25, xp_per_minute=100, max_level=60)
        stage_means = self.lab.stage_means(times, ((1, 5), (6, 10), (11, 15), (16, 20)))

        self.assertEqual(60, len(times))
        self.assertAlmostEqual(3.0690351637, stage_means[0], places=8)
        self.assertAlmostEqual(10.1403206137, stage_means[1], places=8)
        self.assertAlmostEqual(18.5478916071, stage_means[2], places=8)
        self.assertAlmostEqual(27.8337072359, stage_means[3], places=8)
        for value, (low, high) in zip(stage_means, self.lab.EXPERIENCE_TARGET_BANDS):
            self.assertGreaterEqual(value, low)
            self.assertLessEqual(value, high)
        self.assertAlmostEqual(15.3451758183, sum(times[:5]), places=8)
        self.assertAlmostEqual(297.9547731020, sum(times[:20]), places=8)

    def test_experience_inputs_are_validated(self) -> None:
        with self.assertRaisesRegex(ValueError, "base"):
            self.lab.experience_minutes(base=0, exponent=1.25, xp_per_minute=100, max_level=60)
        with self.assertRaisesRegex(ValueError, "exponent"):
            self.lab.experience_minutes(base=75, exponent=0, xp_per_minute=100, max_level=60)
        with self.assertRaisesRegex(ValueError, "xp_per_minute"):
            self.lab.experience_minutes(base=75, exponent=1.25, xp_per_minute=0, max_level=60)

    def test_exact_pity_distribution_sums_to_one_and_matches_hand_checked_case(self) -> None:
        result = self.lab.pity_distribution(
            base_probability=0.02,
            increment=0.01225,
            increase_after_attempt=20,
            hard_pity=100,
        )

        self.assertAlmostEqual(1.0, sum(result.probabilities), places=12)
        self.assertAlmostEqual(23.0465831293, result.expected_attempts, places=8)
        self.assertAlmostEqual(0.97506224095, sum(result.probabilities[:40]), places=8)
        self.assertEqual(25, result.quantile(0.5))
        self.assertEqual(35, result.quantile(0.9))
        self.assertEqual(43, result.quantile(0.99))

    def test_textbook_target_of_fifty_is_impossible_under_two_percent_floor(self) -> None:
        maximum = self.lab.maximum_expected_attempts(probability_floor=0.02, hard_pity=100)
        self.assertAlmostEqual(43.3690222053, maximum, places=8)
        self.assertLess(maximum, 50)

    def test_hard_pity_and_probability_clamp_are_exact(self) -> None:
        result = self.lab.pity_distribution(
            base_probability=0.8,
            increment=0.3,
            increase_after_attempt=1,
            hard_pity=5,
        )
        self.assertAlmostEqual(0.8, result.probabilities[0])
        self.assertAlmostEqual(0.2, result.probabilities[1])
        self.assertTrue(all(math.isclose(value, 0.0, abs_tol=1e-12) for value in result.probabilities[2:]))
        self.assertAlmostEqual(1.2, result.expected_attempts)

    def test_default_enhancement_profile_uses_exact_distribution(self) -> None:
        base = self.lab.enhancement_probability(12, minimum=0.05, maximum=1.0, decay=0.18)
        result = self.lab.pity_distribution(
            base_probability=base,
            increment=0.05,
            increase_after_attempt=1,
            hard_pity=10,
        )
        self.assertAlmostEqual(0.1595588649861594, base, places=12)
        self.assertAlmostEqual(3.8006406820503753, result.expected_attempts, places=12)
        self.assertAlmostEqual(0.5081107044630379, sum(result.probabilities[:3]), places=12)
        self.assertAlmostEqual(0.9305938024981483, sum(result.probabilities[:7]), places=12)
        self.assertEqual((3, 7, 10), (result.quantile(0.5), result.quantile(0.9), result.quantile(0.99)))

    def test_original_segmented_curve_discloses_the_level_thirteen_rebound(self) -> None:
        self.assertAlmostEqual(0.35, self.lab.original_segmented_probability(12))
        self.assertAlmostEqual(0.38, self.lab.original_segmented_probability(13))
        self.assertGreater(self.lab.original_segmented_probability(13), self.lab.original_segmented_probability(12))

    def test_probability_model_rejects_invalid_parameters(self) -> None:
        for kwargs in (
            dict(base_probability=0, increment=0.01, increase_after_attempt=20, hard_pity=100),
            dict(base_probability=0.02, increment=-0.01, increase_after_attempt=20, hard_pity=100),
            dict(base_probability=0.02, increment=0.01, increase_after_attempt=-1, hard_pity=100),
            dict(base_probability=0.02, increment=0.01, increase_after_attempt=20, hard_pity=0),
        ):
            with self.assertRaises(ValueError):
                self.lab.pity_distribution(**kwargs)


class CurveTuningArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lab = load_lab_module()

    def test_standalone_lab_contains_two_modes_and_progressive_initial_content(self) -> None:
        page = self.lab.render_lab_html()
        required_fragments = (
            'data-mode="experience"',
            'data-mode="enhancement"',
            'id="experience-chart"',
            'id="enhancement-chart"',
            'type="range"',
            'aria-live="polite"',
            'E(n) = B × n^β',
            'P(n) = Pmin + (Pmax − Pmin)e',
            '练习3.5原案',
            '目标不可达',
            '<noscript>',
            'prefers-reduced-motion',
        )
        for fragment in required_fragments:
            self.assertIn(fragment, page)
        self.assertNotIn('<script src="', page)
        self.assertNotIn('<link rel="stylesheet"', page)
        self.assertNotIn("fetch(", page)

    def test_assets_are_byte_identical_in_both_site_roots(self) -> None:
        expected = self.lab.render_lab_html().encode("utf-8")
        paths = (
            REPO_ROOT / "assets/formula-charts/shared/curve-tuning-lab.html",
            REPO_ROOT / "html/assets/formula-charts/shared/curve-tuning-lab.html",
        )
        for path in paths:
            self.assertTrue(path.is_file(), path)
            self.assertEqual(hashlib.sha256(expected).digest(), hashlib.sha256(path.read_bytes()).digest(), path)

    def test_injection_is_idempotent_and_uses_a_distinct_component_class(self) -> None:
        chapter2 = (REPO_ROOT / "chapter2.md").read_text(encoding="utf-8")
        chapter3 = (REPO_ROOT / "chapter3.md").read_text(encoding="utf-8")
        injected2 = self.lab.inject_simulator(chapter2, chapter=2, html_mode=False)
        injected3 = self.lab.inject_simulator(chapter3, chapter=3, html_mode=False)

        for chapter, injected in ((2, injected2), (3, injected3)):
            self.assertEqual(1, injected.count("<!-- formula-simulator:curve-tuning-lab -->"))
            self.assertEqual(injected, self.lab.inject_simulator(injected, chapter=chapter, html_mode=False))
            self.assertIn('class="curve-tuning-lab"', injected)
            self.assertNotIn('class="formula-chart curve-tuning-lab"', injected)
        self.assertLess(injected2.index("<!-- formula-simulator:curve-tuning-lab -->"), injected2.index("### 2.2.3"))
        self.assertLess(injected3.index("<!-- formula-simulator:curve-tuning-lab -->"), injected3.index("### 3.4.2"))

    def test_checked_in_documents_and_cache_are_synchronized(self) -> None:
        markdown2 = (REPO_ROOT / "chapter2.md").read_text(encoding="utf-8")
        markdown3 = (REPO_ROOT / "chapter3.md").read_text(encoding="utf-8")
        html2 = (REPO_ROOT / "html/chapter2.html").read_text(encoding="utf-8")
        html3 = (REPO_ROOT / "html/chapter3.html").read_text(encoding="utf-8")
        cache = json.loads((REPO_ROOT / "cache/conversion_cache.json").read_text(encoding="utf-8"))

        for number, markdown, html in ((2, markdown2, html2), (3, markdown3, html3)):
            marker = "<!-- formula-simulator:curve-tuning-lab -->"
            self.assertEqual(1, markdown.count(marker))
            self.assertEqual(1, html.count(marker))
            self.assertEqual(hashlib.md5(markdown.encode("utf-8")).hexdigest(), cache[f"chapter{number}.md"]["hash"])

    def test_cli_can_write_deterministic_assets_to_arbitrary_directories(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            first = root / "first"
            second = root / "second"
            paths = self.lab.generate_assets((first, second))
            self.assertEqual(2, len(paths))
            self.assertEqual((first / "curve-tuning-lab.html").read_bytes(), (second / "curve-tuning-lab.html").read_bytes())


if __name__ == "__main__":
    unittest.main()
