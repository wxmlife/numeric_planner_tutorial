#!/usr/bin/env python3
"""Build the deterministic Chapter 6 probability and player-experience lab."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import re
from pathlib import Path

ASSET_NAME = 'probability-tuning-lab.html'
TEMPLATE_PATH = Path(__file__).with_name('chapter6_probability_lab_template.html')
MODES = ('random', 'prd', 'pity', 'target', 'drop', 'business')
EXERCISES = dict(zip(MODES, (1, 2, 3, 4, 6, 7)))

# Each control is (key, label, minimum, maximum, step, unit).
CONFIG = {
    'random': dict(name='6.1 独立抽取', title='平均 50 抽，为什么有人 200 抽还没得到？',
        task='调到平均 40–60 抽，100 抽内获得率至少 85%；每天可得的抽卡券要让 90% 玩家在 30 天内获得。',
        formula='独立抽取：E[X]=1/p；F(n)=1−(1−p)ⁿ；Q₉₀=⌈ln(0.1)/ln(1−p)⌉',
        note='每抽消耗 1 张券；每日券数是固定免费供给。每次抽取独立，失败不会改变下一抽概率。200 抽只是本次观察窗口，不是保底。',
        controls=[('p','每抽 SSR 概率',.5,5,.1,'%'),('daily','每日免费抽卡券',1,10,1,'张')],
        defaults=dict(p=2,daily=1), preset=dict(p=2,daily=4)),
    'prd': dict(name='6.2 PRD', title='用较低起点，换取更短的连续失败',
        task='把长期触发率调到 14.5%–15.5%；最坏等待按每日尝试次数折算不得超过 8 天。',
        formula='PRD：h(n)=min(nC,1)；长期触发率=1/E[X]；成功后 n 回到 1',
        note='C 是首次尝试概率，不是长期触发率。表中 3.22% 是取整常数，因此保证触发在第 32 次；不是第 31 次。',
        controls=[('c','首次概率 C',1,8,.01,'%'),('daily','每日可尝试次数',1,10,1,'次')],
        defaults=dict(c=1.47,daily=2), preset=dict(c=3.22,daily=4)),
    'pity': dict(name='6.3 软硬保底', title='缩短长尾，还要检查每天能抽几次',
        task='平均 45–65 抽，硬保底不超过 100 抽；90% 玩家须在 30 天内获得。先复算题中 1% / 90 抽，再试软保底。',
        formula='P(X=n)=第 n 抽成功率×前 n−1 抽全部失败概率；E[X]=ΣnP(X=n)',
        note='第 N 抽必定成功。软保底起点表示前多少抽保持基础概率；增幅从下一抽开始，且封顶 100%。软起点≥N 或增幅为 0 时等于纯硬保底。',
        controls=[('p','基础概率',.5,3,.1,'%'),('hard','第几抽硬保底 N',60,150,1,'抽'),('soft','前几抽保持基础概率',20,150,1,'抽'),('step','之后每抽增加',0,10,.5,'个百分点'),('daily','每日免费抽卡券',1,10,1,'张')],
        defaults=dict(p=1,hard=90,soft=90,step=0,daily=1), preset=dict(p=1,hard=90,soft=90,step=0,daily=3)),
    'target': dict(name='6.4 指定 UP', title='保证出五星，与保证出指定角色是两件事',
        task='保留题中 90 抽五星保底；指定角色最坏不得超过 180 抽、平均不超过 120 抽；最坏攒券时间不超过 45 天。',
        formula='指定角色率 q=75%÷2=37.5%；一次歪后必得：E[目标]=(2−q)E[五星]',
        note='基础五星率固定 0.6%，两个 UP 合计 75%，指定 A 占五星的 37.5%。每个五星重置抽数。歪 1 次后保证下一五星为 A：最多 2N；歪 2 次后才保证：最多 3N。',
        controls=[('hard','五星硬保底 N',60,120,1,'抽'),('misses','允许偏离目标的五星次数',1,2,1,'次'),('daily','每日免费抽卡券',1,10,1,'张')],
        defaults=dict(hard=90,misses=2,daily=2), preset=dict(hard=90,misses=1,daily=4)),
    'drop': dict(name='6.6 掉落收益', title='限制高频产出时，普通玩家还要玩得动',
        task='前 10 次每次 100 金币；100 次总产出不超过 3000 金币；普通玩家完成 10 次不超过 90 分钟。',
        formula='每日金币=100×[min(n,10)+a×min(max(n−10,0),20)+b×max(n−30,0)]',
        note='本实验调的是公开的金币奖励倍率，不是暗改稀有物掉率。每天重置；正常账号也适用同一规则。仅控制产出，不能据此判定谁是工作室。',
        controls=[('middle','第 11–30 次奖励倍率',10,100,5,'%'),('late','第 31 次以后奖励倍率',0,50,5,'%'),('minutes','每次副本所需时间',5,15,1,'分钟')],
        defaults=dict(middle=100,late=50,minutes=10), preset=dict(middle=50,late=10,minutes=5)),
    'business': dict(name='6.7 收入假设', title='收入目标能算出来，不代表玩家会付费',
        task='按给定输入把月收入调到 900–1100 万元；玩家获得 20 次机会的标价总计不超过 150 元。',
        formula='月收入（万元）=月活（万人）×付费率×ARPPU（元）；玩家目标成本=20×单次标价',
        note='MAU、付费率、ARPPU 都是外部假设，不由掉率自动推导。ARPPU 是所有付费玩家平均月支出，不是每个玩家预算。本页只做虚拟计算，没有支付功能。',
        controls=[('mau','月活玩家',50,200,5,'万人'),('pay','付费玩家比例',2,15,.5,'%'),('arppu','付费玩家月均支出',50,300,5,'元'),('price','每次机会标价',2,10,.5,'元')],
        defaults=dict(mau=100,pay=8,arppu=125,price=10), preset=dict(mau=100,pay=8,arppu=125,price=5)),
}


def _validate(mode: str, v: dict) -> None:
    if mode not in CONFIG: raise ValueError('unknown mode')
    for key, _label, low, high, _step, _unit in CONFIG[mode]['controls']:
        value = v.get(key)
        if not isinstance(value, (int,float)) or not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'invalid {mode}.{key}')
    for key in ('hard','soft','misses','daily'):
        if key in v and int(v[key]) != v[key]: raise ValueError(f'{key} must be an integer')


def hazard(mode: str, v: dict, n: int) -> float:
    if mode == 'random': return v['p']/100
    if mode == 'prd': return min(n*v['c']/100,1)
    if n >= v['hard']: return 1
    if mode == 'target': return .006
    return min(1,v['p']/100+max(0,n-v['soft'])*v['step']/100)


def _convolve(a: list[float], b: list[float]) -> list[float]:
    result = [0.]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b): result[i+j] += x*y
    return result


def distribution(mode: str, v: dict) -> list[float]:
    """Index n stores first success on draw n; random tail is not renormalized."""
    _validate(mode,v)
    cap = 200 if mode=='random' else math.ceil(100/v['c']) if mode=='prd' else int(v['hard'])
    pmf=[0.];survival=1.
    for n in range(1,cap+1):
        h=hazard(mode,v,n);pmf.append(survival*h);survival*=1-h
    if mode != 'target': return pmf
    misses=int(v['misses']);out=[0.]*(cap*(misses+1)+1);cycle=pmf
    for k in range(1,misses+2):
        weight=.625**(k-1)*(.375 if k<=misses else 1)
        for n,p in enumerate(cycle):out[n]+=weight*p
        if k<=misses:cycle=_convolve(cycle,pmf)
    return out


def stats(pmf: list[float]) -> dict:
    total=0.;q90=None;cdf=[]
    for n,p in enumerate(pmf):
        total+=p;cdf.append(min(1,total))
        if q90 is None and total >= .9-1e-12:q90=n
    return dict(mean=sum(n*p for n,p in enumerate(pmf)),q90=q90,cdf=cdf,tail=max(0,1-total),cap=len(pmf)-1)


def drop_total(n: int, v: dict) -> float:
    return 100*(min(n,10)+min(max(n-10,0),20)*v['middle']/100+max(n-30,0)*v['late']/100)


def evaluate_mode(mode: str, v: dict) -> dict:
    _validate(mode,v)
    if mode=='drop':
        result=dict(normal_reward=1000,heavy_reward=drop_total(100,v),minutes=10*v['minutes'],cap=100,
                    curve=[drop_total(n,v) for n in range(101)])
        design=result['heavy_reward']<=3000;player=result['minutes']<=90
    elif mode=='business':
        result=dict(revenue=v['mau']*v['pay']/100*v['arppu'],goal_cost=20*v['price'],cap=20,
                    curve=[n*v['price'] for n in range(21)])
        design=900<=result['revenue']<=1100;player=result['goal_cost']<=150
    else:
        result=stats(distribution(mode,v));result['curve']=result['cdf']
        if mode=='random':
            result['mean']=100/v['p'];result['q90']=math.ceil(math.log(.1)/math.log1p(-v['p']/100))
            result['cdf100']=1-(1-v['p']/100)**100
            design=40<=result['mean']<=60 and result['cdf100']>=.85
            result['days']=math.ceil(result['q90']/v['daily']);player=result['days']<=30
        elif mode=='prd':
            result['rate']=1/result['mean'];design=.145<=result['rate']<=.155
            result['days']=math.ceil(result['cap']/v['daily']);player=result['days']<=8
        elif mode=='pity':
            design=45<=result['mean']<=65 and v['hard']<=100
            result['days']=math.ceil(result['q90']/v['daily']);player=result['days']<=30
        else:
            design=v['hard']==90 and result['cap']<=180 and result['mean']<=120
            result['days']=math.ceil(result['cap']/v['daily']);player=result['days']<=45
    if mode=='pity': result['guarantee']=next(n for n in range(1,int(v['hard'])+1) if hazard(mode,v,n)>=1)
    result.update(design_guard=design,player_guard=player,passed=design and player)
    return result


def snapshot(mode: str, result: dict) -> tuple[str,str,str,str]:
    if mode=='drop':
        return ('100 次累计金币',f"{result['heavy_reward']:.0f} 金币",'普通玩家 10 次耗时',f"{result['minutes']:.0f} 分钟")
    if mode=='business':
        return ('模型月收入',f"{result['revenue']:.0f} 万元",'20 次机会标价',f"{result['goal_cost']:.0f} 元")
    title='长期触发率' if mode=='prd' else '理论平均等待'
    value=f"{result['rate']*100:.2f}%" if mode=='prd' else f"{result['mean']:.2f} 抽"
    label='90% 玩家所需天数' if mode in ('random','pity') else '最坏等待天数' if mode=='prd' else '最坏攒券天数'
    return title,value,label,f"{result['days']} 天"


def chart_markup(mode: str,result: dict) -> str:
    curve=result['curve'];top=max(curve[-1],150) if mode=='business' else 10000 if mode=='drop' else 1
    points=' '.join(f'{42+246*n/(len(curve)-1):.2f},{154-125*y/top:.2f}' for n,y in enumerate(curve))
    unit='元' if mode=='business' else '金币' if mode=='drop' else '已获得比例'
    end=f'{top:g}' if mode in ('drop','business') else '100%'
    description='公开奖励的累计金币；启用脚本后可对照不递减奖励' if mode=='drop' else '累计标价；启用脚本后可对照150元预算' if mode=='business' else '已获得比例随抽取次数变化；蓝实线是精确理论，启用脚本后可查看模拟样本'
    return f'''<svg id="{mode}-chart" class="chart" viewBox="0 0 300 196" role="img" aria-label="{html.escape(description)}">
<text x="4" y="17">{unit}</text><line class="axis" x1="42" y1="29" x2="42" y2="154"/><line class="axis" x1="42" y1="154" x2="288" y2="154"/>
<text x="4" y="36">{end}</text><text x="20" y="158">0</text><text x="42" y="178">0</text><text x="288" y="178" text-anchor="end">{result['cap']} 次</text>
<polyline class="theory" fill="none" points="{points}"/><polyline class="sample" fill="none" points=""/>
</svg>'''


def _section(mode: str) -> str:
    cfg=CONFIG[mode];v=cfg['defaults'];r=evaluate_mode(mode,v);a,b,c,d=snapshot(mode,r)
    controls=[]
    for key,label,low,high,step,unit in cfg['controls']:
        ident=f'{mode}-{key}'
        controls.append(f'<div class="control"><label for="{ident}">{label}</label><output id="{ident}-value" for="{ident}">{v[key]:g} {unit}</output><input disabled type="range" id="{ident}" data-key="{key}" min="{low}" max="{high}" step="{step}" value="{v[key]}"></div>')
    design='通过' if r['design_guard'] else '未通过';player='通过' if r['player_guard'] else '未通过'
    legend='━━ 公开递减奖励（理论）' if mode=='drop' else '━━ 累计标价（理论）' if mode=='business' else '<span class="blue">━━ 精确理论</span>　<span class="orange">┄┄ 启用脚本后显示样本</span>'
    experience_label='体验普通 10 次' if mode=='drop' else '体验一次'
    heavy_button='<button data-heavy="drop" type="button">体验高频 100 次</button>' if mode=='drop' else ''
    section=f'''<section class="mode" id="{mode}" aria-labelledby="{mode}-heading">
<h2 id="{mode}-heading">{cfg['title']}</h2><p class="task"><strong>本题目标：</strong>{cfg['task']}</p>
<div class="workspace"><aside class="controls"><h3>① 数值策划 · 调参数</h3><p class="formula">{cfg['formula']}</p>{''.join(controls)}
<div class="actions"><button data-preset="{mode}" type="button">查看可行参数</button><button data-reset="{mode}" type="button">恢复题目原值</button></div></aside>
<div class="views"><article class="view"><h3>② 看全体玩家的分布</h3>
<div class="stats"><div><span>{a}</span><strong id="{mode}-primary">{b}</strong></div><div><span>{c}</span><strong id="{mode}-secondary">{d}</strong></div></div>
{chart_markup(mode,r)}<p id="{mode}-legend" class="legend">{legend}</p>
<p id="{mode}-detail" class="note">{'默认参数下的精确累计值；使用脚本可查看样本对照。' if mode in ('drop','business') else f'理论 P90：{r["q90"]} 抽。观察窗口末尾仍未获得：{r["tail"]*100:.2f}%。'}</p>
<p id="{mode}-design-guard" class="guard {'pass' if r['design_guard'] else 'fail'}">数值约束：{design}</p>
<p id="{mode}-player-guard" class="guard {'pass' if r['player_guard'] else 'fail'}">玩家约束：{player}</p>
<p id="{mode}-status" class="status">{'双重通过' if r['passed'] else '尚未双重通过'}：判定使用理论值，不以某次幸运结果为准。</p></article>
<article class="view player"><h3>③ 自己当一次玩家</h3><p id="{mode}-journey" class="journey">尚未开始。点击“前进一步”，逐次观察结果和投入。</p>
<div class="actions player-actions"><button data-step="{mode}" type="button">前进一步</button><button data-experience="{mode}" type="button">{experience_label}</button>{heavy_button}<button data-cohort="{mode}" type="button">换一批玩家</button></div>
<p id="{mode}-sample-summary" class="note">模拟样本仅帮助感受差异，不替代理论计算。</p>
<details class="history"><summary>查看本次完整记录</summary><ol id="{mode}-history"><li>尚无记录</li></ol></details></article></div></div>
<p class="note assumptions">{cfg['note']} 本题目标是教学约束，不是通用设计标准。修改参数会清空本次玩家记录，并保留样本种子以便公平比较。</p>
</section>'''
    return section.replace('<button ', '<button disabled ')


def render_lab() -> str:
    config=json.dumps(CONFIG,ensure_ascii=False,separators=(',',':'))
    nav=''.join(f'<a href="#{m}" data-mode="{m}">{CONFIG[m]["name"]}</a>' for m in MODES)
    return TEMPLATE_PATH.read_text().replace('@@NAV@@',nav).replace('@@SECTIONS@@','\n'.join(_section(m) for m in MODES)).replace('@@CONFIG@@',config)


def generate_assets(outputs: list[Path]) -> None:
    content=render_lab()
    for output in outputs:
        output.mkdir(parents=True,exist_ok=True);(output/ASSET_NAME).write_text(content)


def simulator_markup(mode: str, *, html_mode: bool=False) -> str:
    if mode not in MODES:raise ValueError('unknown mode')
    # Markdown and exported HTML deliberately share a relative asset root.
    src=f'assets/formula-charts/chapter6/{ASSET_NAME}#{mode}'
    return f'''<!-- probability-lab:{mode} -->
<figure class="curve-tuning-lab probability-tuning-lab" data-mode="{mode}">
  <div class="curve-tuning-lab__viewport">
  <iframe class="curve-tuning-lab__frame" src="{src}" title="第六章互动练习 · {CONFIG[mode]['name']}" loading="lazy"></iframe>
  </div>
  <figcaption><span class="curve-tuning-lab__badge">互动练习</span>先调参数达到题目要求，再体验同一规则下的玩家过程。<a href="{src}" target="_blank" rel="noopener">单独打开实验室</a></figcaption>
</figure>
<!-- /probability-lab:{mode} -->'''


def inject_simulators(document: str, *, html_mode: bool) -> str:
    result=document
    for mode in MODES:
        result=re.sub(r'\n*<!-- probability-lab:'+mode+r' -->.*?<!-- /probability-lab:'+mode+r' -->\n*','\n\n',result,flags=re.S)
    for mode in reversed(MODES):
        start=result.find(f'练习6.{EXERCISES[mode]}：')
        if start<0:raise ValueError(f'missing exercise for {mode}')
        hint=result.find('Hint',start)
        if hint<0:raise ValueError(f'missing hint for {mode}')
        position=result.rfind('<p',start,hint) if html_mode else result.rfind('\n',start,hint)+1
        if position<start:raise ValueError(f'cannot insert before hint for {mode}')
        result=result[:position].rstrip()+'\n\n'+simulator_markup(mode,html_mode=html_mode)+'\n\n'+result[position:].lstrip('\n')
    return result


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--sync-docs',action='store_true');args=parser.parse_args()
    root=Path(__file__).resolve().parents[1]
    generate_assets([root/'assets/formula-charts/chapter6',root/'html/assets/formula-charts/chapter6'])
    if args.sync_docs:
        md=root/'chapter6.md';page=root/'html/chapter6.html';cache=root/'cache/conversion_cache.json'
        md.write_text(inject_simulators(md.read_text(),html_mode=False));page.write_text(inject_simulators(page.read_text(),html_mode=True))
        try:
            from tools.formula_chart_core import article_inner_bounds
        except ModuleNotFoundError:
            from formula_chart_core import article_inner_bounds
        a,b=article_inner_bounds(page.read_text());data=json.loads(cache.read_text());data['chapter6.md']={'hash':hashlib.md5(md.read_bytes()).hexdigest(),'content':page.read_text()[a:b].strip()}
        cache.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print('Generated six Chapter 6 probability labs.')
    return 0


if __name__=='__main__':raise SystemExit(main())
