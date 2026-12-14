/* 同一个渲染器写入离线章节的初始画面，也处理网页中的调参、试算与回放。 */
(() => {
    'use strict';
    const models = globalThis.GrowthModels;
    const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
    const num = n => String(Number(n.toFixed(3)));
    const tick = n => Math.abs(n)>=10000 ? num(n/10000)+'万' : num(n);
    const clamp = (v,min,max) => Math.min(max,Math.max(min,v));
    // 刻度取整到有余量的上界，避免用待求的精确答案做轴标签。
    const upper = value => {
        const step=10**Math.floor(Math.log10(Math.max(1,value)))/2;
        return Math.ceil(value/step)*step;
    };
    const button = (action,text,attrs='') => `<button type="button" disabled data-do="${action}" ${attrs}>${esc(text)}</button>`;

    function linePlot(chart,width) {
        const series=chart.series, points=series.flatMap(s=>s.points);
        const xs=points.map(p=>p[0]), ys=points.map(p=>p[1]);
        const min=Math.min(...xs), max=Math.max(min+1,...xs,chart.maxX||0);
        const low=-upper(Math.max(0,...ys.map(v=>-v))), high=upper(Math.max(1,...ys));
        const left=55, right=width-12, top=15, bottom=142;
        const x=v=>left+(v-min)*(right-left)/(max-min), y=v=>bottom-(v-low)*(bottom-top)/(high-low);
        const labels = [low,(low+high)/2,high];
        if(low<0 && high>0) labels[1]=0;
        const rows=labels.map(v=>`<line class="g-gridline" x1="${left}" x2="${right}" y1="${y(v)}" y2="${y(v)}"/>
            <text x="${left-5}" y="${y(v)+4}" text-anchor="end">${tick(v)}</text>`).join('');
        const count = Math.min(width<310 ? 2 : 4,Math.max(1,Math.floor(max-min)));
        const steps=Array.from({length:count+1},(_,i)=>min+(max-min)*i/count);
        const axis=steps.map((value,i)=>{
            const v=Number.isInteger(min)&&Number.isInteger(max)?Math.round(value):value;
            return `<text x="${x(v)}" y="163" text-anchor="${!i?'start':i===count?'end':'middle'}">${num(v)}</text>`;
        }).join('');
        const lines=series.map((s,i)=>`<polyline class="g-line g-color-${i}" points="${s.points.map(([a,b])=>x(a).toFixed(2)+','+y(b).toFixed(2)).join(' ')}"/>`).join('');
        const svg=`<svg viewBox="0 0 ${width} 174" role="img" aria-label="${esc(chart.title)}">${rows}${axis}${lines}<g class="g-marker"></g></svg>`;
        return {svg,x,y,left,right,min,max};
    }

    function graph(chart) {
        if(chart.type==='bar') {
            const cap=chart.max||upper(Math.max(1,...chart.bars.map(b=>b[1])));
            return `<div class="g-bars"><div class="g-axis"><span>0</span><span>${esc(chart.unit)}</span><span>${tick(cap)}</span></div>
                ${chart.bars.map(([label,value],i)=>`<button type="button" class="g-bar g-color-${i%3}" disabled data-bar="${i}">
                <span>${esc(label)}</span><span class="g-track"><i style="width:${100*value/cap}%"></i></span>
                <strong class="g-reading">${num(value)}</strong></button>`).join('')}</div>`;
        }
        return `<div class="g-axis"><span>${esc(chart.y)}</span><span>→ ${esc(chart.x)}</span></div>
            <div class="g-plot" role="slider" tabindex="0" aria-label="${esc(chart.title)}，左右键读数">${linePlot(chart,320).svg}</div>
            <div class="g-key">${chart.series.map((s,i)=>`<span class="g-color-${i}">${['━━','┄┄','···'][i]} ${esc(s.name)}</span>`).join('')}</div>`;
    }

    function field(c,v) {
        const value=v[c.key];
        const input = c.options ? `<select disabled data-key="${c.key}">${c.options.map((text,i)=>
            `<option value="${i}"${i===value?' selected':''}>${esc(text)}</option>`).join('')}</select>` :
            `<input type="range" data-key="${c.key}" disabled min="${c.min}" max="${c.max}" step="${c.step}" value="${value}">`;
        return `<label><span>${esc(c.label)}</span><output>${c.options?'':value+esc(c.unit||'')}</output>${input}</label>`;
    }

    function table(data, values) {
        if(!data)return '';
        // 角色属性较多时，每一列对应一个角色，窄屏上的数字仍能整行阅读。
        if (data.headers.length>5) {
            const cols=data.headers.map((label,i)=>[label,...data.rows.map(row=>row[i])]);
            data={headers:cols[0],rows:cols.slice(1)};
        }
        const cell=v=>v?.key ? `<strong data-cost="${esc(v.key)}">${esc(values[v.key])}</strong>` : esc(v);
        const row=(list,tag)=>'<tr>'+list.map(v=>`<${tag}>${cell(v)}</${tag}>`).join('')+'</tr>';
        return `<div class="g-material"><table><thead>${row(data.headers,'th')}</thead><tbody>${data.rows.map(r=>row(r,'td')).join('')}</tbody></table></div>`;
    }

    function readings(r) {
        return r.stats.map(([label,value])=>`<div>${esc(label)}<strong>${esc(value)}</strong></div>`).join('');
    }

    function quizFields(r) {
        return r.quiz.map(([label,,places],i)=>`<label>${esc(label)}<input disabled data-guess="${i}" inputmode="decimal" autocomplete="off" placeholder="${places?'保留 '+places+' 位小数':'填整数'}"></label>`).join('');
    }

    function report(frame) {
        return `<p class="g-frame">${esc(frame.text)}</p><div class="g-meters">${frame.meters.map(([name,value,limit,unit])=>
            `<div><div class="g-meter-label"><span>${esc(name)}</span><b>${num(value)}${esc(unit)}</b></div>
            <div class="g-track"><i style="width:${clamp(100*value/Math.max(0.00001,limit),0,100)}%"></i></div></div>`).join('')}</div>`;
    }

    function markup(id,model) {
        const r=model.run(model.defaults);
        return `<section class="growth-lab" data-growth="${id}" aria-labelledby="growth-${id}-title">
<h5 id="growth-${id}-title">${esc(model.title)}</h5>
<p class="g-guide">${esc(model.guide)}</p>
<div class="g-panel g-controls">
<p class="g-rules">${esc(model.rules)}</p>
${table(model.table,model.defaults)}
<div class="g-fields">${model.controls.map(c=>field(c,model.defaults)).join('')}</div>
<div class="g-actions">${button('read','显示读数','aria-pressed="false"')}${button('reset','恢复初始参数')}</div>
<noscript>当前展示初始参数下的图形。启用 JavaScript 后即可试算和回放。</noscript>
</div>
<div class="g-pair">${r.charts.map((chart,i)=>`<figure class="g-panel g-chart" data-chart="${i}">
<h6>${esc(chart.title)}</h6><div class="g-graphic">${graph(chart)}</div>
<figcaption aria-live="polite">悬浮、聚焦或轻点图形读数</figcaption></figure>`).join('')}</div>
<div class="g-stats">${readings(r)}</div>
<form class="g-panel g-quiz"><h6>我的试算</h6><p>按当前参数计算，可只填一格。调参后保留草稿，需重新核对。</p>
<div class="g-inputs">${quizFields(r)}</div><div class="g-actions"><button disabled type="submit">核对试算</button><p class="g-feedback" role="status"></p></div></form>
<div class="g-panel g-player"><h6>玩家体验</h6>
<div class="g-report" aria-live="polite">${report(r.frames[0])}</div>
<label class="g-scrub">回放进度<input disabled type="range" min="0" max="${r.frames.length-1}" value="0"></label>
<div class="g-actions">${button('step',model.stepLabel)}${button('play',model.playLabel)}${button('rewind','回到起点')}</div></div>
<div class="g-test"><p>${esc(model.target)}</p>${button('check','检查当前方案')}<div class="g-verdict" role="status"></div></div>
</section>`;
    }

    if(typeof document==='undefined') {
        module.exports=Object.fromEntries(Object.entries(models).map(([id,m])=>[id,{name:m.name,html:markup(id,m)}]));
        return;
    }


    function mount(lab) {
        const id=lab.dataset.growth, model=models[id], find=selector=>lab.querySelector(selector);
        const action=name=>find(`[data-do="${name}"]`);
        const figures=[...lab.querySelectorAll('.g-chart')];
        const fields=[...lab.querySelectorAll('[data-key]')];
        const costs=lab.querySelectorAll('[data-cost]');
        const guesses=[...lab.querySelectorAll('[data-guess]')];
        const values={...model.defaults};
        let result=model.run(values), frame=0, read=false;
        const plots=[];
        const prompt='悬浮、聚焦或轻点图形读数';

        // 说明放在图外，缩窄视口时按容器宽度重新计算坐标。
        function draw(i) {
            const chart=result.charts[i], fig=figures[i], area=fig.querySelector('.g-plot');
            if(!area)return;
            const plot=linePlot(chart,Math.max(210,Math.floor(area.clientWidth)));
            // 用玩家实际走过的横坐标。参考线可能延伸到满级之后的下一个整十天。
            const steps=chart.series[0].points.map(p=>p[0]);
            plots[i]={...plot,steps};
            area.innerHTML=plot.svg;
            area.setAttribute('aria-valuemin',steps[0]);
            area.setAttribute('aria-valuemax',steps.at(-1));
            highlight(i);
        }

        function highlight(i,index=null,preview=false) {
            const chart=result.charts[i], fig=figures[i], hint=fig.querySelector('figcaption');
            const tracked = frame>0 ? result.frames[frame].focus?.[i] ?? chart.focus : chart.focus;
            const peek=preview||read||(frame>0 && tracked!=null);
            if(chart.type==='bar') {
                const row=index ?? tracked;
                fig.querySelectorAll('[data-bar]').forEach((b,k)=>b.classList.toggle('g-pick',k===row));
                hint.textContent=row!=null && peek
                    ? chart.bars[row][0]+' · '+num(chart.bars[row][1])+' '+chart.unit
                    : read?'比较各条的长度与读数。':prompt;
                return;
            }
            const area=fig.querySelector('.g-plot'), plot=plots[i];
            const k=index ?? Math.max(0,plot.steps.indexOf(tracked)), at=plot.steps[k], x=plot.x(at);
            plot.selected=k;
            const reading=[chart.x+' '+num(at)];
            let dots=`<line x1="${x}" x2="${x}" y1="15" y2="142" class="g-guide-line"/>`;
            chart.series.forEach((s,j)=>{
                const point=s.points.length===2 && s.points[0][1]===s.points[1][1]
                    ? s.points[0] : s.points.find(p=>p[0]===at);
                if(!point)return;
                reading.push(s.name+' '+num(point[1]));
                dots+=`<circle class="g-color-${j}" cx="${x}" cy="${plot.y(point[1])}" r="4"/>`;
            });
            area.querySelector('.g-marker').innerHTML=(peek||tracked!=null)?dots:'';
            hint.textContent=peek?reading.join(' · '):prompt;
            area.setAttribute('aria-valuenow',at);
            area.setAttribute('aria-valuetext',peek?reading.join('，'):'左右方向键选择读数');
        }

        const observer=new ResizeObserver(entries=>{
            for(const {target} of entries) draw(figures.indexOf(target));
        });
        figures.forEach((fig,i)=>{
            observer.observe(fig);
            const line=fig.querySelector('.g-plot');
            function inspect(event) {
                const bar=event.target.closest('[data-bar]');
                if(bar)return highlight(i,+bar.dataset.bar,true);
                if(!line||!line.contains(event.target))return;
                const plot=plots[i], box=line.getBoundingClientRect();
                const unit=clamp((event.clientX-box.left-plot.left)/(plot.right-plot.left),0,1);
                const v=plot.min+unit*(plot.max-plot.min);
                const nearest=plot.steps.reduce((best,n,k)=>Math.abs(n-v)<Math.abs(plot.steps[best]-v)?k:best,0);
                highlight(i,nearest,true);
            }
            fig.addEventListener('pointermove',inspect);
            fig.addEventListener('click',inspect);
            fig.addEventListener('pointerleave',()=>highlight(i));
            fig.addEventListener('focusin',e=>highlight(i,line?null:+e.target.dataset.bar,true));
            fig.addEventListener('focusout',()=>highlight(i));
            if(line)line.addEventListener('keydown',e=>{
                const plot=plots[i];
                const offset={ArrowRight:1,ArrowUp:1,ArrowLeft:-1,ArrowDown:-1,Home:-Infinity,End:Infinity}[e.key];
                if(offset===undefined)return;
                e.preventDefault();
                highlight(i,clamp(plot.selected+offset,0,plot.steps.length-1),true);
            });
        });

        function setReading(on) {
            read=on;
            lab.classList.toggle('g-revealed',read);
            action('read').setAttribute('aria-pressed',String(read));
            action('read').textContent=read?'隐藏读数':'显示读数';
            figures.forEach((_,i)=>highlight(i));
        }

        function play(index) {
            frame=clamp(index,0,result.frames.length-1);
            find('.g-report').innerHTML=report(result.frames[frame]);
            const scrub=find('.g-scrub input');
            scrub.max=result.frames.length-1;
            scrub.value=frame;
            scrub.setAttribute('aria-valuetext',result.frames[frame].text);
            action('step').disabled=frame===result.frames.length-1;
            action('rewind').disabled=frame===0;
            lab.classList.toggle('g-started',frame>0);
            figures.forEach((_,i)=>highlight(i));
        }

        function seek(index) {
            if(!model.playbackKey)return play(index);
            // 观察等级既是调参区的滑块，也是逐级回放所在的位置。
            values[model.playbackKey]=index+1;
            update();
        }

        function update() {
            result=model.run(values);
            costs.forEach(cell=>cell.textContent=values[cell.dataset.cost]);
            fields.forEach((field,i)=>{
                const c=model.controls[i];
                field.value=values[c.key];
                if(!c.options) field.previousElementSibling.textContent=field.value+(c.unit||'');
            });
            frame=0;
            figures.forEach((fig,i)=>{
                const chart=result.charts[i];
                fig.querySelector('h6').textContent=chart.title;
                if(chart.type==='bar'){
                    fig.querySelector('.g-graphic').innerHTML=graph(chart);
                    fig.querySelectorAll('button').forEach(b=>b.disabled=false);
                    highlight(i);
                }else draw(i);
            });
            find('.g-stats').innerHTML=readings(result);
            guesses.forEach((input,i)=>{
                input.parentNode.firstChild.textContent=result.quiz[i][0];
                input.removeAttribute('aria-invalid');
            });
            find('.g-feedback').textContent='';
            find('.g-verdict').replaceChildren();
            play(model.playbackKey ? values[model.playbackKey]-1 : 0);
        }

        lab.querySelectorAll('button,input,select').forEach(el=>el.disabled=false);
        fields.forEach(field=>field.addEventListener('input',()=>{
            values[field.dataset.key]=Number(field.value);
            update();
        }));
        action('read').onclick=()=>setReading(!read);
        action('reset').onclick=()=>{
            Object.assign(values,model.defaults);
            update();setReading(false);
        };
        action('step').onclick=()=>seek(frame+1);
        action('play').onclick=()=>seek(result.frames.length-1);
        action('rewind').onclick=()=>seek(0);
        find('.g-scrub input').oninput=e=>seek(+e.target.value);
        action('check').onclick=()=>{
            find('.g-verdict').innerHTML=result.checks.map(([ok,message])=>
                `<p class="${ok?'g-pass':'g-fail'}">${ok?'✓ 符合':'× 再试试'} · ${esc(message)}</p>`).join('');
        };
        find('.g-quiz').oninput=e=>{
            e.target.removeAttribute('aria-invalid');
            find('.g-feedback').textContent='';
        };
        find('.g-quiz').onsubmit=e=>{
            e.preventDefault();
            let entered=0,correct=0,tip='';
            guesses.forEach((el,i)=>{
                const [name,answer,places,hint]=result.quiz[i];
                const raw=el.value.trim().replace('。','.');
                if(!raw) {el.removeAttribute('aria-invalid');return;}
                entered++;
                const valid=/^-?(?:\d+\.?\d*|\.\d+)$/.test(raw);
                const ok=valid && Math.abs(Number(raw)-answer)<=(places?0.5*10**-places:0)+1e-9;
                el.setAttribute('aria-invalid',String(!ok));
                if(ok)correct++;
                else tip ||= name+' · '+(valid?hint:'请只输入数字。');
            });
            find('.g-feedback').textContent=entered?`已核对 ${entered} 格，答对 ${correct} 格。${tip}`:'先填入一个你算出的数字。';
        };
        const example=document.querySelector(`[data-example="${id}"]`);
        if(example) {
            example.disabled=false;
            example.onclick=()=>{
                Object.assign(values,model.preset);
                update();setReading(true);
                action('read').focus({preventScroll:true});lab.scrollIntoView({block:'start'});
            };
        }
        update();
    }

    document.querySelectorAll('.growth-lab[data-growth]').forEach(mount);
})();
