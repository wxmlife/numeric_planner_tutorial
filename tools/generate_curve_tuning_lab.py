#!/usr/bin/env python3
"""Build and embed the shared Chapter 2/3 curve-tuning laboratory."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

try:
    from tools.formula_chart_core import article_inner_bounds
except ModuleNotFoundError:  # pragma: no cover - direct script execution
    from formula_chart_core import article_inner_bounds


EXPERIENCE_TARGET_BANDS: tuple[tuple[float, float], ...] = (
    (3, 5),
    (8, 12),
    (15, 20),
    (25, 35),
)

ASSET_NAME = "curve-tuning-lab.html"
MARKER = "<!-- formula-simulator:curve-tuning-lab -->"
TEMPLATE_PATH = Path(__file__).with_name("curve_tuning_lab_template.html")


def experience_minutes(
    *,
    base: float,
    exponent: float,
    xp_per_minute: float,
    max_level: int,
) -> list[float]:
    """Return per-level minutes for ``E(n)=base*n**exponent``."""

    if base <= 0:
        raise ValueError("base must be positive")
    if exponent <= 0:
        raise ValueError("exponent must be positive")
    if xp_per_minute <= 0:
        raise ValueError("xp_per_minute must be positive")
    if max_level < 1:
        raise ValueError("max_level must be at least 1")
    return [base * level**exponent / xp_per_minute for level in range(1, max_level + 1)]


def stage_means(values: Sequence[float], stages: Iterable[tuple[int, int]]) -> list[float]:
    """Average one-based inclusive level ranges."""

    means: list[float] = []
    for start, end in stages:
        if start < 1 or end < start or end > len(values):
            raise ValueError(f"invalid stage {start}-{end} for {len(values)} values")
        means.append(sum(values[start - 1 : end]) / (end - start + 1))
    return means


@dataclass(frozen=True)
class PityResult:
    probabilities: tuple[float, ...]
    expected_attempts: float

    def quantile(self, probability: float) -> int:
        if not 0 < probability <= 1:
            raise ValueError("quantile probability must be in (0, 1]")
        cumulative = 0.0
        for attempt, value in enumerate(self.probabilities, 1):
            cumulative += value
            if cumulative + 1e-12 >= probability:
                return attempt
        return len(self.probabilities)


def pity_distribution(
    *,
    base_probability: float,
    increment: float,
    increase_after_attempt: int,
    hard_pity: int,
) -> PityResult:
    """Exact first-success distribution for a linearly increasing pity rule.

    Attempt ``n`` uses ``min(1, p + increment*max(0, n-start))``.  The
    final hard-pity attempt is forced to 100%, even when the curve is lower.
    """

    if not 0 < base_probability <= 1:
        raise ValueError("base_probability must be in (0, 1]")
    if increment < 0:
        raise ValueError("increment must be nonnegative")
    if increase_after_attempt < 0:
        raise ValueError("increase_after_attempt must be nonnegative")
    if hard_pity < 1:
        raise ValueError("hard_pity must be at least 1")

    survival = 1.0
    distribution: list[float] = []
    for attempt in range(1, hard_pity + 1):
        chance = min(
            1.0,
            base_probability + increment * max(0, attempt - increase_after_attempt),
        )
        if attempt == hard_pity:
            chance = 1.0
        success = survival * chance
        distribution.append(success)
        survival *= 1 - chance
    expected = sum(attempt * value for attempt, value in enumerate(distribution, 1))
    return PityResult(tuple(distribution), expected)


def maximum_expected_attempts(*, probability_floor: float, hard_pity: int) -> float:
    """Largest expectation possible when every pre-pity attempt has a floor."""

    if not 0 < probability_floor <= 1:
        raise ValueError("probability_floor must be in (0, 1]")
    if hard_pity < 1:
        raise ValueError("hard_pity must be at least 1")
    return sum((1 - probability_floor) ** failures for failures in range(hard_pity))


def enhancement_probability(
    level: int,
    *,
    minimum: float,
    decay: float,
    maximum: float = 1.0,
) -> float:
    if level < 0:
        raise ValueError("level must be nonnegative")
    if not 0 <= minimum <= 1:
        raise ValueError("minimum must be in [0, 1]")
    if not 0 <= maximum <= 1:
        raise ValueError("maximum must be in [0, 1]")
    if maximum < minimum:
        raise ValueError("maximum must be at least minimum")
    if decay < 0:
        raise ValueError("decay must be nonnegative")
    return minimum + (maximum - minimum) * math.exp(-decay * level)


def original_segmented_probability(level: int) -> float:
    """The Chapter 3 piecewise formula, including its +12→+13 rebound."""

    if level < 0:
        raise ValueError("level must be nonnegative")
    if level <= 3:
        return 1.0
    if level <= 7:
        return 1 - 0.1 * (level - 3)
    if level <= 12:
        return 0.6 - 0.05 * (level - 7)
    if level <= 15:
        return 0.4 - 0.02 * (level - 12)
    return max(0.1, 0.34 - 0.03 * (level - 15))


def _svg_path(
    values: Sequence[float],
    *,
    x_min: float,
    x_max: float,
    y_min: float,
    y_max: float,
    left: float = 58,
    right: float = 620,
    top: float = 36,
    bottom: float = 300,
) -> str:
    if len(values) == 1:
        x_values = [x_min]
    else:
        x_values = [x_min + index * (x_max - x_min) / (len(values) - 1) for index in range(len(values))]
    points: list[str] = []
    for x_value, y_value in zip(x_values, values):
        x = left + (x_value - x_min) / (x_max - x_min) * (right - left)
        y = bottom - (y_value - y_min) / (y_max - y_min) * (bottom - top)
        points.append(f"{x:.2f},{y:.2f}")
    return "M" + " L".join(points)


def _cdf_path(distribution: Sequence[float], *, hard_pity: int) -> str:
    cumulative = 0.0
    values = []
    for probability in distribution:
        cumulative += probability
        values.append(cumulative * 100)
    return _svg_path(values, x_min=1, x_max=hard_pity, y_min=0, y_max=100)


def render_lab_html() -> str:
    """Render a self-contained, no-network HTML laboratory."""

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    experience = experience_minutes(base=75, exponent=1.25, xp_per_minute=100, max_level=60)
    base_curve = [enhancement_probability(level, minimum=0.05, decay=0.18) * 100 for level in range(21)]
    fail_curve = [min(100, value + 15) for value in base_curve]
    original_curve = [original_segmented_probability(level) * 100 for level in range(21)]
    base_at_target = enhancement_probability(12, minimum=0.05, decay=0.18)
    pity = pity_distribution(
        base_probability=base_at_target,
        increment=0.05,
        increase_after_attempt=1,
        hard_pity=10,
    )
    replacements = {
        "{{EXPERIENCE_PATH}}": _svg_path(experience, x_min=1, x_max=60, y_min=0, y_max=140),
        "{{ENHANCEMENT_BASE_PATH}}": _svg_path(base_curve, x_min=0, x_max=20, y_min=0, y_max=100),
        "{{ENHANCEMENT_FAIL_PATH}}": _svg_path(fail_curve, x_min=0, x_max=20, y_min=0, y_max=100),
        "{{ENHANCEMENT_ORIGINAL_PATH}}": _svg_path(original_curve, x_min=0, x_max=20, y_min=0, y_max=100),
        "{{PITY_CDF_PATH}}": _cdf_path(pity.probabilities, hard_pity=10),
        "{{DEFAULT_EXPECTED}}": f"{pity.expected_attempts:.2f}",
        "{{DEFAULT_P50}}": str(pity.quantile(0.5)),
        "{{DEFAULT_P90}}": str(pity.quantile(0.9)),
        "{{DEFAULT_P99}}": str(pity.quantile(0.99)),
        "{{DEFAULT_COST}}": str(round(pity.expected_attempts * 100)),
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    unresolved = re.findall(r"\{\{[A-Z0-9_]+\}\}", template)
    if unresolved:
        raise ValueError(f"unresolved tuning-lab template tokens: {unresolved}")
    return template


def generate_assets(output_dirs: Iterable[Path]) -> list[Path]:
    page = render_lab_html()
    paths: list[Path] = []
    for output_dir in output_dirs:
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        path = output_dir / ASSET_NAME
        path.write_text(page, encoding="utf-8")
        paths.append(path)
    return paths


def simulator_markup(*, mode: str) -> str:
    if mode not in {"experience", "enhancement"}:
        raise ValueError(f"unsupported simulator mode: {mode}")
    title = "经验曲线参数调优实验室" if mode == "experience" else "强化与保底参数调优实验室"
    caption = (
        "拖动基础经验、增长指数和获取速度，检查四段升级时长是否命中目标。"
        if mode == "experience"
        else "拖动衰减、概率下限、软保底与硬保底，实时查看期望、分位数和成本。"
    )
    return (
        f"{MARKER}\n"
        f'<figure class="curve-tuning-lab" data-mode="{mode}">\n'
        '  <div class="curve-tuning-lab__viewport">\n'
        f'    <iframe class="curve-tuning-lab__frame" src="assets/formula-charts/shared/{ASSET_NAME}#{mode}" '
        f'title="交互模拟：{title}" loading="lazy"></iframe>\n'
        "  </div>\n"
        f'  <figcaption><span>交互实验</span>{caption}'
        f'<a href="assets/formula-charts/shared/{ASSET_NAME}#{mode}" target="_blank" rel="noopener">单独打开实验室</a>'
        "</figcaption>\n"
        "</figure>"
    )


def _replace_existing(document: str, *, mode: str) -> str:
    count = document.count(MARKER)
    if count > 1:
        raise ValueError("duplicate curve tuning lab marker")
    if count == 0:
        return document
    pattern = re.compile(
        r"(?m)^#?" + re.escape(MARKER) + r'\s*<figure class="curve-tuning-lab".*?</figure>',
        re.DOTALL,
    )
    refreshed, replacements = pattern.subn(simulator_markup(mode=mode), document, count=1)
    if replacements != 1:
        raise ValueError("curve tuning lab marker is not followed by its figure")
    return refreshed


def inject_simulator(document: str, *, chapter: int, html_mode: bool) -> str:
    """Insert or refresh the lab immediately before the next tutorial section."""

    if chapter == 2:
        mode = "experience"
        boundary = '<h3 id="223">' if html_mode else "\n### 2.2.3"
    elif chapter == 3:
        mode = "enhancement"
        boundary = '<h3 id="342">' if html_mode else "### 3.4.2"
    else:
        raise ValueError("the tuning lab only belongs to Chapter 2 or Chapter 3")
    refreshed = _replace_existing(document, mode=mode)
    if MARKER in refreshed:
        return refreshed
    insertion = refreshed.find(boundary)
    if insertion == -1:
        raise ValueError(f"could not find Chapter {chapter} tuning-lab boundary {boundary!r}")
    return refreshed[:insertion] + simulator_markup(mode=mode) + "\n\n" + refreshed[insertion:]


def _sync_cache(cache_path: Path, pairs: Sequence[tuple[int, Path, Path]]) -> None:
    cache = json.loads(cache_path.read_text(encoding="utf-8"))
    for chapter, markdown_path, html_path in pairs:
        markdown = markdown_path.read_text(encoding="utf-8")
        html = html_path.read_text(encoding="utf-8")
        start, end = article_inner_bounds(html)
        cache[f"chapter{chapter}.md"] = {
            "hash": hashlib.md5(markdown.encode("utf-8")).hexdigest(),
            "content": html[start:end].strip(),
        }
    cache_path.write_text(json.dumps(cache, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", action="append", type=Path)
    parser.add_argument("--sync-docs", action="store_true", help="Inject both chapters and refresh their cache entries.")
    arguments = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    outputs = arguments.output or [
        root / "assets/formula-charts/shared",
        root / "html/assets/formula-charts/shared",
    ]
    paths = generate_assets(outputs)
    print(f"Generated {ASSET_NAME} in {len(paths)} output directories.")

    if arguments.sync_docs:
        pairs: list[tuple[int, Path, Path]] = []
        for chapter in (2, 3):
            markdown_path = root / f"chapter{chapter}.md"
            html_path = root / "html" / f"chapter{chapter}.html"
            markdown = inject_simulator(markdown_path.read_text(encoding="utf-8"), chapter=chapter, html_mode=False)
            html = inject_simulator(html_path.read_text(encoding="utf-8"), chapter=chapter, html_mode=True)
            markdown_path.write_text(markdown, encoding="utf-8")
            html_path.write_text(html, encoding="utf-8")
            pairs.append((chapter, markdown_path, html_path))
        _sync_cache(root / "cache/conversion_cache.json", pairs)
        print("Injected the lab into Chapters 2 and 3 and synchronized their cache entries.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
