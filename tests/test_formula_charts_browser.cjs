const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');
const http = require('node:http');
const { pathToFileURL } = require('node:url');

const repoRoot = path.resolve(__dirname, '..');

function startStaticServer() {
    const contentTypes = {
        '.css': 'text/css; charset=utf-8',
        '.html': 'text/html; charset=utf-8',
        '.js': 'text/javascript; charset=utf-8',
        '.svg': 'image/svg+xml; charset=utf-8',
    };
    const server = http.createServer((request, response) => {
        const pathname = decodeURIComponent(new URL(request.url, 'http://127.0.0.1').pathname);
        const requestedPath = path.resolve(repoRoot, `.${pathname}`);
        if (requestedPath !== repoRoot && !requestedPath.startsWith(`${repoRoot}${path.sep}`)) {
            response.writeHead(403).end('Forbidden');
            return;
        }
        fs.readFile(requestedPath, (error, body) => {
            if (error) {
                response.writeHead(error.code === 'ENOENT' ? 404 : 500).end(error.message);
                return;
            }
            response.writeHead(200, { 'Content-Type': contentTypes[path.extname(requestedPath)] || 'application/octet-stream' });
            response.end(body);
        });
    });
    return new Promise((resolve, reject) => {
        server.once('error', reject);
        server.listen(0, '127.0.0.1', () => {
            const address = server.address();
            resolve({ server, baseUrl: `http://127.0.0.1:${address.port}` });
        });
    });
}

function loadPlaywright() {
    const candidateRoots = [
        process.env.WORKSPACE_NODE_MODULES,
        path.join(repoRoot, 'node_modules'),
        path.resolve(path.dirname(process.execPath), '..', 'node_modules'),
    ];
    const runtimeRoot = path.join(os.homedir(), '.cache', 'codex-runtimes');
    if (fs.existsSync(runtimeRoot)) {
        for (const runtime of fs.readdirSync(runtimeRoot)) {
            candidateRoots.push(path.join(runtimeRoot, runtime, 'dependencies', 'node', 'node_modules'));
        }
    }
    for (const root of candidateRoots.filter(Boolean)) {
        try {
            return require(path.join(root, 'playwright'));
        } catch (error) {
            if (error.code !== 'MODULE_NOT_FOUND') {
                throw error;
            }
        }
    }
    try {
        return require('playwright');
    } catch (error) {
        throw new Error(
            'Playwright is required for this optional browser check. Install it locally or set WORKSPACE_NODE_MODULES.',
            { cause: error },
        );
    }
}

const { chromium } = loadPlaywright();

function assert(condition, message) {
    if (!condition) {
        throw new Error(message);
    }
}

async function inspectViewport(page, chapterUrl, width, height, expectedFigureCount) {
    await page.setViewportSize({ width, height });
    await openChapterForChartChecks(page, chapterUrl);
    await page.waitForSelector('.formula-chart');
    await page.waitForFunction((figureCount) => {
        const figures = [...document.querySelectorAll('.formula-chart')];
        return figures.length === figureCount && figures.every((figure) => {
            const frame = figure.querySelector('iframe');
            if (frame) {
                return frame.contentDocument?.documentElement?.localName === 'svg';
            }
            const image = figure.querySelector('img');
            return image?.complete && image.naturalWidth > 0 && image.naturalHeight > 0;
        });
    }, expectedFigureCount);

    return page.evaluate(() => {
        const srgbChannel = (channel) => {
            const normalized = channel / 255;
            return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4;
        };
        const contrastRatio = (foreground, background, canvas = 'rgb(255, 255, 255)') => {
            const parse = (color) => {
                const channels = color.match(/[\d.]+/g).map(Number);
                return [channels[0], channels[1], channels[2], channels[3] ?? 1];
            };
            const composite = (color, under) => {
                const [red, green, blue, alpha] = parse(color);
                const [underRed, underGreen, underBlue] = parse(under);
                return [
                    red * alpha + underRed * (1 - alpha),
                    green * alpha + underGreen * (1 - alpha),
                    blue * alpha + underBlue * (1 - alpha),
                ];
            };
            const luminance = (color, under) => {
                const channels = composite(color, under);
                return 0.2126 * srgbChannel(channels[0]) + 0.7152 * srgbChannel(channels[1]) + 0.0722 * srgbChannel(channels[2]);
            };
            const values = [luminance(foreground, background), luminance(background, canvas)].sort((a, b) => b - a);
            return (values[0] + 0.05) / (values[1] + 0.05);
        };
        const figures = [...document.querySelectorAll('.formula-chart')];
        const firstFigure = figures[0];
        const viewer = firstFigure.querySelector('.formula-chart__viewport, .formula-chart__link');
        const graphic = firstFigure.querySelector('iframe, img');
        const caption = firstFigure.querySelector('figcaption');
        const viewerStyle = getComputedStyle(viewer);
        const figureStyle = getComputedStyle(firstFigure);
        const captionStyle = getComputedStyle(caption);
        const captionBadgeStyle = getComputedStyle(caption.querySelector('span'));
        const captionHintStyle = getComputedStyle(caption, '::after');
        const pageBackground = getComputedStyle(document.body).backgroundColor;
        const intrinsicWidth = graphic.localName === 'iframe' ? Number(graphic.getAttribute('width')) : graphic.naturalWidth;
        const intrinsicHeight = graphic.localName === 'iframe' ? Number(graphic.getAttribute('height')) : graphic.naturalHeight;
        const embeddedRoot = graphic.localName === 'iframe' ? graphic.contentDocument?.documentElement : null;
        const firstInteractiveFrame = firstFigure.ownerDocument.querySelector('.formula-chart__frame');
        const firstInteractiveRoot = firstInteractiveFrame?.contentDocument?.documentElement;
        return {
            count: figures.length,
            frameCount: figures.filter((figure) => figure.querySelector('iframe')).length,
            imageCount: figures.filter((figure) => figure.querySelector('img')).length,
            loadedGraphics: figures.filter((figure) => {
                const frame = figure.querySelector('iframe');
                if (frame) {
                    return frame.contentDocument?.documentElement?.localName === 'svg';
                }
                const image = figure.querySelector('img');
                return image?.complete && image.naturalWidth > 0 && image.naturalHeight > 0;
            }).length,
            interactiveRootCount: figures.filter((figure) => {
                const frame = figure.querySelector('iframe');
                return frame?.contentDocument?.documentElement?.getAttribute('data-interactive-tooltips') === 'true';
            }).length,
            titledFrameCount: figures.filter((figure) => figure.querySelector('iframe')?.title.startsWith('交互图表：')).length,
            openLinkCount: document.querySelectorAll('.formula-chart--interactive .formula-chart__open').length,
            firstGraphicState: {
                localName: graphic.localName,
                intrinsicWidth,
                intrinsicHeight,
                source: graphic.data || graphic.src,
                childWidth: embeddedRoot?.getBoundingClientRect().width ?? null,
                childHeight: embeddedRoot?.getBoundingClientRect().height ?? null,
                childScrollWidth: embeddedRoot?.scrollWidth ?? null,
                childScrollHeight: embeddedRoot?.scrollHeight ?? null,
                childViewportWidth: graphic.contentWindow?.innerWidth ?? null,
                childViewportHeight: graphic.contentWindow?.innerHeight ?? null,
            },
            firstInteractiveGraphicState: firstInteractiveFrame ? {
                intrinsicWidth: Number(firstInteractiveFrame.getAttribute('width')),
                intrinsicHeight: Number(firstInteractiveFrame.getAttribute('height')),
                childScrollWidth: firstInteractiveRoot?.scrollWidth ?? null,
                childScrollHeight: firstInteractiveRoot?.scrollHeight ?? null,
                childViewportWidth: firstInteractiveFrame.contentWindow?.innerWidth ?? null,
                childViewportHeight: firstInteractiveFrame.contentWindow?.innerHeight ?? null,
            } : null,
            viewerDisplay: viewerStyle.display,
            viewerOverflow: viewerStyle.overflow,
            viewerOverflowX: viewerStyle.overflowX,
            viewerRadius: parseFloat(viewerStyle.borderRadius),
            marginTop: parseFloat(figureStyle.marginTop),
            captionSize: parseFloat(captionStyle.fontSize),
            captionHint: getComputedStyle(caption, '::after').content,
            captionBadgeContrast: contrastRatio(captionBadgeStyle.color, captionBadgeStyle.backgroundColor, pageBackground),
            captionHintContrast: contrastRatio(captionHintStyle.color, pageBackground),
            figureWidth: firstFigure.getBoundingClientRect().width,
            graphicWidth: graphic.getBoundingClientRect().width,
            viewerClientWidth: viewer.clientWidth,
            viewerScrollWidth: viewer.scrollWidth,
            viewportWidth: document.documentElement.clientWidth,
            scrollWidth: document.documentElement.scrollWidth,
        };
    });
}

async function openChapterForChartChecks(page, chapterUrl) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    if (/\/chapter(?:1|6)\.html$/.test(new URL(chapterUrl).pathname)) {
        // Answer figures are intentionally collapsed in the lesson. Open
        // them for the geometry pass; integration tests protect the default.
        await page.locator('article details').evaluateAll((answers) => {
            answers.forEach((answer) => { answer.open = true; });
        });
    }
}

async function inspectStandaloneSvg(page, svgUrl) {
    await page.goto(svgUrl, { waitUntil: 'load' });
    return page.evaluate(() => {
        const svg = document.documentElement;
        const textNodes = [...svg.querySelectorAll('text')].filter((node) => node.textContent.trim());
        const outOfBounds = textNodes.flatMap((node) => {
            const box = node.getBBox();
            const tolerance = 0.75;
            if (
                box.x < -tolerance ||
                box.y < -tolerance ||
                box.x + box.width > 960 + tolerance ||
                box.y + box.height > 680 + tolerance
            ) {
                return [{ text: node.textContent, x: box.x, y: box.y, width: box.width, height: box.height }];
            }
            return [];
        });
        const xAxisTitles = [...svg.querySelectorAll('[data-role="x-axis-title"]')];
        const xAxisTicks = [...svg.querySelectorAll('[data-role="x-axis-tick"]')]
            .filter((node) => node.textContent.trim());
        const formulaGuideOverflows = [...svg.querySelectorAll('[data-section="formula-guide"]')].flatMap((guide) => {
            const card = guide.querySelector('rect');
            if (!card) {
                return [{ formula: guide.getAttribute('data-formula-number'), reason: 'missing card' }];
            }
            const cardBox = card.getBBox();
            return [...guide.querySelectorAll('text')].flatMap((node) => {
                const box = node.getBBox();
                const tolerance = 1;
                if (
                    box.x < cardBox.x - tolerance ||
                    box.y < cardBox.y - tolerance ||
                    box.x + box.width > cardBox.x + cardBox.width + tolerance ||
                    box.y + box.height > cardBox.y + cardBox.height + tolerance
                ) {
                    return [{
                        formula: guide.getAttribute('data-formula-number'),
                        text: node.textContent,
                        cardBox,
                        textBox: box,
                    }];
                }
                return [];
            });
        });
        const triggers = [...svg.querySelectorAll('[data-role="annotation-trigger"]')];
        const tooltips = [...svg.querySelectorAll('[data-role="annotation-tooltip"]')];
        const hitTargets = [...svg.querySelectorAll('[data-role="annotation-hit"]')];
        const focusRings = [...svg.querySelectorAll('[data-role="annotation-focus-ring"]')];
        const tooltipTextCollisions = tooltips.flatMap((tooltip, tooltipIndex) => {
            const panel = tooltip.querySelector('rect');
            if (!panel) {
                return [{ tooltipIndex, reason: 'missing tooltip panel' }];
            }
            const panelBox = panel.getBBox();
            return textNodes.flatMap((node) => {
                if (node.closest('[data-role="annotation-tooltip"]')) {
                    return [];
                }
                const box = node.getBBox();
                const overlapWidth = Math.min(panelBox.x + panelBox.width, box.x + box.width) - Math.max(panelBox.x, box.x);
                const overlapHeight = Math.min(panelBox.y + panelBox.height, box.y + box.height) - Math.max(panelBox.y, box.y);
                if (overlapWidth > 1 && overlapHeight > 1) {
                    return [{ tooltipIndex, text: node.textContent, panelBox, textBox: box, overlapWidth, overlapHeight }];
                }
                return [];
            });
        });
        const markerTextCollisions = focusRings.flatMap((ring, markerIndex) => {
            const ringBox = ring.getBBox();
            return textNodes.flatMap((node) => {
                if (node.closest('[data-role="annotation-tooltip"]')) {
                    return [];
                }
                const box = node.getBBox();
                const overlapWidth = Math.min(ringBox.x + ringBox.width, box.x + box.width) - Math.max(ringBox.x, box.x);
                const overlapHeight = Math.min(ringBox.y + ringBox.height, box.y + box.height) - Math.max(ringBox.y, box.y);
                if (overlapWidth > 1 && overlapHeight > 1) {
                    return [{ markerIndex, text: node.textContent, ringBox, textBox: box, overlapWidth, overlapHeight }];
                }
                return [];
            });
        });
        const axisCollisions = xAxisTitles.flatMap((title) => {
            const titleBox = title.getBBox();
            return xAxisTicks.flatMap((tick) => {
                const tickBox = tick.getBBox();
                const overlapWidth = Math.min(titleBox.x + titleBox.width, tickBox.x + tickBox.width) - Math.max(titleBox.x, tickBox.x);
                const overlapHeight = Math.min(titleBox.y + titleBox.height, tickBox.y + tickBox.height) - Math.max(titleBox.y, tickBox.y);
                if (overlapWidth > 0.5 && overlapHeight > 0.5) {
                    return [{ title: title.textContent, tick: tick.textContent, overlapWidth, overlapHeight }];
                }
                return [];
            });
        });
        return {
            viewBox: svg.getAttribute('viewBox'),
            role: svg.getAttribute('role'),
            textCount: textNodes.length,
            minFontSize: Math.min(...textNodes.map((node) => parseFloat(getComputedStyle(node).fontSize))),
            outOfBounds,
            xAxisTitleCount: xAxisTitles.length,
            axisCollisions,
            formulaGuideOverflows,
            interactive: svg.getAttribute('data-interactive-tooltips'),
            triggerCount: triggers.length,
            tooltipCount: tooltips.length,
            hiddenTooltipCount: tooltips.filter((tooltip) => {
                const style = getComputedStyle(tooltip);
                return style.visibility === 'hidden' && Number(style.opacity) === 0;
            }).length,
            tooltipTextCollisions,
            markerTextCollisions,
            minimumHitRadius: hitTargets.length ? Math.min(...hitTargets.map((target) => Number(target.getAttribute('r')))) : null,
        };
    });
}

async function assertTooltipInteractions(page, svgUrl, expectedCount) {
    await page.goto(svgUrl, { waitUntil: 'load' });
    const trigger = page.locator('[data-role="annotation-trigger"]').first();
    const hitTarget = trigger.locator('[data-role="annotation-hit"]');
    const tooltip = trigger.locator('[data-role="annotation-tooltip"]');
    const focusRing = trigger.locator('[data-role="annotation-focus-ring"]');
    assert(await page.locator('[data-role="annotation-trigger"]').count() === expectedCount, `${svgUrl} trigger count changed`);

    const waitForTooltip = async (visible) => {
        for (let attempt = 0; attempt < 50; attempt += 1) {
            const state = await tooltip.evaluate((candidate) => {
                const style = getComputedStyle(candidate);
                return { visibility: style.visibility, opacity: Number(style.opacity) };
            });
            if (
                (visible && state.visibility === 'visible' && state.opacity > 0.99) ||
                (!visible && state.visibility === 'hidden' && state.opacity === 0)
            ) {
                return;
            }
            await page.waitForTimeout(25);
        }
        throw new Error(`${svgUrl} tooltip did not become ${visible ? 'visible' : 'hidden'}`);
    };

    await hitTarget.hover();
    await waitForTooltip(true);
    await page.mouse.move(8, 8);
    await waitForTooltip(false);

    await trigger.focus();
    await waitForTooltip(true);
    assert(Number(await focusRing.evaluate((node) => getComputedStyle(node).opacity)) > 0.99, `${svgUrl} has no visible focus ring`);
    if (expectedCount > 1) {
        const secondHitTarget = page.locator('[data-role="annotation-trigger"]').nth(1).locator('[data-role="annotation-hit"]');
        await secondHitTarget.hover();
        await page.waitForTimeout(200);
        const visibleTooltipIndexes = await page.locator('[data-role="annotation-tooltip"]').evaluateAll((nodes) =>
            nodes.flatMap((node, index) => {
                const style = getComputedStyle(node);
                return style.visibility === 'visible' && Number(style.opacity) > 0.99 ? [index] : [];
            }),
        );
        assert(
            visibleTooltipIndexes.length === 1 && visibleTooltipIndexes[0] === 1,
            `${svgUrl} shows competing focus/hover callouts: ${JSON.stringify(visibleTooltipIndexes)}`,
        );
    }
    await page.mouse.click(8, 8);
    await waitForTooltip(false);

    await page.keyboard.press('Tab');
    assert(await trigger.evaluate((node) => document.activeElement === node), `${svgUrl} first point is not reachable with Tab`);
    await waitForTooltip(true);
    await page.mouse.click(8, 8);
    await waitForTooltip(false);

    await hitTarget.click();
    await waitForTooltip(true);
    await page.mouse.click(8, 8);
    await waitForTooltip(false);

    await page.emulateMedia({ media: 'print' });
    const visibleInPrint = await page.locator('[data-role="annotation-tooltip"]').evaluateAll((nodes) =>
        nodes.every((node) => {
            const style = getComputedStyle(node);
            return style.visibility === 'visible' && Number(style.opacity) === 1;
        }),
    );
    assert(visibleInPrint, `${svgUrl} hides key explanations when printed`);
    await page.emulateMedia({ media: 'screen' });
}

async function assertTouchTooltipInteraction(page, svgUrl) {
    await page.goto(svgUrl, { waitUntil: 'load' });
    const trigger = page.locator('[data-role="annotation-trigger"]').first();
    const hitTarget = trigger.locator('[data-role="annotation-hit"]');
    const tooltip = trigger.locator('[data-role="annotation-tooltip"]');
    await hitTarget.tap();
    await page.waitForTimeout(200);
    const shown = await tooltip.evaluate((node) => {
        const style = getComputedStyle(node);
        return style.visibility === 'visible' && Number(style.opacity) > 0.99;
    });
    assert(shown, `${svgUrl} does not show its explanation after a touch tap`);
    await page.touchscreen.tap(8, 8);
    await page.waitForTimeout(200);
    const hidden = await tooltip.evaluate((node) => {
        const style = getComputedStyle(node);
        return style.visibility === 'hidden' && Number(style.opacity) === 0;
    });
    assert(hidden, `${svgUrl} keeps a touch tooltip open after tapping elsewhere`);
}

async function assertEmbeddedTouchTooltipInteraction(page, chapterUrl) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    const viewport = page.locator('.formula-chart__viewport').first();
    const frame = page.locator('.formula-chart__frame').first();
    await frame.scrollIntoViewIfNeeded();
    const content = frame.contentFrame();
    const trigger = content.locator('[data-role="annotation-trigger"]').first();
    const tooltip = trigger.locator('[data-role="annotation-tooltip"]');
    await trigger.locator('[data-role="annotation-hit"]').tap();
    await page.waitForTimeout(200);
    const viewportBox = await viewport.boundingBox();
    const tooltipBox = await tooltip.boundingBox();
    const state = await tooltip.evaluate((node) => {
        const style = getComputedStyle(node);
        return {
            visible: style.visibility === 'visible' && Number(style.opacity) > 0.99,
            transform: node.getAttribute('transform'),
        };
    });
    assert(state.visible, 'embedded touch tap did not show its callout');
    assert(state.transform === null, `touch tap retained a competing hover transform: ${state.transform}`);
    assert(
        tooltipBox.x >= viewportBox.x - 1 && tooltipBox.x + tooltipBox.width <= viewportBox.x + viewportBox.width + 1,
        `embedded touch tap leaves its callout clipped: ${JSON.stringify({ viewportBox, tooltipBox })}`,
    );
    // Tap the chapter margin next to the chart. The top-left corner can
    // activate the mobile book navigation via Chrome's touch hit testing.
    await page.touchscreen.tap(Math.floor(viewportBox.x / 3), Math.round(viewportBox.y + viewportBox.height / 2));
    await page.waitForTimeout(200);
    assert(page.url() === chapterUrl, 'tapping the margin navigated away from the lesson');
    const hidden = await tooltip.evaluate((node) => {
        const style = getComputedStyle(node);
        return style.visibility === 'hidden' && Number(style.opacity) === 0;
    });
    assert(hidden, 'embedded touch callout stayed open after tapping outside the chart');
}

async function assertEmbeddedKeyboardInteraction(page, chapterUrl) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    const frame = page.locator('.formula-chart__frame').first();
    assert(await frame.count() === 1, 'interactive chart must use a keyboard-enterable SVG frame');
    await frame.scrollIntoViewIfNeeded();
    const content = frame.contentFrame();
    await content.locator('svg[data-interactive-tooltips="true"]').waitFor();
    await frame.evaluate((node) => {
        const before = document.createElement('button');
        before.id = 'formula-chart-keyboard-start';
        node.before(before);
        before.focus();
    });
    await page.keyboard.press('Tab');
    await page.waitForTimeout(200);
    const state = {
        parentFocused: await frame.evaluate((node) => document.activeElement === node),
        childRole: await content.locator(':focus').first().getAttribute('data-role'),
        visibleTooltipCount: await content.locator('[data-role="annotation-tooltip"]').evaluateAll((tooltips) =>
            tooltips.filter((tooltip) => {
                const style = getComputedStyle(tooltip);
                return style.visibility === 'visible' && Number(style.opacity) > 0.99;
            }).length,
        ),
    };
    assert(state.parentFocused, 'Tab did not enter the embedded SVG document');
    assert(state.childRole === 'annotation-trigger', `Tab focused ${state.childRole} instead of a chart point`);
    assert(state.visibleTooltipCount === 1, `Tab showed ${state.visibleTooltipCount} embedded callouts instead of one`);
    await page.mouse.click(8, 8);
    await page.waitForTimeout(200);
    const visibleAfterOutsideClick = await content.locator('[data-role="annotation-tooltip"]').evaluateAll((tooltips) =>
        tooltips.filter((tooltip) => {
            const style = getComputedStyle(tooltip);
            return style.visibility === 'visible' && Number(style.opacity) > 0.99;
        }).length,
    );
    assert(visibleAfterOutsideClick === 0, `outside click left ${visibleAfterOutsideClick} embedded callouts open`);
}

async function assertEmbeddedPrintLayout(page, chapterUrl) {
    await page.emulateMedia({ media: 'print' });
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    const frame = page.locator('.formula-chart__frame').first();
    await frame.scrollIntoViewIfNeeded();
    await frame.contentFrame().locator('svg').waitFor();
    const state = await page.evaluate(() => {
        const figure = document.querySelector('.formula-chart--interactive');
        const viewport = figure.querySelector('.formula-chart__viewport');
        const graphic = figure.querySelector('.formula-chart__frame');
        return {
            figureWidth: figure.getBoundingClientRect().width,
            viewportClientWidth: viewport.clientWidth,
            viewportScrollWidth: viewport.scrollWidth,
            graphicWidth: graphic.getBoundingClientRect().width,
            graphicHeight: graphic.getBoundingClientRect().height,
        };
    });
    assert(state.graphicWidth <= state.viewportClientWidth + 1, `print clips the chart: ${JSON.stringify(state)}`);
    assert(state.viewportScrollWidth <= state.viewportClientWidth + 1, `print keeps a horizontal scroll area: ${JSON.stringify(state)}`);
    assert(
        Math.abs(state.graphicWidth / state.graphicHeight - 960 / 680) < 0.01,
        `print distorts the SVG aspect ratio: ${JSON.stringify(state)}`,
    );
}

async function assertResponsiveKeyboardPanning(page, chapterUrl) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    const frame = page.locator('.formula-chart__frame').first();
    await frame.scrollIntoViewIfNeeded();
    const content = frame.contentFrame();
    const triggers = content.locator('[data-role="annotation-trigger"]');
    await triggers.first().waitFor();
    await frame.evaluate((node) => {
        const before = document.createElement('button');
        before.id = 'formula-chart-pan-start';
        node.before(before);
        before.focus();
    });

    for (let index = 0; index < await triggers.count(); index += 1) {
        await page.keyboard.press('Tab');
        await page.waitForTimeout(100);
        const tooltipBox = await triggers.nth(index).locator('[data-role="annotation-tooltip"]').boundingBox();
        const state = await frame.evaluate((node) => {
            const viewport = node.closest('.formula-chart__viewport');
            const frameBox = node.getBoundingClientRect();
            return {
                frameLeft: frameBox.left,
                visibleLeft: viewport.scrollLeft,
                visibleRight: viewport.scrollLeft + viewport.clientWidth,
            };
        });
        const localTooltipLeft = tooltipBox.x - state.frameLeft;
        const localTooltipRight = localTooltipLeft + tooltipBox.width;
        assert(
            localTooltipLeft >= state.visibleLeft - 1 && localTooltipRight <= state.visibleRight + 1,
            `responsive Tab ${index + 1} leaves its callout clipped: ${JSON.stringify({ state, tooltipBox, localTooltipLeft, localTooltipRight })}`,
        );
    }
}

async function assertResponsiveHoverPlacement(page, chapterUrl) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    const viewport = page.locator('.formula-chart__viewport').first();
    const frame = page.locator('.formula-chart__frame').first();
    await frame.scrollIntoViewIfNeeded();
    const content = frame.contentFrame();
    await content.locator('[data-role="annotation-hit"]').first().hover();
    await page.waitForTimeout(150);
    const viewportBox = await viewport.boundingBox();
    const tooltip = content.locator('[data-role="annotation-tooltip"]').first();
    const tooltipBox = await tooltip.boundingBox();
    const visible = await tooltip.evaluate((node) => {
        const style = getComputedStyle(node);
        return style.visibility === 'visible' && Number(style.opacity) > 0.99;
    });
    assert(visible, `${chapterUrl}: responsive hover lost the active callout while repositioning it`);
    assert(
        tooltipBox.x >= viewportBox.x - 1 && tooltipBox.x + tooltipBox.width <= viewportBox.x + viewportBox.width + 1,
        `responsive hover leaves its callout clipped: ${JSON.stringify({ viewportBox, tooltipBox })}`,
    );
}

async function assertAllEmbeddedTooltipGeometry(page, chapterUrl, expectedFrameCount) {
    await page.goto(chapterUrl, { waitUntil: 'domcontentloaded' });
    await page.locator('details').evaluateAll((details) => details.forEach((item) => { item.open = true; }));
    const figures = page.locator('.formula-chart--interactive');
    assert(await figures.count() === expectedFrameCount, `${chapterUrl} interactive figure count changed`);
    for (let figureIndex = 0; figureIndex < expectedFrameCount; figureIndex += 1) {
        const figure = figures.nth(figureIndex);
        const viewport = figure.locator('.formula-chart__viewport');
        const frame = figure.locator('.formula-chart__frame');
        await frame.scrollIntoViewIfNeeded();
        const content = frame.contentFrame();
        const triggers = content.locator('[data-role="annotation-trigger"]');
        await triggers.first().waitFor();
        const indexes = [...new Set([0, await triggers.count() - 1])];
        for (const triggerIndex of indexes) {
            const trigger = triggers.nth(triggerIndex);
            const tooltip = trigger.locator('[data-role="annotation-tooltip"]');
            await frame.evaluate((node, index) => {
                const id = `formula-chart-all-geometry-${index}`;
                document.getElementById(id)?.remove();
                const before = document.createElement('button');
                before.id = id;
                node.before(before);
                before.focus();
            }, figureIndex);
            for (let tabIndex = 0; tabIndex <= triggerIndex; tabIndex += 1) {
                await page.keyboard.press('Tab');
            }
            await page.waitForTimeout(220);
            const viewportBox = await viewport.boundingBox();
            const tooltipBox = await tooltip.boundingBox();
            const visible = await tooltip.evaluate((node) => {
                const style = getComputedStyle(node);
                return style.visibility === 'visible' && Number(style.opacity) > 0.99;
            });
            assert(visible, `${chapterUrl} frame ${figureIndex + 1} trigger ${triggerIndex + 1} did not show`);
            assert(
                tooltipBox.x >= viewportBox.x - 1 && tooltipBox.x + tooltipBox.width <= viewportBox.x + viewportBox.width + 1,
                `${chapterUrl} frame ${figureIndex + 1} trigger ${triggerIndex + 1} is clipped: ${JSON.stringify({ viewportBox, tooltipBox })}`,
            );
            await page.mouse.click(8, 8);
        }
    }
}

const chapterScenarios = [
    {
        key: 'chapter1',
        pageName: 'chapter1.html',
        assetSubdir: 'chapter1',
        svgCount: 29, // The eight exercises use live lab charts in place of embedded answer SVGs.
        figureCount: 21,
        frameCount: 21,
        imageCount: 0,
        firstGraphic: 'iframe',
        noXAxis: new Set(['rotation-and-stat-dps.svg', 'weighted-combat-power.svg']),
        xAxisCounts: null,
        touchSvg: 'damage-models.svg',
        checkAllEmbeddedGeometry: true,
        strictTooltipTextCollisions: true,
        strictMarkerTextCollisions: true,
        minimumFontSize: 11,
        interactiveCounts: {
            'damage-models.svg': 5,
            'negative-armor.svg': 3,
            'level-scaled-armor.svg': 2,
            'diminishing-returns.svg': 1,
            'critical-expectation.svg': 1,
            'hit-evasion.svg': 1,
            'cooldown-reduction.svg': 1,
            'energy-regeneration.svg': 1,
            'combo-damage.svg': 1,
            'combo-score.svg': 1,
            'attack-speed-dps.svg': 2,
            'exercise-armor-curve.svg': 3,
            'damage-randomness.svg': 1,
            'growth-curves.svg': 1,
            'weighted-combat-power.svg': 1,
            'nonlinear-combat-power.svg': 1,
            'cooldown-budget.svg': 1,
            'mana-regeneration.svg': 1,
            'rage-generation.svg': 1,
            'skill-scaling.svg': 1,
            'frame-advantage.svg': 1,
            'rotation-and-stat-dps.svg': 1,
            'exercise-1-damage-models.svg': 1,
            'exercise-2-critical-choice.svg': 1,
            'exercise-3-cooldown-dps.svg': 1,
            'exercise-4-marginal-gain.svg': 1,
            'exercise-6-prd.svg': 1,
            'exercise-7-rotation.svg': 1,
            'exercise-8-diagnosis.svg': 1,
        },
    },
    {
        key: 'chapter2',
        pageName: 'chapter2.html',
        assetSubdir: 'chapter2',
        svgCount: 27, // Four standalone exercise SVGs have live in-chapter counterparts.
        figureCount: 23,
        frameCount: 13,
        imageCount: 10,
        strictMarkerTextCollisions: true,
        strictTooltipTextCollisions: true,
        firstGraphic: 'img',
        noXAxis: null,
        xAxisCounts: {
            'experience-models.svg': 4,
            'piecewise-experience.svg': 1,
            'attribute-growth.svg': 4,
            'milestone-growth.svg': 1,
            'enhancement-investment.svg': 2,
            'synergy-effect-power.svg': 2,
            'power-compression.svg': 2,
            'breakthrough-attribute.svg': 1,
            'rebirth-loop.svg': 3,
            'pokemon-stats.svg': 2,
            'mmo-growth.svg': 2,
            'level-stat-squish.svg': 2,
            'level-gap-control.svg': 1,
            'inflation-control.svg': 1,
            'choice-rate-suppression.svg': 1,
            'reward-cadence.svg': 1,
            'exercise-log-growth.svg': 1,
            'exercise-route-balance.svg': 1,
            'exercise-rebirth.svg': 3,
        },
        touchSvg: 'piecewise-experience.svg',
        checkAllEmbeddedGeometry: true,
        interactiveCounts: {
            'breakthrough-attribute.svg': 1,
            'choice-rate-suppression.svg': 1,
            'enhancement-investment.svg': 2,
            'exercise-log-growth.svg': 1,
            'exercise-rebirth.svg': 2,
            'exercise-route-balance.svg': 1,
            'growth-cliff.svg': 1,
            'inflation-control.svg': 2,
            'level-gap-control.svg': 1,
            'level-stat-squish.svg': 2,
            'milestone-growth.svg': 1,
            'mmo-growth.svg': 2,
            'piecewise-experience.svg': 2,
            'power-compression.svg': 2,
            'rebirth-loop.svg': 2,
            'reward-cadence.svg': 1,
        },
    },
    {
        key: 'chapter3',
        pageName: 'chapter3.html',
        assetSubdir: 'chapter3',
        figureCount: 22,
        frameCount: 14,
        imageCount: 8,
        firstGraphic: 'img',
        noXAxis: null,
        xAxisCounts: {
            'affix-level-weight.svg': 1,
            'affix-synergy.svg': 1,
            'artifact-score.svg': 0,
            'attribute-correlation.svg': 3,
            'chapter-summary.svg': 0,
            'combination-explosion.svg': 1,
            'dnf-enhancement.svg': 2,
            'enhancement-curves.svg': 1,
            'equipment-score.svg': 0,
            'exercise-ssr-pity.svg': 2,
            'failure-penalty.svg': 1,
            'mixed-build.svg': 1,
            'pity-expectation.svg': 2,
            'prd-probability.svg': 1,
            'quality-clamp.svg': 1,
            'rarity-growth.svg': 1,
            'roll-mapping.svg': 2,
            'set-activation.svg': 1,
            'set-power-synergy.svg': 1,
            'set-roi.svg': 2,
            'total-cost-time.svg': 1,
            'upgrade-cost.svg': 1,
        },
        touchSvg: 'enhancement-curves.svg',
        checkAllEmbeddedGeometry: true,
        interactiveCounts: {
            'affix-level-weight.svg': 1,
            'affix-synergy.svg': 1,
            'artifact-score.svg': 1,
            'combination-explosion.svg': 1,
            'dnf-enhancement.svg': 1,
            'enhancement-curves.svg': 2,
            'exercise-ssr-pity.svg': 2,
            'failure-penalty.svg': 1,
            'pity-expectation.svg': 1,
            'prd-probability.svg': 1,
            'roll-mapping.svg': 1,
            'set-activation.svg': 3,
            'set-roi.svg': 1,
            'total-cost-time.svg': 1,
        },
    },
    {
        key: 'chapter4',
        pageName: 'chapter4.html',
        assetSubdir: 'chapter4',
        figureCount: 17,
        frameCount: 13,
        imageCount: 4,
        firstGraphic: 'img',
        noXAxis: null,
        xAxisCounts: {
            'build-diversity.svg': 0,
            'build-floor.svg': 1,
            'build-score.svg': 0,
            'combo-benefit.svg': 0,
            'combo-depth-tradeoff.svg': 2,
            'combo-score.svg': 0,
            'cooldown-reduction.svg': 2,
            'damage-growth-models.svg': 2,
            'efficiency-models.svg': 1,
            'resource-stack-damage.svg': 1,
            'rotation-dps.svg': 1,
            'rotation-utilization.svg': 0,
            'skill-damage-model.svg': 0,
            'skill-level-growth.svg': 1,
            'stacking-diminishing-bonus.svg': 2,
            'talent-effect.svg': 1,
            'talent-point-curve.svg': 1,
        },
        touchSvg: 'damage-growth-models.svg',
        checkAllEmbeddedGeometry: true,
        strictTooltipTextCollisions: true,
        strictMarkerTextCollisions: true,
        interactiveCounts: {
            'build-diversity.svg': 2,
            'build-floor.svg': 1,
            'combo-benefit.svg': 2,
            'combo-depth-tradeoff.svg': 2,
            'cooldown-reduction.svg': 2,
            'damage-growth-models.svg': 2,
            'efficiency-models.svg': 1,
            'resource-stack-damage.svg': 1,
            'rotation-dps.svg': 2,
            'skill-level-growth.svg': 2,
            'stacking-diminishing-bonus.svg': 2,
            'talent-effect.svg': 1,
            'talent-point-curve.svg': 2,
        },
    },
    {
        key: 'chapter5',
        pageName: 'chapter5.html',
        assetSubdir: 'chapter5',
        figureCount: 18,
        frameCount: 14,
        imageCount: 4,
        firstGraphic: 'iframe',
        noXAxis: null,
        xAxisCounts: {
            'adaptive-tax-controller.svg': 2,
            'adaptive-tax-inputs.svg': 1,
            'auction-fee.svg': 1,
            'consumption-balance.svg': 2,
            'currency-value-anchors.svg': 2,
            'economy-control.svg': 1,
            'equipment-trade-binding.svg': 1,
            'inflation-monitoring.svg': 1,
            'merit-cap.svg': 1,
            'production-growth.svg': 1,
            'recycling-reward.svg': 2,
            'rmt-risk-score.svg': 1,
            'season-conversion.svg': 1,
            'season-rewards.svg': 3,
            'token-price-supply.svg': 1,
            'token-sustainability.svg': 1,
            'token-value-return.svg': 1,
            'transaction-tax.svg': 2,
        },
        touchSvg: 'transaction-tax.svg',
        checkAllEmbeddedGeometry: true,
        strictTooltipTextCollisions: true,
        strictMarkerTextCollisions: true,
        interactiveCounts: {
            'adaptive-tax-controller.svg': 1,
            'auction-fee.svg': 1,
            'consumption-balance.svg': 1,
            'currency-value-anchors.svg': 1,
            'equipment-trade-binding.svg': 1,
            'inflation-monitoring.svg': 1,
            'merit-cap.svg': 1,
            'production-growth.svg': 1,
            'recycling-reward.svg': 1,
            'rmt-risk-score.svg': 1,
            'season-rewards.svg': 1,
            'token-price-supply.svg': 1,
            'token-sustainability.svg': 1,
            'transaction-tax.svg': 1,
        },
    },
    {
        key: 'chapter6',
        pageName: 'chapter6.html',
        assetSubdir: 'chapter6',
        figureCount: 22,
        frameCount: 22,
        imageCount: 0,
        firstGraphic: 'iframe',
        noXAxis: null,
        xAxisCounts: null,
        touchSvg: 'soft-pity-hazard.svg',
        checkAllEmbeddedGeometry: true,
        strictTooltipTextCollisions: true,
        strictMarkerTextCollisions: true,
        minimumFontSize: 11,
        interactiveCounts: Object.fromEntries([
            'geometric-first-success', 'prd-hazard-reset', 'hard-pity-effective-rate',
            'soft-pity-hazard', 'carryover-future-choice', 'weighted-drop-pool',
            'rarity-power-law', 'smart-loot-normalization', 'expected-wait-comparison',
            'spread-and-quantiles', 'luck-score-proxy', 'summary-geometric',
            'summary-prd', 'summary-hard-pity', 'target-up-guarantee',
            'exercise-6-1', 'exercise-6-2', 'exercise-6-3', 'exercise-6-4',
            'exercise-6-5', 'exercise-6-6', 'exercise-6-7',
        ].map((slug) => [`${slug}.svg`, 1])),
    },
];

async function verifyChapterScenario(browser, baseUrl, scenario) {
    const chapterUrl = `${baseUrl}/html/${scenario.pageName}`;
    const fileChapterUrl = pathToFileURL(path.join(repoRoot, 'html', scenario.pageName)).href;
    const prefix = scenario.key;
    const page = await browser.newPage({ javaScriptEnabled: false });
    for (const viewport of [
        [1280, 900],
        [1180, 900],
        [1024, 900],
        [769, 900],
        [375, 812],
        [320, 812],
    ]) {
        const result = await inspectViewport(page, chapterUrl, ...viewport, scenario.figureCount);
        assert(result.count === scenario.figureCount, `${prefix}: expected ${scenario.figureCount} figures, received ${result.count}`);
        assert(result.frameCount === scenario.frameCount, `${prefix}: expected ${scenario.frameCount} frames, received ${result.frameCount}`);
        assert(result.imageCount === scenario.imageCount, `${prefix}: expected ${scenario.imageCount} images, received ${result.imageCount}`);
        assert(result.loadedGraphics === scenario.figureCount, `${prefix}: only ${result.loadedGraphics} graphics loaded`);
        assert(result.interactiveRootCount === scenario.frameCount, `${prefix}: expected ${scenario.frameCount} interactive roots`);
        assert(result.titledFrameCount === scenario.frameCount, `${prefix}: expected ${scenario.frameCount} titled frames`);
        assert(result.openLinkCount === scenario.frameCount, `${prefix}: expected ${scenario.frameCount} open-chart links`);
        assert(result.firstGraphicState.localName === scenario.firstGraphic, `${prefix}: first graphic is ${result.firstGraphicState.localName}`);
        assert(result.firstGraphicState.intrinsicWidth === 960, `${prefix}: SVG width is ${result.firstGraphicState.intrinsicWidth}`);
        assert(result.firstGraphicState.intrinsicHeight === 680, `${prefix}: SVG height is ${result.firstGraphicState.intrinsicHeight}`);
        assert(result.firstInteractiveGraphicState !== null, `${prefix}: no interactive SVG frame found`);
        assert(
            result.firstInteractiveGraphicState.childScrollWidth <= result.firstInteractiveGraphicState.childViewportWidth + 1,
            `${prefix}: embedded SVG is horizontally clipped: ${JSON.stringify(result.firstInteractiveGraphicState)}`,
        );
        assert(
            result.firstInteractiveGraphicState.childScrollHeight <= result.firstInteractiveGraphicState.childViewportHeight + 1,
            `${prefix}: embedded SVG is vertically clipped: ${JSON.stringify(result.firstInteractiveGraphicState)}`,
        );
        assert(result.viewerDisplay === 'block', `${prefix}: chart viewer display is ${result.viewerDisplay}`);
        assert(result.viewerRadius >= 12, `${prefix}: chart radius is ${result.viewerRadius}px`);
        assert(result.marginTop >= 24, `${prefix}: chart spacing is ${result.marginTop}px`);
        assert(result.captionSize >= 12 && result.captionSize <= 15, `${prefix}: caption size is ${result.captionSize}px`);
        assert(result.captionBadgeContrast >= 4.5, `${prefix}: badge contrast is ${result.captionBadgeContrast}`);
        assert(result.scrollWidth <= result.viewportWidth + 1, `${prefix}: page has horizontal overflow`);
        if (viewport[0] >= 1280) {
            assert(result.viewerOverflow === 'hidden', `${prefix}: desktop viewer overflow is ${result.viewerOverflow}`);
            assert(result.graphicWidth <= result.figureWidth + 0.5, `${prefix}: desktop graphic overflows its figure`);
            assert(
                result.graphicWidth >= result.firstGraphicState.intrinsicWidth * 0.92,
                `${prefix}: desktop chart text is scaled too small: ${result.graphicWidth}/${result.firstGraphicState.intrinsicWidth}`,
            );
        } else {
            assert(result.viewerOverflowX === 'auto', `${prefix}: narrow viewer overflow-x is ${result.viewerOverflowX}`);
            assert(result.graphicWidth >= 960, `${prefix}: narrow chart width is ${result.graphicWidth}`);
            assert(result.viewerScrollWidth > result.viewerClientWidth, `${prefix}: narrow chart has no internal scrolling`);
            assert(result.captionHint.includes('横向滑动'), `${prefix}: narrow scroll hint is missing: ${result.captionHint}`);
            assert(result.captionHintContrast >= 4.5, `${prefix}: scroll hint contrast is ${result.captionHintContrast}`);
        }
    }

    const printPage = await browser.newPage({ viewport: { width: 816, height: 1056 }, javaScriptEnabled: false });
    await assertEmbeddedPrintLayout(printPage, chapterUrl);
    await printPage.close();

    const svgPage = await browser.newPage({ viewport: { width: 960, height: 680 }, javaScriptEnabled: false });
    const svgDirectory = path.join(repoRoot, 'html', 'assets', 'formula-charts', scenario.assetSubdir);
    const svgNames = fs.readdirSync(svgDirectory).filter((name) => name.endsWith('.svg')).sort();
    const svgCount = scenario.svgCount ?? scenario.figureCount;
    assert(svgNames.length === svgCount, `${prefix}: expected ${svgCount} SVG files, received ${svgNames.length}`);
    for (const svgName of svgNames) {
        const svgUrl = `${baseUrl}/html/assets/formula-charts/${scenario.assetSubdir}/${svgName}`;
        const result = await inspectStandaloneSvg(svgPage, svgUrl);
        assert(result.viewBox === '0 0 960 680', `${prefix}/${svgName} has viewBox ${result.viewBox}`);
        assert(result.role === 'img', `${prefix}/${svgName} has role ${result.role}`);
        assert(result.textCount >= 12, `${prefix}/${svgName} has too little standalone explanation`);
        assert(result.minFontSize >= (scenario.minimumFontSize || 10), `${prefix}/${svgName} uses ${result.minFontSize}px text`);
        assert(result.outOfBounds.length === 0, `${prefix}/${svgName} has out-of-bounds text: ${JSON.stringify(result.outOfBounds)}`);
        if (scenario.xAxisCounts !== null) {
            assert(
                result.xAxisTitleCount === (scenario.xAxisCounts[svgName] || 0),
                `${prefix}/${svgName} has ${result.xAxisTitleCount} x-axis titles`,
            );
        } else if (scenario.noXAxis !== null) {
            assert(
                result.xAxisTitleCount === (scenario.noXAxis.has(svgName) ? 0 : 1),
                `${prefix}/${svgName} has ${result.xAxisTitleCount} x-axis titles`,
            );
        }
        assert(result.axisCollisions.length === 0, `${prefix}/${svgName} has x-axis collisions: ${JSON.stringify(result.axisCollisions)}`);
        assert(
            result.formulaGuideOverflows.length === 0,
            `${prefix}/${svgName} has formula-guide overflow: ${JSON.stringify(result.formulaGuideOverflows)}`,
        );
        if (scenario.strictTooltipTextCollisions) {
            assert(
                result.tooltipTextCollisions.length === 0,
                `${prefix}/${svgName} has tooltip/text collisions: ${JSON.stringify(result.tooltipTextCollisions)}`,
            );
        }
        if (scenario.strictMarkerTextCollisions) {
            assert(
                result.markerTextCollisions.length === 0,
                `${prefix}/${svgName} has marker/text collisions: ${JSON.stringify(result.markerTextCollisions)}`,
            );
        }
        const expectedTriggerCount = scenario.interactiveCounts[svgName] || 0;
        assert(result.triggerCount === expectedTriggerCount, `${prefix}/${svgName} has ${result.triggerCount} tooltip triggers`);
        assert(result.tooltipCount === expectedTriggerCount, `${prefix}/${svgName} has ${result.tooltipCount} tooltip panels`);
        if (expectedTriggerCount) {
            assert(result.interactive === 'true', `${prefix}/${svgName} is missing its interactive root flag`);
            assert(result.hiddenTooltipCount === expectedTriggerCount, `${prefix}/${svgName} shows tooltip copy before interaction`);
            assert(result.minimumHitRadius >= 20, `${prefix}/${svgName} hit target radius is ${result.minimumHitRadius}`);
        } else {
            assert(result.interactive === null, `${prefix}/${svgName} should remain static`);
        }
    }
    for (const [svgName, expectedCount] of Object.entries(scenario.interactiveCounts)) {
        await assertTooltipInteractions(
            svgPage,
            `${baseUrl}/html/assets/formula-charts/${scenario.assetSubdir}/${svgName}`,
            expectedCount,
        );
    }

    await assertEmbeddedKeyboardInteraction(page, chapterUrl);
    await assertEmbeddedKeyboardInteraction(page, fileChapterUrl);
    const responsiveKeyboardPage = await browser.newPage({ viewport: { width: 320, height: 812 } });
    await assertResponsiveKeyboardPanning(responsiveKeyboardPage, chapterUrl);
    await assertResponsiveKeyboardPanning(responsiveKeyboardPage, fileChapterUrl);
    await responsiveKeyboardPage.close();
    const responsiveHoverPage = await browser.newPage({ viewport: { width: 769, height: 900 } });
    await assertResponsiveHoverPlacement(responsiveHoverPage, chapterUrl);
    await responsiveHoverPage.close();
    if (scenario.checkAllEmbeddedGeometry) {
        const allGeometryPage = await browser.newPage({ viewport: { width: 320, height: 812 } });
        await assertAllEmbeddedTooltipGeometry(allGeometryPage, chapterUrl, scenario.frameCount);
        await allGeometryPage.close();
    }
    const touchPage = await browser.newPage({ viewport: { width: 320, height: 812 }, hasTouch: true, isMobile: true });
    await assertTouchTooltipInteraction(
        touchPage,
        `${baseUrl}/html/assets/formula-charts/${scenario.assetSubdir}/${scenario.touchSvg}`,
    );
    await assertEmbeddedTouchTooltipInteraction(touchPage, fileChapterUrl);
    await touchPage.close();
    await svgPage.close();
    await page.close();
}

(async () => {
    const defaultChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
    const executablePath = process.env.CHROME_PATH || (fs.existsSync(defaultChrome) ? defaultChrome : undefined);
    const { server, baseUrl } = await startStaticServer();
    const browser = await chromium.launch({ headless: true, executablePath });
    try {
        const selectedScenarios = process.env.FORMULA_CHART_CHAPTER
            ? chapterScenarios.filter((scenario) => scenario.key === process.env.FORMULA_CHART_CHAPTER)
            : chapterScenarios;
        assert(selectedScenarios.length > 0, `unknown FORMULA_CHART_CHAPTER=${process.env.FORMULA_CHART_CHAPTER}`);
        for (const scenario of selectedScenarios) {
            await verifyChapterScenario(browser, baseUrl, scenario);
        }
        process.stdout.write(`Formula chart browser checks passed for ${selectedScenarios.map((scenario) => scenario.key).join(', ')} layout and tooltip interactions.\n`);
    } finally {
        await browser.close();
        await new Promise((resolve, reject) => server.close((error) => error ? reject(error) : resolve()));
    }
})().catch((error) => {
    process.stderr.write(`${error.stack || error}\n`);
    process.exitCode = 1;
});
