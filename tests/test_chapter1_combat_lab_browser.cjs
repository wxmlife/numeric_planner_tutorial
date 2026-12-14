const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const http = require('node:http');
const {spawnSync} = require('node:child_process');
const {pathToFileURL} = require('node:url');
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

async function checkChapter(page, modes) {
    const state = await page.evaluate(modes => {
        const chapters = [...document.querySelectorAll('#sidebar .tree-link')].map(a => a.getAttribute('href'))
            .filter(href => /^chapter\d+\.html$/.test(href));
        const answers = [...document.querySelectorAll('main > article details')]
            .filter(d => !d.closest('.combat-tuning-lab') && d.querySelector('summary')?.textContent.trim() === '参考答案');
        const before = (a, b) => !!(a && b && (a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING));
        return {
            chapters,
            answers:answers.length, open:answers.filter(a => a.open).length,
            charts:document.querySelectorAll('main > article .formula-chart').length,
            labs:document.querySelectorAll('main > article .combat-tuning-lab').length,
            detached:document.querySelectorAll('.combat-tuning-lab iframe, .combat-tuning-lab .tabs, [href*="combat-tuning-lab.html"]').length,
            placeholders:/@@(?:NAV|SECTIONS|CONFIG)@@/.test(document.body.innerText),
            exercises:modes.map((mode, i) => {
                const anchor = document.getElementById('exercise-' + (i + 1));
                const lab = document.querySelector('.combat-tuning-lab[data-mode="' + mode + '"]');
                const controls = document.getElementById(mode);
                return before(anchor, lab) && lab.contains(controls) && !!controls.querySelector('button') &&
                    !!controls.querySelector('#'+mode+'-chart') && before(lab, answers[i]) &&
                    !!controls.querySelector(mode==='armor'?'#armor-reduction-chart':'#'+mode+'-comparison') &&
                    !answers[i].querySelector('.formula-chart, iframe, svg') && !lab.querySelector('[data-preset]') &&
                    !!answers[i].querySelector('[data-preset="'+mode+'"]') &&
                    (i === modes.length - 1 || before(answers[i], document.getElementById('exercise-' + (i + 2))));
            })
        };
    }, modes);
    compare(state.chapters, Array.from({length:17}, (_, i) => 'chapter' + (i + 1) + '.html'), 'book chapters');
    assert(state.answers === 8 && !state.open && state.charts === 21 && state.labs === 8 && !state.detached &&
        !state.placeholders && state.exercises.every(Boolean), 'question → inline lab → collapsed answer: ' + JSON.stringify(state));
}

async function checkEntry(page, entry, chapter, anchor) {
    await page.goto(entry);
    const expected = new URL(chapter);
    await page.waitForURL(u => u.protocol === expected.protocol && u.host === expected.host &&
        u.pathname === expected.pathname && u.hash === anchor);
    await page.waitForFunction(anchor => {
        const question = document.querySelector(anchor);
        if (!question) return false;
        const rect = question.getBoundingClientRect();
        return scrollY > 0 && rect.top >= -1 && rect.top < innerHeight && !!window.CombatLab;
    }, anchor, {timeout:5000});
    assert(await page.locator('#sidebar .tree-link[href="chapter17.html"]').count() === 1, entry + ' must preserve the book');
    assert(!/@@(?:NAV|SECTIONS|CONFIG)@@/.test(await page.locator('body').innerText()), entry + ' unresolved template');
}

async function chooseExercise(page, chapter, number) {
    const hash = '#exercise-' + number;
    await page.locator('main a[href="chapter1.html' + hash + '"]').click();
    await page.waitForURL(chapter + hash);
    const box = await page.locator(hash).boundingBox();
    assert(box && box.y >= -1 && box.y < page.viewportSize().height, 'exercise shortcut must land on question ' + number);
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
    const url = base + '/html/chapter1.html';
    const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const browser = await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || (fs.existsSync(chrome) ? chrome : undefined)});
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.route('https://**/*', route => route.abort());
    const modes = ['damage','equipment','cooldown','weights','armor','prd','rotation','diagnosis'];
    try {
        await page.goto(base + '/html/index.html');
        await page.locator('#sidebar .tree-link[href="chapter1.html"]').click();
        await page.waitForURL(url);
        await checkChapter(page, modes);
        const loadExample = async mode => {
            const example = page.locator(`[data-preset="${mode}"]`);
            const answer = example.locator('xpath=ancestor::details');
            await answer.locator('summary').click();
            await example.click();
            await answer.locator('summary').click();
            await page.locator(`[data-check="${mode}"]`).click();
        };
        for (const mode of modes) {
            for (const selector of ['#'+mode+'-chart',mode==='armor'?'#armor-reduction-chart':'#'+mode+'-comparison']) {
                assert(await page.locator(selector).isVisible(),mode+' can study both charts before opening the answer');
            }
            assert(!await page.locator('#'+mode+'-primary').isVisible(),mode+' keeps the initial estimate private');
            assert(!await page.locator('#'+mode+'-status').isVisible(),mode+' does not grade before checking');
        }
        assert(await page.locator('#prd-c').inputValue() === '8', 'PRD starts away from the solution');
        assert(!/125≤K|11.8935|1800%/.test(await page.locator('article').innerText().then(t=>t.split('题目5：').pop())), 'no exact K range, C or optimum leak');
        const tiers = [0,500,1000,2000];
        const sheet=page.locator('#damage-worksheet');
        const submit=sheet.locator('button');
        const field=sheet.locator('[data-def="500"][data-method="multiplicative"]');
        await field.fill('166');
        await submit.click();
        assert(await field.getAttribute('aria-invalid')==='true' && !(await sheet.innerText()).includes('166.67'),
            'a partial attempt gets a hint without a solved value');
        await field.fill('166.67');
        await submit.click();
        assert(await sheet.locator('[aria-invalid=false]').count()===1 && await sheet.locator('[aria-invalid=true]').count()===0,
            'unanswered cells are not errors');
        assert(!await page.locator('#damage-primary').isVisible(),'checking a guess does not reveal the readings');
        for (const defense of tiers) {
            const button = page.locator(`[data-tier="${defense}"]`);
            await button.focus();
            assert((await page.locator('#damage-probe').textContent()).includes('防御 '+defense+' ·'), 'keyboard probe '+defense);
            await page.keyboard.press('Enter');
            for (const model of [0,1]) {
                await page.locator('#damage-model').selectOption(String(model));
                const value = model ? 100000/(100+defense) : Math.max(1000-defense,100);
                assert(await page.locator('#damage-primary').textContent() === value.toFixed(2), 'damage reading');
                await page.locator('[data-play=damage]').click();
                const played=await page.evaluate(()=>{const j=CombatLab.state.damage.journey;return [j.hits,j.hp];});
                compare(played,[Math.ceil(1000/value-1e-10),0], 'tier replay '+defense+'/'+model);
            }
        }
        await page.locator('[data-tier="500"]').hover();
        assert((await page.locator('#damage-probe').textContent()).includes('166.67'), 'probe shows only the inspected pair');
        assert(await page.evaluate(()=>CombatLab.state.damage.journey.hits===21 && CombatLab.state.damage.values.defense===2000), 'hover cannot reset a replay');
        await page.locator('[data-reset=damage]').click();
        assert(await field.inputValue()==='166.67','changing the simulation preserves the draft');
        for (const defense of tiers) {
            for (const method of ['protected','multiplicative']) {
                const value=method==='protected'?Math.max(100,1000-defense):100000/(100+defense);
                await sheet.locator(`[data-def="${defense}"][data-method="${method}"]`).fill(value.toFixed(2));
            }
        }
        await submit.click();
        assert(await sheet.locator('[aria-invalid=false]').count()===8, 'all original tiers verified before opening an answer');
        assert(!await page.locator('#damage-primary').isVisible(),'reset returns to estimating');
        assert(await page.locator('main > article > details[open]').count()===0,'all four tiers without opening an answer');
        for (const [mode,control,value,selector,expected] of [
            ['equipment','crit',26,'[data-bar=b] strong','1560'],
            ['cooldown','cdr',0,'.explore-casts','1020'],
            ['weights','attack_points',0,'[data-bar=expected] strong','1400'],
            ['prd','c',20,'[data-bar="6"] strong','不会到达'],
            ['diagnosis','regen',30,'[data-bar=dps] strong','95.5']
        ]) {
            await page.locator('#'+mode+'-'+control).evaluate((el,v)=>{el.value=v;el.dispatchEvent(new Event('input'));},value);
            const output=page.locator('#'+mode+'-comparison '+selector);
            assert(await output.isVisible() && (await output.textContent()).includes(expected),mode+' second chart follows controls');
            await page.locator('[data-reset="'+mode+'"]').click();
        }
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
                const otherExercises = () => page.evaluate(mode => JSON.stringify(Object.entries(CombatLab.state)
                    .filter(([key]) => key !== mode)), mode);
                const previous = await otherExercises();
                await loadExample(mode);
                assert((await page.locator(`#${mode}-status`).textContent()).startsWith(mode === 'armor' ? '原题条件通过' : '两项都符合'), mode + ' preset');
                await page.locator(`[data-step="${mode}"]`).click();
                assert(await page.locator(`#${mode}-history li`).count() === 1, mode + ' first step');
                await page.locator(`[data-play="${mode}"]`).click();
                await page.locator(`#${mode} .history summary`).click();
                if (mode === 'armor') {
                    // Wait for the live armor graph to match the current viewport.
                    await page.waitForFunction(() => {
                        const svg = document.getElementById('armor-reduction-chart');
                        return Math.abs(svg.viewBox.baseVal.width - svg.getBoundingClientRect().width) < 1;
                    }, null, {timeout:3000});
                }
                assert(previous === await otherExercises(), `${mode} must not change the other seven exercises`);
                const geometry = await page.evaluate(mode => {
                    const section = document.getElementById(mode);
                    const lab = section.closest('.combat-tuning-lab');
                    return {
                        width:innerWidth, scroll:document.documentElement.scrollWidth,
                        height:lab.getBoundingClientRect().height,
                        overflow:lab.scrollWidth > lab.clientWidth + 1 || lab.scrollHeight > lab.clientHeight + 1,
                        small:[...section.querySelectorAll('button,input,select')].filter(e => e.getBoundingClientRect().height < 44).length,
                        font:Math.min(...[...section.querySelectorAll('svg text')].filter(e => e.getBoundingClientRect().width > 0).map(e => parseFloat(getComputedStyle(e).fontSize) * e.getScreenCTM().a)),
                        history:section.querySelector('.history ol').clientHeight,
                        meters:section.querySelectorAll('[role="progressbar"]').length
                    };
                }, mode);
                assert(!geometry.overflow && geometry.scroll <= width, `${mode}/${width} inline overflow: ${JSON.stringify(geometry)}`);
                assert(geometry.height < (mode === 'armor' ? 3500 : 2350), `${mode}/${width} too tall: ${JSON.stringify(geometry)}`);
                assert(geometry.small === 0 && geometry.font >= 11 && geometry.history <= 170 && geometry.meters === 2, `${mode}/${width} readability: ${JSON.stringify(geometry)}`);
                if (['rotation','diagnosis','equipment','armor'].includes(mode)) await page.locator('#' + mode).screenshot({path:`/tmp/chapter1-lab-${mode}-${width}.png`});
                await page.locator(`#${mode} .history summary`).click();

            }
        }

        await loadExample('damage');
        await page.locator('#damage-floor').focus();
        await page.keyboard.press('ArrowLeft');
        assert(await page.locator('#damage-floor').inputValue() === '9', 'keyboard range');
        await page.locator('#damage-floor').evaluate(e => { e.value = 8; e.dispatchEvent(new Event('input', {bubbles:true})); });
        assert(await page.locator('[data-tier="2000"] .damage-columns span').first().evaluate(el=>el.style.height)==='8%', 'floor updates the bar');
        assert((await page.locator('#damage-chart .series-0').getAttribute('points')).endsWith(',140.72'), 'floor updates the line');
        assert((await page.locator('#damage-design-guard').getAttribute('class')).includes('pass'), '8% damage design passes');
        assert((await page.locator('#damage-player-guard').getAttribute('class')).includes('fail'), '8% damage hit count fails');
        assert(await page.locator('#damage-history li').textContent() === '尚无记录', 'parameter change must reset');

        await page.locator('[data-step="damage"]').click();
        const firstRecord = await page.locator('#damage-history li').textContent();
        assert(firstRecord !== '尚无记录', 'damage replay starts in chapter');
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

        assert(await page.locator('#damage-floor').inputValue() === '8' &&
            await page.locator('#damage-history li').textContent() === firstRecord, 'duel changes must preserve the first exercise');
        assert(page.url() === url && page.context().pages().length === 1, 'playback should not leave the chapter or open a tab');
        await chooseExercise(page, url, 1);
        await chooseExercise(page, url, 5);
        assert(await page.locator('#damage-floor').inputValue() === '8' &&
            await page.locator('#armor-defense').inputValue() === '300', 'question shortcuts must retain the current attempts');
        await page.locator('[data-clear]').click();
        await page.locator('[data-action="S"]').click();
        assert((await page.locator('#rotation-error').textContent()).includes('需要3资源'), 'illegal action reason');
        assert(await page.evaluate(() => CombatLab.state.rotation.values.sequence.length) === 0, 'illegal action must not execute');
        for (const action of ['G','S','F','G','F','S','F','F']) await page.locator(`[data-action="${action}"]`).click();
        assert(await page.locator('#rotation-comparison [data-move]').count()===8,'manual rotation timeline');
        assert((await page.locator('#rotation-status').textContent()).startsWith('两项都符合'), 'manual optimal schedule');
        await page.locator('[data-play="rotation"]').click();
        const replay = await page.evaluate(() => CombatLab.state.rotation.journey);
        assert(replay.time === 10 && replay.resource === 0 && replay.total === 1800 && replay.records.length === 8, 'closed repeatable cycle replay');

        await loadExample('prd');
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
        await loadExample('equipment');
        const status = await page.locator('#equipment-status').textContent();
        await page.locator('[data-play="equipment"]').click();
        await page.locator('[data-sample="equipment"]').click();
        assert(await page.locator('#equipment-status').textContent() === status, 'sample cannot change theory acceptance');
        assert(await page.locator('#equipment-history li').textContent() === '尚无记录', 'new sample clears playback');

        const nojs = await browser.newContext({javaScriptEnabled:false});
        const staticPage = await nojs.newPage();
        await staticPage.route('https://**/*', route => route.abort());
        await staticPage.goto(url + '#exercise-5');
        await checkChapter(staticPage, modes);
        await chooseExercise(staticPage, url, 7);
        for (const width of [1280, 375, 320]) {
            await staticPage.setViewportSize({width, height:900});
            for (const mode of modes) {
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
                assert(!geometry.overflow && geometry.font >= 11 && geometry.clipped.length===0, mode + '/' + width + ' no-script readability: ' + JSON.stringify(geometry));
            }
        }
        await nojs.close();

        const mobile = await browser.newPage({viewport:{width:375,height:812},isMobile:true,hasTouch:true});
        await mobile.route('https://**/*', route => route.abort());
        await mobile.goto(url+'#exercise-1');
        await mobile.locator('[data-tier="1000"]').tap();
        assert(await mobile.locator('#damage-probe').isVisible() &&
            (await mobile.locator('#damage-probe').textContent()).includes('90.91'), 'tap previews the correct pair');
        await mobile.locator('[data-play="damage"]').tap();
        assert(await mobile.evaluate(()=>CombatLab.state.damage.journey.hits===10), 'touch replay uses the selected tier');
        await mobile.locator('[data-tier="0"]').tap();
        assert(await mobile.evaluate(()=>CombatLab.state.damage.journey.hits===0 && CombatLab.state.damage.values.defense===0),
            'tapping another tier resets the trial with the new defense');
        await mobile.locator('#damage-worksheet input').first().fill('1000');
        await mobile.locator('#damage-worksheet button').tap();
        assert((await mobile.locator('#damage-feedback').innerText()).includes('答对 1 格') &&
            await mobile.locator('main > article > details[open]').count()===0, 'touch worksheet checks guesses without opening answers');
        await mobile.close();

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

        // A learner can review the matching answer directly below a completed exercise.
        const answers = page.locator('main > article details').filter({has:page.locator('summary', {hasText:/^参考答案$/})});
        await answers.nth(4).locator('summary').click();
        assert(await answers.nth(4).locator('iframe,svg').count()===0 && await page.locator('#armor-reduction-chart').isVisible(), 'both graphs stay with the experiment');
        assert(await page.locator('#armor-defense').inputValue() === '300', 'answer must not reset duel controls');
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'open answer should fit mobile width');
        await answers.nth(4).locator('summary').click();

        // Old bookmarks and the previously exposed template must land back in the full book.
        await page.setViewportSize({width:1280, height:900});
        const oldLab = 'assets/formula-charts/chapter1/combat-tuning-lab.html';
        const template = 'tools/chapter1_combat_lab_template.html';
        const file = relative => pathToFileURL(path.join(root, relative)).href;
        for (const address of [relative => base + '/' + relative, file]) {
            const chapter = address('html/chapter1.html');
            await checkEntry(page, address(template), chapter, '#_3');
            await chooseExercise(page, chapter, 5);
            await checkEntry(page, address(template) + '#armor', chapter, '#exercise-5');
            await checkEntry(page, address(oldLab) + '#armor', chapter, '#exercise-5');
            await checkEntry(page, address('html/' + oldLab) + '?v=eb51a96#armor', chapter, '#exercise-5');
            await checkChapter(page, modes);
            await page.locator('[data-defense="500"]').click();
            await page.locator('[data-play="armor"]').click();
            const result = await duelSnapshot();
            assert(result.theory.ttk === 13 && result.done && result.time === 5, chapter + ' duel should run inline after redirect');
            await page.locator('#sidebar .tree-link[href="chapter2.html"]').click();
            await page.waitForURL(address('html/chapter2.html'));
            await page.locator('#sidebar .tree-link[href="chapter1.html"]').click();
            await page.waitForURL(chapter);
            await checkChapter(page, modes);
        }
        assert(errors.length === 0, errors.join('\n'));
        console.log(`Chapter 1: ${cases.length} Python/JS cases, eight inline exercises with independent state, duel timing and replay, keyboard, seeds, PRD reset, rotation, 320/375/1280, static charts, 17-chapter navigation and file/HTTP redirects passed.`);
    } finally {
        await browser.close();
        await new Promise(resolve => server.close(resolve));
    }
}
main().catch(error => {console.error(error);process.exitCode=1;});
