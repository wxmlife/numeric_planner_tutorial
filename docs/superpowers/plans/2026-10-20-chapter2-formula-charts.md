# Chapter 2 Formula Charts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate, embed, and verify 27 standalone-readable SVG formula charts covering all 51 in-scope formula items in Chapter 2.

**Architecture:** Extract the narrow reusable SVG canvas, primitive renderers, interaction protocol, manifest lifecycle, and document injection machinery from the Chapter 1 generator without changing Chapter 1 output. Keep chapter-specific mathematics, chart specs, and special renderers in thin Chapter 1 and Chapter 2 modules. Drive both chapters through an explicit chapter configuration object so paths, formula counts, labels, cache keys, and interaction slugs cannot drift.

**Tech Stack:** Python 3 standard library, deterministic SVG, unittest, Node.js + Playwright browser checks, Markdown/HTML asset embedding.

**Spec:** `docs/superpowers/specs/2026-10-20-chapter2-formula-charts.md`

## Global Constraints

- Preserve all 22 Chapter 1 SVG files byte-for-byte and retain its 12 interactive/10 static split.
- Cover 49 display formulas plus Formula 14A and Formula 20A exactly once across 27 Chapter 2 charts.
- Use the visible title format `公式 N · 名称 ：表达式`.
- Every SVG must remain independently readable and contain formula mapping, reading guidance, parameter/unit context, and a takeaway.
- Key-point prose is hidden by default and revealed only through hover, Tab focus, or tap; legends and formula names remain visible.
- Do not silently repair source formulas; expose assumptions and contradictions in the chart copy.
- Keep SVG dimensions at 960×680 and reuse the existing CSS classes and postMessage interaction protocol.
- Preserve answer confidentiality by keeping exercise charts inside their originating `<details>` blocks.

## Review Focus

- Formula-signature drift must fail loudly instead of shifting all later chart mappings.
- List-hosted formulas and multi-formula paragraphs must receive figures after the correct semantic host.
- Formula 14A/20A coverage must not disturb the 1–49 display-formula sequence.
- Interactive iframe behavior must still work under `file://`, narrow viewports, keyboard focus, touch, and print fallback.
- Ambiguous domains and units must be visible in chart copy, especially formulas 5, 7–8, 10, 14, 30–31, 37, 42, and 47–49.

---

### Task 1: Extract the reusable chart core without changing Chapter 1

**Files:**
- Create: `tools/formula_chart_core.py`
- Modify: `tools/generate_formula_charts.py`
- Create: `tests/test_formula_chart_core.py`
- Test: `tests/test_formula_charts.py`

**Interfaces:**
- Produces: `ChapterChartConfig`, reusable `SvgCanvas`, primitive chart renderers, `generate_all(config, output_dir)`, `formula_figure_markup(config, spec)`, and `inject_formula_figures(config, document, html_mode)`.
- Preserves: public imports and CLI behavior currently exercised from `tools.generate_formula_charts`.

- [ ] Add a regression test that snapshots freshly rendered Chapter 1 assets before/after the core extraction and asserts byte identity.
- [ ] Run the new regression test and verify it fails because `formula_chart_core` does not exist.
- [ ] Move only shared types/rendering/injection machinery into the core and re-export compatibility names from the Chapter 1 module.
- [ ] Run `python3 -m unittest tests/test_formula_chart_core.py tests/test_formula_charts.py` and verify all tests pass.
- [ ] Record the task result; commit if Git is available.

### Task 2: Specify Chapter 2 formulas, chart groups, and checked mathematics

**Files:**
- Create: `tools/generate_chapter2_formula_charts.py`
- Create: `tests/test_chapter2_formula_charts.py`

**Interfaces:**
- Consumes: `FormulaGuide`, `ChartSpec`, and `ChapterChartConfig` from Task 1.
- Produces: `chapter2_chart_specs()`, 27 stable slugs, a renderer registry, formula signature inventory, and pure mathematical helper functions.

- [ ] Write failing tests for 49 display signatures, Formula 14A/20A anchors, exactly-once coverage, requested title names, renderer completeness, hand-calculated boundaries, and documented ambiguity callouts.
- [ ] Run the Chapter 2 test module and verify failures are due to missing Chapter 2 implementation.
- [ ] Implement the configuration, chart specs, formula guides, example parameters, and pure math helpers without rendering SVGs yet.
- [ ] Run the focused tests and verify formula/mapping/math tests pass.
- [ ] Record the task result; commit if Git is available.

### Task 3: Render deterministic standalone and interactive SVGs

**Files:**
- Modify: `tools/generate_chapter2_formula_charts.py`
- Modify: `tests/test_chapter2_formula_charts.py`

**Interfaces:**
- Consumes: 27 chart specs and core primitives.
- Produces: `render_chapter2_chart(spec) -> str` for every registered slug and deterministic assets with the Chapter 02 label.

- [ ] Add failing tests for XML/accessibility, standalone sections, non-placeholder marks, line-style redundancy, tooltip trigger/focus structure, deterministic generation, and the two mirrored asset trees.
- [ ] Run focused tests and verify the renderer/asset assertions fail.
- [ ] Implement the 27 renderers, using small multiples for conceptually distinct quantities and interaction only for key-point callouts.
- [ ] Generate assets in `assets/formula-charts/chapter2/` and `html/assets/formula-charts/chapter2/`.
- [ ] Run focused tests and verify all rendering tests pass.
- [ ] Record the task result; commit if Git is available.

### Task 4: Inject figures into Markdown, HTML, and cache safely

**Files:**
- Modify: `tools/formula_chart_core.py`
- Modify: `tools/generate_chapter2_formula_charts.py`
- Modify: `chapter2.md`
- Modify: `html/chapter2.html`
- Modify: `cache/conversion_cache.json`
- Modify: `tests/test_chapter2_formula_charts.py`

**Interfaces:**
- Consumes: formula signature inventory, chart specs, and Chapter 2 asset paths.
- Produces: idempotent semantic-host injection, with answer figures retained inside `<details>` and cache key `chapter2.md` synchronized.

- [ ] Add failing tests for ordinary paragraphs, multi-formula hosts, list formulas, details formulas, stale marker replacement, idempotence, correct paths, and cache hash/content.
- [ ] Run focused tests and verify injection assertions fail for the missing figures.
- [ ] Implement signature-aware semantic-host insertion and run the Chapter 2 CLI against checked-in Markdown/HTML/cache.
- [ ] Run Chapter 1 and Chapter 2 Python tests and verify they all pass.
- [ ] Record the task result; commit if Git is available.

### Task 5: Browser, responsive, print, and visual verification

**Files:**
- Modify: `tests/test_formula_charts_browser.cjs`
- Modify only if a failing behavior test requires it: `html/assets/style.css`, `html/assets/script.js`, chart core/renderers.

**Interfaces:**
- Consumes: both chapters' generated pages and assets.
- Produces: scenario-driven browser checks for layout, accessibility, interaction, and print behavior.

- [ ] Add the Chapter 2 browser scenario and verify it fails before the page has matching assets/markup behavior.
- [ ] Parameterize existing Chapter 1 assumptions without reducing its coverage.
- [ ] Run Python and browser suites; fix only failures reproduced by a failing test.
- [ ] Render representative Chapter 2 charts and inspect formula mapping, overflow, tooltip occlusion, labels, and mobile cropping.
- [ ] Run the complete verification suite once more and record exact pass counts.
- [ ] Request one fresh whole-change code review, address Important/Critical findings through RED→GREEN, and record deferred minors.
