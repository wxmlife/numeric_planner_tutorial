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
    from tools.chapter1_combat_model import CONFIG, MODES, evaluate_mode, rotation_optimum
except ModuleNotFoundError:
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
        dict(label='参考答案的减伤曲线', points=[[a, 100 * a / (k + abs(a))] for a in range(-100, 501, 10)]),
        dict(label='50–500护甲下限20%', points=[[50, 20], [500, 20]]),
        dict(label='50–500护甲上限80%', points=[[50, 80], [500, 80]])])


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
<p class="task">练习5 · 使用参考答案的防御模型，把护甲变化变成一场双英雄对决。</p>
<div class="duel-controls view"><div class="duel-control-grid">{''.join(controls)}</div>
<p class="note">先保持 K=150，把对方护甲从100调到300、500；再改K，观察同样护甲在不同设计下能挡多少伤害。K同时作用于双方。</p>
<div class="duel-presets"><span>对方护甲：</span><button disabled data-defense="100">100 · 原来</button><button disabled data-defense="300">300 · 提高</button><button disabled data-defense="500">500 · 更高</button></div></div>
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
<p id="armor-comparison" class="duel-comparison">对方护甲100时，我需要5秒；当前护甲100，仍需5秒。</p>
<div class="stats"><div><span>我击败对方 · 理论所需</span><strong id="armor-primary">{result['ttk']} 秒</strong></div><div><span>对方击败我 · 理论所需</span><strong id="armor-secondary">{result['enemy_ttk']} 秒</strong></div></div>
<p id="armor-outcome" class="duel-outcome">预计第5秒双方同时倒下，平局。</p>
<p id="armor-damage-explanation" class="note">K=150、对方护甲100 → 减伤40% → 我的每击伤害600 → 3000÷600=5次，即5秒。</p>
{chart_markup('armor', data)}<div id="armor-legend" class="legend">━━ 我能持续攻击时，需要的时间</div>
<p class="note">图里的时间假设我能一直攻击。真实对决中，自己先倒下就无法完成击败。台阶表示必须打完整次数，不能打半次。</p></div>
<details id="armor-math" class="view duel-math"><summary>对照原题与参考答案：这条曲线怎样才算合格？</summary>
<p class="formula">公式35 · 护甲减伤 ：R=A/(K+|A|)<br>每击伤害=1000×(1−R)；理论击败时间=⌈3000/每击伤害⌉×1秒。</p>
{chart_markup('armor-reduction', armor_reduction_data(cfg['defaults']['k']))}<div id="armor-reduction-legend" class="legend"></div>
<p id="armor-design-guard" class="guard pass">正护甲50–500的减伤在20%–80%内。</p>
<p class="note">K&gt;0时，该公式支持负护甲易伤；零点减伤为0，左右斜率均为1/K。</p>
<p class="note">原题只要求曲线条件，125≤K≤200都正确。对决用于观察体验，胜负和击败时间不额外计分。</p>
</details><p id="armor-status" class="status">原题条件通过：K=150符合125≤K≤200。对决结果不影响本题判断。</p>
<div class="actions"><button disabled data-preset="armor">载入参考答案 K=150</button><button disabled data-reset="armor">恢复初始对决</button></div>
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
    comparison = ''
    if mode == 'damage':
        rows = '<br>'.join(f'DEF {entry["defense"]}：减法 {entry["protected"]:.2f} / 乘法 {entry["multiplicative"]:.2f}' for entry in result['comparison'])
        comparison = f'<p id="damage-comparison" class="note">原题四档防御的每击伤害：<br>{rows}</p>'
    return f'''<section class="mode" id="{mode}" aria-labelledby="{mode}-heading">
<h4 id="{mode}-heading">{cfg['title']}</h4><p class="task"><strong>本题目标：</strong>{cfg['task']}</p>
<div class="workspace"><div class="controls"><h5>① 数值策划 · 调参数</h5><p class="formula">{cfg['formula']}</p>{''.join(controls)}
<div class="actions"><button disabled data-preset="{mode}">查看可行方案</button><button disabled data-reset="{mode}">恢复题目原值</button></div></div>
<div class="views"><div class="view"><h5>② 看曲线，检查两项要求</h5>
<div class="stats"><div><span>{a}</span><strong id="{mode}-primary">{b}</strong></div><div><span>{c}</span><strong id="{mode}-secondary">{d}</strong></div></div>
{chart_markup(mode, data)}<div id="{mode}-legend" class="legend">{legend}</div>{comparison}
<p id="{mode}-design-guard" class="guard {'pass' if result['design_guard'] else 'fail'}">数值目标：{'通过' if result['design_guard'] else '尚未通过'}</p>
<p id="{mode}-player-guard" class="guard {'pass' if result['player_guard'] else 'fail'}">玩家要求：{'通过' if result['player_guard'] else '尚未通过'}</p>
<p id="{mode}-status" class="status">{'双重通过' if result['passed'] else '尚未双重通过'}：按理论规则验收，不靠一次幸运结果。</p></div>
<div class="view player"><h5>③ 自己当一次玩家</h5><p id="{mode}-journey" class="journey">尚未开始。启用脚本后，按“前进一步”查看同一规则下的实际过程。</p>
<div id="{mode}-meters" class="meters"></div>
<div class="actions player-actions"><button disabled data-step="{mode}">前进一步</button><button disabled data-play="{mode}">体验完整过程</button>{random_button}</div>
<p id="{mode}-sample-note" class="note">理论快照可直接阅读；逐步回放需要 JavaScript。</p>
<details class="history"><summary>查看本次完整记录</summary><ol id="{mode}-history"><li>尚无记录</li></ol></details></div></div></div>
<p class="note assumptions">{cfg['note']} 修改参数会清空回放。题目目标均为教学约束。</p></section>'''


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
    result = document
    for mode in MODES:
        result = re.sub(r'\n*<!-- combat-lab:' + mode + r' -->.*?<!-- /combat-lab:' + mode + r' -->\n*', '\n\n', result, flags=re.S)
    if html_mode:
        # 普通教程外壳也能直接生成可操作的章节，已有的引用不重复写入。
        head, closing_tag, body = result.partition('</head>')
        if closing_tag:
            if 'href="assets/chapter1-combat.css"' not in head:
                head += '    <link rel="stylesheet" href="assets/chapter1-combat.css">\n'
            if 'src="assets/chapter1-combat.js"' not in head:
                head += '    <script src="assets/chapter1-combat.js" defer></script>\n'
            result = head + closing_tag + body
        for number in range(1, len(MODES) + 1):
            result = result.replace(f'<p><strong>题目{number}：', f'<p id="exercise-{number}"><strong>题目{number}：')
    for number, mode in reversed(list(enumerate(MODES, 1))):
        start = result.find(f'题目{number}：')
        hint = result.find('提示', start)
        if start < 0 or hint < 0:
            raise ValueError(f'missing question or hint {number}')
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
