#!/usr/bin/env python3
"""Generate deterministic, standalone SVG companions for Chapter 3 formulas."""

from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import math
import re
from pathlib import Path
from typing import Any

try:
    from tools.formula_chart_core import (
        ChapterChartConfig,
        article_inner_bounds,
        formula_figure_markup as _configured_figure_markup,
        generate_all as _generate_configured_assets,
    )
    from tools.generate_formula_charts import (
        BLUE,
        BLUE_TEXT,
        COLORS,
        CORAL,
        GOLD,
        GRID,
        INK,
        MUTED,
        TEAL,
        ChartSpec,
        FormulaGuide,
        SvgCanvas,
        extract_formula_blocks,
    )
    from tools.generate_chapter2_formula_charts import (
        _bar_panel,
        _callout,
        _flow_panel,
        _heatmap_panel,
        _line_panel,
        _panel_boxes,
        _sample,
        _stacked_panel,
    )
except ModuleNotFoundError:  # Direct execution: python3 tools/generate_chapter3_formula_charts.py
    from formula_chart_core import (
        ChapterChartConfig,
        article_inner_bounds,
        formula_figure_markup as _configured_figure_markup,
        generate_all as _generate_configured_assets,
    )
    from generate_formula_charts import (
        BLUE,
        BLUE_TEXT,
        COLORS,
        CORAL,
        GOLD,
        GRID,
        INK,
        MUTED,
        TEAL,
        ChartSpec,
        FormulaGuide,
        SvgCanvas,
        extract_formula_blocks,
    )
    from generate_chapter2_formula_charts import (
        _bar_panel,
        _callout,
        _flow_panel,
        _heatmap_panel,
        _line_panel,
        _panel_boxes,
        _sample,
        _stacked_panel,
    )


DISPLAY_FORMULA_SIGNATURES = (
    r"P_{rare} = P_{base} \times (1 + k",
    r"P_{rare} = P_{base} \times \alpha",
    r"Value = V_{min}",
    r"N(\mu, \sigma) - (-3\sigma)",
    r"Score = \sum_{i} W_i",
    r"Q = \max(0.5",
    r"\begin{pmatrix} ATK",
    r"P_n = P_0 + n \times C",
    r"C \approx \frac{E[P]^2}",
    r"P(n) = P_0 - k \times n",
    r"P_{min} + (P_{max}",
    r"100\% - 10\%",
    r"P_{actual}(n, f)",
    r"\sum_{k=1}^{\infty}",
    r"\sum_{k=1}^{n} k \times p",
    r"\frac{1}{p} - \frac{\delta}",
    r"Cost(n) = C_{base}",
    r"Protect(n) = \begin{cases}",
    r"E[TotalCost] = \sum",
    r"T = \frac{E[TotalCost]}",
    r"Level_{new} = \begin{cases}",
    r"Bonus(n) = \begin{cases}",
    r"R_{set} = \frac{P_{set}",
    r"Power_{total} = \sum",
    r"f(synergy) = 1 + 0.1",
    r"C_{total} = \sum",
    r"Effect_{total} = Effect_{main}",
    r"Score_{mixed} = \alpha",
    r"AffixLevel = \max",
    r"W_{actual} = W_{base}",
    r"Synergy = 1 + \sum",
    r"50\% \times 0.8",
    r"Stat_{dimensional} = Base",
    r"100 + 35",
    r"Cost_{expected} = 12.5",
    r"Score = \sum_{i} \frac{V_i}",
    r"Score = \sum_{i} W_i",
    r"P_n = P_0 + n \times C",
    r"E[Cost] = \sum",
    r"R_{set} = \frac{P_{set}",
    r"2\% + \frac{98\%}{80}",
)


FORMULA_DETAILS: dict[int, tuple[str, str, str]] = {
    1: ("线性稀有成长", "Prare=Pbase(1+k·rare)", "每升一档增加相同的基础概率份额"),
    2: ("指数稀有成长", "Prare=Pbase·alpha^rare", "每升一档按相同比例复利增长"),
    3: ("数值区间映射", "Value=Vmin+(Vmax−Vmin)·roll", "roll从0到1线性映射到词条区间"),
    4: ("截断正态Roll", "roll=clamp((N+3sigma)/(6sigma),0,1)", "原式少减mu；mu不为0时分布中心会偏移"),
    5: ("装备评分", "Score=sum Wi·Vi/Vi,max·100", "各属性先归一；权重还应明确是否总和为1"),
    6: ("品质钳制", "Q=clamp(mu+sigma·Z,0.5,1.5)", "正态尾部会被压到0.5和1.5两个边界"),
    7: ("属性相关分布", "(ATK,DEF)~N(mu,Sigma)", "rho控制攻击和防御一起升降的方向与强度"),
    8: ("PRD递增概率", "Pn=P0+nC", "连续未中后线性增加；原式没有写100%钳制"),
    9: ("PRD步长近似", "C≈E[P]^2/(1+E[P])", "用目标平均概率估算每次增加的步长"),
    10: ("线性强化率", "P(n)=P0−kn", "易理解，但高等级可能降到负概率"),
    11: ("指数强化率", "P(n)=Pmin+(Pmax−Pmin)e^(−lambda n)", "先快后慢并逐渐靠近最低成功率"),
    12: ("分段强化率", "P(n)=分阶段函数", "按原式+12为35%，+13却回升到38%"),
    13: ("失败累积保底", "Pactual=min(100%,Pbase+deltaP·f)", "每失败一次，下次成功率增加deltaP"),
    14: ("成功期望", "E=sum k·P(第k次成功)", "必须先得到每一次首次成功的概率分布"),
    15: ("硬保底期望", "E=sum kp(1−p)^(k−1)+n(1−p)^n", "正文对失败n次/第n次保底的索引表述需统一"),
    16: ("期望近似", "E≈1/p−delta/(2p^2)", "只是小步长近似，不能替代精确逐次计算"),
    17: ("强化成本", "Cost(n)=Cbase(1+alpha)^n", "等级越高，单次强化成本按比例增长"),
    18: ("保护符阶梯", "Protect(n)=0/1/2", "10级后开始消耗，15级后每次需要2张"),
    19: ("总期望成本", "E[TotalCost]=sum E[Attempts_i]·Cost(i)", "逐级把尝试次数和单次成本相乘后求和"),
    20: ("养成时间", "T=总成本/日产出·(1+重试系数)", "多货币不能直接除以一个日产出，且重试可能重复计数"),
    21: ("失败降级", "Levelnew=安全/降级/不变", "安全线以上失败可能退一级，其他情况保持"),
    22: ("套装激活", "Bonus(n)=0/B1/B1+B2/B1+B2+B3", "原式没有定义3件、5件和6件以上的结果"),
    23: ("套装收益率", "Rset=(Pset−Pindiv)/Pindiv", "衡量套装相对最优散件多出的百分比"),
    24: ("套装总强度", "Power=sum Pbase+sum Bonus·f", "基础属性与各档套装奖励共同组成总强度"),
    25: ("协同系数", "f=1+0.1·匹配属性数", "每匹配一个属性，套装奖励额外放大10%"),
    26: ("套装组合数", "Ctotal=sum_(总件数<=k) product C(nj,ij)", "<=k会把没装满栏位的组合也算进去"),
    27: ("主副套装效果", "Effect=Main+sum Sub·0.5", "副套装效果按一半计入，主套装保留完整效果"),
    28: ("混搭评分", "Scoremixed=alpha·Set+(1−alpha)·Individual", "alpha决定更偏套装还是更偏散件"),
    29: ("词缀等级", "AffixLevel=max(Drop−5,Item·0.75)", "掉落等级和物品等级两条门槛取较高者"),
    30: ("实际词缀权重", "Wactual=Wbase·fclass·fsmart·fdifficulty", "多个乘区会把职业偏好迅速放大"),
    31: ("词缀协同", "Synergy=1+sum Sij·min(1,Vi/Vref·Vj/Vref)", "若对称矩阵同时枚举i,j，会把每对协同算两次"),
    32: ("DNF强化率", "P(n)=分段概率", "从保送期进入递减期，再进入指数衰减"),
    33: ("异次元属性", "Stat=Base(1+0.15n)+Bonus(n)", "基础属性按等级放大，再叠加分段额外值"),
    34: ("异次元额外值", "Bonus(n)=分段函数", "4、8、12级附近的斜率发生改变"),
    35: ("DNF期望成本", "Costexpected=12.5·(金币+结晶)+保护券", "不同货币不可直接相加；2024价格只是历史示例"),
    36: ("圣遗物评分", "Score=sum Vi/Vmax,i·Wi·100", "归一后的有效词条按权重求和"),
    37: ("评分汇总", "Score=sum Wi(Vi/Vi,max)·100", "复用装备评分框架"),
    38: ("PRD汇总", "Pn=P0+nC", "复用逐次递增概率框架"),
    39: ("成本汇总", "E[Cost]=sum E[Ai]·Cost(i)", "复用逐级期望成本框架"),
    40: ("套装收益汇总", "Rset=(Pset−Pindiv)/Pindiv", "复用套装相对收益框架"),
    41: ("SSR递增保底", "P(n)=2%；20次后每次+1.225%", "精确期望约23.05次，不是答案声称的约48次"),
}


SPEC_ROWS: tuple[tuple[str, tuple[int, ...], str, str, str, str, str], ...] = (
    ("rarity-growth", (1, 2), "稀有度：固定加一点，还是每档乘一次", "线性与指数稀有度成长曲线对比", "Pbase=1%，k=0.5，alpha=1.6；示例只比较成长形状，不代表掉落概率建议。", "线性每档加相同量，指数每档乘相同比例；稀有档越高，两者差距越大。", "横轴是稀有度档位；沿档位向上碰线，纵轴读该档的相对出现概率。"),
    ("roll-mapping", (3, 4), "一个roll怎样变成词条数值", "0到1映射与截断正态Roll偏移问题", "数值区间取20–80；正态示例mu=1、sigma=0.2，用来暴露原式遗漏mu平移。", "公式3是清楚的线性尺子；公式4在mu不为0时会把中心推到上边界，必须先修正口径。", "左图从roll读最终词条；右图比较同一正态样本经过原式与补上mu平移后的结果。"),
    ("equipment-score", (5,), "装备评分先归一，再看每项贡献", "三项属性归一并加权后的装备评分贡献", "示例权重0.5、0.3、0.2，总和为1；实际值分别达到上限的80%、60%、90%。", "归一让不同量纲可以相加；若权重不和为1，100分就不再是自然上限。", "每个彩色块是某项属性的得分贡献；把三块相加就是总评分。"),
    ("quality-clamp", (6,), "正态品质被钳在0.5到1.5之间", "正态品质变量经过上下限钳制后的映射", "mu=1、sigma=0.25；横轴Z从−3到3，纵轴是最终品质Q。", "中段保持线性，但两端尾部都堆在边界；这会产生额外的最低档和最高档集中。", "沿Z向右看：碰到0.5或1.5后曲线变平，表示更极端的随机数也得到同一品质。"),
    ("attribute-correlation", (7,), "rho决定攻击和防御是同涨还是互补", "负相关、无相关和正相关的攻击防御关系示意", "三块面板只改变rho；中心与波动保持一致，线表示条件均值方向。", "rho>0会同时产出高攻高防，rho<0会形成攻防取舍；rho=0不代表每件都恰好居中。", "从左到右比较线的方向：向上是同涨，水平是无线性关系，向下是互补。"),
    ("prd-probability", (8, 9), "PRD把连续未中变成逐次加码", "PRD概率随失败次数递增及步长近似", "P0=5%，目标E[P]=5%，由公式9得到C约0.238个百分点；同时显示原式超过100%的区间。", "PRD能压缩长脸黑尾巴，但公式8必须再钳到100%，公式9也只是近似步长。", "横轴是已经连续失败的次数；蓝线是原式，红线是加上100%上限后的可用概率。"),
    ("enhancement-curves", (10, 11, 12), "三种强化曲线：重点看+12到+13", "线性、指数和分段强化成功率曲线", "线性P0=100%、k=5%；指数Pmin=10%、lambda=0.18；分段严格按正文原式。", "分段原式在+12为35%、+13却回升到38%，与‘随等级递减’的叙述冲突。", "先比较三条线整体形状，再悬浮+12与+13圆点核对分段曲线是否反向上升。"),
    ("pity-expectation", (13, 14, 15, 16), "保底要同时看概率、分布和期望", "失败累积、硬保底和期望近似的对比", "基础成功率10%，每败+3个百分点，最多20次；精确结果由逐次首次成功分布计算。", "保底同时提高下一次概率并截断最坏情况；正文硬保底索引和近似式都需用精确分布复核。", "左图看失败后下次概率，中图看累计成功，右图比较无保底、硬保底、失败累积和近似期望。"),
    ("upgrade-cost", (17, 18), "单次成本上升，保护符还会跳档", "强化等级的指数成本与保护符阶梯", "Cbase=100、alpha=30%；保护符严格按正文0/1/2张规则。", "高等级同时面临更贵的单次成本和更多保护符，两种消耗不能只看其中一种。", "左右横轴都是目标强化等级；左读金币类成本，右读每次需要几张保护符。"),
    ("total-cost-time", (19, 20), "从逐级尝试次数算到养成天数", "逐级期望成本累加与时间换算流程", "教学示例把所有资源先折成同一价值单位；日产出=1000价值点，不再额外乘失败重试。", "若E[Attempts]已含失败，时间公式再乘‘重试系数’会重复计数；多货币也要先分别算或统一估值。", "左图看每一级把多少成本加进总账，右图沿统一估值→日产出→天数检查单位。"),
    ("failure-penalty", (21,), "失败后去哪：安全、不变或降一级", "不同等级和失败结果下的新强化等级", "SafeLevel=10；11级以上按正文30%/40%/50%降级示例展示期望新等级。", "安全线以下不会降级；安全线以上，降级概率越高，失败带来的期望等级损失越大。", "先找旧等级，再看蓝线与红线的距离；距离就是一次失败的期望等级损失。"),
    ("set-activation", (22,), "套装公式只写了2、4、6件，其他件数没有答案", "2件4件6件套装奖励与未定义档位", "示例B1=15、B2=20、B3=30；3件、5件和6件以上按原式标为未定义。", "阶梯套装通常应在门槛之间保留上一档奖励，但正文公式没有写出这些区间。", "看有色节点的已定义奖励；空心警示点表示公式没有告诉你该件数该取多少。"),
    ("set-roi", (23,), "套装收益率把两套Build放到同一把尺子", "套装强度相对最优散件的收益率", "散件强度固定100；套装强度80–170。正文随后给出的品质判定在1.20–1.25倍区间会重叠。", "Rset=0%表示打平；正值才是套装优势。品质比1.20–1.25的重叠规则必须另定优先级。", "左图从套装强度读相对收益；右图单独检查Q散件/Q套装的两条品质规则为什么会重叠。"),
    ("set-power-synergy", (24, 25), "匹配属性越多，同一套装奖励越值钱", "套装总强度和协同系数的共同作用", "基础属性总和=100，套装奖励=40；匹配属性数0–5。", "每多一个匹配属性，奖励放大10%，但只放大奖励部分，不应重复放大基础属性。", "左图先读协同系数，右图看基础100和被协同放大的奖励怎样拼成总强度。"),
    ("combination-explosion", (26, 27), "组合数会爆炸，副套装效果却只算一半", "套装组合数量与主副套装效果流程", "每套4件、6个栏位；对比2–5套。组合式的<=6包含未装满栏位的情况。", "套装种类增加会快速放大测试空间；若只允许装满6栏，应把<=k改成=k或另加空栏定义。", "左图比较‘最多6件’和‘正好6件’组合数；右图按主套装100%、副套装50%合成效果。"),
    ("mixed-build", (28,), "alpha是一只从散件滑向套装的旋钮", "套装权重变化时混搭评分的线性变化", "套装分120、散件分100；alpha从0到1。", "alpha越高越偏套装；它只是评价偏好，不会自动处理套装门槛与属性协同。", "横轴选择alpha，向上碰线后读混搭分；0是纯散件，1是纯套装。"),
    ("affix-level-weight", (29, 30), "先决定能进池，再决定抽中权重", "词缀等级门槛与乘法权重调整", "左图固定ItemLevel=60；右图Wbase=10，分别展示职业乘区0.1、1、10。", "AffixLevel决定词缀是否有资格出现，Wactual决定入池后多容易被抽到；两步不能混为一谈。", "先读左图的资格门槛，再看右图同一基础权重被职业、智能和难度乘区放大多少。"),
    ("affix-synergy", (31,), "协同矩阵要避免把同一对算两遍", "四类词缀的两两协同系数热力图", "矩阵按对称值展示；实际求和应只取i<j或将非对角项除以2。", "若sum(i,j)同时包含(攻击,暴击)与(暴击,攻击)，总协同会被重复计算。", "找两个词缀的交叉格读取Sij；只沿上三角或下三角累加一次。"),
    ("dnf-enhancement", (32, 33, 34, 35), "DNF示例同时混合概率、属性和多种成本", "DNF强化成功率、异次元属性与期望成本", "严格按正文教学式；成本保留金币、结晶、保护券三种单位，不强行相加。", "概率高等级指数下滑；属性分段加速；期望成本必须按货币分别列，历史人民币换算不能当现行定价。", "左看成功率，中看属性构成，右看12.5次期望下三种资源各要多少。"),
    ("artifact-score", (36,), "圣遗物评分和毕业概率是两条不同的链", "有效词条评分贡献与毕业概率漏斗", "示例四项权重和为1；毕业漏斗按10%×2%×30%=0.06%，约1667次。", "评分回答‘这件有多好’，概率漏斗回答‘多久出一件’；二者不能用同一个分数替代。", "左边看现有圣遗物各项贡献，右边从主属性、副属性到强化结果逐步相乘。"),
    ("chapter-summary", (37, 38, 39, 40), "四条总公式是一张装备系统地图", "评分、随机、成本和套装收益四个环节的关系图", "四条公式重复本章核心框架，不重复虚构新参数曲线。", "一件装备从随机生成开始，经评分与强化成本筛选，最后用套装收益决定是否进入Build。", "沿箭头读：生成概率→属性评分→强化成本→套装相对收益；每一步回答不同问题。"),
    ("exercise-ssr-pity", (41,), "这条SSR曲线的期望是23.05次，不是48次", "练习3.5递增SSR概率与累计获得概率", "前20次2%，21–100次每次增加1.225个百分点；使用精确首次成功分布。", "精确期望约23.05次，40次内已约97.51%；在前99次概率至少2%且第100次必中的条件下，期望最多也只有43.37次。", "左图读每一抽的成功率，右图读到该抽为止至少获得一次的概率；悬浮关键点核对答案。"),
)


GUIDE_STYLES: dict[str, tuple[tuple[str, str, str | None], ...]] = {
    "rarity-growth": (("line", BLUE, None), ("line", CORAL, "10 6")),
    "roll-mapping": (("line", BLUE, None), ("line", CORAL, "10 6")),
    "equipment-score": (("component", BLUE, None),),
    "quality-clamp": (("line", BLUE, None),),
    "attribute-correlation": (("family", BLUE, None),),
    "prd-probability": (("line", BLUE, None), ("point", CORAL, None)),
    "enhancement-curves": (("line", BLUE, None), ("line", TEAL, "10 6"), ("line", CORAL, "3 5")),
    "pity-expectation": (("line", BLUE, None), ("line", TEAL, None), ("bar", CORAL, None), ("point", GOLD, None)),
    "upgrade-cost": (("line", BLUE, None), ("bar", CORAL, None)),
    "total-cost-time": (("component", BLUE, None), ("component", TEAL, None)),
    "failure-penalty": (("line", CORAL, None),),
    "set-activation": (("line", BLUE, None),),
    "set-roi": (("line", BLUE, None),),
    "set-power-synergy": (("component", BLUE, None), ("line", TEAL, None)),
    "combination-explosion": (("bar", BLUE, None), ("component", TEAL, None)),
    "mixed-build": (("line", BLUE, None),),
    "affix-level-weight": (("line", BLUE, None), ("bar", CORAL, None)),
    "affix-synergy": (("heatmap", BLUE, None),),
    "dnf-enhancement": (("line", BLUE, None), ("line", TEAL, "10 6"), ("component", GOLD, None), ("component", CORAL, None)),
    "artifact-score": (("component", BLUE, None),),
    "chapter-summary": (("component", BLUE, None), ("component", TEAL, None), ("component", CORAL, None), ("component", GOLD, None)),
    "exercise-ssr-pity": (("line", CORAL, None),),
}


INTERACTIVE_TOOLTIP_SLUGS = frozenset(
    {
        "roll-mapping",
        "prd-probability",
        "enhancement-curves",
        "pity-expectation",
        "total-cost-time",
        "failure-penalty",
        "set-activation",
        "set-roi",
        "combination-explosion",
        "affix-level-weight",
        "affix-synergy",
        "dnf-enhancement",
        "artifact-score",
        "exercise-ssr-pity",
    }
)


def _guide(slug: str, number: int, index: int) -> FormulaGuide:
    name, expression, meaning = FORMULA_DETAILS[number]
    series, color, dash = GUIDE_STYLES[slug][index]
    return FormulaGuide(number, expression, meaning, name=name, series=series, color=color, dash=dash)


def chapter3_chart_specs() -> list[ChartSpec]:
    return [
        ChartSpec(
            slug,
            numbers,
            title,
            alt,
            caption,
            insight,
            tuple(_guide(slug, number, index) for index, number in enumerate(numbers)),
            reading,
        )
        for slug, numbers, title, alt, caption, insight, reading in SPEC_ROWS
    ]


RENDERER_REGISTRY = {row[0]: "chapter3" for row in SPEC_ROWS}


def rarity_probability(base: float, rarity: float, *, linear_k: float | None = None, alpha: float | None = None) -> float:
    if (linear_k is None) == (alpha is None):
        raise ValueError("choose exactly one rarity model")
    if linear_k is not None:
        return base * (1 + linear_k * rarity)
    return base * float(alpha) ** rarity


def map_roll(v_min: float, v_max: float, roll: float) -> float:
    return v_min + (v_max - v_min) * roll


def truncated_roll_as_written(sample: float, sigma: float) -> float:
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    return min(1.0, max(0.0, (sample + 3 * sigma) / (6 * sigma)))


def truncated_roll_centered(sample: float, mu: float, sigma: float) -> float:
    if sigma <= 0:
        raise ValueError("sigma must be positive")
    return min(1.0, max(0.0, (sample - (mu - 3 * sigma)) / (6 * sigma)))


def equipment_score(values: list[float], maxima: list[float], weights: list[float]) -> float:
    if not (len(values) == len(maxima) == len(weights)):
        raise ValueError("score inputs must have the same length")
    if any(maximum <= 0 for maximum in maxima):
        raise ValueError("score maxima must be positive")
    return sum(weight * value / maximum * 100 for value, maximum, weight in zip(values, maxima, weights))


def quality_value(mu: float, sigma: float, z: float) -> float:
    return min(1.5, max(0.5, mu + sigma * z))


def prd_step(target_probability: float) -> float:
    return target_probability**2 / (1 + target_probability)


def prd_probability(p0: float, failures: int, step: float, *, clamp: bool = True) -> float:
    value = p0 + failures * step
    return min(1.0, value) if clamp else value


def linear_enhancement_probability(p0: float, k: float, level: float) -> float:
    return p0 - k * level


def exponential_enhancement_probability(p_min: float, p_max: float, decay: float, level: float) -> float:
    return p_min + (p_max - p_min) * math.exp(-decay * level)


def segmented_enhancement_probability(level: int) -> float:
    if level <= 3:
        return 1.0
    if level <= 7:
        return 1.0 - 0.1 * (level - 3)
    if level <= 12:
        return 0.6 - 0.05 * (level - 7)
    if level <= 15:
        return 0.4 - 0.02 * (level - 12)
    return max(0.1, 0.34 - 0.03 * (level - 15))


def first_success_distribution(probabilities: list[float]) -> list[float]:
    survival = 1.0
    distribution: list[float] = []
    for probability in probabilities:
        probability = min(1.0, max(0.0, probability))
        distribution.append(survival * probability)
        survival *= 1 - probability
    if survival > 1e-12:
        distribution[-1] += survival
    return distribution


def expected_attempts(probabilities: list[float]) -> float:
    return sum(index * chance for index, chance in enumerate(first_success_distribution(probabilities), 1))


def accumulated_pity_probabilities(base: float, delta: float, hard_cap: int) -> list[float]:
    if hard_cap < 1:
        raise ValueError("hard_cap must be positive")
    return [1.0 if attempt == hard_cap else min(1.0, base + delta * (attempt - 1)) for attempt in range(1, hard_cap + 1)]


def exercise_ssr_probability(attempt: int) -> float:
    if attempt <= 20:
        return 0.02
    return min(1.0, 0.02 + 0.98 / 80 * (attempt - 20))


def cumulative_success(probabilities: list[float]) -> list[float]:
    survival = 1.0
    result = []
    for probability in probabilities:
        survival *= 1 - probability
        result.append(1 - survival)
    return result


def upgrade_cost(base: float, growth: float, level: int) -> float:
    return base * (1 + growth) ** level


def protection_count(level: int) -> int:
    if level <= 10:
        return 0
    if level <= 15:
        return 1
    return 2


def set_bonus_as_written(pieces: int, b1: float, b2: float, b3: float, *, n_min: int = 2) -> float | None:
    if pieces < n_min:
        return 0.0
    if pieces == 2:
        return b1
    if pieces == 4:
        return b1 + b2
    if pieces == 6:
        return b1 + b2 + b3
    return None


def set_roi(set_power: float, individual_power: float) -> float:
    if individual_power <= 0:
        raise ValueError("individual power must be positive")
    return (set_power - individual_power) / individual_power * 100


def combination_count(set_sizes: list[int], slots: int, *, fill_exactly: bool) -> int:
    total = 0

    def visit(index: int, used: int, ways: int) -> None:
        nonlocal total
        if index == len(set_sizes):
            if used == slots or (not fill_exactly and used <= slots):
                total += ways
            return
        for count in range(min(set_sizes[index], slots - used) + 1):
            visit(index + 1, used + count, ways * math.comb(set_sizes[index], count))

    visit(0, 0, 1)
    return total


def dnf_probability(level: int) -> float:
    if level <= 3:
        return 1.0
    if level <= 10:
        return 0.95 - 0.05 * (level - 3)
    if level <= 15:
        return 0.5 * 0.8 ** (level - 10)
    return 0.1 * 0.7 ** (level - 15)


def dnf_bonus(level: int) -> float:
    if level <= 3:
        return 0.0
    if level <= 7:
        return 20 * (level - 3)
    if level <= 11:
        return 100 + 35 * (level - 7)
    return 250 + 50 * (level - 11)


def _canvas(spec: ChartSpec) -> SvgCanvas:
    return SvgCanvas(spec, chapter_label="CHAPTER 03", interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)


def render_chapter3_chart(spec: ChartSpec) -> str:
    canvas = _canvas(spec)
    slug = spec.slug

    if slug == "rarity-growth":
        box = _panel_boxes(1)[0]
        _line_panel(
            canvas,
            box,
            "基础概率1%",
            [
                ("公式1·线性", BLUE, None, [(n, rarity_probability(1, n, linear_k=0.5)) for n in range(0, 7)]),
                ("公式2·指数", CORAL, "10 6", [(n, rarity_probability(1, n, alpha=1.6)) for n in range(0, 7)]),
            ],
            x_range=(0, 6),
            y_range=(0, 18),
            x_label="稀有度档位",
            y_label="相对概率%",
        )

    elif slug == "roll-mapping":
        boxes = _panel_boxes(2)
        _line_panel(canvas, boxes[0], "roll映射到20–80", [("公式3", BLUE, None, _sample(0, 1, 41, lambda r: map_roll(20, 80, r)))], x_range=(0, 1), y_range=(15, 85), x_label="roll", y_label="词条值")
        samples = _sample(0.4, 1.6, 61, lambda x: x)
        sx, sy = _line_panel(
            canvas,
            boxes[1],
            "mu=1, sigma=0.2",
            [
                ("正文原式", CORAL, None, [(x, truncated_roll_as_written(x, 0.2)) for x, _ in samples]),
                ("补上mu平移", BLUE, "10 6", [(x, truncated_roll_centered(x, 1, 0.2)) for x, _ in samples]),
            ],
            x_range=(0.4, 1.6),
            y_range=(0, 1.05),
            x_label="正态样本N",
            y_label="roll",
        )
        _callout(canvas, (sx(1), sy(1)), (boxes[1][0] + 12, boxes[1][1] + 100), "原式把均值mu=1直接推到上限")

    elif slug == "equipment-score":
        _stacked_panel(canvas, _panel_boxes(1)[0], "得分贡献：权重×完成度×100", [("攻击40", 40, BLUE), ("暴击18", 18, CORAL), ("速度18", 18, TEAL)])

    elif slug == "quality-clamp":
        box = _panel_boxes(1)[0]
        _line_panel(canvas, box, "mu=1, sigma=0.25", [("公式6", BLUE, None, _sample(-3, 3, 100, lambda z: quality_value(1, 0.25, z)))], x_range=(-3, 3), y_range=(0.4, 1.6), x_label="标准正态Z", y_label="品质Q")

    elif slug == "attribute-correlation":
        boxes = _panel_boxes(3)
        for box, rho, color in zip(boxes, (-0.7, 0.0, 0.7), (CORAL, GOLD, BLUE)):
            _line_panel(canvas, box, f"rho={rho:+.1f}", [("条件均值", color, None, _sample(70, 130, 41, lambda atk, r=rho: 100 + r * (atk - 100)))], x_range=(70, 130), y_range=(70, 130), x_label="ATK", y_label="DEF")

    elif slug == "prd-probability":
        box = _panel_boxes(1)[0]
        step = prd_step(0.05)
        raw = [(n, prd_probability(0.05, n, step, clamp=False) * 100) for n in range(0, 501, 5)]
        usable = [(n, prd_probability(0.05, n, step, clamp=True) * 100) for n in range(0, 501, 5)]
        sx, sy = _line_panel(canvas, box, f"P0=5%，公式9给C={step*100:.3f}个百分点", [("公式8原式", CORAL, "10 6", raw), ("加100%钳制", BLUE, None, usable)], x_range=(0, 500), y_range=(0, 130), x_label="连续失败次数n", y_label="下次成功率%")
        crossing = math.ceil((1 - 0.05) / step)
        _callout(canvas, (sx(crossing), sy(100)), (sx(250), sy(118)), f"失败{crossing}次后原式超过100%")

    elif slug == "enhancement-curves":
        box = _panel_boxes(1)[0]
        levels = list(range(0, 21))
        sx, sy = _line_panel(
            canvas,
            box,
            "强化等级越高，成功率通常越低",
            [
                ("公式10·线性", BLUE, None, [(n, linear_enhancement_probability(1, 0.05, n) * 100) for n in levels]),
                ("公式11·指数", TEAL, "10 6", [(n, exponential_enhancement_probability(0.1, 1, 0.18, n) * 100) for n in levels]),
                ("公式12·分段", CORAL, "3 5", [(n, segmented_enhancement_probability(n) * 100) for n in levels]),
            ],
            x_range=(0, 20), y_range=(0, 105), x_label="强化等级+n", y_label="成功率%",
        )
        _callout(canvas, (sx(12), sy(35)), (sx(8), sy(58)), "+12=35%；下一档反而上升")
        _callout(canvas, (sx(13), sy(38)), (sx(14), sy(65)), "+13=38%：与递减目标冲突", color=GOLD)

    elif slug == "pity-expectation":
        boxes = _panel_boxes(3)
        probs = accumulated_pity_probabilities(0.1, 0.03, 20)
        cdf = cumulative_success(probs)
        _line_panel(canvas, boxes[0], "失败累积：10%起，每次+3pp", [("公式13", BLUE, None, [(f, min(100, (0.1 + 0.03 * f) * 100)) for f in range(0, 20)])], x_range=(0, 19), y_range=(0, 105), x_label="连续失败f", y_label="下次概率%")
        _line_panel(canvas, boxes[1], "到第k次已成功", [("精确CDF", TEAL, None, [(k, value * 100) for k, value in enumerate(cdf, 1)])], x_range=(1, 20), y_range=(0, 105), x_label="尝试次数k", y_label="累计%")
        exact = expected_attempts(probs)
        hard_only = expected_attempts([0.1] * 19 + [1.0])
        approximate = 1 / 0.1 - 0.03 / (2 * 0.1**2)
        _bar_panel(
            canvas,
            boxes[2],
            "期望尝试次数",
            ["无保底", "硬保底", "失败累积", "近似式"],
            [10, hard_only, exact, approximate],
            colors=(BLUE, CORAL, TEAL, GOLD),
        )
        _callout(canvas, (boxes[2][0] + boxes[2][2] * 0.86, boxes[2][1] + 155), (boxes[2][0] + 8, boxes[2][1] + 102), "近似仅作校验，最终用精确分布", color=GOLD)

    elif slug == "upgrade-cost":
        boxes = _panel_boxes(2)
        _line_panel(canvas, boxes[0], "Cbase=100，alpha=30%", [("公式17", BLUE, None, [(n, upgrade_cost(100, 0.3, n)) for n in range(0, 21)])], x_range=(0, 20), y_range=(0, 20_000), x_label="强化等级", y_label="单次成本")
        _bar_panel(canvas, boxes[1], "每次消耗保护符", [str(n) for n in (5, 10, 11, 15, 16, 20)], [protection_count(n) for n in (5, 10, 11, 15, 16, 20)], colors=(BLUE, BLUE, TEAL, TEAL, CORAL, CORAL))

    elif slug == "total-cost-time":
        boxes = _panel_boxes(2)
        per_level = [upgrade_cost(100, 0.25, n) * (1 + max(0, n - 5) * 0.12) for n in range(1, 16)]
        cumulative = []
        running = 0.0
        for value in per_level:
            running += value
            cumulative.append(running)
        sx, sy = _line_panel(canvas, boxes[0], "尝试次数已计入逐级成本", [("公式19", BLUE, None, list(zip(range(1, 16), cumulative)))], x_range=(1, 15), y_range=(0, 30_000), x_label="目标等级", y_label="累计价值")
        _flow_panel(canvas, boxes[1], "统一单位后再换算时间", [("多种资源", "分别计价"), ("统一估值", f"{running:.0f}点"), ("每日收入", "1000点/天"), ("所需时间", f"{running/1000:.1f}天")])
        _callout(canvas, (sx(15), sy(running)), (boxes[0][0] + 12, boxes[0][1] + 100), "E[Attempts]已含失败：不再乘重试系数")

    elif slug == "failure-penalty":
        box = _panel_boxes(1)[0]
        old = list(range(1, 19))
        risks = [0 if n <= 10 else (0.3 if n <= 12 else 0.4 if n <= 14 else 0.5) for n in old]
        sx, sy = _line_panel(canvas, box, "失败后的期望新等级", [("原等级", GRID, "3 5", [(n, n) for n in old]), ("按降级概率", CORAL, None, [(n, n - risk) for n, risk in zip(old, risks)])], x_range=(1, 18), y_range=(0, 19), x_label="失败前等级", y_label="期望新等级")
        _callout(canvas, (sx(11), sy(10.7)), (sx(6), sy(14)), "+11开始出现期望等级损失")

    elif slug == "set-activation":
        box = _panel_boxes(1)[0]
        sx, sy = _line_panel(canvas, box, "B1=15，B2=20，B3=30", [("n<2：奖励0", BLUE, None, [(0, 0), (1, 0)])], x_range=(0, 7), y_range=(0, 75), x_label="套装件数n", y_label="累计奖励")
        for pieces, value in ((2, 15), (4, 35), (6, 65)):
            canvas._circle(sx(pieces), sy(value), 5, fill="#FFFFFF", stroke=BLUE, stroke_width=3)
            canvas._text(sx(pieces), sy(value) - 9, f"n={pieces}：{value}", size=10, weight=700, fill=BLUE_TEXT, anchor="middle")
        for pieces, label_y in ((3, 44), (5, 58), (7, 69)):
            _callout(canvas, (sx(pieces), sy(0)), (sx(pieces - 1.2), sy(label_y)), f"n={pieces}：原式未定义", color=CORAL)

    elif slug == "set-roi":
        boxes = _panel_boxes(2)
        _line_panel(canvas, boxes[0], "最优散件强度=100", [("公式23", BLUE, None, [(value, set_roi(value, 100)) for value in range(80, 171, 2)])], x_range=(80, 170), y_range=(-25, 75), x_label="套装强度Pset", y_label="相对收益%", zero_line=True)
        sx, sy = _line_panel(
            canvas,
            boxes[1],
            "品质判定是另一组规则",
            [
                ("散件可能更优：r>1.20", CORAL, None, [(1.2, 1), (1.5, 1)]),
                ("套装明显更优：r<1.25", TEAL, "10 6", [(0.8, 2), (1.25, 2)]),
            ],
            x_range=(0.8, 1.5), y_range=(0, 3), x_label="r=Q散件/Q套装", y_label="规则",
        )
        _callout(canvas, (sx(1.225), sy(1.5)), (boxes[1][0] + 10, boxes[1][1] + 105), "1.20<r<1.25：两条规则同时成立")

    elif slug == "set-power-synergy":
        boxes = _panel_boxes(2)
        _line_panel(canvas, boxes[0], "每匹配1项，协同+0.1", [("公式25", TEAL, None, [(count, 1 + 0.1 * count) for count in range(0, 6)])], x_range=(0, 5), y_range=(0.9, 1.6), x_label="匹配属性数", y_label="协同系数")
        _stacked_panel(canvas, boxes[1], "匹配3项：100+40×1.3=152", [("基础100", 100, BLUE), ("奖励52", 52, CORAL)])

    elif slug == "combination-explosion":
        boxes = _panel_boxes(2)
        set_counts = [2, 3, 4, 5]
        at_most = [combination_count([4] * count, 6, fill_exactly=False) for count in set_counts]
        exact = [combination_count([4] * count, 6, fill_exactly=True) for count in set_counts]
        sx, sy = _line_panel(canvas, boxes[0], "每套4件，栏位k=6", [("<=6件", CORAL, "10 6", list(zip(set_counts, at_most))), ("正好6件", BLUE, None, list(zip(set_counts, exact)))], x_range=(2, 5), y_range=(0, max(at_most) * 1.05), x_label="套装种类m", y_label="组合数")
        _flow_panel(canvas, boxes[1], "主副套装效果", [("主套装", "100%"), ("副套装A", "×0.5"), ("副套装B", "×0.5"), ("合计", "相加")])
        _callout(canvas, (sx(5), sy(at_most[-1])), (boxes[0][0] + 8, boxes[0][1] + 98), "<=k把空栏组合也算进来了")

    elif slug == "mixed-build":
        box = _panel_boxes(1)[0]
        _line_panel(canvas, box, "套装120分，散件100分", [("公式28", BLUE, None, _sample(0, 1, 51, lambda alpha: alpha * 120 + (1 - alpha) * 100))], x_range=(0, 1), y_range=(98, 122), x_label="套装权重alpha", y_label="混搭评分")

    elif slug == "affix-level-weight":
        boxes = _panel_boxes(2)
        drops = list(range(1, 101))
        sx, sy = _line_panel(canvas, boxes[0], "ItemLevel=60，所以0.75×60=45", [("DropLevel−5", CORAL, "10 6", [(d, d - 5) for d in drops]), ("最终AffixLevel", BLUE, None, [(d, max(d - 5, 45)) for d in drops])], x_range=(1, 100), y_range=(-5, 100), x_label="DropLevel", y_label="词缀等级")
        _bar_panel(canvas, boxes[1], "Wbase=10，其他乘区=1", ["不相关0.1", "普通1", "本职10"], [1, 10, 100], colors=(GOLD, BLUE, CORAL))
        _callout(canvas, (sx(50), sy(45)), (boxes[0][0] + 8, boxes[0][1] + 98), "DropLevel=50时两条门槛交会")

    elif slug == "affix-synergy":
        labels = ["攻击", "暴击", "回复", "防御"]
        values = [[0, 30, 20, 5], [30, 0, 25, 5], [20, 25, 0, 10], [5, 5, 10, 0]]
        box = _panel_boxes(1)[0]
        _heatmap_panel(canvas, box, "Sij协同矩阵（示意值×100）", labels, labels, values, formula_number=31, color=BLUE, x_title="词缀j", y_title="词缀i")
        _callout(canvas, (box[0] + box[2] * 0.77, box[1] + box[3] * 0.72), (box[0] + 250, box[1] + 222), "只累加一个三角：否则(i,j)与(j,i)会重复")

    elif slug == "dnf-enhancement":
        boxes = _panel_boxes(3)
        levels = list(range(1, 21))
        sx1, sy1 = _line_panel(canvas, boxes[0], "强化成功率", [("公式32", BLUE, None, [(n, dnf_probability(n) * 100) for n in levels])], x_range=(1, 20), y_range=(0, 105), x_label="等级", y_label="%")
        _line_panel(canvas, boxes[1], "Base=100", [("基础放大", TEAL, "10 6", [(n, 100 * (1 + 0.15 * n)) for n in levels]), ("含Bonus", CORAL, None, [(n, 100 * (1 + 0.15 * n) + dnf_bonus(n)) for n in levels])], x_range=(1, 20), y_range=(0, 1_100), x_label="增幅等级", y_label="属性")
        card_x, card_y, card_width, card_height = boxes[2]
        canvas._rect(card_x, card_y, card_width, card_height, fill="#FBFDFF", stroke=GRID, radius=9)
        canvas._text(card_x + 10, card_y + 18, "12.5次期望：三种单位不能相加", size=10.5, weight=750, fill=INK)
        inner_gap = 8
        inner_width = (card_width - 28 - inner_gap * 2) / 3
        for index, (label, value) in enumerate((("金币", "1250万"), ("结晶", "1250"), ("保护券", "另计"))):
            inner_x = card_x + 14 + index * (inner_width + inner_gap)
            canvas._rect(inner_x, card_y + 96, inner_width, 64, fill="#EEF5FF", stroke="#C9DCF5", radius=8)
            canvas._text(inner_x + inner_width / 2, card_y + 120, label, size=10, weight=700, fill=BLUE_TEXT, anchor="middle")
            canvas._text(inner_x + inner_width / 2, card_y + 143, value, size=10, weight=750, fill=INK, anchor="middle")
        _callout(canvas, (sx1(12), sy1(dnf_probability(12) * 100)), (boxes[0][0] + 8, boxes[0][1] + 98), "历史教学参数，不代表现行概率")

    elif slug == "artifact-score":
        boxes = _panel_boxes(2)
        _stacked_panel(canvas, boxes[0], "有效词条评分贡献", [("暴击30", 30, BLUE), ("暴伤25", 25, CORAL), ("攻击18", 18, TEAL), ("充能10", 10, GOLD)])
        _flow_panel(canvas, boxes[1], "毕业概率漏斗", [("正确主属性", "10%"), ("4有效副词条", "2%"), ("强化理想", "30%"), ("最终", "0.06%")])
        _callout(canvas, (boxes[1][0] + boxes[1][2] - 35, boxes[1][1] + boxes[1][3] / 2), (boxes[1][0] + 10, boxes[1][1] + 98), "1/0.06%≈1667次，与约1600次同量级")

    elif slug == "chapter-summary":
        _flow_panel(canvas, _panel_boxes(1)[0], "四个问题，四条公式", [("随机", "公式38 PRD"), ("评价", "公式37 Score"), ("投入", "公式39 Cost"), ("配装", "公式40 Rset")])

    elif slug == "exercise-ssr-pity":
        boxes = _panel_boxes(2)
        probabilities = [exercise_ssr_probability(attempt) for attempt in range(1, 101)]
        cdf = cumulative_success(probabilities)
        expectation = expected_attempts(probabilities)
        sx1, sy1 = _line_panel(canvas, boxes[0], "单抽成功率", [("公式41", CORAL, None, [(n, p * 100) for n, p in enumerate(probabilities, 1)])], x_range=(1, 100), y_range=(0, 105), x_label="第n次", y_label="本次概率%")
        sx2, sy2 = _line_panel(canvas, boxes[1], "到第n次至少中一次", [("累计概率", BLUE, None, [(n, p * 100) for n, p in enumerate(cdf, 1)])], x_range=(1, 100), y_range=(0, 105), x_label="第n次", y_label="累计概率%")
        _callout(canvas, (sx1(23), sy1(exercise_ssr_probability(23) * 100)), (boxes[0][0] + 10, boxes[0][1] + 100), f"精确期望={expectation:.2f}次，不是48次")
        _callout(canvas, (sx2(40), sy2(cdf[39] * 100)), (boxes[1][0] + 10, boxes[1][1] + 100), f"40次内已中={cdf[39]*100:.2f}%")

    else:
        raise KeyError(f"no Chapter 3 renderer registered for {slug}")

    return canvas.document()


CHAPTER_CONFIG = ChapterChartConfig(
    chapter_key="chapter3",
    chapter_label="CHAPTER 03",
    asset_subdir="chapter3",
    cache_key="chapter3.md",
    expected_formula_count=41,
    specs=chapter3_chart_specs,
    renderer=render_chapter3_chart,
    interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS,
)


def generate_all(output_dir: Path) -> list[Path]:
    return _generate_configured_assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    return _configured_figure_markup(CHAPTER_CONFIG, spec)


def _chapter_formula_matches(document: str, *, html_mode: bool) -> list[re.Match[str]]:
    pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    if html_mode:
        start, end = article_inner_bounds(document)
        matches = list(pattern.finditer(document, start, end))
    else:
        matches = list(pattern.finditer(document))
    if len(matches) != CHAPTER_CONFIG.expected_formula_count:
        raise ValueError(f"expected 41 display formulas in chapter3, found {len(matches)}")
    for number, (match, signature) in enumerate(zip(matches, DISPLAY_FORMULA_SIGNATURES), 1):
        if signature not in html_lib.unescape(match.group(1)):
            raise ValueError(f"formula {number} drifted from its Chapter 3 chart mapping")
    return matches


def _replace_existing_figure(document: str, spec: ChartSpec) -> str:
    marker = f"<!-- formula-chart:{spec.slug} -->"
    count = document.count(marker)
    if count > 1:
        raise ValueError(f"duplicate formula chart marker for {spec.slug}")
    if count == 0:
        return document
    pattern = re.compile(
        rf"<!-- formula-chart:{re.escape(spec.slug)} -->\s*"
        r'<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>',
        re.DOTALL,
    )
    refreshed, replaced = pattern.subn(lambda _match: formula_figure_markup(spec), document, count=1)
    if replaced != 1:
        raise ValueError(f"formula chart marker for {spec.slug} is not followed by its figure")
    return refreshed


_SEMANTIC_HTML_BOUNDARIES = {
    "upgrade-cost": "</ul>",
    "total-cost-time": '<h3 id="344">',
    "exercise-ssr-pity": "</details>",
}

_SEMANTIC_MARKDOWN_BOUNDARIES = {
    "upgrade-cost": "\n**经济循环考虑：**",
    "total-cost-time": "\n### 3.4.4",
    "exercise-ssr-pity": "\n</details>",
}


def _remove_figure(document: str, spec: ChartSpec) -> str:
    pattern = re.compile(
        rf"\s*<!-- formula-chart:{re.escape(spec.slug)} -->\s*"
        r'<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>\s*',
        re.DOTALL,
    )
    stripped, count = pattern.subn("\n\n", document, count=1)
    if document.count(f"<!-- formula-chart:{spec.slug} -->") > 1:
        raise ValueError(f"duplicate formula chart marker for {spec.slug}")
    if f"<!-- formula-chart:{spec.slug} -->" in document and count != 1:
        raise ValueError(f"could not relocate semantic chart {spec.slug}")
    return stripped


def _insertion_point(
    document: str,
    matches: list[re.Match[str]],
    spec: ChartSpec,
    *,
    html_mode: bool,
) -> int:
    anchor_end = matches[spec.formula_numbers[-1] - 1].end()
    semantic_boundaries = _SEMANTIC_HTML_BOUNDARIES if html_mode else _SEMANTIC_MARKDOWN_BOUNDARIES
    boundary = semantic_boundaries.get(spec.slug)
    if boundary is not None:
        index = document.find(boundary, anchor_end)
        if index == -1:
            raise ValueError(f"could not find semantic boundary {boundary!r} for {spec.slug}")
        if spec.slug == "exercise-ssr-pity" or (html_mode and spec.slug == "upgrade-cost"):
            return index + len(boundary)
        return index
    if html_mode:
        paragraph_end = document.find("</p>", anchor_end)
        if paragraph_end == -1:
            raise ValueError(f"could not find formula paragraph end for {spec.slug}")
        return paragraph_end + len("</p>")
    line_end = document.find("\n", anchor_end)
    return line_end + 1 if line_end != -1 else anchor_end


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    result = document
    semantic_slugs = set(_SEMANTIC_HTML_BOUNDARIES if html_mode else _SEMANTIC_MARKDOWN_BOUNDARIES)
    for spec in chapter3_chart_specs():
        if spec.slug in semantic_slugs:
            result = _remove_figure(result, spec)
    matches = _chapter_formula_matches(result, html_mode=html_mode)
    jobs: list[tuple[int, ChartSpec]] = []
    for spec in chapter3_chart_specs():
        marker = f"<!-- formula-chart:{spec.slug} -->"
        if marker in result:
            continue
        insertion = _insertion_point(result, matches, spec, html_mode=html_mode)
        jobs.append((insertion, spec))
    for insertion, spec in sorted(jobs, key=lambda job: job[0], reverse=True):
        result = result[:insertion] + "\n" + formula_figure_markup(spec) + "\n" + result[insertion:]
    for spec in chapter3_chart_specs():
        result = _replace_existing_figure(result, spec)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", action="append", type=Path)
    parser.add_argument("--markdown", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--cache", type=Path)
    arguments = parser.parse_args(argv)
    if (arguments.markdown is None) != (arguments.html is None):
        parser.error("--markdown and --html must be supplied together")
    if arguments.cache is not None and arguments.markdown is None:
        parser.error("--cache requires --markdown and --html")

    repo_root = Path(__file__).resolve().parents[1]
    output_dirs = list(arguments.output or [
        repo_root / "assets" / "formula-charts" / "chapter3",
        repo_root / "html" / "assets" / "formula-charts" / "chapter3",
    ])
    if arguments.markdown is not None and arguments.html is not None:
        for linked in (
            arguments.markdown.parent / "assets" / "formula-charts" / "chapter3",
            arguments.html.parent / "assets" / "formula-charts" / "chapter3",
        ):
            if linked.resolve() not in {path.resolve() for path in output_dirs}:
                output_dirs.append(linked)
    for output_dir in output_dirs:
        generate_all(output_dir)
    print(f"Generated {len(chapter3_chart_specs())} SVG charts in {len(output_dirs)} output directories.")

    if arguments.markdown is not None and arguments.html is not None:
        markdown_text = arguments.markdown.read_text(encoding="utf-8")
        html_text = arguments.html.read_text(encoding="utf-8")
        injected_markdown = inject_formula_figures(markdown_text, html_mode=False)
        injected_html = inject_formula_figures(html_text, html_mode=True)
        serialized_cache = None
        if arguments.cache is not None:
            article_start, article_end = article_inner_bounds(injected_html)
            cache_data = json.loads(arguments.cache.read_text(encoding="utf-8"))
            cache_data[CHAPTER_CONFIG.cache_key] = {
                "hash": hashlib.md5(injected_markdown.encode("utf-8")).hexdigest(),
                "content": injected_html[article_start:article_end].strip(),
            }
            serialized_cache = json.dumps(cache_data, ensure_ascii=True, indent=2) + "\n"
        arguments.markdown.write_text(injected_markdown, encoding="utf-8")
        arguments.html.write_text(injected_html, encoding="utf-8")
        if arguments.cache is not None and serialized_cache is not None:
            arguments.cache.write_text(serialized_cache, encoding="utf-8")
        print(f"Injected {len(chapter3_chart_specs())} chart figures and synchronized cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
