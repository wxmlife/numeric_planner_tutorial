from __future__ import annotations

import hashlib
import math
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def load_lab_module():
    try:
        from tools import generate_chapter5_economy_lab
    except ModuleNotFoundError as exc:
        raise AssertionError("Chapter 5 economy lab generator is not implemented") from exc
    return generate_chapter5_economy_lab


class Chapter5EconomyCalculationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lab = load_lab_module()

    def test_value_tuning_connects_exchange_value_to_player_grind(self) -> None:
        original = self.lab.value_experience(
            daily_coins=10_000,
            coins_per_diamond=1_000,
            diamonds_per_yuan=10,
            daily_play_minutes=30,
            goal_price=10_000,
        )
        feasible = self.lab.value_experience(
            daily_coins=10_000,
            coins_per_diamond=5_000,
            diamonds_per_yuan=10,
            daily_play_minutes=30,
            goal_price=10_000,
        )

        self.assertEqual(1.0, original.daily_yuan_equivalent)
        self.assertEqual(30.0, original.minutes_to_goal)
        self.assertFalse(original.economy_guard)
        self.assertTrue(original.player_guard)
        self.assertEqual(0.2, feasible.daily_yuan_equivalent)
        self.assertTrue(feasible.economy_guard)
        self.assertTrue(feasible.player_guard)
        self.assertTrue(feasible.passed)
        with self.assertRaisesRegex(ValueError, "coins_per_diamond"):
            self.lab.value_experience(10_000, 0, 10, 30, 10_000)

    def test_balance_tuning_shows_stock_and_player_affordability_over_thirty_days(self) -> None:
        balanced = self.lab.balance_experience(
            initial_stock=10_000,
            daily_production=1_000,
            daily_base_sink=900,
            daily_trade_volume=2_000,
            tax_rate=0.05,
            player_daily_income=100,
            player_goal_price=300,
            days=30,
        )
        inflationary = self.lab.balance_experience(
            initial_stock=10_000,
            daily_production=1_000,
            daily_base_sink=600,
            daily_trade_volume=2_000,
            tax_rate=0.01,
            player_daily_income=100,
            player_goal_price=300,
            days=30,
        )

        self.assertEqual(0.0, balanced.daily_net)
        self.assertEqual(10_000, balanced.final_stock)
        self.assertEqual(3.0, balanced.days_to_goal)
        self.assertEqual(1.2, balanced.veteran_days_to_goal)
        self.assertIsNone(balanced.depletion_day)
        self.assertTrue(balanced.passed)
        self.assertGreater(inflationary.final_stock, 10_000)
        self.assertFalse(inflationary.economy_guard)
        self.assertFalse(inflationary.player_guard)
        self.assertFalse(inflationary.passed)

        low_income = self.lab.balance_experience(
            initial_stock=10_000,
            daily_production=1_000,
            daily_base_sink=900,
            daily_trade_volume=2_000,
            tax_rate=0.05,
            player_daily_income=50,
            player_goal_price=300,
            days=30,
        )
        self.assertTrue(low_income.economy_guard)
        self.assertFalse(low_income.player_guard)
        self.assertFalse(low_income.passed)

        depleted = self.lab.balance_experience(
            initial_stock=10_000,
            daily_production=1_000,
            daily_base_sink=1_200,
            daily_trade_volume=2_000,
            tax_rate=0.10,
            player_daily_income=100,
            player_goal_price=300,
            days=30,
        )
        self.assertEqual(25, depleted.depletion_day)
        self.assertEqual(0, depleted.final_stock)
        self.assertTrue(math.isinf(depleted.days_to_goal))
        self.assertFalse(depleted.economy_guard)
        self.assertFalse(depleted.player_guard)

    def test_tax_tuning_must_pass_three_markets_and_preserve_player_take_home(self) -> None:
        result = self.lab.tax_experience(
            alpha=0.5,
            beta=2.0,
            smoothing=0.4,
            listing_price=1_000,
            acquisition_cost=800,
        )

        self.assertEqual((5.2, 8.0, 3.84), tuple(round(row.final_rate * 100, 2) for row in result.scenarios))
        self.assertTrue(all(row.target_guard for row in result.scenarios))
        self.assertTrue(all(row.take_home >= 920 for row in result.scenarios))
        self.assertEqual(120, result.minimum_profit)
        self.assertTrue(result.economy_guard)
        self.assertTrue(result.player_guard)
        self.assertTrue(result.passed)

        thin_margin = self.lab.tax_experience(
            alpha=0.5,
            beta=2.0,
            smoothing=0.4,
            listing_price=1_000,
            acquisition_cost=900,
        )
        self.assertTrue(thin_margin.economy_guard)
        self.assertFalse(thin_margin.player_guard)
        self.assertFalse(thin_margin.passed)

    def test_season_tuning_balances_macro_injection_and_player_retention(self) -> None:
        result = self.lab.season_experience(
            conversion_rate=0.10,
            max_achievement_multiplier=1.5,
            season_total=5_000_000,
            permanent_stock=10_000_000,
            player_season_coins=100_000,
            cross_season_trade=False,
        )

        self.assertEqual(750_000, result.maximum_injection)
        self.assertEqual(0.075, result.injection_ratio)
        self.assertEqual(10_000, result.player_standard_kept)
        self.assertEqual(15_000, result.player_achiever_kept)
        self.assertTrue(result.economy_guard)
        self.assertTrue(result.player_guard)
        self.assertTrue(result.passed)

    def test_token_sandbox_links_supply_and_price_to_a_players_thirty_day_outcome(self) -> None:
        result = self.lab.token_experience(
            daily_mint=100,
            daily_burn=80,
            daily_loss=20,
            total_supply=5_000,
            demand_to_sell_ratio=1.0,
            alpha=0.1,
            new_player_revenue_share=0.40,
            player_share_of_mint=0.40,
            active_players=100,
            starting_price=1.0,
            goal_token_price=5.0,
            days=30,
            daily_play_minutes=60,
            transaction_fee_rate=0.05,
        )

        self.assertEqual(0.0, result.daily_supply_change)
        self.assertEqual(0.0, result.supply_change_ratio)
        self.assertEqual(1.0, result.final_price)
        self.assertEqual(0.4, result.player_daily_tokens)
        self.assertEqual(12.5, result.days_to_goal)
        self.assertEqual(12.5, result.hours_to_goal)
        self.assertEqual(12.0, result.player_wallet_tokens)
        self.assertAlmostEqual(11.4, result.player_net_proxy_value)
        self.assertTrue(result.economy_guard)
        self.assertTrue(result.player_guard)
        self.assertTrue(result.passed)

        excessive_play = self.lab.token_experience(
            100, 80, 20, 5_000, 1, 0.1, 0.4, 0.4, 100, 1, 5, 30,
            daily_play_minutes=180,
            transaction_fee_rate=0.05,
        )
        self.assertTrue(excessive_play.economy_guard)
        self.assertFalse(excessive_play.player_guard)

        depleted_supply = self.lab.token_experience(
            100, 105, 20, 5_000, 1, 0.1, 0.4, 0.4, 100, 1, 5, 300,
            daily_play_minutes=60,
            transaction_fee_rate=0.05,
        )
        self.assertEqual(0, depleted_supply.final_supply)
        self.assertEqual(200, depleted_supply.depletion_day)
        self.assertFalse(depleted_supply.economy_guard)
        self.assertFalse(depleted_supply.passed)
        with self.assertRaisesRegex(ValueError, "total_supply"):
            self.lab.token_experience(100, 80, 20, 0, 1, 0.1, 0.4, 0.4, 100, 1, 5, 30)


class Chapter5EconomyArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.lab = load_lab_module()

    def test_standalone_lab_contains_five_dual_view_modes_and_progressive_content(self) -> None:
        page = self.lab.render_lab_html()
        required = (
            'data-mode="value"',
            'data-mode="balance"',
            'data-mode="tax"',
            'data-mode="season"',
            'data-mode="token"',
            '数值策划视角',
            '玩家体验视角',
            '本练习验收约束',
            'aria-live="polite"',
            'type="range"',
            '<noscript>',
            'prefers-reduced-motion',
            'curve-tuning-lab-height',
            '教学代理',
            '非普遍规律',
            '卖家取得成本',
            '玩家每日投入时间',
            '最差净利润',
            '累计游玩时间',
            'drawRatioSeries',
            'aria-labelledby="tab-value"',
        )
        for fragment in required:
            self.assertIn(fragment, page)
        self.assertGreaterEqual(page.count('designer-view'), 5)
        self.assertGreaterEqual(page.count('player-view'), 5)
        self.assertNotIn('<script src="', page)
        self.assertNotIn('<link rel="stylesheet"', page)
        self.assertNotIn("fetch(", page)

    def test_checked_in_lab_assets_match_the_template(self) -> None:
        expected = self.lab.render_lab_html().encode("utf-8")
        for path in (
            REPO_ROOT / "assets/formula-charts/chapter5/economy-tuning-lab.html",
            REPO_ROOT / "html/assets/formula-charts/chapter5/economy-tuning-lab.html",
        ):
            self.assertEqual(
                hashlib.sha256(expected).digest(),
                hashlib.sha256(path.read_bytes()).digest(),
                f"{path} is stale; regenerate Chapter 5 economy lab assets",
            )

    def test_each_mode_has_distinct_markup_and_idempotent_injection(self) -> None:
        markdown = (REPO_ROOT / "chapter5.md").read_text(encoding="utf-8")
        html = (REPO_ROOT / "html/chapter5.html").read_text(encoding="utf-8")
        for mode in self.lab.MODES:
            markup = self.lab.simulator_markup(mode=mode)
            self.assertIn(f'<!-- economy-lab:{mode} -->', markup)
            self.assertIn(f'#{mode}"', markup)
            self.assertIn(f'data-mode="{mode}"', markup)
        for document, html_mode in ((markdown, False), (html, True)):
            injected = self.lab.inject_simulators(document, html_mode=html_mode)
            reinjected = self.lab.inject_simulators(injected, html_mode=html_mode)
            self.assertEqual(injected, reinjected)
            for mode in self.lab.MODES:
                self.assertEqual(1, injected.count(f'<!-- economy-lab:{mode} -->'))
                self.assertIn(
                    f'<!-- economy-lab:{mode} -->\n<figure class="curve-tuning-lab economy-tuning-lab" data-mode="{mode}">',
                    injected,
                )
            for number, mode in (("5.1", "value"), ("5.4", "tax"), ("5.7", "season"), ("5.8", "token")):
                prompt = injected.index(f"题目{number}：")
                marker = injected.index(f"<!-- economy-lab:{mode} -->")
                details = injected.index("<details>", prompt)
                self.assertLess(prompt, marker)
                self.assertLess(marker, details)
            self.assertLess(injected.index("<!-- economy-lab:balance -->"), injected.index("5.3 通货膨胀"))
            balance_marker = injected.index("<!-- economy-lab:balance -->")
            section_53 = injected.index("5.3 通货膨胀")
            if html_mode:
                divider = injected.rfind("<hr", 0, section_53)
            else:
                divider = injected.rfind("\n---", 0, section_53)
            self.assertLess(balance_marker, divider, "balance lab must remain inside section 5.2.3")

    def test_generation_is_deterministic_in_arbitrary_directories(self) -> None:
        expected = self.lab.render_lab_html().encode("utf-8")
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            paths = self.lab.generate_assets((root / "a", root / "b"))
            self.assertEqual(2, len(paths))
            for path in paths:
                self.assertEqual(
                    hashlib.sha256(expected).digest(),
                    hashlib.sha256(path.read_bytes()).digest(),
                )


if __name__ == "__main__":
    unittest.main()
