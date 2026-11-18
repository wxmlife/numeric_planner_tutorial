const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const http = require('node:http');

const repoRoot = path.resolve(__dirname, '..');

function loadPlaywright() {
    const roots = [
        process.env.WORKSPACE_NODE_MODULES,
        path.join(repoRoot, 'node_modules'),
        path.resolve(path.dirname(process.execPath), '..', 'node_modules'),
    ];
    const runtimeRoot = path.join(os.homedir(), '.cache', 'codex-runtimes');
    if (fs.existsSync(runtimeRoot)) {
        for (const runtime of fs.readdirSync(runtimeRoot)) {
            roots.push(path.join(runtimeRoot, runtime, 'dependencies', 'node', 'node_modules'));
        }
    }
    for (const root of roots.filter(Boolean)) {
        try {
            return require(path.join(root, 'playwright'));
        } catch (error) {
            if (error.code !== 'MODULE_NOT_FOUND') throw error;
        }
    }
    throw new Error('Playwright is required; set WORKSPACE_NODE_MODULES when using the bundled runtime.');
}

function startServer() {
    const types = { '.css': 'text/css; charset=utf-8', '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml; charset=utf-8' };
    const server = http.createServer((request, response) => {
        const pathname = decodeURIComponent(new URL(request.url, 'http://127.0.0.1').pathname);
        const requested = path.resolve(repoRoot, `.${pathname}`);
        if (requested !== repoRoot && !requested.startsWith(`${repoRoot}${path.sep}`)) {
            response.writeHead(403).end('Forbidden');
            return;
        }
        fs.readFile(requested, (error, body) => {
            if (error) {
                response.writeHead(error.code === 'ENOENT' ? 404 : 500).end(error.message);
                return;
            }
            response.writeHead(200, { 'Content-Type': types[path.extname(requested)] || 'application/octet-stream' });
            response.end(body);
        });
    });
    return new Promise((resolve, reject) => {
        server.once('error', reject);
        server.listen(0, '127.0.0.1', () => resolve({ server, baseUrl: `http://127.0.0.1:${server.address().port}` }));
    });
}

function assert(condition, message) {
    if (!condition) throw new Error(message);
}

async function assertStandaloneResponsive(browser, labUrl) {
    for (const mode of ['experience', 'enhancement']) {
        for (const width of [960, 375, 320]) {
            const page = await browser.newPage({ viewport: { width, height: 900 } });
            await page.goto(`${labUrl}#${mode}`, { waitUntil: 'domcontentloaded' });
            const result = await page.evaluate((activeMode) => {
                const activeTab = document.querySelector(`[role=tab][data-mode="${activeMode}"]`);
                const activePanel = document.querySelector(`[role=tabpanel][data-mode="${activeMode}"]`);
                const chart = activePanel.querySelector('svg.chart');
                const visibleControls = [...activePanel.querySelectorAll('input[type=range]')].filter((node) => node.getBoundingClientRect().height > 0);
                return {
                    selected: activeTab.getAttribute('aria-selected'),
                    panelVisible: getComputedStyle(activePanel).display !== 'none',
                    scrollWidth: document.documentElement.scrollWidth,
                    viewportWidth: innerWidth,
                    chartRight: chart.getBoundingClientRect().right,
                    chartLeft: chart.getBoundingClientRect().left,
                    labelCount: activePanel.querySelectorAll('label[for]').length,
                    controlCount: visibleControls.length,
                    minControlHeight: Math.min(...visibleControls.map((node) => node.getBoundingClientRect().height)),
                    liveRegionCount: activePanel.querySelectorAll('[aria-live=polite]').length,
                };
            }, mode);
            assert(result.selected === 'true', `${mode}/${width}: tab is not selected`);
            assert(result.panelVisible, `${mode}/${width}: requested panel is hidden`);
            assert(result.scrollWidth <= result.viewportWidth + 1, `${mode}/${width}: horizontal overflow ${JSON.stringify(result)}`);
            assert(result.chartLeft >= -1 && result.chartRight <= result.viewportWidth + 1, `${mode}/${width}: chart is clipped`);
            assert(result.labelCount === result.controlCount, `${mode}/${width}: controls are not fully labelled`);
            assert(result.minControlHeight >= 44, `${mode}/${width}: range target is only ${result.minControlHeight}px tall`);
            assert(result.liveRegionCount >= 1, `${mode}/${width}: missing live result region`);
            await page.close();
        }
    }
}

async function assertKeyboardAndPresetInteraction(browser, labUrl) {
    const page = await browser.newPage({ viewport: { width: 960, height: 900 } });
    await page.goto(`${labUrl}#experience`, { waitUntil: 'domcontentloaded' });
    const before = await page.locator('#experience-current').getAttribute('d');
    await page.locator('#exp-beta').focus();
    await page.keyboard.press('ArrowRight');
    await page.waitForFunction(() => document.querySelector('#exp-beta-value').value === '1.26');
    const after = await page.locator('#experience-current').getAttribute('d');
    assert(before !== after, 'keyboard adjustment did not redraw the experience curve');

    await page.locator('[data-mode=enhancement][role=tab]').click();
    await page.locator('[data-enhance-preset=exercise]').click();
    const exercise = await page.evaluate(() => ({
        expected: document.querySelector('#enhance-expected').textContent,
        quantiles: document.querySelector('#enhance-quantiles').textContent,
        base: document.querySelector('#enhance-base-stat').textContent,
        warningVisible: getComputedStyle(document.querySelector('#constraint-warning')).display !== 'none',
        warning: document.querySelector('#constraint-warning').textContent,
        hard: document.querySelector('#hard-pity-value').value,
    }));
    assert(exercise.expected.startsWith('23.05'), `exercise exact expectation is wrong: ${JSON.stringify(exercise)}`);
    assert(exercise.quantiles.startsWith('25 / 35'), `exercise quantiles are wrong: ${JSON.stringify(exercise)}`);
    assert(exercise.base === '2.0%', `exercise base probability is ${exercise.base}`);
    assert(exercise.hard === '100', `exercise hard pity is ${exercise.hard}`);
    assert(exercise.warningVisible && exercise.warning.includes('目标不可达'), 'exercise impossibility warning is hidden');
    await page.close();
}

async function assertNoScriptSnapshot(browser, labUrl) {
    const page = await browser.newPage({ viewport: { width: 320, height: 900 }, javaScriptEnabled: false });
    await page.goto(`${labUrl}#enhancement`, { waitUntil: 'domcontentloaded' });
    const result = await page.evaluate(() => ({
        enhancementDisplay: getComputedStyle(document.querySelector('#enhancement')).display,
        experienceDisplay: getComputedStyle(document.querySelector('#experience')).display,
        pathLength: document.querySelector('#enhancement-base').getAttribute('d').length,
        message: document.querySelector('noscript').textContent,
        scrollWidth: document.documentElement.scrollWidth,
        viewportWidth: innerWidth,
    }));
    assert(result.enhancementDisplay !== 'none', `no-script enhancement snapshot is hidden: ${JSON.stringify(result)}`);
    assert(result.experienceDisplay === 'none', `no-script page selected the wrong panel: ${JSON.stringify(result)}`);
    assert(result.pathLength > 100, 'no-script snapshot has no initial curve');
    assert(result.message.includes('默认') && result.message.includes('曲线'), 'no-script explanation is missing');
    assert(result.scrollWidth <= result.viewportWidth + 1, 'no-script snapshot overflows at 320px');
    await page.close();
}

async function assertEmbedded(browser, baseUrl) {
    for (const chapter of [2, 3]) {
        for (const width of [1280, 769, 320]) {
            const page = await browser.newPage({ viewport: { width, height: 900 } });
            await page.goto(`${baseUrl}/html/chapter${chapter}.html`, { waitUntil: 'domcontentloaded' });
            await page.waitForSelector('.curve-tuning-lab__frame');
            await page.locator('.curve-tuning-lab').scrollIntoViewIfNeeded();
            await page.waitForFunction(() => document.querySelector('.curve-tuning-lab__frame')?.contentDocument?.querySelector('.lab'));
            await page.waitForFunction(() => {
                const frame = document.querySelector('.curve-tuning-lab__frame');
                return frame && frame.contentDocument && frame.clientHeight + 2 >= frame.contentDocument.documentElement.scrollHeight;
            });
            const result = await page.evaluate(() => {
                const figure = document.querySelector('.curve-tuning-lab');
                const frame = figure.querySelector('iframe');
                const expectedMode = figure.dataset.mode;
                const active = frame.contentDocument.querySelector(`[role=tabpanel][data-mode="${expectedMode}"]`);
                return {
                    figureCount: document.querySelectorAll('.curve-tuning-lab').length,
                    mode: expectedMode,
                    activeVisible: getComputedStyle(active).display !== 'none',
                    source: frame.getAttribute('src'),
                    parentScroll: document.documentElement.scrollWidth,
                    parentWidth: innerWidth,
                    childScrollHeight: frame.contentDocument.documentElement.scrollHeight,
                    frameHeight: frame.clientHeight,
                    childScrollWidth: frame.contentDocument.documentElement.scrollWidth,
                    childWidth: frame.contentWindow.innerWidth,
                };
            });
            assert(result.figureCount === 1, `chapter${chapter}: expected one lab`);
            assert(result.mode === (chapter === 2 ? 'experience' : 'enhancement'), `chapter${chapter}: wrong mode`);
            assert(result.source.endsWith(`#${result.mode}`), `chapter${chapter}: wrong source ${result.source}`);
            assert(result.activeVisible, `chapter${chapter}: embedded panel is hidden`);
            assert(result.parentScroll <= result.parentWidth + 1, `chapter${chapter}/${width}: parent horizontal overflow`);
            assert(result.childScrollWidth <= result.childWidth + 1, `chapter${chapter}/${width}: child horizontal overflow`);
            assert(result.childScrollHeight <= result.frameHeight + 2, `chapter${chapter}/${width}: iframe clips content ${JSON.stringify(result)}`);
            await page.close();
        }
    }
}

(async () => {
    const { chromium } = loadPlaywright();
    const defaultChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const executablePath = process.env.CHROME_PATH || (fs.existsSync(defaultChrome) ? defaultChrome : undefined);
    const { server, baseUrl } = await startServer();
    const browser = await chromium.launch({ headless: true, executablePath });
    const labUrl = `${baseUrl}/html/assets/formula-charts/shared/curve-tuning-lab.html`;
    try {
        await assertStandaloneResponsive(browser, labUrl);
        await assertKeyboardAndPresetInteraction(browser, labUrl);
        await assertNoScriptSnapshot(browser, labUrl);
        await assertEmbedded(browser, baseUrl);
        process.stdout.write('Curve tuning lab browser checks passed.\n');
    } finally {
        await browser.close();
        await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    }
})().catch((error) => {
    process.stderr.write(`${error.stack || error}\n`);
    process.exitCode = 1;
});
