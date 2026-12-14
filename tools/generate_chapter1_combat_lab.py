#!/usr/bin/env python3
"""将八道战斗调参练习直接编入第一章，并兼容旧书签。"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from pathlib import Path

try:
    from tools.chapter1_exploration import exploration_chart
    from tools.generate_formula_charts import remove_answer_figures
    from tools.chapter1_combat_model import CONFIG, MODES, evaluate_mode, rotation_optimum
except ModuleNotFoundError:
    from chapter1_exploration import exploration_chart
    from generate_formula_charts import remove_answer_figures
    from chapter1_combat_model import CONFIG, MODES, evaluate_mode, rotation_optimum

ASSET_NAME = 'combat-tuning-lab.html'
ROOT = Path(__file__).resolve().parents[1]
CHAPTER_URL = 'https://wxmlife.github.io/numeric_planner_tutorial/chapter1.html'


def snapshot(mode: str, r: dict) -> tuple[str, str, str, str]:
    if mode == 'armor':
        return '我击败对方的理论时间', f'{r["ttk"]} 秒', '对方击败我的理论时间', f'{r["enemy_ttk"]} 秒'
    if mode == 'damage':
        return '每击伤害', f'{r["damage"]:.2f}', '理论击杀次数', f'{r["hits"]} 次'
    if mode == 'equipment':
        return '装备A期望伤害', f'{r["expected_a"]:.0f}', '装备B期望伤害', f'{r["expected_b"]:.0f}'
    if mode == 'cooldown':
        return '技能持续DPS', f'{r["skill_dps"]:.2f}', '两次技能间隔', f'{r["cd"]:.2f} 秒'
    if mode == 'weights':
        return '期望提升', f'{r["gain"] * 100:.2f}%', '不暴击伤害', f'{r["base_hit"]:.0f}'
    if mode == 'prd':
        return '长期触发率', f'{r["rate"] * 100:.3f}%', '最坏等待', f'{r["worst_time"]:.2f} 秒'
    if mode == 'rotation':
        return '已排总时长', f'{r["duration"]} 秒', '已排伤害', f'{r["damage"]}%'
    return '持续DPS', f'{r["dps"]:.2f}', '持续技能间隔', f'{r["interval"]:.2f} 秒'


def plot_data(mode: str, v: dict, r: dict) -> dict:
    """图与标签自包含；样本回放另在玩家区呈现。"""
    if mode == 'damage':
        return dict(x='敌人防御 DEF', y='每击伤害', series=[
            dict(label='最低伤害减法', points=[[a, max(1000 - a, 1000 * v['floor'] / 100)] for a in range(0, 2001, 10)]),
            dict(label='乘法防御', points=[[a, 100000 / (100 + a)] for a in range(0, 2001, 10)])])
    if mode == 'equipment':
        return dict(x='命中次数', y='理论累计伤害', series=[
            dict(label='装备A理论期望', points=[[n, n * r['expected_a']] for n in range(11)]),
            dict(label='装备B理论期望', points=[[n, n * r['expected_b']] for n in range(11)])])
    if mode == 'cooldown':
        points = [[0, 0]]
        previous = 0
        for event in r['events']:
            points.extend([[event['time'], previous], [event['time'], event['cumulative']]])
            previous = event['cumulative']
        return dict(x='时间 / 秒', y='累计伤害', series=[
            dict(label='实际累计（含首发）', points=points),
            dict(label='持续DPS×时间', points=[[0, 0], [30, 30 * r['total_dps']]])])
    if mode == 'weights':
        return dict(x='分给攻击的预算', y='单击期望伤害', series=[
            dict(label='分配后的期望', points=[[x, (1000 + x) * (1.4 - x * .001)] for x in range(0, 101, 10)]),
            dict(label='原值1300', points=[[0, 1300], [100, 1300]])])
    if mode == 'armor':
        import math
        points, previous = [], None
        for armor in range(-100, 501):
            time = math.ceil(3000 / (1000 * (1 - armor / (v['k'] + abs(armor)))) - 1e-10)
            if previous != time:
                if previous is not None:
                    points.append([armor, previous])
                points.append([armor, time])
            elif armor == 500:
                points.append([armor, time])
            previous = time
        return dict(x='对方护甲 A', y='理论击败时间 / 秒', series=[dict(label='我能持续攻击时，需要的时间', points=points)])
    if mode == 'prd':
        return dict(x='本轮尝试次数', y='累计首次触发 / %', series=[
            dict(label='当前PRD＋第8次保底', points=[[0, 0]] + [[n + 1, x * 100] for n, x in enumerate(r['cdf'])]),
            dict(label='独立30%（无保底）', points=[[n, (1 - .7 ** n) * 100] for n in range(9)])])
    if mode == 'rotation':
        points, previous = [[0, 0]], 0
        for event in r['events']:
            points.extend([[event['start'], previous], [event['start'], event['resource_start']],
                           [event['end'], event['resource_start']], [event['end'], event['resource_after']]])
            previous = event['resource_after']
        points.append([10, previous])
        return dict(x='时间 / 秒', y='资源 / 点', series=[dict(label='已编排的资源变化', points=points),
                                                               dict(label='资源上限5', points=[[0, 5], [10, 5]])])
    base = evaluate_mode('diagnosis', CONFIG['diagnosis']['defaults'])
    series = []
    for label, result in [('当前方案的战斗累计', r), ('原值的战斗累计', base)]:
        points, previous = [[0, 0]], 0
        for event in result['events']:
            points.extend([[event['time'], previous], [event['time'], event['cumulative']]])
            previous = event['cumulative']
        series.append(dict(label=label, points=points))
    return dict(x='时间 / 秒（14秒死亡）', y='实际累计伤害', series=series)


def chart_markup(mode: str, data: dict) -> str:
    points = [point for series in data['series'] for point in series['points']]
    xmin, xmax = min(p[0] for p in points), max(p[0] for p in points)
    ymin, ymax = min(0, min(p[1] for p in points)), max(1, max(p[1] for p in points))
    xmap = lambda x: 47 + 235 * (x - xmin) / max(1, xmax - xmin)
    ymap = lambda y: 150 - 116 * (y - ymin) / (ymax - ymin)
    label = lambda value: f'{value / 10000:.1f}万' if abs(value) >= 10000 else f'{value:g}'
    marks = []
    for index, series in enumerate(data['series']):
        pairs = ' '.join(f'{xmap(x):.2f},{ymap(y):.2f}' for x, y in series['points'])
        marks.append(f'<polyline class="series series-{index}" points="{pairs}" fill="none"/>')
    for value in (ymin, (ymin + ymax) / 2, ymax):
        marks.append(f'<text x="42" y="{ymap(value) + 5:.2f}" text-anchor="end">{label(value)}</text>')
    for value in (xmin, xmax):
        anchor = 'start' if value == xmin else 'end'
        marks.append(f'<text x="{xmap(value):.2f}" y="170" text-anchor="{anchor}">{label(value)}</text>')
    return f'''<svg id="{mode}-chart" class="chart" viewBox="0 0 300 198" role="img" aria-label="{html.escape(data['y'] + '随' + data['x'] + '变化')}">
<text x="3" y="19">{html.escape(data['y'])}</text><line class="axis" x1="47" y1="34" x2="47" y2="150"/><line class="axis" x1="47" y1="150" x2="282" y2="150"/>
{''.join(marks)}<text x="282" y="193" text-anchor="end">{html.escape(data['x'])}</text></svg>'''


def armor_reduction_data(k: float) -> dict:
    return dict(x='护甲 A', y='减伤 / %（负数为易伤）', series=[
        dict(label='当前 K 的减伤率', points=[[a, 100 * a / (k + abs(a))] for a in range(-100, 501, 10)]),
        dict(label='50–500护甲下限20%', points=[[50, 20], [500, 20]]),
        dict(label='50–500护甲上限80%', points=[[50, 80], [500, 80]])])


def _experiment_actions(mode: str) -> str:
    return f'''<div class="actions experiment-actions">
<button disabled data-read="{mode}" aria-pressed="false">显示读数</button>
<button disabled data-reset="{mode}">重新试验</button></div>'''


def _damage_bars(result: dict) -> str:
    groups = []
    for entry in result['comparison']:
        defense = entry['defense']
        selected = str(defense == CONFIG['damage']['defaults']['defense']).lower()
        groups.append(f'''<button type="button" disabled class="damage-group" data-tier="{defense}" aria-pressed="{selected}" aria-label="防御 {defense}，选为试打目标">
<span class="damage-columns" aria-hidden="true"><span style="height:{entry['protected']/10:g}%"></span><span style="height:{entry['multiplicative']/10:g}%"></span></span>
<span>{defense}</span></button>''')
    return f'''<div id="damage-comparison" class="view">
<h5>四档防御的每击伤害</h5>
<div class="damage-scale"><span>每击伤害</span><span>敌人防御 DEF ↓</span></div>
<div class="damage-plot"><div class="damage-ticks"><span>1000</span><span>500</span><span>0</span></div>
<div class="damage-groups">{''.join(groups)}</div></div>
<div class="legend"><span class="legend-0">■ 左柱 · 最低伤害减法</span><span class="legend-1">■ 右柱 · 乘法防御</span></div>
<p id="damage-probe" class="note" aria-live="polite">悬浮、按 Tab 或轻点柱组读数。</p>
</div>'''


def _damage_worksheet(result: dict) -> str:
    # 试算记录始终对应题设，切换试打目标或探索其他比例时保留草稿。
    rows = []
    for row in result['comparison']:
        defense = row['defense']
        inputs = []
        for key, name in [('protected', '减法'), ('multiplicative', '乘法')]:
            inputs.append(f'''<label><input disabled type="text" inputmode="decimal" autocomplete="off"
aria-label="防御 {defense}，{name}每击伤害" data-def="{defense}" data-method="{key}" aria-describedby="damage-feedback">
<span aria-hidden="true"></span></label>''')
        rows.append(f'<div class="estimate-row"><strong>{defense}</strong>{"".join(inputs)}</div>')
    return f'''<form id="damage-worksheet" class="view" aria-labelledby="estimate-title">
<h5 id="estimate-title">我的试算 · 原题保底 10%</h5>
<p class="note">可逐格核对，小数保留两位。调参会保留记录。</p>
<div class="estimate-grid"><div class="estimate-row"><strong>防御</strong><strong class="legend-0">减法</strong><strong class="legend-1">乘法</strong></div>
{''.join(rows)}</div>
<div class="estimate-footer"><button disabled type="submit">核对试算</button><p id="damage-feedback" role="status"></p></div>
</form>'''


def _armor_section() -> str:
    cfg = CONFIG['armor']
    result = evaluate_mode('armor', cfg['defaults'])
    data = plot_data('armor', cfg['defaults'], result)
    controls = []
    initial_health = '<div class="meter"><div class="meter-label"><span>剩余生命</span><strong>3000 / 3000</strong></div><div class="meter-track" role="progressbar" aria-label="剩余生命" aria-valuemin="0" aria-valuemax="3000" aria-valuenow="3000"><div class="meter-fill" style="width:100%"></div></div></div>'
    for key, label, low, high, step, unit in cfg['controls']:
        value = cfg['defaults'][key]
        controls.append(f'''<div class="control"><label for="armor-{key}">{label}</label><output id="armor-{key}-value" for="armor-{key}">{value} {unit}</output><input disabled id="armor-{key}" type="range" min="{low}" max="{high}" step="{step}" value="{value}"></div>''')
    return f'''<section class="mode armor-duel" id="armor" aria-labelledby="armor-heading">
<h4 id="armor-heading">对方防御提高，我还能在倒下前击败他吗？</h4>
<p class="task">先试出哪些 K 能让减伤曲线落在题目的范围内，再提高对方护甲，预测谁先倒下。</p>
<div class="duel-controls view"><div class="duel-control-grid">{''.join(controls)}</div>
<p class="note">先保持 K=150，把对方护甲从100调到300、500；再改K，观察同样护甲在不同设计下能挡多少伤害。K同时作用于双方。</p>
<div class="duel-presets"><span>对方护甲：</span><button disabled data-defense="100">100 · 原来</button><button disabled data-defense="300">300 · 提高</button><button disabled data-defense="500">500 · 更高</button></div>
{_experiment_actions('armor')}</div>
<div id="armor-math" class="view duel-math"><h5>改变 K，观察护甲与减伤率</h5>
{chart_markup('armor-reduction', armor_reduction_data(cfg['defaults']['k']))}<div id="armor-reduction-legend" class="legend">当前 K 的减伤率 · 20% 下限 · 80% 上限</div>
<p class="note">先看护甲为 50 和 500 的位置。再看曲线经过零点时有没有转折，护甲为负时会怎样？</p>
<p class="reading" id="armor-endpoints"></p>
<button disabled data-check="armor">检查曲线条件</button>
<div id="armor-checks" hidden><p id="armor-design-guard" class="guard"></p><p id="armor-status" class="status"></p></div></div>
<div class="view duel-arena"><h5>两位玩家的英雄，使用同一套战斗规则</h5>
<p class="note">双方均为生命3000、攻击1000、每秒1次攻击；首次在第1秒同时命中。无暴击、闪避、技能或回血。</p>
<div class="duel-fighters">
<div class="duel-hero" id="armor-player"><h5>我的英雄</h5><div class="duel-avatar" aria-hidden="true">我</div><p>护甲 <strong>100</strong> · 固定</p><div id="armor-player-health">{initial_health}</div><p id="armor-player-hit" class="duel-hit">等待交锋</p></div>
<div class="duel-hero opponent" id="armor-opponent"><h5>对方英雄</h5><div class="duel-avatar" aria-hidden="true">敌</div><p>护甲 <strong id="armor-opponent-defense">100</strong> · 可调</p><div id="armor-opponent-health">{initial_health}</div><p id="armor-opponent-hit" class="duel-hit">等待交锋</p></div>
</div>
<p id="armor-journey" class="journey" aria-live="polite">第0秒，双方生命均为3000。启用脚本后可播放对决。</p>
<div class="duel-playback"><button disabled id="armor-animate">播放对决</button><button disabled data-step="armor">前进1秒</button><button disabled data-play="armor">直接看结果</button><button disabled id="armor-restart">重新对决</button></div>
<p id="armor-sample-note" class="note">每秒双方同时扣血；有人倒下即结束，同秒倒下算平局。</p>
<details class="history"><summary>逐秒战斗记录</summary><ol id="armor-history"><li>尚无记录</li></ol></details></div>
<div class="view duel-results"><h5>防御提高，究竟多撑了多久？</h5>
<p id="armor-comparison" class="duel-comparison reading">对方护甲100时，我需要5秒；当前护甲100，仍需5秒。</p>
<div class="stats"><div><span>我击败对方 · 理论所需</span><strong id="armor-primary">{result['ttk']} 秒</strong></div><div><span>对方击败我 · 理论所需</span><strong id="armor-secondary">{result['enemy_ttk']} 秒</strong></div></div>
<p id="armor-damage-explanation" class="note reading">K=150、对方护甲100 → 减伤40% → 我的每击伤害600 → 3000÷600=5次，即5秒。</p>
{chart_markup('armor', data)}<div id="armor-legend" class="legend">━━ 我能持续攻击时，需要的时间</div>
<p class="note">图里的时间假设我能一直攻击。真实对决中，自己先倒下就无法完成击败。台阶表示必须打完整次数，不能打半次。</p></div>
<p class="note assumptions">{cfg['note']} 修改参数会重新开始对决。</p></section>'''


def _section(mode: str) -> str:
    if mode == 'armor':
        return _armor_section()
    cfg = CONFIG[mode]
    result = evaluate_mode(mode, cfg['defaults'])
    a, b, c, d = snapshot(mode, result)
    controls = []
    for key, label, low, high, step, unit in cfg['controls']:
        value = cfg['defaults'][key]
        if key == 'model':
            control = f'<select disabled id="{mode}-{key}"><option value="0">最低伤害减法</option><option value="1">乘法防御</option></select>'
            current = '最低伤害减法'
        else:
            control = f'<input disabled id="{mode}-{key}" type="range" min="{low}" max="{high}" step="{step}" value="{value}">'
            current = f'{value} {unit}'
        controls.append(f'<div class="control"><label for="{mode}-{key}">{label}</label><output id="{mode}-{key}-value" for="{mode}-{key}">{current}</output>{control}</div>')
    if mode == 'rotation':
        controls.append('''<div class="actions rotation-actions"><button disabled data-action="G">G 生成 · 2秒</button><button disabled data-action="S">S 消耗 · 1秒</button><button disabled data-action="F">F 填充 · 1秒</button><button disabled data-action="W">W 等待 · 1秒</button></div>
<p id="rotation-sequence" class="sequence">尚未编排动作</p><p id="rotation-error" class="error" role="alert"></p>
<div class="actions"><button disabled data-undo>撤回一步</button><button disabled data-clear>清空编排</button></div>''')
    data = plot_data(mode, cfg['defaults'], result)
    legend = ''.join(f'<span class="legend-{i}">{"━━" if i == 0 else "┄┄"} {html.escape(s["label"])}</span>' for i, s in enumerate(data['series']))
    random_button = f'<button disabled data-sample="{mode}">换一个样本</button>' if mode in ('equipment', 'weights', 'prd') else ''
    comparison = _damage_bars(result) if mode == 'damage' else exploration_chart(mode, cfg['defaults'], result)
    plan = {
        'damage': '先按 10% 保底估算。点击柱组选防御，切换模型试打。',
        'equipment': '保持题设的装备属性，先看两条线的斜率，再换几组样本试打。最后只改装备 B，试着让两条线重合。',
        'cooldown': '在时间轴上数施放次数，用两次施放的时间差算出技能每秒贡献的伤害。',
        'weights': '100 点预算可以全换成 100 攻击或 10 个百分点暴击率。分别试一次，和未加点时比较。',
        'prd': '试调首次概率 C，观察每次失败后概率如何变化。再改变尝试速度，比较最长等待时间。',
        'rotation': '按顺序加入动作。留意上个动作结束时的资源，尝试用不同顺序提高总伤害。',
        'diagnosis': '先记录原始表现。分别试试降低冷却、提高回复和增加伤害，每次试验前恢复初始值。',
    }[mode]
    selected = '<span id="damage-target">防御 2000 · 最低伤害减法</span>' if mode == 'damage' else ''
    chart_title = {
        'damage': '防御变化时，每击伤害怎么变？', 'equipment': '打得越久，累计伤害相差多少？',
        'cooldown': '开场放技能，累计伤害怎么变？', 'weights': '攻击分得越多，期望伤害越高吗？',
        'prd': '到第几次，至少触发过一次？', 'rotation': '资源会在什么时候用完？',
        'diagnosis': '存活的 14 秒内，累计伤害有多少？',
    }[mode]
    challenge = cfg['task'].removeprefix('教学挑战：')
    return f'''<section class="mode" id="{mode}" aria-labelledby="{mode}-heading">
<h4 id="{mode}-heading">{cfg['title']}</h4><p class="task">{plan}</p>
<div class="workspace"><div class="controls"><p class="formula">{cfg['formula']}</p>
<div class="experiment-controls">{''.join(controls)}{_experiment_actions(mode)}</div></div>
<div class="chart-pair">
<div class="view"><h5>{chart_title}</h5>
{chart_markup(mode, data)}<div id="{mode}-legend" class="legend">{legend}</div></div>
{comparison}</div>
{_damage_worksheet(result) if mode == 'damage' else ''}
<div class="view player"><h5>玩家回放 {selected}</h5>
<div class="stats"><div><span>{a}</span><strong id="{mode}-primary">{b}</strong></div><div><span>{c}</span><strong id="{mode}-secondary">{d}</strong></div></div>
<p id="{mode}-journey" class="journey">尚未开始。启用脚本后，按“前进一步”查看同一规则下的实际过程。</p>
<div id="{mode}-meters" class="meters"></div>
<div class="actions player-actions"><button disabled data-step="{mode}">前进一步</button><button disabled data-play="{mode}">体验完整过程</button>{random_button}</div>
<p id="{mode}-sample-note" class="note">理论快照可直接阅读；逐步回放需要 JavaScript。</p>
<details class="history"><summary>查看本次完整记录</summary><ol id="{mode}-history"><li>尚无记录</li></ol></details>
<p class="note assumptions">{cfg['note']} 调参后重新回放。</p></div>
<div class="experiment-check"><div><strong>{'检查循环' if mode == 'rotation' else '加练'}</strong> {challenge}</div>
<button disabled data-check="{mode}">检查当前方案</button>
<div id="{mode}-checks" hidden><p id="{mode}-design-guard" class="guard"></p>
<p id="{mode}-player-guard" class="guard"></p><p id="{mode}-status" class="status"></p></div>
</div></div></section>'''


def chapter_redirect(target: str) -> str:
    """旧实验链接保留原题号，直接打开带有全书目录的第一章。"""
    modes = json.dumps(MODES, separators=(',', ':'))
    return f'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>第一章 · 战斗数值系统</title>
<noscript><meta http-equiv="refresh" content="0; url={target}#_3"></noscript>
</head>
<body>
<p><a href="{target}#_3">进入第一章练习题</a></p>
<script>
const mode = location.hash.slice(1);
const number = {modes}.indexOf(mode) + 1;
const anchor = number ? 'exercise-' + number : /^exercise-[1-8]$/.test(mode) ? mode : '_3';
location.replace('{target}#' + anchor);
</script>
</body>
</html>
'''


def write_redirects() -> None:
    for legacy, target in (
        ('tools/chapter1_combat_lab_template.html', '../html/chapter1.html'),
        (f'assets/formula-charts/chapter1/{ASSET_NAME}', '../../../html/chapter1.html'),
        (f'html/assets/formula-charts/chapter1/{ASSET_NAME}', '../../../chapter1.html'),
    ):
        (ROOT / legacy).write_text(chapter_redirect(target))


def simulator_markup(mode: str, *, html_mode: bool = False) -> str:
    if mode not in MODES:
        raise ValueError('unknown mode')
    number = MODES.index(mode) + 1
    cfg = CONFIG[mode]
    if html_mode:
        settings = {key: cfg[key] for key in ('name', 'controls', 'defaults', 'preset')}
        config = html.escape(json.dumps(settings, ensure_ascii=False, separators=(',', ':')), quote=True)
        content = f'''<div class="combat-tuning-lab" data-mode="{mode}" data-config="{config}">
{_section(mode)}
<p id="{mode}-announcer" class="sr-only" aria-live="polite" aria-atomic="true"></p>
</div>'''
    else:
        content = f'[在第一章体验第{number}题 · {cfg["name"].split(" ", 1)[-1]}]({CHAPTER_URL}#exercise-{number})'
    return f'<!-- combat-lab:{mode} -->\n{content}\n<!-- /combat-lab:{mode} -->'


def inject_simulators(document: str, *, html_mode: bool) -> str:
    result = remove_answer_figures(document)
    for mode in MODES:
        result = re.sub(r'\n*<!-- combat-lab:' + mode + r' -->.*?<!-- /combat-lab:' + mode + r' -->\n*', '\n\n', result, flags=re.S)
    if html_mode:
        # 普通教程外壳也能直接生成可操作的章节，已有的引用不重复写入。
        head, closing_tag, body = result.partition('</head>')
        if closing_tag:
            head = re.sub(r'(?m)^ *<(?:link|script) [^>]*"assets/chapter1-(?:combat|exploration)\.(?:js|css)(?:\?v=\d+)?"[^>]*>(?:</script>)?\n?', '', head)
            for asset in ('combat', 'exploration'):
                head += f'    <link rel="stylesheet" href="assets/chapter1-{asset}.css?v=2">\n'
            for asset in ('exploration', 'combat'):
                head += f'    <script src="assets/chapter1-{asset}.js?v=2" defer></script>\n'
            result = head + closing_tag + body
        for number in range(1, len(MODES) + 1):
            result = result.replace(f'<p><strong>题目{number}：', f'<p id="exercise-{number}"><strong>题目{number}：')
        # 示例参数只在读者主动展开答案后出现。
        result = re.sub(r'\n?<button [^>]*data-preset="\w+"[^>]*>.*?</button>', '', result)
    for number, mode in reversed(list(enumerate(MODES, 1))):
        start = result.find(f'题目{number}：')
        hint = result.find('提示', start)
        if start < 0 or hint < 0:
            raise ValueError(f'missing question or hint {number}')
        if html_mode:
            summary = result.find('<summary>参考答案</summary>', hint)
            if summary != -1:
                pos = result.index('</details>', summary)
                button = f'<button class="try-example" disabled data-preset="{mode}">在第{number}题试用示例参数</button>'
                result = result[:pos].rstrip() + '\n' + button + '\n' + result[pos:]
        position = result.rfind('<p', start, hint) if html_mode else result.rfind('\n', start, hint) + 1
        if position < start:
            raise ValueError(f'cannot place lab {number}')
        result = result[:position].rstrip() + '\n\n' + simulator_markup(mode, html_mode=html_mode) + '\n\n' + result[position:].lstrip('\n')
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sync-docs', action='store_true', help=argparse.SUPPRESS)
    parser.parse_args()  # 保留旧脚本的 --sync-docs 参数。
    root = ROOT
    write_redirects()
    try:
        from tools.formula_chart_core import article_inner_bounds
    except ModuleNotFoundError:
        from formula_chart_core import article_inner_bounds
    md, page, cache = root / 'chapter1.md', root / 'html/chapter1.html', root / 'cache/conversion_cache.json'
    md.write_text(inject_simulators(md.read_text(), html_mode=False))
    page.write_text(inject_simulators(page.read_text(), html_mode=True))
    a, b = article_inner_bounds(page.read_text())
    data = json.loads(cache.read_text())
    data['chapter1.md'] = {'hash': hashlib.md5(md.read_bytes()).hexdigest(), 'content': page.read_text()[a:b].strip()}
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    print('已将 8 道互动练习写入第一章。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
