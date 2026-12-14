(() => {
    'use strict';
    const models = globalThis.GrowthModels ??= {};
    models[1] = {
        name: '经验曲线',
        title: '每天玩两小时，第 30 天能到 50 级吗？',
        guide: '先估算第一天能升几级。固定前期参数，只调后期增量，看看哪些天的进度会变。',
        rules: '从 1 级开始。升到下一级的经验 = 起步值 + 每级增量 ×（当前等级 − 1）。从 30 级起，再加后期增量 ×（当前等级 − 29）。经验可以跨级、跨天结转。',
        target: '原题要求 30 天内满级。另试一个节奏目标，让玩家首日至少到 10 级，第 28 至 30 天满级。',
        controls: [
            {key:'base',label:'起步值',min:200,max:1600,step:50,unit:'经验'},
            {key:'slope',label:'每级增量',min:50,max:400,step:10,unit:'经验'},
            {key:'late',label:'后期增量',min:0,max:1200,step:20,unit:'经验'},
            {key:'rate',label:'每小时获得',min:3000,max:10000,step:100,unit:'经验'}
        ],
        defaults:{base:800,slope:260,late:600,rate:6300},
        preset:{base:600,slope:200,late:540,rate:6300},
        stepLabel:'再玩一天', playLabel:'玩到满级',
        run({base,slope,late,rate}) {
            const costs = [], thresholds = [0];
            for(let level=1;level<50;level++) {
                const cost=base+slope*(level-1)+late*Math.max(0,level-29);
                costs.push([level,cost]);
                thresholds.push(thresholds.at(-1)+cost);
            }
            const total=thresholds.at(-1), days=Math.ceil(total/(rate*2));
            const frames=[], progress=[];
            const horizon=Math.max(30,Math.ceil(days/10)*10);
            let level=1;
            for(let day=0;day<=days;day++) {
                const xp=Math.min(total,day*rate*2), start=level;
                while(level<50 && xp>=thresholds[level]) level++;
                const need=costs[level-1]?.[1], saved=xp-thresholds[level-1];
                const report = day===0 ? '从 1 级出发。今天能玩 2 小时，先猜猜能到几级。'
                    : level===50 ? `第 ${day} 天 · 从 ${start} 级升到 50 级，已满级。今天用了 ${Number(((total-(day-1)*rate*2)/rate).toFixed(2))} 小时。`
                    : `第 ${day} 天 · ${level===start?'仍在 '+level+' 级':'从 '+start+' 级升到 '+level+' 级'}。再拿 ${need-saved} 经验就能升到 ${level+1} 级。`;
                progress.push([day,level]);
                frames.push({text:report, focus:[level<50?level:49,day], meters:[['角色等级',level,50,'级'],['累计经验',xp,total,'']]});
            }
            const day1=progress[1][1], day30=progress[Math.min(30,days)][1];
            return {
                charts:[
                    {type:'line',title:'每升一级要多少经验？',x:'当前等级',y:'所需经验',series:[{name:'单级需求',points:costs}],focus:30},
                    {type:'line',title:'每天结束时，玩家升到了几级？',x:'游戏天数',y:'等级',maxX:horizon,series:[
                        {name:'玩家等级',points:progress},
                        {name:'满级线',points:[[0,50],[horizon,50]]}
                    ],focus:Math.min(days,30)}
                ],
                stats:[['第 1 天结束',day1+' 级'],['第 30 天结束',day30+' 级'],['达到 50 级',days+' 天']],
                checks:[[days<=30,`原题 · 满级要 ${days} 天，共 ${Number((total/rate).toFixed(2))} 小时。`],
                    [day1>=10 && days>=28 && days<=30,`加练 · 首日达到 ${day1} 级，第 ${days} 天满级。试着分别调整前期和后期。`]],
                quiz:[['升到 10 级累计经验',thresholds[9],0,'从 1 级到 10 级要升 9 次。把前 9 次需求相加。'],
                    ['满级所需天数',days,0,'把 49 次需求相加，除以每天获得的经验，不足一天也要登录一次。']],
                frames
            };
        }
    };
})();
