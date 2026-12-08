#!/usr/bin/env python3
"""为第六章生成可独立阅读的公式图和七道练习的答案图。"""
from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import math
import re
from pathlib import Path

try:
    from tools.formula_chart_core import ChapterChartConfig, article_inner_bounds, formula_figure_markup as _markup, generate_all as _assets
    from tools.generate_formula_charts import BLUE, CORAL, TEAL, GOLD, PURPLE, INK, MUTED, GRID, PLOT_X, PLOT_Y, PLOT_W, PLOT_H, ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks
    from tools.generate_chapter2_formula_charts import _panel_boxes, _line_panel, _bar_panel, _flow_panel, _sample, _callout
except ModuleNotFoundError:
    from formula_chart_core import ChapterChartConfig, article_inner_bounds, formula_figure_markup as _markup, generate_all as _assets
    from generate_formula_charts import BLUE, CORAL, TEAL, GOLD, PURPLE, INK, MUTED, GRID, PLOT_X, PLOT_Y, PLOT_W, PLOT_H, ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks
    from generate_chapter2_formula_charts import _panel_boxes, _line_panel, _bar_panel, _flow_panel, _sample, _callout


DISPLAY_FORMULA_SIGNATURES = (
    r"P(X = k)", r"S_0", r"P_{eff}", r"p(n)", r"k =", r"U_{switch}",
    r"U_{continue}", r"P_i", r"P(r)", r"w_{adj}", r"E[X]", r"E[X_{pity}]",
    r"Var(X)", r"\sigma", "幸运值", r"E[X]", r"p(n)", r"E[X_{pity}]", r"E[UP]",
)

FORMULA_DETAILS = {
    1: ("首次成功概率", "P(X=k)=(1−p)^(k−1)p", "先失败k−1次，再在第k次成功；不是累计概率"),
    2: ("PRD长期触发率", "P=1/ΣSₙ；hₙ=min(nC,1)", "红虚线是长期P，蓝实线是条件hₙ；S₀=1，Sₙ为前n次全失败概率"),
    3: ("硬保底综合概率", "P有效=p/[1−(1−p)^N]", "第N抽必出；长期触发率等于一个周期期望的倒数"),
    4: ("软保底单抽率", "p(n)=分段递增并封顶1", "图示前50抽1%，51抽起递增，第90抽必出"),
    5: ("软保底斜率", "k=(1−p₀)/(N−n₀)", "决定左图斜率；右图是按逐抽概率推算的分布"),
    6: ("切池未来效用", "U切=P_BV_B−mc−K", "只比较未来m抽；过去已花费不再单边扣减"),
    7: ("留池未来效用", "U留=P_AV_A−mc", "概率要以继承状态n为条件；价值需先统一单位"),
    8: ("权重归一", "Pᵢ=wᵢ/Σwⱼ", "权重不是百分比；所有权重必须非负且总和大于0"),
    9: ("稀有度幂律", "P(r)=kr^(−α)", "k=1/Σr^(−α)；这里只是可选分布，不是必然规律"),
    10: ("智能掉落权重", "w调=w基(1+β×相关性)", "调完权重还要归一；权重翻倍不等于概率翻倍"),
    11: ("无保底平均等待", "E[X]=1/p", "平均50抽不代表每个人在第50抽前都能获得"),
    12: ("硬保底平均等待", "E=Σk·P(X=k)", "第N抽的概率质量包含此前全部失败的玩家"),
    13: ("等待次数方差", "Var(X)=(1−p)/p²", "单位抽²；只作背景统计，图中柱子画的是分位数"),
    14: ("等待次数标准差", "σ=√(1−p)/p", "单位抽；不把标准差当作下面的分位数"),
    15: ("幸运值示意", "L=max(0,100−50x/E)", "这是人为分数，不是超过多少玩家的百分位"),
    16: ("几何分布回顾", "E=1/p；Var=(1−p)/p²", "期望管平均；方差管分散；两者都不是保底线"),
    17: ("PRD递增回顾", "p(n)=min(Cn,1)", "n从1开始；一次成功后，下次重回C"),
    18: ("硬保底期望回顾", "E=[1−(1−p)^N]/p", "与正文加权求和等价；仅限第N抽硬保底模型"),
    19: ("指定UP期望", "E目标=(2−r)E五星", "仅适用于一次非目标后，下次五星必为指定目标"),
}

# slug、公式号、标题、参数、读图指引、结论。各图的参数可脱离正文复算。
SPEC_ROWS = (
    ("geometric-first-success", (1,), "每次2%，为什么有人很久不中", "独立抽取，p=2%；左图看第一次，右图看累计。", "左图横轴是第一次成功的抽数；右图向上读截至该抽已有多少人成功。", "100抽内成功率约86.74%；平均50抽，仍有约13.26%的人100抽全失败。"),
    ("prd-hazard-reset", (2,), "PRD把坏运气变成逐渐提高的机会", "C=0.0322；长期触发率约15%，第32次强制成功。", "蓝线是连续失败后下一次的机会；成功后回到起点，不能继续沿线往右。", "长期概率是1÷平均等待；把首次成功的全部概率相加只会得到1。"),
    ("hard-pity-effective-rate", (3,), "保底也会改变长期出货率", "基础概率p=1%；比较不同的硬保底上限N。", "横轴越小表示保底越早；蓝线是含保底的长期概率，虚线是基础1%。", "90抽硬保底时平均59.53抽一件，综合概率约1.680%；不是基础概率加一个固定补丁。"),
    ("soft-pity-hazard", (4, 5), "软保底：下一抽机会怎样变大", "p₀=1%，前50抽不变，90抽硬保底；k=2.475个百分点/抽。", "左图是本次单抽率；右图是第一次成功的位置，二者不是同一条概率曲线。", "高单抽率不等于很多玩家会等到那里：前面已经成功的人会离开本轮。"),
    ("carryover-future-choice", (6, 7), "切换卡池，要比较未来的选择", "教学例：未来20抽，P_A=P_B=0.6，V_A=80，c=1，切池成本K=5。", "横轴改变B池目标价值；蓝线是切池效用，红虚线是留池效用。n×c只是历史投入参考，不是可提现余额。", "过去的投入属于沉没成本；继承进度通过未来成功概率影响选择，不应只在切池时扣掉。"),
    ("weighted-drop-pool", (8,), "权重像抽签纸条，先合计再分份", "A、B、C权重为1、3、6；补充示例：A权重按e^(−0.1t)衰减。", "左边三根柱合计100%；右边显示A权重衰减后，归一化概率怎样变化。", "只改变一件物品的权重，会同时改变全池其他物品的概率。"),
    ("rarity-power-law", (9,), "稀有度分布必须先归一", "稀有度r=1到4；比较α=1与α=2，每条线的四项概率合计100%。", "横轴越往右，稀有度编号越高；更大的α让高编号物品更难获得。", "幂律是教学选择；真正的稀有度结构仍需由体验目标决定。"),
    ("smart-loot-normalization", (10,), "智能掉落调的是权重，不是直接加概率", "目标物基础权重10，其他物总权重30；相关性=1，β从0到3。", "左图看目标权重，右图看重新除以全池权重后的实际概率。", "β=1时权重从10到20，但获得率只从25%到40%，并不是50%。"),
    ("expected-wait-comparison", (11, 12), "平均等待与保底上限是两回事", "左图无保底；右图固定p=1%，比较20到160抽硬保底。", "纵轴都是平均抽数；硬保底线只限制最坏情况，不要求所有人抽满。", "p=1%、N=90时平均59.53抽；无保底平均100抽，且没有确定的最大等待。"),
    ("spread-and-quantiles", (13, 14), "用分位数看见平均值后面的人", "独立抽取p=2%；均值50抽，方差2450抽²，标准差约49.50抽。", "柱子表示25%、50%、75%、95%的玩家各需多少抽以内获得第一件。", "中位数35抽，95%分位数149抽；5%的人仍会更晚，分位数也不是硬保底。"),
    ("luck-score-proxy", (15,), "幸运分只是换一种方式写抽数", "固定期望E=50抽；实际抽数x从1到150。", "同一条线把实际抽数映射为0到100之间的分数；没有使用全服分布。", "得到85分不代表超过85%的玩家，也不能由这个分数推算真实排名。"),
    ("summary-geometric", (16,), "概率越低，等待也更分散", "独立抽取；基础概率从1%提高到10%。", "左图是平均等待，右图是标准差；两种指标使用相同的概率横轴。", "提高概率通常同时缩短平均等待与长尾；仅看平均数仍看不见具体玩家。"),
    ("summary-prd", (17,), "PRD成功后，计数一定要清零", "C=0.1的教学序列：第3次成功，下一轮第4次成功。", "横轴是全程尝试次序；每次成功后，下一点从10%重新开始。", "图中成功位置是用于说明重置的示例，不是每个人都能复现的结果。"),
    ("summary-hard-pity", (18,), "算保底期望，要加上最后一抽的人", "p=1%，第90抽硬保底；全部首次成功概率合计100%。", "前89根柱是自然成功，第90根柱接住此前一直失败的人；圆点可查数值。", "90抽这一柱约40.88%，不能只计第90抽自然成功的0.41%。"),
    ("target-up-guarantee", (19,), "出五星，不等于拿到指定角色", "单个五星平均60抽；首次指定目标率r=37.5%，错一次后下个五星必为目标。", "左边分两条路径；右边改变首次目标率，观察平均要等多少抽。", "期望为(2−r)×60=97.5抽；最坏上限还要另用五星硬保底次数计算。"),
)

EXERCISE_ROWS = (
    ("exercise-6-1", "练习6.1：平均与长尾一起看", "独立抽取p=2%，无保底；核对50抽均值、100抽成功率和200抽未成功率。", "左图沿横轴读累计成功率；右图把仍未成功的人单独放大看。", "平均50抽；100抽内成功86.74%；200抽仍未成功1.76%。", "答案核对 ：E=50；F(100)=86.74%；S(200)=1.76%"),
    ("exercise-6-2", "练习6.2：第31次还差一点", "按题目四舍五入常数C=0.0322计算；n从1开始。", "观察蓝线靠近100%的部分；第31次是99.82%，第32次才封顶100%。", "最多32次；第5次的条件触发率是16.1%，不是前5次累计触发率。", "答案核对 ：ceil(1/0.0322)=32；5C=16.1%"),
    ("exercise-6-3", "练习6.3：90抽保底的平均是59.53", "基础p=1%，第90抽必出；对比无保底均值100抽。", "左图看每个首次成功位置；右图比较平均等待，区分平均和最大值。", "正确期望59.53抽，比100抽减少40.47%；第90抽仍有40.88%的概率质量。", "答案核对 ：E=(1−0.99⁹⁰)/0.01≈59.53抽"),
    ("exercise-6-4", "练习6.4：180抽保证指定目标", "基础五星0.6%，UP合计75%；无保证时单抽A=0.6%×75%÷2=0.225%。", "把每次五星当作一个阶段：一次非目标后，第二次五星必须是预选目标。", "错一次后保证目标：最多180抽；若允许错两次，则是270抽，无法满足题目。", "答案核对 ：允许1次非目标；(1+1)×90=180抽"),
    ("exercise-6-5", "练习6.5：最优方案取决于约束", "题设收入为100、130、140、120万；软保底统一乘1.2，仅按题设计算。", "每根柱对应一种硬保底上限；先看收入最高，再看是否有玩家等待限制。", "只看题设收入，150抽对应168万最高；若另加N≤120，则选120抽、156万。", "答案核对 ：无等待约束选150；限制N≤120才选120"),
    ("exercise-6-6", "练习6.6：公开收益规则与误伤边界", "教学累计奖励：前10次×1，11至30次×0.5，之后×0.1；每次基础1单位。", "左图比较正常30次与高频100次；右图是复核流程，风险信号不等于作弊结论。", "30次得20单位，100次得27单位；收益递减只能降低单账号产出，不能证明防住多账号。", "答案核对 ：奖励规则公开；异常证据→人工复核→申诉"),
    ("exercise-6-7", "练习6.7：收入目标要和体验分开验证", "教学对照：6星前79抽固定1.5%，第80抽必出；首目标率70%，错一次后保证目标。", "左图核算月收入；右图只看硬保底对照，未计软保底与活动；收入与体验需要独立验收。", "100万×8%×125元=1000万元；概率参数本身不能保证付费率、客单价或口碑。", "答案核对 ：1000万收入是输入假设；目标最多160抽"),
)

COLORS = (BLUE, CORAL, TEAL, GOLD)
INTERACTIVE_TOOLTIP_SLUGS = frozenset(row[0] for row in SPEC_ROWS + EXERCISE_ROWS)
RENDERER_REGISTRY = {slug: "chapter6" for slug in INTERACTIVE_TOOLTIP_SLUGS}
GUIDE_STYLES = {row[0]: tuple(("line", COLORS[i], "7 4" if i else None) for i, _ in enumerate(row[1])) for row in SPEC_ROWS}
GUIDE_STYLES["prd-hazard-reset"] = (("line", CORAL, "7 4"),)
GUIDE_STYLES["expected-wait-comparison"] = (("line", BLUE, None), ("line", CORAL, None))
GUIDE_STYLES["soft-pity-hazard"] = (("line", BLUE, None), ("none", MUTED, None))
GUIDE_STYLES["spread-and-quantiles"] = (("none", MUTED, None), ("none", MUTED, None))


def chapter6_formula_specs() -> list[ChartSpec]:
    result = []
    for slug, numbers, title, caption, reading, insight in SPEC_ROWS:
        guides = tuple(FormulaGuide(n, FORMULA_DETAILS[n][1], FORMULA_DETAILS[n][2], name=FORMULA_DETAILS[n][0], series=GUIDE_STYLES[slug][i][0], color=GUIDE_STYLES[slug][i][1], dash=GUIDE_STYLES[slug][i][2]) for i, n in enumerate(numbers))
        result.append(ChartSpec(slug, numbers, title, caption + "；" + insight, caption, insight, guides, reading))
    return result


def chapter6_exercise_specs() -> list[ChartSpec]:
    return [ChartSpec(slug, (), title, caption + "；" + insight, caption, insight, (), reading)
            for slug, title, caption, reading, insight, _guide in EXERCISE_ROWS]


def chapter6_chart_specs() -> list[ChartSpec]:
    return chapter6_formula_specs() + chapter6_exercise_specs()


def _probability(value: float, *, positive: bool = False) -> float:
    if not math.isfinite(value) or not 0 <= value <= 1 or (positive and value == 0):
        raise ValueError("probability must be in (0,1]" if positive else "probability must be in [0,1]")
    return value


def _count(value: int, *, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"count must be an integer >= {minimum}")
    return value


def geometric_survival(p: float, n: int) -> float:
    return (1 - _probability(p)) ** _count(n, minimum=0)


def geometric_cdf(p: float, n: int) -> float:
    return 1 - geometric_survival(p, n)


def geometric_moments(p: float) -> tuple[float, float]:
    p = _probability(p, positive=True)
    return 1 / p, (1 - p) / p**2


def geometric_quantile(p: float, q: float) -> int:
    p, q = _probability(p, positive=True), _probability(q, positive=True)
    if p == 1:
        return 1
    if q == 1:
        raise ValueError("an unbounded geometric distribution has no finite 100% quantile")
    return math.ceil(math.log1p(-q) / math.log1p(-p))


def hazard_pmf(hazards: list[float]) -> list[float]:
    survivor, result = 1.0, []
    for hazard in hazards:
        hazard = _probability(hazard)
        result.append(survivor * hazard)
        survivor *= 1 - hazard
    return result


def distribution_mean(pmf: list[float]) -> float:
    if not pmf or not math.isclose(sum(pmf), 1, abs_tol=1e-9):
        raise ValueError("a complete probability mass distribution is required")
    for mass in pmf:
        _probability(mass)
    return sum(k * mass for k, mass in enumerate(pmf, 1))


def hard_pity_pmf(p: float, maximum: int) -> list[float]:
    return hazard_pmf([_probability(p)] * (_count(maximum) - 1) + [1])


def hard_pity_mean(p: float, maximum: int) -> float:
    p, maximum = _probability(p), _count(maximum)
    if p == 0:
        return float(maximum)
    return (1 - (1 - p)**maximum) / p


def effective_rate(p: float, maximum: int) -> float:
    return 1 / hard_pity_mean(p, maximum)


def prd_hazard(c: float, attempt: int) -> float:
    return min(_probability(c, positive=True) * _count(attempt), 1)


def prd_pmf(c: float) -> list[float]:
    c = _probability(c, positive=True)
    if c < 1e-5:
        raise ValueError("chart example C must be at least 0.00001")
    return hazard_pmf([prd_hazard(c, n) for n in range(1, math.ceil(1 / c) + 1)])


def prd_rate(c: float) -> float:
    return 1 / distribution_mean(prd_pmf(c))


def soft_pity_hazards(p: float, start: int, maximum: int) -> list[float]:
    p, start, maximum = _probability(p), _count(start, minimum=0), _count(maximum)
    if start >= maximum:
        raise ValueError("soft pity start must precede hard pity")
    slope = (1 - p) / (maximum - start)
    return [p if n <= start else min(1, p + slope * (n - start)) for n in range(1, maximum)] + [1]


def target_mean(five_star_mean: float, first_target_rate: float) -> float:
    if not math.isfinite(five_star_mean) or five_star_mean < 1:
        raise ValueError("mean waiting time must be finite and at least one")
    return (2 - _probability(first_target_rate)) * five_star_mean


def target_worst_case(maximum: int, permitted_misses: int) -> int:
    return _count(maximum) * (_count(permitted_misses, minimum=0) + 1)


def normalize_weights(weights: list[float]) -> list[float]:
    if not weights or any(not math.isfinite(w) or w < 0 for w in weights) or sum(weights) <= 0:
        raise ValueError("nonnegative weights with a positive total are required")
    return [w / sum(weights) for w in weights]


def rarity_probabilities(levels: int, alpha: float) -> list[float]:
    if not math.isfinite(alpha) or alpha < 0:
        raise ValueError("alpha must be nonnegative")
    return normalize_weights([r**(-alpha) for r in range(1, _count(levels) + 1)])


def adjusted_weight(base: float, beta: float, relevance: float) -> float:
    if not all(math.isfinite(v) and v >= 0 for v in (base, beta)):
        raise ValueError("weight and beta must be nonnegative")
    return base * (1 + beta * _probability(relevance))


def luck_score(actual: float, expected: float) -> float:
    if actual < 0 or expected <= 0 or not all(math.isfinite(v) for v in (actual, expected)):
        raise ValueError("valid actual and expected counts are required")
    return max(0, 100 - actual / expected * 50)


def reward_total(attempts: int, full_count: int, middle: float, late: float) -> float:
    attempts, full_count = _count(attempts, minimum=0), _count(full_count, minimum=0)
    if full_count > 30:
        raise ValueError("full reward threshold cannot exceed 30")
    return min(attempts, full_count) + max(0, min(attempts, 30) - full_count) * _probability(middle) + max(0, attempts - 30) * _probability(late)


def revenue(mau: float, payer_rate: float, arppu: float) -> float:
    if not all(math.isfinite(v) and v >= 0 for v in (mau, arppu)):
        raise ValueError("MAU and ARPPU must be finite and nonnegative")
    return mau * _probability(payer_rate) * arppu


class Chapter6Canvas(SvgCanvas):
    """Use the established surface, with a readable 11px floor for this chapter."""

    def _text(self, *args, **kwargs):
        kwargs['size'] = max(11, kwargs.get('size', 12))
        return super()._text(*args, **kwargs)

    def _render_formula_guides(self):
        if self.spec.formula_guides:
            super()._render_formula_guides()
            return
        row = next(row for row in EXERCISE_ROWS if row[0] == self.spec.slug)
        self._rect(42, 110, 876, 106, fill="#FFFFFF", stroke=GRID, radius=12)
        self._text(58, 132, "先看题目：参数、规则和答案在同一张图里", size=12, weight=750, fill=INK)
        self._text(902, 132, "○ 悬浮 / Tab / 轻点圆点看说明", size=11, fill=MUTED, anchor="end")
        self._rect(58, 146, 844, 52, fill="#F7FAFE", stroke=GRID, radius=8)
        self._text(72, 177, row[-1], size=13, weight=700, fill=INK)

    def document(self):
        result = super().document()
        if self.spec.slug.startswith("exercise-"):
            result = result.replace('>公式 </text>', '>习题 ' + self.spec.slug.removeprefix('exercise-').replace('-', '.') + '</text>')
        return result


def _pmf_panel(canvas, box, title, pmf, *, color=BLUE):
    panel_start = len(canvas.elements)
    sx, sy = _line_panel(canvas, box, title, [("首次成功概率", color, None, [(i, p * 100) for i, p in enumerate(pmf, 1)])],
                         x_range=(1, len(pmf)), y_range=(0, max(pmf) * 112), x_label="首次成功的抽数", y_label="玩家占比%")
    # A mass function is discrete: use stems rather than connect neighboring outcomes.
    canvas.elements[panel_start:] = [element for element in canvas.elements[panel_start:] if '<polyline ' not in element]
    for n, mass in enumerate(pmf, 1):
        canvas._line(sx(n), sy(0), sx(n), sy(mass * 100), stroke=color, width=2.5)
    return sx, sy


def _bars(canvas, box, title, labels, values, *, colors=(BLUE,)):
    _bar_panel(canvas, box, title, labels, values, colors=colors)
    x, y, width, height = box
    canvas._text(x + width - 10, y + height - 6, "对照方案", size=11, anchor="end", data_role="x-axis-title")
    maximum = max(values) * 1.12 or 1
    left, right, bottom, top = x + 30, x + width - 10, y + height - 30, y + 30
    return lambda i: left + (right - left) * (i + .5) / len(values), lambda v: bottom - v / maximum * (bottom - top)


def _up_branch(canvas, box):
    x,y,w,h=box
    canvas._rect(x,y,w,h,fill="#FBFDFF",stroke=GRID,radius=9)
    canvas._text(x+10,y+18,"第一次五星出现后，分成两条路径",size=11,weight=750,fill=INK,data_role="panel-title")
    left=x+15
    right=x+w-155
    mid=y+h/2
    canvas._rect(left,mid-25,95,50,fill="#EEF5FF",stroke=GRID,radius=8)
    canvas._text(left+47.5,mid-4,"首个五星",size=12,anchor="middle",fill=INK)
    canvas._text(left+47.5,mid+15,"平均60抽",size=11,anchor="middle",fill=MUTED)
    for offset,label,value,extra,color in ((-57,"37.5% 是目标","本轮结束","",BLUE),(57,"62.5% 非目标","平均再等60抽","下个五星必为目标",CORAL)):
        cy=mid+offset
        canvas._line(left+95,mid,right-10,cy,stroke=color,width=1.5)
        canvas._text(right-10,cy+4,"→",size=13,anchor="end",fill=color)
        canvas._rect(right,cy-33,140,66,fill="#F7FAFE",stroke=GRID,radius=8)
        canvas._text(right+70,cy-13,label,size=11,anchor="middle",fill=INK)
        canvas._text(right+70,cy+5,value,size=11,anchor="middle",fill=MUTED)
        if extra:
            canvas._text(right+70,cy+23,extra,size=11,anchor="middle",fill=MUTED)


def render_chapter6_chart(spec: ChartSpec) -> str:
    c = Chapter6Canvas(spec, chapter_label="CHAPTER 06", interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)
    slug = spec.slug
    boxes = _panel_boxes(2)
    one = _panel_boxes(1)[0]

    def line(box, title, series, xlabel, ylabel, yrange=None):
        if yrange is None:
            values=[point[1] for _label,_color,_dash,points in series for point in points]
            low,high=min(values),max(values)
            padding=max(high-low,abs(high))*.20 or 1
            yrange=(min(0,low)-padding if low < 0 else 0,high+padding)
        return _line_panel(c, box, title, series, x_label=xlabel, y_label=ylabel, y_range=yrange)

    def curve(label, color, function, start, end, count=41, dash=None):
        return label, color, dash, _sample(start, end, count, function)

    def mark(point, text, box=one, color=BLUE, label_offset=95):
        _callout(c, point, (box[0] + 55, box[1] + label_offset), text, color=color)

    if slug in {"geometric-first-success", "exercise-6-1"}:
        if slug == "geometric-first-success":
            line(boxes[0], "公式1 · 第k抽才首次成功", [("首次成功", BLUE, None, [(n, .98**(n-1)*2) for n in range(1, 201)])], "第k抽", "概率%")
            sx, sy = line(boxes[1], "由公式1累加 · 截至n抽已成功", [("累计成功", CORAL, None, [(n, geometric_cdf(.02,n)*100) for n in range(201)])], "累计抽数n", "累计概率%", (0, 100))
            mark((sx(100), sy(geometric_cdf(.02,100)*100)), "100抽：约86.74%已成功", boxes[1], CORAL)
        else:
            sx, sy = line(boxes[0], "100抽不是人人都会成功", [("累计成功率", BLUE, None, [(n, geometric_cdf(.02,n)*100) for n in range(201)])], "累计抽数n", "成功概率%", (0,100))
            _bars(c, boxes[1], "仍未成功的玩家占比%", ["100抽后", "200抽后"], [13.26,1.76], colors=(CORAL,CORAL))
            mark((sx(100),sy(86.738)),"100人中平均仍约13人没出SSR",boxes[0])
    elif slug in {"prd-hazard-reset", "exercise-6-2"}:
        sx, sy = line(boxes[0], "失败次数累积 · 下次机会增加", [("PRD条件概率",BLUE,None,[(n,prd_hazard(.0322,n)*100) for n in range(1,33)]),("长期名义15%",CORAL,"7 4",[(1,15),(32,15)])], "本轮第n次尝试", "本次概率%", (0,100))
        _flow_panel(c,boxes[1],"每次成功都结束一轮",[("起点","3.22%"),("再失败","6.44%"),("出成功","本轮结束"),("下一次","3.22%")])
        mark((sx(31),sy(99.82)),"第31次99.82%，不是100%；第32次才必出",boxes[0])
    elif slug == "hard-pity-effective-rate":
        sx, sy = line(one,"公式3 · 第N抽必出，成功重置",[curve("含保底综合概率",BLUE,lambda n:effective_rate(.01,round(n))*100,20,160,141),curve("基础概率1%",CORAL,lambda n:1,20,160,dash="7 4")],"硬保底上限N / 抽","长期概率%")
        mark((sx(90),sy(effective_rate(.01,90)*100)),"N=90：平均59.53抽，综合概率1.680%")
    elif slug == "soft-pity-hazard":
        h = soft_pity_hazards(.01,50,90)
        sx,sy=line(boxes[0],"公式4 · 条件单抽率；公式5定斜率",[("条件单抽率",BLUE,None,[(n,v*100) for n,v in enumerate(h,1)])],"本轮第n抽","本次概率%",(0,100))
        _pmf_panel(c,boxes[1],"由逐抽概率计算 · 首次成功分布",hazard_pmf(h),color=CORAL)
        mark((sx(51),sy(h[50]*100)),"第51抽3.475%；失败才走到下一点",boxes[0])
    elif slug == "carryover-future-choice":
        sx,sy=line(one,"公式6与7 · 全部价值统一为效用点",[curve("公式6 · 切换B池",BLUE,lambda vb:.6*vb-25,40,140),curve("公式7 · 继续A池",CORAL,lambda vb:28,40,140,dash="7 4")],"B池目标价值V_B","未来净效用")
        mark((sx(88.3333),sy(28)),"B价值约88.33时，两种选择未来效用相同")
    elif slug == "weighted-drop-pool":
        _bars(c,boxes[0],"公式8 · 权重1、3、6 → 获得率%",["A","B","C"],[10,30,60],colors=(BLUE,TEAL,GOLD))
        sx,sy=line(boxes[1],"补充 · A权重衰减；B+C始终为9",[curve("A实际概率%",BLUE,lambda t:100*math.exp(-.1*t)/(9+math.exp(-.1*t)),0,30)],"时间t / 天","A概率%")
        mark((sx(10),sy(100*math.exp(-1)/(9+math.exp(-1)))),"第10天A概率约3.93%，不是权重36.79%",boxes[1])
    elif slug == "rarity-power-law":
        sx,sy=line(one,"公式9 · r=1最低，r=4最高",[("α=1",BLUE,None,list(enumerate([100*v for v in rarity_probabilities(4,1)],1))),("α=2",CORAL,"7 4",list(enumerate([100*v for v in rarity_probabilities(4,2)],1)))],"稀有度编号r","归一化概率%")
        mark((sx(4),sy(rarity_probabilities(4,2)[-1]*100)),"α=2：r=4概率约4.39%，四项总和100%",color=CORAL)
    elif slug == "smart-loot-normalization":
        line(boxes[0],"公式10 · 基础权重10、相关性1",[curve("调整后目标权重",BLUE,lambda b:adjusted_weight(10,b,1),0,3)],"加成系数β","目标权重")
        sx,sy=line(boxes[1],"再用公式8归一 · 其他权重30",[curve("目标获得率",BLUE,lambda b:100*adjusted_weight(10,b,1)/(30+adjusted_weight(10,b,1)),0,3)],"加成系数β","目标概率%",(0,100))
        mark((sx(1),sy(40)),"β=1：20÷(20+30)=40%",boxes[1])
    elif slug == "expected-wait-comparison":
        line(boxes[0],"公式11 · 独立抽取，没有保底",[curve("无保底平均等待",BLUE,lambda p:100/p,1,10)],"基础概率 / %","平均抽数")
        sx,sy=line(boxes[1],"公式12 · 基础概率固定1%",[curve("含保底平均等待",CORAL,lambda n:hard_pity_mean(.01,round(n)),20,160,141)],"硬保底N / 抽","平均抽数")
        mark((sx(90),sy(hard_pity_mean(.01,90))),"90是最多，59.53才是平均",boxes[1],CORAL)
    elif slug == "spread-and-quantiles":
        values=[geometric_quantile(.02,q) for q in (.25,.5,.75,.95)]
        sx,sy=_bars(c,one,"补充分位数公式：Q(q)=ceil[ln(1−q)/ln(1−p)]；p=2%",["25%玩家","50%玩家","75%玩家","95%玩家"],values)
        mark((sx(3),sy(values[-1])+12),"149抽以内约95%成功；仍有约5%更晚")
    elif slug == "luck-score-proxy":
        sx,sy=line(one,"公式15 · E=50，分数与玩家排名无关",[curve("人为幸运分",BLUE,lambda n:luck_score(n,50),1,150,150)],"实际消耗x / 抽","分数",(0,100))
        mark((sx(15),sy(85)),"15抽得到85分，但不是第85百分位")
    elif slug == "summary-geometric":
        line(boxes[0],"公式16 · 期望",[curve("平均等待",BLUE,lambda p:100/p,1,10)],"概率 / %","抽")
        sx,sy=line(boxes[1],"公式16 · 方差开平方为标准差",[curve("标准差",TEAL,lambda p:math.sqrt((1-p/100)/(p/100)**2),1,10)],"概率 / %","抽")
        mark((sx(2),sy(math.sqrt(2450))),"2%：标准差49.50抽，均值50抽",boxes[1],TEAL)
    elif slug == "summary-prd":
        points=[(i,v) for i,v in enumerate([10,20,30,10,20,30,40,10,20,30],1)]
        sx,sy=line(one,"公式17 · 已知示例成功位置为第3次、第7次",[("本次触发概率",BLUE,None,points)],"全程第几次尝试","本次概率%",(0,50))
        mark((sx(4),sy(10)),"第3次成功，所以第4次从10%重新开始")
    elif slug in {"summary-hard-pity","exercise-6-3"}:
        pmf=hard_pity_pmf(.01,90)
        box=one if slug=="summary-hard-pity" else boxes[0]
        sx,sy=_pmf_panel(c,box,"第90抽承接所有仍未成功的人",pmf)
        if slug=="exercise-6-3":
            _bars(c,boxes[1],"平均等待 / 抽",["无保底","90抽保底"],[100,59.53],colors=(CORAL,BLUE))
        mark((sx(90),sy(pmf[-1]*100)),"第90抽概率0.99⁸⁹≈40.88%",box)
    elif slug == "target-up-guarantee":
        _up_branch(c,boxes[0])
        sx,sy=line(boxes[1],"公式19 · 单五星均值固定60抽",[curve("目标平均等待",BLUE,lambda r:target_mean(60,r/100),0,100)],"首个五星是目标 / %","平均抽数")
        mark((sx(37.5),sy(97.5)),"两条路径分别平均60抽与120抽；按37.5%和62.5%加权，平均97.5抽",boxes[1])
    elif slug == "exercise-6-4":
        _flow_panel(c,boxes[0],"满足题目：一次非目标就保护",[("第1个五星","最多90抽"),("若非目标","目标锁定"),("第2个五星","必为目标")])
        sx,sy=_bars(c,boxes[1],"最坏等待 / 抽",["允许错1次","允许错2次"],[180,270],colors=(BLUE,CORAL))
        mark((sx(1),sy(270)+12),"允许错2次要等第3个五星：3×90=270",boxes[1],CORAL,label_offset=175)
    elif slug == "exercise-6-5":
        sx,sy=_bars(c,one,"题设收入×1.2 / 万元；并非真实收入预测",["90抽","120抽","150抽","180抽"],[120,156,168,144],colors=(BLUE,TEAL,GOLD,CORAL))
        mark((sx(2),sy(168)+12),"150抽收入最高；若限定最多120抽，则不合格",color=GOLD,label_offset=175)
    elif slug == "exercise-6-6":
        sx,sy=line(boxes[0],"公开日奖励系数 · 不修改公示掉率",[("累计奖励",BLUE,None,[(n,reward_total(n,10,.5,.1)) for n in range(101)])],"当天完成次数","基础奖励单位")
        _flow_panel(c,boxes[1],"行为证据只决定是否复核",[("风险信号","人工核查"),("独立证据","再作判断"),("申诉入口","纠正误伤")])
        mark((sx(100),sy(27)),"刷100次共27单位；多账号仍可能绕开",boxes[0])
    elif slug == "exercise-6-7":
        _flow_panel(c,boxes[0],"每月收入：每一步写清单位",[("月活","100万人"),("付费玩家","8万人"),("人均付费","125元"),("月收入","1000万")])
        mean=target_mean(hard_pity_mean(.015,80),.7)
        sx,sy=_bars(c,boxes[1],"仅硬保底示例 · 指定目标等待/抽",["平均","最坏上限"],[round(mean,2),160],colors=(BLUE,CORAL))
        mark((sx(1),sy(160)+12),"第一个非目标后，下一个6星必为目标；最多160抽",boxes[1],CORAL)
    else:
        raise KeyError(slug)
    if not any('data-role="x-axis-title"' in element for element in c.elements):
        c._text(PLOT_X+PLOT_W-20,PLOT_Y+PLOT_H-8,"阅读顺序 →",size=11,fill=MUTED,anchor="end",data_role="x-axis-title")
    if c.annotation_index == 0:
        raise AssertionError(f"missing interactive point for {slug}")
    return c.document()


CHAPTER_CONFIG = ChapterChartConfig("chapter6","CHAPTER 06","chapter6","chapter6.md",19,chapter6_chart_specs,render_chapter6_chart,INTERACTIVE_TOOLTIP_SLUGS)


def generate_all(output_dir: Path) -> list[Path]:
    return _assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    markup = _markup(CHAPTER_CONFIG, spec)
    if not spec.formula_numbers:
        markup = markup.replace('<span>公式图解</span>', '<span>答案图解</span>')
    return markup


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    result = document
    for spec in chapter6_chart_specs():
        marker = f'<!-- formula-chart:{spec.slug} -->'
        if result.count(marker) > 1:
            raise ValueError(f"duplicate chart marker: {spec.slug}")
        if marker in result:
            pattern = re.compile(r'\n?' + re.escape(marker) + r'\s*<figure class="formula-chart(?:\s+[^"]*)?"(?:\s|>).*?</figure>\n?', re.DOTALL)
            result, count = pattern.subn('', result, count=1)
            if count != 1:
                raise ValueError(f"chart marker has no owned figure: {spec.slug}")
    pattern = re.compile(r'\$\$(.*?)\$\$',re.DOTALL)
    matches = list(pattern.finditer(result, *article_inner_bounds(result))) if html_mode else list(pattern.finditer(result))
    if len(matches) != 19:
        raise ValueError(f"expected 19 Chapter 6 display formulas, found {len(matches)}")
    for index, (match, signature) in enumerate(zip(matches, DISPLAY_FORMULA_SIGNATURES), 1):
        if signature not in html_lib.unescape(match.group(1)):
            raise ValueError(f"Chapter 6 formula {index} signature changed")
    jobs = []
    for spec in chapter6_formula_specs():
        end = matches[spec.formula_numbers[-1]-1].end()
        if html_mode:
            close = result.find('</p>',end)
            if close < 0:
                raise ValueError(f"formula paragraph end missing: {spec.slug}")
            end = close + 4
        else:
            line_end = result.find('\n',end)
            end = line_end+1 if line_end >= 0 else end
        jobs.append((end,spec))
    for index,spec in enumerate(chapter6_exercise_specs(),1):
        anchor=result.find(f'练习6.{index}：')
        if anchor < 0:
            raise ValueError(f"missing exercise 6.{index}")
        answer_start=result.find('<details>',anchor)
        answer_end=result.find('</details>',answer_start)
        if answer_start < 0 or answer_end < 0:
            raise ValueError(f"missing collapsed answer 6.{index}")
        jobs.append((answer_end,spec))
    for index,spec in sorted(jobs,key=lambda job:job[0],reverse=True):
        result=result[:index]+'\n'+formula_figure_markup(spec)+'\n'+result[index:]
    return result


def main(argv: list[str] | None = None) -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',action='append',type=Path)
    parser.add_argument('--markdown',type=Path)
    parser.add_argument('--html',type=Path)
    parser.add_argument('--cache',type=Path)
    args=parser.parse_args(argv)
    if (args.markdown is None)!=(args.html is None):
        parser.error('--markdown and --html must be supplied together')
    if args.cache and not args.markdown:
        parser.error('--cache requires --markdown and --html')
    root=Path(__file__).resolve().parents[1]
    outputs=args.output or [root/'assets/formula-charts/chapter6',root/'html/assets/formula-charts/chapter6']
    for output in outputs:
        generate_all(output)
    print(f'Generated 22 Chapter 6 SVG charts in {len(outputs)} asset roots.')
    if args.markdown:
        markdown=inject_formula_figures(args.markdown.read_text(encoding='utf-8'),html_mode=False)
        document=inject_formula_figures(args.html.read_text(encoding='utf-8'),html_mode=True)
        args.markdown.write_text(markdown,encoding='utf-8')
        args.html.write_text(document,encoding='utf-8')
        if args.cache:
            data=json.loads(args.cache.read_text(encoding='utf-8'))
            start,end=article_inner_bounds(document)
            data['chapter6.md']={'hash':hashlib.md5(markdown.encode()).hexdigest(),'content':document[start:end].strip()}
            args.cache.write_text(json.dumps(data,ensure_ascii=True,indent=2)+'\n',encoding='utf-8')
        print('Injected 15 formula figures and 7 collapsed-answer figures.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
