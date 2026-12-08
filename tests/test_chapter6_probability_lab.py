import math
import unittest
from pathlib import Path


class ProbabilityLabTests(unittest.TestCase):
    def setUp(self):
        try:
            from tools import generate_chapter6_probability_lab as lab
        except ImportError as exc:
            self.fail(f'Chapter 6 probability lab is missing: {exc}')
        self.lab = lab

    def test_hard_pity_mean_is_exact_and_last_draw_absorbs_survivors(self):
        pmf = self.lab.distribution('pity', {'p': 1, 'hard': 90, 'soft': 90, 'step': 0, 'daily': 3})
        self.assertAlmostEqual(sum(pmf), 1)
        self.assertAlmostEqual(pmf[-1], .99**89)
        self.assertAlmostEqual(self.lab.stats(pmf)['mean'], (1-.99**90)/.01)

    def test_target_one_miss_is_180_not_270_and_mixture_is_exact(self):
        single = self.lab.distribution('pity', {'p': .6, 'hard': 90, 'soft': 90, 'step': 0, 'daily': 4})
        a = self.lab.distribution('target', {'hard': 90, 'misses': 1, 'daily': 4})
        b = self.lab.distribution('target', {'hard': 90, 'misses': 2, 'daily': 4})
        self.assertEqual((len(a)-1, len(b)-1), (180, 270))
        self.assertAlmostEqual(sum(a), 1)
        self.assertAlmostEqual(self.lab.stats(a)['mean'], 1.625*self.lab.stats(single)['mean'])

    def test_prd_long_run_rate_and_rounded_constant_ceiling(self):
        s = self.lab.evaluate_mode('prd', {'c': 3.22, 'daily': 4})
        self.assertEqual(s['cap'], 32)
        self.assertAlmostEqual(s['rate'], .15, delta=.0001)

    def test_soft_ramp_can_guarantee_before_configured_hard_limit(self):
        result = self.lab.evaluate_mode('pity', {'p':1,'hard':90,'soft':20,'step':10,'daily':3})
        self.assertEqual(result['guarantee'], 30)

    def test_random_censored_tail_remains_unobserved(self):
        s = self.lab.evaluate_mode('random', {'p': 2, 'daily': 4})
        self.assertAlmostEqual(s['mean'], 50)
        self.assertAlmostEqual(s['cdf100'], 1-.98**100)
        self.assertAlmostEqual(s['tail'], .98**200)
        low = self.lab.evaluate_mode('random', {'p': .5, 'daily': 1})
        self.assertGreater(low['tail'], .36)

    def test_presets_pass_but_defaults_fail_player_or_design_targets(self):
        for mode, cfg in self.lab.CONFIG.items():
            self.assertTrue(self.lab.evaluate_mode(mode, cfg['preset'])['passed'], mode)
            self.assertFalse(self.lab.evaluate_mode(mode, cfg['defaults'])['passed'], mode)

    def test_player_constraints_can_fail_with_designer_targets_met(self):
        for mode, cfg in self.lab.CONFIG.items():
            values = dict(cfg['preset'])
            values.update({'minutes': 15} if mode == 'drop' else {'price': 10} if mode == 'business' else {'daily': 1})
            result = self.lab.evaluate_mode(mode, values)
            self.assertTrue(result['design_guard'], mode)
            self.assertFalse(result['player_guard'], mode)

    def test_drop_public_amounts_and_business_units(self):
        d = self.lab.evaluate_mode('drop', {'middle': 50, 'late': 10, 'minutes': 5})
        self.assertEqual((d['normal_reward'], d['heavy_reward']), (1000, 2700))
        b = self.lab.evaluate_mode('business', {'mau': 100, 'pay': 8, 'arppu': 125, 'price': 5})
        self.assertEqual(b['revenue'], 1000)
        self.assertEqual(b['goal_cost'], 100)

    def test_invalid_parameters_rejected(self):
        for mode, bad in [('random', {'p':0}),('prd', {'c':float('nan')}),('pity', {'hard':0}),('target', {'misses':0}),('drop', {'minutes':0}),('business', {'pay':101})]:
            values = dict(self.lab.CONFIG[mode]['defaults']); values.update(bad)
            with self.assertRaises(ValueError): self.lab.evaluate_mode(mode, values)

    def test_generated_assets_match_template_and_are_standalone(self):
        document = self.lab.render_lab()
        for mode in self.lab.MODES:
            self.assertIn(f'id="{mode}"', document)
            self.assertIn(f'id="{mode}-status"', document)
        self.assertNotIn('@@', document)
        for base in ('assets', 'html/assets'):
            p = Path(__file__).resolve().parents[1] / base / 'formula-charts/chapter6' / self.lab.ASSET_NAME
            self.assertEqual(document, p.read_text())

    def test_injection_is_idempotent_and_after_complete_prompt(self):
        for html_mode in (True, False):
            fragments=[]
            for mode in self.lab.MODES:
                number=self.lab.EXERCISES[mode]
                fragments.append(f'<p>练习6.{number}：标题</p><ul><li>完整条件</li></ul>\n<p><em>Hint: 提示</em></p>' if html_mode else f'**练习6.{number}：标题**\n- 完整条件\n\n*Hint: 提示*')
            original='\n'.join(fragments)
            once=self.lab.inject_simulators(original,html_mode=html_mode)
            twice=self.lab.inject_simulators(once,html_mode=html_mode)
            self.assertEqual(once,twice)
            self.assertEqual(6,once.count('<!-- probability-lab:'))
            for mode in self.lab.MODES:
                start=once.index(f'练习6.{self.lab.EXERCISES[mode]}：')
                self.assertLess(once.index('完整条件',start),once.index(f'<!-- probability-lab:{mode} -->',start))


if __name__ == '__main__': unittest.main()
