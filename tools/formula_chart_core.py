#!/usr/bin/env python3
"""Shared lifecycle helpers for deterministic formula-chart chapters.

The Chapter 1 module remains the compatibility owner of the original SVG
surface and primitive renderers.  This module owns the chapter-neutral
configuration, asset lifecycle, markup, and injection contracts; legacy
types are exposed lazily so importing the two modules never forms a cycle.
"""

from __future__ import annotations

import html
import importlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence


@dataclass(frozen=True)
class ChapterChartConfig:
    """All chapter-specific decisions needed by the shared lifecycle."""

    chapter_key: str
    chapter_label: str
    asset_subdir: str
    cache_key: str
    expected_formula_count: int
    specs: Callable[[], Sequence[Any]]
    renderer: Callable[[Any], str]
    interactive_slugs: frozenset[str]
    width: int = 960
    height: int = 680


def __getattr__(name: str) -> Any:
    """Keep the original public chart types available from the core module."""

    if name in {"FormulaGuide", "ChartSpec", "SvgCanvas"}:
        chapter1 = importlib.import_module("tools.generate_formula_charts")
        return getattr(chapter1, name)
    raise AttributeError(name)


def article_inner_bounds(document: str) -> tuple[int, int]:
    """Return the inner bounds of the first article, including attributed tags."""

    article_open = re.search(r"<article\b[^>]*>", document, re.IGNORECASE)
    if article_open is None:
        raise ValueError("chapter HTML is missing its article boundary")
    article_close = re.search(r"</article\s*>", document[article_open.end() :], re.IGNORECASE)
    if article_close is None:
        raise ValueError("chapter HTML is missing its article boundary")
    return article_open.end(), article_open.end() + article_close.start()


def generate_all(config: ChapterChartConfig, output_dir: Path) -> list[Path]:
    """Generate one chapter's SVG set and update its ownership manifest."""

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    specs = list(config.specs())
    expected_names = {f"{spec.slug}.svg" for spec in specs}
    manifest_path = output_dir / ".formula-chart-manifest.json"
    previously_owned: set[str] = set()
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        generated_names = manifest.get("generated", [])
        if not isinstance(generated_names, list) or not all(isinstance(name, str) for name in generated_names):
            raise ValueError(f"invalid formula chart manifest: {manifest_path}")
        previously_owned = {
            name
            for name in generated_names
            if Path(name).name == name and Path(name).suffix == ".svg"
        }
    for stale_name in previously_owned - expected_names:
        stale_path = output_dir / stale_name
        if stale_path.is_file():
            stale_path.unlink()
    paths = []
    for spec in specs:
        path = output_dir / f"{spec.slug}.svg"
        path.write_text(config.renderer(spec), encoding="utf-8")
        paths.append(path)
    manifest_path.write_text(
        json.dumps({"generated": sorted(expected_names)}, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
    )
    return paths


def _formula_token(number: object) -> str:
    return str(number)


def formula_figure_markup(config: ChapterChartConfig, spec: Any) -> str:
    """Return progressive-enhancement markup for a configured chart."""

    source = f"assets/formula-charts/{config.asset_subdir}/{spec.slug}.svg"
    caption_id = f"formula-chart-caption-{spec.slug}"
    formula_numbers = ",".join(_formula_token(number) for number in spec.formula_numbers)
    if spec.slug in config.interactive_slugs:
        return (
            f"<!-- formula-chart:{spec.slug} -->\n"
            f'<figure class="formula-chart formula-chart--interactive" data-formulas="{formula_numbers}">\n'
            '  <div class="formula-chart__viewport">\n'
            f'    <iframe class="formula-chart__frame" src="{source}" width="{config.width}" height="{config.height}" '
            f'loading="lazy" aria-describedby="{caption_id}" title="交互图表：{html.escape(spec.title, quote=True)}；'
            '悬浮、按 Tab 聚焦或轻点圆点可查看关键说明"></iframe>\n'
            "  </div>\n"
            f'  <figcaption id="{caption_id}"><span>公式图解</span>{html.escape(spec.caption)}'
            f'<a class="formula-chart__open" href="{source}" target="_blank" rel="noopener">单独打开图表</a>'
            "</figcaption>\n"
            "</figure>"
        )
    return (
        f"<!-- formula-chart:{spec.slug} -->\n"
        f'<figure class="formula-chart" data-formulas="{formula_numbers}">\n'
        f'  <a class="formula-chart__link" href="{source}" target="_blank" rel="noopener" '
        f'aria-describedby="{caption_id}" aria-label="打开大图：{html.escape(spec.title, quote=True)}">\n'
        f'    <img src="{source}" alt="{html.escape(spec.alt, quote=True)}" width="{config.width}" height="{config.height}" '
        'loading="lazy" decoding="async">\n'
        "  </a>\n"
        f'  <figcaption id="{caption_id}"><span>公式图解</span>{html.escape(spec.caption)}</figcaption>\n'
        "</figure>"
    )


def inject_formula_figures(
    config: ChapterChartConfig,
    document: str,
    *,
    html_mode: bool,
) -> str:
    """Insert figures after each spec's final display formula, idempotently.

    Chapter-specific semantic host overrides are added by the Chapter 2
    adapter; the default behavior intentionally matches Chapter 1.
    """

    formula_pattern = re.compile(r"\$\$(.*?)\$\$", re.DOTALL)
    if html_mode:
        article_start, article_end = article_inner_bounds(document)
        matches = list(formula_pattern.finditer(document, article_start, article_end))
    else:
        matches = list(formula_pattern.finditer(document))
    if len(matches) != config.expected_formula_count:
        raise ValueError(
            f"expected {config.expected_formula_count} display formulas in {config.chapter_key}, found {len(matches)}"
        )

    result = document
    for spec in reversed(list(config.specs())):
        marker = f"<!-- formula-chart:{spec.slug} -->"
        markup = formula_figure_markup(config, spec)
        if marker in result:
            existing_figure = re.compile(
                rf"<!-- formula-chart:{re.escape(spec.slug)} -->\s*"
                r'<figure class="formula-chart(?:\s+[^\"]*)?"(?:\s|>).*?</figure>',
                re.DOTALL,
            )
            result = existing_figure.sub(lambda _match, value=markup: value, result, count=1)
            continue
        final_number = int(str(spec.formula_numbers[-1]))
        formula_match = matches[final_number - 1]
        if html_mode:
            paragraph_end = document.find("</p>", formula_match.end())
            insertion_point = paragraph_end + len("</p>") if paragraph_end != -1 else formula_match.end()
        else:
            line_end = document.find("\n", formula_match.end())
            insertion_point = line_end + 1 if line_end != -1 else formula_match.end()
        result = result[:insertion_point] + "\n" + markup + "\n" + result[insertion_point:]
    return result
