"""第一章战斗练习的精确模型；伤害、概率、时间与玩家回放口径分开。"""
from __future__ import annotations

import math

MODES = ('damage', 'equipment', 'cooldown', 'weights', 'armor', 'prd', 'rotation', 'diagnosis')
ROTATION_PRESET = ['G', 'S', 'F', 'G', 'F', 'S', 'F', 'F']
CONFIG = {
    'damage': dict(name='1 伤害与击杀', title='防御越来越高，哪条线会先变平？',
        task='对手防御 2000 时，每击打出 80–120 点伤害，12 击内获胜。',
        formula='减法取「1000 − 防御」和「1000 × 保底比例」中较大的数。乘法用 1000 × 100 ÷（100 + 防御）。',
        note='对手生命 1000，从第 1 秒起每秒一击，按未取整伤害扣血。',
        controls=[('floor','减法保底比例',5,20,1,'%'), ('model','试打使用的模型',0,1,1,'')],
        defaults=dict(model=0,floor=10,defense=2000), preset=dict(model=0,floor=10,defense=2000)),
    'equipment': dict(name='2 装备与暴击', title='哪件装备平均伤害更高？只打十次也一样吗？',
        task='教学挑战：让装备B的期望伤害≥A且≤1800；B在3击内至少暴击一次的概率≥90%。',
        formula='E_A=(1000+攻击加成)×1.3；E_B=1000×(1+0.3+暴击加成)；3击至少一暴=1−(1−p)³',
        note='原题基础暴击30%、暴击总倍率2。暴击加成单位是百分点。A/B的10击使用相同随机数作公平对照，单场结果不用于理论验收。',
        controls=[('attack','装备A增加攻击',0,400,10,'点'), ('crit','装备B增加暴击率',0,40,1,'个百分点')],
        defaults=dict(attack=200,crit=20), preset=dict(attack=200,crit=30)),
    'cooldown': dict(name='3 冷却与DPS', title='30 秒内能放几次技能？相邻两次隔多久？',
        task='教学挑战：技能持续DPS达到70–90，相邻两次技能的等待不超过7秒。',
        formula='CD=10×(1−CDR)；技能持续DPS=500/CD；总持续DPS=100+500/CD',
        note='每秒普攻一次，每击 100。技能伤害 500，不占普攻且资源充足。第 0 秒同时普攻和放技能，第 30 秒不再攻击。',
        controls=[('cdr','冷却缩减',0,60,1,'%')],
        defaults=dict(cdr=30), preset=dict(cdr=30)),
    'weights': dict(name='4 属性预算', title='把滑块分别拉到两端，两种加点各能提升多少？',
        task='教学挑战：相对原期望1300提升至少9.5%；不暴击时也要打出至少1090伤害。',
        formula='攻击=1000+x；暴击率=30%+(100−x)×0.1个百分点；期望=攻击×(1+暴击率)',
        note='每点预算换1攻击或0.1个百分点暴击，总预算固定100。本题成本是教学假设，不是所有游戏的通用属性价值；总暴击倍率固定2。',
        controls=[('attack_points','分配给攻击的预算',0,100,10,'点')],
        defaults=dict(attack_points=100), preset=dict(attack_points=100)),
    'armor': dict(name='5 护甲曲线与英雄对决', title='对手加了防御，我要多打多久？',
        task='原题要求：护甲50–500时减伤保持20%–80%，支持负护甲，零护甲处减伤为0且一阶导数连续。对决用于观察这条公式带来的体验，胜负不作为答题条件。',
        formula='减伤 R=A/(K+|A|)；每击伤害=1000×(1−R)；理论击败时间=⌈3000/每击伤害⌉ 秒',
        note='双方HP3000、ATK1000，我方护甲固定100，对方护甲可调；两人每秒同时命中一次，首次在第1秒，无暴击、闪避、技能或回血。K对双方共用。理论击败时间假设能一直攻击；实际有人倒下就停止，同秒互杀为平局。原题验收只看曲线条件，不额外限制击杀次数。',
        controls=[('k','护甲曲线常数 K',50,300,5,'点'), ('defense','对方英雄护甲',-100,500,10,'点')],
        defaults=dict(k=150,defense=100), preset=dict(k=150,defense=100)),
    'prd': dict(name='6 PRD与重置', title='从较低的首次概率开始，怎样让长期触发率接近 30%？',
        task='教学挑战：长期触发率29.9%–30.1%，最多连续失败7次；最坏等待不超过5秒。',
        formula='前7次 h(n)=min(nC,1)，第8次100%；长期触发率=1/E[X]，成功后回到第1次',
        note='成功后回到第 1 次。比较本次概率与累计概率，再换几组样本，观察每轮等待时间。滑块每格为 0.01 个百分点。',
        controls=[('c','首次触发概率 C',5,20,.01,'%'), ('rate','每秒尝试次数',.5,2,.1,'次/秒')],
        defaults=dict(c=8,rate=1), preset=dict(c=11.89,rate=1.6)),
    'rotation': dict(name='7 编排技能循环', title='怎样排满 10 秒，让下一轮也能顺利接上？',
        task='排满 10 秒，结束时资源归零，下一轮不受冷却限制。试试还能不能提高总伤害。',
        formula='G：2秒/200%/+3资源/CD4秒；S：1秒/500%/−3资源/CD5秒；F：1秒/100%/无CD',
        note='初始资源0、上限5。CD从动作开始计；S开始扣资源，G结束产资源，所有伤害在动作结束结算。等待W占1秒。最优性仅针对这组固定规则。',
        controls=[], defaults=dict(sequence=[]), preset=dict(sequence=ROTATION_PRESET)),
    'diagnosis': dict(name='8 诊断战斗瓶颈', title='每次只改一项，哪一项能缩短技能间隔？',
        task='教学挑战：持续DPS调到95–105，持续两次技能间隔不超过12秒。先只改CD，再试资源回复。',
        formula='间隔=max(CD,30/回资源速度)；持续DPS=50+技能伤害/间隔',
        note='教学模型：普攻50/秒，技能500、CD10秒、耗30、回2.1/秒。战斗初始资源30/上限60，HP840、每秒承伤60，回放[0,14)秒；技能不占普攻。原题42%胜率须实测，不能由本模型推算。',
        controls=[('cdr','技能CD降低',0,30,1,'%'), ('regen','资源回复提高',0,60,5,'%'), ('skill','技能伤害提高',0,30,1,'%')],
        defaults=dict(cdr=0,regen=0,skill=0), preset=dict(cdr=20,regen=30,skill=0)),
}


def validate(mode: str, values: dict) -> None:
    if mode not in CONFIG:
        raise ValueError('unknown mode')
    for key, _label, low, high, _step, _unit in CONFIG[mode]['controls']:
        value = values.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'invalid {mode}.{key}')
    if mode == 'damage' and values['model'] not in (0, 1):
        raise ValueError('invalid damage model')
    if mode == 'damage' and values.get('defense', 2000) not in (0, 500, 1000, 2000):
        raise ValueError('invalid defense tier')
    if mode == 'rotation':
        sequence = values.get('sequence')
        if not isinstance(sequence, list) or len(sequence) > 50 or any(action not in ('G', 'S', 'F', 'W') for action in sequence):
            raise ValueError('invalid sequence')


def rotation_result(sequence: list[str]) -> dict:
    time = resource = damage = 0
    ready = {'G': 0, 'S': 0}
    starts = {'G': [], 'S': []}
    events, errors = [], []
    rules = {'G': (2, 4, 200), 'S': (1, 5, 500), 'F': (1, 0, 100), 'W': (1, 0, 0)}
    for index, action in enumerate(sequence):
        duration, cd, hit = rules[action]
        reason = None
        if time + duration > 10:
            reason = '动作结束超过10秒'
        elif action in ready and time < ready[action]:
            reason = f'{action}尚在冷却，需等到{ready[action]}秒'
        elif action == 'S' and resource < 3:
            reason = 'S需要3资源'
        elif action == 'G' and resource + 3 > 5:
            reason = 'G结算后资源超过上限5'
        if reason:
            errors.append(f'第{index + 1}个动作：{reason}')
            break
        before = resource
        if action == 'S':
            resource -= 3
        at_start = resource
        if action in ready:
            ready[action] = time + cd
            starts[action].append(time)
        if action == 'G':
            resource += 3
        damage += hit
        events.append(dict(action=action, start=time, end=time + duration, resource_before=before,
                           resource_start=at_start, resource_after=resource, damage=hit, cumulative=damage))
        time += duration
    valid = not errors
    repeatable = valid and time == 10 and resource == 0
    for action, cooldown in (('G', 4), ('S', 5)):
        if starts[action] and starts[action][0] + 10 - starts[action][-1] < cooldown:
            repeatable = False
    return dict(duration=time, resource=resource, damage=damage, valid=valid, repeatable=repeatable,
                events=events, errors=errors)


def rotation_optimum() -> int:
    """枚举合法十秒动作序列，避免把参考序列直接当成最优证明。"""
    best = 0
    def visit(sequence: list[str]) -> None:
        nonlocal best
        result = rotation_result(sequence)
        if not result['valid']:
            return
        if result['duration'] == 10:
            if result['repeatable']:
                best = max(best, result['damage'])
            return
        for action in ('G', 'S', 'F', 'W'):
            visit(sequence + [action])
    visit([])
    return best


def timed_events(cd: float, skill_damage: float, *, diagnosis: bool = False, regen: float = 0) -> list[dict]:
    """半开攻击窗口；最后一个零伤害事件只显示窗口终点。"""
    window = 14 if diagnosis else 30
    interval = max(cd, 30 / regen) if diagnosis else cd
    grouped = {float(t): dict(normal=True, skill=False) for t in range(window)}
    index = 0
    while index * interval < window - 1e-9:
        time = round(index * interval, 9)
        grouped.setdefault(time, dict(normal=False, skill=False))['skill'] = True
        index += 1
    grouped[float(window)] = dict(normal=False, skill=False)
    events = []
    resource, previous, cumulative = 30., 0., 0.
    for time in sorted(grouped):
        flags = grouped[time]
        hit = (50 if diagnosis else 100) * int(flags['normal']) + skill_damage * int(flags['skill'])
        if diagnosis:
            resource = min(60, resource + (time - previous) * regen)
            if flags['skill']:
                resource = max(0, resource - 30)
        cumulative += hit
        events.append(dict(time=time, damage=hit, cumulative=cumulative, normal=flags['normal'], skill=flags['skill'],
                           resource=resource if diagnosis else 0, hp=max(0, 840 - 60 * time) if diagnosis else 0))
        previous = time
    return events


def evaluate_mode(mode: str, values: dict) -> dict:
    # 旧调用只有 K 时，使用当前对决的初始护甲；显式非法值仍由 validate 拒绝。
    if mode == 'armor':
        values = dict(CONFIG['armor']['defaults'], **values)
    validate(mode, values)
    v = values
    if mode == 'damage':
        comparison = [
            dict(defense=d, protected=max(1000 - d, 1000 * v['floor'] / 100), multiplicative=100000 / (100 + d))
            for d in (0, 500, 1000, 2000)]
        selected = next(row for row in comparison if row['defense'] == v.get('defense', 2000))
        hit = selected['protected'] if v['model'] == 0 else selected['multiplicative']
        result = dict(damage=hit, hits=math.ceil(1000 / hit - 1e-10), comparison=comparison)
        design, player = selected['defense'] == 2000 and 80 <= hit <= 120, result['hits'] <= 12
    elif mode == 'equipment':
        a, b = (1000 + v['attack']) * 1.3, 1000 * (1.3 + v['crit'] / 100)
        result = dict(expected_a=a, expected_b=b, probability3=1 - (1 - (.3 + v['crit'] / 100)) ** 3)
        design, player = b + 1e-9 >= a and b <= 1800, result['probability3'] >= .9
    elif mode == 'cooldown':
        cd = 10 * (1 - v['cdr'] / 100)
        events = timed_events(cd, 500)
        result = dict(cd=cd, skill_dps=500 / cd, total_dps=100 + 500 / cd, finite_damage=events[-1]['cumulative'],
                      skill_casts=sum(event['skill'] for event in events), events=events)
        design, player = 70 <= result['skill_dps'] <= 90, cd <= 7
    elif mode == 'weights':
        atk, crit = 1000 + v['attack_points'], .3 + (100 - v['attack_points']) * .001
        expected = atk * (1 + crit)
        result = dict(atk=atk, crit=crit, expected=expected, gain=expected / 1300 - 1, base_hit=atk)
        design, player = result['gain'] >= .095 - 1e-12, atk >= 1090
    elif mode == 'armor':
        k, defense = v['k'], v['defense']
        reduction = defense / (k + abs(defense))
        hit = 1000 * (1 - reduction)
        return_hit = 1000 * k / (k + 100)
        hits = math.ceil(3000 / hit - 1e-10)
        enemy_hits = math.ceil(3000 / return_hit - 1e-10)
        duration = min(hits, enemy_hits)
        winner = 'draw' if hits == enemy_hits else 'player' if hits < enemy_hits else 'opponent'
        events = []
        player_hp = opponent_hp = 3000
        for time in range(1, duration + 1):
            # 用理论次数判定归零，避免整除边界的浮点残血延长战斗。
            next_player_hp = 0 if time >= enemy_hits else max(0, 3000 - time * return_hit)
            next_opponent_hp = 0 if time >= hits else max(0, 3000 - time * hit)
            events.append(dict(time=time, player_hp=next_player_hp, opponent_hp=next_opponent_hp,
                               damage_to_player=return_hit, damage_to_opponent=hit,
                               hp_loss_to_player=player_hp - next_player_hp,
                               hp_loss_to_opponent=opponent_hp - next_opponent_hp,
                               winner=winner if time == duration else None))
            player_hp, opponent_hp = next_player_hp, next_opponent_hp
        result = dict(reduction50=50 / (50 + k), reduction500=500 / (500 + k),
                      defense=defense, reduction=reduction, damage=hit, hits=hits, ttk=hits,
                      return_damage=return_hit, enemy_hits=enemy_hits, enemy_ttk=enemy_hits,
                      baseline_damage=return_hit, baseline_ttk=enemy_hits,
                      winner=winner, duration=duration, events=events,
                      comparison=[dict(defense=a, damage=1000 * k / (k + a),
                                       ttk=math.ceil(3000 / (1000 * k / (k + a)) - 1e-10))
                                  for a in (100, 300, 500)])
        design, player = 125 <= k <= 200, True
    elif mode == 'prd':
        hazards = [min(n * v['c'] / 100, 1) if n < 8 else 1 for n in range(1, 9)]
        survival = 1.
        pmf, cdf = [], []
        for chance in hazards:
            pmf.append(survival * chance)
            survival *= 1 - chance
            cdf.append(1 - survival)
        mean = sum((n + 1) * mass for n, mass in enumerate(pmf))
        actual_cap = next(n + 1 for n, chance in enumerate(hazards) if chance == 1)
        result = dict(mean=mean, rate=1 / mean, worst_time=actual_cap / v['rate'], max_failures=actual_cap - 1,
                      actual_cap=actual_cap, pmf=pmf, cdf=cdf, hazards=hazards)
        design, player = .299 <= result['rate'] <= .301, result['worst_time'] <= 5
    elif mode == 'rotation':
        result = rotation_result(v['sequence'])
        design, player = result['duration'] == 10 and result['damage'] >= 1800, result['repeatable']
    else:
        cd, regen, skill = 10 * (1 - v['cdr'] / 100), 2.1 * (1 + v['regen'] / 100), 500 * (1 + v['skill'] / 100)
        interval = max(cd, 30 / regen)
        events = timed_events(cd, skill, diagnosis=True, regen=regen)
        result = dict(cd=cd, regen=regen, skill_damage=skill, interval=interval, frequency=1 / interval,
                      dps=50 + skill / interval, events=events, finite_damage=events[-1]['cumulative'],
                      skill_casts=sum(event['skill'] for event in events))
        design, player = 95 <= result['dps'] <= 105, interval <= 12
    result.update(design_guard=bool(design), player_guard=bool(player), passed=bool(design and player))
    return result
