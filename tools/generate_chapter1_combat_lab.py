#!/usr/bin/env python3
"""生成第一章八种战斗调参练习及无脚本快照。"""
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
TEMPLATE_PATH = Path(__file__).with_name('chapter1_combat_lab_template.html')


def snapshot(mode: str, r: dict) -> tuple[str, str, str, str]:
    if mode in ('damage', 'armor'):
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
        return dict(x='护甲 A', y='减伤 / %（负数为易伤）', series=[
            dict(label='当前K的护甲曲线', points=[[a, 100 * a / (v['k'] + abs(a))] for a in range(-100, 501, 10)]),
            dict(label='50–500护甲下限20%', points=[[50, 20], [500, 20]]),
            dict(label='50–500护甲上限80%', points=[[50, 80], [500, 80]])])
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


def _section(mode: str) -> str:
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
<h2 id="{mode}-heading">{cfg['title']}</h2><p class="task"><strong>本题目标：</strong>{cfg['task']}</p>
<div class="workspace"><aside class="controls"><h3>① 数值策划 · 调参数</h3><p class="formula">{cfg['formula']}</p>{''.join(controls)}
<div class="actions"><button disabled data-preset="{mode}">查看可行方案</button><button disabled data-reset="{mode}">恢复题目原值</button></div></aside>
<div class="views"><article class="view"><h3>② 看曲线，检查两项要求</h3>
<div class="stats"><div><span>{a}</span><strong id="{mode}-primary">{b}</strong></div><div><span>{c}</span><strong id="{mode}-secondary">{d}</strong></div></div>
{chart_markup(mode, data)}<div id="{mode}-legend" class="legend">{legend}</div>{comparison}
<p id="{mode}-design-guard" class="guard {'pass' if result['design_guard'] else 'fail'}">数值目标：{'通过' if result['design_guard'] else '尚未通过'}</p>
<p id="{mode}-player-guard" class="guard {'pass' if result['player_guard'] else 'fail'}">玩家要求：{'通过' if result['player_guard'] else '尚未通过'}</p>
<p id="{mode}-status" class="status">{'双重通过' if result['passed'] else '尚未双重通过'}：按理论规则验收，不靠一次幸运结果。</p></article>
<article class="view player"><h3>③ 自己当一次玩家</h3><p id="{mode}-journey" class="journey">尚未开始。启用脚本后，按“前进一步”查看同一规则下的实际过程。</p>
<div id="{mode}-meters" class="meters"></div>
<div class="actions player-actions"><button disabled data-step="{mode}">前进一步</button><button disabled data-play="{mode}">体验完整过程</button>{random_button}</div>
<p id="{mode}-sample-note" class="note">理论快照可直接阅读；逐步回放需要 JavaScript。</p>
<details class="history"><summary>查看本次完整记录</summary><ol id="{mode}-history"><li>尚无记录</li></ol></details></article></div></div>
<p class="note assumptions">{cfg['note']} 修改参数会清空回放。题目目标均为教学约束。</p></section>'''


def render_lab() -> str:
    config = json.dumps(CONFIG, ensure_ascii=False, separators=(',', ':'))
    nav = ''.join(f'<a href="#{mode}" data-mode="{mode}">{CONFIG[mode]["name"]}</a>' for mode in MODES)
    return TEMPLATE_PATH.read_text().replace('@@NAV@@', nav).replace('@@SECTIONS@@', '\n'.join(_section(m) for m in MODES)).replace('@@CONFIG@@', config)


def generate_assets(outputs: list[Path]) -> None:
    document = render_lab()
    for directory in outputs:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / ASSET_NAME).write_text(document)


def simulator_markup(mode: str, *, html_mode: bool = False) -> str:
    if mode not in MODES:
        raise ValueError('unknown mode')
    source = f'assets/formula-charts/chapter1/{ASSET_NAME}#{mode}'
    return f'''<!-- combat-lab:{mode} -->
<figure class="curve-tuning-lab combat-tuning-lab" data-mode="{mode}">
  <div class="curve-tuning-lab__viewport">
    <iframe class="curve-tuning-lab__frame" src="{source}" title="第一章互动练习 · {CONFIG[mode]['name']}" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先达到题目目标，再逐步体验同一规则下的战斗。<a href="{source}" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /combat-lab:{mode} -->'''


def inject_simulators(document: str, *, html_mode: bool) -> str:
    result = document
    for mode in MODES:
        result = re.sub(r'\n*<!-- combat-lab:' + mode + r' -->.*?<!-- /combat-lab:' + mode + r' -->\n*', '\n\n', result, flags=re.S)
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
    parser.add_argument('--sync-docs', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    generate_assets([root / 'assets/formula-charts/chapter1', root / 'html/assets/formula-charts/chapter1'])
    if args.sync_docs:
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
    print('Generated eight Chapter 1 combat labs.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
