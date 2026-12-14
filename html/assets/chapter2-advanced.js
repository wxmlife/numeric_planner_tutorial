/* 第二章挑战题。图表、试算与回放共用同一次计算，只有展示层取小数。 */
(() => {
    'use strict';
    const fmt = (value, places = 2) => String(Number(value.toFixed(places)));
    const range = (key, label, min, max, step, unit) => ({key, label, min, max, step, unit});
    const choice = (key, label, options) => ({...range(key, label, 0, options.length - 1, 1, ''), options});
    const line = (name, rows, key) => ({name, points: rows.map((row, index) => [index, row[key]])});

    // 只折算新升的等级，跨越分段时已拿到的成长不回退。
    function effectiveLevel(level, tail) {
        return Math.min(level, 100) + Math.min(100, Math.max(level - 100, 0)) * .5
            + Math.min(100, Math.max(level - 200, 0)) * .25 + Math.max(level - 300, 0) * tail / 100;
    }
    const logStat = level => 1000 * Math.log10(1 + .1 * level);
    const limits = [Infinity, 1200, 1400, 1600];
    const expansion = {
        name: '长期成长',
        title: '每三个月开一批新等级，五年后还能变强吗？',
        guide: '先看直接升级的曲线，再调每季级数和高等级效率。试一试封顶后，哪一季开始没有属性收益。',
        rules: '从 50 级开始，每季升满新开放的等级。每百级新增等级分别按 100%、50%、25% 折算，超出 300 的部分按滑块折算。两条线都用 1000 × log₁₀(1 + 0.1 × 等级)，调整线代入折算等级后再封顶。',
        target: '教学检验只看这一项属性。设长期上限不超过 1400 点，前 20 季每季至少增加 2 点。封顶后还可以安排什么成长目标？',
        controls: [
            range('step', '每季开放', 5, 30, 5, '级'),
            range('tail', '300 级后效率', 5, 25, 5, '%'),
            choice('limit', '属性上限', ['不封顶', '1200 点', '1400 点', '1600 点'])
        ],
        defaults: {step: 20, tail: 20, limit: 0},
        preset: {step: 15, tail: 10, limit: 2},
        stepLabel: '体验下一季', playLabel: '体验五年',
        run(v) {
            const cap = limits[v.limit];
            const rows = [];
            for (let i = 0; i <= 20; i++) {
                const level = 50 + i * v.step;
                const effective = effectiveLevel(level, v.tail);
                const adjusted = Math.min(cap, logStat(effective));
                rows.push({level, effective, raw: logStat(level), adjusted,
                    gain: i ? adjusted - rows[i - 1].adjusted : 0});
            }
            const final = rows[20];
            const gains = rows.slice(1).map(r => r.gain);
            const weakest = Math.min(...gains);
            const firstWeak = gains.findIndex(n => n < 2) + 1;
            return {
                charts: [
                    {type: 'line', title: '每季升满后的属性', x: '季度', y: '属性 / 点',
                        series: [line('直接按等级计算', rows, 'raw'), line('应用当前规则', rows, 'adjusted')]},
                    {type: 'line', title: '这一季比上一季多了多少？', x: '季度', y: '新增 / 点',
                        series: [{name: '当前规则的增量', points: gains.map((g, i) => [i + 1, g])},
                            {name: '练习目标', points: [[1, 2], [20, 2]]}]}
                ],
                stats: [['五年后等级', final.level + ' 级'], ['五年后属性', fmt(final.adjusted) + ' 点']],
                checks: [
                    [cap <= 1400, Number.isFinite(cap) ? '长期最多 ' + cap + ' 点。' : '把时间再拉长，属性会停在哪里？'],
                    [weakest >= 2, firstWeak ? '第 ' + firstWeak + ' 季起新增不足 2 点。试着改变开放速度或效率。'
                        : '20 季中最少的一次仍有 ' + fmt(weakest) + ' 点提升。']
                ],
                frames: rows.map((r, i) => ({
                    focus:[i,i],
                    text: i === 0 ? '我已达到 50 级，等下个季度开放新等级。'
                        : '第 ' + i + ' 季，我升到 ' + r.level + ' 级。' + (r.gain > 0
                            ? '这次属性增加 ' + fmt(r.gain) + ' 点。'
                            : '属性已封顶，这次升级没有增加属性。还想解锁什么新玩法？'),
                    meters: [['已过季度', i, 20, '季'], ['当前属性', r.adjusted, Number.isFinite(cap) ? cap : 1900, '点']]
                })),
                quiz: [['五年后等级', final.level, 0, '从 50 级起算，五年有多少个季度？'],
                    ['折算等级', final.effective, 2, '每段只折算这一段新增的级数，逐段累加。'],
                    ['五年后属性', final.adjusted, 2, '将折算等级代入对数式，再检查是否达到属性上限。']]
            };
        }
    };

    const paths = ['力量', '敏捷', '智力'];
    const traits = ['生命与物攻', '攻速与暴击', '魔法与控制'];
    const routes = {
        name: '路线平衡',
        title: '大家都选同一条路线时，转去冷门路线值得吗？',
        guide: '改动三条路线的人数，比较每周结算的经验倍率。从力量转线后，几天能补回损失的经验？第 8 天尝试转回力量。',
        rules: '选择率 = 路线人数 ÷ 总人数，经验倍率 = 1 + 补偿系数 ÷（选择率 + 0.5）。模拟中两周人数固定。角色 30 级，起始路线经验 1 万。每次转线花 3 万金币和 1 块石头，冷却 7 天。先转线再领 1000 × 倍率的经验，不取整。',
        target: '教学检验要求转线有经验损失，但保留至少 70%。试一组人数不同的路线，冷门经验倍率应更高，但不得高出热门路线 25% 以上。战斗强弱还需实测。',
        table: {headers: ['路线', '角色特色', '取舍'], rows: [['力量', '生命与物攻', '魔攻较低'], ['敏捷', '攻速与暴击', '生命较少'], ['智力', '魔法与控制', '防御较低']]},
        controls: [
            range('power', '力量人数', 5, 100, 5, '人'),
            range('speed', '敏捷人数', 0, 100, 5, '人'),
            range('magic', '智力人数', 0, 100, 5, '人'),
            range('bonus', '补偿系数', 0, .6, .05, ''),
            range('keep', '转线保留经验', 50, 100, 5, '%'),
            choice('target', '先转去哪条路线', ['敏捷', '智力'])
        ],
        defaults: {power: 65, speed: 25, magic: 10, bonus: 0, keep: 100, target: 0},
        preset: {power: 60, speed: 30, magic: 10, bonus: .3, keep: 80, target: 1},
        stepLabel: '过一天', playLabel: '体验两周',
        run(v) {
            const counts = [v.power, v.speed, v.magic];
            const total = counts.reduce((a, b) => a + b, 0);
            const share = counts.map(c => c / total);
            const factor = share.map(p => 1 + v.bonus / (p + .5));
            const uplift = Math.max(...factor) / Math.min(...factor) - 1;
            const varied = Math.max(...counts) !== Math.min(...counts);
            const destination = v.target + 1;
            let xp = 10000, route = 0, coins = 60000, stones = 2, eligible = 1;
            const frames = [];
            for (let day = 0; day <= 14; day++) {
                let text = '我走力量路线，有 1 万路线经验、6 万金币和 2 块洗点石。明天转去' + paths[destination] + '路线。';
                if (day) {
                    text = '第 ' + day + ' 天，';
                    if (day >= eligible && stones > 0 && coins >= 30000) {
                        route = day === 1 ? destination : 0;
                        xp *= v.keep / 100;
                        coins -= 30000;
                        stones--;
                        eligible = day + 7;
                        text += '我转到' + paths[route] + '路线，擅长' + traits[route] + '。保留 ' + fmt(xp)
                            + ' 经验，还剩 ' + coins + ' 金币、' + stones + ' 块石头。';
                    } else if (stones > 0) {
                        text += '我还在' + paths[route] + '路线，冷却中，第 ' + eligible + ' 天才能转回。';
                    } else {
                        text += '洗点石已用完，我留在力量路线。';
                    }
                    const earned = 1000 * factor[route];
                    xp += earned;
                    text += '今天获得 ' + fmt(earned) + ' 经验。';
                }
                frames.push({text, focus:[route,route], meters: [['路线经验', xp, 41000, '点'], ['洗点石', stones, 2, '块']]});
            }
            return {
                charts: [
                    {type: 'bar', title: '三条路线各占多少人？', unit: '%', max: 100,
                        bars: paths.map((name, i) => [name, share[i] * 100]), focus: destination},
                    {type: 'bar', title: '同样玩一天能拿多少经验？', unit: '点', max: 2200,
                        bars: paths.map((name, i) => [name, factor[i] * 1000]), focus: destination}
                ],
                stats: [['首转路线倍率', fmt(factor[destination], 3) + ' 倍'], ['冷门比热门多得', fmt(100 * uplift) + '%']],
                checks: [[v.keep >= 70 && v.keep < 100, '首次转线损失 ' + fmt((100 - v.keep) * 100) + ' 经验。'],
                    [varied && v.bonus > 0 && uplift <= .25 + 1e-12,
                        !varied ? '人数相同，换一组人数测试补偿效果。' : '冷门路线比热门多得 ' + fmt(100 * uplift) + '% 经验。实际胜率仍需另行验证。']],
                frames,
                quiz: [['首转路线占比（%）', share[destination] * 100, 2, '先把人数加起来，再算目标路线占比。'],
                    ['第 1 天结余经验', frames[1].meters[0][1], 2, '先保留一部分初始经验，再加当天获得的经验。选择率按小数代入。']]
            };
        }
    };

    const totalPoints = (n, base) => Math.floor(base * n + 50 * n * n / (n + 5));
    const rebirth = {
        name: '转生收益',
        title: '第十次转生后，我还能得到什么？',
        guide: '比较第 10 和第 11 转。再把次数拉到 80，观察继承率和对战差距。哪一种奖励能一直积累？',
        rules: '转生 n 次。继承从 10% 起算，前 10 转每转加 5 个百分点，之后每转减 1 个百分点，再应用下限。累计点数取「基础点数 × n + 50n² ÷ (n + 5)」的整数部分。对新人差距按 √n × 对战系数计算，再应用上限。',
        target: '教学检验要求每转至少新增 100 点，长期继承不低于 10%，对新人差距最多 35%。这些条件不能代替玩家对奖励价值的评价。',
        controls: [
            range('rounds', '计划转生', 11, 80, 1, '次'),
            range('base', '每转基础点数', 50, 100, 5, '点'),
            range('floor', '继承率下限', 0, 30, 5, '%'),
            range('coefficient', '对战系数', 5, 20, 1, '%'),
            range('cap', '对战差距上限', 20, 100, 5, '%')
        ],
        defaults: {rounds: 20, base: 75, floor: 0, coefficient: 12, cap: 60},
        preset: {rounds: 11, base: 100, floor: 10, coefficient: 10, cap: 35},
        stepLabel: '转生一次', playLabel: '完成计划',
        run(v) {
            const rows = Array.from({length:v.rounds + 1}, (_, n) => {
                const raw = 10 + 5 * Math.min(n, 10) - Math.max(0, n - 10);
                const points = totalPoints(n, v.base);
                return {raw, kept: Math.max(raw, v.floor), gap: Math.min(v.cap, Math.sqrt(n) * v.coefficient),
                    points, earned:n ? points - totalPoints(n - 1, v.base) : 0};
            });
            const final = rows[v.rounds];
            const least = Math.min(...rows.slice(1).map(r => r.earned));
            return {
                charts: [
                    {type: 'line', title: '继承和对战差距如何变化？', x: '转生次数', y: '百分比 / %', focus: 10,
                        series: [line('结算继承率', rows, 'kept'), line('对新人差距', rows, 'gap'), line('未保底继承率', rows, 'raw')]},
                    {type: 'line', title: '转生点数怎样积累？', x: '转生次数', y: '点数', focus: 10,
                        series: [line('累计持有', rows, 'points'), line('本转新得', rows, 'earned')]},
                ],
                stats: [['最后一转新得', final.earned + ' 点'], ['对新人差距', fmt(final.gap) + '%']],
                checks: [[least >= 100, '计划内每转最少新增 ' + least + ' 点。'],
                    [v.floor >= 10, '长期继承会降到 ' + v.floor + '%。试试把计划延长到 80 转。'],
                    [v.cap <= 35, '若继续转生，对新人差距最多 ' + v.cap + '%。']],
                frames: rows.map((r, n) => ({
                    focus:[n,n],
                    text: !n ? '我还没转生。每次转生把点数存起来，看看哪次能再换一份奖励。'
                        : '第 ' + n + ' 转，继承 ' + r.kept + '%，新增 ' + r.earned + ' 点。若都换经验加成，可以加 '
                            + Math.min(50, Math.floor(r.points / 100)) + '%（每百点换 1%，最多 50%）。' +
                            (n === 4 ? '解锁新技能槽。' : n === 7 ? '解锁变身。' : n === 10 ? '解锁超越能力。' : ''),
                    meters: [['累计点数', r.points, 12000, '点'], ['对新人差距', r.gap, 100, '%']]
                })),
                quiz: [['最后一转新得点数', final.earned, 0, '先分别取两次累计点数的整数部分，再相减。'],
                    ['最后继承率（%）', final.kept, 0, '前十转和之后分开算，最后检查保底。']]
            };
        }
    };

    const diagnosis = {
        name: '成长诊断',
        title: '复盘两位玩家的 40 天，先验证哪个猜想？',
        guide: '先只调一项，比较普通与付费玩家的等级。再观察普通玩家经过 15、30、45 级时遇到什么。哪些指标还得回到游戏里测？',
        rules: '假设普通玩家从 10 级、付费玩家从 30 级开始。每级 100 经验，14 升 15 额外需 100，过渡任务抵扣这笔额外需求。每天基础 100 经验，付费按倍率获得，普通在当天开始时落后才有追赶加成，最多追平。多余经验带入下一级。',
        target: '教学目标为普通玩家第 4 天内到 15 级、30 级有新玩法、45 级有目标，第 40 天差距不超过 10 级。流失、留存和在线时长的变化须实测。',
        controls: [
            range('bridge', '过渡任务抵扣', 0, 100, 25, '经验'),
            range('unlock', '新玩法开放', 30, 40, 1, '级'),
            range('goals', '45 级新目标', 0, 3, 1, '个'),
            range('paid', '付费经验倍率', 1, 2, .05, '倍'),
            range('catchup', '落后追赶加成', 0, 100, 5, '%')
        ],
        defaults: {bridge:0, unlock:35, goals:0, paid:1.5, catchup:0},
        preset: {bridge:100, unlock:30, goals:2, paid:1.25, catchup:50},
        stepLabel: '过一天', playLabel: '体验 40 天',
        run(v) {
            const extra = 100 - v.bridge;
            const level = xp => xp < 500 + extra ? Math.min(14, 10 + Math.floor(xp / 100)) : 10 + Math.floor((xp - extra) / 100);
            const rows = [];
            let free = 0;
            const paidGain = Math.round(100 * v.paid);
            for (let day = 0; day <= 40; day++) {
                const paid = 2000 + extra + day * paidGain;
                if (day) free = Math.min(paid, free + 100 + (rows[day-1].gap > 0 ? v.catchup : 0));
                const current = level(free);
                rows.push({free:current, paid:level(paid), gap:level(paid) - current});
            }
            const at = n => rows.findIndex(r => r.free >= n);
            const final = rows[40];
            return {
                charts: [
                    {type:'line', title:'两人每天到了几级？', x:'天数', y:'等级',
                        series:[line('普通', rows, 'free'), line('付费', rows, 'paid')]},
                    {type:'bar', title:'普通玩家在哪一天到达？', unit:'天', max:40,
                        bars:[['15 级', at(15)], ['30 级', at(30)], ['新玩法', at(v.unlock)], ['45 级', at(45)]]}
                ],
                stats:[['40 天后等级差', final.gap + ' 级'], ['到 30 级后再等', (at(v.unlock) - at(30)) + ' 天']],
                checks:[[at(15) <= 4, '普通玩家第 ' + at(15) + ' 天过 15 级。核对 14–16 级任务完成率。'],
                    [v.unlock === 30 && v.goals > 0, '新玩法在 ' + v.unlock + ' 级开放，45 级新增 ' + v.goals + ' 个目标。对照参与率和活跃时长。'],
                    [final.gap <= 10, '第 40 天差 ' + final.gap + ' 级。按付费分组核对实际经验来源。']],
                frames:rows.map((r, i) => {
                    const events = [];
                    if (i === at(15)) events.push('我跨过 15 级，额外花了 ' + extra + ' 经验。');
                    if (i === at(30) && v.unlock > 30) events.push('我跨过 30 级，还要等到 ' + v.unlock + ' 级才有新玩法。');
                    if (i === at(v.unlock)) events.push('解锁新玩法。');
                    if (i === at(45)) events.push('我跨过 45 级，收到 ' + v.goals + ' 个新目标。');
                    return {focus:[i, null], text:i === 0 ? '我从 10 级出发，付费好友已到 30 级。我们每天各玩一次。'
                        : '第 ' + i + ' 天，我到 ' + r.free + ' 级，相差 ' + r.gap + ' 级。' + events.join(''),
                        meters:[['我', r.free, 110, '级'], ['付费好友', r.paid, 110, '级']]};
                }),
                quiz:[['到达 15 级的天数', at(15), 0, '从 10 级开始，算进 14 升 15 的额外需求和追赶加成。'],
                    ['第 40 天等级差', final.gap, 0, '逐日累加经验，按完整等级相减。追平后停用加成。']]
            };
        }
    };

    Object.assign(globalThis.GrowthModels ??= {}, {5:expansion, 6:routes, 7:rebirth, 8:diagnosis});
})();
