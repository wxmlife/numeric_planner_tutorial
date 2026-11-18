#!/usr/bin/env python3
"""Generate deterministic, standalone SVG companions for Chapter 5 formulas."""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import math
import re
from pathlib import Path
from typing import Iterable, Sequence

try:
    from tools.formula_chart_core import ChapterChartConfig, article_inner_bounds, formula_figure_markup as _markup, generate_all as _assets
    from tools.generate_formula_charts import (
        BLUE, CORAL, GOLD, TEAL, PURPLE, INK, MUTED, PLOT_X, PLOT_Y, PLOT_W, PLOT_H,
        ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks,
    )
    from tools.generate_chapter2_formula_charts import (
        _panel_boxes, _line_panel, _bar_panel, _heatmap_panel, _sample, _callout,
        _flow_panel, _stacked_panel,
    )
except ModuleNotFoundError:
    from formula_chart_core import ChapterChartConfig, article_inner_bounds, formula_figure_markup as _markup, generate_all as _assets
    from generate_formula_charts import (
        BLUE, CORAL, GOLD, TEAL, PURPLE, INK, MUTED, PLOT_X, PLOT_Y, PLOT_W, PLOT_H,
        ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks,
    )
    from generate_chapter2_formula_charts import (
        _panel_boxes, _line_panel, _bar_panel, _heatmap_panel, _sample, _callout,
        _flow_panel, _stacked_panel,
    )


DISPLAY_FORMULA_SIGNATURES = (
    r"V_{currency}", r"P_{item}", r"P_{total}", r"P_{level}", r"C_{rate}", r"B_{index}",
    r"I_{inflation}", r"CPI_{game}", r"2\%", r"T_{progressive}", r"\sqrt{M_{invested}}",
    r"G_{merit}", r"\Delta M", r"T_{optimal}", r"T_{adaptive}", r"V_{velocity}",
    r"I_{pressure}", r"\alpha \cdot V_{velocity}", r"T_{min}", r"T_{final}", r"R_{score}",
    r"R_{price}", r"F_{fee}", r"V_{equipment}", r"Bind_{probability}", r"R_{season}",
    r"C_{permanent}", r"R_{rank}", r"P_{account}", r"R_{return}", r"V_{total}",
    r"ROI_{player}", r"P_{t+1}", r"\frac{dM}{dt}", r"S_{ponzi}", r"Players_{active}",
)


FORMULA_DETAILS: dict[int, tuple[str, str, str]] = {
    1: ("时间价值锚定", "V=T×E÷Q", "Q必须采用单位时间产出；原式若T也是时长会有量纲歧义，需先统一口径"),
    2: ("道具价值锚定", "P=C(1+R)^αD", "示例参数只解释稀有度与需求乘区，不代表真实成交价"),
    3: ("总产出", "P总=P日常+P任务+P活动+P随机", "先按相同时间窗口统计四个来源再相加"),
    4: ("等级产出", "P=P基(1+L/Lmax)^β", "β取0.5到0.8时仍会随等级上升，但速度逐渐放缓"),
    5: ("消耗增长", "C=C基e^(kt)", "这是瞬时消耗速率；累计消耗需要对时间积分，k还要与产出增长一起校准"),
    6: ("货币净流量比", "B=(ΣP−ΣC)÷ΣM×100%", "这是净注入占货币存量的比例，不是价格通胀率"),
    7: ("供应增长差", "I=货币增速−GDP增速", "正文GDP实际指总交易额；该差值不是物价通胀本身"),
    8: ("游戏物价指数", "CPI=ΣWᵢ(Pᵢt/Pᵢ0)", "权重和为1且基期价格必须大于0；样本篮子也要固定"),
    9: ("分级交易税", "V<V1:2%；V1≤V<V2:5%；否则10%", "整笔跳档会出现净收入断崖并诱发拆单"),
    10: ("累进交易税", "T=V[T基+T进log(1+V/V阈)]", "对数底未给；有效税率不封顶，参数不当可超过100%"),
    11: ("销毁奖励", "R=k√M", "总奖励边际递减，但可被拆单或多账号绕过，结算必须按账号或活动累计"),
    12: ("功绩封顶", "G=min(G赚,G限(1+VIP))", "VIP提高上限会扩大货币产能，与总量控制存在取舍"),
    13: ("货币守恒", "ΔM=Σ产出−Σ消耗−税", "同周期同单位；若消耗C已含税额，公式再减税会重复扣除"),
    14: ("最优税率目标", "T*=argmin|供给−需求|", "原式缺少税率如何影响供需函数，不能直接算出最优点"),
    15: ("自适应税框架", "T适应=T基f(V,M,I)", "f未定义，只能画输入到控制器的结构，不能伪造响应曲线"),
    16: ("流通速度", "v=日交易额÷货币总量", "货币总量必须大于0，且玩家间转账本身不销毁货币"),
    17: ("七日供应压力", "I=(Mₜ−Mₜ₋₇)÷Mₜ₋₇", "分母Mₜ₋₇必须大于0；它衡量供应增长而非物价"),
    18: ("候选税率", "T=T基(1+αv)(1+βI)", "负压力可能给出负候选税率，必须进入后续钳制"),
    19: ("税率钳制", "T=clamp(T, Tmin, Tmax)", "先限制到1%至15%，再做平滑"),
    20: ("税率平滑", "T终=0.7T现+0.3T候", "30%更新权重降低单次跳变，但也会延迟响应"),
    21: ("交易风险评分", "R=ΣWᵢRᵢ", "各风险分项必须先归一到同一标度，权重才可相加"),
    22: ("价格异常度", "R价=|成交−市场|÷市场", "市场价必须大于0；高比值只表示偏离，不自动等于RMT"),
    23: ("拍卖行手续费", "F=max(5%成交额,100)", "成交额低于100时，最低手续费甚至会超过成交额"),
    24: ("装备估值框架", "V=f(稀有度,需求,货币供给)", "f未定义，只展示三个输入因素，不能擅自画定量估值曲线"),
    25: ("交易后绑定", "p=1−e^(−λN)", "这是到第N次的累计绑定概率，不应把累计概率当成每次独立重抽概率"),
    26: ("赛季参与奖励", "R=R基(1+0.2N参与)", "公式无上限，会持续扩大新老玩家差距，需要另设长期护栏"),
    27: ("赛季货币转换", "C永=C季×R转×Q成就", "转换率与成就系数共同决定永久服新增货币压力"),
    28: ("排名奖励", "R=R基[1+1/log(名次+1)]", "对数底未指定；名次必须从1开始且奖励随名次递减"),
    29: ("账号长期成长", "P账号=ΣSᵢWᵢ", "各赛季成绩需先归一，权重还要说明是否随时间衰减"),
    30: ("回归奖励", "R=R基(1+0.1N缺席)", "正文说最多3个赛季，但公式未封顶；图中显式采用最多3季"),
    31: ("代币总价值", "V总=V治理+V使用+V投机", "三部分可能重叠，直接相加前必须定义互斥口径"),
    32: ("玩家收益比", "收益比=(游戏收入+资产升值)÷(时间+初始成本)", "原式是收益比示意，非完整净ROI；现金流、期末资产与成本口径需重写"),
    33: ("代币价格更新", "Pₜ₊₁=Pₜ[1−α(S−D)/S]", "要求S>0并把更新因子限制为非负，否则会产生负价格"),
    34: ("代币供应净流量", "dM/dt=铸造−销毁−损失", "存量变化对应同周期流量；丢失私钥若币仍在链上，并不减少链上总供应"),
    35: ("新玩家收入占比", "S庞氏=新玩家收入÷总收入", "分母总收入必须大于0；70%仅是本练习阈值，不是普遍定律"),
    36: ("动态代币奖励框架", "R=R基f(代币价,活跃玩家)", "f未定义，只能展示反馈结构，不能宣称已经稳定价格"),
}


SPEC_ROWS = (
    ("currency-value-anchors", (1, 2), "货币与道具的价值锚定", "先统一单位，再看产出、稀有度和需求怎样改变等价值"),
    ("production-growth", (3, 4), "产出来源与等级成长", "左边拆来源，右边比较不同β的等级产出"),
    ("consumption-balance", (5, 6), "消耗增长与日度净流量", "消耗曲线与净注入比例必须放在同一周期阅读"),
    ("inflation-monitoring", (7, 8), "供应压力与物价篮子", "一个看供应和交易额，一个直接看固定篮子的价格"),
    ("transaction-tax", (9, 10), "两种交易税如何改变实收", "比较税率跳档与连续累进，重点观察玩家到手金额"),
    ("recycling-reward", (11,), "销毁投入的平方根奖励", "看总奖励上升，同时看边际奖励逐步下降"),
    ("merit-cap", (12,), "功绩上限与VIP增幅", "横轴是实际赚取，纵轴是最终可结算功绩"),
    ("economy-control", (13, 14), "货币守恒与税率目标", "先算净流量，再说明最优税率还需要供需响应函数"),
    ("adaptive-tax-inputs", (15, 16, 17, 18), "自适应税的输入与候选值", "从交易量和货币存量得到指标，再进入候选税率"),
    ("adaptive-tax-controller", (19, 20), "税率钳制与平滑", "先钳制，再平滑；顺序不能颠倒"),
    ("rmt-risk-score", (21, 22), "异常交易评分的正确口径", "先把分项归一，再将价格偏离作为一个证据"),
    ("auction-fee", (23,), "拍卖行最低手续费", "观察5%比例费与100金币保底费的交点"),
    ("equipment-trade-binding", (24, 25), "装备估值与交易后绑定", "估值只画结构；绑定概率才有确定曲线"),
    ("season-rewards", (26, 28, 30), "赛季参与、排名与回归奖励", "三种奖励服务不同玩家动机，不能混成一个分数"),
    ("season-conversion", (27, 29), "赛季资产转换与长期账号成长", "货币迁移影响永久服，成绩权重影响长期身份"),
    ("token-value-return", (31, 32), "代币价值与玩家收益口径", "价值组成要去重，收益比不能冒充完整净ROI"),
    ("token-price-supply", (33, 34), "代币价格与供应流量", "价格更新和供应守恒是不同层级的两条方程"),
    ("token-sustainability", (35, 36), "可持续性预警与奖励反馈", "新玩家收入占比只是信号；未知反馈函数不能保证稳定"),
)


COLORS = (BLUE, CORAL, TEAL, GOLD, PURPLE)
GUIDE_STYLES = {
    slug: tuple(("line", COLORS[index % len(COLORS)], "7 4" if index % 2 else None) for index, _ in enumerate(numbers))
    for slug, numbers, _title, _reading in SPEC_ROWS
}
for slug in ("production-growth", "economy-control", "adaptive-tax-inputs", "season-conversion", "token-value-return", "token-sustainability"):
    numbers = next(row[1] for row in SPEC_ROWS if row[0] == slug)
    GUIDE_STYLES[slug] = tuple(("component", COLORS[index % len(COLORS)], None) for index, _ in enumerate(numbers))
GUIDE_STYLES["inflation-monitoring"] = (("bar", BLUE, None), ("bar", TEAL, None))
GUIDE_STYLES["rmt-risk-score"] = (("bar", BLUE, None), ("line", CORAL, None))
INTERACTIVE_TOOLTIP_SLUGS = frozenset({
    "currency-value-anchors", "production-growth", "consumption-balance", "inflation-monitoring",
    "transaction-tax", "recycling-reward", "merit-cap", "adaptive-tax-controller",
    "rmt-risk-score", "auction-fee", "equipment-trade-binding", "season-rewards",
    "token-price-supply", "token-sustainability",
})
RENDERER_REGISTRY = {slug: "chapter5" for slug, _numbers, _title, _reading in SPEC_ROWS}


def chapter5_chart_specs() -> list[ChartSpec]:
    specs: list[ChartSpec] = []
    for slug, numbers, title, reading in SPEC_ROWS:
        guides = []
        for index, number in enumerate(numbers):
            name, expression, meaning = FORMULA_DETAILS[number]
            series, color, dash = GUIDE_STYLES[slug][index]
            guides.append(FormulaGuide(number, expression, meaning, name=name, series=series, color=color, dash=dash))
        specs.append(ChartSpec(
            slug, numbers, title, f"{title}；{reading}", reading,
            "；".join(FORMULA_DETAILS[number][2] for number in numbers), tuple(guides), reading,
        ))
    return specs


def _positive(value: float, name: str = "denominator") -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive and finite")
    return value


def _fraction(value: float, name: str = "fraction") -> float:
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be between zero and one")
    return value


def currency_value(time: float, efficiency: float, output: float) -> float:
    return time * efficiency / _positive(output, "output")


def item_price(base: float, rarity: float, alpha: float, demand: float) -> float:
    return base * (1 + rarity) ** alpha * demand


def total_production(daily: float, quest: float, event: float, random: float) -> float:
    return daily + quest + event + random


def level_production(base: float, level: float, maximum_level: float, beta: float) -> float:
    return base * (1 + level / _positive(maximum_level, "maximum level")) ** beta


def consumption_rate(base: float, growth: float, time: float) -> float:
    return base * math.exp(growth * time)


def balance_index(inflow: float, outflow: float, money_stock: float) -> float:
    return (inflow - outflow) / _positive(money_stock, "money stock") * 100


def inflation_proxy(money_now: float, money_before: float, gdp_now: float, gdp_before: float) -> float:
    return (money_now - money_before) / _positive(money_before, "previous money") - (gdp_now - gdp_before) / _positive(gdp_before, "previous GDP")


def cpi_game(current: Sequence[float], base: Sequence[float], weights: Sequence[float]) -> float:
    if not current or len(current) != len(base) or len(base) != len(weights):
        raise ValueError("price and weight vectors must have the same nonzero length")
    if not math.isclose(sum(weights), 1, abs_tol=1e-9) or any(weight < 0 for weight in weights):
        raise ValueError("weights must be nonnegative and sum to one")
    return sum(weight * now / _positive(then, "base price") for now, then, weight in zip(current, base, weights))


def tiered_tax_rate(value: float, first: float, second: float) -> float:
    if not 0 <= first < second:
        raise ValueError("tax thresholds must be ordered")
    return 0.02 if value < first else 0.05 if value < second else 0.10


def progressive_tax(value: float, base_rate: float, progressive: float, threshold: float, *, log_base: float = math.e) -> float:
    if value < 0 or log_base <= 0 or math.isclose(log_base, 1):
        raise ValueError("invalid tax inputs")
    return value * (base_rate + progressive * math.log(1 + value / _positive(threshold, "threshold"), log_base))


def recycling_reward(invested: float, coefficient: float) -> float:
    if invested < 0:
        raise ValueError("investment cannot be negative")
    return coefficient * math.sqrt(invested)


def merit_cap(earned: float, limit: float, vip_bonus: float) -> float:
    return min(earned, limit * (1 + vip_bonus))


def money_change(sources: float, sinks: float, tax: float) -> float:
    return sources - sinks - tax


def velocity(daily_volume: float, total_money: float) -> float:
    return daily_volume / _positive(total_money, "total money")


def supply_pressure(now: float, seven_days_before: float) -> float:
    return (now - seven_days_before) / _positive(seven_days_before, "seven-day baseline")


def adaptive_tax_raw(base_rate: float, alpha: float, velocity_value: float, beta: float, pressure: float) -> float:
    return base_rate * (1 + alpha * velocity_value) * (1 + beta * pressure)


def clamp_tax(rate: float, minimum: float, maximum: float) -> float:
    if not 0 <= minimum <= maximum:
        raise ValueError("invalid clamp")
    return min(maximum, max(minimum, rate))


def smooth_tax(current: float, candidate: float, update_weight: float = 0.3) -> float:
    return current * (1 - _fraction(update_weight, "update weight")) + candidate * update_weight


def risk_score(weights: Sequence[float], risks: Sequence[float]) -> float:
    if len(weights) != len(risks) or not weights:
        raise ValueError("weights and risks must align")
    return sum(weight * risk for weight, risk in zip(weights, risks))


def price_anomaly(trade: float, market: float) -> float:
    return abs(trade - market) / _positive(market, "market price")


def auction_fee(trade: float) -> float:
    if trade < 0:
        raise ValueError("trade cannot be negative")
    return max(trade * 0.05, 100)


def binding_probability(lambda_value: float, trades: float) -> float:
    if lambda_value < 0 or trades < 0:
        raise ValueError("binding inputs cannot be negative")
    return 1 - math.exp(-lambda_value * trades)


def season_reward(base: float, participation: float) -> float:
    return base * (1 + 0.2 * participation)


def permanent_conversion(season_currency: float, rate: float, achievement: float) -> float:
    return season_currency * rate * achievement


def rank_reward(base: float, rank: int, *, log_base: float = math.e) -> float:
    if rank < 1 or log_base <= 0 or math.isclose(log_base, 1):
        raise ValueError("invalid rank or logarithm base")
    return base * (1 + 1 / math.log(rank + 1, log_base))


def account_score(scores: Sequence[float], weights: Sequence[float]) -> float:
    if len(scores) != len(weights):
        raise ValueError("scores and weights must align")
    return sum(score * weight for score, weight in zip(scores, weights))


def return_reward(base: float, absent: int, *, maximum_absent: int | None = None) -> float:
    if absent < 0:
        raise ValueError("absent seasons cannot be negative")
    effective = min(absent, maximum_absent) if maximum_absent is not None else absent
    return base * (1 + 0.1 * effective)


def token_total_value(governance: float, utility: float, speculative: float) -> float:
    return governance + utility + speculative


def benefit_cost_ratio(play_revenue: float, appreciation: float, time_cost: float, initial_cost: float) -> float:
    return (play_revenue + appreciation) / _positive(time_cost + initial_cost, "total cost")


def next_token_price(price: float, alpha: float, supply: float, demand: float) -> float:
    factor = 1 - alpha * (supply - demand) / _positive(supply, "supply")
    return price * max(0, factor)


def supply_flow(mint: float, burn: float, loss: float) -> float:
    return mint - burn - loss


def ponzi_share(new_player_revenue: float, total_revenue: float) -> float:
    return new_player_revenue / _positive(total_revenue, "total revenue")


def _bar_point(box: tuple[float, float, float, float], values: Sequence[float], index: int) -> tuple[float, float]:
    x, y, width, height = box
    left, right, top, bottom = x + 30, x + width - 10, y + 30, y + height - 30
    scale_max = max(values) * 1.12 or 1
    step = (right - left) / len(values)
    center = left + step * (index + 0.5)
    bar_top = bottom - values[index] / scale_max * (bottom - top)
    return center, bar_top + min(16, (bottom - bar_top) / 2)


def render_chapter5_chart(spec: ChartSpec) -> str:
    canvas = SvgCanvas(spec, chapter_label="CHAPTER 05", interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)
    slug = spec.slug
    callout_done = False

    def curve(label, color, fn, start, end, count=41, dash=None):
        return label, color, dash, _sample(start, end, count, fn)

    def line(box, title, series, xlabel, ylabel, *, xrange=None, yrange=None, zero=False):
        return _line_panel(canvas, box, title, series, x_range=xrange, y_range=yrange, x_label=xlabel, y_label=ylabel, zero_line=zero)

    def mark(point, label, value, *, color=CORAL):
        nonlocal callout_done
        _callout(canvas, point, label, value, color=color)
        callout_done = True

    if slug == "currency-value-anchors":
        boxes = _panel_boxes(2)
        sx, sy = line(boxes[0], "公式1 · T×E固定为100", [curve("货币等价值", BLUE, lambda q: currency_value(10, 10, q), 10, 100)], "单位时间产出Q", "等价值")
        ix, iy = line(boxes[1], "公式2 · C=100，D=1", [curve("α=1", TEAL, lambda r: item_price(100, r, 1, 1), 0, 1), curve("α=2", CORAL, lambda r: item_price(100, r, 2, 1), 0, 1, dash="7 4")], "稀有度R", "道具价格")
        mark((sx(50), sy(2)), (boxes[0][0]+120, boxes[0][1]+95), "Q翻倍，等价值减半", color=BLUE)
    elif slug == "production-growth":
        boxes = _panel_boxes(2)
        values = [45, 25, 18, 12]
        _bar_panel(canvas, boxes[0], "公式3 · 同一日的四项来源", ["日常", "任务", "活动", "随机"], values)
        sx, sy = line(boxes[1], "公式4 · P基=100，Lmax=100", [curve("β=0.5", BLUE, lambda level: level_production(100, level, 100, .5), 0, 100), curve("β=0.8", CORAL, lambda level: level_production(100, level, 100, .8), 0, 100, dash="7 4")], "当前等级L", "每日产出")
        mark(_bar_point(boxes[0], values, 0), (boxes[0][0]+120, boxes[0][1]+88), "日常占45%，先查重复刷取", color=BLUE)
    elif slug == "consumption-balance":
        boxes = _panel_boxes(2)
        sx, sy = line(boxes[0], "公式5 · C基=100", [curve("k=0.03", BLUE, lambda t: consumption_rate(100, .03, t), 0, 30), curve("k=0.06", CORAL, lambda t: consumption_rate(100, .06, t), 0, 30, dash="7 4")], "运营天数t", "每日消耗")
        bx, by = line(boxes[1], "公式6 · M=10000；C=1000", [curve("净流量比", TEAL, lambda p: balance_index(p, 1000, 10000), 500, 1500), curve("+5%线", GOLD, lambda p: 5, 500, 1500, dash="5 4"), curve("−5%线", CORAL, lambda p: -5, 500, 1500, dash="5 4")], "每日产出P", "B指数%", yrange=(-6,6), zero=True)
        mark((bx(1500), by(5)), (boxes[1][0]+80, boxes[1][1]+82), "+5%是净注入警戒，不是物价涨5%", color=TEAL)
    elif slug == "inflation-monitoring":
        boxes = _panel_boxes(2)
        values = [10, 5, 5]
        _bar_panel(canvas, boxes[0], "公式7 · 本期同比变化", ["货币增速%", "交易额增速%", "差值%"], values)
        contributions = [1.2*.5, 1.1*.3, .9*.2]
        _bar_panel(canvas, boxes[1], "公式8 · 权重50%/30%/20%", ["装备", "材料", "药品"], contributions)
        mark(_bar_point(boxes[0], values, 2), (boxes[0][0]+80, boxes[0][1]+90), "差值5%不等于物价上涨5%", color=CORAL)
    elif slug == "transaction-tax":
        boxes = _panel_boxes(2)
        tx = [(v, v*(1-tiered_tax_rate(v, 1000, 5000))) for v in range(0, 6001, 50)]
        sx, sy = line(boxes[0], "公式9 · V1=1000，V2=5000", [("卖家实收", CORAL, None, tx)], "成交额V", "税后实收")
        px, py = line(boxes[1], "公式10 · T基2%，T进2%，自然对数", [curve("有效税率%", BLUE, lambda v: progressive_tax(v,.02,.02,1000)/max(v,1)*100, 1,10000)], "成交额V", "有效税率%")
        mark((sx(1000), sy(950)), (boxes[0][0]+70, boxes[0][1]+85), "999到1000出现税后收入断崖", color=CORAL)
    elif slug == "recycling-reward":
        boxes = _panel_boxes(2)
        sx, sy = line(boxes[0], "公式11 · k=10", [curve("总奖励", BLUE, lambda m: recycling_reward(m,10), 0,10000)], "销毁货币M", "奖励R")
        mx, my = line(boxes[1], "每增加100货币得到的新奖励", [("边际奖励", GOLD, None, [(m,recycling_reward(m+100,10)-recycling_reward(m,10)) for m in range(0,10000,100)])], "已有投入M", "新增奖励")
        mark((sx(2500), sy(500)), (boxes[0][0]+100, boxes[0][1]+88), "投入2500得到500；继续投入仍有收益", color=BLUE)
    elif slug == "merit-cap":
        box = _panel_boxes(1)[0]
        sx, sy = line(box, "公式12 · 基础上限1000", [curve("无VIP", BLUE, lambda e: merit_cap(e,1000,0), 0,1800), curve("VIP+50%", GOLD, lambda e: merit_cap(e,1000,.5), 0,1800, dash="7 4")], "赚取功绩", "可结算功绩")
        mark((sx(1500), sy(1500)), (box[0]+340, box[1]+92), "VIP把产出上限从1000抬到1500", color=GOLD)
    elif slug == "economy-control":
        boxes = _panel_boxes(2)
        _flow_panel(canvas, boxes[0], "公式13 · 同一日货币账", [("产出","1000"),("消耗","−850"),("税收","−100"),("ΔM","+50")])
        _flow_panel(canvas, boxes[1], "公式14 · 目标不等于可计算", [("候选税率T","扫描"),("供给M(T)","需定义"),("需求D(T)","需定义"),("差值最小","才能选")])
    elif slug == "adaptive-tax-inputs":
        boxes = _panel_boxes(4)
        _flow_panel(canvas, boxes[0], "公式15 · f尚未定义", [("V,M,I","输入"),("f(·)","控制规则"),("T适应","输出")])
        _bar_panel(canvas, boxes[1], "公式16 · 流通速度", ["日交易额", "货币总量", "v×100"], [500,1000,50])
        _bar_panel(canvas, boxes[2], "公式17 · 七日供应", ["7日前", "今天", "增长%"], [100,150,50])
        _heatmap_panel(canvas, boxes[3], "公式18 · 候选税率%", ["v=.1","v=.3","v=.5"], ["I=−.2","I=0","I=.2"], [[adaptive_tax_raw(.05,.5,v,2,i)*100 for v in (.1,.3,.5)] for i in (-.2,0,.2)], formula_number=18, color=GOLD, x_title="流通速度v", y_title="供应压力I")
    elif slug == "adaptive-tax-controller":
        boxes = _panel_boxes(2)
        sx, sy = line(boxes[0], "公式19 · Tmin=1%，Tmax=15%", [curve("钳制后", CORAL, lambda raw: clamp_tax(raw,.01,.15)*100, -0.1,.3)], "原始候选税率", "钳制后%")
        fx, fy = line(boxes[1], "公式20 · 当前5%，候选12%", [("逐日平滑", BLUE, None, [(day, 12-(12-5)*.7**day) for day in range(11)])], "更新天数", "最终税率%")
        mark((sx(.3), sy(15)), (boxes[0][0]+70, boxes[0][1]+88), "先钳制到15%，再平滑", color=CORAL)
    elif slug == "rmt-risk-score":
        boxes = _panel_boxes(2)
        values=[.24,.21,.12]
        _bar_panel(canvas, boxes[0], "公式21 · 已归一风险×权重", ["价格", "频率", "关系"], values)
        sx, sy = line(boxes[1], "公式22 · 市场价100", [curve("价格异常度", CORAL, lambda p: price_anomaly(p,100), 0,200)], "成交价", "偏离比例")
        mark((sx(150), sy(.5)), (boxes[1][0]+72, boxes[1][1]+84), "偏离50%只触发复核，不等于作弊", color=CORAL)
    elif slug == "auction-fee":
        box=_panel_boxes(1)[0]
        sx, sy=line(box,"公式23 · 5%与100金币取大",[curve("实际手续费",BLUE,auction_fee,0,5000),curve("成交额",CORAL,lambda p:p,0,5000,dash="7 4")],"成交额","手续费/成交额")
        mark((sx(2000),sy(100)),(box[0]+360,box[1]+88),"成交2000时两种手续费恰好相等",color=BLUE)
    elif slug == "equipment-trade-binding":
        boxes=_panel_boxes(2)
        _flow_panel(canvas,boxes[0],"公式24 · f未定义，只能画因果输入",[("稀有度","供给稀缺"),("需求","玩家偏好"),("货币供给","购买力"),("估值","待建模")])
        sx,sy=line(boxes[1],"公式25 · λ=0.2",[curve("绑定概率%",TEAL,lambda n:binding_probability(.2,n)*100,0,20)],"已交易次数N","绑定概率%")
        mark((sx(5),sy(binding_probability(.2,5)*100)),(boxes[1][0]+70,boxes[1][1]+84),"交易5次后绑定概率约63.2%",color=TEAL)
    elif slug == "season-rewards":
        boxes=_panel_boxes(3)
        sx,sy=line(boxes[0],"公式26 · R基=100",[("参与奖励",BLUE,None,[(n,season_reward(100,n)) for n in range(6)])],"参与赛季数","奖励")
        rx,ry=line(boxes[1],"公式28 · 自然对数示例",[("排名奖励",GOLD,None,[(n,rank_reward(100,n)) for n in range(1,101)])],"名次","奖励")
        bx,by=line(boxes[2],"公式30 · 正文口径最多3季",[("未封顶原式",CORAL,"7 4",[(n,return_reward(100,n)) for n in range(7)]),("显式封顶",TEAL,None,[(n,return_reward(100,n,maximum_absent=3)) for n in range(7)])],"缺席赛季数","回归奖励")
        mark((bx(3),by(130)),(boxes[2][0]+15,boxes[2][1]+92),"正文说最多3季；原公式本身没有min",color=TEAL)
    elif slug == "season-conversion":
        boxes=_panel_boxes(2)
        _flow_panel(canvas,boxes[0],"公式27 · 本季500万；转化10%",[("本季货币","500万"),("基础转化","50万"),("成就1.5","75万"),("永久服","新增")])
        _stacked_panel(canvas,boxes[1],"公式29 · 赛季成绩×权重",[("本季",50,BLUE),("上季",30,TEAL),("更早",20,GOLD)])
    elif slug == "token-value-return":
        boxes=_panel_boxes(2)
        _stacked_panel(canvas,boxes[0],"公式31 · 三项定义须互斥",[("治理",30,BLUE),("使用",45,TEAL),("投机",25,CORAL)])
        _flow_panel(canvas,boxes[1],"公式32 · 原式只是收益比示意",[("游戏收入+升值","120"),("时间+初始成本","100"),("收益比","1.20"),("净ROI","需现金流")])
    elif slug == "token-price-supply":
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],"公式33 · P=100，α=0.2，S=100",[curve("下一期价格",CORAL,lambda d:next_token_price(100,.2,100,d),0,200)],"需求D","下一期价格")
        _bar_panel(canvas,boxes[1],"公式34 · 同周期流量",["铸造","销毁","损失","净增"],[100,70,10,20])
        mark((sx(50),sy(90)),(boxes[0][0]+75,boxes[0][1]+88),"供给100、需求50 → 下一期价格90",color=CORAL)
    elif slug == "token-sustainability":
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],"公式35 · 总收入100",[curve("新玩家收入占比%",CORAL,lambda r:ponzi_share(r,100)*100,0,100),curve("练习阈值70%",GOLD,lambda r:70,0,100,dash="7 4")],"新玩家收入","占总收入%")
        _flow_panel(canvas,boxes[1],"公式36 · f未定义的反馈框架",[("代币价格","观测"),("活跃玩家","观测"),("f(·)","待设计"),("奖励产出","再反馈")])
        mark((sx(70),sy(70)),(boxes[0][0]+65,boxes[0][1]+84),"70%只是本练习预警线，不是普遍定律",color=CORAL)
    else:
        raise KeyError(f"no Chapter 5 renderer registered for {slug}")

    if not any('data-role="x-axis-title"' in element for element in canvas.elements):
        canvas._text(PLOT_X + PLOT_W - 20, PLOT_Y + PLOT_H - 8, "阅读顺序 / 参数", size=10, weight=650, fill=MUTED, anchor="end", data_role="x-axis-title")
    if slug in INTERACTIVE_TOOLTIP_SLUGS:
        assert callout_done, f"{slug} must provide an interactive explanation"
    return canvas.document()


CHAPTER_CONFIG = ChapterChartConfig(
    chapter_key="chapter5", chapter_label="CHAPTER 05", asset_subdir="chapter5", cache_key="chapter5.md",
    expected_formula_count=36, specs=chapter5_chart_specs, renderer=render_chapter5_chart,
    interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS,
)


def generate_all(output_dir: Path) -> list[Path]:
    return _assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    return _markup(CHAPTER_CONFIG, spec)


def _figure_pattern(slug: str) -> re.Pattern[str]:
    return re.compile(rf'<!-- formula-chart:{re.escape(slug)} -->\s*<figure class="formula-chart(?:\s+[^"]*)?"(?:\s|>).*?</figure>', re.DOTALL)


def _chapter_formula_matches(document: str, *, html_mode: bool) -> list[re.Match[str]]:
    pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    matches = list(pattern.finditer(document, *article_inner_bounds(document))) if html_mode else list(pattern.finditer(document))
    if len(matches) != 36:
        raise ValueError(f"expected 36 display formulas in chapter5, found {len(matches)}")
    for number, (match, signature) in enumerate(zip(matches, DISPLAY_FORMULA_SIGNATURES), 1):
        if signature not in html_lib.unescape(match.group(1)):
            raise ValueError(f"formula {number} drifted from its Chapter 5 chart mapping")
    return matches


# These groups finish inside ordered-list items in the source.  Put their
# figures after the complete list so a 960px teaching graphic never becomes
# an indented list-item child or splits the numbered explanation.
_SEMANTIC_HTML_BOUNDARIES = {
    "economy-control": ("</ol>", True),
    "adaptive-tax-inputs": ("</ol>", True),
    "adaptive-tax-controller": ("</ol>", True),
}
_SEMANTIC_MARKDOWN_BOUNDARIES = {
    "economy-control": ("\n记住：", False),
    "adaptive-tax-inputs": ("\n**参数建议：**", False),
    "adaptive-tax-controller": ("\n**参数建议：**", False),
}


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    result = document
    for spec in chapter5_chart_specs():
        marker = f"<!-- formula-chart:{spec.slug} -->"
        count = result.count(marker)
        if count > 1:
            raise ValueError(f"duplicate formula chart marker for {spec.slug}")
        if count:
            result, replaced = re.compile(r"\n?" + _figure_pattern(spec.slug).pattern + r"\n?", re.DOTALL).subn("", result, count=1)
            if replaced != 1:
                raise ValueError(f"chart marker for {spec.slug} is not followed by its figure")
    matches = _chapter_formula_matches(result, html_mode=html_mode)
    jobs = []
    boundaries = _SEMANTIC_HTML_BOUNDARIES if html_mode else _SEMANTIC_MARKDOWN_BOUNDARIES
    for spec in chapter5_chart_specs():
        end = matches[spec.formula_numbers[-1] - 1].end()
        boundary_rule = boundaries.get(spec.slug)
        if boundary_rule is not None:
            boundary, insert_after = boundary_rule
            insertion = result.find(boundary, end)
            if insertion < 0:
                raise ValueError(f"missing semantic boundary for {spec.slug}: {boundary}")
            if insert_after:
                insertion += len(boundary)
        elif html_mode:
            insertion = result.find("</p>", end)
            if insertion < 0:
                raise ValueError(f"missing formula paragraph for {spec.slug}")
            insertion += 4
        else:
            insertion = result.find("\n", end)
            insertion = insertion + 1 if insertion >= 0 else end
        jobs.append((insertion, spec))
    # When two figures share a semantic boundary, insert the later formula
    # first so the earlier group remains first in reading order.
    for insertion, spec in sorted(jobs, key=lambda row: (row[0], row[1].formula_numbers[-1]), reverse=True):
        result = result[:insertion] + "\n" + formula_figure_markup(spec) + "\n" + result[insertion:]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", action="append", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args(argv)
    if (args.markdown is None) != (args.html is None):
        parser.error("--markdown and --html must be supplied together")
    if args.cache is not None and args.markdown is None:
        parser.error("--cache requires --markdown and --html")
    root = Path(__file__).resolve().parents[1]
    outputs = list(args.output or [root / "assets/formula-charts/chapter5", root / "html/assets/formula-charts/chapter5"])
    if args.markdown is not None:
        for linked in (args.markdown.parent / "assets/formula-charts/chapter5", args.html.parent / "assets/formula-charts/chapter5"):
            if linked.resolve() not in {path.resolve() for path in outputs}:
                outputs.append(linked)
    for output in outputs:
        generate_all(output)
    print(f"Generated 18 SVG charts in {len(outputs)} output directories.")
    if args.markdown is not None:
        markdown = inject_formula_figures(args.markdown.read_text(encoding="utf-8"), html_mode=False)
        document = inject_formula_figures(args.html.read_text(encoding="utf-8"), html_mode=True)
        serialized = None
        if args.cache is not None:
            data = json.loads(args.cache.read_text(encoding="utf-8"))
            start, end = article_inner_bounds(document)
            data["chapter5.md"] = {"hash": hashlib.md5(markdown.encode("utf-8")).hexdigest(), "content": document[start:end].strip()}
            serialized = json.dumps(data, ensure_ascii=True, indent=2) + "\n"
        args.markdown.write_text(markdown, encoding="utf-8")
        args.html.write_text(document, encoding="utf-8")
        if serialized is not None:
            args.cache.write_text(serialized, encoding="utf-8")
        print("Injected 18 chart figures and synchronized cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
