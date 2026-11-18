#!/usr/bin/env python3
"""Generate deterministic, standalone SVG companions for Chapter 4 formulas."""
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
    from tools.generate_formula_charts import BLUE, CORAL, TEAL, GOLD, ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks
    from tools.generate_chapter2_formula_charts import _panel_boxes, _line_panel, _bar_panel, _heatmap_panel, _sample, _callout, _flow_panel, _stacked_panel
except ModuleNotFoundError:
    from formula_chart_core import ChapterChartConfig, article_inner_bounds, formula_figure_markup as _markup, generate_all as _assets
    from generate_formula_charts import BLUE, CORAL, TEAL, GOLD, ChartSpec, FormulaGuide, SvgCanvas, extract_formula_blocks
    from generate_chapter2_formula_charts import _panel_boxes, _line_panel, _bar_panel, _heatmap_panel, _sample, _callout, _flow_panel, _stacked_panel

DISPLAY_FORMULA_SIGNATURES = (
    r'\text{技能伤害} =', r'100 + 0.8', r'50 \times \ln', r'30 \times \sqrt',
    r'\frac{\text{主属性}}{250}', r'\lfloor\text{等级}/3', r'\text{资源消耗} +',
    r'\text{命中率}', r'\frac{1}{1 +', r'\min(\text{CDR}, 40)',
    r'\text{单独释放总收益}', r'\text{执行成功率}', r'\text{资源层数})^{1.2}',
    r'0.8^{n-1}', r'0.2 \times \text{连携深度}', r'\text{控制价值}',
    r'\text{空档期占比}', r'\text{uptime}', r'\text{GCD利用率}',
    r'\text{总生成资源}', r'\text{等级}^{1.5}', r'\text{层级系数}',
    r'\text{可行性比率}', r'p_i \log p_i', r'\text{操作难度}^{-1}',
    r'0.6 \times', r'0.9^i',
)

# Plain-language expressions stay short enough for the shared formula cards.
FORMULA_DETAILS = {
    1: ('技能伤害', '(基础+系数×属性)×等级×其他', '固定基础100、系数0.6；乘区依次相乘'),
    2: ('线性伤害', '100+0.8×攻击', '攻击每增加100，伤害增加80'),
    3: ('对数伤害', '100+50ln(1+攻击/100)', '边际收益递减；攻击必须大于−100'),
    4: ('复合伤害', '100+0.6攻击+30√攻击', '攻击2500时两项成长各1500；此前根号项主导，此后线性项主导'),
    5: ('多属性伤害', '基础×(1+主/250)(1+副/500)×暴击', '暴击期望=1+暴率×(暴伤−1)'),
    6: ('复合等级成长', '(100+15L)(1+0.05⌊L/3⌋)', '图中也对照两条行内公式；固定式1级为120却与表格100冲突，复合式首次在3级跳档'),
    7: ('资源口径效率', '效果/(消耗+CD×恢复)', '按原式恢复越快效率越低；不是吞吐量'),
    8: ('实战效率', '效果×命中×场景/(CD+施法+等待)', '命中与场景率均为0到1，避免场景折损重叠'),
    9: ('急速冷却', '基础CD/(1+CDR/100)', '急速40对应减CD28.57%，不是线性减CD'),
    10: ('软上限折算', 'min(CDR,40)+0.5max(CDR−40,0)', '文字写30，公式在40；折半后没有硬上限'),
    11: ('名义连携收益', '单放总收益×(1+加成)', '演示基准550与加成32.7%'),
    12: ('实际连携收益', '基础×连携×时机×成功率', '失败风险会降低名义连携收益'),
    13: ('资源层数强化', '基础×(1+0.3层数)^1.2', '超线性增长，5层约3.003倍'),
    14: ('连携边际加成', '基础加成×0.8^(n−1)', '第1次从基础加成开始，后续逐次衰减'),
    15: ('连携资源消耗', '基础消耗×(1+0.2深度)', '深度越高，成本线性上升'),
    16: ('连携评分', '输出×控制×生存/(难度×资源)', '资源投入用消耗占比，不能为零'),
    17: ('循环DPS', '总伤害/循环时间×(1−空档)', '总时间若已含空档，再乘会重复折减'),
    18: ('实战DPS', '理论DPS×执行×uptime×位置', '各系数使用0到1的比例'),
    19: ('GCD利用率', '释放时间/战斗时间×100%', '瞬发技能也占GCD，不能只用施法时间'),
    20: ('资源效率', '使用资源/生成资源×100%', '有初始库存时可超过100%，非通用上限'),
    21: ('累计天赋点', '⌊0.5L+0.1L^1.5⌋', '30级31点，60级76点；取整保留台阶'),
    22: ('天赋效果', '基础×(1+0.2投入)×层级', '0点时仍有基础值，解锁条件须另行定义'),
    23: ('有效Build数', '理论总数×可行性比率', '理论100种、可行8%，期望8种'),
    24: ('Build分布熵', '−Σp log₂p', 'log2示例2.609 bit；使用不等于可行'),
    25: ('Build综合评分', '0.4输出+0.3生存+0.2功能+0.1/难度', '各维度先归一，难度必须大于零'),
    26: ('最弱Build底线', '最弱DPS/最强DPS≥0.6', '同职责、同场景与装备口径下比较'),
    27: ('递减叠加', '1+Σ加成ᵢ×0.9^i', '下标从0或1会改变结果；顺序也会改变结果'),
}

SPEC_ROWS = (
    ('skill-damage-model', (1,), '技能伤害的乘区拆解', '固定乘区，观察属性推动最终伤害'),
    ('damage-growth-models', (2,3,4,5), '伤害成长与属性配比', '前三式比较攻击成长；多属性式独立展示'),
    ('skill-level-growth', (6,), '每三级一次的复合成长', '保留整数等级，不把台阶解释成连续成长'),
    ('efficiency-models', (7,8), '两种效率口径', '资源口径和时间口径分别阅读，单位不同'),
    ('cooldown-reduction', (9,10), '急速冷却与软上限', '先折算有效急速，再计算冷却'),
    ('combo-benefit', (11,12), '连携收益与执行风险', '名义收益与实际收益不能直接等同'),
    ('resource-stack-damage', (13,), '资源层数的超线性强化', '观察层数增长与边际增益同时变大'),
    ('combo-depth-tradeoff', (14,15), '连携深度的收益与成本', '边际收益下降，资源成本持续上升'),
    ('combo-score', (16,), '连携评分对难度和消耗的敏感性', '其余乘区固定，只比较难度和资源投入'),
    ('rotation-dps', (17,18), '循环输出如何折损', '空档和执行折损分别解释，避免重复折减'),
    ('rotation-utilization', (19,20), '时间利用率与资源利用率', '两种覆盖率不等于DPS，可独立诊断循环'),
    ('talent-point-curve', (21,), '天赋点数的整数成长', '等级越高增长越快，取整产生小台阶'),
    ('talent-effect', (22,), '天赋投入与层级乘区', '比较相同投入在不同层级下的结果'),
    ('build-diversity', (23,24), 'Build可行性与分布熵', '数量和分布是两项指标，熵需要指定对数底'),
    ('build-score', (25,), '归一后的Build综合评分', '各分项使用相同标度后才可加权比较'),
    ('build-floor', (26,), '最弱Build的相对底线', '固定最强DPS为100，对照60%的底线'),
    ('stacking-diminishing-bonus', (27,), '递减叠加的下标与顺序', '同一组加成，不同下标或排序会改变总乘数'),
)
COLORS = (BLUE, CORAL, TEAL, GOLD)
GUIDE_STYLES = {slug: tuple(('line', COLORS[i%4], '7 4' if i%2 else None) for i in range(len(numbers))) for slug,numbers,_,_ in SPEC_ROWS}
for _slug, _styles in {'skill-damage-model': ('component',), 'combo-benefit': ('bar','bar'), 'combo-score': ('bar',), 'rotation-utilization': ('component','component'), 'build-diversity': ('bar','bar'), 'build-score': ('bar',)}.items():
    GUIDE_STYLES[_slug] = tuple((kind, COLORS[i % 4], None) for i,kind in enumerate(_styles))
GUIDE_STYLES['damage-growth-models'] = (('line',BLUE,None),('line',CORAL,'7 4'),('line',TEAL,None),('heatmap',GOLD,None))
INTERACTIVE_TOOLTIP_SLUGS = frozenset(slug for slug,_,_,_ in SPEC_ROWS if slug not in {'skill-damage-model','combo-score','rotation-utilization','build-score'})
RENDERER_REGISTRY = {slug: 'chapter4' for slug,_,_,_ in SPEC_ROWS}


def chapter4_chart_specs() -> list[ChartSpec]:
    return [ChartSpec(slug, numbers, title, title+'；'+reading, reading,
        '；'.join(FORMULA_DETAILS[n][2] for n in numbers),
        tuple(FormulaGuide(n, FORMULA_DETAILS[n][1], FORMULA_DETAILS[n][2], name=FORMULA_DETAILS[n][0], series=GUIDE_STYLES[slug][i][0], color=GUIDE_STYLES[slug][i][1], dash=GUIDE_STYLES[slug][i][2]) for i,n in enumerate(numbers)),
        reading) for slug,numbers,title,reading in SPEC_ROWS]


def _positive(value: float, name: str = 'denominator') -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f'{name} must be positive and finite')
    return value


def _fraction(value: float) -> float:
    if not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError('fraction must be between zero and one')
    return value


def skill_damage(base, coefficient, attribute, level_bonus, other_bonus):
    return (base + coefficient * attribute) * level_bonus * other_bonus


def linear_damage(attack):
    return 100 + 0.8 * attack


def log_damage(attack):
    return 100 + 50 * math.log(_positive(1 + attack / 100, 'log argument'))


def hybrid_damage(attack):
    if attack < 0:
        raise ValueError('attack cannot be negative')
    return 100 + 0.6 * attack + 30 * math.sqrt(attack)


def critical_expectation(rate, multiplier):
    return 1 + _fraction(rate) * (multiplier - 1)


def multi_attribute_damage(base, main, secondary, crit_rate, crit_multiplier):
    return base * (1 + main / 250) * (1 + secondary / 500) * critical_expectation(crit_rate, crit_multiplier)


def compound_skill_effect(level):
    return (100 + 15 * level) * (1 + 0.05 * math.floor(level / 3))


def skill_efficiency(effect, cost, cooldown, regeneration):
    return effect / _positive(cost + cooldown * regeneration)


def practical_efficiency(effect, hit, scene, cooldown, cast, wait):
    return effect * _fraction(hit) * _fraction(scene) / _positive(cooldown + cast + wait)


def actual_cooldown(base, cdr):
    if cdr < 0:
        raise ValueError('haste cannot be negative')
    return base / _positive(1 + cdr / 100)


def effective_cdr(cdr):
    if not math.isfinite(cdr) or cdr < 0:
        raise ValueError('haste cannot be negative or non-finite')
    return min(cdr, 40) + 0.5 * max(cdr - 40, 0)


def combo_benefit(base, bonus):
    return base * (1 + bonus)


def actual_combo_benefit(base, combo, timing, success):
    return base * combo * timing * _fraction(success)


def resource_stack_multiplier(stacks):
    if stacks < 0:
        raise ValueError('stacks cannot be negative')
    return (1 + 0.3 * stacks) ** 1.2


def diminishing_combo_bonus(base, number):
    if number < 1:
        raise ValueError('combo number starts at one')
    return base * 0.8 ** (number - 1)


def combo_cost(base, depth):
    return base * (1 + 0.2 * depth)


def combo_score(output, control, survival, difficulty, resources):
    return output * control * survival / _positive(difficulty * resources)


def rotation_dps(damage, total_time, idle):
    return damage / _positive(total_time) * (1 - _fraction(idle))


def practical_dps(theoretical, execution, uptime, position):
    return theoretical * _fraction(execution) * _fraction(uptime) * _fraction(position)


def gcd_utilization(cast_time, total_time):
    return cast_time / _positive(total_time) * 100


def resource_efficiency(used, generated):
    return used / _positive(generated) * 100


def talent_points(level):
    if level < 0:
        raise ValueError('level cannot be negative')
    return math.floor(0.5 * level + 0.1 * level ** 1.5)


def talent_effect(base, points, tier):
    return base * (1 + 0.2 * points) * tier


def viable_build_count(total, feasibility):
    return total * _fraction(feasibility)


def build_entropy(shares, *, base):
    if not math.isfinite(base) or base <= 0 or base == 1:
        raise ValueError('invalid logarithm base')
    if not shares or not math.isclose(sum(shares), 1, abs_tol=1e-9):
        raise ValueError('shares must sum to one')
    return -sum(p * math.log(p, base) for p in map(_fraction, shares) if p)


def build_score(output, survival, utility, difficulty):
    return 0.4 * output + 0.3 * survival + 0.2 * utility + 0.1 / _positive(difficulty)


def build_floor_ratio(weakest, strongest):
    return weakest / _positive(strongest)


def diminishing_total(bonuses, *, start_index):
    if start_index not in (0, 1):
        raise ValueError('start index must be zero or one')
    return 1 + sum(b * 0.9 ** i for i,b in enumerate(bonuses, start_index))


def _bar_point(box, values, index):
    """Return a readable trigger point just inside one bar."""
    x, y, width, height = box
    plot_left, plot_right = x + 30, x + width - 10
    plot_top, plot_bottom = y + 30, y + height - 30
    top_value = max(values) * 1.12 or 1
    step = (plot_right - plot_left) / max(1, len(values))
    point_x = plot_left + step * (index + 0.5)
    bar_top = plot_bottom - values[index] / top_value * (plot_bottom - plot_top)
    bar_height = plot_bottom - bar_top
    point_y = bar_top + min(18, bar_height / 2)
    return point_x, point_y


def _heatmap_cell_point(box, columns, rows, column, row):
    """Return the visual center of a cell from the shared heatmap panel."""
    x, y, width, height = box
    left, top = x + 54, y + 42
    cell_width = (width - 66) / columns
    cell_height = (height - 78) / rows
    return left + (column + 0.5) * cell_width, top + (row + 0.5) * cell_height


def render_chapter4_chart(spec: ChartSpec) -> str:
    canvas = SvgCanvas(spec, chapter_label='CHAPTER 04', interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)
    slug = spec.slug
    callout_done = False

    def line(box, title, series, xlabel, ylabel, *, xrange=None, yrange=None):
        return _line_panel(canvas, box, title, series, x_range=xrange, y_range=yrange, x_label=xlabel, y_label=ylabel)

    def curve(label, color, function, start, end, count=41, dash=None):
        return (label, color, dash, _sample(start, end, count, function))

    def mark(sx, sy, x, y, text, box):
        nonlocal callout_done
        _callout(canvas, (sx(x),sy(y)), (box[0]+16,box[1]+92), text)
        callout_done = True

    if slug == 'skill-damage-model':
        box=_panel_boxes(1)[0]
        _flow_panel(canvas,box,'基础100；系数0.6；属性200；等级1.2；其他1.5', [('基础+属性','100+120=220'),('等级乘区','220×1.2=264'),('其他乘区','264×1.5=396')])
    elif slug == 'damage-growth-models':
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],'同攻击范围比较三种成长',[curve('公式2',BLUE,linear_damage,0,2500),curve('公式3',CORAL,log_damage,0,2500,dash='7 4'),curve('公式4',TEAL,hybrid_damage,0,2500)],'攻击力','伤害')
        mark(sx,sy,2500,3100,'攻击2500：线性项=根号项=1500',boxes[0])
        _heatmap_panel(canvas,boxes[1],'公式5 · 基础100；暴率25%；暴伤2倍',['0','250','500'],['0','250','500'],[[multi_attribute_damage(100,m,v,.25,2) for m in (0,250,500)] for v in (0,250,500)],formula_number=5,color=GOLD,x_title='主属性',y_title='副属性')
        heatmap_point = _heatmap_cell_point(boxes[1], 3, 3, 1, 2)
        _callout(
            canvas,
            (heatmap_point[0] + 27, heatmap_point[1] + 16),
            (boxes[1][0] + 166, boxes[1][1] + 100),
            '主250、副500 → 伤害500',
        )
    elif slug == 'skill-level-growth':
        box=_panel_boxes(1)[0]
        levels=range(1,13)
        sx,sy=line(
            box,
            '正文三种等级成长放在同一把尺子上',
            [
                ('行内固定式',CORAL,'7 4',[(n,100+20*n) for n in levels]),
                ('行内百分比式',TEAL,'3 5',[(n,100*1.1**n) for n in levels]),
                ('公式6·复合式',BLUE,None,[(n,compound_skill_effect(n)) for n in levels]),
            ],
            '技能等级','技能效果',
        )
        mark(sx,sy,1,120,'固定原式1级=120；示例表写100',box)
        _callout(canvas,(sx(3),sy(152.25)),(box[0]+box[2]*.55,box[1]+90),'复合原式3级已首次跳档')
    elif slug == 'efficiency-models':
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],'公式7 · 效果100；消耗20；CD10',[curve('公式7',BLUE,lambda r:skill_efficiency(100,20,10,r),0,10)],'每秒恢复','资源口径效率')
        _flow_panel(canvas,boxes[1],'公式8 · 命中80%；场景75%；总等待12秒',[('期望效果','100×0.8×0.75=60'),('总时间','8+2+2=12秒'),('实战效率','60/12=5每秒')])
        mark(sx,sy,2,2.5,'恢复加快，原式效率下降',boxes[0])
    elif slug == 'cooldown-reduction':
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],'公式9 · 基础CD10秒',[curve('直接急速',BLUE,lambda h:actual_cooldown(10,h),0,100),curve('折算后急速',CORAL,lambda h:actual_cooldown(10,effective_cdr(h)),0,100,dash='7 4')],'面板急速点','冷却秒数')
        effective_sx,effective_sy=line(boxes[1],'公式10 · 超过40后折半',[curve('有效急速',CORAL,effective_cdr,0,100)],'面板急速点','有效急速点')
        mark(sx,sy,40,10/1.4,'40急速 → CD约7.14秒',boxes[0])
        _callout(
            canvas,
            (effective_sx(50), effective_sy(effective_cdr(50))),
            (boxes[1][0] + 170, boxes[1][1] + 202),
            '面板50 → 有效45急速',
        )
    elif slug == 'combo-benefit':
        boxes=_panel_boxes(2)
        nominal_values=[550,730]
        actual_values=[660,528]
        _bar_panel(canvas,boxes[0],'公式11 · 基础550；加成32.7%',['单独释放','名义连携'],nominal_values)
        _bar_panel(canvas,boxes[1],'公式12 · 连携系数1.2；时机1',['成功100%','成功80%'],actual_values)
        _callout(canvas,_bar_point(boxes[0],nominal_values,1),(boxes[0][0]+12,boxes[0][1]+64),'名义收益730，尚未折损')
        _callout(canvas,_bar_point(boxes[1],actual_values,1),(boxes[1][0]+12,boxes[1][1]+80),'成功80% → 实际收益528')
        callout_done=True
    elif slug == 'resource-stack-damage':
        box=_panel_boxes(1)[0]
        sx,sy=line(box,'基础伤害取1；整数层数',[('公式13',BLUE,None,[(n,resource_stack_multiplier(n)) for n in range(11)])],'资源层数','伤害倍数')
        mark(sx,sy,5,resource_stack_multiplier(5),'5层约3.003倍；超线性',box)
    elif slug == 'combo-depth-tradeoff':
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],'公式14 · 基础加成50%',[('边际加成%',BLUE,None,[(n,diminishing_combo_bonus(.5,n)*100) for n in range(1,9)])],'第n次连携','边际加成%')
        cost_sx,cost_sy=line(boxes[1],'公式15 · 基础消耗50',[('资源成本',CORAL,None,[(n,combo_cost(50,n)) for n in range(1,9)])],'连携深度','资源消耗')
        mark(sx,sy,3,32,'第3连携边际加成32%',boxes[0])
        _callout(
            canvas,
            (cost_sx(3), cost_sy(combo_cost(50,3))),
            (boxes[1][0] + 186, boxes[1][1] + 182),
            '深度3 → 资源消耗80',
        )
    elif slug == 'combo-score':
        box=_panel_boxes(1)[0]
        _bar_panel(canvas,box,'输出1000；控制1.6；生存1.1',['难1耗50%','难2耗50%','难2耗80%','难3耗80%'],[combo_score(1000,1.6,1.1,d,r) for d,r in ((1,.5),(2,.5),(2,.8),(3,.8))])
    elif slug == 'rotation-dps':
        boxes=_panel_boxes(2)
        sx,sy=line(boxes[0],'公式17 · 总伤害1000；时间20秒',[curve('乘空档系数',BLUE,lambda p:rotation_dps(1000,20,p),0,.6)],'空档占比','DPS')
        _flow_panel(canvas,boxes[1],'公式18 · 理论100；执行80%；uptime75%',[('理论DPS','100'),('执行及在场','100×0.8×0.75=60'),('位置系数0.5','60×0.5=30')])
        mark(sx,sy,.2,40,'空档若已计时，避免重复',boxes[0])
        _callout(canvas,(boxes[1][0]+boxes[1][2]-26,boxes[1][1]+84),(boxes[1][0]+12,boxes[1][1]+75),'实战DPS=30')
    elif slug == 'rotation-utilization':
        boxes=_panel_boxes(2)
        _stacked_panel(canvas,boxes[0],'公式19 · 20秒内覆盖17秒，利用率85%',[('占用GCD',17,BLUE),('空闲',3,CORAL)])
        _stacked_panel(canvas,boxes[1],'公式20 · 生成100，用掉95，利用率95%',[('已用资源',95,CORAL),('剩余资源',5,TEAL)])
    elif slug == 'talent-point-curve':
        box=_panel_boxes(1)[0]
        # Repeated x positions draw the floor function as a staircase.
        points=[]
        for n in range(61):
            if n: points.append((n,talent_points(n-1)))
            points.append((n,talent_points(n)))
        sx,sy=line(box,'公式21 · 按整数等级发放',[('累计天赋点',BLUE,None,points)],'角色等级','累计点数')
        mark(sx,sy,30,31,'30级31点',box)
        _callout(canvas,(sx(60),sy(76)),(box[0]+box[2]*.6,box[1]+75),'60级76点')
    elif slug == 'talent-effect':
        box=_panel_boxes(1)[0]
        sx,sy=line(box,'基础100；投入0到10点',[curve('层级1.0',BLUE,lambda n:talent_effect(100,n,1),0,10),curve('层级1.5',CORAL,lambda n:talent_effect(100,n,1.5),0,10,dash='7 4')],'已投入点数','天赋效果')
        mark(sx,sy,0,100,'按原式0点仍有效果100',box)
    elif slug == 'build-diversity':
        boxes=_panel_boxes(2)
        feasibility_values=[92,8]
        _bar_panel(canvas,boxes[0],'公式23 · 理论100种Build',['不可行','可行'],feasibility_values)
        shares=[.30,.25,.15,.10,.08,.05,.04,.03]
        distribution_values=[p*100 for p in shares]
        _bar_panel(canvas,boxes[1],'公式24 · H₂=2.609 bit；Hₑ=1.808',['A','B','C','D','E','F','G','H'],distribution_values)
        _callout(canvas,_bar_point(boxes[0],feasibility_values,1),(boxes[0][0]+12,boxes[0][1]+94),'可行性8% → 有效8种')
        _callout(canvas,_bar_point(boxes[1],distribution_values,0),(boxes[1][0]+156,boxes[1][1]+65),'log2熵2.609；使用不等于可行')
        callout_done=True
    elif slug == 'build-score':
        box=_panel_boxes(1)[0]
        labels=['输出型','生存型','功能型','均衡型']
        profiles=[(1,.5,.4,2),(.5,1,.4,1.5),(.5,.5,1,1),(.8,.8,.8,1)]
        _bar_panel(canvas,box,'各项先归一到同一标度；难度独立给定',labels,[build_score(*p) for p in profiles])
    elif slug == 'build-floor':
        box=_panel_boxes(1)[0]
        sx,sy=line(box,'最强Build固定100 DPS',[curve('相对比例%',BLUE,lambda d:build_floor_ratio(d,100)*100,0,100),curve('底线60%',CORAL,lambda d:60,0,100,dash='7 4')],'最弱Build DPS','最弱/最强%')
        mark(sx,sy,60,60,'最弱60 → 达到60%底线',box)
    elif slug == 'stacking-diminishing-bonus':
        boxes=_panel_boxes(2)
        for i,box in enumerate(boxes):
            sx,sy=line(box,f'公式27 · 下标从{i}开始',[('原序50%再20%',BLUE,None,[(n,diminishing_total([.5,.2][:n],start_index=i)) for n in range(3)]),('逆序20%再50%',CORAL,'7 4',[(n,diminishing_total([.2,.5][:n],start_index=i)) for n in range(3)])],'叠加条目数','总乘数')
            mark(sx,sy,2,diminishing_total([.5,.2],start_index=i),f'下标{i} → 总乘数{diminishing_total([.5,.2],start_index=i):.3f}',box)
    else:
        raise KeyError(f'no Chapter 4 renderer registered for {slug}')
    if slug in INTERACTIVE_TOOLTIP_SLUGS:
        assert callout_done, f'{slug} must provide its interactive explanation'
    return canvas.document()


CHAPTER_CONFIG = ChapterChartConfig(chapter_key='chapter4', chapter_label='CHAPTER 04',asset_subdir='chapter4',cache_key='chapter4.md',expected_formula_count=27,specs=chapter4_chart_specs,renderer=render_chapter4_chart,interactive_slugs=INTERACTIVE_TOOLTIP_SLUGS)


def generate_all(output_dir: Path) -> list[Path]:
    return _assets(CHAPTER_CONFIG, output_dir)


def formula_figure_markup(spec: ChartSpec) -> str:
    return _markup(CHAPTER_CONFIG, spec)


# Place each figure after its complete explanatory block, outside lists.
_SEMANTIC_HTML_BOUNDARIES = {
    'skill-level-growth':'<h3 id="414">', 'cooldown-reduction':'<h4 id="_5">',
    'combo-benefit':'<h4 id="_7">', 'combo-score':'<h4 id="_11">',
    'rotation-dps':'<h4 id="_14">', 'rotation-utilization':'<h2 id="43">',
    'build-diversity':'<h3 id="442">', 'stacking-diminishing-bonus':'<h3 id="464">',
}
_SEMANTIC_MARKDOWN_BOUNDARIES = {
    'skill-level-growth':'\n### 4.1.4', 'cooldown-reduction':'\n#### 资源系统协同设计',
    'combo-benefit':'\n#### 常见的连携类型', 'combo-score':'\n#### 防止最优解垄断',
    'rotation-dps':'\n#### 典型循环模式', 'rotation-utilization':'\n## 4.3',
    'build-diversity':'\n### 4.4.2', 'stacking-diminishing-bonus':'\n### 4.6.4',
}


def _figure_pattern(slug):
    return re.compile(rf'<!-- formula-chart:{re.escape(slug)} -->\s*<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>',re.DOTALL)


def _chapter_formula_matches(document, *, html_mode):
    pattern=re.compile(r'\$\$(.*?)\$\$',re.DOTALL)
    matches=list(pattern.finditer(document,*article_inner_bounds(document))) if html_mode else list(pattern.finditer(document))
    if len(matches)!=27:
        raise ValueError(f'expected 27 display formulas in chapter4, found {len(matches)}')
    for n,(match,signature) in enumerate(zip(matches,DISPLAY_FORMULA_SIGNATURES),1):
        if signature not in html_lib.unescape(match.group(1)):
            raise ValueError(f'formula {n} drifted from its Chapter 4 chart mapping')
    return matches


def inject_formula_figures(document: str, *, html_mode: bool) -> str:
    # Removing owned figures first makes relocation and repeated runs identical.
    result=document
    for spec in chapter4_chart_specs():
        marker=f'<!-- formula-chart:{spec.slug} -->'
        count=result.count(marker)
        if count>1:
            raise ValueError(f'duplicate formula chart marker for {spec.slug}')
        if count:
            result,replaced=re.compile(r'\n?' + _figure_pattern(spec.slug).pattern + r'\n?', re.DOTALL).subn('',result,count=1)
            if replaced!=1:
                raise ValueError(f'chart marker for {spec.slug} is not followed by its figure')
    matches=_chapter_formula_matches(result,html_mode=html_mode)
    jobs=[]
    boundaries=_SEMANTIC_HTML_BOUNDARIES if html_mode else _SEMANTIC_MARKDOWN_BOUNDARIES
    for spec in chapter4_chart_specs():
        end=matches[spec.formula_numbers[-1]-1].end()
        boundary=boundaries.get(spec.slug)
        if boundary:
            insertion=result.find(boundary,end)
            if insertion<0:
                raise ValueError(f'missing semantic boundary for {spec.slug}: {boundary}')
        elif html_mode:
            insertion=result.find('</p>',end)
            if insertion<0:
                raise ValueError(f'missing formula paragraph for {spec.slug}')
            insertion+=4
        else:
            insertion=result.find('\n',end)
            insertion=insertion+1 if insertion>=0 else end
        jobs.append((insertion,spec))
    for insertion,spec in sorted(jobs,key=lambda row:row[0],reverse=True):
        result=result[:insertion]+'\n'+formula_figure_markup(spec)+'\n'+result[insertion:]
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',action='append',type=Path)
    parser.add_argument('--markdown',type=Path)
    parser.add_argument('--html',type=Path)
    parser.add_argument('--cache',type=Path)
    args=parser.parse_args(argv)
    if (args.markdown is None)!=(args.html is None):
        parser.error('--markdown and --html must be supplied together')
    if args.cache is not None and args.markdown is None:
        parser.error('--cache requires --markdown and --html')
    root=Path(__file__).resolve().parents[1]
    outputs=list(args.output or [root/'assets/formula-charts/chapter4',root/'html/assets/formula-charts/chapter4'])
    if args.markdown is not None:
        for linked in (args.markdown.parent/'assets/formula-charts/chapter4',args.html.parent/'assets/formula-charts/chapter4'):
            if linked.resolve() not in {p.resolve() for p in outputs}:
                outputs.append(linked)
    for output in outputs:
        generate_all(output)
    print(f'Generated 17 SVG charts in {len(outputs)} output directories.')
    if args.markdown is not None:
        markdown=inject_formula_figures(args.markdown.read_text(encoding='utf-8'),html_mode=False)
        document=inject_formula_figures(args.html.read_text(encoding='utf-8'),html_mode=True)
        serialized=None
        if args.cache is not None:
            data=json.loads(args.cache.read_text(encoding='utf-8'))
            start,end=article_inner_bounds(document)
            data['chapter4.md']={'hash':hashlib.md5(markdown.encode('utf-8')).hexdigest(),'content':document[start:end].strip()}
            serialized=json.dumps(data,ensure_ascii=True,indent=2)+'\n'
        args.markdown.write_text(markdown,encoding='utf-8')
        args.html.write_text(document,encoding='utf-8')
        if serialized is not None:
            args.cache.write_text(serialized,encoding='utf-8')
        print('Injected 17 chart figures and synchronized cache.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
