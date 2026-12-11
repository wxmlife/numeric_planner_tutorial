"""第一章答案图的绘图布局；只使用传入的章节画布，不改变共享画布。"""
from __future__ import annotations

BLUE = "#2F80ED"
CORAL = "#F16B5B"
TEAL = "#00A6A6"
INK = "#14213D"
MUTED = "#5D6B82"


def _point(canvas, x, y, text, color=BLUE):
    # A reserved bottom strip keeps explanations off the plotted trajectory.
    canvas.interactive_annotation(x, y, 380, 544, text, color=color)


def _bars(canvas, items, maximum, unit, x_title="方案"):
    sx, sy = canvas.axes((0, len(items)), (0, maximum), [], [0, maximum / 2, maximum],
                         x_title, unit)
    for i, (name, value, color) in enumerate(items):
        x = sx(i + .5)
        canvas._rect(x - 44, sy(value), 88, sy(0) - sy(value), fill=color, radius=5)
        canvas._text(x, sy(value) - 10, f"{value:g}", fill=INK, weight=700, anchor="middle")
        canvas._text(x, 502, name, size=12, fill=INK, anchor="middle", data_role="x-axis-tick")
    return sx, sy


def draw_answer(canvas, spec):
    slug = spec.slug
    if slug == "exercise-1-damage-models":
        defenses = [0, 500, 1000, 2000]
        sx, sy = canvas.axes((0, 4), (0, 1400), [], [0, 500, 1000], "敌人防御DEF（点）", "单击伤害（点）")
        canvas.legend([("最低伤害减法", CORAL, None), ("乘法", BLUE, None)])
        for i, defense in enumerate(defenses):
            values = [max(1000-defense, 100), 100000/(100+defense)]
            for side, (value, color) in enumerate(zip(values, [CORAL, BLUE])):
                x = sx(i+.5) + (side-.5)*47
                canvas._rect(x-20, sy(value), 40, sy(0)-sy(value), fill=color, radius=3)
                canvas._text(x, sy(value)-9, f"{value:.2f}".rstrip('0').rstrip('.'), size=11,
                             fill=INK, weight=700, anchor="middle")
            canvas._text(sx(i+.5), 502, str(defense), anchor="middle", data_role="x-axis-tick")
        _point(canvas, sx(3.5)-23.5, sy(50), "DEF2000、HP1000：减法100伤害需10击；乘法47.62需21击", CORAL)
    elif slug == "exercise-2-critical-choice":
        sx, sy = _bars(canvas, [("装备A · +200攻击", 1560, BLUE), ("装备B · +20暴击百分点", 1500, CORAL)], 2000, "期望伤害（点/击）", "装备")
        canvas._text(130, 279, "3击全不暴击：A为0.7³=34.3%；B为0.5³=12.5%", size=12, fill=MUTED)
        _point(canvas, sx(1.5), sy(750), "B的均值较低，但短战斗更少连续不暴击；两种指标要分开", CORAL)
    elif slug == "exercise-3-cooldown-dps":
        left, right, y = 125, 850, 350
        x = lambda t: left + (right-left)*t/30
        canvas._text(left, 264, "技能时间轴：每7秒一次，每次500伤害", size=13, fill=INK, weight=700)
        canvas._line(left, y, right, y, stroke=BLUE, width=2)
        for t in (0, 7, 14, 21, 28):
            canvas._circle(x(t), y, 6, fill=BLUE)
            canvas._text(x(t), 327, "500", anchor="middle", fill=INK)
        canvas._line(left, 482, right, 482, stroke=INK, width=1)
        for t in (0, 7, 14, 21, 28, 30):
            canvas._text(x(t), 498, str(t), anchor="middle", data_role="x-axis-tick")
        canvas._text(right, 517, "时间（秒），30秒不计入本窗口", anchor="end", data_role="x-axis-title")
        canvas._text(left, 415, "持续：普攻100 + 技能500÷7 = 171.43 DPS", size=14, fill=INK, weight=700)
        canvas._text(left, 445, "[0,30)：普攻3000 + 技能2500 = 5500伤害，窗口183.33 DPS", size=13, fill=MUTED)
        _point(canvas, x(21), y, "21秒是第4次施放；窗口计入0秒首发，因此窗口DPS高于长期值")
    elif slug == "exercise-4-marginal-gain":
        sx, sy = _bars(canvas, [("原始属性", 1300, TEAL), ("+100攻击", 1430, BLUE), ("+10暴击百分点", 1400, CORAL)], 1800, "期望伤害（点/击）", "单独增加一种属性")
        canvas._text(130, 279, "相对1300基准：攻击提升10%；暴击提升7.69%", size=12, fill=MUTED)
        _point(canvas, sx(1.5), sy(700), "攻击增量130÷1300=10%；暴击增量100÷1300=7.69%")
    elif slug == "exercise-6-prd":
        c = .11893510077296912
        sx, sy = canvas.axes((1, 8), (0, 1.18), list(range(1, 9)), [0, .3, .6, 1],
                             "本轮第几次尝试", "触发概率（%）", y_formatter=lambda p:f"{p:.0%}")
        canvas.legend([("本次条件触发率", BLUE, None), ("长期30%参考", CORAL, "7 4")])
        points = [(sx(n), sy(min(1, n*c) if n<8 else 1)) for n in range(1, 9)]
        canvas._polyline(points, stroke=BLUE)
        canvas._line(sx(1), sy(.3), sx(8), sy(.3), stroke=CORAL, width=2, dash="7 4")
        for x,y in points:
            canvas._circle(x,y,3,fill=BLUE)
        _point(canvas, sx(8), sy(1), "第8次强制100%，不再用8C；成功后下一次重置为C")
    elif slug == "exercise-7-rotation":
        left, right = 125, 850
        x = lambda t: left + (right-left)*t/10
        canvas._text(left, 260, "动作占用：G冷却4秒；S冷却5秒；CD从动作开始计；初始资源0，上限5", size=12, fill=INK)
        actions = [(0,2,'G',BLUE),(2,3,'S',CORAL),(3,4,'F',TEAL),(4,6,'G',BLUE),(6,7,'F',TEAL),(7,8,'S',CORAL),(8,9,'F',TEAL),(9,10,'F',TEAL)]
        for start,end,name,color in actions:
            canvas._rect(x(start)+2, 287, x(end)-x(start)-4, 47, fill=color, radius=4)
            canvas._text((x(start)+x(end))/2, 317, name, size=15, weight=700, fill="#07111F", anchor="middle")
        canvas._text(left, 367, "资源：G完成时+3；S开始时−3；末尾回到0，可重复", size=12, fill=INK)
        resource = [(0,0),(2,0),(2,3),(2,0),(6,0),(6,3),(7,3),(7,0),(10,0)]
        y = lambda amount: 459-amount*19
        canvas._polyline([(x(t),y(amount)) for t,amount in resource], stroke=BLUE)
        for amount in (0,3):
            canvas._text(left-10, y(amount)+4, str(amount), anchor="end")
        canvas._line(left, 482, right, 482, stroke=INK, width=1)
        for t in (0,2,3,4,6,7,8,9,10):
            canvas._text(x(t), 498, str(t), anchor="middle", data_role="x-axis-tick")
        canvas._text(right, 517, "时间（秒）", anchor="end", data_role="x-axis-title")
        _point(canvas, x(2), y(3), "2秒先结算G得到3资源，再开始S扣回0；这两步有顺序")
    elif slug == "exercise-8-diagnosis":
        sx, sy = _bars(canvas, [("原值",85,TEAL),("只减CD20%",85,CORAL),("减CD20%＋回能30%",95.5,BLUE)],120,"持续输出（DPS）","教学调参方案")
        canvas._text(130, 279, "持续技能间隔分别为14.29秒、14.29秒、10.99秒", size=12, fill=MUTED)
        _point(canvas, sx(1.5), sy(40), "只改CD没有效果：攒够30资源要14.29秒，资源才是瓶颈", CORAL)
    else:
        raise KeyError(slug)
    return canvas.document()
