'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const root = path.resolve(__dirname, '..');

function playwright() {
    const roots = [process.env.WORKSPACE_NODE_MODULES, path.join(root, 'node_modules')];
    const runtimes = path.join(os.homedir(), '.cache/codex-runtimes');
    if (fs.existsSync(runtimes)) {
        for (const runtime of fs.readdirSync(runtimes)) roots.push(path.join(runtimes, runtime, 'dependencies/node/node_modules'));
    }
    for (const candidate of roots.filter(Boolean)) {
        if (fs.existsSync(path.join(candidate, 'playwright'))) return require(path.join(candidate, 'playwright'));
    }
    throw Error('Playwright is required; set WORKSPACE_NODE_MODULES.');
}
const {chromium} = playwright();
const url = pathToFileURL(path.join(root, 'html/chapter2.html')).href + '#exercise-1';
const lab = (page, i) => page.locator(`[data-growth="${i}"]`);
const action = (panel, name) => panel.locator(`[data-do="${name}"]`);
const frame = panel => panel.locator('.g-frame').innerText();
const scrub = panel => panel.locator('.g-scrub input');

async function open(browser, options, errors) {
    const page = await browser.newPage(options);
    page.setDefaultTimeout(5000);
    page.on('pageerror', error => errors.push(error.message));
    await page.route('https://**/*', route => route.abort());
    await page.goto(pathToFileURL(path.join(root, 'html/index.html')).href);
    await page.locator('main a[href="chapter2.html#exercise-1"]').click();
    await page.waitForURL(url);
    assert.equal(await page.locator('#sidebar a.tree-link[href^="chapter"]').count(), 17);
    assert.equal(await page.locator('main article .growth-lab').count(), 8);
    assert.equal(await page.locator('main article details .growth-example').count(), 8);
    assert.equal(await page.locator('main article details[open], main article details .formula-chart, .growth-lab iframe').count(), 0);
    assert.equal(await page.locator('main article .growth-example:visible').count(),0,'presets stay inside folded answers');
    const anchor = await page.locator('#exercise-1').boundingBox();
    assert(anchor && anchor.y >= -1 && anchor.y < page.viewportSize().height, 'book opens at the first exercise');
    return page;
}

async function fits(page) {
    const result = await page.evaluate(() => ({
        width: innerWidth, page: document.documentElement.scrollWidth,
        overflow: [...document.querySelectorAll('.growth-lab,.g-chart,.g-quiz,.g-player')]
            .filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.closest('.growth-lab').dataset.growth + ' ' + e.className)
    }));
    assert(result.page <= result.width && !result.overflow.length, JSON.stringify(result));
}

async function desktop(page) {
    for (let n = 1; n <= 8; n++) {
        const panel = lab(page,n);
        assert(await panel.evaluate((el, n) => {
            const before = (a,b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
            return before(document.getElementById('exercise-'+n),el) && before(el,document.querySelector('[data-example="'+n+'"]'));
        }, n), 'inline order '+n);
        assert.equal(await panel.locator('.g-chart:visible').count(),2,'both figures accessible before guessing '+n);
        assert.equal(await panel.locator('.g-stats strong:visible,.g-reading:visible,.g-verdict :visible').count(),0,'hidden readings '+n);
        assert.equal(await panel.locator('.g-quiz input').evaluateAll(inputs => inputs.length > 0 && inputs.every(el=>!el.value)), true);
        assert.equal(await scrub(panel).inputValue(), '0');
    }
    await fits(page);
    const one=lab(page,1), two=lab(page,2);
    assert.doesNotMatch(await two.innerText(),/2119/,'the final attack should not appear on initial axes or labels');
    assert.doesNotMatch(await lab(page,3).innerText(),/117700|7300/,'initial and reference scores remain hidden');
    await action(one,'read').click();
    assert.match(await one.locator('.g-stats').innerText(),/38\s*天/);
    await action(one,'read').click();
    assert(!await one.locator('.g-stats').isVisible(),'estimates can be retried with readings hidden');
    const first=one.locator('[data-guess="0"]'), second=one.locator('[data-guess="1"]');
    const submit=one.locator('button[type="submit"]');
    await second.fill('35');
    await submit.click();
    assert.equal(await second.getAttribute('aria-invalid'),'true');
    assert.notEqual(await first.getAttribute('aria-invalid'),'true','empty cell not penalized');
    assert(!(await one.locator('.g-feedback').innerText()).includes('38'),'hint must not disclose the correct result');
    await second.fill('38');
    await submit.click();
    assert.equal(await second.getAttribute('aria-invalid'),'false');
    const days=one.locator('.g-chart').last();
    const timeline=days.locator('.g-plot');
    await timeline.focus();
    await page.keyboard.press('End');
    assert.match(await days.locator('figcaption').innerText(),/游戏天数 38 · 玩家等级 50/);
    await action(one,'play').click();
    assert.match(await frame(one),/第\s*38\s*天.*50\s*级/);
    await action(one,'rewind').click();
    await action(one,'step').click();
    const dayOne=await frame(one);
    assert.match(dayOne,/第\s*1\s*天/);
    assert.equal(await timeline.getAttribute('aria-valuenow'),'1');

    const level=two.locator('[data-key="level"]');
    await scrub(two).focus();
    for(let i=0; i<18; i++)await page.keyboard.press('ArrowRight');
    assert.equal(await level.inputValue(),'19');
    await action(two,'step').click();
    assert.equal(await level.inputValue(),'20');
    assert.match(await frame(two),/第 1 次突破再加 50 点/);
    assert.match(await two.locator('.g-chart').last().locator('h6').innerText(),/20 级/);
    assert.equal(await two.locator('.g-plot').getAttribute('aria-valuenow'),'20');
    await level.focus();
    await page.keyboard.press('End');
    assert.equal(await level.inputValue(),'60');
    assert.equal(await scrub(two).inputValue(),'59');
    await action(two,'play').click();
    assert.match(await frame(two),/2119/);
    assert.equal(await frame(one),dayOne,'exercise 2 cannot reset exercise 1');
    assert.equal(await second.inputValue(),'38');
    await one.locator('[data-key="base"]').focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await scrub(one).inputValue(),'0');
    assert.equal(await second.inputValue(),'38','tuning preserves estimates');
    assert.equal(await second.getAttribute('aria-invalid'),null,'stale grade was cleared');
    assert.equal(await scrub(two).inputValue(),'59','second playback still complete');
    const figure=one.locator('.g-chart').first();
    const plot=figure.locator('.g-plot');
    await plot.focus();
    const reading=await figure.locator('figcaption').innerText();
    await page.keyboard.press('ArrowRight');
    assert.notEqual(await figure.locator('figcaption').innerText(),reading,'keyboard moves graph cursor');
    await plot.hover({position:{x:85,y:50}});
    assert.notEqual(await figure.locator('figcaption').innerText(),reading,'pointer can inspect another level');
    assert.equal(await page.locator('main article details[open]').count(),0,'no exercise requires opening an answer');
    const cap=lab(page,5).locator('select[data-key="limit"]');
    await cap.selectOption('1');
    await action(lab(page,5),'check').click();
    assert(await lab(page,5).locator('.g-verdict .g-fail').count()>0,'early cap prevents continued growth');
    await action(lab(page,5),'reset').click();
    assert.equal(await lab(page,5).locator('.g-verdict :visible').count(),0);
    assert.equal(await cap.inputValue(),'0');
    const materials=lab(page,4);
    const firstCost=materials.locator('[data-cost="first"]');
    assert.equal(await firstCost.innerText(),'40');
    await materials.locator('[data-key="first"]').focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await firstCost.innerText(),'50','table follows material cost slider');
    await action(materials,'reset').click();
    assert.equal(await firstCost.innerText(),'40');

    for(const n of [3,4,5,6,7,8]){
        const panel=lab(page,n);
        await action(panel,'step').click();
        assert.doesNotMatch(await panel.locator('figcaption').first().innerText(),/悬浮/,'chart follows playback '+n);
        await action(panel,'rewind').click();
        assert.match(await panel.locator('figcaption').first().innerText(),/悬浮/,'rewind hides readings '+n);
    }

    for (let n = 1; n <= 8; n++) {
        const panel=lab(page,n);
        const example=page.locator(`.growth-example[data-example="${n}"]`);
        const summary=example.locator('xpath=ancestor::details').locator('summary');
        const previous=await frame(panel);
        await summary.click();
        assert.equal(await frame(panel),previous,'revealing reference does not overwrite attempt '+n);
        await example.click();
        if (await example.isVisible()) await summary.click();
        assert.equal(await panel.locator('.g-verdict .g-pass:visible, .g-verdict .g-fail:visible').count(),0,'no automatic verdict '+n);
        await action(panel,'check').click();
        assert(await panel.locator('.g-verdict .g-pass:visible').count() > 0,'preset criteria '+n);
        assert.equal(await panel.locator('.g-verdict .g-fail').count(),0,'example meets criteria '+n);
        await action(panel,'play').click();
        assert.equal(await scrub(panel).inputValue(),await scrub(panel).getAttribute('max'),'full replay '+n);
        if(n===1) assert.match(await frame(panel),/第\s*30\s*天.*50\s*级/);
        if(n===4) assert.match(await frame(panel),/第\s*48\s*天.*第\s*5\s*次/);
    }
    await fits(page);
}

async function mobile(page) {
    await fits(page);
    const one=lab(page,1),two=lab(page,2);
    const plot=one.locator('.g-chart').first();
    const initial=await plot.locator('figcaption').innerText();
    await plot.locator('.g-plot').tap();
    assert.notEqual(await plot.locator('figcaption').innerText(),initial,'touch explores line chart');
    await action(one,'step').tap();
    assert.equal(await scrub(one).inputValue(),'1');
    const bars=two.locator('.g-chart').last();
    const hidden=await bars.locator('figcaption').innerText();
    await bars.locator('[data-bar="0"]').tap();
    assert.notEqual(await bars.locator('figcaption').innerText(),hidden,'touch explores bar chart');
    await two.locator('[data-guess="2"]').fill('2119');
    await two.locator('button[type="submit"]').tap();
    assert.equal(await two.locator('[data-guess="2"]').getAttribute('aria-invalid'),'false');
    for (let n=1;n<=8;n++) {
        const panel=lab(page,n);
        await action(panel,'play').tap();
        await action(panel,'check').tap();
    }
    await fits(page);
    assert.equal(await page.locator('main article details[open]').count(),0);
    await page.setViewportSize({width:320,height:800});
    await fits(page);
}

async function main() {
    const chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const browser=await chromium.launch({headless:true, executablePath:process.env.CHROME_PATH || (fs.existsSync(chrome)?chrome:undefined)});
    const errors=[];
    try {
        const wide=await open(browser,{viewport:{width:1280,height:900}},errors);
        await desktop(wide);
        await wide.close();
        const touch=await open(browser,{viewport:{width:375,height:812},isMobile:true,hasTouch:true},errors);
        await mobile(touch);
        await touch.close();
        const fallback=await open(browser,{viewport:{width:320,height:800},javaScriptEnabled:false},errors);
        assert.equal(await fallback.locator('.growth-lab .g-chart:visible').count(),16);
        assert.equal(await fallback.locator('.growth-lab :enabled').count(),0);
        await fits(fallback);
        assert.deepEqual(errors,[]);
        console.log('Chapter 2 browser: eight inline dual charts, partial guesses, playback, presets, keyboard, touch, 320/375/1280 and offline fallback passed.');
    } finally {
        await browser.close();
    }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
