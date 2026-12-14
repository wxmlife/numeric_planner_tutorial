from __future__ import annotations

import importlib
import math
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CombatModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.lab = importlib.import_module('tools.generate_chapter1_combat_lab')
        except ModuleNotFoundError:
            cls.lab = None

    def model(self):
        self.assertIsNotNone(self.lab, 'Chapter 1 combat lab has not been implemented')
        return self.lab

    def test_every_preset_meets_its_question_requirements(self):
        lab = self.model()
        self.assertEqual(len(lab.MODES), 8)
        for mode, cfg in lab.CONFIG.items():
            self.assertTrue(lab.evaluate_mode(mode, cfg['preset'])['passed'], mode)

    def test_damage_preserves_fractional_damage_until_hit_count(self):
        lab = self.model()
        r = lab.evaluate_mode('damage', {'model': 1, 'floor': 10})
        self.assertAlmostEqual(r['damage'], 1000 / 21)
        self.assertEqual(r['hits'], 21)
        r = lab.evaluate_mode('damage', {'model': 0, 'floor': 8})
        self.assertTrue(r['design_guard'])
        self.assertFalse(r['player_guard'])
        self.assertEqual(r['hits'], 13)

    def test_selected_damage_group_drives_the_replay(self):
        lab = self.model()
        for defense, hits in ((0, (1, 1)), (500, (2, 6)), (1000, (10, 11)), (2000, (10, 21))):
            for model, key in enumerate(('protected', 'multiplicative')):
                r = lab.evaluate_mode('damage', dict(floor=10, defense=defense, model=model))
                selected = next(row for row in r['comparison'] if row['defense'] == defense)
                self.assertEqual(selected[key], r['damage'])
                self.assertEqual(hits[model], r['hits'])
                self.assertEqual(r['passed'], defense == 2000 and model == 0)
        with self.assertRaises(ValueError):
            lab.evaluate_mode('damage', dict(floor=10, defense=505, model=1))

    def test_equipment_expected_values_and_three_hit_probability(self):
        lab = self.model()
        r = lab.evaluate_mode('equipment', {'attack': 200, 'crit': 20})
        self.assertEqual(r['expected_a'], 1560)
        self.assertEqual(r['expected_b'], 1500)
        self.assertAlmostEqual(r['probability3'], .875)
        equal = lab.evaluate_mode('equipment', {'attack': 200, 'crit': 26})
        self.assertAlmostEqual(equal['expected_b'], equal['expected_a'])

    def test_cooldown_distinguishes_half_open_window_from_sustained_dps(self):
        lab = self.model()
        r = lab.evaluate_mode('cooldown', {'cdr': 30})
        self.assertEqual(r['cd'], 7)
        self.assertAlmostEqual(r['skill_dps'], 500 / 7)
        self.assertEqual(r['finite_damage'], 5500)
        self.assertEqual(r['skill_casts'], 5)
        r = lab.evaluate_mode('cooldown', {'cdr': 0})
        self.assertEqual(r['skill_casts'], 3)
        self.assertEqual([e['time'] for e in r['events'] if e['skill']], [0, 10, 20])

    def test_budget_cost_and_base_hit_constraint_are_distinct(self):
        lab = self.model()
        r = lab.evaluate_mode('weights', {'attack_points': 80})
        self.assertTrue(r['design_guard'])
        self.assertFalse(r['player_guard'])
        self.assertAlmostEqual(r['expected'], 1425.6)
        self.assertEqual(lab.evaluate_mode('weights', {'attack_points': 100})['expected'], 1430)

    def test_armor_acceptance_uses_only_the_question_constraints(self):
        lab = self.model()
        for k in (125, 150, 200):
            r = lab.evaluate_mode('armor', {'k': k, 'defense': 500})
            self.assertTrue(r['design_guard'])
            self.assertTrue(r['passed'])
        self.assertEqual(lab.evaluate_mode('armor', {'k': 125, 'defense': 500})['hits'], 15)
        for k in (120, 205, 300):
            self.assertFalse(lab.evaluate_mode('armor', {'k': k})['passed'])

    def test_armor_equal_heroes_strike_simultaneously_and_draw(self):
        lab = self.model()
        r = lab.evaluate_mode('armor', {'k': 150})
        self.assertEqual(r['defense'], 100)
        self.assertEqual((r['damage'], r['return_damage']), (600, 600))
        self.assertEqual((r['ttk'], r['enemy_ttk'], r['duration']), (5, 5, 5))
        self.assertEqual(r['winner'], 'draw')
        self.assertEqual([e['time'] for e in r['events']], [1, 2, 3, 4, 5])
        self.assertEqual((r['events'][-1]['player_hp'], r['events'][-1]['opponent_hp']), (0, 0))

    def test_armor_theoretical_ttk_does_not_continue_after_player_death(self):
        lab = self.model()
        for defense, ttk in ((300, 9), (500, 13)):
            r = lab.evaluate_mode('armor', {'k': 150, 'defense': defense})
            self.assertEqual(r['ttk'], ttk)
            self.assertEqual(r['baseline_ttk'], 5)
            self.assertEqual(r['duration'], 5)
            self.assertEqual(r['winner'], 'opponent')
            self.assertEqual(len(r['events']), 5)
            self.assertEqual(r['events'][-1]['player_hp'], 0)
            self.assertGreater(r['events'][-1]['opponent_hp'], 0)
        self.assertEqual([entry['ttk'] for entry in r['comparison']], [5, 9, 13])

    def test_armor_negative_defense_is_vulnerability_and_can_win_earlier(self):
        lab = self.model()
        r = lab.evaluate_mode('armor', {'k': 150, 'defense': -100})
        self.assertAlmostEqual(r['reduction'], -.4)
        self.assertEqual(r['damage'], 1400)
        self.assertEqual((r['ttk'], r['enemy_ttk'], r['duration']), (3, 5, 3))
        self.assertEqual(r['winner'], 'player')
        self.assertEqual((r['events'][-1]['player_hp'], r['events'][-1]['opponent_hp']), (1200, 0))

    def test_armor_replay_never_leaves_dead_heroes_alive_due_to_rounding(self):
        lab = self.model()
        for k in (50, 125, 150, 200, 300):
            for defense in range(-100, 501, 10):
                r = lab.evaluate_mode('armor', {'k': k, 'defense': defense})
                self.assertEqual(len(r['events']), r['duration'])
                for e in r['events'][:-1]:
                    self.assertGreater(e['player_hp'], 0)
                    self.assertGreater(e['opponent_hp'], 0)
                final = r['events'][-1]
                self.assertGreaterEqual(final['player_hp'], 0)
                self.assertGreaterEqual(final['opponent_hp'], 0)
                self.assertEqual(min(final['player_hp'], final['opponent_hp']), 0)

    def test_prd_is_hard_capped_and_calibrated_by_reciprocal_cycle_mean(self):
        lab = self.model()
        r = lab.evaluate_mode('prd', {'c': 11.893510077296912, 'rate': 1.6})
        self.assertAlmostEqual(sum(r['pmf']), 1)
        self.assertAlmostEqual(r['mean'], 10 / 3)
        self.assertAlmostEqual(r['rate'], .3)
        self.assertEqual(r['hazards'][-1], 1)
        self.assertEqual(r['max_failures'], 7)
        self.assertEqual(r['worst_time'], 5)

    def test_prd_actual_guarantee_can_precede_the_configured_eighth_attempt(self):
        lab = self.model()
        r = lab.evaluate_mode('prd', {'c': 20, 'rate': 1})
        self.assertEqual(r['max_failures'], 4)
        self.assertEqual(r['worst_time'], 5)
        self.assertEqual(r['actual_cap'], 5)

    def test_damage_plot_samples_the_curved_formula_between_question_values(self):
        lab = self.model()
        v = lab.CONFIG['damage']['defaults']
        plot = lab.plot_data('damage', v, lab.evaluate_mode('damage', v))
        samples = dict(plot['series'][1]['points'])
        self.assertIn(250, samples)
        self.assertAlmostEqual(samples[250], 100000 / 350)

    def test_rotation_costs_at_start_and_generates_at_end(self):
        lab = self.model()
        r = lab.evaluate_mode('rotation', {'sequence': ['G', 'S']})
        self.assertEqual(r['events'][0]['start'], 0)
        self.assertEqual(r['events'][0]['end'], 2)
        self.assertEqual(r['events'][0]['resource_after'], 3)
        self.assertEqual(r['events'][1]['resource_start'], 0)
        self.assertEqual(r['damage'], 700)
        self.assertFalse(r['player_guard'])
        invalid = lab.evaluate_mode('rotation', {'sequence': ['S']})
        self.assertFalse(invalid['valid'])
        self.assertEqual(invalid['damage'], 0)

    def test_rotation_optimum_is_closed_and_repeatable(self):
        lab = self.model()
        r = lab.evaluate_mode('rotation', lab.CONFIG['rotation']['preset'])
        self.assertEqual((r['duration'], r['resource'], r['damage']), (10, 0, 1800))
        self.assertTrue(r['repeatable'])
        best = lab.rotation_optimum()
        self.assertEqual(best, 1800)

    def test_cd_alone_does_not_remove_resource_bottleneck(self):
        lab = self.model()
        r = lab.evaluate_mode('diagnosis', {'cdr': 20, 'regen': 0, 'skill': 0})
        self.assertEqual(r['dps'], 85)
        self.assertAlmostEqual(r['interval'], 30 / 2.1)
        r = lab.evaluate_mode('diagnosis', {'cdr': 0, 'regen': 0, 'skill': 30})
        self.assertAlmostEqual(r['dps'], 95.5)
        self.assertTrue(r['design_guard'])
        self.assertFalse(r['player_guard'])
        good = lab.evaluate_mode('diagnosis', lab.CONFIG['diagnosis']['preset'])
        self.assertAlmostEqual(good['dps'], 95.5)
        self.assertEqual(good['skill_casts'], 2)
        self.assertEqual(good['finite_damage'], 1700)
        self.assertEqual(good['events'][-1]['hp'], 0)

    def test_invalid_parameters_are_rejected(self):
        lab = self.model()
        for mode, values in [('prd', {'c': math.nan, 'rate': 1}), ('damage', {'model': 2, 'floor': 10}),
                             ('armor', {'k': 0}), ('armor', {'k': 150, 'defense': 501}),
                             ('armor', {'k': 150, 'defense': math.nan}), ('rotation', {'sequence': ['unknown']})]:
            with self.assertRaises(ValueError):
                lab.evaluate_mode(mode, values)

    def test_chapter_contains_each_generated_interactive_section_and_static_snapshot(self):
        lab = self.model()
        document = (ROOT / 'html/chapter1.html').read_text()
        self.assertNotIn('@@', document)
        for mode in lab.MODES:
            self.assertIn(lab.simulator_markup(mode, html_mode=True), document)
            self.assertIn(f'id="{mode}-chart"', document)
            self.assertIn(f'id="{mode}-status"', document)
        self.assertEqual(document, lab.inject_simulators(document, html_mode=True))

    def test_old_entry_points_take_readers_to_the_complete_chapter(self):
        for file, target in (
            ('tools/chapter1_combat_lab_template.html', '../html/chapter1.html'),
            ('assets/formula-charts/chapter1/combat-tuning-lab.html', '../../../html/chapter1.html'),
            ('html/assets/formula-charts/chapter1/combat-tuning-lab.html', '../../../chapter1.html'),
        ):
            source = (ROOT / file).read_text()
            self.assertNotIn('@@', source, file)
            self.assertIn(f'href="{target}#_3"', source)
            self.assertIn('location.replace', source)
            self.assertNotIn('class="tabs"', source)
            self.assertEqual((ROOT / file).parent.joinpath(target).resolve(), ROOT / 'html/chapter1.html')

    def test_regenerating_the_chapter_restores_interaction_dependencies(self):
        lab = self.model()
        source = (ROOT / 'html/chapter1.html').read_text()
        bare = '\n'.join(line for line in source.split('\n') if 'assets/chapter1-' not in line)
        regenerated = lab.inject_simulators(bare, html_mode=True)
        head = regenerated.split('</head>')[0]
        for name in ('combat', 'exploration'):
            self.assertEqual(head.count(f'href="assets/chapter1-{name}.css?v='), 1)
            self.assertEqual(head.count(f'src="assets/chapter1-{name}.js?v='), 1)
        self.assertLess(head.index('chapter1-exploration.js'), head.index('chapter1-combat.js'))
        self.assertEqual(lab.inject_simulators(regenerated, html_mode=True), regenerated)

    def test_injection_is_idempotent_and_follows_complete_question(self):
        lab = self.model()
        for html_mode in (False, True):
            parts = []
            for number in range(1, 9):
                parts.append(f'<p><strong>题目{number}：标题</strong></p><p>完整条件</p><p><em>提示：例子</em></p>' if html_mode else f'**题目{number}：标题**\n完整条件\n\n*提示：例子*')
            once = lab.inject_simulators('\n'.join(parts), html_mode=html_mode)
            self.assertEqual(once, lab.inject_simulators(once, html_mode=html_mode))
            for number, mode in enumerate(lab.MODES, 1):
                start = once.index(f'题目{number}：')
                self.assertLess(once.index('完整条件', start), once.index(f'<!-- combat-lab:{mode} -->'))
                self.assertLess(once.index(f'<!-- combat-lab:{mode} -->'), once.index('提示', start))


if __name__ == '__main__':
    unittest.main()
