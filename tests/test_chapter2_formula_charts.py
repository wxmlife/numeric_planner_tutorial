from __future__ import annotations

import math
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_chapter2_module():
    try:
        from tools import generate_chapter2_formula_charts
    except ModuleNotFoundError as exc:
        raise AssertionError("chapter 2 formula chart generator is not implemented") from exc
    return generate_chapter2_formula_charts


class Chapter2FormulaSpecificationTests(unittest.TestCase):
    def test_display_formula_signatures_are_stable(self) -> None:
        charts = load_chapter2_module()
        markdown = (REPO_ROOT / "chapter2.md").read_text(encoding="utf-8")
        formulas = charts.extract_formula_blocks(markdown)

        self.assertEqual(49, len(formulas))
        self.assertEqual(49, len(charts.DISPLAY_FORMULA_SIGNATURES))
        for number, (formula, signature) in enumerate(
            zip(formulas, charts.DISPLAY_FORMULA_SIGNATURES),
            1,
        ):
            self.assertIn(signature, formula, f"formula {number} drifted from its chart mapping")

    def test_two_explicit_inline_formulas_have_stable_anchors(self) -> None:
        charts = load_chapter2_module()
        markdown = (REPO_ROOT / "chapter2.md").read_text(encoding="utf-8")

        self.assertEqual({"14A", "20A"}, set(charts.EXTRA_FORMULA_ANCHORS))
        for number, anchor in charts.EXTRA_FORMULA_ANCHORS.items():
            self.assertEqual(1, markdown.count(anchor), f"formula {number} anchor is missing or ambiguous")

    def test_all_formula_items_are_covered_once(self) -> None:
        charts = load_chapter2_module()
        specs = charts.chapter2_chart_specs()
        covered = [number for spec in specs for number in spec.formula_numbers]
        expected = {*range(1, 50), "14A", "20A"}

        self.assertEqual(27, len(specs))
        self.assertEqual(expected, set(covered))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertEqual(
            {spec.slug for spec in specs},
            set(charts.RENDERER_REGISTRY),
            "every chart spec needs exactly one registered renderer kind",
        )
        self.assertEqual(
            {spec.slug for spec in specs},
            set(charts.GUIDE_STYLES),
            "every chart needs an explicit formula-to-mark style mapping",
        )
        for spec in specs:
            self.assertEqual(len(spec.formula_numbers), len(charts.GUIDE_STYLES[spec.slug]), spec.slug)

    def test_every_formula_has_the_requested_short_name_and_guide(self) -> None:
        charts = load_chapter2_module()
        expected_names = {
            1: "线性经验",
            2: "二次经验",
            3: "三次经验",
            4: "指数经验",
            5: "分段经验",
            6: "线性属性",
            7: "累加属性",
            8: "里程碑成长",
            9: "幂次属性",
            10: "对数属性",
            11: "根号属性",
            12: "属性乘区",
            13: "强化成功率",
            14: "五级涨价",
            "14A": "属性软上限",
            15: "加权战力",
            16: "暴击协同",
            17: "特效期望",
            18: "实战修正",
            19: "复合匹配",
            "20A": "战力对数压缩",
            20: "相对战力",
            21: "突破属性",
            22: "转生点数",
            23: "转生累积收益",
            24: "转生经验加速",
            25: "材料翻倍",
            26: "非HP属性",
            27: "HP属性",
            28: "属性差来源",
            29: "突破攻击",
            30: "原石换体力",
            31: "MMO后段经验",
            32: "版本三倍膨胀",
            33: "等级压缩",
            34: "属性幂压缩",
            35: "经验框架",
            36: "属性来源",
            37: "等级碾压倍率",
            38: "伤害钳制",
            39: "成长断层",
            40: "月度通胀",
            41: "饱和属性",
            42: "选择率抑制",
            43: "奖励间隔",
            44: "五维战力",
            45: "对数防膨胀",
            46: "冷门路线补偿",
            47: "转生继承",
            48: "转生点数收益",
            49: "转生差压缩",
        }

        actual = {}
        for spec in charts.chapter2_chart_specs():
            self.assertTrue(spec.reading.strip(), spec.slug)
            self.assertTrue(spec.insight.strip(), spec.slug)
            self.assertEqual(list(spec.formula_numbers), [guide.number for guide in spec.formula_guides])
            for guide in spec.formula_guides:
                actual[guide.number] = guide.name
                self.assertTrue(guide.expression.strip())
                self.assertTrue(guide.meaning.strip())
        self.assertEqual(expected_names, actual)

    def test_visible_formula_expressions_preserve_required_operators(self) -> None:
        charts = load_chapter2_module()
        self.assertIn("(1+百分比加成)", charts.FORMULA_DETAILS[12][1])
        self.assertIn("1.5^(⌊n/5⌋)", charts.FORMULA_DETAILS[14][1])

    def test_known_formula_ambiguities_are_disclosed_in_chart_copy(self) -> None:
        charts = load_chapter2_module()
        copy_by_number = {}
        for spec in charts.chapter2_chart_specs():
            for number in spec.formula_numbers:
                copy_by_number[number] = " ".join(
                    [
                        spec.caption,
                        spec.insight,
                        spec.reading,
                        *[guide.meaning for guide in spec.formula_guides],
                    ]
                )

        required_terms = {
            5: "跳变",
            8: "示例表",
            10: "没有有限上限",
            14: "第5级",
            30: "重复计算",
            31: "假设",
            37: "倍率",
            42: "百分点",
            47: "负数",
            49: "非负",
        }
        for number, term in required_terms.items():
            self.assertIn(term, copy_by_number[number], f"formula {number} hides its ambiguity")


class Chapter2FormulaCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter2_module()

    def test_piecewise_experience_exposes_both_discontinuities(self) -> None:
        calculate = self.charts.piecewise_experience
        self.assertEqual(1_000, calculate(10))
        self.assertEqual(2_650, calculate(11))
        self.assertEqual(34_000, calculate(30))
        self.assertEqual(21_150, calculate(31))
        with self.assertRaisesRegex(ValueError, "const"):
            calculate(61)

    def test_milestone_formula_and_example_table_use_different_rules(self) -> None:
        formula = self.charts.milestone_increment
        self.assertEqual(10, formula(9, normal=10, bonus=50, milestones={10}, table_rule=False))
        self.assertEqual(50, formula(10, normal=10, bonus=50, milestones={10}, table_rule=False))
        self.assertEqual(60, formula(10, normal=10, bonus=50, milestones={10}, table_rule=True))

    def test_floor_cost_changes_at_the_fifth_level_as_written(self) -> None:
        calculate = self.charts.step_cost
        self.assertEqual(100, calculate(100, 4))
        self.assertEqual(150, calculate(100, 5))
        self.assertEqual(150, calculate(100, 9))
        self.assertEqual(225, calculate(100, 10))

    def test_soft_cap_is_continuous_and_halves_excess(self) -> None:
        calculate = self.charts.soft_cap
        self.assertEqual(80, calculate(80, threshold=100))
        self.assertEqual(100, calculate(100, threshold=100))
        self.assertEqual(125, calculate(150, threshold=100))

    def test_rebirth_sum_and_material_growth_match_hand_calculation(self) -> None:
        self.assertEqual(360, self.charts.rebirth_total_yield(100, 3))
        self.assertEqual(20, self.charts.material_demand(20, 1))
        self.assertEqual(320, self.charts.material_demand(20, 5))

    def test_level_damage_clamp_hits_both_bounds(self) -> None:
        calculate = self.charts.level_damage_multiplier
        self.assertEqual(0.5, calculate(-100))
        self.assertEqual(1.0, calculate(0))
        self.assertEqual(1.5, calculate(100))

    def test_saturation_reaches_half_at_its_half_life(self) -> None:
        k = math.log(2) / 10
        self.assertAlmostEqual(500, self.charts.saturated_attribute(1_000, k, 10))

    def test_choice_rate_formulas_make_their_units_visible_in_values(self) -> None:
        self.assertAlmostEqual(1 / 6, self.charts.choice_suppression(50))
        self.assertAlmostEqual(1.3, self.charts.route_bonus(0.5))

    def test_rebirth_inheritance_turns_negative_after_seventy(self) -> None:
        calculate = self.charts.rebirth_inheritance
        self.assertAlmostEqual(0.6, calculate(10))
        self.assertAlmostEqual(0.0, calculate(70))
        self.assertAlmostEqual(-0.01, calculate(71))

    def test_rebirth_gap_requires_a_nonnegative_difference(self) -> None:
        self.assertAlmostEqual(math.sqrt(10) * 0.1, self.charts.rebirth_gap(10))
        with self.assertRaisesRegex(ValueError, "nonnegative"):
            self.charts.rebirth_gap(-1)


class Chapter2SvgGenerationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter2_module()

    @staticmethod
    def _root(svg: str) -> ET.Element:
        return ET.fromstring(svg)

    def test_every_renderer_produces_accessible_standalone_svg(self) -> None:
        for spec in self.charts.chapter2_chart_specs():
            with self.subTest(spec=spec.slug):
                svg = self.charts.render_chapter2_chart(spec)
                root = self._root(svg)
                text = " ".join(root.itertext())
                formula_numbers = ",".join(str(number) for number in spec.formula_numbers)

                self.assertEqual("0 0 960 680", root.attrib.get("viewBox"))
                self.assertEqual("img", root.attrib.get("role"))
                self.assertEqual(formula_numbers, root.attrib.get("data-formulas"))
                self.assertIn("FORMULA VISUAL · CHAPTER 02", text)
                self.assertIn("怎么看这张图", text)
                self.assertIn("一句话结论", text)
                self.assertIsNotNone(root.find("{http://www.w3.org/2000/svg}title"))
                description = root.find("{http://www.w3.org/2000/svg}desc")
                self.assertIsNotNone(description)
                for guide in spec.formula_guides:
                    requested_title = f"公式 {guide.number} · {guide.name} ：{guide.expression}"
                    self.assertIn(requested_title, text)
                    self.assertIn(f"公式{guide.number}·{guide.name}", description.text or "")
                marks = list(root.iter("{http://www.w3.org/2000/svg}polyline"))
                marks += list(root.iter("{http://www.w3.org/2000/svg}rect"))
                marks += list(root.iter("{http://www.w3.org/2000/svg}circle"))
                self.assertGreaterEqual(len(marks), 8, "chart must contain real explanatory marks")

    def test_interactive_charts_hide_focusable_key_point_copy_by_default(self) -> None:
        for spec in self.charts.chapter2_chart_specs():
            root = self._root(self.charts.render_chapter2_chart(spec))
            triggers = [
                element
                for element in root.iter("{http://www.w3.org/2000/svg}g")
                if element.attrib.get("data-role") == "annotation-trigger"
            ]
            if spec.slug in self.charts.INTERACTIVE_TOOLTIP_SLUGS:
                self.assertEqual("true", root.attrib.get("data-interactive-tooltips"), spec.slug)
                self.assertGreaterEqual(len(triggers), 1, spec.slug)
                for trigger in triggers:
                    self.assertEqual("0", trigger.attrib.get("tabindex"))
                    self.assertEqual("button", trigger.attrib.get("role"))
                    self.assertTrue(trigger.attrib.get("aria-label"))
                svg = self.charts.render_chapter2_chart(spec)
                self.assertIn('[data-role="annotation-tooltip"] { opacity: 0;', svg)
            else:
                self.assertIsNone(root.attrib.get("data-interactive-tooltips"), spec.slug)
                self.assertEqual([], triggers, spec.slug)

    def test_interaction_hint_lives_in_formula_guide_header_not_plot(self) -> None:
        namespace = "{http://www.w3.org/2000/svg}text"
        for spec in self.charts.chapter2_chart_specs():
            if spec.slug not in self.charts.INTERACTIVE_TOOLTIP_SLUGS:
                continue
            root = self._root(self.charts.render_chapter2_chart(spec))
            title = next(
                node for node in root.iter(namespace)
                if node.text == "先认公式：公式号和图形一一对应"
            )
            hints = [
                node for node in root.iter(namespace)
                if node.attrib.get("data-role") == "interaction-hint"
            ]
            with self.subTest(slug=spec.slug):
                self.assertEqual(1, len(hints))
                hint = hints[0]
                self.assertEqual(title.attrib["y"], hint.attrib["y"])
                self.assertGreater(float(hint.attrib["x"]), float(title.attrib["x"]) + 400)
                self.assertLess(float(hint.attrib["y"]), self.charts.PLOT_Y)

    def test_line_panel_titles_and_series_use_separate_semantic_header_lanes(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "piecewise-experience"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}text"
        titles = [
            node for node in root.iter(namespace)
            if node.attrib.get("data-role") == "panel-title"
        ]
        labels = [
            node for node in root.iter(namespace)
            if node.attrib.get("data-role") == "series-label"
        ]
        polylines = list(root.iter("{http://www.w3.org/2000/svg}polyline"))

        self.assertEqual(["按原式分段（纵轴压缩到0–90k）"], [node.text for node in titles])
        self.assertEqual({"1–10级", "11–30级", "31–60级"}, {node.text for node in labels})
        starts = [node for node in root.iter() if node.attrib.get("data-role") == "segment-start"]
        boundaries = [node.text for node in root.iter() if node.attrib.get("data-role") == "segment-boundary"]
        self.assertEqual([self.charts.TEAL, self.charts.CORAL], [point.attrib["fill"] for point in starts])
        self.assertEqual(["10→11", "30→31"], boundaries)
        self.assertTrue(polylines)
        first_curve_y = min(
            float(point.split(",")[1])
            for polyline in polylines
            for point in polyline.attrib["points"].split()
        )
        self.assertLess(max(float(node.attrib["y"]) for node in labels) + 8, first_curve_y)

    def test_line_panel_endpoint_ticks_stay_inside_axis_and_clear_the_origin(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "piecewise-experience"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}text"
        x_ticks = [
            node for node in root.iter(namespace)
            if node.attrib.get("data-role") == "x-axis-tick"
        ]
        y_ticks = [
            node for node in root.iter(namespace)
            if node.attrib.get("data-role") == "y-axis-tick"
        ]

        self.assertEqual("start", x_ticks[0].attrib.get("text-anchor"))
        self.assertEqual("end", x_ticks[-1].attrib.get("text-anchor"))
        bottom_y_tick = max(y_ticks, key=lambda node: float(node.attrib["y"]))
        self.assertGreaterEqual(
            float(x_ticks[0].attrib["y"]) - float(bottom_y_tick.attrib["y"]),
            10,
        )

    def test_threshold_line_is_masked_behind_nearby_bar_values(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "inflation-control"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}"
        threshold = next(
            node for node in root.iter(f"{namespace}line")
            if node.attrib.get("data-role") == "threshold-line"
        )
        value_group = next(
            node for node in root.iter(f"{namespace}g")
            if node.attrib.get("data-role") == "bar-value-label"
            and node.attrib.get("data-value") == "9"
        )
        backdrop = next(node for node in value_group.iter(f"{namespace}rect"))
        label = next(node for node in value_group.iter(f"{namespace}text"))
        threshold_y = float(threshold.attrib["y1"])

        self.assertLessEqual(float(backdrop.attrib["y"]), threshold_y)
        self.assertGreaterEqual(float(backdrop.attrib["y"]) + float(backdrop.attrib["height"]), threshold_y)
        self.assertEqual("#FBFDFF", backdrop.attrib.get("fill"))
        self.assertEqual("9", label.text)

    def test_stacked_components_use_an_external_legend_even_when_segments_are_narrow(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "pokemon-stats"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}"
        legends = [
            node for node in root.iter(f"{namespace}g")
            if node.attrib.get("data-role") == "stacked-component-legend"
        ]
        labels = [
            node for node in root.iter(f"{namespace}text")
            if node.attrib.get("data-role") == "stacked-component-label"
        ]

        self.assertEqual(3, len(legends))
        self.assertTrue(all(group.attrib.get("data-label-placement") == "legend" for group in legends))
        self.assertEqual({"种族×2", "IV", "EV÷4"}, {node.text for node in labels})

    def test_multiline_comparisons_do_not_rely_on_color_alone(self) -> None:
        for slug in {
            "experience-models",
            "attribute-growth",
            "power-compression",
            "breakthrough-attribute",
            "mmo-growth",
            "level-stat-squish",
            "level-gap-control",
            "choice-rate-suppression",
            "reward-cadence",
        }:
            spec = next(spec for spec in self.charts.chapter2_chart_specs() if spec.slug == slug)
            root = self._root(self.charts.render_chapter2_chart(spec))
            styled_lines = [
                element
                for element in root.iter("{http://www.w3.org/2000/svg}polyline")
                if element.attrib.get("stroke-dasharray")
            ]
            direct_labels = [
                element
                for element in root.iter("{http://www.w3.org/2000/svg}g")
                if element.attrib.get("data-role") == "direct-series-label"
            ]
            self.assertTrue(styled_lines or direct_labels, slug)

    def test_formula_guides_match_the_marks_used_in_the_plot(self) -> None:
        expected = {
            "enhancement-investment": {
                13: ("line", self.charts.BLUE, None),
                14: ("bar", self.charts.BLUE, None),
                "14A": ("line", self.charts.CORAL, None),
            },
            "choice-rate-suppression": {
                42: ("line", self.charts.CORAL, None),
            },
            "exercise-rebirth": {
                47: ("line", self.charts.CORAL, None),
                48: ("line", self.charts.BLUE, "10 6"),
                49: ("line", self.charts.TEAL, "3 5"),
            },
        }
        specs = {spec.slug: spec for spec in self.charts.chapter2_chart_specs()}
        for slug, styles in expected.items():
            guides = {guide.number: guide for guide in specs[slug].formula_guides}
            for number, style in styles.items():
                with self.subTest(slug=slug, number=number):
                    guide = guides[number]
                    self.assertEqual(style, (guide.series, guide.color, guide.dash))

    def test_stacked_legends_choose_readable_text_for_the_page_background(self) -> None:
        expected_components = {
            "weighted-power": {"ATK": self.charts.BLUE, "DEF": self.charts.TEAL, "HP": self.charts.CORAL, "SPD": self.charts.GOLD},
            "exercise-weighted-power": {"ATK": self.charts.BLUE, "DEF": self.charts.TEAL, "HP": self.charts.CORAL, "暴击": self.charts.GOLD, "暴伤": self.charts.COLORS[4]},
            "combat-match-score": {"战力40": self.charts.BLUE, "段位30": self.charts.TEAL, "胜率20": self.charts.CORAL, "近期10": self.charts.GOLD},
            "pokemon-stats": {"种族×2": self.charts.CORAL, "IV": self.charts.GOLD, "EV÷4": self.charts.COLORS[4]},
            "genshin-investment": {"基础×等级": self.charts.BLUE, "突破加成": self.charts.CORAL},
        }
        text_tag = "{http://www.w3.org/2000/svg}text"
        for slug, components in expected_components.items():
            spec = next(spec for spec in self.charts.chapter2_chart_specs() if spec.slug == slug)
            root = self._root(self.charts.render_chapter2_chart(spec))
            labels = {
                node.text: node.attrib.get("fill")
                for node in root.iter(text_tag)
                if node.attrib.get("data-role") == "stacked-component-label"
            }
            with self.subTest(slug=slug):
                self.assertEqual(set(components), set(labels))
                for label, color in components.items():
                    self.assertEqual(self.charts.label_color(color), labels[label], label)

    def test_large_axis_ticks_use_compact_chinese_units(self) -> None:
        text_tag = "{http://www.w3.org/2000/svg}text"
        for slug in {"power-compression", "mmo-growth", "level-stat-squish"}:
            spec = next(spec for spec in self.charts.chapter2_chart_specs() if spec.slug == slug)
            root = self._root(self.charts.render_chapter2_chart(spec))
            ticks = [
                node.text or ""
                for node in root.iter(text_tag)
                if node.attrib.get("data-role") in {"x-axis-tick", "y-axis-tick"}
            ]
            with self.subTest(slug=slug):
                self.assertTrue(any(tick.endswith("万") for tick in ticks), ticks)
                self.assertFalse(any("e+" in tick.lower() for tick in ticks), ticks)
                self.assertFalse(any(len("".join(character for character in tick if character.isdigit())) >= 7 for tick in ticks), ticks)
        self.assertEqual("100万", self.charts._panel_tick(1_000_000))
        self.assertEqual("1675万", self.charts._panel_tick(16_753_595.8))

    def test_enhancement_cost_colors_group_equal_cost_tiers(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "enhancement-investment"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        bar_groups = [
            node
            for node in root.iter("{http://www.w3.org/2000/svg}g")
            if node.attrib.get("data-role") == "bar-mark"
        ]
        fills = [
            next(node.iter("{http://www.w3.org/2000/svg}rect")).attrib["fill"]
            for node in bar_groups
        ]
        self.assertEqual(10, len(fills))
        self.assertEqual(1, len(set(fills[0:4])))
        self.assertEqual(1, len(set(fills[4:9])))
        self.assertEqual(1, len(set(fills[9:10])))
        self.assertEqual(3, len({fills[0], fills[4], fills[9]}))

    def test_cost_labels_never_cover_a_neighboring_value(self) -> None:
        spec = next(spec for spec in self.charts.chapter2_chart_specs() if spec.slug == "enhancement-investment")
        root = self._root(self.charts.render_chapter2_chart(spec))
        backgrounds = [
            node.find("{http://www.w3.org/2000/svg}rect")
            for node in root.iter() if node.attrib.get("data-role") == "bar-value-label"
        ]
        self.assertEqual(len(backgrounds), 10)
        for previous, current in zip(backgrounds, backgrounds[1:]):
            end = float(previous.attrib["x"]) + float(previous.attrib["width"])
            self.assertLessEqual(end, float(current.attrib["x"]) + 0.01)

    def test_decimal_ticks_and_numeric_tokens_remain_readable(self) -> None:
        choice = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "choice-rate-suppression"
        )
        choice_text = list(self._root(self.charts.render_chapter2_chart(choice)).itertext())
        self.assertIn("0.53", choice_text)
        self.assertIn("1.05", choice_text)
        self.assertTrue(any("0.5" in value for value in choice_text))
        self.assertFalse(any(value.endswith("0.") for value in choice_text))

        piecewise = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "piecewise-experience"
        )
        piecewise_text = list(self._root(self.charts.render_chapter2_chart(piecewise)).itertext())
        self.assertTrue(any("21150" in value for value in piecewise_text))

    def test_comparison_panels_disclose_parameters_and_use_one_normalized_scale(self) -> None:
        expected_tokens = {
            "experience-models": {
                "公式1：100+100(n−1)",
                "公式2：100+20n²",
                "公式3：100+0.5n³",
                "公式4：100×1.08^(n−1)",
            },
            "attribute-growth": {
                "公式6：100+20(n−1)",
                "公式9：100(1+0.01n^1.8)",
                "公式10：100+200ln(1+0.1n)",
                "公式11：100+100√n",
            },
        }
        namespace = "{http://www.w3.org/2000/svg}text"
        for slug, tokens in expected_tokens.items():
            spec = next(spec for spec in self.charts.chapter2_chart_specs() if spec.slug == slug)
            root = self._root(self.charts.render_chapter2_chart(spec))
            text = set(root.itertext())
            with self.subTest(slug=slug):
                self.assertTrue(tokens.issubset(text))
                y_ticks = [
                    node.text
                    for node in root.iter(namespace)
                    if node.attrib.get("data-role") == "y-axis-tick"
                ]
                self.assertEqual(12, len(y_ticks))
                self.assertEqual({"0", "50", "100"}, set(y_ticks))
                self.assertIn("归一", spec.caption)
                self.assertIn("不比较绝对", spec.reading)

    def test_level_gap_lines_stay_inside_their_plot(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "level-gap-control"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        plot_top = self.charts.PLOT_Y + 18 + 32
        plot_bottom = self.charts.PLOT_Y + 18 + (self.charts.PLOT_H - 36) - 34
        polylines = list(root.iter("{http://www.w3.org/2000/svg}polyline"))
        self.assertEqual(2, len(polylines))
        for polyline in polylines:
            y_values = [float(point.split(",")[1]) for point in polyline.attrib["points"].split()]
            self.assertGreaterEqual(min(y_values), plot_top)
            self.assertLessEqual(max(y_values), plot_bottom)

    def test_combat_correction_shows_dimensionless_coefficients_and_result(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "combat-match-score"
        )
        text = " ".join(self._root(self.charts.render_chapter2_chart(spec)).itertext())
        self.assertIn("100×0.9×1.2×0.8=86.4", text)
        self.assertIn("结果", text)
        self.assertNotIn("实战系数（基准均为1）", text)

    def test_each_heatmap_uses_its_formula_color_and_names_both_axes(self) -> None:
        spec = next(
            spec for spec in self.charts.chapter2_chart_specs()
            if spec.slug == "synergy-effect-power"
        )
        root = self._root(self.charts.render_chapter2_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}g"
        panels = [
            node
            for node in root.iter(namespace)
            if node.attrib.get("data-section") == "heatmap-panel"
        ]
        self.assertEqual(["16", "17"], [panel.attrib.get("data-formula-number") for panel in panels])
        self.assertEqual(
            [self.charts.BLUE, self.charts.TEAL],
            [panel.attrib.get("data-series-color") for panel in panels],
        )
        for panel in panels:
            fills = {
                node.attrib.get("fill")
                for node in panel.iter("{http://www.w3.org/2000/svg}rect")
            }
            self.assertIn(panel.attrib["data-series-color"], fills)
        text = set(root.itertext())
        self.assertTrue({"攻击ATK", "暴击率", "触发概率", "每分钟频率"}.issubset(text))

    def test_generation_is_deterministic_and_matches_both_checked_in_trees(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            first = root / "first"
            second = root / "second"
            self.charts.generate_all(first)
            self.charts.generate_all(second)
            expected_names = sorted([f"{spec.slug}.svg" for spec in self.charts.chapter2_chart_specs()])

            self.assertEqual(expected_names, sorted(path.name for path in first.glob("*.svg")))
            self.assertEqual(expected_names, sorted(path.name for path in second.glob("*.svg")))
            for name in expected_names:
                self.assertEqual((first / name).read_bytes(), (second / name).read_bytes(), name)
            for checked_in in (
                REPO_ROOT / "assets/formula-charts/chapter2",
                REPO_ROOT / "html/assets/formula-charts/chapter2",
            ):
                self.assertTrue(checked_in.is_dir(), checked_in)
                self.assertEqual(
                    sorted(path.name for path in first.iterdir()),
                    sorted(path.name for path in checked_in.iterdir()),
                )
                for generated in first.iterdir():
                    self.assertEqual(
                        generated.read_bytes(),
                        (checked_in / generated.name).read_bytes(),
                        f"stale asset: {checked_in / generated.name}",
                    )


class Chapter2DocumentInjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_chapter2_module()
        self.markdown = (REPO_ROOT / "chapter2.md").read_text(encoding="utf-8")
        self.html = (REPO_ROOT / "html/chapter2.html").read_text(encoding="utf-8")

    def test_formula_signature_drift_fails_before_injection(self) -> None:
        drifted = self.markdown.replace("E_{base} + k", "E_{base} + q", 1)
        with self.assertRaisesRegex(ValueError, "formula 1"):
            self.charts.inject_formula_figures(drifted, html_mode=False)

    def test_markdown_and_html_injection_are_complete_and_idempotent(self) -> None:
        for source, html_mode in ((self.markdown, False), (self.html, True)):
            with self.subTest(html_mode=html_mode):
                once = self.charts.inject_formula_figures(source, html_mode=html_mode)
                twice = self.charts.inject_formula_figures(once, html_mode=html_mode)
                self.assertEqual(once, twice)
                self.assertEqual(23, once.count("<!-- formula-chart:"))
                for spec in self.charts.chapter2_chart_specs():
                    if spec.slug.startswith("exercise-"):
                        self.assertNotIn(f"<!-- formula-chart:{spec.slug} -->", once)
                        self.assertNotIn(f"assets/formula-charts/chapter2/{spec.slug}.svg", once)
                        continue
                    self.assertEqual(1, once.count(f"<!-- formula-chart:{spec.slug} -->"))
                    self.assertEqual(
                        2,
                        once.count(f"assets/formula-charts/chapter2/{spec.slug}.svg"),
                    )
                    self.assertIn(
                        f'data-formulas="{",".join(str(number) for number in spec.formula_numbers)}"',
                        once,
                    )

    def test_multi_formula_paragraph_and_list_hosts_close_before_their_figures(self) -> None:
        injected = self.charts.inject_formula_figures(self.html, html_mode=True)

        quadratic = injected.index(r"E_n = a \cdot n^2")
        cubic = injected.index(r"E_n = a \cdot n^3")
        paragraph_end = injected.index("</p>", cubic)
        chart = injected.index("<!-- formula-chart:experience-models -->")
        self.assertLess(quadratic, cubic)
        self.assertLess(paragraph_end, chart)

        pokemon_formula = injected.index(r"\text{属性差异} =")
        list_end = injected.index("</ul>", pokemon_formula)
        pokemon_chart = injected.index("<!-- formula-chart:pokemon-stats -->")
        self.assertLess(list_end, pokemon_chart)

    def test_inline_formula_chart_uses_14a_anchor_and_stays_after_its_list(self) -> None:
        injected_markdown = self.charts.inject_formula_figures(self.markdown, html_mode=False)
        anchor = injected_markdown.index(self.charts.EXTRA_FORMULA_ANCHORS["14A"])
        next_section = injected_markdown.index("\n## 2.4", anchor)
        chart = injected_markdown.index("<!-- formula-chart:enhancement-investment -->")
        self.assertLess(anchor, chart)
        self.assertLess(chart, next_section)

        injected_html = self.charts.inject_formula_figures(self.html, html_mode=True)
        anchor = injected_html.index(r"\text{实际值} = \min")
        list_end = injected_html.index("</ul>", anchor)
        chart = injected_html.index("<!-- formula-chart:enhancement-investment -->")
        self.assertLess(list_end, chart)

    def test_legacy_answer_figures_are_removed_without_dropping_exercise_formulas(self) -> None:
        specs = {spec.slug: spec for spec in self.charts.chapter2_chart_specs()}
        for source, html_mode in ((self.markdown, False), (self.html, True)):
            with self.subTest(html_mode=html_mode):
                clean = self.charts.remove_answer_figures(source)
                stale = clean
                for number, slug in [(3, "weighted-power"), (5, "log-growth"),
                                     (6, "route-balance"), (7, "rebirth")]:
                    answer = stale.index("<summary>参考答案</summary>", stale.index(f"题目{number}："))
                    pos = stale.index("</details>", answer)
                    old_chart = self.charts.formula_figure_markup(specs[f"exercise-{slug}"])
                    stale = stale[:pos] + old_chart + "\n" + stale[pos:]
                self.assertEqual(clean, self.charts.remove_answer_figures(stale))
                injected = self.charts.inject_formula_figures(stale, html_mode=html_mode)
                self.assertNotIn("<!-- formula-chart:exercise-", injected)
                self.assertEqual(8, injected.count("<summary>参考答案</summary>"))
                self.assertEqual(49, len(self.charts._chapter_formula_matches(injected, html_mode=html_mode)))
                self.assertEqual(injected, self.charts.inject_formula_figures(injected, html_mode=html_mode))

    def test_reinjection_replaces_stale_figure_markup(self) -> None:
        injected = self.charts.inject_formula_figures(self.markdown, html_mode=False)
        canonical_caption = "各模型1→50级归一为0–100%；面板内写出完整教学参数，只比较形状。"
        stale = injected.replace(canonical_caption, "过期文案", 1)
        refreshed = self.charts.inject_formula_figures(stale, html_mode=False)
        self.assertNotIn("过期文案", refreshed)
        self.assertIn(canonical_caption, refreshed)

    def test_cli_injects_copies_updates_cache_and_creates_linked_assets(self) -> None:
        script = REPO_ROOT / "tools/generate_chapter2_formula_charts.py"
        with tempfile.TemporaryDirectory() as temporary_dir:
            temporary_root = Path(temporary_dir)
            markdown = temporary_root / "chapter2.md"
            html_document = temporary_root / "chapter2.html"
            conversion_cache = temporary_root / "conversion_cache.json"
            output_dir = temporary_root / "charts"
            markdown.write_text(self.markdown, encoding="utf-8")
            html_document.write_text(
                self.html.replace("<article>", '<article class="chapter">', 1),
                encoding="utf-8",
            )
            shutil.copyfile(REPO_ROOT / "cache/conversion_cache.json", conversion_cache)

            result = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--output",
                    str(output_dir),
                    "--markdown",
                    str(markdown),
                    "--html",
                    str(html_document),
                    "--cache",
                    str(conversion_cache),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Generated 27 SVG charts", result.stdout)
            self.assertIn("Injected 23 chart figures", result.stdout)
            self.assertEqual(23, markdown.read_text(encoding="utf-8").count("<!-- formula-chart:"))
            self.assertEqual(23, html_document.read_text(encoding="utf-8").count("<!-- formula-chart:"))
            linked = temporary_root / "assets/formula-charts/chapter2/experience-models.svg"
            self.assertTrue(linked.is_file())

            cache_entry = json.loads(conversion_cache.read_text(encoding="utf-8"))["chapter2.md"]
            self.assertEqual(hashlib.md5(markdown.read_bytes()).hexdigest(), cache_entry["hash"])
            self.assertEqual(23, cache_entry["content"].count("<!-- formula-chart:"))


if __name__ == "__main__":
    unittest.main()
