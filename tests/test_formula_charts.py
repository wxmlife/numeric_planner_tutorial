from __future__ import annotations

import unittest
import tempfile
import subprocess
import sys
import re
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_charts_module():
    try:
        from tools import generate_formula_charts
    except ModuleNotFoundError as exc:
        raise AssertionError("formula chart generator is not implemented") from exc
    return generate_formula_charts


def required_function(module, name: str):
    function = getattr(module, name, None)
    if function is None:
        raise AssertionError(f"required chart calculation is missing: {name}")
    return function


class FormulaChartSpecificationTests(unittest.TestCase):
    def test_all_eight_exercises_have_standalone_charts_without_repeating_formula_35(self):
        charts = load_charts_module()
        all_specs = required_function(charts, "all_chart_specs")()
        answers = required_function(charts, "exercise_chart_specs")()
        self.assertEqual(29, len(all_specs))
        self.assertEqual(8, len(answers))
        self.assertEqual(29, len({s.slug for s in all_specs}))
        self.assertEqual(list(range(1, 36)), sorted(n for s in all_specs for n in s.formula_numbers))

    def test_answer_models_are_calibrated_and_armor_is_smooth(self):
        charts = load_charts_module()
        reduction = charts.exercise_damage_reduction
        self.assertAlmostEqual(-.4, reduction(-100))
        self.assertAlmostEqual(.25, reduction(50))
        self.assertAlmostEqual(10 / 13, reduction(500))
        epsilon = 1e-5
        self.assertAlmostEqual(reduction(epsilon) / epsilon, reduction(-epsilon) / -epsilon, places=9)
        rate = required_function(charts, "exercise_prd_rate")
        self.assertAlmostEqual(.3, rate(.11893510077296912), places=12)
        self.assertAlmostEqual(.2999522936361867, rate(.1189), places=8)

    def test_every_chart_has_readable_text_and_an_inspectable_point(self):
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}"
        for spec in required_function(charts, "all_chart_specs")():
            root = ET.fromstring(charts.render_chart(spec))
            self.assertTrue(any(node.get('data-role') == 'annotation-trigger' for node in root.iter()), spec.slug)
            for node in root.iter(namespace + 'text'):
                self.assertGreaterEqual(float(node.get('font-size', 11)), 11, (spec.slug, node.text))

    def test_chapter1_formulas_are_each_covered_once(self) -> None:
        charts = load_charts_module()
        markdown = (REPO_ROOT / "chapter1.md").read_text(encoding="utf-8")

        formulas = charts.extract_formula_blocks(markdown)
        specs = charts.chart_specs()
        covered = [number for spec in specs for number in spec.formula_numbers]

        self.assertEqual(35, len(formulas))
        self.assertEqual(list(range(1, 36)), sorted(covered))
        self.assertEqual(len(covered), len(set(covered)))
        self.assertGreaterEqual(len(specs), 18)
        self.assertLessEqual(len(specs), 22)
        expected_mapping = {
            "damage-models": (1, 2, 3, 4),
            "negative-armor": (5,),
            "level-scaled-armor": (6,),
            "damage-randomness": (7,),
            "diminishing-returns": (8, 9, 10),
            "growth-curves": (11, 12, 13),
            "weighted-combat-power": (14,),
            "nonlinear-combat-power": (15, 16),
            "critical-expectation": (17, 18),
            "hit-evasion": (19, 20),
            "cooldown-budget": (21,),
            "cooldown-reduction": (22, 23, 24),
            "mana-regeneration": (25,),
            "energy-regeneration": (26,),
            "rage-generation": (27,),
            "skill-scaling": (28,),
            "combo-damage": (29,),
            "combo-score": (30,),
            "frame-advantage": (31,),
            "attack-speed-dps": (32,),
            "rotation-and-stat-dps": (33, 34),
            "exercise-armor-curve": (35,),
        }
        self.assertEqual(expected_mapping, {spec.slug: spec.formula_numbers for spec in specs})

        expected_signatures = [
            r"f(\text{ATK}, \text{DEF})",
            r"\text{ATK} - \text{DEF}",
            r"\max(\text{ATK}",
            r"\frac{100}{100 + \text{DEF}}",
            r"\text{DamageMultiplier}",
            r"\text{AttackerLevel}",
            r"\text{Random}(0.9, 1.1)",
            r"\ln(1 + b",
            r"b + \text{Stat}",
            r"\sqrt{\text{Stat}}",
            r"\text{Growth} \times \text{Level}",
            r"b \times \text{Level}^2",
            r"\text{GrowthRate}",
            r"w_4 \times \text{SPD}",
            r"\sqrt{\text{ATK} \times \text{HP}}",
            r"\text{CritScore} =",
            r"\text{CritMultiplier}",
            r"= 1.5 \times \text{BaseDamage}",
            r"\text{Accuracy} - \text{Evasion}",
            r"\text{Accuracy} \times (1 - \text{Evasion})",
            r"\text{BudgetPerSecond}",
            r"\text{BaseCD} \times \max(0, 1 - \sum_i \text{CDR}_i)",
            r"\text{CDR}_1) \times (1 - \text{CDR}_2",
            r"\max(0.4, 1 - \text{TotalCDR})",
            r"\text{ManaRegen}",
            r"\text{EnergyRegen}",
            r"\text{RageGain}",
            r"\text{SkillDamage}",
            r"\text{ComboDamage}",
            r"\sum_{i=1}^{n}",
            r"\text{OpponentBlockstun}",
            r"\text{WeaponDamage}",
            r"\text{RotationDPS}",
            r"\text{StatValue}_i",
            r"K - \text{Armor}",
        ]
        self.assertEqual(len(formulas), len(expected_signatures))
        for index, (formula, signature) in enumerate(zip(formulas, expected_signatures), 1):
            self.assertIn(signature, formula, f"formula {index} no longer matches its chart mapping")

        for spec in specs:
            self.assertTrue(spec.slug)
            self.assertTrue(spec.title)
            self.assertTrue(spec.alt)
            self.assertTrue(spec.caption)
            self.assertTrue(spec.insight)

    def test_every_chart_defines_a_standalone_formula_guide_and_reading_instruction(self) -> None:
        charts = load_charts_module()
        for spec in charts.chart_specs():
            guides = getattr(spec, "formula_guides", None)
            reading = getattr(spec, "reading", None)
            self.assertIsNotNone(guides, f"{spec.slug} has no visible formula guide")
            self.assertIsNotNone(reading, f"{spec.slug} has no child-friendly reading instruction")
            self.assertEqual(
                list(spec.formula_numbers),
                [guide.number for guide in guides],
                f"{spec.slug} does not explain every covered formula in order",
            )
            self.assertTrue(reading.strip())
            for guide in guides:
                self.assertTrue(guide.expression.strip())
                self.assertTrue(guide.meaning.strip())


class FormulaCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.charts = load_charts_module()

    def test_damage_models_preserve_their_distinct_high_defense_behavior(self) -> None:
        calculate = required_function(self.charts, "damage_models")
        values = calculate(atk=100, defense=100, min_damage=10)

        self.assertEqual(0, values["subtractive"])
        self.assertEqual(10, values["protected"])
        self.assertEqual(50, values["multiplicative"])

    def test_piecewise_armor_multiplier_is_continuous_at_zero(self) -> None:
        calculate = required_function(self.charts, "armor_damage_multiplier")
        self.assertEqual(1.5, calculate(-100))
        self.assertEqual(1.0, calculate(0))
        self.assertEqual(0.5, calculate(100))

    def test_level_scaled_armor_reaches_half_reduction_at_scale_point(self) -> None:
        calculate = required_function(self.charts, "level_scaled_damage_reduction")
        self.assertEqual(
            0.5,
            calculate(
                armor=9_000,
                scale_constant=450,
                attacker_level=20,
            ),
        )

    def test_critical_expectation_and_hit_models_match_hand_checked_examples(self) -> None:
        critical = required_function(self.charts, "expected_damage_multiplier")
        critical_score = required_function(self.charts, "critical_power_score")
        hit_models = required_function(self.charts, "hit_chance_models")
        self.assertEqual(1.5, critical(0.5, 2.0))
        self.assertAlmostEqual(0.6, critical_score(0.3, 2.0))
        hit = hit_models(accuracy=0.9, evasion=0.2)
        self.assertAlmostEqual(0.70, hit["subtractive"])
        self.assertAlmostEqual(0.72, hit["multiplicative"])

    def test_growth_models_match_the_chapter_parameters(self) -> None:
        growth = required_function(self.charts, "growth_models")
        self.assertEqual({"linear": 120, "polynomial": 110.5, "exponential": 105}, growth(1))
        at_100 = growth(100)
        self.assertEqual(2100, at_100["linear"])
        self.assertEqual(6100, at_100["polynomial"])
        self.assertAlmostEqual(13_150.13, at_100["exponential"], places=2)

    def test_cooldown_floor_and_exercise_armor_endpoints_are_explicit(self) -> None:
        cooldown_models = required_function(self.charts, "cooldown_models")
        exercise_reduction = required_function(self.charts, "exercise_damage_reduction")
        cooldown = cooldown_models(base_cd=10, total_cdr=0.8)
        self.assertAlmostEqual(2.0, cooldown["additive"])
        self.assertAlmostEqual(3.6, cooldown["multiplicative"])
        self.assertAlmostEqual(4.0, cooldown["hybrid_floor"])

        self.assertAlmostEqual(-.4, exercise_reduction(-100))
        self.assertAlmostEqual(10 / 13, exercise_reduction(500))

    def test_exercise_curve_samples_the_piecewise_join_at_zero(self) -> None:
        curve_points = required_function(self.charts, "exercise_curve_points")
        self.assertIn((0.0, 0.0), curve_points())


class SvgGenerationTests(unittest.TestCase):
    def test_every_formula_guide_shows_a_name_in_the_requested_title_format(self) -> None:
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}"
        expected_names = {
            1: "伤害总定义",
            2: "减法防御",
            3: "最低伤害保护",
            4: "乘法防御",
            5: "正负护甲倍率",
            6: "等级缩放减伤",
            7: "伤害随机浮动",
            8: "对数收益递减",
            9: "上限型收益递减",
            10: "平方根收益递减",
            11: "每级固定成长",
            12: "二次加速成长",
            13: "指数复利成长",
            14: "属性加权战力",
            15: "属性协同战力",
            16: "暴击战力评分",
            17: "平均伤害倍率",
            18: "平均倍率示例",
            19: "差值命中模型",
            20: "乘法命中模型",
            21: "技能冷却预算",
            22: "加法冷却缩减",
            23: "乘法冷却缩减",
            24: "最低冷却保护",
            25: "等级精神回蓝",
            26: "攻速联动回能",
            27: "伤害转化怒气",
            28: "技能伤害缩放",
            29: "连击伤害加成",
            30: "连击积分累加",
            31: "帧优势判定",
            32: "攻击间隔 DPS",
            33: "技能循环 DPS",
            34: "属性加权 DPS",
            35: "正负护甲减伤",
        }

        guides_by_number = {}
        for spec in charts.chart_specs():
            root = ET.fromstring(charts.render_chart(spec))
            guide_groups = {
                int(group.attrib["data-formula-number"]): group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-section") == "formula-guide"
            }
            for guide in spec.formula_guides:
                guides_by_number[guide.number] = guide
                visible_lines = [
                    text_node.text
                    for text_node in guide_groups[guide.number].iter(f"{namespace}text")
                    if text_node.text
                ]
                expected_title = f"公式 {guide.number} · {expected_names[guide.number]} ：{guide.expression}"
                self.assertIn(expected_title, visible_lines, f"{spec.slug} formula {guide.number}")

        self.assertEqual(set(range(1, 36)), set(guides_by_number))
        self.assertEqual(
            expected_names,
            {number: guide.name for number, guide in guides_by_number.items()},
        )

    def test_charts_with_key_point_copy_use_focusable_hover_tooltips(self) -> None:
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}"
        expected_trigger_counts = {
            "damage-models": 5,
            "negative-armor": 3,
            "level-scaled-armor": 2,
            "diminishing-returns": 1,
            "critical-expectation": 1,
            "hit-evasion": 1,
            "cooldown-reduction": 1,
            "energy-regeneration": 1,
            "combo-damage": 1,
            "combo-score": 1,
            "attack-speed-dps": 2,
            "exercise-armor-curve": 3,
            "damage-randomness": 1,
            "growth-curves": 1,
            "weighted-combat-power": 1,
            "nonlinear-combat-power": 1,
            "cooldown-budget": 1,
            "mana-regeneration": 1,
            "rage-generation": 1,
            "skill-scaling": 1,
            "frame-advantage": 1,
            "rotation-and-stat-dps": 1,
        }

        for spec in charts.chart_specs():
            root = ET.fromstring(charts.render_chart(spec))
            triggers = [
                group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-role") == "annotation-trigger"
            ]
            tooltips = [
                group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-role") == "annotation-tooltip"
            ]
            hit_targets = [
                circle
                for circle in root.iter(f"{namespace}circle")
                if circle.attrib.get("data-role") == "annotation-hit"
            ]

            if spec.slug in expected_trigger_counts:
                expected_count = expected_trigger_counts[spec.slug]
                self.assertEqual("true", root.attrib.get("data-interactive-tooltips"), spec.slug)
                self.assertEqual(expected_count, len(triggers), spec.slug)
                self.assertEqual(expected_count, len(tooltips), spec.slug)
                self.assertEqual(expected_count, len(hit_targets), spec.slug)
                self.assertTrue(all(group.attrib.get("tabindex") == "0" for group in triggers), spec.slug)
                self.assertTrue(all(group.attrib.get("role") == "button" for group in triggers), spec.slug)
                self.assertTrue(all(group.attrib.get("aria-label") for group in triggers), spec.slug)
                self.assertTrue(all(float(circle.attrib["r"]) >= 20 for circle in hit_targets), spec.slug)
                self.assertIn("[data-role=\"annotation-trigger\"]:hover", charts.render_chart(spec))
                description = root.find(f"{namespace}desc")
                self.assertIsNotNone(description)
                for trigger in triggers:
                    self.assertIn(trigger.attrib["aria-label"], description.text)
            else:
                self.assertIsNone(root.attrib.get("data-interactive-tooltips"), spec.slug)
                self.assertEqual([], triggers, spec.slug)
                self.assertEqual([], tooltips, spec.slug)
                self.assertEqual([], hit_targets, spec.slug)

    def test_all_charts_are_deterministic_accessible_non_placeholder_svgs(self) -> None:
        charts = load_charts_module()
        generate_all = required_function(charts, "generate_all")
        expected_names = {f"{spec.slug}.svg" for spec in charts.all_chart_specs()}

        with tempfile.TemporaryDirectory() as first_dir, tempfile.TemporaryDirectory() as second_dir:
            first_paths = generate_all(Path(first_dir))
            second_paths = generate_all(Path(second_dir))

            self.assertEqual(expected_names, {path.name for path in first_paths})
            self.assertEqual(expected_names, {path.name for path in second_paths})

            for first_path in first_paths:
                second_path = Path(second_dir) / first_path.name
                first_svg = first_path.read_text(encoding="utf-8")
                second_svg = second_path.read_text(encoding="utf-8")
                self.assertEqual(first_svg, second_svg)
                self.assertGreater(len(first_svg), 2_000)
                self.assertNotIn("nan", first_svg.lower())
                self.assertNotIn("inf", first_svg.lower())

                root = ET.fromstring(first_svg)
                self.assertEqual("{http://www.w3.org/2000/svg}svg", root.tag)
                self.assertEqual("0 0 960 680", root.attrib.get("viewBox"))
                self.assertEqual("img", root.attrib.get("role"))

                title = root.find("{http://www.w3.org/2000/svg}title")
                description = root.find("{http://www.w3.org/2000/svg}desc")
                self.assertIsNotNone(title)
                self.assertIsNotNone(description)
                self.assertTrue(title.text)
                self.assertTrue(description.text)

                graphical_elements = [
                    element
                    for element in root.iter()
                    if element.tag.rsplit("}", 1)[-1]
                    in {"path", "polyline", "polygon", "rect", "circle", "line"}
                ]
                self.assertGreaterEqual(len(graphical_elements), 8)

    def test_every_svg_contains_visible_formula_how_to_read_and_takeaway_sections(self) -> None:
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}"
        for spec in charts.chart_specs():
            root = ET.fromstring(charts.render_chart(spec))
            guides = [
                group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-section") == "formula-guide"
            ]
            how_to = [
                group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-section") == "how-to-read"
            ]
            takeaway = [
                group
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-section") == "takeaway"
            ]

            self.assertEqual(
                list(spec.formula_numbers),
                [int(group.attrib["data-formula-number"]) for group in guides],
                spec.slug,
            )
            self.assertEqual(1, len(how_to), spec.slug)
            self.assertEqual(1, len(takeaway), spec.slug)
            visible_text = "".join(root.itertext())
            self.assertIn("先认公式", visible_text, spec.slug)
            self.assertIn("怎么看", visible_text, spec.slug)
            self.assertIn("一句话结论", visible_text, spec.slug)

            description = root.find(f"{namespace}desc")
            self.assertIsNotNone(description)
            self.assertIn(spec.reading, description.text)
            for guide in spec.formula_guides:
                self.assertIn(guide.expression, description.text)

    def test_accessible_descriptions_name_every_formula_before_its_expression(self) -> None:
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}"

        for spec in charts.chart_specs():
            root = ET.fromstring(charts.render_chart(spec))
            description = root.find(f"{namespace}desc")
            self.assertIsNotNone(description)
            for guide in spec.formula_guides:
                self.assertIn(
                    f"公式{guide.number}·{guide.name}：{guide.expression}",
                    description.text,
                    f"{spec.slug} formula {guide.number}",
                )

    def test_interaction_hint_is_in_formula_header_and_not_the_plot(self) -> None:
        charts = load_charts_module()
        namespace = "{http://www.w3.org/2000/svg}text"
        for spec in charts.chart_specs():
            if spec.slug not in charts.INTERACTIVE_TOOLTIP_SLUGS:
                continue
            root = ET.fromstring(charts.render_chart(spec))
            guide_title = next(
                node for node in root.iter(namespace)
                if node.text == "先认公式：公式号和图形一一对应"
            )
            hint = next(
                node for node in root.iter(namespace)
                if node.attrib.get("data-role") == "interaction-hint"
            )
            with self.subTest(slug=spec.slug):
                self.assertEqual(guide_title.attrib["y"], hint.attrib["y"])
                self.assertLess(float(hint.attrib["y"]), charts.PLOT_Y)

    def test_shared_axis_endpoint_ticks_stay_inside_the_plot(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "exercise-armor-curve")
        root = ET.fromstring(charts.render_chart(spec))
        ticks = [
            node for node in root.iter("{http://www.w3.org/2000/svg}text")
            if node.attrib.get("data-role") == "x-axis-tick" and (node.text or "").strip()
        ]

        self.assertEqual("start", ticks[0].attrib.get("text-anchor"))
        self.assertEqual("end", ticks[-1].attrib.get("text-anchor"))

    def test_damage_model_chart_maps_formula_numbers_to_lines_without_guessing(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "damage-models")
        root = ET.fromstring(charts.render_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}"
        guide_groups = {
            int(group.attrib["data-formula-number"]): group
            for group in root.iter(f"{namespace}g")
            if group.attrib.get("data-section") == "formula-guide"
        }

        self.assertEqual({1, 2, 3, 4}, set(guide_groups))
        self.assertEqual("none", guide_groups[1].attrib.get("data-series"))
        self.assertIn("不单独画线", "".join(guide_groups[1].itertext()))
        self.assertEqual(
            {2, 3, 4},
            {
                int(group.attrib["data-formula-number"])
                for group in root.iter(f"{namespace}g")
                if group.attrib.get("data-role") == "direct-series-label"
            },
        )
        for number in (2, 3, 4):
            self.assertEqual("line", guide_groups[number].attrib.get("data-series"))
        self.assertIn("DEF ≤ 90", "".join(root.itertext()))

    def test_multiseries_lines_do_not_rely_on_color_alone(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "damage-models")
        root = ET.fromstring(charts.render_chart(spec))
        polylines = list(root.iter("{http://www.w3.org/2000/svg}polyline"))
        line_patterns = {polyline.attrib.get("stroke-dasharray", "solid") for polyline in polylines}

        self.assertGreaterEqual(len(line_patterns), 3)
        description = root.find("{http://www.w3.org/2000/svg}desc")
        self.assertIsNotNone(description)
        self.assertIn(spec.insight, description.text)

    def test_cooldown_budget_uses_a_seconds_scale_that_matches_the_chapter(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "cooldown-budget")
        svg = charts.render_chart(spec)

        self.assertIn("120 秒", svg)
        self.assertNotIn("10^4", svg)

    def test_cooldown_budget_prints_all_72_cell_values_instead_of_color_only(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "cooldown-budget")
        root = ET.fromstring(charts.render_chart(spec))
        namespace = "{http://www.w3.org/2000/svg}"
        cells = [
            group
            for group in root.iter(f"{namespace}g")
            if group.attrib.get("data-role") == "heatmap-cell"
        ]

        self.assertEqual(72, len(cells))
        self.assertTrue(all("秒" in "".join(cell.itertext()) for cell in cells))
        self.assertIn("对数色阶", "".join(root.itertext()))

    def test_rotation_chart_preserves_decimal_weight_contributions(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "rotation-and-stat-dps")
        self.assertIn(">43.5<", charts.render_chart(spec))

    def test_right_edge_annotations_stay_inside_the_canvas(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "exercise-armor-curve")
        root = ET.fromstring(charts.render_chart(spec))
        annotation_boxes = [
            element
            for element in root.iter("{http://www.w3.org/2000/svg}rect")
            if element.attrib.get("stroke") == charts.CORAL
        ]

        self.assertGreaterEqual(len(annotation_boxes), 2)
        for box in annotation_boxes:
            right_edge = float(box.attrib["x"]) + float(box.attrib["width"])
            self.assertLessEqual(right_edge, 940)

    def test_x_axis_titles_have_a_separate_baseline_from_last_tick(self) -> None:
        charts = load_charts_module()
        checks = [
            ("exercise-armor-curve", "500", "护甲（点）"),
            ("cooldown-budget", "12", "相对技能强度（无量纲）"),
        ]
        namespace = "{http://www.w3.org/2000/svg}text"

        for slug, tick_value, axis_title in checks:
            spec = next(spec for spec in charts.chart_specs() if spec.slug == slug)
            root = ET.fromstring(charts.render_chart(spec))
            text_nodes = list(root.iter(namespace))
            tick = next(node for node in text_nodes if node.text == tick_value)
            title = next(node for node in text_nodes if node.text == axis_title)

            self.assertGreaterEqual(float(title.attrib["y"]) - float(tick.attrib["y"]), 10)

    def test_large_value_labels_use_readable_precision(self) -> None:
        charts = load_charts_module()
        spec = next(spec for spec in charts.chart_specs() if spec.slug == "nonlinear-combat-power")
        svg = charts.render_chart(spec)

        self.assertIn("2.24k", svg)
        self.assertNotIn("2.23607k", svg)

    def test_text_color_tokens_meet_wcag_aa_contrast(self) -> None:
        charts = load_charts_module()
        contrast = required_function(charts, "contrast_ratio")
        label_color = required_function(charts, "label_color")
        best_text_color = required_function(charts, "best_text_color")

        for color in charts.COLORS:
            self.assertGreaterEqual(contrast(label_color(color), charts.PANEL), 4.5, color)
            self.assertGreaterEqual(contrast(best_text_color(color), color), 4.5, color)
        self.assertGreaterEqual(contrast(charts.BLUE_TEXT, charts.BACKGROUND), 4.5)
        self.assertGreaterEqual(contrast(charts.TEAL_TEXT, charts.BACKGROUND), 4.5)

    def test_checked_in_asset_trees_match_fresh_generator_output(self) -> None:
        charts = load_charts_module()
        with tempfile.TemporaryDirectory() as temporary_dir:
            generated_dir = Path(temporary_dir)
            charts.generate_all(generated_dir)
            for checked_in_dir in (
                REPO_ROOT / "assets/formula-charts/chapter1",
                REPO_ROOT / "html/assets/formula-charts/chapter1",
            ):
                self.assertEqual(
                    sorted(path.name for path in generated_dir.iterdir()),
                    sorted(path.name for path in checked_in_dir.iterdir() if path.suffix == ".svg" or path.name == ".formula-chart-manifest.json"),
                )
                for generated in generated_dir.iterdir():
                    self.assertEqual(
                        generated.read_bytes(),
                        (checked_in_dir / generated.name).read_bytes(),
                        f"stale asset: {checked_in_dir / generated.name}",
                    )

    def test_command_line_generator_writes_requested_output_directory(self) -> None:
        script = REPO_ROOT / "tools" / "generate_formula_charts.py"
        with tempfile.TemporaryDirectory() as output_dir:
            result = subprocess.run(
                [sys.executable, str(script), "--output", output_dir],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("Generated 29 SVG charts", result.stdout)
            self.assertEqual(29, len(list(Path(output_dir).glob("*.svg"))))

    def test_generator_only_removes_stale_assets_from_its_ownership_manifest(self) -> None:
        charts = load_charts_module()
        with tempfile.TemporaryDirectory() as output_dir:
            output_path = Path(output_dir)
            unrelated = output_path / "brand-logo.svg"
            retired = output_path / "retired-formula-chart.svg"
            unrelated.write_text("unrelated asset", encoding="utf-8")
            retired.write_text("stale generated asset", encoding="utf-8")
            (output_path / ".formula-chart-manifest.json").write_text(
                json.dumps({"generated": [retired.name]}) + "\n",
                encoding="utf-8",
            )

            charts.generate_all(output_path)

            self.assertTrue(unrelated.exists(), "unowned SVGs must never be deleted")
            self.assertFalse(retired.exists())
            manifest = json.loads((output_path / ".formula-chart-manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(
                sorted(f"{spec.slug}.svg" for spec in charts.all_chart_specs()),
                manifest["generated"],
            )

    def test_command_line_generator_can_inject_explicit_document_copies(self) -> None:
        script = REPO_ROOT / "tools" / "generate_formula_charts.py"
        with tempfile.TemporaryDirectory() as temporary_dir:
            temporary_root = Path(temporary_dir)
            markdown = temporary_root / "chapter1.md"
            html_document = temporary_root / "chapter1.html"
            conversion_cache = temporary_root / "conversion_cache.json"
            output_dir = temporary_root / "charts"
            markdown.write_text((REPO_ROOT / "chapter1.md").read_text(encoding="utf-8"), encoding="utf-8")
            html_document.write_text(
                (REPO_ROOT / "html" / "chapter1.html")
                .read_text(encoding="utf-8")
                .replace("<article>", '<article class="chapter">', 1),
                encoding="utf-8",
            )
            shutil.copyfile(REPO_ROOT / "cache" / "conversion_cache.json", conversion_cache)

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
            self.assertIn("Injected 21 chart figures", result.stdout)
            self.assertEqual(21, markdown.read_text(encoding="utf-8").count("<!-- formula-chart:"))
            self.assertEqual(21, html_document.read_text(encoding="utf-8").count("<!-- formula-chart:"))
            linked_asset = temporary_root / "assets/formula-charts/chapter1/damage-models.svg"
            self.assertTrue(linked_asset.is_file(), "injected documents must not contain broken asset links")

            cache_entry = json.loads(conversion_cache.read_text(encoding="utf-8"))["chapter1.md"]
            expected_hash = hashlib.md5(markdown.read_bytes()).hexdigest()
            self.assertEqual(expected_hash, cache_entry["hash"])
            self.assertEqual(21, cache_entry["content"].count("<!-- formula-chart:"))


class DocumentInjectionTests(unittest.TestCase):
    def test_figures_with_key_point_copy_use_keyboard_enterable_svg_frames(self) -> None:
        charts = load_charts_module()
        interactive = charts.INTERACTIVE_TOOLTIP_SLUGS

        for spec in charts.chart_specs():
            markup = charts.formula_figure_markup(spec)
            if spec.slug in interactive:
                self.assertIn('class="formula-chart formula-chart--interactive"', markup, spec.slug)
                self.assertIn('<iframe class="formula-chart__frame"', markup, spec.slug)
                self.assertIn('title="交互图表：', markup, spec.slug)
                self.assertIn('class="formula-chart__viewport"', markup, spec.slug)
                self.assertIn('class="formula-chart__open"', markup, spec.slug)
                self.assertNotIn('class="formula-chart__link"', markup, spec.slug)
                self.assertNotIn('<img ', markup, spec.slug)
                self.assertNotIn('<object ', markup, spec.slug)
            else:
                self.assertIn('class="formula-chart__link"', markup, spec.slug)
                self.assertIn('<img ', markup, spec.slug)
                self.assertNotIn('<object ', markup, spec.slug)
                self.assertNotIn('<iframe ', markup, spec.slug)

    def test_chapter_explanations_match_the_corrected_chart_math(self) -> None:
        markdown = (REPO_ROOT / "chapter1.md").read_text(encoding="utf-8")
        self.assertIn(r"\text{BaseCD} \times \max(0, 1 - \sum_i \text{CDR}_i)", markdown)
        self.assertIn("L1    120", markdown)
        self.assertIn("L100  2100    6100", markdown)
        self.assertIn("K=150", markdown)
        self.assertNotIn("Armor = -100: -100%", markdown)
        self.assertNotIn("该公式满足所有要求，在0点连续且可导", markdown)

    def test_resource_charts_precede_the_next_resource_heading_in_html(self) -> None:
        document = (REPO_ROOT / "html/chapter1.html").read_text(encoding="utf-8")
        checks = [
            ("formula-chart:mana-regeneration", "<strong>能量（Energy）系统：</strong>"),
            ("formula-chart:energy-regeneration", "<strong>怒气（Rage）系统：</strong>"),
            ("formula-chart:rage-generation", "<strong>连击点（Combo Points）系统：</strong>"),
        ]
        for chart_marker, next_heading in checks:
            self.assertLess(document.index(chart_marker), document.index(next_heading))

    def test_reinjection_removes_legacy_answer_figures_and_preserves_formula_35(self) -> None:
        charts = load_charts_module()
        formulas = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
        for filename, html_mode in (("chapter1.md", False), ("html/chapter1.html", True)):
            with self.subTest(filename=filename):
                source = (REPO_ROOT / filename).read_text(encoding="utf-8")
                stale = source
                for number, spec in enumerate(charts.exercise_chart_specs(), 1):
                    answer = stale.index("<summary>参考答案</summary>", stale.index(f"题目{number}："))
                    end = stale.index("</details>", answer)
                    stale = stale[:end] + "\n" + charts.formula_figure_markup(spec) + "\n" + stale[end:]
                refreshed = charts.inject_formula_figures(stale, html_mode=html_mode)
                self.assertEqual(0, refreshed.count("<!-- formula-chart:exercise-"))
                self.assertEqual(21, refreshed.count("<!-- formula-chart:"))
                self.assertEqual(0, refreshed.count("formula-charts/chapter1/exercise-"))
                self.assertEqual(8, refreshed.count("<summary>参考答案</summary>"))
                def chapter_formulas(text):
                    if html_mode:
                        start, end = charts.article_inner_bounds(text)
                        text = text[start:end]
                    return formulas.findall(text)
                self.assertEqual(35, len(chapter_formulas(source)))
                self.assertEqual(chapter_formulas(source), chapter_formulas(refreshed))
                self.assertEqual(refreshed, charts.inject_formula_figures(refreshed, html_mode=html_mode))

    def test_markdown_and_html_injection_cover_each_embedded_chart_once_and_are_idempotent(self) -> None:
        charts = load_charts_module()
        inject = required_function(charts, "inject_formula_figures")
        documents = [
            ((REPO_ROOT / "chapter1.md").read_text(encoding="utf-8"), False),
            ((REPO_ROOT / "html" / "chapter1.html").read_text(encoding="utf-8"), True),
        ]

        for source, html_mode in documents:
            try:
                injected = inject(source, html_mode=html_mode)
            except ValueError as exc:
                self.fail(f"valid chapter document was rejected: {exc}")
            self.assertEqual(injected, inject(injected, html_mode=html_mode))
            self.assertEqual(21, injected.count("<!-- formula-chart:"))

            formula_source = source
            if html_mode:
                formula_source = source.split("<article>", 1)[1].split("</article>", 1)[0]
            matches = list(re.finditer(r"\$\$(.*?)\$\$", formula_source, re.DOTALL))
            self.assertEqual(35, len(matches))
            for spec in charts.chart_specs():
                marker = f"<!-- formula-chart:{spec.slug} -->"
                if spec.slug == "exercise-armor-curve":
                    # Formula 35 remains in the answer. Its live chart belongs to the exercise 5 lab.
                    self.assertEqual(0, injected.count(marker))
                    continue
                self.assertEqual(1, injected.count(marker), spec.slug)
                marker_position = injected.index(marker)
                last_formula_position = injected.find(matches[spec.formula_numbers[-1] - 1].group(0))
                self.assertGreater(marker_position, last_formula_position)
                self.assertIn(
                    f'assets/formula-charts/chapter1/{spec.slug}.svg',
                    injected,
                )

    def test_reinjection_refreshes_stale_existing_figure_markup(self) -> None:
        charts = load_charts_module()
        source = (REPO_ROOT / "chapter1.md").read_text(encoding="utf-8")
        spec = charts.chart_specs()[0]
        stale = source.replace(spec.caption, "过期图注", 1)

        refreshed = charts.inject_formula_figures(stale, html_mode=False)

        self.assertNotIn("过期图注", refreshed)
        self.assertIn(spec.caption, refreshed)
        self.assertEqual(21, refreshed.count("<!-- formula-chart:"))

    def test_html_article_may_have_attributes(self) -> None:
        charts = load_charts_module()
        source = (REPO_ROOT / "html/chapter1.html").read_text(encoding="utf-8")
        with_attributes = source.replace("<article>", '<article class="chapter" data-kind="tutorial">', 1)

        injected = charts.inject_formula_figures(with_attributes, html_mode=True)

        self.assertEqual(21, injected.count("<!-- formula-chart:"))
        self.assertEqual(injected, charts.inject_formula_figures(injected, html_mode=True))


if __name__ == "__main__":
    unittest.main()
