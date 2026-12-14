#!/usr/bin/env python3
"""Generate deterministic SVG companions for the Chapter 2 formulas."""

from __future__ import annotations

import argparse
import hashlib
import html as html_lib
import json
import math
import re
from pathlib import Path
from typing import Any, Iterable

try:
    from tools.formula_chart_core import (
        ChapterChartConfig,
        article_inner_bounds,
        formula_figure_markup as _configured_figure_markup,
        generate_all as _generate_configured_assets,
    )
    from tools.generate_formula_charts import (
        BACKGROUND,
        BLUE,
        BLUE_TEXT,
        COLORS,
        CORAL,
        GRID,
        GOLD,
        INK,
        MUTED,
        PANEL,
        PLOT_H,
        PLOT_W,
        PLOT_X,
        PLOT_Y,
        TEAL,
        ChartSpec,
        FormulaGuide,
        SvgCanvas,
        best_text_color,
        extract_formula_blocks,
        label_color,
    )
except ModuleNotFoundError:  # Direct execution support is completed with the CLI task.
    from formula_chart_core import (
        ChapterChartConfig,
        article_inner_bounds,
        formula_figure_markup as _configured_figure_markup,
        generate_all as _generate_configured_assets,
    )
    from generate_formula_charts import (
        BACKGROUND,
        BLUE,
        BLUE_TEXT,
        COLORS,
        CORAL,
        GRID,
        GOLD,
        INK,
        MUTED,
        PANEL,
        PLOT_H,
        PLOT_W,
        PLOT_X,
        PLOT_Y,
        TEAL,
        ChartSpec,
        FormulaGuide,
        SvgCanvas,
        best_text_color,
        extract_formula_blocks,
        label_color,
    )


FormulaRef = int | str


DISPLAY_FORMULA_SIGNATURES = (
    r"E_{base} + k \cdot",
    r"a \cdot n^2",
    r"a \cdot n^3",
    r"E_{base} \cdot r^{n-1}",
    r"1000 \cdot 1.15^{n-30}",
    r"\text{Growth} \times (n - 1)",
    r"\sum_{i=1}^{n} g_i",
    r"i \in \text{Milestones}",
    r"\alpha \times n^{\beta}",
    r"\log(1 + \gamma",
    r"k \times \sqrt{n}",
    r"\text{特殊乘区}",
    r"e^{-\lambda n}",
    r"(1.5)^{\lfloor n/5 \rfloor}",
    r"\sum_{i} w_i",
    r"\sqrt{\text{ATK}",
    r"\text{触发概率}",
    r"\text{职业系数}",
    r"0.4 \times \text{战力分}",
    r"\frac{\text{个人战力}}",
    r"0.2 \times \text{突破次数}",
    r"\lfloor \text{当前等级} / 10 \rfloor",
    r"\sum_{i=1}^{n} \text{基础收益}",
    r"0.5 \times \text{转生次数}",
    r"2^{(n-1)}",
    r"\lfloor\text{努力值}/4\rfloor",
    r"+ \text{等级} + 10",
    r"\text{种族值差} \times 2",
    r"\text{等级系数}",
    r"\frac{160原石}{180体力}",
    r"n^{2.2}",
    r"3^n",
    r"\left\lceil",
    r"^{0.3}",
    r"f(\text{等级}",
    r"\text{基础成长} +",
    r"(1 + \text{等级差}",
    r"\min(1.5",
    r"\frac{T_n}{T_{n-1}}",
    r"\bar{X}_{当月}",
    r"1 - e^{-k",
    r"\frac{1}{1 + 0.1",
    r"T_{base}",
    r"ATK \times 1.0",
    r"\log_{10}",
    r"\frac{0.3}{\text{选择率} + 0.5}",
    r"\min(n, 10)",
    r"50 \times n^2 / (n+5)",
    r"\sqrt{\text{转生差}}",
)


EXTRA_FORMULA_ANCHORS = {
    "14A": r"$\text{实际值} = \min(\text{原始值}, \text{阈值} + (\text{原始值} - \text{阈值}) \times 0.5)$",
    "20A": "压缩公式：新战力 = 10000 × log₁₀(旧战力)",
}


FORMULA_DETAILS: dict[FormulaRef, tuple[str, str, str]] = {
    1: ("线性经验", "Eₙ = Ebase + k(n−1)", "每升一级，只固定多要 k 点经验"),
    2: ("二次经验", "Eₙ = an² + bn + c", "增长速度随等级稳定加快；系数需另行给定"),
    3: ("三次经验", "Eₙ = an³ + bn² + cn + d", "可塑性更高，但并不天然形成 S 形"),
    4: ("指数经验", "Eₙ = Ebase×rⁿ⁻¹", "r>1 时按比例复利增长；本图参数只是教学示例"),
    5: ("分段经验", "Eₙ = 分阶段函数", "按原式在10→11和30→31级都会跳变，60级后 const 也未给值"),
    6: ("线性属性", "Attrₙ = Base + Growth(n−1)", "每级增加相同属性，1级恰好等于 Base"),
    7: ("累加属性", "Attrₙ = Base + Σgᵢ", "若 Base 已是1级值，求和从 i=1 开始可能多算一级"),
    8: ("里程碑成长", "gᵢ = 普通成长或里程碑成长", "原公式是替代关系，示例表却按普通+奖励相加"),
    9: ("幂次属性", "Attrₙ = Base(1+αnᵝ)", "β>1 时后期加速；n=1 已高于 Base"),
    10: ("对数属性", "Attrₙ = Base+k·log(1+γn)", "增速会变慢，但对数函数没有有限上限"),
    11: ("根号属性", "Attrₙ = Base+k√n", "持续增长且边际收益递减"),
    12: ("属性乘区", "最终=(基础+固定)×(1+百分比加成)×特殊乘区", "先加固定值，再乘同类百分比，最后乘独立乘区"),
    13: ("强化成功率", "Pₙ = P₀e⁻ˡᵃᵐᵇᵈᵃⁿ", "次数越多成功率越低；第1次也已经衰减"),
    14: ("五级涨价", "Costₙ=Base×1.5^(⌊n/5⌋)", "按原式第5级就进入1.5倍档，而不是第6级"),
    "14A": ("属性软上限", "实际值=min(原始值, 阈值+超额×0.5)", "阈值前原样保留，阈值后只计算一半超额"),
    15: ("加权战力", "CP = Σ(wᵢ×Attrᵢ)", "不同量纲必须先用权重换成同一战力单位"),
    16: ("暴击协同", "CPbonus = √(ATK×暴击率×暴伤)×k", "暴击率、暴伤的百分比/倍率口径会显著改变结果"),
    17: ("特效期望", "特效战力=概率×价值×频率", "频率必须注明时间单位，避免和触发概率重复计数"),
    18: ("实战修正", "实战力=战力×职业×操作×适配", "任一系数低于1都会成比例拉低实战表现"),
    19: ("复合匹配", "匹配分=40%战力+30%段位+20%胜率+10%近期", "四项必须先归一到同一分制"),
    "20A": ("战力对数压缩", "新战力=10000×log₁₀(旧战力)", "压低大数差距，但旧战力必须大于0"),
    20: ("相对战力", "相对战力=个人÷服均×10000", "服务器平均值映射为10000，便于跨赛季比较"),
    21: ("突破属性", "突破后=基础×突破倍率×超等级倍率", "突破次数和超出等级共同放大属性；与阶段表口径需核对"),
    22: ("转生点数", "点数=⌊当前等级÷10⌋+成就点", "等级每跨10级才增加1点，形成阶梯"),
    23: ("转生累积收益", "总收益=Σ基础收益×(1+0.1i)", "每次边际收益继续变大，不是递减收益"),
    24: ("转生经验加速", "经验=基础×(1+0.5×转生次数)", "每转生1次固定多50%，原式没有上限"),
    25: ("材料翻倍", "需求ₙ=基础需求×2ⁿ⁻¹", "每次需求翻倍，第5次是第1次的16倍"),
    26: ("非HP属性", "属性=⌊(核心项×等级/100+5)×性格⌋", "核心项=2×种族值+IV+⌊EV/4⌋；再由等级与性格共同决定属性"),
    27: ("HP属性", "HP=⌊核心项×等级/100+等级+10⌋", "HP额外加入等级和10点常数，不乘性格"),
    28: ("属性差来源", "差异≈2种族差+EV差/4+IV差", "这是忽略等级、性格和取整的近似分解"),
    29: ("突破攻击", "攻击=基础攻击×(1+等级系数)+突破加成", "等级贡献先乘基础，突破加成最后直接相加"),
    30: ("原石换体力", "原石=体力需求×160/180×刷新次数", "若体力需求已是总量，再乘刷新次数会重复计算"),
    31: ("MMO后段经验", "EXPₙ=1000n²·²×后段系数", "图中假设n≤30系数为1、n>30再乘1+0.03(n−30)"),
    32: ("版本三倍膨胀", "属性ₙ=基础×3ⁿ", "每个版本翻3倍，5个版本就是243倍"),
    33: ("等级压缩", "新等级=⌈旧等级/120×50⌉", "向上取整让多个旧等级映射到同一新等级"),
    34: ("属性幂压缩", "新属性=旧属性⁰·³×k", "0.3次幂压低大数，但k必须负责重新标定"),
    35: ("经验框架", "Eₙ=f(等级,阶段,目标时长)", "这是选择模型的输入输出框架，不是一条可直接计算的曲线"),
    36: ("属性来源", "最终属性=成长+突破+装备+系统", "四类同单位贡献相加，形成最终属性"),
    37: ("等级碾压倍率", "差距=(1+等级差×k)ⁿ", "等级差为0时等于1，所以左侧实质是倍率"),
    38: ("伤害钳制", "倍率=clamp(1+0.02等级差,0.5,1.5)", "无论等级差多大，结果限制在0.5–1.5倍"),
    39: ("成长断层", "Tₙ/Tₙ₋₁ > 1.5", "相邻等级停留时间增长超过 50% 就触发警报"),
    40: ("月度通胀", "通胀率=(本月均值−上月均值)/上月均值", "同一玩家口径下比较相邻月份均值"),
    41: ("饱和属性", "属性=上限×(1−e⁻ᵏˡᵉᵛᵉˡ)", "前期增长快，后期无限接近但不越过上限"),
    42: ("选择率抑制", "系数=1/(1+0.1×选择率)", "本式把选择率按0–100个百分点输入；热门路线只会被压低"),
    43: ("奖励间隔", "间隔=Tbase×(1+0.1√等级)", "等级越高奖励间隔越长；左侧应理解为间隔而非绝对时刻"),
    44: ("五维战力", "CP=ATK+0.8DEF+0.1HP+2000暴击率+1000暴伤", "每项先换算为战力贡献再相加"),
    45: ("对数防膨胀", "属性=1000log₁₀(1+0.1等级)", "增长越来越慢，但仍没有真正上限"),
    46: ("冷门路线补偿", "加成=1+0.3/(选择率+0.5)", "选择率按0–1输入；热门路线仍大于1，只是加成更少"),
    47: ("转生继承", "继承率=0.1+0.05min(n,10)−0.01max(0,n−10)", "10转后持续下降，70转为0，71转后出现负数"),
    48: ("转生点数收益", "点数=100n+50n²/(n+5)", "点数持续增长，单次新增会逐渐趋近150"),
    49: ("转生差压缩", "差距=√转生差×10%", "转生差必须先定义为非负值；根号压缩但没有硬上限"),
}


SPEC_ROWS: tuple[tuple[str, tuple[FormulaRef, ...], str, str, str, str, str, str], ...] = (
    ("experience-models", (1, 2, 3, 4), "四种经验模型怎么越长越快", "线性、二次、三次和指数经验增长形状的归一化对比", "各模型1→50级归一为0–100%；面板内写出完整教学参数，只比较形状。", "线性最容易预期；多项式和指数越到后期越敏感，参数选择比函数名字更重要。", "四个小图纵轴都是自身区间的进度；比较弯曲形状，不比较绝对高度或斜率。", "small-multiples"),
    ("piecewise-experience", (5,), "分段经验原式藏着两次断层", "分段经验在10、30、60级附近的数值与跳变", "严格按正文原式计算；60级后的const没有给值，因此只画到60级。", "10→11级从1000跳到2650，30→31级反而从34000降到21150，都会制造体验断层。", "顺着折线看等级边界，空心和实心点不在同一高度就表示发生跳变。", "line"),
    ("attribute-growth", (6, 9, 10, 11), "四种属性成长的手感差异", "线性、幂次、自然对数和平方根属性成长形状的归一化对比", "各模型1→60级归一为0–100%；面板内写出完整教学参数与ln底数口径。", "线性稳定，幂次后期加速，对数和根号持续增长但越来越慢；对数没有有限上限。", "四个小图纵轴都是自身区间的进度；比较弯曲形状，不比较绝对高度或斜率。", "small-multiples"),
    ("milestone-growth", (7, 8), "里程碑成长的公式与示例表不一致", "累加成长在普通等级和里程碑等级的阶梯差异", "普通成长=10、里程碑奖励=50；同时画原公式的替代规则和示例表的相加规则。", "同一个10级节点，按原公式只加50，按示例表会加60，必须先统一口径。", "蓝实线在里程碑等级只加奖励，红虚线还加普通成长。看两条线从几级开始分开。", "step"),
    ("attribute-bonus-order", (12,), "属性加成顺序是一条流水线", "基础值、固定加成、百分比和特殊乘区逐步计算最终属性", "示例：基础100、固定20、百分比50%、特殊乘区1.2，最终为216。", "加法项先合并，再依次乘百分比和独立乘区；换顺序会改变结果。", "从左到右跟着箭头，每一格写出这一阶段的数值和运算。", "flow"),
    ("enhancement-investment", (13, 14, "14A"), "强化越深：成功率下降、成本跳涨、收益过线减半", "强化成功率、五级成本档位和属性软上限三联图", "P0=100%、lambda=0.12、基础成本100、软上限100；均为教学参数。", "按原式第5级就涨价；软上限后每多投2点只生效1点，成功率则连续下降。", "分别看三块：概率往下、成本向上跳、实际属性在阈值后变平。", "triple"),
    ("weighted-power", (15,), "加权战力是一张贡献账单", "多项属性按权重换算后的战力贡献堆叠条", "使用正文典型权重和示例属性；每块长度表示战力贡献而非原始属性。", "权重先解决量纲，再把贡献相加；总战力高不代表每项都强。", "上方图例列出每项贡献。对照颜色，看哪项占得最长，再核对它们的总和。", "stacked"),
    ("synergy-effect-power", (16, 17), "协同和特效需要单独估值", "暴击协同热力图与特效期望战力的概率频率网格", "暴击率按0–1、暴伤按总倍率输入；特效频率按每分钟次数输入。", "两个公式都依赖口径：百分比、倍率或时间单位写错，战力会成倍偏离。", "左边找攻击与暴击组合，右边找概率与频率交叉格；格内数字才是估值。", "heatmap-pair"),
    ("combat-match-score", (18, 19), "实战修正与匹配评分解决不同问题", "战力依次乘无量纲实战系数与复合匹配分贡献的双面板", "实战示例100×0.9×1.2×0.8=86.4；匹配四项先统一成0–100分。", "实战模型解释‘为什么同战力表现不同’，匹配模型决定‘谁应该遇见谁’。", "左边按顺序核对基础战力和三个无量纲系数，右边看四项权重如何拼成匹配分。", "dual"),
    ("power-compression", ("20A", 20), "压缩绝对大数，再看相对位置", "对数压缩和服务器均值归一化的双面板", "旧战力必须大于0；相对战力以服务器平均值为10000。", "对数压缩缩小绝对差距，相对战力保留玩家相对服务器平均的位置。", "左图看旧数值如何被压扁，右图看个人÷平均后的相对刻度。", "dual-line"),
    ("breakthrough-attribute", (21,), "突破次数和超出等级是两个乘区", "不同突破次数下超出等级与属性倍率的关系", "基础属性归一为100；对比0–5次突破、超出0–20级。", "突破次数抬高整条线，超出等级继续按每级1%放大，两者会相乘。", "先选突破次数，再沿超出等级向右；纵轴读最终属性。", "family-line"),
    ("rebirth-loop", (22, 23, 24), "转生把阶梯点数、累积收益和经验加速串成循环", "转生等级点数、累计收益和经验倍率三联图", "成就点设为0、基础收益100；经验倍率严格按原式且不加上限。", "更高等级给更多转生点，更多转生又加快下轮经验；原式的收益和速度都会持续扩大。", "按左→中→右阅读：本轮带回多少点、累计多少收益、下轮快多少。", "triple"),
    ("material-demand", (25,), "每次翻倍很快变成材料墙", "第1到第8次突破的指数材料需求柱状图", "基础需求=20；每次需求是上一次的2倍。", "第5次需要320，是第1次的16倍；若产出不跟着增长，周期会迅速拉长。", "柱子每向右一格应翻倍；顶部数字就是本次材料需求。", "bar"),
    ("pokemon-stats", (26, 27, 28), "宝可梦属性由哪些数值共同组成", "非HP、HP属性随等级变化及差异来源分解", "示例固定种族值100、IV31、EV252、性格1.0；差异公式标明为近似。", "本例的核心项相同、性格修正为 1，HP 比非 HP 多“等级 + 5”点。到 100 级，两者相差 105 点。", "先看两条等级曲线，再看右侧贡献条说明同级差异来自哪里。", "combo"),
    ("genshin-investment", (29, 30), "突破收益与体力成本必须用同一口径", "等级系数和突破加成的攻击构成与原石换体力流程", "攻击图使用教学系数；原石图把总需求和单次刷新分开列单位。", "攻击是乘法成长加固定突破值；正文原石式若再乘刷新次数会重复计算总需求。", "左边看攻击构成，右边沿体力→刷新→原石的单位链检查是否重复。", "dual"),
    ("mmo-growth", (31, 32), "MMO后段经验和版本属性都在加速", "MMO等级经验与每版本三倍属性膨胀的双面板", "经验图假设30级前条件乘区为1；版本n从0开始计算。", "31级后经验额外加速；每版本3倍会在少数版本内把属性推到天文数字。", "两图横轴含义不同：左是等级，右是版本；只比较各自的膨胀速度。", "dual-line"),
    ("level-stat-squish", (33, 34), "压等级和压属性不是同一种映射", "旧等级到新等级的阶梯映射与属性0.3次幂压缩", "等级范围1–120；属性图取k=100作为可见的教学标定。", "等级压缩因向上取整形成阶梯；属性幂压缩保持次序但大幅缩小比例。", "左图看多个旧等级落到同一级，右图看大属性之间的距离被压近。", "dual-line"),
    ("chapter-growth-map", (35, 36), "从节奏目标到最终属性的成长地图", "经验函数输入输出与最终属性来源的组合框图", "这是概念关系图，不为占位函数虚构数值曲线。", "先用等级、阶段和目标时长选经验模型，再把成长、突破、装备、系统贡献合成最终属性。", "沿箭头从左到右读；每个框都说明输入、规则和输出。", "flow"),
    ("level-gap-control", (37, 38), "等级碾压会放大，伤害钳制把它关进护栏", "无约束等级差倍率与0.5到1.5倍伤害钳制对比", "无约束示例k=0.02、n=4；等级差正值代表攻击者等级更高。", "未控制时乘区会快速放大；钳制公式无论差距多大都停在0.5–1.5倍。", "从同一个等级差向上比较两条线；超出护栏后钳制线会变平。", "dual-line"),
    ("growth-cliff", (39,), "相邻停留时间超过1.5倍就报警", "连续等级停留时间比值与成长断层阈值", "示例停留时间按分钟；T使用同一玩家群体的中位数。", "比值大于1.5只是预警，仍要结合任务空窗和内容密度找原因。", "柱子越过红色1.5线的等级就是需要调查的断层。", "bar-threshold"),
    ("inflation-control", (40, 41), "先量月度通胀，再用饱和曲线控制长期上限", "月度均值变化率和有上限属性曲线的双面板", "通胀使用同一cohort；饱和示例上限1000、半程等级10。", "通胀率告诉你增长有多快，饱和函数让属性越来越接近但不穿过上限。", "左边看月环比是否越警戒线，右边看属性离上限还剩多少空间。", "dual"),
    ("choice-rate-suppression", (42,), "选择率单位会决定公式是在微调还是重锤", "选择率按比例与按百分点输入时的抑制系数差异", "正文公式按0–100个百分点画主线，同时用0–1比例作对照。", "50%若输入50得到0.167，若输入0.5却得到0.952；单位不写清就无法平衡。", "在横轴找同一个显示百分比，再比较两种输入口径的系数。", "dual-line"),
    ("reward-cadence", (43,), "等级越高，奖励间隔按根号慢慢拉长", "不同基础间隔下等级与下次奖励间隔的关系", "对比Tbase=5、15、30分钟；横轴等级1–100。", "奖励会变稀但增长越来越慢；它描述的是间隔，不是日历上的绝对时间点。", "先选基础间隔，再从等级向上碰线；纵轴读需要等待的分钟数。", "family-line"),
    ("exercise-weighted-power", (44,), "练习答案的7300战力从哪里来", "五维属性在练习角色战力中的贡献堆叠条", "暴击率按0.30、暴伤按1.50代入；使用答案给出的角色数值。", "攻击2000、防御1200、生命2000、暴击600、暴伤1500相加得到7300。", "逐块读贡献，最后核对所有块的总长度和7300是否一致。", "stacked"),
    ("exercise-log-growth", (45,), "对数增长很慢，但并不等于有上限", "1到10000级的对数属性增长曲线", "严格按答案原式计算，并用更长等级范围检验‘不会通胀’的说法。", "曲线越来越平但仍持续上升；它能减缓通胀，不能单独保证永不通胀。", "看后半段是否完全水平：仍向上就说明没有真正上限。", "line"),
    ("exercise-route-balance", (46,), "冷门路线加成高，热门路线却没有被削弱", "路线选择率与动态加成系数的关系", "选择率按0–1输入；0%时1.6倍，100%时仍为1.2倍。", "公式始终大于1，只是冷门加得更多；它不是‘热门路线自动削弱’。", "横轴越右路线越热门；纵轴若始终高于1，就只存在奖励没有惩罚。", "line"),
    ("exercise-rebirth", (47, 48, 49), "转生收益的追求、衰减与差距控制", "继承率、转生点数和PVP差距压缩三联图", "转生次数画到80以暴露负继承；转生差只接受非负值。", "继承率10转见顶后下降并在71转变负；点数持续增长，根号只压缩差距但不设上限。", "依次看长期继承是否合理、点数是否仍有追求、PVP差距是否被压住。", "triple"),
)


GUIDE_STYLES: dict[str, tuple[tuple[str, str, str | None], ...]] = {
    "experience-models": (("line", BLUE, None), ("line", TEAL, "10 6"), ("line", CORAL, "3 5"), ("line", GOLD, "14 5 3 5")),
    "piecewise-experience": (("line", BLUE, None),),
    "attribute-growth": (("line", BLUE, None), ("line", TEAL, "10 6"), ("line", CORAL, "3 5"), ("line", GOLD, "14 5 3 5")),
    "milestone-growth": (("line", BLUE, None), ("line", CORAL, "10 6")),
    "attribute-bonus-order": (("component", BLUE, None),),
    "enhancement-investment": (("line", BLUE, None), ("bar", BLUE, None), ("line", CORAL, None)),
    "weighted-power": (("component", BLUE, None),),
    "synergy-effect-power": (("heatmap", BLUE, None), ("heatmap", TEAL, None)),
    "combat-match-score": (("component", BLUE, None), ("component", BLUE, None)),
    "power-compression": (("line", BLUE, "10 6"), ("line", TEAL, None)),
    "breakthrough-attribute": (("family", BLUE, None),),
    "rebirth-loop": (("line", BLUE, "10 6"), ("line", TEAL, None), ("line", CORAL, "3 5")),
    "material-demand": (("bar", BLUE, None),),
    "pokemon-stats": (("line", BLUE, None), ("line", TEAL, "10 6"), ("component", CORAL, None)),
    "genshin-investment": (("component", BLUE, None), ("component", CORAL, None)),
    "mmo-growth": (("line", BLUE, "10 6"), ("line", CORAL, "3 5")),
    "level-stat-squish": (("line", BLUE, "10 6"), ("line", TEAL, "3 5")),
    "chapter-growth-map": (("component", BLUE, None), ("component", TEAL, None)),
    "level-gap-control": (("line", CORAL, "3 5"), ("line", BLUE, None)),
    "growth-cliff": (("bar", BLUE, None),),
    "inflation-control": (("bar", BLUE, None), ("line", BLUE, "10 6")),
    "choice-rate-suppression": (("line", CORAL, None),),
    "reward-cadence": (("family", BLUE, None),),
    "exercise-weighted-power": (("component", BLUE, None),),
    "exercise-log-growth": (("line", BLUE, "10 6"),),
    "exercise-route-balance": (("line", TEAL, "10 6"),),
    "exercise-rebirth": (("line", CORAL, None), ("line", BLUE, "10 6"), ("line", TEAL, "3 5")),
}


def _guide(slug: str, number: FormulaRef, index: int) -> FormulaGuide:
    name, expression, meaning = FORMULA_DETAILS[number]
    series, color, dash = GUIDE_STYLES[slug][index]
    return FormulaGuide(
        number=number,  # type: ignore[arg-type]
        expression=expression,
        meaning=meaning,
        name=name,
        series=series,
        color=color,
        dash=dash,
    )


def chapter2_chart_specs() -> list[ChartSpec]:
    specs = []
    for slug, numbers, title, alt, caption, insight, reading, _kind in SPEC_ROWS:
        specs.append(
            ChartSpec(
                slug=slug,
                formula_numbers=numbers,  # type: ignore[arg-type]
                title=title,
                alt=alt,
                caption=caption,
                insight=insight,
                formula_guides=tuple(_guide(slug, number, index) for index, number in enumerate(numbers)),
                reading=reading,
            )
        )
    return specs


RENDERER_REGISTRY = {row[0]: row[-1] for row in SPEC_ROWS}


INTERACTIVE_TOOLTIP_SLUGS = frozenset(
    {
        "piecewise-experience",
        "milestone-growth",
        "enhancement-investment",
        "power-compression",
        "breakthrough-attribute",
        "rebirth-loop",
        "mmo-growth",
        "level-stat-squish",
        "level-gap-control",
        "growth-cliff",
        "inflation-control",
        "choice-rate-suppression",
        "reward-cadence",
        "exercise-log-growth",
        "exercise-route-balance",
        "exercise-rebirth",
    }
)


def piecewise_experience(level: int, *, post_cap: float | None = None) -> float:
    if level <= 10:
        return 100 * level
    if level <= 30:
        return 50 * level**2 - 400 * level + 1_000
    if level <= 60:
        return 1_000 * 1.15 ** (level - 30) + 20_000
    if post_cap is None:
        raise ValueError("const is undefined for levels above 60")
    return post_cap


def milestone_increment(
    level: int,
    *,
    normal: float,
    bonus: float,
    milestones: set[int],
    table_rule: bool,
) -> float:
    if level not in milestones:
        return normal
    return normal + bonus if table_rule else bonus


def enhancement_probability(initial: float, decay: float, attempt: int) -> float:
    return initial * math.exp(-decay * attempt)


def step_cost(base: float, level: int) -> float:
    return base * 1.5 ** math.floor(level / 5)


def soft_cap(raw_value: float, *, threshold: float) -> float:
    return min(raw_value, threshold + (raw_value - threshold) * 0.5)


def relative_power(personal: float, server_average: float) -> float:
    if server_average <= 0:
        raise ValueError("server_average must be positive")
    return personal / server_average * 10_000


def breakthrough_attribute(base: float, breakthroughs: int, excess_levels: float) -> float:
    return base * (1 + 0.2 * breakthroughs) * (1 + 0.01 * excess_levels)


def rebirth_total_yield(base_yield: float, count: int) -> float:
    return sum(base_yield * (1 + 0.1 * index) for index in range(1, count + 1))


def material_demand(base: float, stage: int) -> float:
    return base * 2 ** (stage - 1)


def level_damage_multiplier(level_difference: float) -> float:
    return min(1.5, max(0.5, 1 + 0.02 * level_difference))


def saturated_attribute(limit: float, rate: float, level: float) -> float:
    return limit * (1 - math.exp(-rate * level))


def choice_suppression(selection_percentage_points: float) -> float:
    return 1 / (1 + 0.1 * selection_percentage_points)


def reward_interval(base_interval: float, level: float) -> float:
    return base_interval * (1 + 0.1 * math.sqrt(level))


def log_growth(level: float) -> float:
    return 1_000 * math.log10(1 + level * 0.1)


def route_bonus(selection_fraction: float) -> float:
    return 1 + 0.3 / (selection_fraction + 0.5)


def rebirth_inheritance(count: int) -> float:
    return 0.1 + 0.05 * min(count, 10) - 0.01 * max(0, count - 10)


def rebirth_points(count: int) -> float:
    return 100 * count + 50 * count**2 / (count + 5)


def rebirth_gap(difference: float) -> float:
    if difference < 0:
        raise ValueError("rebirth difference must be nonnegative")
    return math.sqrt(difference) * 0.1


def _scale(domain: tuple[float, float], output: tuple[float, float]):
    start, end = domain
    out_start, out_end = output
    span = end - start
    return lambda value: out_start + (value - start) / span * (out_end - out_start)


def _sample(start: float, end: float, count: int, function) -> list[tuple[float, float]]:
    if count <= 1:
        return [(start, function(start))]
    step = (end - start) / (count - 1)
    return [(start + index * step, function(start + index * step)) for index in range(count)]


def _normalized_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    start_value = points[0][1]
    span = points[-1][1] - start_value
    if math.isclose(span, 0, abs_tol=1e-12):
        raise ValueError("cannot normalize a flat series")
    return [(x_value, (y_value - start_value) / span * 100) for x_value, y_value in points]


def _panel_tick(value: float) -> str:
    absolute = abs(value)
    if absolute >= 100_000_000:
        scaled = value / 100_000_000
        precision = 0 if abs(scaled) >= 100 else 1
        formatted = f"{scaled:.{precision}f}"
        return (formatted.rstrip("0").rstrip(".") if precision else formatted) + "亿"
    if absolute >= 10_000:
        scaled = value / 10_000
        precision = 0 if abs(scaled) >= 100 else 1
        formatted = f"{scaled:.{precision}f}"
        return (formatted.rstrip("0").rstrip(".") if precision else formatted) + "万"
    if math.isclose(value, round(value), abs_tol=1e-9):
        return str(round(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _panel_boxes(count: int) -> list[tuple[float, float, float, float]]:
    left = PLOT_X + 18
    top = PLOT_Y + 18
    width = PLOT_W - 36
    height = PLOT_H - 36
    gap = 12
    if count == 1:
        return [(left, top, width, height)]
    if count == 2:
        panel_width = (width - gap) / 2
        return [(left + index * (panel_width + gap), top, panel_width, height) for index in range(2)]
    if count == 3:
        panel_width = (width - 2 * gap) / 3
        return [(left + index * (panel_width + gap), top, panel_width, height) for index in range(3)]
    panel_width = (width - gap) / 2
    panel_height = (height - gap) / 2
    return [
        (left + column * (panel_width + gap), top + row * (panel_height + gap), panel_width, panel_height)
        for row in range(2)
        for column in range(2)
    ]


def _line_panel(
    canvas: SvgCanvas,
    box: tuple[float, float, float, float],
    title: str,
    series: list[tuple[str, str, str | None, list[tuple[float, float]]]],
    *,
    x_range: tuple[float, float] | None = None,
    y_range: tuple[float, float] | None = None,
    x_label: str = "",
    y_label: str = "",
    zero_line: bool = False,
) -> tuple[Any, Any]:
    x, y, width, height = box
    all_points = [point for _label, _color, _dash, points in series for point in points]
    xs = [point[0] for point in all_points]
    ys = [point[1] for point in all_points]
    x_range = x_range or (min(xs), max(xs))
    if y_range is None:
        low, high = min(ys), max(ys)
        padding = (high - low) * 0.08 or 1
        y_range = (min(0, low) if low >= 0 else low - padding, high + padding)
    x_low, x_high = sorted(x_range)
    y_low, y_high = sorted(y_range)
    for label, _color, _dash, points in series:
        for point_x, point_y in points:
            if not (x_low - 1e-9 <= point_x <= x_high + 1e-9):
                raise ValueError(f"{label} x={point_x:g} falls outside panel range {x_range}")
            if not (y_low - 1e-9 <= point_y <= y_high + 1e-9):
                raise ValueError(f"{label} y={point_y:g} falls outside panel range {y_range}")
    canvas._rect(x, y, width, height, fill="#FBFDFF", stroke=GRID, radius=9)
    canvas._text(
        x + 10,
        y + 16,
        title,
        size=10.5,
        weight=750,
        fill=INK,
        data_role="panel-title",
    )

    # Series names live in a dedicated header lane.  A greedy row layout keeps
    # long labels out of the data region even in the three-column mini-panels.
    label_positions: list[tuple[float, float]] = []
    label_x = x + 10
    label_y = y + 36
    label_rows = 1
    for label, _color, _dash, _points in series:
        item_width = 30 + max(28, len(label) * 9)
        if label_x > x + 10 and label_x + item_width > x + width - 10:
            label_rows += 1
            label_x = x + 10
            label_y += 16
        label_positions.append((label_x, label_y))
        label_x += item_width + 10

    plot_left, plot_right = x + 34, x + width - 12
    plot_top, plot_bottom = y + 48 + (label_rows - 1) * 16, y + height - 36
    sx = _scale(x_range, (plot_left, plot_right))
    sy = _scale(y_range, (plot_bottom, plot_top))
    for ratio in (0, 0.5, 1):
        grid_y = plot_bottom + (plot_top - plot_bottom) * ratio
        canvas._line(plot_left, grid_y, plot_right, grid_y, stroke=GRID)
        value = y_range[0] + (y_range[1] - y_range[0]) * ratio
        canvas._text(
            plot_left - 5,
            grid_y + 3,
            _panel_tick(value),
            size=10,
            anchor="end",
            data_role="y-axis-tick",
        )
    canvas._line(plot_left, plot_bottom, plot_right, plot_bottom, stroke=INK, width=1.2)
    canvas._line(plot_left, plot_top, plot_left, plot_bottom, stroke=INK, width=1.2)
    if zero_line and y_range[0] < 0 < y_range[1]:
        canvas._line(plot_left, sy(0), plot_right, sy(0), stroke=CORAL, width=1.2, dash="5 4")
    for (label, color, dash, points), (series_x, series_y) in zip(series, label_positions):
        mapped = [(sx(px), sy(py)) for px, py in points]
        canvas._group_start(data_role="line-series", data_series_name=label)
        canvas._polyline(mapped, stroke=color, width=2.6, dash=dash)
        canvas._group_end()
        canvas._line(series_x, series_y - 4, series_x + 20, series_y - 4, stroke=color, width=2.6, dash=dash)
        canvas._text(
            series_x + 26,
            series_y,
            label,
            size=10,
            weight=700,
            fill=label_color(color),
            data_role="series-label",
        )
    canvas._text(
        plot_left,
        plot_bottom + 13,
        _panel_tick(x_range[0]),
        size=10,
        anchor="start",
        data_role="x-axis-tick",
    )
    canvas._text(
        plot_right,
        plot_bottom + 13,
        _panel_tick(x_range[1]),
        size=10,
        anchor="end",
        data_role="x-axis-tick",
    )
    if x_label:
        canvas._text(
            plot_right,
            y + height - 5,
            x_label,
            size=10,
            weight=650,
            anchor="end",
            data_role="x-axis-title",
        )
    if y_label:
        canvas._text(
            plot_left + 4,
            plot_top + 12,
            y_label,
            size=10,
            weight=650,
            data_role="y-axis-title",
        )
    return sx, sy


def _bar_panel(
    canvas: SvgCanvas,
    box: tuple[float, float, float, float],
    title: str,
    labels: list[str],
    values: list[float],
    *,
    colors: tuple[str, ...] = COLORS,
    threshold: float | None = None,
    compact_labels: bool = False,
) -> None:
    x, y, width, height = box
    canvas._rect(x, y, width, height, fill="#FBFDFF", stroke=GRID, radius=9)
    canvas._text(x + 10, y + 16, title, size=10.5, weight=750, fill=INK, data_role="panel-title")
    plot_left, plot_right = x + (10 if compact_labels else 30), x + width - 10
    plot_top, plot_bottom = y + 30, y + height - 30
    top_value = max([*values, threshold or 0]) * 1.12 or 1
    sy = _scale((0, top_value), (plot_bottom, plot_top))
    step = (plot_right - plot_left) / max(1, len(values))
    bar_width = max(5, step * 0.62)
    canvas._line(plot_left, plot_bottom, plot_right, plot_bottom, stroke=INK, width=1.1)
    if threshold is not None:
        canvas._line(
            plot_left,
            sy(threshold),
            plot_right,
            sy(threshold),
            stroke=CORAL,
            width=1.7,
            dash="6 4",
            data_role="threshold-line",
        )
        canvas._text(plot_right, sy(threshold) - 4, f"警戒 {threshold:g}", size=10, weight=700, fill=CORAL, anchor="end")
    for index, (label, value) in enumerate(zip(labels, values)):
        center = plot_left + step * (index + 0.5)
        top_y = sy(value)
        canvas._group_start(data_role="bar-mark", data_label=label, data_value=f"{value:g}")
        canvas._rect(center - bar_width / 2, top_y, bar_width, plot_bottom - top_y, fill=colors[index % len(colors)], radius=3)
        value_text = f"{value:g}"
        value_y = top_y - 4
        backdrop_width = max(18, len(value_text) * 7 + 8)
        if compact_labels:
            backdrop_width = min(step, backdrop_width)
        canvas._group_start(data_role="bar-value-label", data_value=value_text)
        canvas._rect(
            center - backdrop_width / 2,
            value_y - 11,
            backdrop_width,
            14,
            fill="#FBFDFF",
            radius=4,
        )
        canvas._text(center, value_y, value_text, size=10, weight=700, anchor="middle", data_role="bar-value-text")
        canvas._group_end()
        canvas._text(center, plot_bottom + 12, label, size=10, anchor="middle", data_role="x-axis-tick")
        canvas._group_end()


def _stacked_panel(
    canvas: SvgCanvas,
    box: tuple[float, float, float, float],
    title: str,
    components: list[tuple[str, float, str]],
    *,
    compact_legend: bool = False,
) -> None:
    x, y, width, height = box
    canvas._rect(x, y, width, height, fill="#FBFDFF", stroke=GRID, radius=9)
    canvas._text(x + 10, y + 18, title, size=11, weight=750, fill=INK, data_role="panel-title")
    total = sum(value for _label, value, _color in components)
    left = x + 28
    usable = width - 56

    widest_legend = max(
        72,
        max(24 + len(label) * 9 + len(f"{value:g}") * 7 for label, value, _color in components),
    )
    legend_columns = max(1, min(len(components), int((width - 28) // widest_legend)))
    legend_rows = math.ceil(len(components) / legend_columns)
    legend_cell_width = (width - 28) / legend_columns
    value_offset = legend_cell_width - 8
    if compact_legend:
        value_offset = min(value_offset, widest_legend + 12)
    for index, (label, value, color) in enumerate(components):
        row, column = divmod(index, legend_columns)
        legend_x = x + 14 + column * legend_cell_width
        legend_y = y + 42 + row * 19
        canvas._group_start(
            data_role="stacked-component-legend",
            data_label_placement="legend",
            data_component=label,
        )
        canvas._rect(legend_x, legend_y - 10, 11, 11, fill=color, radius=3)
        canvas._text(
            legend_x + 16,
            legend_y,
            label,
            size=10,
            weight=700,
            fill=label_color(color),
            data_role="stacked-component-label",
        )
        canvas._text(
            legend_x + value_offset,
            legend_y,
            f"{value:g}",
            size=10,
            weight=700,
            fill=INK,
            anchor="end",
            data_role="stacked-component-value",
        )
        canvas._group_end()

    bar_y = y + 58 + legend_rows * 19
    cursor = left
    for _label, value, color in components:
        segment = usable * value / total
        canvas._rect(cursor, bar_y, segment, 36, fill=color, radius=3)
        cursor += segment
    canvas._text(x + width - 28, bar_y + 55, f"总计 {total:g}", size=10, weight=750, fill=INK, anchor="end")


def _flow_panel(
    canvas: SvgCanvas,
    box: tuple[float, float, float, float],
    title: str,
    steps: list[tuple[str, str]],
) -> None:
    x, y, width, height = box
    canvas._rect(x, y, width, height, fill="#FBFDFF", stroke=GRID, radius=9)
    canvas._text(x + 10, y + 18, title, size=10.5, weight=750, fill=INK, data_role="panel-title")
    gap = 20
    card_width = (width - 28 - gap * (len(steps) - 1)) / len(steps)
    card_y = y + height / 2 - 32
    for index, (label, value) in enumerate(steps):
        card_x = x + 14 + index * (card_width + gap)
        canvas._rect(card_x, card_y, card_width, 64, fill="#EEF5FF", stroke="#C9DCF5", radius=8)
        canvas._text(card_x + card_width / 2, card_y + 24, label, size=10, weight=700, fill=BLUE_TEXT, anchor="middle")
        canvas._text(card_x + card_width / 2, card_y + 45, value, size=10, weight=750, fill=INK, anchor="middle")
        if index < len(steps) - 1:
            canvas._text(card_x + card_width + gap / 2, card_y + 37, "→", size=16, weight=750, fill=TEAL, anchor="middle")


def _heatmap_panel(
    canvas: SvgCanvas,
    box: tuple[float, float, float, float],
    title: str,
    x_labels: list[str],
    y_labels: list[str],
    values: list[list[float]],
    *,
    formula_number: FormulaRef,
    color: str,
    x_title: str,
    y_title: str,
) -> None:
    x, y, width, height = box
    canvas._group_start(
        data_section="heatmap-panel",
        data_formula_number=formula_number,
        data_series_color=color,
    )
    canvas._rect(x, y, width, height, fill="#FBFDFF", stroke=GRID, radius=9)
    canvas._text(x + 10, y + 18, title, size=10.5, weight=750, fill=INK, data_role="panel-title")
    canvas._text(x + 10, y + 37, y_title, size=10, weight=650, fill=MUTED)
    left, top = x + 54, y + 42
    grid_width, grid_height = width - 66, height - 78
    cell_width = grid_width / len(x_labels)
    cell_height = grid_height / len(y_labels)
    flat = [value for row in values for value in row]
    low, high = min(flat), max(flat)
    target_rgb = tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))
    pale_rgb = (239, 247, 252)
    for row_index, row in enumerate(values):
        for column_index, value in enumerate(row):
            ratio = (value - low) / (high - low or 1)
            cell_rgb = tuple(
                round(pale + (target - pale) * ratio)
                for pale, target in zip(pale_rgb, target_rgb)
            )
            cell_color = "#" + "".join(f"{channel:02X}" for channel in cell_rgb)
            cell_x = left + column_index * cell_width
            cell_y = top + row_index * cell_height
            canvas._rect(cell_x, cell_y, cell_width - 2, cell_height - 2, fill=cell_color, radius=3)
            canvas._text(
                cell_x + cell_width / 2,
                cell_y + cell_height / 2 + 3,
                f"{value:.0f}",
                size=10,
                weight=700,
                fill=best_text_color(cell_color),
                anchor="middle",
            )
    for index, label in enumerate(x_labels):
        canvas._text(
            left + (index + 0.5) * cell_width,
            top + grid_height + 10,
            label,
            size=10,
            anchor="middle",
            data_role="x-axis-tick",
        )
    for index, label in enumerate(y_labels):
        canvas._text(left - 5, top + (index + 0.5) * cell_height + 3, label, size=10, anchor="end")
    canvas._text(
        x + width - 10,
        y + height - 5,
        x_title,
        size=10,
        weight=650,
        fill=MUTED,
        anchor="end",
        data_role="x-axis-title",
    )
    canvas._group_end()


def _callout(
    canvas: SvgCanvas,
    point: tuple[float, float],
    label: tuple[float, float],
    value: str,
    *,
    color: str = CORAL,
) -> None:
    if canvas.interactive_tooltips:
        canvas.interactive_annotation(
            point[0],
            point[1],
            label[0],
            label[1],
            value,
            color=color,
            max_chars=16,
            preserve_tokens=True,
        )
    else:
        canvas.annotation(
            label[0],
            label[1],
            value,
            color=color,
            max_chars=16,
            preserve_tokens=True,
        )


def _canvas(spec: ChartSpec) -> SvgCanvas:
    return SvgCanvas(spec, chapter_label="CHAPTER 02", interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)


def render_chapter2_chart(spec: ChartSpec) -> str:
    canvas = _canvas(spec)
    slug = spec.slug

    if slug == "experience-models":
        boxes = _panel_boxes(4)
        models = [
            ("公式1：100+100(n−1)", BLUE, None, lambda level: 100 + 100 * (level - 1)),
            ("公式2：100+20n²", TEAL, "10 6", lambda level: 100 + 20 * level**2),
            ("公式3：100+0.5n³", CORAL, "3 5", lambda level: 100 + 0.5 * level**3),
            ("公式4：100×1.08^(n−1)", GOLD, "14 5 3 5", lambda level: 100 * 1.08 ** (level - 1)),
        ]
        for box, (label, color, dash, function) in zip(boxes, models):
            points = _normalized_points(_sample(1, 50, 60, function))
            _line_panel(
                canvas,
                box,
                label,
                [("归一后", color, dash, points)],
                x_range=(1, 50),
                y_range=(0, 100),
                x_label="等级",
                y_label="自身进度%",
            )

    elif slug == "piecewise-experience":
        box = _panel_boxes(1)[0]
        segments = [
            ("1–10级", BLUE, None, [(level, piecewise_experience(level)) for level in range(1, 11)]),
            ("11–30级", TEAL, "10 6", [(level, piecewise_experience(level)) for level in range(11, 31)]),
            ("31–60级", CORAL, "3 5", [(level, piecewise_experience(level)) for level in range(31, 61)]),
        ]
        sx, sy = _line_panel(canvas, box, "按原式分段（纵轴压缩到0–90k）", segments, x_range=(1, 60), y_range=(0, 90_000), x_label="等级", y_label="经验")
        for level, color in ((11, TEAL), (31, CORAL)):
            canvas._circle(sx(level), sy(piecewise_experience(level)), 3.5, fill=color, data_role="segment-start")
            canvas._text(sx(level - 0.5), sy(0) + 23, f"{level - 1}→{level}", size=10,
                         weight=700, anchor="middle", data_role="segment-boundary")
        _callout(canvas, (sx(10), sy(1_000)), (sx(12), sy(20_000)), "10→11：1000 跳到 2650")
        _callout(canvas, (sx(30), sy(34_000)), (sx(34), sy(50_000)), "30→31：34000 反降到 21150", color=GOLD)

    elif slug == "attribute-growth":
        boxes = _panel_boxes(4)
        rows = [
            ("公式6：100+20(n−1)", BLUE, None, lambda n: 100 + 20 * (n - 1)),
            ("公式9：100(1+0.01n^1.8)", TEAL, "10 6", lambda n: 100 * (1 + 0.01 * n**1.8)),
            ("公式10：100+200ln(1+0.1n)", CORAL, "3 5", lambda n: 100 + 200 * math.log(1 + 0.1 * n)),
            ("公式11：100+100√n", GOLD, "14 5 3 5", lambda n: 100 + 100 * math.sqrt(n)),
        ]
        for box, (label, color, dash, function) in zip(boxes, rows):
            points = _normalized_points(_sample(1, 60, 60, function))
            _line_panel(
                canvas,
                box,
                label,
                [("归一后", color, dash, points)],
                x_range=(1, 60),
                y_range=(0, 100),
                x_label="等级",
                y_label="自身进度%",
            )

    elif slug == "milestone-growth":
        box = _panel_boxes(1)[0]
        milestones = {10, 20, 30, 40}
        formula_points, table_points = [], []
        formula_total = table_total = 100
        for level in range(1, 41):
            formula_total += milestone_increment(level, normal=10, bonus=50, milestones=milestones, table_rule=False)
            table_total += milestone_increment(level, normal=10, bonus=50, milestones=milestones, table_rule=True)
            formula_points.append((level, formula_total))
            table_points.append((level, table_total))
        sx, sy = _line_panel(
            canvas,
            box,
            "原公式（替代） vs 示例表（相加）",
            [("原公式", BLUE, None, formula_points), ("示例表", CORAL, "10 6", table_points)],
            x_range=(1, 40),
            y_range=(100, 700),
            x_label="等级",
            y_label="累计属性",
        )
        _callout(canvas, (sx(10), sy(formula_points[9][1])), (sx(13), sy(560)), "10级：原式+50，示例表+60")

    elif slug == "attribute-bonus-order":
        _flow_panel(canvas, _panel_boxes(1)[0], "100基础 +20固定 → ×1.5百分比 → ×1.2特殊", [("基础", "100"), ("加固定", "120"), ("乘百分比", "180"), ("特殊乘区", "216")])

    elif slug == "enhancement-investment":
        boxes = _panel_boxes(3)
        sx1, sy1 = _line_panel(canvas, boxes[0], "强化成功率（%）", [("公式13", BLUE, None, _sample(1, 20, 40, lambda n: enhancement_probability(100, 0.12, n)))], y_range=(0, 100), x_label="尝试次数")
        tier_colors = ("#8DBAF8",) * 4 + (BLUE,) * 5 + ("#1558A6",)
        _bar_panel(
            canvas,
            boxes[1],
            "成本按5级跳档",
            [str(n) for n in range(1, 11)],
            [step_cost(100, n) for n in range(1, 11)],
            colors=tier_colors,
            compact_labels=True,
        )
        sx3, sy3 = _line_panel(canvas, boxes[2], "软上限后斜率减半", [("原始值", GRID, "3 5", [(v, v) for v in range(0, 201, 10)]), ("实际值", CORAL, None, [(v, soft_cap(v, threshold=100)) for v in range(0, 201, 10)])], x_range=(0, 200), y_range=(0, 200), x_label="原始值")
        _callout(canvas, (sx1(1), sy1(enhancement_probability(100, 0.12, 1))), (boxes[0][0] + 12, boxes[0][1] + 92), "第1次已衰减", color=BLUE)
        _callout(canvas, (sx3(100), sy3(100)), (boxes[2][0] + 8, boxes[2][1] + 90), "阈值100：之后每2点只生效1点")

    elif slug in {"weighted-power", "exercise-weighted-power"}:
        components = (
            [("ATK", 1_000, BLUE), ("DEF", 400, TEAL), ("HP", 500, CORAL), ("SPD", 400, GOLD)]
            if slug == "weighted-power"
            else [("ATK", 2_000, BLUE), ("DEF", 1_200, TEAL), ("HP", 2_000, CORAL), ("暴击", 600, GOLD), ("暴伤", 1_500, COLORS[4])]
        )
        _stacked_panel(canvas, _panel_boxes(1)[0], "每项已经乘过自己的权重", components, compact_legend=True)
        if slug == "weighted-power":
            x, y, _, _ = _panel_boxes(1)[0]
            canvas._text(x + 28, y + 176, "攻击 1000 × 1  +  防御 500 × 0.8  +  生命 5000 × 0.1  +  速度 80 × 5  =  2300 战力",
                         size=13, fill=INK, weight=650)

    elif slug == "synergy-effect-power":
        boxes = _panel_boxes(2)
        attacks = [500, 1_000, 1_500, 2_000]
        crits = [0.1, 0.3, 0.5, 0.7]
        _heatmap_panel(
            canvas,
            boxes[0],
            "暴击协同分（k=10，暴伤2倍）",
            [str(v) for v in attacks],
            [f"{v:.0%}" for v in crits],
            [[math.sqrt(atk * crit * 2) * 10 for atk in attacks] for crit in crits],
            formula_number=16,
            color=BLUE,
            x_title="攻击ATK",
            y_title="暴击率",
        )
        probs = [0.1, 0.3, 0.5, 0.8]
        freqs = [1, 2, 4, 8]
        _heatmap_panel(
            canvas,
            boxes[1],
            "特效期望（价值100/次）",
            [f"{v:.0%}" for v in probs],
            [f"{v}/分" for v in freqs],
            [[prob * 100 * freq for prob in probs] for freq in freqs],
            formula_number=17,
            color=TEAL,
            x_title="触发概率",
            y_title="每分钟频率",
        )

    elif slug == "combat-match-score":
        boxes = _panel_boxes(2)
        _flow_panel(
            canvas,
            boxes[0],
            "100×0.9×1.2×0.8=86.4",
            [("基础战力", "100"), ("职业", "×0.9"), ("操作", "×1.2"), ("适配", "×0.8"), ("结果", "86.4")],
        )
        _stacked_panel(canvas, boxes[1], "匹配分贡献（四项都先归一到100）", [("战力40", 40, BLUE), ("段位30", 30, TEAL), ("胜率20", 20, CORAL), ("近期10", 10, GOLD)], compact_legend=True)

    elif slug == "power-compression":
        boxes = _panel_boxes(2)
        sx1, sy1 = _line_panel(canvas, boxes[0], "对数压缩", [("公式20A", BLUE, "10 6", _sample(1, 1_000_000, 80, lambda value: 10_000 * math.log10(value)))], x_range=(1, 1_000_000), y_range=(0, 60_000), x_label="旧战力")
        sx2, sy2 = _line_panel(canvas, boxes[1], "服务器平均=10000", [("公式20", TEAL, None, _sample(0.2, 2.0, 60, lambda ratio: ratio * 10_000))], x_range=(0.2, 2), y_range=(0, 20_000), x_label="个人÷服均")
        _callout(canvas, (sx1(1_000_000), sy1(60_000)), (boxes[0][0] + 28, boxes[0][1] + 88), "100万压成6万")
        _callout(canvas, (sx2(1), sy2(10_000)), (boxes[1][0] + 28, boxes[1][1] + 88), "等于服均 → 10000", color=TEAL)

    elif slug == "breakthrough-attribute":
        box = _panel_boxes(1)[0]
        series = []
        for index, count in enumerate((0, 1, 3, 5)):
            series.append((f"{count}突", COLORS[index], None if index == 0 else ("10 6" if index == 1 else "3 5"), _sample(0, 20, 41, lambda excess, c=count: breakthrough_attribute(100, c, excess))))
        sx, sy = _line_panel(canvas, box, "基础属性100", series, x_range=(0, 20), y_range=(90, 250), x_label="超出等级", y_label="突破后属性")
        _callout(canvas, (sx(20), sy(breakthrough_attribute(100, 5, 20))), (sx(10), sy(210)), "5突+20级 → 240")

    elif slug == "rebirth-loop":
        boxes = _panel_boxes(3)
        sx1, sy1 = _line_panel(canvas, boxes[0], "等级换点数", [("公式22", BLUE, "10 6", [(level, math.floor(level / 10)) for level in range(1, 101)])], x_range=(1, 100), y_range=(0, 11), x_label="当前等级")
        sx2, sy2 = _line_panel(canvas, boxes[1], "累计收益", [("公式23", TEAL, None, [(n, rebirth_total_yield(100, n)) for n in range(0, 21)])], x_range=(0, 20), y_range=(0, 4_200), x_label="转生次数")
        sx3, sy3 = _line_panel(canvas, boxes[2], "下轮经验倍率", [("公式24", CORAL, "3 5", [(n, 1 + 0.5 * n) for n in range(0, 21)])], x_range=(0, 20), y_range=(0, 12), x_label="转生次数")
        _callout(canvas, (sx1(10), sy1(1)), (boxes[0][0] + 8, boxes[0][1] + 90), "每跨10级才多1点", color=BLUE)
        _callout(canvas, (sx3(20), sy3(11)), (boxes[2][0] + 8, boxes[2][1] + 90), "20转已到11倍且无上限")

    elif slug == "material-demand":
        _bar_panel(canvas, _panel_boxes(1)[0], "基础需求20", [f"第{stage}次" for stage in range(1, 9)], [material_demand(20, stage) for stage in range(1, 9)])

    elif slug == "pokemon-stats":
        boxes = _panel_boxes(3)
        core = 2 * 100 + 31 + math.floor(252 / 4)
        non_hp = lambda level: math.floor((core * level / 100 + 5) * 1.0)
        hp = lambda level: math.floor(core * level / 100 + level + 10)
        _line_panel(canvas, boxes[0], "非HP属性", [("公式26", BLUE, None, [(level, non_hp(level)) for level in range(1, 101)])], x_range=(1, 100), y_range=(0, 310), x_label="等级")
        _line_panel(canvas, boxes[1], "HP属性", [("公式27", TEAL, "10 6", [(level, hp(level)) for level in range(1, 101)])], x_range=(1, 100), y_range=(0, 410), x_label="等级")
        _stacked_panel(canvas, boxes[2], "100级近似差异来源", [("种族×2", 200, CORAL), ("IV", 31, GOLD), ("EV÷4", 63, COLORS[4])], compact_legend=True)

    elif slug == "genshin-investment":
        boxes = _panel_boxes(2)
        _stacked_panel(canvas, boxes[0], "攻击构成示例", [("基础×等级", 800, BLUE), ("突破加成", 120, CORAL)], compact_legend=True)
        _flow_panel(canvas, boxes[1], "单位链：总需求不应再乘刷新次数", [("体力需求", "1800体力"), ("除以180", "10组"), ("乘160", "1600原石")])

    elif slug == "mmo-growth":
        boxes = _panel_boxes(2)
        def mmo_exp(level: float) -> float:
            factor = 1 if level <= 30 else 1 + 0.03 * (level - 30)
            return 1_000 * level**2.2 * factor
        sx1, sy1 = _line_panel(canvas, boxes[0], "经验：30级前乘区假设为1", [("公式31", BLUE, "10 6", _sample(1, 60, 80, mmo_exp))], x_range=(1, 60), x_label="等级")
        sx2, sy2 = _line_panel(canvas, boxes[1], "版本属性：每版×3", [("公式32", CORAL, "3 5", [(n, 100 * 3**n) for n in range(0, 7)])], x_range=(0, 6), y_range=(0, 80_000), x_label="版本n")
        _callout(canvas, (sx1(30), sy1(mmo_exp(30))), (boxes[0][0] + 8, boxes[0][1] + 92), "条件写法有歧义：此图采用分段假设")
        _callout(canvas, (sx2(5), sy2(24_300)), (boxes[1][0] + 8, boxes[1][1] + 92), "5个版本=243倍")

    elif slug == "level-stat-squish":
        boxes = _panel_boxes(2)
        sx1, sy1 = _line_panel(canvas, boxes[0], "等级压缩（向上取整）", [("公式33", BLUE, "10 6", [(level, math.ceil(level / 120 * 50)) for level in range(1, 121)])], x_range=(1, 120), y_range=(0, 52), x_label="旧等级")
        sx2, sy2 = _line_panel(canvas, boxes[1], "属性0.3次幂（k=100）", [("公式34", TEAL, "3 5", _sample(1, 1_000_000, 80, lambda value: value**0.3 * 100))], x_range=(1, 1_000_000), y_range=(0, 7_000), x_label="旧属性")
        _callout(canvas, (sx1(120), sy1(50)), (boxes[0][0] + 8, boxes[0][1] + 90), "120级 → 50级")
        _callout(canvas, (sx2(1_000_000), sy2(1_000_000**0.3 * 100)), (boxes[1][0] + 8, boxes[1][1] + 90), "100万被压成约6310", color=TEAL)

    elif slug == "chapter-growth-map":
        boxes = _panel_boxes(2)
        _flow_panel(canvas, boxes[0], "经验模型：先定目标，再选函数", [("输入", "等级/阶段/时长"), ("规则", "线性/分段/指数"), ("输出", "每级经验Eₙ")])
        _flow_panel(canvas, boxes[1], "属性模型：四类来源相加", [("基础成长", "等级"), ("突破", "阶段"), ("装备", "Build"), ("系统", "长期")])

    elif slug == "level-gap-control":
        box = _panel_boxes(1)[0]
        points = list(range(-30, 31))
        uncontrolled = [(diff, (1 + diff * 0.02) ** 4) for diff in points]
        clamped = [(diff, level_damage_multiplier(diff)) for diff in points]
        sx, sy = _line_panel(canvas, box, "同一等级差：无约束倍率 vs 伤害钳制", [("公式37", CORAL, "3 5", uncontrolled), ("公式38", BLUE, None, clamped)], x_range=(-30, 30), y_range=(0, 7.0), x_label="等级差", y_label="倍率")
        _callout(canvas, (sx(25), sy(1.5)), (sx(3), sy(2.4)), "钳制在±25级后停住0.5/1.5")

    elif slug == "growth-cliff":
        box = _panel_boxes(1)[0]
        ratios = [1.05, 1.1, 1.12, 1.55, 1.2, 1.18, 1.8, 1.15]
        _bar_panel(canvas, box, "相邻等级停留时间比", [str(level) for level in range(18, 26)], ratios, threshold=1.5)
        _callout(canvas, (box[0] + box[2] * 0.48, box[1] + 60), (box[0] + 80, box[1] + 95), "21级和24级越过1.5警戒线")

    elif slug == "inflation-control":
        boxes = _panel_boxes(2)
        _bar_panel(canvas, boxes[0], "月度通胀率（%）", ["1月", "2月", "3月", "4月", "5月"], [4, 6, 9, 16, 7], threshold=10)
        rate = math.log(2) / 10
        sx2, sy2 = _line_panel(canvas, boxes[1], "上限1000，10级到一半", [("公式41", BLUE, "10 6", _sample(0, 60, 80, lambda level: saturated_attribute(1_000, rate, level)))], x_range=(0, 60), y_range=(0, 1_050), x_label="等级")
        _callout(canvas, (boxes[0][0] + boxes[0][2] * 0.72, boxes[0][1] + 62), (boxes[0][0] + 8, boxes[0][1] + 92), "4月16%越过警戒线")
        _callout(canvas, (sx2(10), sy2(500)), (boxes[1][0] + 8, boxes[1][1] + 92), "10级=上限的一半", color=BLUE)

    elif slug == "choice-rate-suppression":
        box = _panel_boxes(1)[0]
        pct_points = [(pct, choice_suppression(pct)) for pct in range(0, 101, 2)]
        fraction = [(pct, choice_suppression(pct / 100)) for pct in range(0, 101, 2)]
        sx, sy = _line_panel(canvas, box, "同一选择率，两种输入方式得到的抑制系数", [("按百分点0–100", CORAL, None, pct_points), ("按比例0–1", BLUE, "10 6", fraction)], x_range=(0, 100), y_range=(0, 1.05), x_label="显示选择率（%）")
        _callout(canvas, (sx(50), sy(choice_suppression(50))), (sx(10), sy(0.65)), "50%：输入50→0.167；输入0.5→0.952")

    elif slug == "reward-cadence":
        box = _panel_boxes(1)[0]
        series = []
        for index, base in enumerate((5, 15, 30)):
            series.append((f"基础{base}分钟", COLORS[index], None if index == 0 else ("10 6" if index == 1 else "3 5"), _sample(1, 100, 70, lambda level, b=base: reward_interval(b, level))))
        sx, sy = _line_panel(canvas, box, "奖励间隔随等级拉长", series, x_range=(1, 100), y_range=(0, 65), x_label="等级", y_label="分钟")
        _callout(canvas, (sx(100), sy(reward_interval(15, 100))), (sx(45), sy(52)), "100级：15分钟基础变成30分钟")

    elif slug == "exercise-log-growth":
        box = _panel_boxes(1)[0]
        sx, sy = _line_panel(canvas, box, "对数增长到10000级仍未水平", [("公式45", BLUE, "10 6", _sample(1, 10_000, 100, log_growth))], x_range=(1, 10_000), y_range=(0, 3_100), x_label="等级", y_label="实际属性")
        _callout(canvas, (sx(10_000), sy(log_growth(10_000))), (sx(4_000), sy(2_700)), "仍在增长：没有真正上限")

    elif slug == "exercise-route-balance":
        box = _panel_boxes(1)[0]
        sx, sy = _line_panel(canvas, box, "选择率越高，加成越少但始终>1", [("公式46", TEAL, "10 6", _sample(0, 1, 80, route_bonus))], x_range=(0, 1), y_range=(1, 1.65), x_label="选择率0–1", y_label="加成")
        _callout(canvas, (sx(1), sy(1.2)), (sx(0.4), sy(1.5)), "100%热门仍有1.2倍：并未削弱")

    elif slug == "exercise-rebirth":
        boxes = _panel_boxes(3)
        sx1, sy1 = _line_panel(canvas, boxes[0], "继承率", [("公式47", CORAL, None, [(n, rebirth_inheritance(n) * 100) for n in range(0, 81)])], x_range=(0, 80), y_range=(-15, 65), x_label="转生次数", y_label="%", zero_line=True)
        sx2, sy2 = _line_panel(canvas, boxes[1], "点数", [("公式48", BLUE, "10 6", [(n, rebirth_points(n)) for n in range(0, 31)])], x_range=(0, 30), y_range=(0, 4_500), x_label="转生次数")
        sx3, sy3 = _line_panel(canvas, boxes[2], "PVP实际差距", [("公式49", TEAL, "3 5", [(d, rebirth_gap(d) * 100) for d in range(0, 21)])], x_range=(0, 20), y_range=(0, 50), x_label="非负转生差", y_label="%")
        _callout(canvas, (sx1(71), sy1(-1)), (boxes[0][0] + 6, boxes[0][1] + 90), "71转后原式出现负继承")
        _callout(canvas, (sx3(10), sy3(math.sqrt(10) * 10)), (boxes[2][0] + 6, boxes[2][1] + 90), "转生差10 → 31.6%", color=TEAL)

    else:
        raise KeyError(f"no Chapter 2 renderer registered for {slug}")

    return canvas.document()


CHAPTER_CONFIG = ChapterChartConfig(
    chapter_key="chapter2",
    chapter_label="CHAPTER 02",
    asset_subdir="chapter2",
    cache_key="chapter2.md",
    expected_formula_count=49,
    specs=chapter2_chart_specs,
    renderer=render_chapter2_chart,
    interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS,
)


def generate_all(output_dir: Path) -> list[Path]:
    return _generate_configured_assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    """Return Chapter 2's progressive-enhancement figure markup."""

    return _configured_figure_markup(CHAPTER_CONFIG, spec)


_HTML_LIST_HOST_SLUGS: dict[str, str] = {
    "enhancement-investment": "</ul>",
    "power-compression": "</ol>",
    "pokemon-stats": "</ul>",
    "level-gap-control": "</ol>",
    "inflation-control": "</ol>",
    "choice-rate-suppression": "</ol>",
}

_MARKDOWN_SECTION_BOUNDARIES: dict[str, str] = {
    "enhancement-investment": "\n## 2.4",
    "power-compression": "\n## 2.5",
    "pokemon-stats": "\n#### 经济系统整合",
    "level-gap-control": "\n### 2.8.2",
    "inflation-control": "\n### 2.8.4",
    "choice-rate-suppression": "\n### 2.8.5",
}

_EXERCISE_SLUGS = frozenset(
    {
        "exercise-weighted-power",
        "exercise-log-growth",
        "exercise-route-balance",
        "exercise-rebirth",
    }
)


def _chapter_formula_matches(document: str, *, html_mode: bool) -> list[re.Match[str]]:
    formula_pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    if html_mode:
        article_start, article_end = article_inner_bounds(document)
        matches = list(formula_pattern.finditer(document, article_start, article_end))
        anchor_region = document[article_start:article_end]
    else:
        matches = list(formula_pattern.finditer(document))
        anchor_region = document

    if len(matches) != CHAPTER_CONFIG.expected_formula_count:
        raise ValueError(
            f"expected {CHAPTER_CONFIG.expected_formula_count} display formulas in chapter2, found {len(matches)}"
        )
    for number, (match, signature) in enumerate(zip(matches, DISPLAY_FORMULA_SIGNATURES), 1):
        if signature not in html_lib.unescape(match.group(1)):
            raise ValueError(f"formula {number} drifted from its Chapter 2 chart mapping")
    for number, anchor in EXTRA_FORMULA_ANCHORS.items():
        if anchor_region.count(anchor) != 1:
            raise ValueError(f"formula {number} anchor is missing or ambiguous")
    return matches


def _find_required_boundary(document: str, token: str, start: int, slug: str) -> int:
    boundary = document.find(token, start)
    if boundary == -1:
        raise ValueError(f"could not find semantic host boundary {token!r} for {slug}")
    return boundary


def _chart_anchor_end(
    document: str,
    matches: list[re.Match[str]],
    spec: ChartSpec,
    *,
    html_mode: bool,
) -> int:
    final_ref = spec.formula_numbers[-1]
    if final_ref == "14A":
        if html_mode:
            article_start, article_end = article_inner_bounds(document)
            anchor_start = document.find(EXTRA_FORMULA_ANCHORS["14A"], article_start, article_end)
        else:
            anchor_start = document.find(EXTRA_FORMULA_ANCHORS["14A"])
        return anchor_start + len(EXTRA_FORMULA_ANCHORS["14A"])
    return matches[int(final_ref) - 1].end()


def _insertion_point(
    document: str,
    matches: list[re.Match[str]],
    spec: ChartSpec,
    *,
    html_mode: bool,
) -> int:
    anchor_end = _chart_anchor_end(document, matches, spec, html_mode=html_mode)
    if html_mode:
        closing_tag = _HTML_LIST_HOST_SLUGS.get(spec.slug)
        if closing_tag is not None:
            boundary = _find_required_boundary(document, closing_tag, anchor_end, spec.slug)
            return boundary + len(closing_tag)
        paragraph_end = _find_required_boundary(document, "</p>", anchor_end, spec.slug)
        return paragraph_end + len("</p>")
    section_boundary = _MARKDOWN_SECTION_BOUNDARIES.get(spec.slug)
    if section_boundary is not None:
        return _find_required_boundary(document, section_boundary, anchor_end, spec.slug)
    line_end = document.find("\n", anchor_end)
    return line_end + 1 if line_end != -1 else anchor_end


def _replace_existing_figure(document: str, spec: ChartSpec) -> str:
    marker = f"<!-- formula-chart:{spec.slug} -->"
    marker_count = document.count(marker)
    if marker_count > 1:
        raise ValueError(f"duplicate formula chart marker for {spec.slug}")
    if marker_count == 0:
        return document
    existing_figure = re.compile(
        rf"<!-- formula-chart:{re.escape(spec.slug)} -->\s*"
        r'<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>',
        re.DOTALL,
    )
    refreshed, count = existing_figure.subn(
        lambda _match: formula_figure_markup(spec),
        document,
        count=1,
    )
    if count != 1:
        raise ValueError(f"formula chart marker for {spec.slug} is not followed by its figure")
    return refreshed


def remove_answer_figures(document: str) -> str:
    """Keep the standalone exercise SVGs, but leave in-chapter rendering to the live labs."""
    return re.sub(
        r'<!-- formula-chart:exercise-[\w-]+ -->\s*<figure\b.*?</figure>\n?',
        '', document, flags=re.DOTALL,
    )


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    """Insert the Chapter 2 body charts at semantic reading boundaries.

    Display-formula signatures and the two explicit inline/text anchors are
    validated before any content is changed. Existing figures are refreshed
    in place, so repeated generation is byte-stable.
    """

    document = remove_answer_figures(document)
    matches = _chapter_formula_matches(document, html_mode=html_mode)
    specs = [spec for spec in chapter2_chart_specs() if spec.slug not in _EXERCISE_SLUGS]
    missing = [spec for spec in specs if f"<!-- formula-chart:{spec.slug} -->" not in document]
    insertion_jobs = [
        (_insertion_point(document, matches, spec, html_mode=html_mode), spec)
        for spec in missing
    ]
    result = document
    for insertion_point, spec in sorted(insertion_jobs, key=lambda job: job[0], reverse=True):
        result = (
            result[:insertion_point]
            + "\n"
            + formula_figure_markup(spec)
            + "\n"
            + result[insertion_point:]
        )
    for spec in specs:
        result = _replace_existing_figure(result, spec)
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
    output_dirs = list(
        arguments.output
        or [
            repo_root / "assets" / "formula-charts" / "chapter2",
            repo_root / "html" / "assets" / "formula-charts" / "chapter2",
        ]
    )
    if arguments.markdown is not None and arguments.html is not None:
        linked_output_dirs = [
            arguments.markdown.parent / "assets" / "formula-charts" / "chapter2",
            arguments.html.parent / "assets" / "formula-charts" / "chapter2",
        ]
        resolved_outputs = {path.resolve() for path in output_dirs}
        for linked_output in linked_output_dirs:
            if linked_output.resolve() not in resolved_outputs:
                output_dirs.append(linked_output)
                resolved_outputs.add(linked_output.resolve())

    for output_dir in output_dirs:
        generate_all(output_dir)
    print(
        f"Generated {len(chapter2_chart_specs())} SVG charts in {len(output_dirs)} output "
        f"director{'y' if len(output_dirs) == 1 else 'ies'}."
    )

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
        print(f"Injected {injected_html.count('<!-- formula-chart:')} chart figures into Markdown and HTML.")
        if arguments.cache is not None and serialized_cache is not None:
            arguments.cache.write_text(serialized_cache, encoding="utf-8")
            print(f"Synchronized {CHAPTER_CONFIG.cache_key} in {arguments.cache}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
