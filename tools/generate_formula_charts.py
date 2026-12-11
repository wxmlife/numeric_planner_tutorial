#!/usr/bin/env python3
"""Generate deterministic SVG companions for the chapter 1 formulas."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import re
from dataclasses import dataclass, replace
from pathlib import Path

try:
    from tools.formula_chart_core import ChapterChartConfig, generate_all as _generate_configured_assets
except ModuleNotFoundError:  # Direct execution: python tools/generate_formula_charts.py
    from formula_chart_core import ChapterChartConfig, generate_all as _generate_configured_assets


@dataclass(frozen=True)
class FormulaGuide:
    """A visible, plain-language mapping from one formula to its chart mark."""

    number: int
    expression: str
    meaning: str
    name: str = ""
    series: str = "line"
    color: str | None = None
    dash: str | None = None


@dataclass(frozen=True)
class ChartSpec:
    slug: str
    formula_numbers: tuple[int, ...]
    title: str
    alt: str
    caption: str
    insight: str
    formula_guides: tuple[FormulaGuide, ...] = ()
    reading: str = ""


def extract_formula_blocks(markdown: str) -> list[str]:
    """Return non-overlapping display-math blocks without their delimiters."""
    return [match.strip() for match in re.findall(r"\$\$(.*?)\$\$", markdown, re.DOTALL)]


def article_inner_bounds(document: str) -> tuple[int, int]:
    """Return the inner bounds of the first article, including attributed tags."""
    article_open = re.search(r"<article\b[^>]*>", document, re.IGNORECASE)
    if article_open is None:
        raise ValueError("chapter HTML is missing its article boundary")
    article_close = re.search(r"</article\s*>", document[article_open.end() :], re.IGNORECASE)
    if article_close is None:
        raise ValueError("chapter HTML is missing its article boundary")
    return article_open.end(), article_open.end() + article_close.start()


def damage_models(atk: float, defense: float, min_damage: float) -> dict[str, float]:
    """Evaluate the three defense models compared in section 1.1.1."""
    return {
        "subtractive": atk - defense,
        "protected": max(atk - defense, min_damage),
        "multiplicative": atk * 100 / (100 + defense),
    }


def armor_damage_multiplier(armor: float) -> float:
    """Evaluate the positive/negative armor multiplier from formula 5."""
    if armor >= 0:
        return 100 / (100 + armor)
    return 2 - 100 / (100 - armor)


def level_scaled_damage_reduction(
    armor: float,
    scale_constant: float,
    attacker_level: float,
) -> float:
    """Evaluate the level-scaled armor reduction from formula 6."""
    return armor / (armor + scale_constant * attacker_level)


def expected_damage_multiplier(crit_rate: float, crit_multiplier: float) -> float:
    """Return expected damage relative to non-critical base damage."""
    return 1 + crit_rate * (crit_multiplier - 1)


def critical_power_score(crit_rate: float, crit_multiplier: float) -> float:
    """Return the formula-16 score without counting the base multiplier twice."""
    return crit_rate * crit_multiplier


def growth_models(level: float) -> dict[str, float]:
    """Evaluate formulas 11–13 with the parameters printed in the chapter."""
    return {
        "linear": 100 + 20 * level,
        "polynomial": 100 + 10 * level + 0.5 * level**2,
        "exponential": 100 * 1.05**level,
    }


def hit_chance_models(accuracy: float, evasion: float) -> dict[str, float]:
    """Evaluate and clamp the two hit/evasion models to probability bounds."""
    clamp = lambda value: min(1.0, max(0.0, value))
    return {
        "subtractive": clamp(accuracy - evasion),
        "multiplicative": clamp(accuracy * (1 - evasion)),
    }


def cooldown_models(base_cd: float, total_cdr: float) -> dict[str, float]:
    """Compare normalized additive, two-source multiplicative, and floor models."""
    equal_source = total_cdr / 2
    return {
        "additive": base_cd * max(0.0, 1 - total_cdr),
        "multiplicative": base_cd * (1 - equal_source) ** 2,
        "hybrid_floor": base_cd * max(0.4, 1 - total_cdr),
    }


def exercise_damage_reduction(armor: float, scale: float = 150) -> float:
    """Smooth signed reduction; 125≤K≤200 satisfies the 50–500 armor band."""
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("armor scale must be positive")
    return armor / (scale + abs(armor))


def exercise_prd_rate(initial: float) -> float:
    """Renewal rate for linear PRD with an explicit eighth-attempt guarantee."""
    if not 0 < initial <= 1:
        raise ValueError("initial probability must be in (0,1]")
    survival = 1.0
    mean = 0.0
    for attempt in range(1, 9):
        mean += survival
        survival *= 1 - (1 if attempt == 8 else min(1, initial * attempt))
    return 1 / mean


def exercise_curve_points() -> list[tuple[float, float]]:
    """Sample formula 35 at 5-point intervals, including its join at Armor=0."""
    return _series_points(-100, 500, 121, exercise_damage_reduction)


def _guide(
    number: int,
    expression: str,
    meaning: str,
    *,
    name: str = "",
    series: str = "line",
    color: str | None = None,
    dash: str | None = None,
) -> FormulaGuide:
    return FormulaGuide(
        number=number,
        expression=expression,
        meaning=meaning,
        name=name,
        series=series,
        color=color,
        dash=dash,
    )


def _standalone_chart_details() -> dict[str, tuple[tuple[FormulaGuide, ...], str]]:
    """Return the formula legend and one-step reading instruction for each visual."""
    return {
        "damage-models": (
            (
                _guide(1, "D = f(ATK, DEF)", "总定义：具体规则由下面三种模型决定；不单独画线", name="伤害总定义", series="none"),
                _guide(2, "D = ATK − DEF", "红实线：防御每加 1，伤害减 1", name="减法防御", color=CORAL),
                _guide(3, "D = max(ATK − DEF, 10)", "黄虚线：伤害最低停在 10", name="最低伤害保护", color=GOLD, dash="10 6"),
                _guide(4, "D = ATK × 100 ÷ (100 + DEF)", "蓝点线：防御越高，下降越慢", name="乘法防御", color=BLUE, dash="3 5"),
            ),
            "先在横轴找到敌人的防御 DEF，再向上碰到一条线；线越高，这次受到的伤害越大。",
        ),
        "negative-armor": (
            (_guide(5, "A≥0: M=100÷(100+A)；A<0: M=2−100÷(100−A)", "最终伤害 = 基础伤害 × M", name="正负护甲倍率", color=BLUE),),
            "先在横轴找护甲 A：0 左边的倍率大于 1，会增伤；0 右边小于 1，会减伤。",
        ),
        "level-scaled-armor": (
            (_guide(6, "减伤率 = A ÷ (A + K×L)", "本图 K=450护甲/级；三条线只改变攻击者等级 L", name="等级缩放减伤", series="family", color=BLUE),),
            "选同一个护甲数向上看，线越高表示挡掉的伤害越多；敌人等级越高，线越低。",
        ),
        "damage-randomness": (
            (_guide(7, "最终伤害 = 基础伤害 × Random(0.9, 1.1)", "本图基础伤害=1000；均匀分布只是示意假设", name="伤害随机浮动", series="bar", color=BLUE),),
            "柱子一样高表示各小段差不多一样容易出现；红线只是很多次后的平均值，不是更高概率。",
        ),
        "diminishing-returns": (
            (
                _guide(8, "效果 = a×ln(1+b×属性)", "蓝实线：本图取b=0.01，再把终点归一为1", name="对数收益递减", color=BLUE),
                _guide(9, "效果 = a×属性÷(b+属性)", "绿虚线：本图取b=100，再把终点归一为1", name="上限型收益递减", color=TEAL, dash="10 6"),
                _guide(10, "效果 = a×√属性", "红点线：本图也把x=1000时的值归一为1", name="平方根收益递减", color=CORAL, dash="3 5"),
            ),
            "看曲线后半段：越平，表示再加同样多的属性，得到的新奖励越少。三条线在 x=1000 被人为对齐到 1。",
        ),
        "growth-curves": (
            (
                _guide(11, "S = Base + G×L", "蓝实线：本图Base=100、G=20，每级固定加20", name="每级固定成长", color=BLUE),
                _guide(12, "S = Base + aL + bL²", "绿虚线：本图Base=100、a=10、b=0.5", name="二次加速成长", color=TEAL, dash="10 6"),
                _guide(13, "S = Base×(1+r)ᴸ", "红点线：本图Base=100、r=5%，按复利增长", name="指数复利成长", color=CORAL, dash="3 5"),
            ),
            "越往右等级越高；哪条线最后翘得最陡，哪种成长在后期涨得最快。",
        ),
        "weighted-combat-power": (
            (_guide(14, "CP = Σ(权重 × 属性)", "彩色块的长度是战力贡献，不是原始属性值", name="属性加权战力", series="component", color=BLUE),),
            "哪块更长，说明这个角色当前有更多战力来自那项属性；块内数字就是它贡献的 CP。",
        ),
        "nonlinear-combat-power": (
            (
                _guide(15, "CP = √(ATK×HP) + 0.8DEF + 暴击分", "三根柱相加得到总战力", name="属性协同战力", series="component", color=BLUE),
                _guide(16, "暴击分 = 暴击率 × 暴击总倍率", "本例 0.3×2=0.6", name="暴击战力评分", series="component", color=CORAL),
            ),
            "比较三根柱的高度：暴击柱几乎看不见，说明三个贡献项不在同一个数量级。",
        ),
        "critical-expectation": (
            (
                _guide(17, "平均倍率 = 1 + C×(M−1)", "C 是暴击率，M 是暴击时的总伤害倍率", name="平均伤害倍率", series="family", color=BLUE, dash="10 6"),
                _guide(18, "C=50%，M=2 → 平均倍率=1.5", "蓝色圆点是一个示例，不是另一条线", name="平均倍率示例", series="point", color=BLUE),
            ),
            "先找暴击率，再碰到对应暴击倍率的线；纵轴表示很多次攻击后的平均伤害倍数。",
        ),
        "hit-evasion": (
            (
                _guide(19, "H = min(1, max(0, A−E))", "红实线：A为准确率、E为闪避率；夹紧到0–1", name="差值命中模型", color=CORAL),
                _guide(20, "命中率 = 准确率 × (1 − 闪避率)", "蓝虚线：按剩余比例计算", name="乘法命中模型", color=BLUE, dash="10 6"),
            ),
            "在横轴找同一个闪避率，再比较两条线的高度；更高的模型让攻击更容易命中。",
        ),
        "cooldown-budget": (
            (_guide(21, "CD = SkillPower ÷ BudgetPerSecond × BalanceFactor", "分母是每秒强度预算；不是实际施放频率", name="技能冷却预算", series="heatmap", color=BLUE),),
            "先在下方找技能强度，再在左侧找每秒强度预算；交叉格里的数字就是冷却秒数。",
        ),
        "cooldown-reduction": (
            (
                _guide(22, "FinalCD = BaseCD×max(0, 1−ΣCDRᵢ)", "红实线：本图BaseCD=10秒，T=ΣCDRᵢ", name="加法冷却缩减", color=CORAL),
                _guide(23, "FinalCD = BaseCD×(1−CDR₁)×(1−CDR₂)", "蓝虚线：本图两项来源相等，各为T÷2", name="乘法冷却缩减", color=BLUE, dash="10 6"),
                _guide(24, "FinalCD = BaseCD×max(0.4, 1−T)", "黄点线：本图BaseCD=10秒，最低停在4秒", name="最低冷却保护", color=GOLD, dash="3 5"),
            ),
            "从横轴的总 CDR 向上看，再从纵轴读最终冷却；线越低，技能等得越短。",
        ),
        "mana-regeneration": (
            (_guide(25, "每秒回蓝 = 10 + 2×等级 + 0.5×精神", "三条线只改变精神：0、50、100", name="等级精神回蓝", series="family", color=BLUE),),
            "选一条精神线，再从等级向上看；纵轴就是每秒回复的法力点数。",
        ),
        "energy-regeneration": (
            (_guide(26, "每秒回能 = 10 + 2×每秒攻击次数", "每多攻击 1 次/秒，就多回 2 点能量/秒", name="攻速联动回能", color=BLUE),),
            "横轴只表示每秒攻击几次；向上碰到蓝线后，向左读每秒能量回复。",
        ),
        "rage-generation": (
            (_guide(27, "怒气 = 10×(本次伤害÷角色最大生命) + 额外怒气", "三条线只改变额外怒气：0、2.5、5", name="伤害转化怒气", series="family", color=BLUE),),
            "先算本次伤害占角色最大生命的比例，再选额外怒气那条线，向左读获得的怒气。",
        ),
        "skill-scaling": (
            (_guide(28, "技能伤害 = ATK×技能倍率 + 200", "250% 就是乘 2.5；三条线只改变倍率", name="技能伤害缩放", series="family", color=BLUE, dash="10 6"),),
            "从攻击力 ATK 向上碰到技能倍率那条线；线越陡，每一点 ATK 换来的伤害越多。",
        ),
        "combo-damage": (
            (_guide(29, "连击伤害 = 基础伤害×(1 + 0.1×已完成连击数)", "0 连击是 1 倍；10 连击是 2 倍", name="连击伤害加成", color=BLUE),),
            "横轴是出手前已经完成的连击数；向上碰线后，纵轴就是下一击的伤害倍数。",
        ),
        "combo-score": (
            (_guide(30, "总分 = Σ(i×第 i 击伤害)", "本例每击100：本击=100i，累计=50i(i+1)", name="连击积分累加", series="family", color=BLUE, dash="10 6"),),
            "每个圆点代表整数击数：绿点是这一击贡献，蓝点是打到这一击时的累计总分。",
        ),
        "frame-advantage": (
            (_guide(31, "帧优势 = 对手格挡硬直 − 自己恢复帧", "1 帧约等于 1/60 秒；正数攻击方先动", name="帧优势判定", series="heatmap", color=BLUE),),
            "横向找自己的恢复帧，纵向找对手硬直帧；交叉格的正负号告诉你谁先行动。",
        ),
        "attack-speed-dps": (
            (_guide(32, "DPS = (WeaponDamage + AP×APRatio) ÷ AttackInterval", "本图代入100+50×2=200；攻击间隔单位是秒/次", name="攻击间隔 DPS", color=BLUE),),
            "越往右，每次攻击等得越久，所以每秒伤害越低；这里的横轴不是‘每秒攻击次数’。",
        ),
        "rotation-and-stat-dps": (
            (
                _guide(33, "循环DPS = Σ(单次伤害×次数) ÷ 10秒", "左半图：500+600+550=1650，除以10秒", name="技能循环 DPS", series="component", color=BLUE),
                _guide(34, "新DPS = 基础DPS + Σ(属性增量×权重)", "右半图：50+76+43.5=169.5 DPS 增量", name="属性加权 DPS", series="component", color=PURPLE),
            ),
            "左右两半的尺子不同：左边算完整循环，右边算三项属性增加后分别带来的 DPS 增量。",
        ),
        "exercise-armor-curve": (
            (_guide(35, "A≥0: R=A÷(K+A)；A<0: R=A÷(K−A)", "本图K=150；减伤率R>0挡伤害，R<0让伤害增加", name="正负护甲减伤", color=BLUE),),
            "从护甲向上找蓝线，再向左读减伤率；检查正护甲50到500是否始终位于20%到80%之间。",
        ),
    }


def chart_specs() -> list[ChartSpec]:
    """Describe the visual coverage for every chapter 1 display formula."""
    specs = [
        ChartSpec(
            "damage-models",
            (1, 2, 3, 4),
            "三种防御模型如何改变伤害",
            "攻击力固定为100时，减法、最低伤害保护和乘法防御模型的伤害曲线对比",
            "ATK=100，最低伤害=10；红实线、黄虚线、蓝点线分别对应公式2、3、4。",
            "DEF ≤ 90 时红黄线重合；超过 90 后黄线停在 10，红线继续进入无效负值区，蓝线始终大于 0。",
        ),
        ChartSpec(
            "negative-armor",
            (5,),
            "正负护甲是一条连续曲线",
            "护甲从负200到正500时英雄联盟式伤害倍率曲线",
            "A=护甲，M=伤害倍率；A=0 时 M=1，最终伤害=基础伤害×M。",
            "曲线在护甲 0 处没有断开：负护甲让伤害变大，正护甲让伤害变小，负护甲倍率始终小于 2 倍。",
        ),
        ChartSpec(
            "level-scaled-armor",
            (6,),
            "等级抬高了有效护甲门槛",
            "不同攻击者等级下护甲与减伤率关系曲线",
            "K=450护甲/级；对比攻击者20、40、60级，纵轴是挡掉伤害的比例。",
            "同样护甲面对更高等级敌人时，挡掉的伤害更少；达到 50% 减伤所需护甲分别是 9000、18000、27000。",
        ),
        ChartSpec(
            "damage-randomness",
            (7,),
            "±10% 浮动意味着什么",
            "基础伤害1000在正负10%均匀随机下的伤害区间和分布",
            "基础伤害=1000；把900–1100分成10个等宽区间；均匀分布是本图假设。",
            "单次伤害会在 900–1100 之间变化，但很多次的平均仍接近 1000；红线不是更容易出现的伤害。",
        ),
        ChartSpec(
            "diminishing-returns",
            (8, 9, 10),
            "三种收益递减函数",
            "对数、双曲线和平方根函数归一化后的收益递减曲线对比",
            "三条曲线都除以各自在 x=1000 时的值，因此终点被人为对齐为1，只比较形状。",
            "三条线都会越走越平：属性越高，再加同样点数，得到的新提升越少；这张图不能当作原公式的绝对数值。",
        ),
        ChartSpec(
            "growth-curves",
            (11, 12, 13),
            "成长模型决定后期膨胀速度",
            "线性、多项式和指数属性成长在1到100级的对比曲线",
            "L=等级；起始常数100，线性每级+20，多项式a=10、b=0.5，指数每级+5%。",
            "到后期红色指数线增长最快；本图严格按公式参数计算，L100约为2.1k、6.1k、13.15k。",
        ),
        ChartSpec(
            "weighted-combat-power",
            (14,),
            "线性战力是一张贡献账单",
            "攻击、防御、生命和速度在加权战力中的堆叠贡献",
            "ATK=1000、DEF=500、HP=5000、SPD=100；权重依次为1、0.8、0.1、4。",
            "彩色块越长，当前战力贡献越大；本例四项贡献是1000、400、500、400，总战力为2300。",
        ),
        ChartSpec(
            "nonlinear-combat-power",
            (15, 16),
            "非线性战力体现属性协同",
            "攻击生命协同、防御和暴击分数对非线性战力的贡献分解",
            "ATK=1000、HP=5000、DEF=500、暴击率=30%、暴击总倍率=2倍。",
            "蓝柱约2236、绿柱400、红柱仅0.6；暴击项几乎看不见，说明三个贡献不在同一数量级，评分会失真。",
        ),
        ChartSpec(
            "critical-expectation",
            (17, 18),
            "暴击率线性抬高期望伤害",
            "不同暴击倍率下暴击率与期望伤害倍率的关系曲线",
            "基础伤害归一化为1；M明确表示暴击时的总倍率：1.5倍、2倍、2.5倍。",
            "暴击率越高、暴击总倍率越大，平均伤害越高；50%暴击率与2倍暴击对应1.5倍平均伤害。",
        ),
        ChartSpec(
            "hit-evasion",
            (19, 20),
            "两种命中判定的差距会随闪避扩大",
            "固定90%准确率时差值模型和乘法模型的命中率曲线",
            "准确率A=90%，闪避率E从0%增加到90%；公式19夹紧到0–100%。",
            "闪避越高，两种算法的差距越明显；差值模型会先降到0，乘法模型按剩余比例缓慢下降。",
        ),
        ChartSpec(
            "cooldown-budget",
            (21,),
            "技能强度与每秒预算决定冷却",
            "技能强度和每秒强度预算共同决定冷却时间的热力图",
            "技能强度=1–12，预算=0.1–1强度/秒，平衡系数=1；每格写冷却秒数。",
            "冷却=每次技能强度÷每秒强度预算；预算越多，冷却越短。实际每秒施放次数还要取冷却的倒数。",
        ),
        ChartSpec(
            "cooldown-reduction",
            (22, 23, 24),
            "冷却缩减的叠加方式决定极限",
            "加法、乘法和带40%下限的混合冷却缩减曲线",
            "基础冷却=10秒；T是总CDR，公式23假设两项来源相等、各为T÷2。",
            "红线会降到0秒，蓝线慢慢下降，黄线最低停在4秒；三种叠加规则的极限完全不同。",
        ),
        ChartSpec(
            "mana-regeneration",
            (25,),
            "等级与精神共同贡献法力回复",
            "不同精神属性下等级与每秒法力回复的关系曲线",
            "基础回蓝=10点/秒；对比精神=0、50、100，图中回蓝单位假设为点/秒。",
            "等级每加1，回蓝固定加2点/秒；精神每加1，回蓝固定加0.5点/秒。",
        ),
        ChartSpec(
            "energy-regeneration",
            (26,),
            "攻速把能量回复绑定到战斗节奏",
            "攻击速度与每秒能量回复的线性关系",
            "这里的AttackSpeed明确解释为每秒攻击次数0–5；基础回复为10点/秒。",
            "每秒多攻击1次，就多回复2点能量/秒；只有‘每秒攻击次数’这个定义下，曲线方向才成立。",
        ),
        ChartSpec(
            "rage-generation",
            (27,),
            "怒气取决于单次伤害占最大生命的比例",
            "不同额外怒气下伤害生命比与怒气获取量的关系",
            "横轴是本次伤害÷获得怒气角色的最大生命；对比额外怒气0、2.5、5。",
            "伤害占最大生命的比例越高，获得怒气越多；额外怒气只会把整条线向上平移。",
        ),
        ChartSpec(
            "skill-scaling",
            (28,),
            "技能倍率改变攻击力的边际价值",
            "不同技能倍率下攻击力与技能伤害的关系曲线",
            "固定伤害=200；技能倍率1倍、2.5倍、4倍；1k表示1000点。",
            "倍率越高，线越陡，每一点ATK换来的伤害越多；固定200只把三条线的起点抬高。",
        ),
        ChartSpec(
            "combo-damage",
            (29,),
            "连击数提供可预测的线性奖励",
            "连击次数与伤害倍率的线性关系图",
            "基础伤害归一化为1；横轴0表示还没有完成连击，每完成1击再加10%。",
            "0连击是1倍，10连击是2倍；这条直线没有上限，连击很长时奖励会一直增加。",
        ),
        ChartSpec(
            "combo-score",
            (30,),
            "后段命中对连击积分贡献更大",
            "固定每击伤害时每一击的积分贡献和累计积分",
            "每击伤害都设为100；只画第1–10击的整数圆点，绿点是本击，蓝点是累计。",
            "第i击贡献100i分，累计是50i(i+1)分；越到后段，一击带来的新增分数越多。",
        ),
        ChartSpec(
            "frame-advantage",
            (31,),
            "帧优势划分进攻权",
            "受击硬直与恢复帧组合形成正负帧优势的矩阵",
            "帧优势=对手格挡硬直−自己恢复帧；1帧约1/60秒，格内数字带正负号。",
            "蓝色正数表示攻击方先动，红色负数表示防守方先动，0表示两边同时恢复。",
        ),
        ChartSpec(
            "attack-speed-dps",
            (32,),
            "攻击间隔决定每秒能打几次",
            "单次攻击伤害固定时攻击间隔与DPS的反比例曲线",
            "武器伤害=100、AP=50、系数=2，所以每击伤害固定为200；分母解释为秒/次。",
            "AttackInterval的单位是秒/次，与每秒攻击次数互为倒数；每击伤害200时，1秒一击是200DPS，2秒一击是100DPS。",
        ),
        ChartSpec(
            "rotation-and-stat-dps",
            (33, 34),
            "循环 DPS 与属性增量的贡献分解",
            "技能循环伤害构成和属性权重带来的DPS增量组合图",
            "左：10秒循环的三项伤害；右：+100攻击、+5暴击点、+5急速点各自带来的DPS增量。",
            "左边总伤害1650÷10秒=165%/秒；右边三项增量50+76+43.5=169.5 DPS，两边刻度不能混用。",
        ),
        ChartSpec(
            "exercise-armor-curve",
            (35,),
            "练习5：让护甲曲线平滑且满足目标",
            "K等于150时正负护甲的减伤率曲线，验收区间为50到500护甲",
            "K=150；验收正护甲50–500，减伤20%–80%；负护甲另按易伤处理。",
            "K在125–200内均符合数值目标；示例K=150时，50护甲减伤25%，500护甲减伤76.92%，零点一阶光滑。",
        ),
    ]
    details = _standalone_chart_details()
    return [
        replace(spec, formula_guides=details[spec.slug][0], reading=details[spec.slug][1])
        for spec in specs
    ]


EXERCISE_ROWS = (
    (1, "exercise-1-damage-models", "练习1：防御很高时，打倒敌人要几次", "ATK=1000；减法最低伤害=100；敌人HP=1000；击杀次数=ceil(HP÷单击伤害)。", "同一防御下比较红蓝柱；看右侧DEF=2000时，每次伤害与击杀次数怎样对应。", "DEF=2000时，最低伤害减法每击100、需10击；乘法每击47.62、需21击。两种受保护模型都有正输出。", "答案核对 ：减法=max(1000−DEF,100)；乘法=1000×100÷(100+DEF)"),
    (2, "exercise-2-critical-choice", "练习2：平均伤害高，不保证每场都赢", "基础ATK=1000、暴击30%、总倍率2；A加200攻击，B加20个百分点暴击。", "两根柱比较装备A、B的平均伤害；柱上方文字另列三击全不暴击的概率。", "原题A均值1560，B均值1500；A平均更高，B三击全不暴击概率更低，但单次战斗仍会波动。", "答案核对 ：A=1200×1.3=1560；B=1000×1.5=1500"),
    (3, "exercise-3-cooldown-dps", "练习3：冷却变短，持续输出怎样增加", "每击100、普攻每秒1次；技能500伤害，10秒CD、缩减30%；技能不挤占普攻。", "时间轴圆点是技能施放时刻，普通攻击另算；轴下文字区分持续DPS与30秒窗口DPS。", "CD=7秒，持续技能DPS=71.43，总DPS=171.43；[0,30)有5次技能，窗口总DPS=183.33。", "答案核对 ：500÷7=71.43；[0,30)技能在0/7/14/21/28秒施放"),
    (4, "exercise-4-marginal-gain", "练习4：比较同一角色的两种属性增量", "基础ATK=1000、暴击30%、总倍率2；仅比较+100攻击与+10个百分点暴击。", "先看基准1300，再看两根更高的柱；提升百分比都除以同一个基准。", "+100攻击后1430，提升10%；+10个百分点暴击后1400，提升7.69%。这不是所有配装都适用的固定权重。", "答案核对 ：基准1300；攻击增量130；暴击增量100"),
    (6, "exercise-6-prd", "练习6：第8次保底，也要重算长期概率", "前7次h(n)=min(nC,1)，第8次必触发；C≈11.89351%；成功后回到第1次。", "蓝线是连续失败后这一击的机会；红虚线是长期30%，不是第一次的概率。", "C≈11.89351%配合第8次强制触发，平均等待3.333次、长期30%；最多连续失败7次。", "答案核对 ：h₈=100%；E[X]=ΣSₙ=3.333…；长期率=1/E[X]"),
    (7, "exercise-7-rotation", "练习7：伤害和资源都能闭合的10秒循环", "G生成：2秒/+3资源/200%；S消耗：1秒/−3/500%；F填充：1秒/100%、无CD与资源消耗。", "上排是动作占用时间，下排是资源随时间的变化；G结束才产资源，S开始就扣资源。", "G,S,F,G,F,S,F,F：2G+2S+4F=1800%，10秒结束资源为0；G冷却4秒、S冷却5秒均满足。", "答案核对 ：0–2 G，2–3 S，3–4 F，4–6 G，6–7 F，7–8 S，8–10 F,F"),
    (8, "exercise-8-diagnosis", "练习8：先找到瓶颈，再选择调控参数", "教学模型：普攻50DPS，技能500/10秒，耗资源30、每秒回2.1；胜率42%仅是观察数据。", "三根不同颜色的柱都表示持续DPS；柱上方一行文字另列各方案两次技能的等待秒数。", "只减CD20%仍是85DPS；回能+30%后95.5DPS、间隔10.99秒。输出达标也不能直接推算新胜率。", "答案核对 ：施放频率=min(1/CD,每秒回能÷30)；持续DPS=50+500×频率"),
)


def _extra_exercise_specs() -> list[ChartSpec]:
    return [ChartSpec(slug, (), title, caption + insight, caption, insight, (), reading)
            for _n, slug, title, caption, reading, insight, _answer in EXERCISE_ROWS]


def exercise_chart_specs() -> list[ChartSpec]:
    by_number = {row[0]: spec for row, spec in zip(EXERCISE_ROWS, _extra_exercise_specs())}
    by_number[5] = next(s for s in chart_specs() if s.slug == "exercise-armor-curve")
    return [by_number[number] for number in range(1, 9)]


def all_chart_specs() -> list[ChartSpec]:
    """The 35-formula contract remains in chart_specs; seven other answers are added."""
    return chart_specs() + _extra_exercise_specs()


WIDTH = 960
HEIGHT = 680
PLOT_X = 82
PLOT_Y = 230
PLOT_W = 812
PLOT_H = 292

INK = "#14213D"
MUTED = "#5D6B82"
GRID = "#DDE5EE"
PANEL = "#FFFFFF"
BACKGROUND = "#F4F7FB"
BLUE = "#2F80ED"
TEAL = "#00A6A6"
CORAL = "#F16B5B"
GOLD = "#E6A817"
PURPLE = "#7A5AF8"
GREEN = "#2E9D67"
COLORS = (BLUE, TEAL, CORAL, GOLD, PURPLE, GREEN)
INTERACTIVE_TOOLTIP_SLUGS = frozenset(s.slug for s in all_chart_specs())

# Series colors stay vivid for lines and fills. Text uses darker companions so
# every label remains readable against the white/light chart panels.
BLUE_TEXT = "#1557A6"
TEAL_TEXT = "#006B6B"
CORAL_TEXT = "#A9362B"
GOLD_TEXT = "#795100"
PURPLE_TEXT = "#5137B8"
GREEN_TEXT = "#17683F"
DARK_TEXT = "#07111F"


def _rgb(color: str) -> tuple[int, int, int]:
    """Decode a six-digit CSS hex color."""
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        raise ValueError(f"expected six-digit hex color, got {color!r}")
    return tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))


def _relative_luminance(color: str) -> float:
    channels = []
    for channel in _rgb(color):
        normalized = channel / 255
        channels.append(normalized / 12.92 if normalized <= 0.04045 else ((normalized + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(foreground: str, background: str) -> float:
    """Return the WCAG contrast ratio for two opaque colors."""
    light, dark = sorted((_relative_luminance(foreground), _relative_luminance(background)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def label_color(series_color: str) -> str:
    """Return an accessible text companion for a vivid series color."""
    return {
        BLUE: BLUE_TEXT,
        TEAL: TEAL_TEXT,
        CORAL: CORAL_TEXT,
        GOLD: GOLD_TEXT,
        PURPLE: PURPLE_TEXT,
        GREEN: GREEN_TEXT,
    }.get(series_color, INK)


def best_text_color(background: str) -> str:
    """Choose whichever of dark ink or white is most legible on *background*."""
    return max((DARK_TEXT, "#FFFFFF"), key=lambda candidate: contrast_ratio(candidate, background))


class SvgCanvas:
    """Small, dependency-free SVG drawing surface."""

    def __init__(
        self,
        spec: ChartSpec,
        *,
        chapter_label: str = "CHAPTER 01",
        interactive_slugs: frozenset[str] | None = None,
    ) -> None:
        self.spec = spec
        self.elements: list[str] = []
        active_slugs = INTERACTIVE_TOOLTIP_SLUGS if interactive_slugs is None else interactive_slugs
        self.interactive_tooltips = spec.slug in active_slugs
        self.annotation_summaries: list[str] = []
        self.annotation_index = 0
        self._text(
            42,
            30,
            f"FORMULA VISUAL · {chapter_label}",
            size=12,
            weight=700,
            fill=BLUE_TEXT,
            letter_spacing=1.5,
        )
        self._text(42, 66, spec.title, size=25, weight=750, fill=INK)
        formula_label = "公式 " + " · ".join(str(number) for number in spec.formula_numbers)
        badge_width = max(90, 28 + len(formula_label) * 11)
        self._rect(WIDTH - badge_width - 42, 28, badge_width, 34, fill="#E8F1FF", radius=17)
        self._text(
            WIDTH - badge_width / 2 - 42,
            50,
            formula_label,
            size=12,
            weight=700,
            fill=BLUE_TEXT,
            anchor="middle",
        )
        self._text(42, 96, spec.caption, size=14, fill=MUTED)
        self._render_formula_guides()
        self._rect(PLOT_X, PLOT_Y, PLOT_W, PLOT_H, fill=PANEL, stroke=GRID, radius=14)

    def _group_start(self, **attributes: object) -> None:
        self.elements.append(f"<g {self._attrs(attributes)}>")

    def _group_end(self) -> None:
        self.elements.append("</g>")

    def _render_formula_guides(self) -> None:
        self._rect(42, 110, WIDTH - 84, 106, fill="#FFFFFF", stroke=GRID, radius=12)
        self._text(58, 129, "先认公式：公式号和图形一一对应", size=12, weight=750, fill=BLUE_TEXT)
        if self.interactive_tooltips:
            self._text(
                WIDTH - 58,
                129,
                "○ 悬浮 / Tab / 轻点圆点看说明",
                size=10,
                weight=700,
                fill=BLUE_TEXT,
                anchor="end",
                data_role="interaction-hint",
            )
        guide_count = len(self.spec.formula_guides)
        columns = 1 if guide_count == 1 else 2
        rows = math.ceil(guide_count / columns)
        card_gap = 10
        card_width = (WIDTH - 116 - card_gap * (columns - 1)) / columns
        card_height = 52 if rows == 1 else 34
        top = 141 if rows == 1 else 137
        for index, guide in enumerate(self.spec.formula_guides):
            column = index % columns
            row = index // columns
            x = 58 + column * (card_width + card_gap)
            y = top + row * (card_height + 4)
            color = guide.color or BLUE
            self._group_start(
                data_section="formula-guide",
                data_formula_number=guide.number,
                data_series=guide.series,
            )
            self._rect(x, y, card_width, card_height, fill="#F7FAFE", stroke="#E5ECF4", radius=8)
            if guide.series == "none":
                self._rect(x + 9, y + 8, 36, 16, fill="#EEF2F7", radius=8)
                self._text(x + 27, y + 19.5, "无曲线", size=10, weight=700, fill=MUTED, anchor="middle")
            elif guide.series == "point":
                self._circle(x + 27, y + 17, 5, fill="#FFFFFF", stroke=color, stroke_width=3)
            elif guide.series in {"bar", "component", "heatmap"}:
                self._rect(x + 12, y + 9, 30, 16, fill=color, radius=4, opacity=0.9)
            else:
                self._line(x + 10, y + 17, x + 44, y + 17, stroke=color, width=3.5, dash=guide.dash)
            expression_y = y + 14 if rows > 1 else y + 20
            meaning_y = y + 28 if rows > 1 else y + 40
            guide_name = f" · {guide.name} ：" if guide.name else " · "
            self._text(
                x + 52,
                expression_y,
                f"公式 {guide.number}{guide_name}{guide.expression}",
                size=11,
                weight=750,
                fill=INK,
            )
            self._text(x + 52, meaning_y, guide.meaning, size=10.5, weight=550, fill=MUTED)
            self._group_end()

    def _attrs(self, values: dict[str, object]) -> str:
        parts = []
        for key, value in values.items():
            if value is None:
                continue
            key = key.replace("_", "-")
            parts.append(f'{key}="{html.escape(str(value), quote=True)}"')
        return " ".join(parts)

    def _rect(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        *,
        fill: str = "none",
        stroke: str | None = None,
        stroke_width: float | None = None,
        radius: float = 0,
        opacity: float | None = None,
    ) -> None:
        attrs = self._attrs(
            {
                "x": _number(x),
                "y": _number(y),
                "width": _number(width),
                "height": _number(height),
                "rx": _number(radius) if radius else None,
                "fill": fill,
                "stroke": stroke,
                "stroke_width": _number(stroke_width) if stroke_width else None,
                "opacity": opacity,
            }
        )
        self.elements.append(f"<rect {attrs}/>")

    def _line(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        stroke: str = GRID,
        width: float = 1,
        dash: str | None = None,
        opacity: float | None = None,
        data_role: str | None = None,
    ) -> None:
        attrs = self._attrs(
            {
                "x1": _number(x1),
                "y1": _number(y1),
                "x2": _number(x2),
                "y2": _number(y2),
                "stroke": stroke,
                "stroke_width": _number(width),
                "stroke_dasharray": dash,
                "opacity": opacity,
                "data_role": data_role,
            }
        )
        self.elements.append(f"<line {attrs}/>")

    def _circle(
        self,
        cx: float,
        cy: float,
        radius: float,
        *,
        fill: str,
        stroke: str | None = None,
        stroke_width: float | None = None,
        opacity: float | None = None,
        data_role: str | None = None,
    ) -> None:
        attrs = self._attrs(
            {
                "cx": _number(cx),
                "cy": _number(cy),
                "r": _number(radius),
                "fill": fill,
                "stroke": stroke,
                "stroke_width": _number(stroke_width) if stroke_width else None,
                "opacity": opacity,
                "data_role": data_role,
            }
        )
        self.elements.append(f"<circle {attrs}/>")

    def _text(
        self,
        x: float,
        y: float,
        value: str,
        *,
        size: float = 12,
        weight: int = 500,
        fill: str = MUTED,
        anchor: str = "start",
        letter_spacing: float | None = None,
        data_role: str | None = None,
    ) -> None:
        attrs = self._attrs(
            {
                "x": _number(x),
                "y": _number(y),
                "font_size": _number(size),
                "font_weight": weight,
                "fill": fill,
                "text_anchor": anchor,
                "letter_spacing": _number(letter_spacing) if letter_spacing else None,
                "data_role": data_role,
            }
        )
        self.elements.append(f"<text {attrs}>{html.escape(value)}</text>")

    def _polyline(
        self,
        points: list[tuple[float, float]],
        *,
        stroke: str,
        width: float = 3,
        fill: str = "none",
        dash: str | None = None,
        opacity: float | None = None,
    ) -> None:
        encoded = " ".join(f"{_number(x)},{_number(y)}" for x, y in points)
        attrs = self._attrs(
            {
                "points": encoded,
                "fill": fill,
                "stroke": stroke,
                "stroke_width": _number(width),
                "stroke_linecap": "round",
                "stroke_linejoin": "round",
                "stroke_dasharray": dash,
                "opacity": opacity,
            }
        )
        self.elements.append(f"<polyline {attrs}/>")

    def axes(
        self,
        x_range: tuple[float, float],
        y_range: tuple[float, float],
        x_ticks: list[float],
        y_ticks: list[float],
        x_label: str,
        y_label: str,
        *,
        x_formatter=None,
        y_formatter=None,
    ):
        sx = _scale(x_range[0], x_range[1], PLOT_X + 28, PLOT_X + PLOT_W - 22)
        sy = _scale(y_range[0], y_range[1], PLOT_Y + PLOT_H - 36, PLOT_Y + 24, clamp=False)
        x_formatter = x_formatter or _format_tick
        y_formatter = y_formatter or _format_tick
        x_axis_y = PLOT_Y + PLOT_H - 36

        for tick in y_ticks:
            y = sy(tick)
            self._line(PLOT_X + 28, y, PLOT_X + PLOT_W - 22, y, stroke=GRID)
            self._text(
                PLOT_X + 18,
                y + 4,
                y_formatter(tick),
                size=12,
                anchor="end",
                data_role="y-axis-tick",
            )
        for index, tick in enumerate(x_ticks):
            x = sx(tick)
            self._line(x, PLOT_Y + 24, x, PLOT_Y + PLOT_H - 36, stroke=GRID, opacity=0.6)
            anchor = "start" if index == 0 else ("end" if index == len(x_ticks) - 1 else "middle")
            self._text(x, x_axis_y + 16, x_formatter(tick), size=12, anchor=anchor, data_role="x-axis-tick")

        self._line(
            PLOT_X + 28,
            x_axis_y,
            PLOT_X + PLOT_W - 22,
            x_axis_y,
            stroke=INK,
            width=1.4,
        )
        self._line(
            PLOT_X + 28,
            PLOT_Y + 24,
            PLOT_X + 28,
            PLOT_Y + PLOT_H - 36,
            stroke=INK,
            width=1.4,
        )
        self._text(
            PLOT_X + PLOT_W - 22,
            x_axis_y + 33,
            x_label,
            size=12,
            anchor="end",
            weight=650,
            data_role="x-axis-title",
        )
        self._text(
            PLOT_X + 34,
            PLOT_Y + 19,
            y_label,
            size=12,
            weight=650,
            data_role="y-axis-title",
        )
        return sx, sy

    def legend(self, labels: list[tuple[str, str, str | None]]) -> None:
        x = PLOT_X + 44
        y = PLOT_Y + 45
        for label, color, dash in labels:
            self._line(x, y - 4, x + 24, y - 4, stroke=color, width=4, dash=dash)
            self._text(x + 32, y, label, size=12, weight=650, fill=INK)
            x += 52 + len(label) * 13

    def annotation(
        self,
        x: float,
        y: float,
        value: str,
        *,
        color: str = BLUE,
        record_summary: bool = True,
        max_chars: int | None = None,
        preserve_tokens: bool = False,
    ) -> None:
        if record_summary:
            self.annotation_summaries.append(value)
        if max_chars:
            lines = _wrap_readable(value, max_chars) if preserve_tokens else _wrap(value, max_chars)
        else:
            lines = [value]
        width = max(92, 22 + max(len(line) for line in lines) * 12)
        height = 30 + 16 * (len(lines) - 1)
        if x + width > WIDTH - 20:
            x = max(20, x - width - 18)
        self._rect(x, y - 23, width, height, fill="#FFFFFF", stroke=color, radius=8)
        for index, line in enumerate(lines):
            self._text(x + 10, y - 3 + index * 16, line, size=12, weight=700, fill=label_color(color))

    def interactive_annotation(
        self,
        point_x: float,
        point_y: float,
        label_x: float,
        label_y: float,
        value: str,
        *,
        color: str = BLUE,
        max_chars: int = 19,
        preserve_tokens: bool = False,
    ) -> None:
        """Draw a persistent point with a hover/focus/tap-only explanation."""
        self.annotation_summaries.append(value)
        annotation_index = self.annotation_index
        self.annotation_index += 1
        self._group_start(
            data_role="annotation-trigger",
            data_annotation_index=annotation_index,
            tabindex=0,
            role="button",
            aria_label=value,
        )
        self._circle(
            point_x,
            point_y,
            22,
            fill="#FFFFFF",
            opacity=0.001,
            data_role="annotation-hit",
        )
        self._circle(
            point_x,
            point_y,
            10,
            fill="none",
            stroke=color,
            stroke_width=2,
            opacity=0,
            data_role="annotation-focus-ring",
        )
        self._circle(point_x, point_y, 4.5, fill="#FFFFFF", stroke=color, stroke_width=3)
        self._group_start(data_role="annotation-tooltip", role="note")
        self.annotation(
            label_x,
            label_y,
            value,
            color=color,
            record_summary=False,
            max_chars=max_chars,
            preserve_tokens=preserve_tokens,
        )
        self._group_end()
        self._group_end()

    def direct_series_label(
        self,
        formula_number: int,
        point_x: float,
        point_y: float,
        x: float,
        y: float,
        value: str,
        *,
        color: str,
    ) -> None:
        self._group_start(data_role="direct-series-label", data_formula_number=formula_number)
        if self.interactive_tooltips:
            self.interactive_annotation(point_x, point_y, x, y, value, color=color)
        else:
            self._circle(point_x, point_y, 4, fill="#FFFFFF", stroke=color, stroke_width=2.5)
            self.annotation(x, y, value, color=color)
        self._group_end()

    def document(self) -> str:
        reading_lines = _wrap(self.spec.reading, 58)
        insight_lines = _wrap(self.spec.insight, 58)
        self._group_start(data_section="how-to-read")
        self._line(42, 546, 42, 590, stroke=TEAL, width=4)
        self._text(58, 558, "怎么看这张图", size=12, weight=750, fill=TEAL_TEXT)
        for index, line in enumerate(reading_lines[:2]):
            self._text(58, 580 + index * 18, line, size=12.5, weight=550, fill=INK)
        self._group_end()
        self._group_start(data_section="takeaway")
        self._line(42, 610, 42, 660, stroke=BLUE, width=4)
        self._text(58, 621, "一句话结论", size=12, weight=750, fill=BLUE_TEXT)
        for index, line in enumerate(insight_lines[:2]):
            self._text(58, 643 + index * 18, line, size=12.5, weight=550, fill=INK)
        self._group_end()
        formula_numbers = ",".join(str(number) for number in self.spec.formula_numbers)
        formula_summary = "；".join(
            f"公式{guide.number}·{guide.name}：{guide.expression}，{guide.meaning}"
            for guide in self.spec.formula_guides
        )
        annotation_summary = ""
        if self.annotation_summaries:
            annotation_summary = f"。关键点：{'；'.join(dict.fromkeys(self.annotation_summaries))}"
        description = (
            f"{self.spec.alt}。参数：{self.spec.caption}。{formula_summary}。"
            f"怎么看：{self.spec.reading}{annotation_summary}。一句话结论：{self.spec.insight}"
        )
        body = "\n  ".join(self.elements)
        interactive_attribute = ' data-interactive-tooltips="true"' if self.interactive_tooltips else ""
        interactive_style = ""
        interactive_script = ""
        if self.interactive_tooltips:
            interactive_style = (
                "  <style>\n"
                "    :root { width: 100%; height: auto; display: block; }\n"
                '    [data-role="annotation-trigger"] { cursor: pointer; outline: none; }\n'
                '    [data-role="annotation-hit"] { pointer-events: all; }\n'
                '    [data-role="annotation-tooltip"] { opacity: 0; visibility: hidden; pointer-events: none; transition: opacity 140ms ease; }\n'
                '    [data-role="annotation-focus-ring"] { opacity: 0; pointer-events: none; }\n'
                '    [data-role="annotation-trigger"]:hover > [data-role="annotation-tooltip"],\n'
                '    [data-role="annotation-trigger"]:focus > [data-role="annotation-tooltip"],\n'
                '    [data-role="annotation-trigger"]:focus-within > [data-role="annotation-tooltip"] { opacity: 1; visibility: visible; }\n'
                '    [data-interactive-tooltips="true"]:has([data-role="annotation-trigger"]:hover) '
                '[data-role="annotation-trigger"]:focus:not(:hover) > [data-role="annotation-tooltip"],\n'
                '    [data-interactive-tooltips="true"]:has([data-role="annotation-trigger"]:hover) '
                '[data-role="annotation-trigger"]:focus-within:not(:hover) > [data-role="annotation-tooltip"] { opacity: 0; visibility: hidden; }\n'
                '    [data-role="annotation-trigger"]:focus > [data-role="annotation-focus-ring"] { opacity: 1; }\n'
                '    @media (prefers-reduced-motion: reduce) { [data-role="annotation-tooltip"] { transition: none; } }\n'
                '    @media print { [data-role="annotation-tooltip"] { opacity: 1 !important; visibility: visible !important; transition: none; } }\n'
                "  </style>\n"
            )
            interactive_script = (
                "  <script><![CDATA[\n"
                '    function notifyParent(trigger, mode) {\n'
                '      if (!trigger || window.parent === window) return;\n'
                '      var tooltip = trigger.querySelector("[data-role=annotation-tooltip]");\n'
                '      if (!tooltip) return;\n'
                '      tooltip.removeAttribute("transform");\n'
                '      var box = tooltip.getBoundingClientRect();\n'
                '      var rootBox = document.documentElement.getBoundingClientRect();\n'
                '      var viewBox = document.documentElement.viewBox.baseVal;\n'
                '      var scale = viewBox.width ? rootBox.width / viewBox.width : 1;\n'
                '      window.parent.postMessage({\n'
                '        type: "formula-chart-tooltip-position",\n'
                '        mode: mode,\n'
                '        index: trigger.getAttribute("data-annotation-index"),\n'
                '        left: box.left,\n'
                '        right: box.right,\n'
                '        scale: scale\n'
                '      }, "*");\n'
                "    }\n"
                '    document.addEventListener("focusin", function (event) {\n'
                '      var trigger = event.target.closest && event.target.closest("[data-role=annotation-trigger]");\n'
                '      notifyParent(trigger, "focus");\n'
                "    });\n"
                '    document.addEventListener("pointerover", function (event) {\n'
                '      if (event.pointerType !== "mouse") return;\n'
                '      var trigger = event.target.closest && event.target.closest("[data-role=annotation-trigger]");\n'
                '      if (!trigger || (event.relatedTarget && trigger.contains(event.relatedTarget))) return;\n'
                '      notifyParent(trigger, "hover");\n'
                "    });\n"
                '    document.addEventListener("pointerout", function (event) {\n'
                '      if (event.pointerType !== "mouse") return;\n'
                '      var trigger = event.target.closest && event.target.closest("[data-role=annotation-trigger]");\n'
                '      if (!trigger || (event.relatedTarget && trigger.contains(event.relatedTarget))) return;\n'
                '      var tooltip = trigger.querySelector("[data-role=annotation-tooltip]");\n'
                '      if (tooltip) tooltip.removeAttribute("transform");\n'
                "    });\n"
                '    window.addEventListener("message", function (event) {\n'
                '      var data = event.data;\n'
                '      if (event.source !== window.parent || !data || data.type !== "formula-chart-tooltip-shift") return;\n'
                '      if (!/^\\d+$/.test(String(data.index)) || !Number.isFinite(data.offset)) return;\n'
                '      var trigger = document.querySelector("[data-annotation-index=\\\"" + data.index + "\\\"]");\n'
                '      var tooltip = trigger && trigger.querySelector("[data-role=annotation-tooltip]");\n'
                '      if (tooltip) tooltip.setAttribute("transform", "translate(" + data.offset + " 0)");\n'
                "    });\n"
                "  ]]></script>\n"
            )
        return (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" '
            'font-family="-apple-system, BlinkMacSystemFont, Segoe UI, PingFang SC, Microsoft YaHei, sans-serif" '
            f'role="img" aria-labelledby="title desc" data-formulas="{formula_numbers}"{interactive_attribute}>\n'
            f"  <title id=\"title\">{html.escape(self.spec.title)}</title>\n"
            f"  <desc id=\"desc\">{html.escape(description)}</desc>\n"
            f"{interactive_style}"
            f"{interactive_script}"
            "  <defs>\n"
            "    <filter id=\"shadow\" x=\"-10%\" y=\"-10%\" width=\"120%\" height=\"130%\">\n"
            "      <feDropShadow dx=\"0\" dy=\"4\" stdDeviation=\"7\" flood-color=\"#14213D\" flood-opacity=\"0.08\"/>\n"
            "    </filter>\n"
            "  </defs>\n"
            f"  <rect width=\"{WIDTH}\" height=\"{HEIGHT}\" rx=\"22\" fill=\"{BACKGROUND}\"/>\n"
            f"  {body}\n"
            "</svg>\n"
        )


class Chapter1Canvas(SvgCanvas):
    """Chapter-local readability rules; shared SvgCanvas output stays unchanged."""

    def _text(self, x, y, value, *, size=12, **kwargs):
        if value == "公式 " and not self.spec.formula_numbers:
            number = next(row[0] for row in EXERCISE_ROWS if row[1] == self.spec.slug)
            value = f"习题 {number}"
        super()._text(x, y, value, size=max(11, size), **kwargs)

    def _render_formula_guides(self):
        if self.spec.formula_guides:
            super()._render_formula_guides()
            return
        self._rect(42, 110, WIDTH - 84, 106, fill=PANEL, stroke=GRID, radius=12)
        self._text(58, 129, "先看题目：条件和答案都在这张图中", size=12, weight=750, fill=BLUE_TEXT)
        self._text(WIDTH - 58, 129, "○ 悬浮 / Tab / 轻点圆点看说明", size=11, fill=BLUE_TEXT,
                   anchor="end", data_role="interaction-hint")
        self._rect(58, 145, WIDTH - 116, 49, fill="#F7FAFE", stroke="#E5ECF4", radius=8)
        answer = next(row[-1] for row in EXERCISE_ROWS if row[1] == self.spec.slug)
        self._text(72, 174, answer, size=12, weight=700, fill=INK)


def _number(value: float) -> str:
    rounded = round(float(value), 3)
    if rounded == int(rounded):
        return str(int(rounded))
    return f"{rounded:.3f}".rstrip("0").rstrip(".")


def _format_tick(value: float) -> str:
    absolute = abs(value)
    if absolute >= 1_000:
        scaled = value / 1_000
        precision = 0 if abs(scaled) >= 100 else 1 if abs(scaled) >= 10 else 2
        return f"{scaled:.{precision}f}".rstrip("0").rstrip(".") + "k"
    if 0 < absolute < 1:
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{value:g}"


def _scale(
    source_min: float,
    source_max: float,
    target_min: float,
    target_max: float,
    *,
    clamp: bool = True,
):
    span = source_max - source_min
    if span == 0:
        raise ValueError("scale source range must not be zero")

    def convert(value: float) -> float:
        ratio = (value - source_min) / span
        if clamp:
            ratio = min(1.0, max(0.0, ratio))
        return target_min + ratio * (target_max - target_min)

    return convert


def _wrap(value: str, length: int) -> list[str]:
    return [value[index : index + length] for index in range(0, len(value), length)] or [""]


def _wrap_readable(value: str, length: int) -> list[str]:
    """Wrap mixed Chinese/Latin copy without splitting numeric tokens."""

    tokens = re.findall(r"\d+(?:\.\d+)?%?|[A-Za-z]+|\s+|.", value)
    lines: list[str] = []
    current = ""
    for token in tokens:
        if token.isspace():
            if current and not current.endswith(" "):
                current += " "
            continue
        if current and len(current.rstrip()) + len(token) > length:
            lines.append(current.rstrip())
            current = token
        else:
            current += token
    if current or not lines:
        lines.append(current.rstrip())
    return lines


def _series_points(
    start: float,
    stop: float,
    count: int,
    function,
) -> list[tuple[float, float]]:
    if count < 2:
        raise ValueError("series needs at least two samples")
    step = (stop - start) / (count - 1)
    return [(start + index * step, function(start + index * step)) for index in range(count)]


def _line_chart(
    spec: ChartSpec,
    *,
    series: list[tuple[str, str, list[tuple[float, float]]]],
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    x_ticks: list[float],
    y_ticks: list[float],
    x_label: str,
    y_label: str,
    x_formatter=None,
    y_formatter=None,
    annotations: list[tuple] | None = None,
    direct_labels: list[tuple[int, float, float, str, str]] | None = None,
    show_legend: bool = True,
    show_markers: bool = False,
    zero_line: bool = False,
) -> str:
    canvas = Chapter1Canvas(spec)
    sx, sy = canvas.axes(
        x_range,
        y_range,
        x_ticks,
        y_ticks,
        x_label,
        y_label,
        x_formatter=x_formatter,
        y_formatter=y_formatter,
    )
    if zero_line and y_range[0] <= 0 <= y_range[1]:
        canvas._line(PLOT_X + 28, sy(0), PLOT_X + PLOT_W - 22, sy(0), stroke=INK, width=1.8, dash="6 5")
    dash_patterns = (None, "10 6", "3 5", "12 5 3 5")
    styled_series = [
        (name, color, points, dash_patterns[index % len(dash_patterns)])
        for index, (name, color, points) in enumerate(series)
    ]
    if show_legend:
        canvas.legend([(name, color, dash) for name, color, _points, dash in styled_series])
    for name, color, points, dash in styled_series:
        canvas._group_start(data_role="line-series", data_series_name=name)
        canvas._polyline([(sx(x), sy(y)) for x, y in points], stroke=color, width=3.2, dash=dash)
        if show_markers:
            for x, y in points:
                canvas._circle(sx(x), sy(y), 3.6, fill="#FFFFFF", stroke=color, stroke_width=2)
        canvas._group_end()
    if annotations:
        for annotation in annotations:
            x, y, label, color = annotation[:4]
            dx, dy = annotation[4:] if len(annotation) == 6 else (10, -7)
            point_x, point_y = sx(x), sy(y)
            if canvas.interactive_tooltips:
                canvas.interactive_annotation(
                    point_x,
                    point_y,
                    point_x + dx,
                    point_y + dy,
                    label,
                    color=color,
                )
            else:
                canvas._circle(point_x, point_y, 4.5, fill="#FFFFFF", stroke=color, stroke_width=3)
                canvas.annotation(point_x + dx, point_y + dy, label, color=color)
    if direct_labels:
        for formula_number, x, y, label, color in direct_labels:
            point_x, point_y = sx(x), sy(y)
            canvas.direct_series_label(
                formula_number,
                point_x,
                point_y,
                point_x + 10,
                point_y - 6,
                label,
                color=color,
            )
    return canvas.document()


def _heat_color(ratio: float, *, diverging: bool = False) -> str:
    ratio = min(1.0, max(0.0, ratio))
    if diverging:
        if ratio < 0.5:
            local = ratio * 2
            return _mix(CORAL, "#F8FAFC", local)
        return _mix("#F8FAFC", BLUE, (ratio - 0.5) * 2)
    return _mix("#E9F2FF", BLUE, ratio)


def _mix(first: str, second: str, ratio: float) -> str:
    first_rgb = tuple(int(first[index : index + 2], 16) for index in (1, 3, 5))
    second_rgb = tuple(int(second[index : index + 2], 16) for index in (1, 3, 5))
    mixed = tuple(round(a + (b - a) * ratio) for a, b in zip(first_rgb, second_rgb))
    return "#" + "".join(f"{channel:02X}" for channel in mixed)


def _bar_chart(
    spec: ChartSpec,
    bars: list[tuple[str, float, str]],
    *,
    y_range: tuple[float, float],
    y_ticks: list[float],
    y_label: str,
    value_formatter=None,
) -> str:
    canvas = Chapter1Canvas(spec)
    value_formatter = value_formatter or _format_tick
    sx, sy = canvas.axes(
        (0, len(bars)),
        y_range,
        list(range(len(bars) + 1)),
        y_ticks,
        "贡献项",
        y_label,
        x_formatter=lambda _value: "",
    )
    slot = (PLOT_W - 50) / len(bars)
    bar_width = min(88, slot * 0.56)
    zero_y = sy(0)
    for index, (label, value, color) in enumerate(bars):
        center = sx(index + 0.5)
        value_y = sy(value)
        top = min(zero_y, value_y)
        height = max(2, abs(zero_y - value_y))
        canvas._rect(center - bar_width / 2, top, bar_width, height, fill=color, radius=7)
        canvas._text(
            center,
            PLOT_Y + PLOT_H - 21,
            label,
            size=11,
            weight=650,
            fill=INK,
            anchor="middle",
            data_role="x-axis-tick",
        )
        canvas._text(center, top - 8, value_formatter(value), size=11, weight=750, fill=label_color(color), anchor="middle")
    canvas.interactive_annotation(sx(.5), sy(bars[0][1] / 2), 380, 544,
                                  "协同项约2236，暴击分仅0.6；直接相加会淹没暴击价值", color=BLUE)
    return canvas.document()


def _heatmap_chart(
    spec: ChartSpec,
    *,
    x_labels: list[str],
    y_labels: list[str],
    values: list[list[float]],
    low: float,
    high: float,
    x_label: str,
    y_label: str,
    diverging: bool = False,
    value_formatter=None,
    scale_note: str | None = None,
) -> str:
    if len(values) != len(y_labels) or any(len(row) != len(x_labels) for row in values):
        raise ValueError("heatmap labels and matrix dimensions must match")
    canvas = Chapter1Canvas(spec)
    value_formatter = value_formatter or _format_tick
    x0 = PLOT_X + 82
    y0 = PLOT_Y + 34
    width = PLOT_W - 164
    height = PLOT_H - 82
    cell_w = width / len(x_labels)
    cell_h = height / len(y_labels)

    for display_row, source_row in enumerate(reversed(range(len(y_labels)))):
        for column, value in enumerate(values[source_row]):
            ratio = (value - low) / (high - low)
            fill = _heat_color(ratio, diverging=diverging)
            canvas._group_start(
                data_role="heatmap-cell",
                data_column=x_labels[column],
                data_row=y_labels[source_row],
            )
            canvas._rect(
                x0 + column * cell_w,
                y0 + display_row * cell_h,
                cell_w + 0.4,
                cell_h + 0.4,
                fill=fill,
                stroke="#FFFFFF",
                stroke_width=0.7,
                radius=2,
            )
            text_color = best_text_color(fill)
            canvas._text(
                x0 + (column + 0.5) * cell_w,
                y0 + (display_row + 0.5) * cell_h + 4,
                value_formatter(value),
                size=10 if len(x_labels) > 8 else 11,
                weight=650,
                fill=text_color,
                anchor="middle",
            )
            canvas._group_end()

    label_step_x = 1 if len(x_labels) <= 10 else max(1, math.ceil(len(x_labels) / 6))
    for index, label in enumerate(x_labels):
        if index % label_step_x == 0 or index == len(x_labels) - 1:
            canvas._text(
                x0 + (index + 0.5) * cell_w,
                y0 + height + 15,
                label,
                size=11,
                anchor="middle",
                data_role="x-axis-tick",
            )
    label_step_y = 1 if len(y_labels) <= 10 else max(1, math.ceil(len(y_labels) / 5))
    for display_row, source_row in enumerate(reversed(range(len(y_labels)))):
        if source_row % label_step_y == 0 or source_row == len(y_labels) - 1:
            canvas._text(x0 - 10, y0 + (display_row + 0.5) * cell_h + 4, y_labels[source_row], size=11, anchor="end")

    canvas._text(
        x0 + width,
        y0 + height + 33,
        x_label,
        size=12,
        weight=650,
        fill=INK,
        anchor="end",
        data_role="x-axis-title",
    )
    canvas._text(x0 - 2, y0 - 10, y_label, size=12, weight=650, fill=INK)
    legend_x = x0 + width + 30
    segments = 12
    for index in range(segments):
        ratio = index / (segments - 1)
        canvas._rect(
            legend_x,
            y0 + height - (index + 1) * height / segments,
            16,
            height / segments + 0.5,
            fill=_heat_color(ratio, diverging=diverging),
        )
    canvas._text(legend_x + 23, y0 + 6, value_formatter(high), size=11)
    canvas._text(legend_x + 23, y0 + height, value_formatter(low), size=11)
    if scale_note:
        canvas._text(legend_x - 8, y0 + height + 30, scale_note, size=10.5, weight=650, fill=MUTED)
    note = "色阶显示强度预算下的冷却；格内数字才是准确秒数" if spec.slug == "cooldown-budget" else "蓝色正数代表攻击方先动；先动不等于一定能命中"
    canvas.interactive_annotation(legend_x + 8, y0 + height / 2, 380, 544, note, color=BLUE)
    return canvas.document()


def _uniform_random_chart(spec: ChartSpec) -> str:
    canvas = Chapter1Canvas(spec)
    x0 = PLOT_X + 54
    y0 = PLOT_Y + 44
    width = PLOT_W - 108
    height = PLOT_H - 88
    bins = list(range(900, 1100, 20))
    bar_width = width / len(bins)
    for index, value in enumerate(bins):
        canvas._rect(x0 + index * bar_width + 2, y0 + 26, bar_width - 4, height - 26, fill=BLUE, radius=5, opacity=0.88)
    for value in (900, 1000, 1100):
        canvas._text(x0 + width * (value - 900) / 200, y0 + height + 15, str(value),
                     size=11, anchor="middle", data_role="x-axis-tick")
    canvas._line(x0, y0 + height, x0 + width, y0 + height, stroke=INK, width=1.5)
    canvas._line(x0 + width / 2, y0 + 15, x0 + width / 2, y0 + height, stroke=CORAL, width=2.5, dash="6 5")
    canvas.interactive_annotation(x0 + width / 2, y0 + 80, 380, 544,
                                  "均值1000；每个20点宽的小区间概率都为10%", color=CORAL)
    canvas._text(
        x0 + width,
        y0 + height + 33,
        "最终伤害（点）",
        size=11,
        weight=650,
        fill=INK,
        anchor="end",
        data_role="x-axis-title",
    )
    canvas._text(x0, y0 + 10, "均匀分布（假设）", size=11, weight=650, fill=INK)
    return canvas.document()


def _stacked_contribution_chart(
    spec: ChartSpec,
    contributions: list[tuple[str, float, str]],
    *,
    total_label: str,
) -> str:
    canvas = Chapter1Canvas(spec)
    total = sum(value for _, value, _ in contributions)
    x0 = PLOT_X + 56
    y = PLOT_Y + 105
    width = PLOT_W - 112
    height = 72
    cursor = x0
    for label, value, color in contributions:
        segment_width = width * value / total if total else 0
        canvas._rect(cursor, y, segment_width, height, fill=color, radius=6)
        if segment_width > 62:
            text_color = best_text_color(color)
            canvas._text(cursor + segment_width / 2, y + 32, label, size=11, weight=750, fill=text_color, anchor="middle")
            canvas._text(cursor + segment_width / 2, y + 51, _format_tick(value), size=11, weight=650, fill=text_color, anchor="middle")
        cursor += segment_width
    canvas._text(x0, y - 18, total_label, size=12, weight=700, fill=INK)
    canvas._text(x0 + width, y - 18, f"合计 {_format_tick(total)}", size=12, weight=750, fill=BLUE_TEXT, anchor="end")
    legend_y = y + 112
    legend_x = x0
    for label, value, color in contributions:
        canvas._rect(legend_x, legend_y - 12, 14, 14, fill=color, radius=3)
        canvas._text(legend_x + 21, legend_y, f"{label}  {_format_tick(value)}", size=11, weight=650, fill=INK)
        legend_x += 58 + len(label) * 13
    canvas.interactive_annotation(x0 + width * .2, y + 5, 380, 544,
                                  "攻击贡献1000点CP，占总战力2300的43.48%", color=BLUE)
    return canvas.document()


def _rotation_stat_chart(spec: ChartSpec) -> str:
    canvas = Chapter1Canvas(spec)
    panels = [
        (
            PLOT_X + 30,
            "正文的 10s 循环",
            [("瞄准", 500, BLUE), ("奇美拉", 600, TEAL), ("稳固+自动", 550, CORAL)],
        ),
        (
            PLOT_X + PLOT_W / 2 + 8,
            "属性带来的 DPS 增量",
            [("攻击", 50, BLUE), ("暴击", 76, GOLD), ("急速", 43.5, PURPLE)],
        ),
    ]
    panel_width = PLOT_W / 2 - 56
    for panel_x, title, bars in panels:
        canvas._text(panel_x, PLOT_Y + 48, title, size=12, weight=750, fill=INK)
        max_value = max(value for _, value, _ in bars)
        bar_y = PLOT_Y + 73
        for index, (label, value, color) in enumerate(bars):
            y = bar_y + index * 53
            canvas._text(panel_x, y + 15, label, size=11, weight=650, fill=INK)
            canvas._rect(panel_x + 58, y, panel_width - 88, 22, fill="#E9EEF5", radius=6)
            canvas._rect(panel_x + 58, y, (panel_width - 88) * value / max_value, 22, fill=color, radius=6)
            canvas._text(panel_x + panel_width, y + 16, _format_tick(value), size=11, weight=750, fill=label_color(color), anchor="end")
        if panel_x < PLOT_X + PLOT_W / 2:
            canvas._text(panel_x, PLOT_Y + 249, "总伤害 1650% ÷ 10s = 165%/s", size=11, weight=700, fill=BLUE_TEXT)
        else:
            canvas._text(panel_x, PLOT_Y + 249, "三项增量合计 50+76+43.5=169.5 DPS", size=11, weight=700, fill=PURPLE_TEXT)
    canvas._line(PLOT_X + PLOT_W / 2, PLOT_Y + 26, PLOT_X + PLOT_W / 2, PLOT_Y + PLOT_H - 25, stroke=GRID, width=1.5)
    canvas.interactive_annotation(PLOT_X + 95, PLOT_Y + 83, 380, 544,
                                  "左侧按每次伤害累计；右侧按属性增量估算，不能混用两边的单位", color=BLUE)
    return canvas.document()


def render_chart(spec: ChartSpec) -> str:
    """Render one formula visual from its stable slug."""
    slug = spec.slug
    samples = 81
    if slug in {row[1] for row in EXERCISE_ROWS}:
        try:
            from tools.chapter1_answer_charts import draw_answer
        except ModuleNotFoundError:
            from chapter1_answer_charts import draw_answer
        return draw_answer(Chapter1Canvas(spec), spec)

    if slug == "damage-models":
        xs = [index * 2.5 for index in range(81)]
        series = []
        for name, color, key in (
            ("公式2 · 减法", CORAL, "subtractive"),
            ("公式3 · 最低伤害", GOLD, "protected"),
            ("公式4 · 乘法", BLUE, "multiplicative"),
        ):
            points = [(x, damage_models(100, x, 10)[key]) for x in xs]
            series.append((name, color, points))
        return _line_chart(
            spec,
            series=series,
            x_range=(0, 200),
            y_range=(-100, 110),
            x_ticks=[0, 50, 100, 150, 200],
            y_ticks=[-100, -50, 0, 50, 100],
            x_label="敌人防御 DEF（点）",
            y_label="受到的伤害（点）",
            annotations=[(45, 55, "DEF ≤ 90：公式2与3重合", GOLD), (100, 50, "DEF=100：公式4仍有50伤害", BLUE)],
            direct_labels=[
                (2, 150, -50, "公式2 · 红实线 · 减法（负数是无效区）", CORAL),
                (3, 150, 10, "公式3 · 黄虚线 · 最低10伤害", GOLD),
                (4, 150, 40, "公式4 · 蓝点线 · 乘法", BLUE),
            ],
            show_legend=False,
            zero_line=True,
        )

    if slug == "negative-armor":
        points = _series_points(-200, 500, samples, armor_damage_multiplier)
        return _line_chart(
            spec,
            series=[("伤害倍率", BLUE, points)],
            x_range=(-200, 500),
            y_range=(0, 1.7),
            x_ticks=[-200, -100, 0, 100, 300, 500],
            y_ticks=[0, 0.5, 1.0, 1.5],
            x_label="护甲 A（点）",
            y_label="伤害倍率 M（倍）",
            annotations=[(-100, 1.5, "-100 → 1.5×", CORAL), (0, 1, "连续点", BLUE), (100, 0.5, "+100 → 0.5×", TEAL)],
        )

    if slug == "level-scaled-armor":
        armor_points = [index * 625 for index in range(81)]
        series = [
            (
                f"Lv.{level}",
                color,
                [(armor, level_scaled_damage_reduction(armor, 450, level)) for armor in armor_points],
            )
            for level, color in ((20, BLUE), (40, TEAL), (60, CORAL))
        ]
        return _line_chart(
            spec,
            series=series,
            x_range=(0, 50_000),
            y_range=(0, 0.9),
            x_ticks=[0, 10_000, 20_000, 30_000, 40_000, 50_000],
            y_ticks=[0, 0.25, 0.5, 0.75],
            x_label="护甲 A（点）",
            y_label="挡掉的伤害（%）",
            y_formatter=lambda value: f"{value:.0%}",
            annotations=[(9_000, 0.5, "20级：9000护甲挡50%", BLUE), (27_000, 0.5, "60级：27000护甲挡50%", CORAL)],
        )

    if slug == "damage-randomness":
        return _uniform_random_chart(spec)

    if slug == "diminishing-returns":
        return _line_chart(
            spec,
            series=[
                ("公式8 · 对数", BLUE, _series_points(0, 1000, samples, lambda x: math.log1p(0.01 * x) / math.log(11))),
                ("公式9 · 双曲线", TEAL, _series_points(0, 1000, samples, lambda x: (x / (100 + x)) / (1000 / 1100))),
                ("公式10 · 平方根", CORAL, _series_points(0, 1000, samples, lambda x: math.sqrt(x / 1000))),
            ],
            x_range=(0, 1000),
            y_range=(0, 1.08),
            x_ticks=[0, 200, 400, 600, 800, 1000],
            y_ticks=[0, 0.25, 0.5, 0.75, 1.0],
            x_label="属性 x（点）",
            y_label="对齐后的效果（倍）",
            annotations=[(1000, 1, "三条线在这里人为对齐为1", PURPLE)],
        )

    if slug == "growth-curves":
        return _line_chart(
            spec,
            series=[
                ("公式11 · 线性", BLUE, _series_points(1, 100, samples, lambda level: growth_models(level)["linear"])),
                ("公式12 · 多项式", TEAL, _series_points(1, 100, samples, lambda level: growth_models(level)["polynomial"])),
                ("公式13 · 指数", CORAL, _series_points(1, 100, samples, lambda level: growth_models(level)["exponential"])),
            ],
            x_range=(1, 100),
            y_range=(0, 15_000),
            x_ticks=[1, 20, 40, 60, 80, 100],
            y_ticks=[0, 3_000, 6_000, 9_000, 12_000, 15_000],
            x_label="等级 L（级）",
            y_label="属性值 S（点）",
            annotations=[(80, growth_models(80)["exponential"], "80级指数属性约4956；后期复利使斜率快速抬高", CORAL, -210, 120)],
        )

    if slug == "weighted-combat-power":
        return _stacked_contribution_chart(
            spec,
            [("ATK", 1000, BLUE), ("DEF", 400, TEAL), ("HP", 500, CORAL), ("SPD", 400, GOLD)],
            total_label="示例线性 CP 贡献",
        )

    if slug == "nonlinear-combat-power":
        crit_score = critical_power_score(0.3, 2.0)
        return _bar_chart(
            spec,
            [("√(ATK×HP)", math.sqrt(1000 * 5000), BLUE), ("0.8×DEF", 400, TEAL), ("公式16 暴击分", crit_score, CORAL)],
            y_range=(0, 2500),
            y_ticks=[0, 500, 1000, 1500, 2000, 2500],
            y_label="战力贡献 CP（点）",
        )

    if slug == "critical-expectation":
        return _line_chart(
            spec,
            series=[
                (f"公式17 · 暴击总倍率 {multiplier:g}×", color, _series_points(0, 1, samples, lambda rate, m=multiplier: expected_damage_multiplier(rate, m)))
                for multiplier, color in ((1.5, TEAL), (2.0, BLUE), (2.5, CORAL))
            ],
            x_range=(0, 1),
            y_range=(1, 2.55),
            x_ticks=[0, 0.25, 0.5, 0.75, 1],
            y_ticks=[1, 1.5, 2, 2.5],
            x_label="暴击率 C（%）",
            y_label="平均伤害（基础伤害的倍数）",
            x_formatter=lambda value: f"{value:.0%}",
            annotations=[(0.5, 1.5, "公式18：1+50%×(2−1)=1.5×", BLUE)],
        )

    if slug == "hit-evasion":
        return _line_chart(
            spec,
            series=[
                ("公式19 · 差值模型", CORAL, _series_points(0, 0.9, samples, lambda evasion: hit_chance_models(0.9, evasion)["subtractive"])),
                ("公式20 · 乘法模型", BLUE, _series_points(0, 0.9, samples, lambda evasion: hit_chance_models(0.9, evasion)["multiplicative"])),
            ],
            x_range=(0, 0.9),
            y_range=(0, 0.95),
            x_ticks=[0, 0.2, 0.4, 0.6, 0.8],
            y_ticks=[0, 0.2, 0.4, 0.6, 0.8],
            x_label="闪避率 E（%）",
            y_label="命中率 H（%）",
            x_formatter=lambda value: f"{value:.0%}",
            y_formatter=lambda value: f"{value:.0%}",
            annotations=[(0.2, 0.70, "红点是差值70%；同闪避下蓝线为72%", CORAL)],
        )

    if slug == "cooldown-budget":
        powers = [1, 2, 3, 4, 5, 6, 8, 10, 12]
        frequencies = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0]
        values = [[power / frequency for power in powers] for frequency in frequencies]
        logged = [[math.log10(value) for value in row] for row in values]
        return _heatmap_chart(
            spec,
            x_labels=[str(value) for value in powers],
            y_labels=[f"{value:.1f}" for value in frequencies],
            values=logged,
            low=0,
            high=math.log10(120),
            x_label="相对技能强度（无量纲）",
            y_label="每秒强度预算（强度/秒）",
            value_formatter=lambda value: f"{10**value:.0f} 秒",
            scale_note="颜色按对数色阶",
        )

    if slug == "cooldown-reduction":
        return _line_chart(
            spec,
            series=[
                ("公式22 · 加法", CORAL, _series_points(0, 1, samples, lambda cdr: cooldown_models(10, cdr)["additive"])),
                ("公式23 · 两来源乘法", BLUE, _series_points(0, 1, samples, lambda cdr: cooldown_models(10, cdr)["multiplicative"])),
                ("公式24 · 最低40%", GOLD, _series_points(0, 1, samples, lambda cdr: cooldown_models(10, cdr)["hybrid_floor"])),
            ],
            x_range=(0, 1),
            y_range=(0, 10.5),
            x_ticks=[0, 0.2, 0.4, 0.6, 0.8, 1],
            y_ticks=[0, 2, 4, 6, 8, 10],
            x_label="总冷却缩减 T（%）",
            y_label="最终冷却（秒）",
            x_formatter=lambda value: f"{value:.0%}",
            annotations=[(0.6, 4, "地板从这里生效", GOLD)],
        )

    if slug == "mana-regeneration":
        return _line_chart(
            spec,
            series=[
                (f"精神 = {spirit}", color, _series_points(1, 60, samples, lambda level, s=spirit: 10 + level * 2 + s * 0.5))
                for spirit, color in ((0, BLUE), (50, TEAL), (100, CORAL))
            ],
            x_range=(1, 60),
            y_range=(0, 190),
            x_ticks=[1, 10, 20, 30, 40, 50, 60],
            y_ticks=[0, 40, 80, 120, 160],
            x_label="等级（级）",
            y_label="每秒法力回复（点/秒）",
            annotations=[(30, 95, "30级、精神50：10+60+25=95点/秒", TEAL, 10, 30)],
        )

    if slug == "energy-regeneration":
        return _line_chart(
            spec,
            series=[("公式26 · 每秒回能", BLUE, _series_points(0, 5, samples, lambda speed: 10 + speed * 2))],
            x_range=(0, 5),
            y_range=(9, 21),
            x_ticks=[0, 1, 2, 3, 4, 5],
            y_ticks=[10, 12, 14, 16, 18, 20],
            x_label="每秒攻击次数（次/秒）",
            y_label="能量回复（点/秒）",
            annotations=[(3, 16, "每秒攻击3次 → 每秒回16能量", BLUE)],
        )

    if slug == "rage-generation":
        return _line_chart(
            spec,
            series=[
                (f"额外怒气 = {bonus:g}", color, _series_points(0, 1, samples, lambda ratio, b=bonus: ratio * 10 + b))
                for bonus, color in ((0, BLUE), (2.5, TEAL), (5, CORAL))
            ],
            x_range=(0, 1),
            y_range=(0, 15.5),
            x_ticks=[0, 0.2, 0.4, 0.6, 0.8, 1],
            y_ticks=[0, 3, 6, 9, 12, 15],
            x_label="本次伤害 ÷ 角色最大生命（%）",
            y_label="获得怒气（点）",
            x_formatter=lambda value: f"{value:.0%}",
            annotations=[(.5, 7.5, "伤害占最大生命50%，额外怒气2.5：共7.5点", TEAL, 10, 30)],
        )

    if slug == "skill-scaling":
        return _line_chart(
            spec,
            series=[
                (f"技能倍率 = {ratio:g}×", color, _series_points(0, 2000, samples, lambda atk, r=ratio: atk * r + 200))
                for ratio, color in ((1.0, TEAL), (2.5, BLUE), (4.0, CORAL))
            ],
            x_range=(0, 2000),
            y_range=(0, 8500),
            x_ticks=[0, 400, 800, 1200, 1600, 2000],
            y_ticks=[0, 2000, 4000, 6000, 8000],
            x_label="攻击力 ATK（点）",
            y_label="技能伤害（点）",
            annotations=[(1000, 2700, "ATK1000、倍率2.5、固定200：伤害2700", BLUE, 10, 30)],
        )

    if slug == "combo-damage":
        return _line_chart(
            spec,
            series=[("伤害倍率", BLUE, _series_points(0, 20, 21, lambda count: 1 + 0.1 * count))],
            x_range=(0, 20),
            y_range=(1, 3.1),
            x_ticks=[0, 5, 10, 15, 20],
            y_ticks=[1, 1.5, 2, 2.5, 3],
            x_label="已完成连击数（次）",
            y_label="下一击伤害（基础伤害的倍数）",
            annotations=[(10, 2, "10 连击 = 2×", BLUE)],
        )

    if slug == "combo-score":
        return _line_chart(
            spec,
            series=[
                ("本击贡献", TEAL, [(count, count * 100) for count in range(1, 11)]),
                ("累计积分", BLUE, [(count, 100 * count * (count + 1) / 2) for count in range(1, 11)]),
            ],
            x_range=(1, 10),
            y_range=(0, 5700),
            x_ticks=[1, 2, 4, 6, 8, 10],
            y_ticks=[0, 1000, 2000, 3000, 4000, 5000],
            x_label="第 i 击（整数）",
            y_label="积分（分）",
            annotations=[(10, 5500, "累计呈平方级增长", BLUE)],
            show_markers=True,
        )

    if slug == "frame-advantage":
        recovery = list(range(0, 31, 5))
        blockstun = list(range(0, 31, 5))
        values = [[stun - recover for recover in recovery] for stun in blockstun]
        return _heatmap_chart(
            spec,
            x_labels=[str(value) for value in recovery],
            y_labels=[str(value) for value in blockstun],
            values=values,
            low=-30,
            high=30,
            x_label="自己恢复帧（帧）",
            y_label="对手格挡硬直（帧）",
            diverging=True,
            value_formatter=lambda value: f"{value:+g}",
            scale_note="红=防守先 · 蓝=攻击先",
        )

    if slug == "attack-speed-dps":
        numerator = 100 + 50 * 2
        return _line_chart(
            spec,
            series=[("DPS", BLUE, _series_points(0.4, 3.0, samples, lambda interval: numerator / interval))],
            x_range=(0.4, 3.0),
            y_range=(50, 520),
            x_ticks=[0.5, 1, 1.5, 2, 2.5, 3],
            y_ticks=[100, 200, 300, 400, 500],
            x_label="攻击间隔（秒/次）",
            y_label="每秒伤害 DPS（点/秒）",
            annotations=[(1, 200, "1s/次 → 200 DPS", BLUE), (2, 100, "2s/次 → 100 DPS", TEAL)],
        )

    if slug == "rotation-and-stat-dps":
        return _rotation_stat_chart(spec)

    if slug == "exercise-armor-curve":
        points = exercise_curve_points()
        return _line_chart(
            spec,
            series=[("减伤率", BLUE, points)],
            x_range=(-100, 500),
            y_range=(-0.5, 0.9),
            x_ticks=[-100, 0, 100, 200, 300, 400, 500],
            y_ticks=[-0.4, -0.2, 0, 0.2, 0.4, 0.6, 0.8],
            x_label="护甲（点）",
            y_label="实际减伤率（%）",
            y_formatter=lambda value: f"{value:.0%}",
            annotations=[
                (-100, -.4, "−100护甲：减伤−40%，承受1.4倍伤害", CORAL),
                (50, .25, "+50护甲：减伤25%，满足至少20%", PURPLE, 12, -12),
                (500, 10 / 13, "+500护甲：减伤76.92%，不超过80%", CORAL),
            ],
            zero_line=True,
        )

    raise KeyError(f"no renderer registered for {slug}")


CHAPTER_CONFIG = ChapterChartConfig(
    chapter_key="chapter1",
    chapter_label="CHAPTER 01",
    asset_subdir="chapter1",
    cache_key="chapter1.md",
    expected_formula_count=35,
    specs=all_chart_specs,
    renderer=render_chart,
    interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS,
    width=WIDTH,
    height=HEIGHT,
)


def generate_all(output_dir: Path) -> list[Path]:
    """Generate every chapter 1 SVG into *output_dir* in stable order."""
    return _generate_configured_assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    """Return the progressive-enhancement HTML shared by Markdown and site output."""
    source = f"assets/formula-charts/chapter1/{spec.slug}.svg"
    caption_id = f"formula-chart-caption-{spec.slug}"
    formula_numbers = ",".join(str(number) for number in spec.formula_numbers)
    badge = "答案图解" if spec.slug.startswith("exercise-") else "公式图解"
    if spec.slug in INTERACTIVE_TOOLTIP_SLUGS:
        return (
            f"<!-- formula-chart:{spec.slug} -->\n"
            f'<figure class="formula-chart formula-chart--interactive" data-formulas="{formula_numbers}">\n'
            '  <div class="formula-chart__viewport">\n'
            f'    <iframe class="formula-chart__frame" src="{source}" width="{WIDTH}" height="{HEIGHT}" '
            f'loading="lazy" aria-describedby="{caption_id}" title="交互图表：{html.escape(spec.title, quote=True)}；'
            '悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>\n'
            "  </div>\n"
            f'  <figcaption id="{caption_id}"><span>{badge}</span>{html.escape(spec.caption)}'
            f'<a class="formula-chart__open" href="{source}" target="_blank" rel="noopener">单独打开图表</a>'
            "</figcaption>\n"
            "</figure>"
        )
    return (
        f"<!-- formula-chart:{spec.slug} -->\n"
        f'<figure class="formula-chart" data-formulas="{formula_numbers}">\n'
        f'  <a class="formula-chart__link" href="{source}" target="_blank" rel="noopener" '
        f'aria-describedby="{caption_id}" aria-label="打开大图：{html.escape(spec.title, quote=True)}">\n'
        f'    <img src="{source}" alt="{html.escape(spec.alt, quote=True)}" width="{WIDTH}" height="{HEIGHT}" '
        'loading="lazy" decoding="async">\n'
        "  </a>\n"
        f'  <figcaption id="{caption_id}"><span>{badge}</span>{html.escape(spec.caption)}</figcaption>\n'
        "</figure>"
    )


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    """Insert formula figures after each group's final display formula, idempotently."""
    formula_pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    if html_mode:
        article_start, article_end = article_inner_bounds(document)
        matches = list(formula_pattern.finditer(document, article_start, article_end))
    else:
        matches = list(formula_pattern.finditer(document))
    if len(matches) != 35:
        raise ValueError(f"expected 35 display formulas in chapter 1, found {len(matches)}")

    result = document
    for spec in reversed(chart_specs()):
        marker = f"<!-- formula-chart:{spec.slug} -->"
        if marker in result:
            existing_figure = re.compile(
                rf"<!-- formula-chart:{re.escape(spec.slug)} -->\s*"
                r'<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>',
                re.DOTALL,
            )
            result = existing_figure.sub(
                lambda _match, markup=formula_figure_markup(spec): markup,
                result,
                count=1,
            )
            continue
        formula_match = matches[spec.formula_numbers[-1] - 1]
        if html_mode:
            paragraph_end = document.find("</p>", formula_match.end())
            insertion_point = paragraph_end + len("</p>") if paragraph_end != -1 else formula_match.end()
        else:
            line_end = document.find("\n", formula_match.end())
            insertion_point = line_end + 1 if line_end != -1 else formula_match.end()
        result = result[:insertion_point] + "\n" + formula_figure_markup(spec) + "\n" + result[insertion_point:]
    for row, spec in reversed(list(zip(EXERCISE_ROWS, _extra_exercise_specs()))):
        marker = f"<!-- formula-chart:{spec.slug} -->"
        if marker in result:
            pattern = re.compile(rf'<!-- formula-chart:{re.escape(spec.slug)} -->\s*<figure\b.*?</figure>', re.DOTALL)
            result = pattern.sub(lambda _match: formula_figure_markup(spec), result, count=1)
            continue
        question = result.find(f"题目{row[0]}：")
        opening = result.find('<details>', question)
        closing = result.find('</details>', opening)
        if min(question, opening, closing) < 0:
            raise ValueError(f"missing collapsed answer for exercise {row[0]}")
        result = result[:closing].rstrip() + '\n\n' + formula_figure_markup(spec) + '\n' + result[closing:]
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        action="append",
        type=Path,
        help="Output directory; repeat to keep multiple site roots synchronized.",
    )
    parser.add_argument("--markdown", type=Path, help="Chapter Markdown file to receive figure markup.")
    parser.add_argument("--html", type=Path, help="Generated chapter HTML file to receive figure markup.")
    parser.add_argument("--cache", type=Path, help="Conversion cache to synchronize after document injection.")
    arguments = parser.parse_args(argv)
    if (arguments.markdown is None) != (arguments.html is None):
        parser.error("--markdown and --html must be supplied together")
    if arguments.cache is not None and arguments.markdown is None:
        parser.error("--cache requires --markdown and --html")
    repo_root = Path(__file__).resolve().parents[1]
    output_dirs = list(arguments.output or [
        repo_root / "assets" / "formula-charts" / "chapter1",
        repo_root / "html" / "assets" / "formula-charts" / "chapter1",
    ])
    if arguments.markdown is not None and arguments.html is not None:
        linked_output_dirs = [
            arguments.markdown.parent / "assets" / "formula-charts" / "chapter1",
            arguments.html.parent / "assets" / "formula-charts" / "chapter1",
        ]
        resolved_outputs = {path.resolve() for path in output_dirs}
        for linked_output in linked_output_dirs:
            if linked_output.resolve() not in resolved_outputs:
                output_dirs.append(linked_output)
                resolved_outputs.add(linked_output.resolve())
    for output_dir in output_dirs:
        generate_all(output_dir)
    print(f"Generated {len(all_chart_specs())} SVG charts in {len(output_dirs)} output director{'y' if len(output_dirs) == 1 else 'ies'}.")
    if arguments.markdown is not None and arguments.html is not None:
        markdown_text = arguments.markdown.read_text(encoding="utf-8")
        html_text = arguments.html.read_text(encoding="utf-8")
        injected_markdown = inject_formula_figures(markdown_text, html_mode=False)
        injected_html = inject_formula_figures(html_text, html_mode=True)
        serialized_cache = None
        if arguments.cache is not None:
            article_start, article_end = article_inner_bounds(injected_html)
            cache_data = json.loads(arguments.cache.read_text(encoding="utf-8"))
            cache_data["chapter1.md"] = {
                "hash": hashlib.md5(injected_markdown.encode("utf-8")).hexdigest(),
                "content": injected_html[article_start:article_end].strip(),
            }
            serialized_cache = json.dumps(cache_data, ensure_ascii=True, indent=2) + "\n"
        arguments.markdown.write_text(injected_markdown, encoding="utf-8")
        arguments.html.write_text(injected_html, encoding="utf-8")
        print(f"Injected {len(all_chart_specs())} chart figures into Markdown and HTML.")
        if arguments.cache is not None and serialized_cache is not None:
            arguments.cache.write_text(serialized_cache, encoding="utf-8")
            print(f"Synchronized chapter1.md in {arguments.cache}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
