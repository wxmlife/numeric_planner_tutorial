const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const http = require('node:http');
const { spawnSync } = require('node:child_process');

const repoRoot = path.resolve(__dirname, '..');

function loadPlaywright() {
    const roots = [process.env.WORKSPACE_NODE_MODULES, path.join(repoRoot, 'node_modules')];
    const runtimeRoot = path.join(os.homedir(), '.cache', 'codex-runtimes');
    if (fs.existsSync(runtimeRoot)) {
        for (const runtime of fs.readdirSync(runtimeRoot)) {
            roots.push(path.join(runtimeRoot, runtime, 'dependencies', 'node', 'node_modules'));
        }
    }
    for (const root of roots.filter(Boolean)) {
        try { return require(path.join(root, 'playwright')); }
        catch (error) { if (error.code !== 'MODULE_NOT_FOUND') throw error; }
    }
    throw new Error('Playwright is required; set WORKSPACE_NODE_MODULES when using the bundled runtime.');
}

function assert(condition, message) { if (!condition) throw new Error(message); }

function startServer(root, entry = 'economy-tuning-lab.html') {
    const contentTypes = {
        '.css': 'text/css; charset=utf-8',
        '.html': 'text/html; charset=utf-8',
        '.js': 'text/javascript; charset=utf-8',
        '.svg': 'image/svg+xml; charset=utf-8',
    };
    const server = http.createServer((request, response) => {
        const requested = path.resolve(root, `.${decodeURIComponent(new URL(request.url, 'http://127.0.0.1').pathname)}`);
        if (requested !== root && !requested.startsWith(`${root}${path.sep}`)) return response.writeHead(403).end();
        fs.readFile(requested, (error, body) => {
            if (error) return response.writeHead(404).end(error.message);
            response.writeHead(200, { 'Content-Type': contentTypes[path.extname(requested)] || 'application/octet-stream' });
            response.end(body);
        });
    });
    return new Promise((resolve, reject) => {
        server.once('error', reject);
        server.listen(0, '127.0.0.1', () => {
            const baseUrl = `http://127.0.0.1:${server.address().port}`;
            resolve({ server, baseUrl, url: `${baseUrl}/${entry}` });
        });
    });
}

async function assertEmbeddedLabs(browser, baseUrl) {
    for (const width of [1280, 375, 320]) {
        const page = await browser.newPage({ viewport: { width, height: 900 } });
        await page.goto(`${baseUrl}/html/chapter5.html`, { waitUntil: 'domcontentloaded' });
        const frames = page.locator('.economy-tuning-lab iframe');
        assert(await frames.count() === 5, `${width}: embedded lab count changed`);
        for (let index = 0; index < 5; index += 1) {
            await frames.nth(index).scrollIntoViewIfNeeded();
            await frames.nth(index).contentFrame().locator('.lab').waitFor();
        }
        await page.waitForTimeout(250);
        const result = await page.evaluate(() => {
            const figures = [...document.querySelectorAll('.economy-tuning-lab')];
            return {
                count: figures.length,
                modes: figures.map((figure) => figure.dataset.mode),
                hashes: figures.map((figure) => new URL(figure.querySelector('iframe').src).hash),
                titles: figures.map((figure) => figure.querySelector('iframe').title),
                heights: figures.map((figure) => {
                    const frame = figure.querySelector('iframe');
                    return {
                        frame: frame.getBoundingClientRect().height,
                        content: frame.contentDocument.documentElement.scrollHeight,
                        contentWidth: frame.contentDocument.documentElement.scrollWidth,
                        viewportWidth: frame.contentWindow.innerWidth,
                    };
                }),
                scroll: document.documentElement.scrollWidth,
                width: document.documentElement.clientWidth,
                outliers: [...document.querySelectorAll('body *')].flatMap((node) => {
                    if (node.closest('.formula-chart__viewport, .formula-chart__link')) return [];
                    const box = node.getBoundingClientRect();
                    if (box.right <= document.documentElement.clientWidth + 1) return [];
                    const parent = node.parentElement;
                    const parentBox = parent?.getBoundingClientRect();
                    return [{
                        tag: node.tagName,
                        cls: node.className,
                        right: Math.round(box.right),
                        width: Math.round(box.width),
                        parent: parent?.className,
                        parentRight: parentBox ? Math.round(parentBox.right) : null,
                        parentWidth: parentBox ? Math.round(parentBox.width) : null,
                        parentOverflowX: parent ? getComputedStyle(parent).overflowX : null,
                    }];
                }).sort((a, b) => b.right - a.right).slice(0, 8),
            };
        });
        assert(result.count === 5, `${width}: embedded lab count changed`);
        assert(JSON.stringify(result.modes) === JSON.stringify(['balance', 'value', 'tax', 'season', 'token']), `${width}: wrong lab order ${JSON.stringify(result.modes)}`);
        assert(result.hashes.every((hash, index) => hash === `#${result.modes[index]}`), `${width}: lab hash mismatch ${JSON.stringify(result.hashes)}`);
        assert(result.titles.every((title) => title.startsWith('双视角经济调控实验：')), `${width}: accessible iframe title missing`);
        assert(result.heights.every((row) => row.frame + 3 >= row.content), `${width}: lab iframe clipped ${JSON.stringify(result.heights)}`);
        assert(result.heights.every((row) => row.frame <= row.content + 20), `${width}: JavaScript lab height did not shrink to content ${JSON.stringify(result.heights)}`);
        assert(result.heights.every((row) => row.contentWidth <= row.viewportWidth + 1), `${width}: embedded lab overflows ${JSON.stringify(result.heights)}`);
        assert(result.scroll <= result.width + 1, `${width}: Chapter 5 page has horizontal overflow ${JSON.stringify(result)}`);
        await page.close();
    }
}

async function assertEmbeddedNoScriptLabs(browser, baseUrl) {
    for (const width of [1280, 1024, 320]) {
        const page = await browser.newPage({ viewport: { width, height: 900 }, javaScriptEnabled: false });
        await page.route('https://**/*', (route) => route.abort());
        await page.goto(`${baseUrl}/html/chapter5.html`, { waitUntil: 'domcontentloaded' });
        const frames = page.locator('.economy-tuning-lab iframe');
        assert(await frames.count() === 5, `${width}/no-js: embedded lab count changed`);
        const heights = [];
        for (let index = 0; index < 5; index += 1) {
            const frame = frames.nth(index);
            await frame.contentFrame().locator('.lab').waitFor();
            heights.push(await frame.evaluate((node) => ({
                frame: node.getBoundingClientRect().height,
                content: node.contentDocument.documentElement.scrollHeight,
                contentWidth: node.contentDocument.documentElement.scrollWidth,
                viewportWidth: node.contentWindow.innerWidth,
            })));
        }
        assert(heights.every((row) => row.frame + 3 >= row.content), `${width}/no-js: lab iframe clipped ${JSON.stringify(heights)}`);
        assert(heights.every((row) => row.contentWidth <= row.viewportWidth + 1), `${width}/no-js: embedded lab overflows ${JSON.stringify(heights)}`);
        const pageWidth = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, width: document.documentElement.clientWidth }));
        assert(pageWidth.scroll <= pageWidth.width + 1, `${width}/no-js: Chapter 5 page overflows ${JSON.stringify(pageWidth)}`);
        await page.close();
    }
}

async function assertModes(browser, url) {
    for (const mode of ['value', 'balance', 'tax', 'season', 'token']) {
        for (const width of [960, 375, 320]) {
            const page = await browser.newPage({ viewport: { width, height: 900 } });
            await page.goto(`${url}#${mode}`, { waitUntil: 'domcontentloaded' });
            const result = await page.evaluate((activeMode) => {
                const panel = document.querySelector(`[role=tabpanel][data-mode="${activeMode}"]`);
                const controls = [...panel.querySelectorAll('input')].filter((node) => node.getBoundingClientRect().height > 0);
                return {
                    selected: document.querySelector(`[role=tab][data-mode="${activeMode}"]`).getAttribute('aria-selected'),
                    visible: getComputedStyle(panel).display !== 'none',
                    scroll: document.documentElement.scrollWidth,
                    width: innerWidth,
                    labels: panel.querySelectorAll('label[for]').length,
                    controls: controls.length,
                    minControl: Math.min(...controls.map((node) => node.getBoundingClientRect().height)),
                    designer: panel.querySelector('.designer-view')?.textContent,
                    player: panel.querySelector('.player-view')?.textContent,
                    live: document.querySelectorAll('#lab-announcer[aria-live=polite]').length,
                };
            }, mode);
            assert(result.selected === 'true' && result.visible, `${mode}/${width}: requested mode is not active`);
            assert(result.scroll <= result.width + 1, `${mode}/${width}: horizontal overflow ${JSON.stringify(result)}`);
            assert(result.controls > 0 && result.labels === result.controls, `${mode}/${width}: controls are not fully labelled`);
            assert(result.minControl >= 44, `${mode}/${width}: control target below 44px`);
            assert(result.designer.includes('数值策划视角'), `${mode}: missing designer view`);
            assert(result.player.includes('玩家体验视角'), `${mode}: missing player view`);
            assert(result.live >= 1, `${mode}: missing live result`);
            await page.close();
        }
    }
}

async function assertInteraction(browser, url) {
    const page = await browser.newPage({ viewport: { width: 960, height: 900 } });
    const setRange = async (selector, value) => page.locator(selector).evaluate((node, next) => {
        node.value = next;
        node.dispatchEvent(new Event('input', { bubbles: true }));
        node.dispatchEvent(new Event('change', { bubbles: true }));
    }, String(value));
    await page.goto(`${url}#value`, { waitUntil: 'domcontentloaded' });
    const before = await page.locator('#value-player-summary').textContent();
    await page.locator('#value-daily-coins').focus();
    await page.keyboard.press('ArrowRight');
    const after = await page.locator('#value-player-summary').textContent();
    assert(before !== after, 'keyboard input did not update the player experience');
    await page.locator('[data-preset="value-feasible"]').click();
    assert((await page.locator('#value-status').textContent()).includes('双重通过'), 'value feasible preset did not pass');

    for (const mode of ['balance', 'tax', 'season', 'token']) {
        await page.locator(`[role=tab][data-mode="${mode}"]`).click();
        await page.locator(`[data-preset="${mode}-feasible"]`).click();
        assert((await page.locator(`#${mode}-status`).textContent()).includes('双重通过'), `${mode} feasible preset did not pass`);
    }

    await page.locator('[role=tab][data-mode="balance"]').click();
    await page.locator('[data-preset="balance-feasible"]').click();
    await setRange('#balance-player-income', 50);
    assert((await page.locator('#balance-econ-guard').getAttribute('class')).includes('pass'), 'balance macro guard should pass at low player income');
    assert(!(await page.locator('#balance-player-guard').getAttribute('class')).includes('pass'), 'balance player guard must fail independently at low income');
    await setRange('#balance-sink', 1200);
    await setRange('#balance-tax', 10);
    const depletionState = await page.evaluate(() => ({
        sink: document.querySelector('#balance-sink').value,
        tax: document.querySelector('#balance-tax').value,
        text: document.querySelector('#balance-depletion').textContent,
        hidden: document.querySelector('#balance-depletion').hidden,
        net: document.querySelector('#balance-net').textContent,
        stock: document.querySelector('#balance-stock').textContent,
    }));
    assert(depletionState.text.includes('耗尽'), `balance depletion is not surfaced ${JSON.stringify(depletionState)}`);
    assert((await page.locator('#balance-goal-days').textContent()).includes('中断'), 'balance depletion still reports a numeric grind time');
    assert(!(await page.locator('#balance-price').textContent()).includes('-'), 'balance depletion reports a negative price');

    await page.locator('[role=tab][data-mode="tax"]').click();
    await page.locator('[data-preset="tax-feasible"]').click();
    await setRange('#tax-cost', 900);
    assert((await page.locator('#tax-econ-guard').getAttribute('class')).includes('pass'), 'tax economic targets should still pass');
    assert(!(await page.locator('#tax-player-guard').getAttribute('class')).includes('pass'), 'tax player profit guard must fail independently');
    assert((await page.locator('#tax-player-summary').textContent()).includes('900'), 'tax player copy did not follow the cost control');

    await page.locator('[role=tab][data-mode="token"]').click();
    await page.locator('[data-preset="token-feasible"]').click();
    await setRange('#token-play-minutes', 180);
    assert((await page.locator('#token-econ-guard').getAttribute('class')).includes('pass'), 'token economy guard should still pass');
    assert(!(await page.locator('#token-player-guard').getAttribute('class')).includes('pass'), 'token play-time guard must fail independently');

    await page.locator('[role=tab][data-mode="balance"]').click();
    await page.locator('[data-reset="balance"]').click();
    const balanceGeometry = await page.evaluate(() => {
        const points = document.querySelector('#balance-line').getAttribute('points').trim().split(/\s+/).map((point) => Number(point.split(',')[1]));
        return { tail: points.slice(-3), label: document.querySelector('#balance-end-label').textContent };
    });
    assert(new Set(balanceGeometry.tail).size === balanceGeometry.tail.length, `balance chart drew a false plateau ${JSON.stringify(balanceGeometry)}`);
    assert(balanceGeometry.label.includes('214%'), `balance endpoint label is wrong ${JSON.stringify(balanceGeometry)}`);

    await page.locator('[role=tab][data-mode="token"]').click();
    await page.locator('[data-reset="token"]').click();
    const tokenGeometry = await page.evaluate(() => {
        const pairs = document.querySelector('#token-line').getAttribute('points').trim().split(/\s+/).map((point) => point.split(',').map(Number));
        const box = document.querySelector('#token-end-label').getBBox();
        let collision = false;
        for (let index = 1; index < pairs.length && !collision; index += 1) {
            const [x0, y0] = pairs[index - 1], [x1, y1] = pairs[index];
            for (let step = 0; step <= 12; step += 1) {
                const ratio = step / 12, x = x0 + (x1 - x0) * ratio, y = y0 + (y1 - y0) * ratio;
                if (x >= box.x && x <= box.x + box.width && y >= box.y && y <= box.y + box.height) collision = true;
            }
        }
        return { tail: pairs.slice(-3).map((pair) => pair[1]), label: document.querySelector('#token-end-label').textContent, collision };
    });
    assert(new Set(tokenGeometry.tail).size === tokenGeometry.tail.length, `token chart drew a false plateau ${JSON.stringify(tokenGeometry)}`);
    assert(tokenGeometry.label.includes('40%'), `token endpoint label is wrong ${JSON.stringify(tokenGeometry)}`);
    assert(!tokenGeometry.collision, `token endpoint label blocks its curve ${JSON.stringify(tokenGeometry)}`);

    await page.locator('[role=tab][data-mode="value"]').focus();
    await page.keyboard.press('ArrowRight');
    assert(await page.locator('[role=tab][data-mode="balance"]').getAttribute('aria-selected') === 'true', 'tab ArrowRight navigation failed');
    await page.close();
}

async function assertNoScript(browser, url) {
    const page = await browser.newPage({ viewport: { width: 320, height: 900 }, javaScriptEnabled: false });
    await page.goto(`${url}#token`, { waitUntil: 'domcontentloaded' });
    const result = await page.evaluate(() => ({
        token: getComputedStyle(document.querySelector('#token')).display,
        value: getComputedStyle(document.querySelector('#value')).display,
        note: document.querySelector('noscript').textContent,
        balancePoints: document.querySelector('#balance-line').getAttribute('points').trim().split(/\s+/).length,
        tokenPoints: document.querySelector('#token-line').getAttribute('points').trim().split(/\s+/).length,
        scroll: document.documentElement.scrollWidth,
        width: innerWidth,
    }));
    assert(result.token !== 'none' && result.value === 'none', `no-script hash selection failed: ${JSON.stringify(result)}`);
    assert(result.note.includes('默认') && result.note.includes('玩家体验'), 'no-script snapshot explanation is missing');
    assert(result.balancePoints === 31 && result.tokenPoints === 31, `no-script default curves are missing: ${JSON.stringify(result)}`);
    assert(result.scroll <= result.width + 1, 'no-script snapshot overflows');
    await page.close();

    const taxPage = await browser.newPage({ viewport: { width: 320, height: 900 }, javaScriptEnabled: false });
    await taxPage.goto(`${url}#tax`, { waitUntil: 'domcontentloaded' });
    assert(await taxPage.locator('#tax-table tr').count() === 3, 'no-script tax snapshot is empty');
    assert(!(await taxPage.locator('#tax-player-profit').textContent()).includes('—'), 'no-script player profit snapshot is empty');
    await taxPage.close();
}

(async () => {
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'chapter5-economy-lab-'));
    const generated = spawnSync('python3', [path.join(repoRoot, 'tools/generate_chapter5_economy_lab.py'), '--output', temporary], { cwd: repoRoot, encoding: 'utf8' });
    if (generated.status !== 0) throw new Error(generated.stderr || generated.stdout);
    const { chromium } = loadPlaywright();
    const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const browser = await chromium.launch({ headless: true, executablePath: fs.existsSync(chrome) ? chrome : undefined });
    const { server, url } = await startServer(temporary);
    try {
        await assertModes(browser, url);
        await assertInteraction(browser, url);
        await assertNoScript(browser, url);
        const repoServer = await startServer(repoRoot, 'html/chapter5.html');
        try {
            await assertEmbeddedLabs(browser, repoServer.baseUrl);
            await assertEmbeddedNoScriptLabs(browser, repoServer.baseUrl);
        } finally {
            await new Promise((resolve) => repoServer.server.close(resolve));
        }
        process.stdout.write('Chapter 5 economy lab browser checks passed.\n');
    } finally {
        await browser.close();
        await new Promise((resolve) => server.close(resolve));
        fs.rmSync(temporary, { recursive: true, force: true });
    }
})().catch((error) => { process.stderr.write(`${error.stack || error}\n`); process.exitCode = 1; });
