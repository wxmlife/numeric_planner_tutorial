const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const {spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');

function playwright() {
    const roots = [process.env.WORKSPACE_NODE_MODULES, path.join(root, 'node_modules')];
    const runtimes = path.join(os.homedir(), '.cache/codex-runtimes');
    if (fs.existsSync(runtimes)) for (const runtime of fs.readdirSync(runtimes)) roots.push(path.join(runtimes, runtime, 'dependencies/node/node_modules'));
    for (const candidate of roots.filter(Boolean)) {
        try { return require(path.join(candidate, 'playwright')); }
        catch (error) { if (error.code !== 'MODULE_NOT_FOUND') throw error; }
    }
    throw Error('Playwright is required; set WORKSPACE_NODE_MODULES.');
}
const {chromium} = playwright();
function assert(condition, message) { if (!condition) throw Error(message); }
function compare(actual, expected, label) {
    if (typeof expected === 'number') assert(Math.abs(actual - expected) < 1e-8 * Math.max(1, Math.abs(expected)), `${label}: ${actual} != ${expected}`);
    else if (Array.isArray(expected)) {
        assert(actual.length === expected.length, `${label} array size`);
        expected.forEach((value, index) => compare(actual[index], value, `${label}[${index}]`));
    } else if (expected !== null && typeof expected === 'object') {
        for (const [key, value] of Object.entries(expected)) compare(actual[key], value, `${label}.${key}`);
    } else assert(actual === expected, `${label}: ${actual} != ${expected}`);
}

async function main() {
    const server = http.createServer((request, response) => {
        const requested = path.resolve(root, '.' + decodeURIComponent(new URL(request.url, 'http://localhost').pathname));
        if (!requested.startsWith(root + path.sep)) { response.writeHead(403).end(); return; }
        fs.readFile(requested, (error, body) => {
            if (error) { response.writeHead(404).end(); return; }
            response.setHeader('Content-Type', ({'.html':'text/html; charset=utf-8','.svg':'image/svg+xml','.js':'text/javascript','.css':'text/css'})[path.extname(requested)] || 'text/plain');
            response.end(body);
        });
    });
    await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
    const base = `http://127.0.0.1:${server.address().port}`;
    const url = base + '/html/assets/formula-charts/chapter1/combat-tuning-lab.html';
    const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || (fs.existsSync(chrome) ? chrome : undefined)});
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    const modes = ['damage','equipment','cooldown','weights','armor','prd','rotation','diagnosis'];
    try {
        await page.goto(url + '#damage');
        const python = spawnSync('python3', ['-c', `import json\nfrom tools.generate_chapter1_combat_lab import CONFIG,evaluate_mode\ncases=[]\nfor mode,cfg in CONFIG.items():\n choices=[('default',cfg['defaults']),('preset',cfg['preset'])]\n if mode!='rotation':\n  choices += [('min',{c[0]:c[2] for c in cfg['controls']}),('max',{c[0]:c[3] for c in cfg['controls']})]\n else:\n  choices += [('invalid',{'sequence':['S']}),('overflow',{'sequence':['G','F','F','G']})]\n for label,values in choices: cases.append({'mode':mode,'label':label,'values':values,'result':evaluate_mode(mode,values)})\nprint(json.dumps(cases))`], {cwd:root, encoding:'utf8'});
        assert(python.status === 0, python.stderr);
        const cases = JSON.parse(python.stdout);
        for (const test of cases) {
            const actual = await page.evaluate(({mode, values}) => CombatLab.evaluate(mode, values), test);
            compare(actual, test.result, `${test.mode}/${test.label}`);
        }

        for (const width of [1280, 375, 320]) {
            await page.setViewportSize({width, height:900});
            for (const mode of modes) {
                await page.goto(url + '#' + mode);
                await page.locator(`[data-preset="${mode}"]`).click();
                assert((await page.locator(`#${mode}-status`).textContent()).startsWith(mode === 'armor' ? '原题条件通过' : '双重通过'), mode + ' preset');
                await page.locator(`[data-step="${mode}"]`).click();
                assert(await page.locator(`#${mode}-history li`).count() === 1, mode + ' first step');
                await page.locator(`[data-play="${mode}"]`).click();
                await page.locator(`#${mode} .history`).evaluate(element => element.open = true);
                if (mode === 'armor') await page.locator('#armor-math').evaluate(element => element.open = true);
                const geometry = await page.evaluate(mode => {
                    const section = document.getElementById(mode);
                    return {
                        width:innerWidth, scroll:document.documentElement.scrollWidth,
                        height:document.querySelector('.lab').getBoundingClientRect().height,
                        small:[...section.querySelectorAll('button,input,select')].filter(e => e.getBoundingClientRect().height < 44).length,
                        font:Math.min(...[...section.querySelectorAll('svg text')].filter(e => e.getBoundingClientRect().width > 0).map(e => parseFloat(getComputedStyle(e).fontSize) * e.getScreenCTM().a)),
                        history:section.querySelector('.history ol').clientHeight,
                        meters:section.querySelectorAll('[role="progressbar"]').length
                    };
                }, mode);
                assert(geometry.scroll <= width, `${mode}/${width} horizontal overflow: ${JSON.stringify(geometry)}`);
                assert(geometry.height < (mode === 'armor' ? 3500 : 2350), `${mode}/${width} too tall: ${JSON.stringify(geometry)}`);
                assert(geometry.small === 0 && geometry.font >= 11 && geometry.history <= 170 && geometry.meters === 2, `${mode}/${width} readability: ${JSON.stringify(geometry)}`);
                if (['rotation','diagnosis','equipment','armor'].includes(mode) && [320,375,1280].includes(width)) await page.screenshot({path:`/tmp/chapter1-lab-${mode}-${width}.png`, fullPage:true});
            }
        }

        await page.goto(url + '#damage');
        await page.locator('[data-preset="damage"]').click();
        await page.locator('#damage-floor').focus();
        await page.keyboard.press('ArrowLeft');
        assert(await page.locator('#damage-floor').inputValue() === '9', 'keyboard range');
        await page.locator('#damage-floor').evaluate(e => { e.value = 8; e.dispatchEvent(new Event('input', {bubbles:true})); });
        assert((await page.locator('#damage-design-guard').getAttribute('class')).includes('pass'), '8% damage design passes');
        assert((await page.locator('#damage-player-guard').getAttribute('class')).includes('fail'), '8% damage hit count fails');
        assert(await page.locator('#damage-history li').textContent() === '尚无记录', 'parameter change must reset');

        await page.goto(url + '#armor');
        const setArmor = async (key, value) => page.locator('#armor-' + key).evaluate((element, next) => {
            element.value = next;
            element.dispatchEvent(new Event('input', {bubbles:true}));
        }, value);
        const duelSnapshot = async () => page.evaluate(() => ({
            time:CombatLab.state.armor.journey.time,
            done:CombatLab.state.armor.journey.done,
            records:CombatLab.state.armor.journey.records.length,
            player:Number(document.querySelector('#armor-player-health [role="progressbar"]').getAttribute('aria-valuenow')),
            opponent:Number(document.querySelector('#armor-opponent-health [role="progressbar"]').getAttribute('aria-valuenow')),
            theory:CombatLab.evaluate('armor', CombatLab.state.armor.values)
        }));
        await page.locator('[data-reset="armor"]').click();
        await page.locator('[data-step="armor"]').click();
        let duel = await duelSnapshot();
        assert(duel.time === 1 && duel.player === 2400 && duel.opponent === 2400, 'armor first second must damage both heroes simultaneously');
        assert((await page.locator('#armor-player-hit').textContent()).includes('600') &&
            (await page.locator('#armor-opponent-hit').textContent()).includes('600'), 'both heroes expose their damage taken');
        await page.locator('[data-play="armor"]').click();
        duel = await duelSnapshot();
        assert(duel.done && duel.time === 5 && duel.player === 0 && duel.opponent === 0 && duel.theory.winner === 'draw', 'equal armor ends in simultaneous defeat at five seconds');

        for (const [defense, ttk] of [[300, 9], [500, 13]]) {
            await setArmor('defense', defense);
            duel = await duelSnapshot();
            assert(duel.time === 0 && duel.player === 3000 && duel.opponent === 3000, 'armor change resets both heroes');
            assert(duel.theory.ttk === ttk && duel.theory.enemy_ttk === 5, 'higher defense changes theoretical kill time while enemy attack is fixed');
            const comparison = await page.locator('#armor-comparison').textContent();
            assert(comparison.includes('5') && comparison.includes(String(ttk)), 'comparison connects original and increased-defense kill times');
            await page.locator('[data-play="armor"]').click();
            duel = await duelSnapshot();
            assert(duel.done && duel.time === 5 && duel.records === 5 && duel.player === 0 && duel.opponent > 0,
                'actual duel must stop at player death, before theoretical kill time');
            compare(duel.opponent, Math.max(0, 3000 - 5 * duel.theory.damage), 'remaining opponent health after player dies');
            await page.evaluate(() => { const s=CombatLab.state.armor; CombatLab.advance('armor',s.values,s.journey); });
            assert((await duelSnapshot()).records === 5, 'dead player cannot keep attacking');
        }
        await setArmor('defense', 50);
        await page.locator('[data-play="armor"]').click();
        duel = await duelSnapshot();
        assert(duel.time === 4 && duel.player === 600 && duel.opponent === 0 && duel.theory.winner === 'player', 'lower enemy armor permits an actual four-second win');
        await setArmor('k', 125);
        await setArmor('defense', 500);
        duel = await duelSnapshot();
        assert(duel.theory.ttk === 15 && duel.theory.passed, 'valid K=125 must not be rejected by a hidden 14-hit target');
        assert((await page.locator('#armor-status').textContent()).startsWith('原题条件通过'), 'original curve constraints, not duel outcome, decide correctness');

        await page.locator('[data-reset="armor"]').click();
        await page.locator('#armor-animate').click();
        await page.waitForFunction(() => CombatLab.state.armor.journey.time >= 1);
        await page.locator('#armor-animate').click();
        const paused = (await duelSnapshot()).time;
        await page.waitForTimeout(1200); // More than one full automatic playback interval.
        assert((await duelSnapshot()).time === paused, 'pause stops automatic duel playback');
        await page.locator('#armor-animate').click();
        await setArmor('defense', 300);
        await page.waitForTimeout(1200);
        duel = await duelSnapshot();
        assert(duel.time === 0 && duel.player === 3000 && duel.opponent === 3000, 'changing parameters cancels old playback and resets the duel');
        await page.locator('[data-step="armor"]').click();
        await page.locator('#armor-restart').click();
        duel = await duelSnapshot();
        assert(duel.time === 0 && await page.locator('#armor-defense').inputValue() === '300', 'restart preserves the selected defense');

        await page.goto(url + '#rotation');
        await page.locator('[data-clear]').click();
        await page.locator('[data-action="S"]').click();
        assert((await page.locator('#rotation-error').textContent()).includes('需要3资源'), 'illegal action reason');
        assert(await page.evaluate(() => CombatLab.state.rotation.values.sequence.length) === 0, 'illegal action must not execute');
        for (const action of ['G','S','F','G','F','S','F','F']) await page.locator(`[data-action="${action}"]`).click();
        assert((await page.locator('#rotation-status').textContent()).startsWith('双重通过'), 'manual optimal schedule');
        await page.locator('[data-play="rotation"]').click();
        const replay = await page.evaluate(() => CombatLab.state.rotation.journey);
        assert(replay.time === 10 && replay.resource === 0 && replay.total === 1800 && replay.records.length === 8, 'closed repeatable cycle replay');

        await page.goto(url + '#prd');
        await page.locator('[data-preset="prd"]').click();
        const prd = await page.evaluate(() => {
            const s = CombatLab.state.prd, j = s.journey;
            j.random = () => .999999;
            for (let i=0;i<8;i++) CombatLab.advance('prd',s.values,j);
            const first={success:j.success,cycle:j.cycle,time:j.time};
            CombatLab.advance('prd',s.values,j);
            return {first, secondCycle:j.cycle, last:j.records.at(-1)};
        });
        assert(prd.first.success && prd.first.cycle === 8 && prd.first.time === 5, 'eighth attempt guarantee');
        assert(prd.secondCycle === 1 && prd.last.includes('11.89%'), 'PRD next cycle resets C');

        const random = await page.evaluate(() => {
            const v = {attack:200,crit:30};
            function play(seed) { const j=CombatLab.newJourney('equipment',v,seed); while(!j.done)CombatLab.advance('equipment',v,j);return j.records; }
            const a=play(123),b=play(123),c=play(124);
            const forced=CombatLab.newJourney('equipment',v,1);forced.random=()=>.4;CombatLab.advance('equipment',v,forced);
            return {same:JSON.stringify(a)===JSON.stringify(b),different:JSON.stringify(a)!==JSON.stringify(c),a:forced.totalA,b:forced.totalB};
        });
        assert(random.same && random.different && random.a === 1200 && random.b === 2000, 'seed and shared random comparison');
        await page.goto(url + '#equipment');
        await page.locator('[data-preset="equipment"]').click();
        const status = await page.locator('#equipment-status').textContent();
        await page.locator('[data-play="equipment"]').click();
        await page.locator('[data-sample="equipment"]').click();
        assert(await page.locator('#equipment-status').textContent() === status, 'sample cannot change theory acceptance');
        assert(await page.locator('#equipment-history li').textContent() === '尚无记录', 'new sample clears playback');

        const nojs = await browser.newContext({javaScriptEnabled:false, viewport:{width:320,height:900}});
        const staticPage = await nojs.newPage();
        for (const mode of modes) {
            await staticPage.goto(url + '#' + mode);
            assert(await staticPage.locator('#' + mode).isVisible(), mode + ' no-script mode');
            assert(await staticPage.locator(`#${mode} button`).first().isDisabled(), mode + ' no-script button');
            assert((await staticPage.locator(`#${mode}-primary`).textContent()).length > 0, mode + ' no-script value');
            const geometry = await staticPage.evaluate(mode => {
                const svg=document.querySelector('#'+mode+' svg'),box=svg.viewBox.baseVal;
                const texts=[...svg.querySelectorAll('text')];
                return {overflow:document.documentElement.scrollWidth > innerWidth,
                    font:Math.min(...texts.map(e => parseFloat(getComputedStyle(e).fontSize)*e.getScreenCTM().a)),
                    clipped:texts.filter(e=>{const b=e.getBBox();return b.x<-.5||b.y<-.5||b.x+b.width>box.width+.5||b.y+b.height>box.height+.5;}).map(e=>e.textContent)};
            },mode);
            assert(!geometry.overflow && geometry.font >= 11 && geometry.clipped.length===0, mode + ' no-script readability: ' + JSON.stringify(geometry));
        }
        await staticPage.locator('[href="#armor"]').click();
        assert(await staticPage.locator('#armor').isVisible(), 'no-script navigation');
        await nojs.close();

        await page.goto(url+'#diagnosis');
        await page.locator('[data-reset="diagnosis"]').click();
        await page.locator('[data-step="diagnosis"]').click(); // t=0, initial skill spends 30.
        await page.locator('[data-step="diagnosis"]').click(); // t=1.
        let waiting=await page.locator('#diagnosis-history li').last().textContent();
        assert(waiting.includes('CD剩余9.00秒')&&waiting.includes('资源缺27.90')&&waiting.includes('冷却未完且资源不足'),'t=1 must expose both current blockers: '+waiting);
        for(let n=2;n<=10;n++)await page.locator('[data-step="diagnosis"]').click();
        waiting=await page.locator('#diagnosis-journey').textContent();
        assert(waiting.includes('CD剩余0.00秒')&&waiting.includes('资源缺9.00')&&waiting.includes('资源不足'),'t=10 must expose only resource bottleneck: '+waiting);
        await page.locator('[data-play="diagnosis"]').click();
        assert((await page.locator('#diagnosis-history li').last().textContent()).includes('死亡，不再等待'),'death stops waiting interpretation');

        if (process.env.CHAPTER1_LAB_SKIP_EMBEDDED !== '1') {
            for (const js of [true,false]) for (const width of [1280,375,320]) {
                const context = await browser.newContext({javaScriptEnabled:js,viewport:{width,height:900}});
                const p = await context.newPage();
                await p.route('https://**/*', route => route.abort());
                await p.goto(base + '/html/chapter1.html');
                const frames = p.locator('.combat-tuning-lab iframe');
                assert(await frames.count() === 8, 'eight embedded labs');
                for (let i=0;i<8;i++) { await frames.nth(i).scrollIntoViewIfNeeded(); await frames.nth(i).contentFrame().locator('.lab').waitFor(); }
                if (js) {
                    const armor = p.locator('.combat-tuning-lab[data-mode="armor"] iframe').contentFrame();
                    await armor.locator('#armor-defense').evaluate(element => { element.value = 500; element.dispatchEvent(new Event('input', {bubbles:true})); });
                    await armor.locator('[data-play="armor"]').click();
                    await armor.locator('#armor-math').evaluate(element => element.open = true);
                    await armor.locator('#armor .history').evaluate(element => element.open = true);
                    await p.waitForTimeout(200);
                }
                const geometry = await p.evaluate(() => [...document.querySelectorAll('.combat-tuning-lab iframe')].map(frame => {
                    const doc=frame.contentDocument,win=frame.contentWindow,style=win.getComputedStyle(doc.body);
                    const mode=doc.getElementById(win.location.hash.slice(1));
                    return {mode:mode.id,height:frame.clientHeight,content:doc.querySelector('.lab').getBoundingClientRect().height+parseFloat(style.paddingTop)+parseFloat(style.paddingBottom),
                        width:doc.documentElement.clientWidth,scroll:doc.documentElement.scrollWidth,
                        font:Math.min(...[...mode.querySelectorAll('svg text')].filter(e=>e.getBoundingClientRect().width>0).map(e=>parseFloat(win.getComputedStyle(e).fontSize)*e.getScreenCTM().a))};
                }));
                for (const g of geometry) {
                    assert(g.height+2 >= g.content && g.scroll <= g.width && g.font >= 11, `${width}/${js} embedded clipping/font ${JSON.stringify(g)}`);
                    if (js) assert(g.height <= Math.max(620,g.content)+20, `${width} iframe excess space ${JSON.stringify(g)}`);
                }
                assert(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), width + ' chapter overflow');
                await context.close();
            }
        }
        assert(errors.length === 0, errors.join('\n'));
        console.log(`Chapter 1 combat lab: ${cases.length} Python/JS cases, eight tasks, two-hero armor duel, theoretical/actual kill time, playback pause/reset, keyboard, seeds, PRD reset, rotation replay, 320/375/1280 and no-script checks passed. ` + (process.env.CHAPTER1_LAB_SKIP_EMBEDDED === '1' ? 'Embedded explicitly skipped.' : 'Embedded passed.'));
    } finally {
        await browser.close();
        await new Promise(resolve => server.close(resolve));
    }
}
main().catch(error => {console.error(error);process.exitCode=1;});
