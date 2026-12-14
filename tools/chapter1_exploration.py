"""第一章练习的对照图。初始读数直接来自当前实验，调参时由浏览器更新。"""
from __future__ import annotations


def _number(value: float) -> str:
    return f'{value:.2f}'.rstrip('0').rstrip('.')


def _scale(maximum: int, unit: str = '') -> str:
    return (f'<div class="explore-scale" aria-hidden="true"><span>0</span>'
            f'<span>{_number(maximum / 2)}</span><span>{maximum}{unit}</span></div>')


def _bar(label: str, value: float | None, maximum: int, key: str = '', unit: str = '',
         alternate: bool = False) -> str:
    width = 100 * (value or 0) / maximum
    text = '不会到达' if value is None else _number(value) + unit
    color = ' alternate' if alternate else ''
    return (f'<div class="explore-row{color}" data-bar="{key}" data-max="{maximum}" data-unit="{unit}">'
            f'<span>{label}</span><span class="explore-track" aria-hidden="true">'
            f'<span style="width:{width:g}%"></span></span><strong class="reading">{text}</strong></div>')


def _casts(events: list[dict]) -> str:
    times = [event['time'] for event in events if event['skill']]
    dots = ''.join(f'<span style="left:{t / 30 * 100:g}%"><strong class="reading">{_number(t)}</strong></span>'
                   for t in times)
    return (f'<div class="explore-casts">{dots}</div>'
            '<div class="explore-seconds" aria-hidden="true"><span>0 秒</span><span>10</span>'
            '<span>20</span><span>30 秒</span></div>')


def _actions(result: dict) -> str:
    blocks = ''.join(f'<span data-move="{e["action"]}" style="grid-column:span {e["end"] - e["start"]}">'
                     f'{e["action"]}</span>' for e in result['events'])
    spaces = '<span aria-hidden="true"></span>' * (10 - result['duration'])
    ticks = ''.join(f'<span>{n}</span>' for n in range(11))
    return (f'<div class="explore-actions">{blocks}{spaces}</div>'
            f'<div class="explore-seconds" aria-hidden="true">{ticks}</div>')


def exploration_chart(mode: str, values: dict, result: dict) -> str:
    r = result
    if mode == 'equipment':
        title = '两件装备平均每击打多少？'
        body = (_scale(2000, ' 点') + _bar('装备 A', r['expected_a'], 2000, 'a', ' 点')
                + _bar('装备 B', r['expected_b'], 2000, 'b', ' 点', True)
                + '<p class="note">如果只打 3 次，连续不暴击的概率有多大？</p>'
                + _scale(100, '%') + _bar('装备 A', .7 ** 3 * 100, 100, unit='%')
                + _bar('装备 B', (1 - r['probability3']) * 100, 100, 'miss', '%', True))
    elif mode == 'cooldown':
        title = '前 30 秒，技能在哪几秒出手？'
        body = ('<p class="note">每个点代表一次施放。第一次在第 0 秒，第 30 秒不计入。</p>'
                + _casts(r['events'])
                + '<p class="note">加上普攻，平均每秒打出多少伤害？</p>'
                + _scale(250) + _bar('前 30 秒', r['finite_damage'] / 30, 250, 'window')
                + _bar('长期', r['total_dps'], 250, 'total', alternate=True))
    elif mode == 'weights':
        title = '分配前后，每击的期望伤害变了多少？'
        body = (_scale(1500, ' 点') + _bar('分配前', 1300, 1500, unit=' 点', alternate=True)
                + _bar('分配后', r['expected'], 1500, 'expected', ' 点')
                + f'<p class="note reading">当前攻击 <strong data-figure-key="atk">{r["atk"]}</strong>，暴击率 '
                f'<strong data-figure-key="crit">{_number(100 * r["crit"])}%</strong>。</p>'
                '<p class="note">两根柱子相差多少点？再用这个差值除以分配前的伤害，就能算出提升比例。</p>')
    elif mode == 'prd':
        title = '之前都没触发，这一次的概率是多少？'
        body = _scale(100, '%') + ''.join(
            _bar(f'第 {n} 次', p * 100 if n <= r['actual_cap'] else None, 100, str(n), '%')
            for n, p in enumerate(r['hazards'], 1))
        body += '<p class="note">触发后重新从第 1 次开始。试着调高首次概率，观察最晚第几次一定触发。</p>'
    elif mode == 'rotation':
        title = '把动作排进 10 秒时间轴'
        body = ('<p class="note">每格 1 秒。点选动作，观察它从第几秒开始，到第几秒结束。</p>'
                + _actions(r)
                + f'<p class="note reading">还剩 <strong data-figure-key="free">{10 - r["duration"]}</strong> 秒可安排，'
                f'当前有 <strong data-figure-key="resource">{r["resource"]}</strong> 点资源。</p>'
                '<p class="note">G 生成资源，S 消耗资源，F 填充，W 等待。</p>')
    elif mode == 'diagnosis':
        title = '调参后，持续输出和施放间隔怎么变？'
        body = ('<p class="note">持续输出（每秒伤害）</p>'
                + _scale(130) + _bar('原方案', 85, 130, alternate=True)
                + _bar('当前', r['dps'], 130, 'dps')
                + '<p class="note">两次技能之间要等多久？</p>'
                + _scale(15, ' 秒') + _bar('原方案', 30 / 2.1, 15, unit=' 秒', alternate=True)
                + _bar('当前', r['interval'], 15, 'interval', ' 秒')
                + f'<p class="note reading">冷却要 <strong data-figure-key="cd">{_number(r["cd"])}</strong> 秒，'
                f'攒够资源要 <strong data-figure-key="charge">{_number(30 / r["regen"])}</strong> 秒。哪个更久？</p>')
    else:
        raise ValueError(f'No comparison for {mode}')
    return f'<div id="{mode}-comparison" class="view exploration"><h5>{title}</h5>{body}</div>'
