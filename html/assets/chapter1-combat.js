(() => {
'use strict';
// 每道题保留自己的参数和回放进度，章内跳转不切换或重置其他题。
const exercises = [...document.querySelectorAll('.combat-tuning-lab[data-mode]')];
const CONFIG = Object.fromEntries(exercises.map(node => [node.dataset.mode, JSON.parse(node.dataset.config)]));
const MODES = Object.keys(CONFIG);
const $ = id => document.getElementById(id);
const copy = value => JSON.parse(JSON.stringify(value));
const state = Object.fromEntries(MODES.map((mode, index) => [mode, {
    values: copy(CONFIG[mode].defaults), seed: 1823 + 197 * index, journey: null
}]));
let armorTimer = null;

function validate(mode, values) {
    if (!CONFIG[mode]) throw Error('unknown mode');
    for (const [key, label, low, high] of CONFIG[mode].controls) {
        if (!Number.isFinite(values[key]) || values[key] < low || values[key] > high) throw Error('invalid ' + key);
    }
    if (mode === 'damage' && ![0, 1].includes(values.model)) throw Error('invalid model');
    if (mode === 'damage' && values.defense !== undefined && ![0,500,1000,2000].includes(values.defense)) throw Error('invalid defense tier');
    if (mode === 'rotation' && (!Array.isArray(values.sequence) || values.sequence.length > 50 || values.sequence.some(x => !['G','S','F','W'].includes(x)))) throw Error('invalid sequence');
}

function rotationResult(sequence) {
    let time = 0, resource = 0, damage = 0;
    const ready = {G: 0, S: 0}, starts = {G: [], S: []}, events = [], errors = [];
    const rules = {G: [2,4,200], S: [1,5,500], F: [1,0,100], W: [1,0,0]};
    for (const [index, action] of sequence.entries()) {
        const [duration, cd, hit] = rules[action];
        let reason = null;
        if (time + duration > 10) reason = '动作结束超过10秒';
        else if (action in ready && time < ready[action]) reason = `${action}尚在冷却，需等到${ready[action]}秒`;
        else if (action === 'S' && resource < 3) reason = 'S需要3资源';
        else if (action === 'G' && resource + 3 > 5) reason = 'G结算后资源超过上限5';
        if (reason) { errors.push(`第${index + 1}个动作：${reason}`); break; }
        const before = resource;
        if (action === 'S') resource -= 3;
        const atStart = resource;
        if (action in ready) { ready[action] = time + cd; starts[action].push(time); }
        if (action === 'G') resource += 3;
        damage += hit;
        events.push({action, start: time, end: time + duration, resource_before: before,
            resource_start: atStart, resource_after: resource, damage: hit, cumulative: damage});
        time += duration;
    }
    const valid = errors.length === 0;
    let repeatable = valid && time === 10 && resource === 0;
    for (const [action, cd] of [['G',4],['S',5]]) {
        if (starts[action].length && starts[action][0] + 10 - starts[action].at(-1) < cd) repeatable = false;
    }
    return {duration: time, resource, damage, valid, repeatable, events, errors};
}

function timedEvents(cd, skillDamage, diagnosis = false, regen = 0) {
    const window = diagnosis ? 14 : 30;
    const interval = diagnosis ? Math.max(cd, 30 / regen) : cd;
    const grouped = new Map(Array.from({length: window}, (_, t) => [t, {normal: true, skill: false}]));
    for (let n = 0; n * interval < window - 1e-9; n++) {
        const time = Math.round(n * interval * 1e9) / 1e9;
        if (!grouped.has(time)) grouped.set(time, {normal: false, skill: false});
        grouped.get(time).skill = true;
    }
    grouped.set(window, {normal: false, skill: false});
    let resource = 30, previous = 0, cumulative = 0;
    const events = [];
    for (const time of [...grouped.keys()].sort((a,b) => a-b)) {
        const flags = grouped.get(time);
        const damage = (diagnosis ? 50 : 100) * Number(flags.normal) + skillDamage * Number(flags.skill);
        if (diagnosis) {
            resource = Math.min(60, resource + (time - previous) * regen);
            if (flags.skill) resource = Math.max(0, resource - 30);
        }
        cumulative += damage;
        events.push({time, damage, cumulative, normal: flags.normal, skill: flags.skill,
            resource: diagnosis ? resource : 0, hp: diagnosis ? Math.max(0, 840 - 60*time) : 0});
        previous = time;
    }
    return events;
}

function evaluate(mode, v) {
    if(mode==='armor')v={...CONFIG.armor.defaults,...v};
    validate(mode, v);
    let r, design, player;
    if (mode === 'damage') {
        const comparison = [0,500,1000,2000].map(defense => ({
            defense, protected: Math.max(1000-defense,1000*v.floor/100), multiplicative: 100000/(100+defense)
        }));
        const row = comparison.find(entry => entry.defense === (v.defense ?? 2000));
        const hit = v.model === 0 ? row.protected : row.multiplicative;
        r = {damage:hit, hits:Math.ceil(1000/hit-1e-10), comparison};
        design = row.defense === 2000 && hit >= 80 && hit <= 120; player = r.hits <= 12;
    } else if (mode === 'equipment') {
        const a = (1000+v.attack)*1.3, b = 1000*(1.3+v.crit/100);
        r = {expected_a: a, expected_b: b, probability3: 1-(1-(.3+v.crit/100))**3};
        design = b+1e-9 >= a && b <= 1800; player = r.probability3 >= .9;
    } else if (mode === 'cooldown') {
        const cd = 10*(1-v.cdr/100), events = timedEvents(cd,500);
        r = {cd, skill_dps: 500/cd, total_dps: 100+500/cd, finite_damage: events.at(-1).cumulative,
            skill_casts: events.filter(e => e.skill).length, events};
        design = r.skill_dps >= 70 && r.skill_dps <= 90; player = cd <= 7;
    } else if (mode === 'weights') {
        const atk = 1000+v.attack_points, crit = .3+(100-v.attack_points)*.001, expected = atk*(1+crit);
        r = {atk, crit, expected, gain: expected/1300-1, base_hit: atk};
        design = r.gain >= .095-1e-12; player = atk >= 1090;
    } else if (mode === 'armor') {
        const k=v.k,defense=v.defense,reduction=defense/(k+Math.abs(defense)),hit=1000*(1-reduction),returnHit=1000*k/(k+100);
        const hits=Math.ceil(3000/hit-1e-10),enemyHits=Math.ceil(3000/returnHit-1e-10),duration=Math.min(hits,enemyHits);
        const winner=hits===enemyHits?'draw':hits<enemyHits?'player':'opponent',events=[];
        let playerHP=3000,opponentHP=3000;
        for(let time=1;time<=duration;time++){
            const nextPlayer=time>=enemyHits?0:Math.max(0,3000-time*returnHit),nextOpponent=time>=hits?0:Math.max(0,3000-time*hit);
            events.push({time,player_hp:nextPlayer,opponent_hp:nextOpponent,damage_to_player:returnHit,damage_to_opponent:hit,
                hp_loss_to_player:playerHP-nextPlayer,hp_loss_to_opponent:opponentHP-nextOpponent,winner:time===duration?winner:null});
            playerHP=nextPlayer;opponentHP=nextOpponent;
        }
        r={reduction50:50/(50+k),reduction500:500/(500+k),defense,reduction,damage:hit,hits,ttk:hits,
            return_damage:returnHit,enemy_hits:enemyHits,enemy_ttk:enemyHits,baseline_damage:returnHit,baseline_ttk:enemyHits,
            winner,duration,events,comparison:[100,300,500].map(a=>({defense:a,damage:1000*k/(k+a),ttk:Math.ceil(3000/(1000*k/(k+a))-1e-10)}))};
        design=k>=125&&k<=200;player=true;
    } else if (mode === 'prd') {
        const hazards = Array.from({length: 8}, (_, i) => i < 7 ? Math.min((i+1)*v.c/100,1) : 1);
        let survival = 1;
        const pmf = [], cdf = [];
        for (const chance of hazards) { pmf.push(survival*chance); survival *= 1-chance; cdf.push(1-survival); }
        const mean = pmf.reduce((sum,p,n) => sum+(n+1)*p,0);
        const actualCap=hazards.findIndex(chance=>chance===1)+1;
        r = {mean, rate: 1/mean, worst_time: actualCap/v.rate, max_failures: actualCap-1, actual_cap: actualCap, pmf, cdf, hazards};
        design = r.rate >= .299 && r.rate <= .301; player = r.worst_time <= 5;
    } else if (mode === 'rotation') {
        r = rotationResult(v.sequence);
        design = r.duration === 10 && r.damage >= 1800; player = r.repeatable;
    } else {
        const cd = 10*(1-v.cdr/100), regen = 2.1*(1+v.regen/100), skill = 500*(1+v.skill/100);
        const interval = Math.max(cd,30/regen), events = timedEvents(cd,skill,true,regen);
        r = {cd, regen, skill_damage: skill, interval, frequency: 1/interval, dps: 50+skill/interval,
            events, finite_damage: events.at(-1).cumulative, skill_casts: events.filter(e => e.skill).length};
        design = r.dps >= 95 && r.dps <= 105; player = interval <= 12;
    }
    return Object.assign(r, {design_guard: design, player_guard: player, passed: design && player});
}

function plotData(mode, v, r) {
    if (mode === 'damage') return {x:'敌人防御 DEF',y:'每击伤害',series:[
        {label:'最低伤害减法',points:Array.from({length:201},(_,i)=>[i*10,Math.max(1000-i*10,1000*v.floor/100)])},
        {label:'乘法防御',points:Array.from({length:201},(_,i)=>[i*10,100000/(100+i*10)])}]};
    if (mode === 'equipment') return {x:'命中次数',y:'理论累计伤害',series:[
        {label:'装备A理论期望',points:Array.from({length:11},(_,n)=>[n,n*r.expected_a])},
        {label:'装备B理论期望',points:Array.from({length:11},(_,n)=>[n,n*r.expected_b])}]};
    if (mode === 'cooldown') return {x:'时间 / 秒',y:'累计伤害',series:[
        {label:'实际累计（含首发）',points:eventPoints(r.events)},
        {label:'持续DPS×时间',points:[[0,0],[30,30*r.total_dps]]}]};
    if (mode === 'weights') return {x:'分给攻击的预算',y:'单击期望伤害',series:[
        {label:'分配后的期望',points:Array.from({length:11},(_,n)=>{const x=n*10;return[x,(1000+x)*(1.4-x*.001)];})},
        {label:'原值1300',points:[[0,1300],[100,1300]]}]};
    if (mode === 'armor') {
        const points=[];let previous=null;
        for(let a=-100;a<=500;a++){
            const time=Math.ceil(3000/(1000*(1-a/(v.k+Math.abs(a))))-1e-10);
            if(previous!==null)points.push([a,previous]);points.push([a,time]);previous=time;
        }
        return {x:'对方护甲 A',y:'理论击败时间 / 秒',series:[{label:'我能持续攻击时，需要的时间',points}]};
    }
    if (mode === 'prd') return {x:'本轮尝试次数',y:'累计首次触发 / %',series:[
        {label:'当前PRD＋第8次保底',points:[[0,0],...r.cdf.map((x,n)=>[n+1,x*100])]},
        {label:'独立30%（无保底）',points:Array.from({length:9},(_,n)=>[n,(1-.7**n)*100])}]};
    if (mode === 'rotation') {
        const points=[[0,0]]; let previous=0;
        for(const e of r.events){points.push([e.start,previous],[e.start,e.resource_start],[e.end,e.resource_start],[e.end,e.resource_after]);previous=e.resource_after;}
        points.push([10,previous]);
        return {x:'时间 / 秒',y:'资源 / 点',series:[{label:'已编排的资源变化',points},{label:'资源上限5',points:[[0,5],[10,5]]}]};
    }
    return {x:'时间 / 秒（14秒死亡）',y:'实际累计伤害',series:[
        {label:'当前方案的战斗累计',points:eventPoints(r.events)},
        {label:'原值的战斗累计',points:eventPoints(evaluate('diagnosis',CONFIG.diagnosis.defaults).events)}]};
}

function eventPoints(events) {
    const points = [[0,0]]; let previous = 0;
    for (const event of events) { points.push([event.time,previous],[event.time,event.cumulative]); previous=event.cumulative; }
    return points;
}

function svgNode(tag, attrs={}, text) {
    const element=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for(const [key,value] of Object.entries(attrs)) element.setAttribute(key,value);
    if(text!==undefined) element.textContent=text;
    return element;
}

function drawChart(mode, values, result, override=null) {
    const data=override||plotData(mode,values,result), svg=$(mode+'-chart');
    const width=Math.max(200,Math.round(svg.getBoundingClientRect().width));
    const points=data.series.flatMap(s=>s.points), xmin=Math.min(...points.map(p=>p[0])), xmax=Math.max(...points.map(p=>p[0]));
    const ymin=Math.min(0,...points.map(p=>p[1])), ymax=Math.max(1,...points.map(p=>p[1]));
    const left=45,right=width-15,top=34,bottom=150;
    const x=v=>left+(right-left)*(v-xmin)/Math.max(1,xmax-xmin), y=v=>bottom-(bottom-top)*(v-ymin)/(ymax-ymin);
    svg.setAttribute('viewBox',`0 0 ${width} 198`);
    svg.setAttribute('aria-label',`${data.y}随${data.x}变化；${data.series.map(s=>s.label).join('、')}`);
    svg.replaceChildren(svgNode('text',{x:3,y:19,style:'font-size:12px'},data.y));
    const number=v=>Math.abs(v)>=10000?(v/10000).toFixed(1)+'万':Number(v.toFixed(1)).toString();
    for(const v of [ymin,(ymin+ymax)/2,ymax]) {
        svg.append(svgNode('line',{class:'grid',x1:left,y1:y(v),x2:right,y2:y(v)}));
        svg.append(svgNode('text',{x:left-5,y:y(v)+4,'text-anchor':'end',style:'font-size:12px'},number(v)));
    }
    svg.append(svgNode('line',{class:'axis',x1:left,y1:top,x2:left,y2:bottom}),svgNode('line',{class:'axis',x1:left,y1:bottom,x2:right,y2:bottom}));
    const ticks = mode==='damage' ? result.comparison.map(row=>row.defense) :
        mode==='armor-reduction' ? [-100,0,50,500] : [xmin,(xmin+xmax)/2,xmax];
    for(const v of ticks) svg.append(svgNode('text',{x:x(v),y:170,'text-anchor':v===xmin?'start':v===xmax?'end':'middle',style:'font-size:12px'},number(v)));
    data.series.forEach((s,i)=>svg.append(svgNode('polyline',{class:`series series-${i}`,fill:'none',points:s.points.map(p=>`${x(p[0]).toFixed(2)},${y(p[1]).toFixed(2)}`).join(' ')})));
    if (mode === 'damage') {
        for (const row of result.comparison) {
            const cx = x(row.defense);
            const group = svgNode('g', {'data-mark':row.defense, 'aria-hidden':'true'});
            group.append(svgNode('line', {x1:cx,x2:cx,y1:top,y2:bottom,stroke:'var(--muted)','stroke-dasharray':'3 4'}));
            [row.protected,row.multiplicative].forEach((value,i) => group.append(svgNode('circle',
                {cx,cy:y(value),r:i ? 3 : 5,fill:'var(--paper)',stroke:i?'var(--orange)':'var(--blue)','stroke-width':2})));
            svg.append(group);
        }
        probeDamage();
    }
    if (mode === 'weights') {
        svg.append(svgNode('circle',{cx:x(values.attack_points),cy:y(result.expected),r:4,fill:'var(--paper)',stroke:'var(--blue)','stroke-width':2}));
    }
    if(mode==='armor'){
        const marker=svgNode('circle',{cx:x(values.defense),cy:y(result.ttk),r:5,fill:'white',stroke:'var(--blue)','stroke-width':3});
        marker.append(svgNode('title',{},`当前对方护甲${values.defense}：理论需要${result.ttk}秒`));svg.append(marker);
    }
    svg.append(svgNode('text',{x:right,y:192,'text-anchor':'end',style:'font-size:12px'},data.x));
    const legend=$(mode+'-legend'); legend.replaceChildren();
    data.series.forEach((s,i)=>{const span=document.createElement('span');span.className='legend-'+i;span.textContent=(i?'┄┄ ':'━━ ')+s.label;legend.append(span);});
}

// 读图只预览，不改变试打对象。只有点击、轻点或按下回车才换档。
function probeDamage(tier) {
    const v = state.damage.values;
    const defense = tier ?? v.defense;
    const row = evaluate('damage', v).comparison.find(entry => entry.defense === defense);
    for (const mark of $('damage-chart').querySelectorAll('[data-mark]')) {
        mark.style.display = Number(mark.dataset.mark) === defense ? '' : 'none';
    }
    $('damage-probe').textContent = tier !== undefined || $('damage').classList.contains('show-readings')
        ? `防御 ${defense} · 减法 ${row.protected.toFixed(2)} 点，乘法 ${row.multiplicative.toFixed(2)} 点`
        : '悬浮、按 Tab 或轻点柱组读数。';
}

function showReadings(mode, visible) {
    $(mode).classList.toggle('show-readings', visible);
    const button = $(mode).querySelector('button[data-read]');
    button.setAttribute('aria-pressed', String(visible));
    button.textContent = visible ? '隐藏读数' : '显示读数';
    if (!visible) $(mode+'-checks').hidden = true;
    if (mode==='damage') probeDamage();
}

function rng(seed) {
    let value=seed>>>0;
    return ()=>{value=(Math.imul(1664525,value)+1013904223)>>>0;return value/4294967296;};
}

function newJourney(mode, values, seed) {
    return {index:0,time:0,hits:0,total:0,totalA:0,totalB:0,cycle:0,success:false,cycles:0,
        player_hp:3000,opponent_hp:3000,
        hp:mode==='damage'?1000:mode==='armor'?3000:mode==='diagnosis'?840:0,resource:mode==='diagnosis'?30:0,
        records:[],random:rng(seed),done:false,lastSkill:null,events:evaluate(mode,values).events||[]};
}

function diagnosisWaiting(values, journey) {
    if(journey.hp<=0 && journey.time>=14) return {dead:true,condition:'战士已死亡，不再等待施放'};
    const cooldown=10*(1-values.cdr/100),regen=2.1*(1+values.regen/100);
    const cdRemaining=journey.lastSkill===null?0:Math.max(0,cooldown-(journey.time-journey.lastSkill));
    const resourceDeficit=Math.max(0,30-journey.resource);
    const resourceWait=resourceDeficit/regen;
    const cooling=cdRemaining>1e-8,lacking=resourceDeficit>1e-8;
    const condition=cooling&&lacking?'冷却未完且资源不足':cooling?'冷却未完':lacking?'资源不足':'条件满足，可以施放';
    return {dead:false,cdRemaining,resourceDeficit,resourceWait,condition};
}

function waitingText(values, journey) {
    const waiting=diagnosisWaiting(values,journey);
    if(waiting.dead)return waiting.condition;
    return `当前${waiting.condition}；CD剩余${waiting.cdRemaining.toFixed(2)}秒；资源缺${waiting.resourceDeficit.toFixed(2)}，回复还需${waiting.resourceWait.toFixed(2)}秒`;
}

function advance(mode, values, journey) {
    if(journey.done) return;
    const j=journey,v=values,r=evaluate(mode,v);
    let record;
    if(mode==='armor') {
        const event=j.events[j.index++];if(!event){j.done=true;return;}
        j.time=event.time;j.hits=j.index;j.total+=event.damage_to_opponent;
        j.player_hp=event.player_hp;j.opponent_hp=event.opponent_hp;j.hp=event.opponent_hp;j.lastEvent=event;
        record=`第${j.time}秒 · 双方同时攻击：我造成${event.damage_to_opponent.toFixed(2)}伤害，对方造成${event.damage_to_player.toFixed(2)}伤害；我剩${j.player_hp.toFixed(2)}生命，对方剩${j.opponent_hp.toFixed(2)}生命`;
        j.done=!!event.winner;
        if(j.done)record+='。'+armorOutcome(r);
    } else if(mode==='damage') {
        j.hits++;j.time=j.hits;j.total+=r.damage;
        j.hp=Math.max(0,(mode==='damage'?1000:3000)-j.total);
        record=`${j.time}秒 · 第${j.hits}击 ${r.damage.toFixed(2)}伤害，目标剩余${j.hp.toFixed(2)}生命`;
        if(j.hp<1e-8){j.hp=0;j.done=true;}
    } else if(mode==='equipment') {
        const u=j.random(),critA=u<.3,critB=u<.3+v.crit/100;
        const a=(1000+v.attack)*(critA?2:1),b=1000*(critB?2:1);
        j.hits++;j.time=j.hits;j.totalA+=a;j.totalB+=b;
        record=`第${j.hits}击 · A ${critA?'暴击':'普通'}${a}，B ${critB?'暴击':'普通'}${b}；累计A ${j.totalA} / B ${j.totalB}`;
        j.done=j.hits>=10;
    } else if(mode==='weights') {
        const crit=j.random()<r.crit,hit=r.atk*(crit?2:1);
        j.hits++;j.time=j.hits;j.total+=hit;
        record=`第${j.hits}击 · ${crit?'暴击':'普通'} ${hit}，累计${j.total}伤害`;
        j.done=j.hits>=10;
    } else if(mode==='prd') {
        if(j.success){j.cycle=0;j.success=false;}
        j.cycle++;j.hits++;j.time=j.hits/v.rate;
        const chance=j.cycle>=8?1:Math.min(j.cycle*v.c/100,1);
        j.success=j.random()<chance;
        if(j.success)j.cycles++;
        record=`${j.time.toFixed(2)}秒 · 本轮第${j.cycle}次（累计第${j.hits}次），概率${(chance*100).toFixed(2)}% → ${j.success?'触发！下一轮重置为C':'未触发'}`;
    } else if(mode==='rotation') {
        if(j.index>=j.events.length){j.done=true;return;}
        const e=j.events[j.index++];j.time=e.end;j.resource=e.resource_after;j.total=e.cumulative;
        record=`${e.start}–${e.end}秒 · ${e.action}：开始资源${e.resource_before}→${e.resource_start}，结束${e.resource_after}；造成${e.damage}%，累计${e.cumulative}%`;
        j.done=j.index>=j.events.length;
    } else {
        if(j.index>=j.events.length){j.done=true;return;}
        const e=j.events[j.index++];j.time=e.time;j.total=e.cumulative;j.resource=e.resource;j.hp=e.hp;
        if(mode==='diagnosis'&&e.skill)j.lastSkill=e.time;
        const action=e.normal&&e.skill?'普攻＋技能':e.normal?'普攻':e.skill?'技能':'窗口结束';
        record=`${e.time.toFixed(2)}秒 · ${action}：${e.damage.toFixed(2)}伤害，累计${e.cumulative.toFixed(2)}`;
        if(mode==='diagnosis') record+=`；生命${e.hp.toFixed(0)}，资源${e.resource.toFixed(2)}；${waitingText(v,j)}`;
        j.done=j.index>=j.events.length;
    }
    if(record) j.records.push(record);
}

function meter(label, value, maximum, unit='') {
    const outer=document.createElement('div');outer.className='meter';
    const labelRow=document.createElement('div');labelRow.className='meter-label';
    const name=document.createElement('span');name.textContent=label;
    const output=document.createElement('strong');output.textContent=`${Number(value.toFixed(2))}${unit} / ${Number(maximum.toFixed(2))}${unit}`;
    labelRow.append(name,output);
    const track=document.createElement('div');track.className='meter-track';track.setAttribute('role','progressbar');
    track.setAttribute('aria-label',label);track.setAttribute('aria-valuemin',0);track.setAttribute('aria-valuemax',maximum);track.setAttribute('aria-valuenow',Math.min(maximum,Math.max(0,value)));
    const fill=document.createElement('div');fill.className='meter-fill';fill.style.width=Math.min(100,Math.max(0,value/maximum*100))+'%';track.append(fill);
    outer.append(labelRow,track);return outer;
}

function updateJourney(mode) {
    if(mode==='armor'){updateArmorJourney();return;}
    const s=state[mode],j=s.journey,v=s.values,r=evaluate(mode,v),bars=[];
    let text,note;
    if(mode==='damage') {
        text=`已命中${j.hits}次，经过${j.time}秒，累计伤害${j.total.toFixed(2)}。${j.done?'目标已被击败。':'目标还活着。'}`;
        bars.push(meter('目标剩余生命',j.hp,mode==='damage'?1000:3000),meter('命中次数',j.hits,r.hits,'次'));
        note='';
    } else if(mode==='equipment') {
        text=`已完成${j.hits}/10击。实际累计A ${j.totalA}，B ${j.totalB}。${j.done?'十击对照结束。':'下一击共享同一随机数。'}`;
        bars.push(meter('装备A累计伤害',j.totalA,28000),meter('装备B累计伤害',j.totalB,28000));
        note=`样本种子${s.seed}；理论十击期望A ${r.expected_a*10} / B ${r.expected_b*10}。换样本可能改变单场高低，不改变验收。`;
    } else if(mode==='weights') {
        text=`已完成${j.hits}/10击，累计实际伤害${j.total}。${j.done?'十击结束。':'普通与暴击会逐次显示。'}`;
        bars.push(meter('实际累计伤害',j.total,22000),meter('已完成攻击',j.hits,10,'击'));
        note=`样本种子${s.seed}；本配置非暴击${r.atk}，暴击${2*r.atk}，十击理论期望${(r.expected*10).toFixed(0)}。`;
    } else if(mode==='prd') {
        const next=j.success?v.c/100:Math.min((j.cycle+1)*v.c/100,1);
        const effectiveNext=j.success?next:j.cycle>=7?1:next;
        text=`经过${j.time.toFixed(2)}秒，共尝试${j.hits}次，触发${j.cycles}次。${j.success?'本轮成功；下一次概率重置为C。':'本轮尚未触发。'}下一次${(effectiveNext*100).toFixed(2)}%。`;
        bars.push(meter('本轮已尝试',j.cycle,r.actual_cap,'次'),meter('下一次触发概率',effectiveNext*100,100,'%'));
        note=`样本种子${s.seed}。配置第8次强制成功；当前概率实际最晚第${r.actual_cap}次。成功后可按“开始下一轮”继续，历史记录保留。`;
    } else if(mode==='rotation') {
        text=`回放到${j.time}秒，已执行${j.index}/${j.events.length}个动作，累计${j.total}%伤害。${j.done?'已排动作回放结束。':''}`;
        bars.push(meter('战斗时间',j.time,10,'秒'),meter('当前资源',j.resource,5,'点'));
        note='蓝线是整个方案的资源时间轴；下方逐步回放显示当前动作结算。编辑方案会重新开始回放。';
    } else if(mode==='cooldown') {
        text=`回放到${j.time.toFixed(2)}秒，实际累计伤害${j.total.toFixed(2)}。${j.done?'30秒窗口结束。':'首发技能在0秒可用。'}`;
        bars.push(meter('战斗时间',j.time,30,'秒'),meter('实际累计伤害',j.total,r.finite_damage));
        note=`完整30秒窗口共${r.skill_casts}次技能、${r.finite_damage}伤害；总持续DPS ${r.total_dps.toFixed(2)}，并非窗口伤害÷30。`;
    } else {
        text=`回放到${j.time.toFixed(2)}秒，累计${j.total.toFixed(2)}伤害。${waitingText(v,j)}。`;
        bars.push(meter('战士剩余生命',j.hp,840),meter('当前资源',j.resource,60,'点'));
        note=`初始30资源可首发技能；完整14秒窗口共${r.skill_casts}次技能、${r.finite_damage.toFixed(2)}伤害。持续DPS与14秒爆发分开；无法据此预测胜率。`;
    }
    $(mode+'-journey').textContent=text;$(mode+'-meters').replaceChildren(...bars);$(mode+'-sample-note').textContent=note;
    const list=$(mode+'-history');list.replaceChildren(...(j.records.length?j.records:['尚无记录']).map(record=>{const li=document.createElement('li');li.textContent=record;return li;}));
    const step=document.querySelector(`[data-step="${mode}"]`);step.disabled=j.done||(mode==='rotation'&&!j.events.length);
    if(mode==='prd')step.textContent=j.success?'开始下一轮':'前进一步';
}

function setGuard(mode, kind, pass, detail) {
    const element=$(mode+'-'+kind+'-guard');element.className='guard '+(pass?'pass':'fail');
    element.textContent=(pass?'通过 · ':'未通过 · ')+detail;
}

function armorOutcome(r){
    if(r.winner==='draw')return `第${r.duration}秒双方同时倒下，平局。`;
    if(r.winner==='player')return `第${r.duration}秒我击败对方，剩余${r.events.at(-1).player_hp.toFixed(2)}生命。`;
    return `第${r.duration}秒我先倒下，对方还剩${r.events.at(-1).opponent_hp.toFixed(2)}生命；这场没能击败对方。`;
}

function stopArmor(){
    if(armorTimer!==null)clearInterval(armorTimer);
    armorTimer=null;
    $('armor-animate').textContent='播放对决';
    $('armor-animate').setAttribute('aria-pressed','false');
}

function drawArmorMath(){
    const v=state.armor.values;
    drawChart('armor-reduction',v,null,{x:'护甲 A',y:'减伤 / %（负数为易伤）',series:[
        {label:'当前 K 的减伤率',points:Array.from({length:61},(_,i)=>{const a=i*10-100;return[a,100*a/(v.k+Math.abs(a))];})},
        {label:'50–500护甲下限20%',points:[[50,20],[500,20]]},
        {label:'50–500护甲上限80%',points:[[50,80],[500,80]]}]});
}

function renderArmor(v,r){
    $('armor-primary').textContent=r.ttk+' 秒';$('armor-secondary').textContent=r.enemy_ttk+' 秒';
    $('armor-opponent-defense').textContent=v.defense;
    const delta=r.ttk-r.baseline_ttk;
    $('armor-comparison').textContent=`同一个K=${v.k}：对方护甲100时，我需要${r.baseline_ttk}秒；当前护甲${v.defense}，需要${r.ttk}秒。`+(delta?`${delta>0?'多':'少'}打${Math.abs(delta)}秒。`:'击败时间不变。');
    $('armor-damage-explanation').textContent=`K=${v.k}、对方护甲${v.defense} → ${r.reduction<0?'易伤':'减伤'}${Math.abs(r.reduction*100).toFixed(2)}% → 我的每击伤害${r.damage.toFixed(2)} → 3000÷${r.damage.toFixed(2)}向上取整为${r.hits}次，即${r.ttk}秒。计算使用未取整伤害。`;
    const checks=`护甲50时减伤${(r.reduction50*100).toFixed(2)}%（要求≥20%）；护甲500时减伤${(r.reduction500*100).toFixed(2)}%（要求≤80%）`;
    setGuard('armor','design',r.design_guard,checks);
    $('armor-endpoints').textContent=`护甲 −100 时减伤 ${(-10000/(100+v.k)).toFixed(2)}%，护甲为零时减伤 0%。`+checks;
    $('armor-status').textContent=(r.passed?'原题条件通过':'原题条件未通过')+`。当前 K = ${v.k}。对决胜负不影响曲线判断。`;
    for(const button of document.querySelectorAll('[data-defense]'))button.setAttribute('aria-pressed',Number(button.dataset.defense)===v.defense?'true':'false');
    drawChart('armor',v,r);drawArmorMath();updateArmorJourney();
}

function updateArmorJourney(){
    const s=state.armor,j=s.journey,r=evaluate('armor',s.values);
    $('armor-player-health').replaceChildren(meter('剩余生命',j.player_hp,3000));
    $('armor-opponent-health').replaceChildren(meter('剩余生命',j.opponent_hp,3000));
    $('armor-player-hit').textContent=j.lastEvent?`本次受伤 −${j.lastEvent.damage_to_player.toFixed(2)}`:'等待交锋';
    $('armor-opponent-hit').textContent=j.lastEvent?`本次受伤 −${j.lastEvent.damage_to_opponent.toFixed(2)}`:'等待交锋';
    $('armor-player').classList.toggle('is-dead',j.player_hp===0);$('armor-opponent').classList.toggle('is-dead',j.opponent_hp===0);
    $('armor-journey').textContent=j.done?armorOutcome(r):`第${j.time}秒 · `+(j.time?'双方各攻击一次，下一秒继续交锋。':'双方准备就绪。点击播放，观察谁的血条先清空。');
    $('armor-sample-note').textContent=j.done&&r.winner==='opponent'?`理论需要${r.ttk}秒，但我在第${j.time}秒已倒下，回放停止，不会继续造成伤害。`:'每秒双方同时扣血；有人倒下即结束，同秒倒下算平局。显示伤害可包含超过剩余生命的部分。';
    const list=$('armor-history');list.replaceChildren(...(j.records.length?j.records:['尚无记录']).map(record=>{const li=document.createElement('li');li.textContent=record;return li;}));
    document.querySelector('[data-step="armor"]').disabled=j.done;
    if(j.done)stopArmor();
}

function render(mode, reset=true) {
    const s=state[mode],v=s.values,r=evaluate(mode,v);
    for(const [key,label,low,high,step,unit] of CONFIG[mode].controls){
        $(mode+'-'+key).value=v[key];$(mode+'-'+key+'-value').textContent=key==='model'?(v[key]===0?'最低伤害减法':'乘法防御'):v[key]+' '+unit;
    }
    if(reset){if(mode==='armor')stopArmor();s.journey=newJourney(mode,v,s.seed);}
    if(mode==='armor'){renderArmor(v,r);return r;}
    let first,second,design,player;
    if(mode==='damage') {
        first=r.damage.toFixed(2);second=r.hits+' 次';
        design=v.defense===2000?`每击${r.damage.toFixed(2)}，目标80–120`:'加练要求防御 2000，请先选择最后一组柱子。';
        player=`需要${r.hits}次命中，要求≤12次`;
    } else if(mode==='equipment') {
        first=r.expected_a.toFixed(0);second=r.expected_b.toFixed(0);
        design=`B ${r.expected_b.toFixed(0)} ≥ A ${r.expected_a.toFixed(0)}，且B≤1800`;
        player=`B在3击内至少一暴${(r.probability3*100).toFixed(2)}%，要求≥90%`;
    } else if(mode==='cooldown') {
        first=r.skill_dps.toFixed(2);second=r.cd.toFixed(2)+' 秒';
        design=`技能持续DPS ${r.skill_dps.toFixed(2)}，目标70–90`;player=`技能间隔${r.cd.toFixed(2)}秒，要求≤7秒`;
    } else if(mode==='weights') {
        first=(r.gain*100).toFixed(2)+'%';second=r.atk.toFixed(0);
        design=`期望提升${(r.gain*100).toFixed(2)}%，要求≥9.5%`;player=`不暴击伤害${r.atk}，要求≥1090`;
    } else if(mode==='prd') {
        first=(r.rate*100).toFixed(3)+'%';second=r.worst_time.toFixed(2)+' 秒';
        design=`长期率${(r.rate*100).toFixed(3)}%，目标29.9%–30.1%；最多${r.max_failures}次失败≤7`;player=`最坏等待${r.worst_time.toFixed(2)}秒，要求≤5秒`;
    } else if(mode==='rotation') {
        first=r.duration+' 秒';second=r.damage+'%';
        design=`${r.duration}/10秒，伤害${r.damage}%`+(r.duration===10&&!r.design_guard?'，还有提升空间':'');
        player=r.errors.length?r.errors.join('；'):`结束资源${r.resource}；${r.repeatable?'合法且可按10秒重复':'需要资源归零、排满10秒并满足跨轮CD'}`;
        $('rotation-sequence').textContent=r.events.length?r.events.map(e=>`${e.action} ${e.start}–${e.end}秒`).join(' → '):'尚未编排动作';
    } else {
        first=r.dps.toFixed(2);second=r.interval.toFixed(2)+' 秒';
        design=`持续DPS ${r.dps.toFixed(2)}，目标95–105`;player=`持续技能间隔${r.interval.toFixed(2)}秒，要求≤12秒`;
    }
    $(mode+'-primary').textContent=first;$(mode+'-secondary').textContent=second;
    if(mode==='damage') {
        $('damage-target').textContent=`防御 ${v.defense} · ${$('damage-model-value').textContent}`;
        for(const row of r.comparison) {
            const group=$('damage-comparison').querySelector(`[data-tier="${row.defense}"]`);
            group.setAttribute('aria-pressed',String(v.defense===row.defense));
            const bars=group.querySelector('.damage-columns').children;
            bars[0].style.height=row.protected/10+'%';
            bars[1].style.height=row.multiplicative/10+'%';
        }
    } else window.updateExploration(mode,v,r);
    setGuard(mode,'design',r.design_guard,design);setGuard(mode,'player',r.player_guard,player);
    $(mode+'-status').textContent=r.passed?'两项都符合。':mode==='rotation'?'试试不同的动作顺序。':'再试试调整参数。';
    drawChart(mode,v,r);updateJourney(mode);return r;
}

function announce(mode, player=false) {
    const text = player ? $(mode+'-journey').textContent : !$(mode).classList.contains('show-readings') ?
        '读数已隐藏。' : $(mode+'-checks').hidden ? $(mode).querySelector('.stats').innerText : $(mode+'-status').textContent;
    $(mode+'-announcer').textContent=CONFIG[mode].name+'。'+text;
}

for(const exercise of exercises){
    exercise.querySelectorAll('button,input,select').forEach(control=>control.disabled=false);
}
for(const mode of MODES) {
    const s=state[mode];s.journey=newJourney(mode,s.values,s.seed);
    $(mode).querySelector('button[data-read]').addEventListener('click',()=>{
        showReadings(mode,!$(mode).classList.contains('show-readings'));
        announce(mode);
    });
    $(mode).querySelector('[data-check]').addEventListener('click',()=>{
        showReadings(mode,true);$(mode+'-checks').hidden=false;announce(mode);
    });
    $(mode).addEventListener('click',event=>{
        if(event.target.closest('[data-play],[data-step],[data-action],[data-sample],[data-defense],#armor-animate')) showReadings(mode,true);
    },true);
    for(const [key] of CONFIG[mode].controls) {
        const control=$(mode+'-'+key);
        control.addEventListener('input',()=>{s.values[key]=Number(control.value);showReadings(mode,true);render(mode);});
        control.addEventListener('change',()=>announce(mode));
    }
    const example=document.querySelector(`[data-preset="${mode}"]`);
    example.disabled=false;
    example.addEventListener('click',()=>{
        s.values=copy(CONFIG[mode].preset);if(mode==='rotation')$('rotation-error').textContent='';
        showReadings(mode,true);render(mode);announce(mode);
        $(mode).querySelector('button[data-read]').focus({preventScroll:true});
        $(mode).scrollIntoView({block:'start'});
    });
    document.querySelector(`[data-reset="${mode}"]`).addEventListener('click',()=>{
        s.values=copy(CONFIG[mode].defaults);if(mode==='rotation')$('rotation-error').textContent='';
        showReadings(mode,false);render(mode);$(mode+'-announcer').textContent='已恢复初始参数。';
    });
    document.querySelector(`[data-step="${mode}"]`).addEventListener('click',()=>{if(mode==='armor')stopArmor();advance(mode,s.values,s.journey);updateJourney(mode);announce(mode,true);});
    document.querySelector(`[data-play="${mode}"]`).addEventListener('click',()=>{
        if(mode==='armor')stopArmor();
        if(s.journey.done)s.journey=newJourney(mode,s.values,s.seed);
        if(mode==='prd') {
            advance(mode,s.values,s.journey);
            while(!s.journey.success)advance(mode,s.values,s.journey);
        } else while(!s.journey.done)advance(mode,s.values,s.journey);
        updateJourney(mode);announce(mode,true);
    });
    const sample=document.querySelector(`[data-sample="${mode}"]`);
    if(sample)sample.addEventListener('click',()=>{s.seed+=997;render(mode);announce(mode,true);});
}
for(const button of document.querySelectorAll('[data-defense]'))button.addEventListener('click',()=>{
    state.armor.values.defense=Number(button.dataset.defense);render('armor');announce('armor');
});
$('armor-animate').addEventListener('click',()=>{
    if(armorTimer!==null){stopArmor();return;}
    const s=state.armor;
    if(s.journey.done)s.journey=newJourney('armor',s.values,s.seed);
    updateArmorJourney();
    $('armor-animate').textContent='暂停对决';$('armor-animate').setAttribute('aria-pressed','true');
    armorTimer=setInterval(()=>{
        advance('armor',s.values,s.journey);updateArmorJourney();announce('armor',true);
        for(const id of ['armor-player','armor-opponent']){
            $(id).classList.add('is-hit');setTimeout(()=>$(id).classList.remove('is-hit'),220);
        }
    },1000);
});
$('armor-restart').addEventListener('click',()=>{stopArmor();state.armor.journey=newJourney('armor',state.armor.values,state.armor.seed);updateArmorJourney();announce('armor',true);});
// 记录的是原题的推算，读数和回放则跟随实时参数。核对只评价填写过的格子。
const worksheet=$('damage-worksheet');
const feedback=$('damage-feedback');
worksheet.addEventListener('input',({target})=>{
    target.removeAttribute('aria-invalid');
    target.nextElementSibling.textContent='';
    feedback.textContent='';
});
worksheet.addEventListener('submit',event=>{
    event.preventDefault();
    const rows=evaluate('damage',CONFIG.damage.defaults).comparison;
    let filled=0, correct=0, hint='';
    for(const field of worksheet.querySelectorAll('input')) {
        const text=field.value.trim().replace('。','.');
        if(!text) {
            field.removeAttribute('aria-invalid');
            field.nextElementSibling.textContent='';
            continue;
        }
        filled++;
        const {def,method}=field.dataset;
        const row=rows.find(entry=>entry.defense===Number(def));
        const numeric=/^\d+(?:\.\d+)?$/.test(text);
        const ok=numeric && Math.abs(Number(text)-row[method])<0.005;
        field.setAttribute('aria-invalid',String(!ok));
        field.nextElementSibling.textContent=ok?'✓':'×';
        if(ok)correct++;
        else if(!hint) {
            const tip=!numeric?'请填写数字。':method==='protected'?
                '先用攻击减防御，再与攻击的 10% 比较，取较大值。':'先算括号里的 100 + 防御，再用 1000 × 100 除以它。';
            hint=`防御 ${def}，${method==='protected'?'减法':'乘法'}再试一次。${tip}`;
        }
    }
    feedback.textContent=!filled?'先填一个你算出的伤害值。':`已填 ${filled} 格，答对 ${correct} 格。`+
        (hint || (correct===8?'两种算法都算对了。试试同样的生命值要打几次？':'再试试其他格子。'));
});
for (const button of $('damage-comparison').querySelectorAll('[data-tier]')) {
    const defense=Number(button.dataset.tier);
    for (const event of ['pointerenter','focus']) button.addEventListener(event,()=>probeDamage(defense));
    for (const event of ['pointerleave','blur']) button.addEventListener(event,()=>probeDamage());
    button.addEventListener('click',()=>{
        const changed=state.damage.values.defense!==defense;
        state.damage.values.defense=defense;
        showReadings('damage',true);render('damage',changed);announce('damage');
    });
}
for(const button of document.querySelectorAll('[data-action]'))button.addEventListener('click',()=>{
    const next=[...state.rotation.values.sequence,button.dataset.action],r=rotationResult(next);
    if(!r.valid){$('rotation-error').textContent=r.errors[0];return;}
    state.rotation.values.sequence=next;$('rotation-error').textContent='';render('rotation');announce('rotation');
});
document.querySelector('[data-undo]').addEventListener('click',()=>{state.rotation.values.sequence.pop();$('rotation-error').textContent='';render('rotation');});
document.querySelector('[data-clear]').addEventListener('click',()=>{state.rotation.values.sequence=[];$('rotation-error').textContent='';render('rotation');});
// 图表随正文栏实际宽度重绘，折叠内容和战斗记录由正文自然排版。
const widths = new WeakMap();
const charts = new ResizeObserver(entries => {
    for (const {target, contentRect} of entries) {
        if (!contentRect.width || widths.get(target) === contentRect.width) continue;
        widths.set(target, contentRect.width);
        if (target.id === 'armor-reduction-chart') {
            drawArmorMath();
        } else {
            const mode = target.closest('.combat-tuning-lab').dataset.mode;
            const values = state[mode].values;
            drawChart(mode, values, evaluate(mode, values));
        }
    }
});
for (const mode of MODES) {
    render(mode, false);
    charts.observe($(mode+'-chart'));
}
charts.observe($('armor-reduction-chart'));
addEventListener('pagehide',stopArmor);
window.CombatLab={CONFIG,MODES,evaluate,rotationResult,timedEvents,newJourney,advance,diagnosisWaiting,state,render};
})();
