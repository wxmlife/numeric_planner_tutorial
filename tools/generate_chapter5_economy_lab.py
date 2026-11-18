#!/usr/bin/env python3
"""Generate the Chapter 5 dual-perspective economy tuning laboratory."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


ASSET_NAME = "economy-tuning-lab.html"
TEMPLATE_PATH = Path(__file__).with_name("chapter5_economy_lab_template.html")
MODES = ("value", "balance", "tax", "season", "token")


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def _positive(value: float, name: str) -> float:
    value = _finite(value, name)
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _fraction(value: float, name: str) -> float:
    value = _finite(value, name)
    if not 0 <= value <= 1:
        raise ValueError(f"{name} must be between zero and one")
    return value


@dataclass(frozen=True)
class ValueExperience:
    daily_yuan_equivalent: float
    minutes_to_goal: float
    daily_goal_items: float
    economy_guard: bool
    player_guard: bool
    passed: bool


def value_experience(
    daily_coins: float,
    coins_per_diamond: float,
    diamonds_per_yuan: float,
    daily_play_minutes: float,
    goal_price: float,
) -> ValueExperience:
    """Translate a one-way store quote into time-to-goal, never cash value."""

    daily_coins = _positive(daily_coins, "daily_coins")
    coins_per_diamond = _positive(coins_per_diamond, "coins_per_diamond")
    diamonds_per_yuan = _positive(diamonds_per_yuan, "diamonds_per_yuan")
    daily_play_minutes = _positive(daily_play_minutes, "daily_play_minutes")
    goal_price = _positive(goal_price, "goal_price")
    daily_yuan = daily_coins / coins_per_diamond / diamonds_per_yuan
    minutes_to_goal = goal_price / daily_coins * daily_play_minutes
    economy_guard = 0.10 <= daily_yuan <= 0.20
    player_guard = 25 <= minutes_to_goal <= 45
    return ValueExperience(
        daily_yuan,
        minutes_to_goal,
        daily_coins / goal_price,
        economy_guard,
        player_guard,
        economy_guard and player_guard,
    )


@dataclass(frozen=True)
class BalanceExperience:
    daily_net: float
    balance_index: float
    final_stock: float
    final_price_proxy: float
    days_to_goal: float
    veteran_days_to_goal: float
    depletion_day: int | None
    economy_guard: bool
    player_guard: bool
    passed: bool


def balance_experience(
    initial_stock: float,
    daily_production: float,
    daily_base_sink: float,
    daily_trade_volume: float,
    tax_rate: float,
    player_daily_income: float,
    player_goal_price: float,
    days: int,
    veteran_income_multiplier: float = 2.5,
) -> BalanceExperience:
    """Project stock-flow balance plus an explicitly labelled price proxy."""

    initial_stock = _positive(initial_stock, "initial_stock")
    daily_production = _finite(daily_production, "daily_production")
    daily_base_sink = _finite(daily_base_sink, "daily_base_sink")
    daily_trade_volume = _finite(daily_trade_volume, "daily_trade_volume")
    tax_rate = _fraction(tax_rate, "tax_rate")
    player_daily_income = _positive(player_daily_income, "player_daily_income")
    player_goal_price = _positive(player_goal_price, "player_goal_price")
    veteran_income_multiplier = _positive(veteran_income_multiplier, "veteran_income_multiplier")
    if not isinstance(days, int) or days <= 0:
        raise ValueError("days must be a positive integer")
    if min(daily_production, daily_base_sink, daily_trade_volume) < 0:
        raise ValueError("flows cannot be negative")
    daily_net = daily_production - daily_base_sink - daily_trade_volume * tax_rate
    projected_stock = initial_stock + days * daily_net
    depletion_day = math.ceil(initial_stock / -daily_net) if daily_net < 0 and projected_stock <= 0 else None
    final_stock = max(0.0, projected_stock)
    price_proxy = final_stock / initial_stock
    if depletion_day is None:
        days_to_goal = player_goal_price * price_proxy / player_daily_income
        veteran_days_to_goal = days_to_goal / veteran_income_multiplier
    else:
        # Once the modeled currency stock reaches zero, a negative price or
        # negative grind time would be meaningless. Surface the system failure.
        days_to_goal = math.inf
        veteran_days_to_goal = math.inf
    balance_index = daily_net / initial_stock
    economy_guard = depletion_day is None and abs(balance_index) <= 0.01 and 0.9 * initial_stock <= final_stock <= 1.1 * initial_stock
    # These are deliberately absolute experience targets, not a restatement
    # of the stock corridor: income can make player experience pass or fail
    # independently of the macro-economic guardrail.
    player_guard = depletion_day is None and 2 <= days_to_goal <= 5 and veteran_days_to_goal <= 2
    return BalanceExperience(
        daily_net,
        balance_index,
        final_stock,
        price_proxy,
        days_to_goal,
        veteran_days_to_goal,
        depletion_day,
        economy_guard,
        player_guard,
        economy_guard and player_guard,
    )


@dataclass(frozen=True)
class TaxScenario:
    name: str
    velocity: float
    supply_growth: float
    raw_rate: float
    clamped_rate: float
    final_rate: float
    take_home: float
    net_profit: float
    target_guard: bool
    change_guard: bool


@dataclass(frozen=True)
class TaxExperience:
    scenarios: tuple[TaxScenario, ...]
    minimum_profit: float
    economy_guard: bool
    player_guard: bool
    passed: bool


TAX_SCENARIOS = (
    ("平稳", 0.2, 0.0, 0.05, 0.06),
    ("供应高增长", 0.5, 0.5, 0.07, 0.08),
    ("供应收缩", 0.1, -0.3, 0.035, 0.045),
)


def tax_experience(
    alpha: float,
    beta: float,
    smoothing: float,
    listing_price: float,
    acquisition_cost: float = 800,
) -> TaxExperience:
    """Run one controller across three 7-day stock-growth scenarios."""

    alpha = _finite(alpha, "alpha")
    beta = _finite(beta, "beta")
    smoothing = _fraction(smoothing, "smoothing")
    listing_price = _positive(listing_price, "listing_price")
    acquisition_cost = _finite(acquisition_cost, "acquisition_cost")
    if alpha < 0 or beta < 0:
        raise ValueError("tax weights cannot be negative")
    if acquisition_cost < 0:
        raise ValueError("acquisition_cost cannot be negative")
    rows: list[TaxScenario] = []
    for name, velocity, pressure, low, high in TAX_SCENARIOS:
        raw = 0.05 * (1 + alpha * velocity) * (1 + beta * pressure)
        clamped = min(0.15, max(0.01, raw))
        final = (1 - smoothing) * 0.05 + smoothing * clamped
        rows.append(
            TaxScenario(
                name,
                velocity,
                pressure,
                raw,
                clamped,
                final,
                listing_price * (1 - final),
                listing_price * (1 - final) - acquisition_cost,
                low - 1e-12 <= final <= high + 1e-12,
                abs(final - 0.05) <= 0.03 + 1e-12,
            )
        )
    economy_guard = all(row.target_guard for row in rows)
    minimum_profit = min(row.net_profit for row in rows)
    player_guard = all(row.change_guard for row in rows) and minimum_profit >= 100 - 1e-9
    return TaxExperience(tuple(rows), minimum_profit, economy_guard, player_guard, economy_guard and player_guard)


@dataclass(frozen=True)
class SeasonExperience:
    maximum_injection: float
    injection_ratio: float
    player_standard_kept: float
    player_achiever_kept: float
    economy_guard: bool
    player_guard: bool
    passed: bool


def season_experience(
    conversion_rate: float,
    max_achievement_multiplier: float,
    season_total: float,
    permanent_stock: float,
    player_season_coins: float,
    cross_season_trade: bool,
) -> SeasonExperience:
    """Check permanent-server pressure and one player's visible carry-over."""

    conversion_rate = _fraction(conversion_rate, "conversion_rate")
    max_achievement_multiplier = _positive(max_achievement_multiplier, "max_achievement_multiplier")
    season_total = _positive(season_total, "season_total")
    permanent_stock = _positive(permanent_stock, "permanent_stock")
    player_season_coins = _positive(player_season_coins, "player_season_coins")
    if max_achievement_multiplier < 1:
        raise ValueError("max_achievement_multiplier cannot be below one")
    maximum_injection = season_total * conversion_rate * max_achievement_multiplier
    injection_ratio = maximum_injection / permanent_stock
    standard_kept = player_season_coins * conversion_rate
    achiever_kept = standard_kept * max_achievement_multiplier
    economy_guard = injection_ratio <= 0.075 + 1e-12 and not cross_season_trade
    player_guard = 0.08 <= conversion_rate <= 0.12 and 0.10 <= conversion_rate * max_achievement_multiplier <= 0.15 + 1e-12
    return SeasonExperience(
        maximum_injection,
        injection_ratio,
        standard_kept,
        achiever_kept,
        economy_guard,
        player_guard,
        economy_guard and player_guard,
    )


@dataclass(frozen=True)
class TokenExperience:
    daily_supply_change: float
    supply_change_ratio: float
    final_supply: float
    depletion_day: int | None
    final_price: float
    player_daily_tokens: float
    days_to_goal: float
    hours_to_goal: float
    player_wallet_tokens: float
    player_cashout_value: float
    player_net_proxy_value: float
    economy_guard: bool
    player_guard: bool
    passed: bool


def token_experience(
    daily_mint: float,
    daily_burn: float,
    daily_loss: float,
    total_supply: float,
    demand_to_sell_ratio: float,
    alpha: float,
    new_player_revenue_share: float,
    player_share_of_mint: float,
    active_players: int,
    starting_price: float,
    goal_token_price: float,
    days: int,
    daily_play_minutes: float = 60,
    transaction_fee_rate: float = 0.05,
) -> TokenExperience:
    """Expose a local token sandbox; it is not a price forecast or ROI claim."""

    daily_mint = _finite(daily_mint, "daily_mint")
    daily_burn = _finite(daily_burn, "daily_burn")
    daily_loss = _finite(daily_loss, "daily_loss")
    total_supply = _positive(total_supply, "total_supply")
    demand_to_sell_ratio = _finite(demand_to_sell_ratio, "demand_to_sell_ratio")
    alpha = _fraction(alpha, "alpha")
    new_player_revenue_share = _fraction(new_player_revenue_share, "new_player_revenue_share")
    player_share_of_mint = _fraction(player_share_of_mint, "player_share_of_mint")
    starting_price = _positive(starting_price, "starting_price")
    goal_token_price = _positive(goal_token_price, "goal_token_price")
    daily_play_minutes = _positive(daily_play_minutes, "daily_play_minutes")
    transaction_fee_rate = _fraction(transaction_fee_rate, "transaction_fee_rate")
    if min(daily_mint, daily_burn, daily_loss, demand_to_sell_ratio) < 0:
        raise ValueError("token flows and demand ratio cannot be negative")
    if not isinstance(active_players, int) or active_players <= 0:
        raise ValueError("active_players must be a positive integer")
    if not isinstance(days, int) or days <= 0:
        raise ValueError("days must be a positive integer")
    daily_change = daily_mint - daily_burn - daily_loss
    supply_ratio = daily_change / total_supply
    projected_supply = total_supply + days * daily_change
    depletion_day = math.ceil(total_supply / -daily_change) if daily_change < 0 and projected_supply <= 0 else None
    final_supply = max(0.0, projected_supply)
    # S>0 is guaranteed by the normalized demand/sell control; clamp the
    # update factor to keep the textbook death-spiral equation non-negative.
    factor = max(0.0, 1 - alpha * (1 - demand_to_sell_ratio))
    final_price = starting_price * factor**days
    daily_tokens = daily_mint * player_share_of_mint / active_players
    days_to_goal = math.inf if daily_tokens == 0 else goal_token_price / daily_tokens
    hours_to_goal = days_to_goal * daily_play_minutes / 60
    wallet = daily_tokens * days
    economy_guard = depletion_day is None and abs(supply_ratio) <= 0.01 and new_player_revenue_share <= 0.70 and 0.90 * starting_price <= final_price <= 1.10 * starting_price
    player_guard = 5 <= days_to_goal <= 15 and 5 <= hours_to_goal <= 15
    gross_proxy_value = wallet * final_price
    return TokenExperience(
        daily_change,
        supply_ratio,
        final_supply,
        depletion_day,
        final_price,
        daily_tokens,
        days_to_goal,
        hours_to_goal,
        wallet,
        gross_proxy_value,
        gross_proxy_value * (1 - transaction_fee_rate),
        economy_guard,
        player_guard,
        economy_guard and player_guard,
    )


def render_lab_html() -> str:
    """Return the deterministic, self-contained laboratory document."""

    return TEMPLATE_PATH.read_text(encoding="utf-8")


def generate_assets(output_dirs: Iterable[Path]) -> list[Path]:
    page = render_lab_html()
    paths: list[Path] = []
    for output_dir in output_dirs:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / ASSET_NAME
        path.write_text(page, encoding="utf-8")
        paths.append(path)
    return paths


_CAPTIONS = {
    "value": "调金币产出和金币/钻石口径，同时检查购买替代成本与玩家攒取目标所需时间。",
    "balance": "调基础消耗和交易税，分别观察30天货币存量与新老玩家攒取同一道具的时间。",
    "tax": "让同一组税率参数通过三种市场，同时检查普通卖家的实际到手金额与净利润。",
    "season": "调赛季转换率与成就系数，同时检查永久服注入和玩家真正保留的资产。",
    "token": "在局部教学模型中调铸造、销毁、需求和游玩时间，查看玩家钱包、投入时长与价格路径。",
}

_MODE_TITLES = {
    "value": "价值锚",
    "balance": "产消平衡",
    "tax": "动态税率",
    "season": "赛季转换",
    "token": "代币沙盘",
}


def simulator_markup(*, mode: str) -> str:
    if mode not in MODES:
        raise ValueError(f"unsupported economy lab mode: {mode}")
    marker = f"<!-- economy-lab:{mode} -->"
    source = f"assets/formula-charts/chapter5/{ASSET_NAME}#{mode}"
    return (
        f"{marker}\n"
        f'<figure class="curve-tuning-lab economy-tuning-lab" data-mode="{mode}">\n'
        '  <div class="curve-tuning-lab__viewport">\n'
        f'    <iframe class="curve-tuning-lab__frame" src="{source}" title="双视角经济调控实验：{_MODE_TITLES[mode]}" loading="lazy"></iframe>\n'
        "  </div>\n"
        f'  <figcaption><span>双视角交互</span>{_CAPTIONS[mode]}'
        f'<a href="{source}" target="_blank" rel="noopener">单独打开实验室</a>'
        "</figcaption>\n"
        "</figure>"
    )


def _figure_pattern(mode: str) -> re.Pattern[str]:
    return re.compile(
        rf"<!-- economy-lab:{re.escape(mode)} -->\s*"
        r'<figure class="curve-tuning-lab economy-tuning-lab".*?</figure>',
        re.DOTALL,
    )


def _remove_owned_figures(document: str) -> str:
    result = document
    for mode in MODES:
        marker = f"<!-- economy-lab:{mode} -->"
        if result.count(marker) > 1:
            raise ValueError(f"duplicate Chapter 5 economy lab marker: {mode}")
        if marker in result:
            block = re.compile(
                r"\n*[ \t]*" + _figure_pattern(mode).pattern + r"[ \t]*\n*",
                re.DOTALL,
            )
            result, count = block.subn("\n\n", result, count=1)
            if count != 1:
                raise ValueError(f"marker {marker} is not followed by its owned figure")
    return result


def _after_prompt(document: str, anchor: str, *, html_mode: bool) -> int:
    start = document.find(anchor)
    if start < 0:
        raise ValueError(f"missing Chapter 5 exercise anchor: {anchor!r}")
    if html_mode:
        end = document.find("</p>", start)
        if end < 0:
            raise ValueError(f"missing prompt paragraph end after {anchor!r}")
        return end + len("</p>")
    end = document.find("\n", start)
    return len(document) if end < 0 else end + 1


def _before_section_divider(document: str, section_anchor: str, *, html_mode: bool) -> int:
    section = document.find(section_anchor)
    if section < 0:
        raise ValueError(f"missing Chapter 5 section anchor: {section_anchor!r}")
    divider = document.rfind("<hr", 0, section) if html_mode else document.rfind("\n---", 0, section)
    return section if divider < 0 else divider


def inject_simulators(document: str, *, html_mode: bool) -> str:
    """Insert labs after prompts, before hints, without splitting lists/details."""

    counts = {mode: document.count(f"<!-- economy-lab:{mode} -->") for mode in MODES}
    for mode, count in counts.items():
        if count > 1:
            raise ValueError(f"duplicate Chapter 5 economy lab marker: {mode}")
    # Remove and reinsert even when every marker exists. This refreshes both
    # markup and semantic placement after nearby headings/dividers move.
    result = _remove_owned_figures(document)
    if html_mode:
        jobs = {
            "balance": _before_section_divider(result, '<h2 id="53">', html_mode=True),
            "value": _after_prompt(result, "题目5.1：", html_mode=True),
            "tax": _after_prompt(result, "题目5.4：", html_mode=True),
            "season": _after_prompt(result, "题目5.7：", html_mode=True),
            "token": _after_prompt(result, "题目5.8：", html_mode=True),
        }
    else:
        jobs = {
            "balance": _before_section_divider(result, "\n## 5.3", html_mode=False),
            "value": _after_prompt(result, "题目5.1：", html_mode=False),
            "tax": _after_prompt(result, "题目5.4：", html_mode=False),
            "season": _after_prompt(result, "题目5.7：", html_mode=False),
            "token": _after_prompt(result, "题目5.8：", html_mode=False),
        }
    for mode, index in jobs.items():
        if index < 0:
            raise ValueError(f"could not locate Chapter 5 economy lab boundary for {mode}")
    for mode, index in sorted(jobs.items(), key=lambda item: item[1], reverse=True):
        result = result[:index] + "\n" + simulator_markup(mode=mode) + "\n\n" + result[index:]
    return result


def _article_inner_bounds(document: str) -> tuple[int, int]:
    opening = re.search(r"<article\b[^>]*>", document, re.IGNORECASE)
    if opening is None:
        raise ValueError("Chapter 5 HTML is missing article")
    closing = re.search(r"</article\s*>", document[opening.end() :], re.IGNORECASE)
    if closing is None:
        raise ValueError("Chapter 5 HTML is missing article close")
    return opening.end(), opening.end() + closing.start()


def _sync_cache(cache_path: Path, markdown_path: Path, html_path: Path) -> None:
    markdown = markdown_path.read_text(encoding="utf-8")
    html = html_path.read_text(encoding="utf-8")
    start, end = _article_inner_bounds(html)
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    cache["chapter5.md"] = {
        "hash": hashlib.md5(markdown.encode("utf-8")).hexdigest(),
        "content": html[start:end].strip(),
    }
    cache_path.write_text(json.dumps(cache, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", action="append", type=Path)
    parser.add_argument("--sync-docs", action="store_true")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    outputs = args.output or [
        root / "assets/formula-charts/chapter5",
        root / "html/assets/formula-charts/chapter5",
    ]
    generate_assets(outputs)
    print(f"Generated {ASSET_NAME} in {len(outputs)} output directories.")
    if args.sync_docs:
        markdown_path = root / "chapter5.md"
        html_path = root / "html/chapter5.html"
        markdown_path.write_text(inject_simulators(markdown_path.read_text(encoding="utf-8"), html_mode=False), encoding="utf-8")
        html_path.write_text(inject_simulators(html_path.read_text(encoding="utf-8"), html_mode=True), encoding="utf-8")
        _sync_cache(root / "cache/conversion_cache.json", markdown_path, html_path)
        print("Injected five Chapter 5 economy labs and synchronized cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
