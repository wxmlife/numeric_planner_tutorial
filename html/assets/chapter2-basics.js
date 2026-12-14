(() => {
    'use strict';

    const range = (key, label, min, max, step, unit = '') => ({key, label, min, max, step, unit});
    const round = value => Number(value.toFixed(2));

    // 1 级即为初始状态。装备按含突破的总和计算，保留小数到最后。
    const upgrades = [[20, 50], [40, 100], [60, 200]];
    const attack = {
        name: '属性成长',
        title: '从 19 级升到 20 级，这一跳多了什么？',
        guide: '拖动观察等级，在每次突破前后各停一次。把装备加成调到零，再穿回来，比较两条线。',
        rules: '1 级有 100 攻击。20、40、60 级分别再加 50、100、200。先合计基础、升级和已解锁的突破，再算装备加成。回放从 1 级开始。',
        target: '观察等级和回放同步。试算按当前参数算到 60 级。核对原题时，设每级成长 20 点、装备加成 30%。',
        controls: [
            range('level', '观察等级', 1, 60, 1, '级'),
            range('growth', '每级成长', 10, 40, 1, '点'),
            range('gear', '装备加成', 0, 50, 5, '%')
        ],
        defaults: {level: 1, growth: 20, gear: 30},
        preset: {level: 60, growth: 20, gear: 30},
        stepLabel: '升一级', playLabel: '升到 60 级', playbackKey: 'level',
        run(v) {
            const levels = Array.from({length: 60}, (_, i) => {
                const level = i + 1;
                const unlocked = upgrades.filter(([at]) => level >= at);
                const bonus = unlocked.reduce((sum, [, amount]) => sum + amount, 0);
                const growth = i * v.growth;
                const base = 100 + growth + bonus;
                const gear = base * v.gear / 100;
                return {level, count: unlocked.length, growth, bonus, base, gear, total: round(base + gear)};
            });
            const now = levels[v.level - 1], final = levels.at(-1);
            return {
                charts: [
                    {type: 'line', title: '穿装备前后，攻击如何变化？', x: '等级', y: '攻击力', focus: v.level,
                        series: [
                            {name: '装备前', points: levels.map(row => [row.level, row.base])},
                            {name: '装备后', points: levels.map(row => [row.level, row.total])}
                        ]},
                    {type: 'bar', title: v.level + ' 级的攻击来自哪里？', unit: '点',
                        bars: [['基础', 100], ['升级', now.growth], ['突破', now.bonus], ['装备', now.gear]]}
                ],
                stats: [['装备前攻击', now.base + ' 点'], ['装备后攻击', now.total + ' 点']],
                checks: [
                    [v.growth === 20 && v.gear === 30, '按原题计算时，每级成长为 20 点，装备加成为 30%。'],
                    [v.level === 60, '把观察等级移到 60，检查三次突破是否都已计入。']
                ],
                quiz: [
                    ['60 级成长量', final.growth, 0, '从 1 级起步，算一算到 60 级经历了多少次升级。'],
                    ['60 级装备前', final.base, 0, '把基础攻击、等级成长和三次突破的加值相加。'],
                    ['60 级装备后', final.total, 2, '把装备前的总攻击乘以 1 加装备加成率。']
                ],
                frames: levels.map((row, i) => {
                    const added = i ? row.bonus - levels[i-1].bonus : 0;
                    const text = i === 0 ? '角色从 1 级开始。先穿好装备，再升一级，留意攻击的变化。' :
                        `升至 ${row.level} 级，成长 +${v.growth} 点` + (added ? `，第 ${row.count} 次突破再加 ${added} 点` : '') +
                        `。穿装备后攻击 ${row.total}，比上级增加 ${round(row.total-levels[i-1].total)} 点。`;
                    return {text, meters: [['当前等级', row.level, 60, '级'], ['完成突破', row.count, 3, '次']]};
                })
            };
        }
    };

    // 两个百分比均按小数乘权重。训练场锁定暴击次数，隔离评分口径的影响。
    const characters = [
        {name: '初期', atk: 200, def: 100, hp: 2000, crit: 0.1, mult: 1.5},
        {name: '中期', atk: 2000, def: 1500, hp: 20000, crit: 0.3, mult: 1.5},
        {name: '后期', atk: 25000, def: 20000, hp: 300000, crit: 0.5, mult: 2}
    ];
    const power = {
        name: '战力权重',
        title: '改一项权重，谁的评分变得最多？',
        guide: '先让三个角色的评分都落在题目范围内，再看中期角色的五项贡献。改动权重后重放训练，比较评分与实际伤害。',
        rules: '战力等于各属性乘其权重后相加。暴击率和暴击总倍率按小数代入。训练目标无防御，三人各打 10 次，依次固定为 1、3、5 次暴击，普通一击等于攻击力。',
        target: '用上表三个样本验算。五项权重都要为正，每位角色的战力都在 1000 到 100000 之间。',
        table: {
            headers: ['阶段', '攻击', '防御', '生命', '暴击率', '暴击总倍率'],
            rows: characters.map(c => [c.name, c.atk, c.def, c.hp, c.crit * 100 + '%', c.mult * 100 + '%'])
        },
        controls: [
            range('atk', '攻击权重', 0, 2, 0.1),
            range('def', '防御权重', 0, 2, 0.1),
            range('hp', '生命权重', 0, 0.3, 0.01),
            range('crit', '暴击率权重', 0, 4000, 100),
            range('mult', '暴击总倍率权重', 0, 2000, 100)
        ],
        defaults: {atk: 1.2, def: 1, hp: 0.22, crit: 1000, mult: 600},
        preset: {atk: 1, def: 0.8, hp: 0.1, crit: 2000, mult: 1000},
        stepLabel: '下一位试打', playLabel: '三人都试打',
        run(v) {
            const names = ['攻击', '防御', '生命', '暴击率', '暴击总倍率'];
            const weights = ['atk','def','hp','crit','mult'];
            const samples = characters.map(c => {
                const parts = weights.map(key => round(c[key] * v[key]));
                const cp = round(parts.reduce((x, y) => x + y, 0));
                const crits = 10 * c.crit;
                const damage = c.atk * (10 - crits + crits * c.mult);
                return {name: c.name, cp, parts, crits, damage};
            });
            const scores = samples.map(c => c.cp);
            const meters = (score, damage) => [['面板战力', score, 200000, '点'],
                ['十击伤害', damage, 400000, '点']];
            return {
                charts: [
                    {type: 'bar', title: '三位角色的面板战力', unit: '点', bars: samples.map(c => [c.name, c.cp])},
                    {type: 'bar', title: '中期角色的战力由哪些属性贡献？', unit: '点',
                        bars: names.map((name, i) => [name, samples[1].parts[i]])}
                ],
                stats: [['最低战力', Math.min(...scores) + ' 点'], ['最高战力', Math.max(...scores) + ' 点']],
                checks: [
                    [weights.every(key => v[key] > 0), '五种属性都要计入战力。'],
                    [Math.min(...scores) >= 1000, '最低评分要达到 1000。'],
                    [Math.max(...scores) <= 100000, '最高评分不能超过 100000。']
                ],
                quiz: samples.map(c => [c.name + '战力', c.cp, 0, '逐项乘以权重再相加。注意两项百分比都要先除以 100。']),
                frames: [
                    {text: '三位角色来到训练场。记下每人的十击伤害，再改一个权重试试看。', meters: meters(0, 0)},
                    ...samples.map((c, i) => ({focus:[i, null], text: `${c.name}角色的面板战力为 ${c.cp}。十击中 ${c.crits} 击暴击，合计造成 ${c.damage} 点伤害。`,
                        meters: meters(c.cp, c.damage)}))
                ]
            };
        }
    };

    // 每天先领再扣。用累计需求推算三种材料各自的到货日，再逐日模拟以呈现结余。
    const costs = [
        ['first', 10, 1], [60, 'second', 3], [70, 'third', 5], [90, 18, 'fourth'], [120, 22, 'fifth']
    ];
    const materials = {
        name: '突破材料',
        title: '下一次突破，还要等哪一种材料？',
        guide: '表中加粗的数字会跟着滑块变。按列累加需求，找出每次最晚凑齐的材料。试着只改一个数，观察后续等待时间。',
        rules: '从空背包开始。每天领普通 10 个、稀有 2 个，偶数日另领史诗 1 个。当天够用就突破并扣料，余料留在背包里。横条越长，这次突破等得越久。',
        target: '本次练习把前期定为前三次，每次等 6 至 8 天，三次共 21 天。第四、五次的等待时间要比前一次更长。',
        table: {headers: ['突破次数', '普通', '稀有', '史诗'],
            rows: costs.map((row, i) => [i + 1, ...row.map(n => typeof n === 'string' ? {key:n} : n)])},
        controls: [
            range('first', '第 1 次普通', 30, 100, 10, '个'),
            range('second', '第 2 次稀有', 10, 30, 2, '个'),
            range('third', '第 3 次稀有', 12, 36, 2, '个'),
            range('fourth', '第 4 次史诗', 3, 15, 1, '个'),
            range('fifth', '第 5 次史诗', 5, 20, 1, '个')
        ],
        defaults: {first: 40, second: 12, third: 14, fourth: 5, fifth: 5},
        preset: {first: 60, second: 16, third: 16, fourth: 7, fifth: 8},
        stepLabel: '领取一天', playLabel: '领到第五次突破',
        run(v) {
            const needs = costs.map(row => row.map(n => typeof n === 'string' ? v[n] : n));
            const stock = [0,0,0], total = [0,0,0];
            const arrivals = needs.map(row => {
                row.forEach((amount, i) => total[i] += amount);
                return [Math.ceil(total[0] / 10), Math.ceil(total[1] / 2), total[2] * 2];
            });
            const days = arrivals.map(row => Math.max(...row));
            const waits = days.map((day, i) => day - (days[i-1] || 0));
            const meters = (stage, percent) => [['已突破', stage, 5, '次'], ['备料进度', percent, 100, '%']];
            let stage = 0;
            const frames = [{text: '背包是空的。领一天材料，看看三种库存怎样变化。', meters: meters(0, 0)}];
            for (let day = 1; day <= days.at(-1); day++) {
                stock[0] += 10;
                stock[1] += 2;
                if (day % 2 === 0) stock[2]++;
                let text = `第 ${day} 天，`;
                if (needs[stage].every((n, i) => n <= stock[i])) {
                    needs[stage].forEach((n, i) => stock[i] -= n);
                    stage++;
                    text += `完成第 ${stage} 次突破，等了 ${waits[stage - 1]} 天。`;
                }
                text += `背包剩普通 ${stock[0]}、稀有 ${stock[1]}、史诗 ${stock[2]}。`;
                const next = needs[stage];
                const percent = next ? Math.floor(100 * Math.min(...next.map((n, i) => stock[i] / n))) : 100;
                const milestone = days[stage - 1] === day ? stage : stage + 1;
                frames.push({text, focus:[milestone, milestone-1], meters: meters(stage, percent)});
            }
            return {
                charts: [
                    {type: 'line', title: '各材料的累计需求在哪天凑齐？', x: '突破次数', y: '到货日',
                        series: ['普通','稀有','史诗'].map((name, i) => ({
                            name, points: arrivals.map((row, j) => [j + 1, row[i]])
                        }))},
                    {type: 'bar', title: '每次突破分别等了多久？', unit: '天',
                        bars: waits.map((wait, i) => ['第 ' + (i + 1) + ' 次', wait])}
                ],
                stats: [['前三次平均等待', round(days[2] / 3) + ' 天'], ['全部完成', '第 ' + days[4] + ' 天']],
                checks: [
                    [waits.slice(0, 3).every(n => n >= 6 && n <= 8), '前三次，每次需等 6 至 8 天。'],
                    [days[2] === 21, '第三次应在第 21 天完成。'],
                    [waits[3] > waits[2] && waits[4] > waits[3], '末两次的等待时间需逐次增加。']
                ],
                quiz: [
                    ['第三次完成日', days[2], 0, '把前三行逐列累加，分别算够用的日期，取最晚的一天。'],
                    ['第五次完成日', days[4], 0, '按五次总消耗计算。史诗每两天领一个，余料不用丢弃。']
                ], frames
            };
        }
    };
    Object.assign(globalThis.GrowthModels ??= {}, {2: attack, 3: power, 4: materials});
})();
