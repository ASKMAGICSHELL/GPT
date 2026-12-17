#!/usr/bin/env python3
"""Generate one standalone SVG containing the 14 hardware price charts.

Input: price_history.json
Output: one SVG XML document (stdout by default, or --output FILE).
The SVG is intended to be embedded inline in a single HTML/AppBlock container.
No third-party dependencies are required.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from html import escape
from pathlib import Path
from typing import Any

SVG_WIDTH = 1240
PAGE_TOP = 92
PAGE_BOTTOM = 24
OUTER_X = 24
OUTER_GAP_X = 20
OUTER_GAP_Y = 14
CARD_WIDTH = (SVG_WIDTH - OUTER_X * 2 - OUTER_GAP_X) / 2
CARD_HEIGHT = 218
COLUMNS = 2
COLORS_FALLBACK = "#0072B2"

FIXED_COLORS = {
    "memory-ddr5-16gb-single": "#009E73",
    "memory-ddr5-32gb-single": "#0072B2",
    "memory-ddr5-64gb-single": "#E69F00",
    "ssd-nvme-m2-1tb": "#CC79A7",
    "ssd-nvme-m2-2tb": "#D55E00",
    "ssd-nvme-m2-4tb": "#56B4E9",
    "cpu-ryzen-7-9800x3d": "#332288",
    "cpu-ryzen-9-9950x": "#AA4499",
    "cpu-ryzen-9-9950x3d2": "#117733",
    "cpu-core-ultra-7-270k-plus": "#882255",
    "gpu-rx-9070-xt": "#44AA99",
    "gpu-rtx-5070-ti": "#999933",
    "gpu-rtx-5080": "#661100",
    "gpu-rtx-5090": "#6699CC",
}

def fmt(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")

def nice_ticks(low: float, high: float, count: int = 4) -> list[float]:
    if not math.isfinite(low) or not math.isfinite(high):
        return [0, 1, 2, 3]
    if high <= low:
        pad = max(abs(high) * 0.06, 1.0)
        low, high = max(0.0, low - pad), high + pad
    raw = (high - low) / max(count - 1, 1)
    power = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    fraction = raw / power
    multiplier = (1 if fraction <= 1 else 2 if fraction <= 2 else
                  2.5 if fraction <= 2.5 else 5 if fraction <= 5 else 10)
    step = multiplier * power
    start = math.floor(low / step) * step
    end = math.ceil(high / step) * step
    ticks: list[float] = []
    value = start
    while value <= end + step * 1e-8 and len(ticks) < 20:
        ticks.append(0.0 if abs(value) < step * 1e-8 else value)
        value += step
    return ticks or [low, high]

def valid_price(obs: dict[str, Any]) -> float | None:
    price = obs.get("price_usd")
    status = str(obs.get("status", "")).lower()
    stock = str(obs.get("stock_status", "")).lower()
    if price is None or isinstance(price, bool) or not isinstance(price, (int, float)):
        return None
    if not math.isfinite(float(price)) or price <= 0:
        return None
    if status not in {"verified_in_stock", "verified"}:
        return None
    if stock not in {"in_stock", "available", "verified_in_stock"}:
        return None
    return float(price)

def safe_color(series: dict[str, Any]) -> str:
    color = str(series.get("chart_color") or FIXED_COLORS.get(str(series.get("id")), COLORS_FALLBACK))
    if len(color) == 7 and color.startswith("#") and all(
        c in "0123456789abcdefABCDEF" for c in color[1:]
    ):
        return color
    return COLORS_FALLBACK

def chart_group(series: dict[str, Any], dates: list[str], x: float, y: float) -> str:
    name = escape(str(series.get("name", series.get("id", "Unnamed series"))))
    color = safe_color(series)
    observations = series.get("observations", [])
    by_date = {
        str(obs.get("date")): obs for obs in observations
        if isinstance(obs, dict) and obs.get("date")
    }

    actual: dict[str, float] = {}
    for day in dates:
        price = valid_price(by_date.get(day, {}))
        if price is not None:
            actual[day] = price

    # Carry-forward exists only in the chart. It never mutates the source JSON.
    carried: dict[str, tuple[float, bool, str]] = {}
    last_price: float | None = None
    last_actual_date: str | None = None
    for day in dates:
        if day in actual:
            last_price, last_actual_date = actual[day], day
            carried[day] = (last_price, True, day)
        elif last_price is not None and last_actual_date is not None:
            carried[day] = (last_price, False, last_actual_date)

    plot_left, plot_right = 66.0, CARD_WIDTH - 20.0
    plot_top, plot_bottom = 58.0, 158.0
    x_label_y = 183.0

    if carried:
        vals = [entry[0] for entry in carried.values()]
        low, high = min(vals), max(vals)
        span = high - low
        pad = max(span * 0.16, abs(high) * 0.035, 1.0)
        ticks = nice_ticks(max(0.0, low - pad), high + pad)
    else:
        # An empty series has no meaningful numeric Y scale; do not imply $0-$3 data.
        ticks = []

    if ticks:
        y_min, y_max = min(ticks), max(ticks)
        if y_max <= y_min:
            y_max = y_min + 1
    else:
        y_min, y_max = 0.0, 1.0

    def px(i: int) -> float:
        return plot_left + (plot_right - plot_left) * i / max(len(dates) - 1, 1)

    def py(value: float) -> float:
        return plot_bottom - (value - y_min) / (y_max - y_min) * (plot_bottom - plot_top)

    parts = [
        f'<g transform="translate({fmt(x)},{fmt(y)})">',
        f'<rect x="0" y="0" width="{fmt(CARD_WIDTH)}" height="{CARD_HEIGHT}" rx="10" fill="#ffffff" stroke="#d9dee5" stroke-width="1"/>',
        f'<text x="18" y="27" font-size="15" font-weight="700" fill="#20242a">{name}</text>',
    ]

    for tick in ticks:
        gy = py(tick)
        parts.append(
            f'<line x1="{fmt(plot_left)}" y1="{fmt(gy)}" x2="{fmt(plot_right)}" y2="{fmt(gy)}" stroke="#e5e7eb" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{fmt(plot_left - 9)}" y="{fmt(gy + 3.5)}" font-size="10" text-anchor="end" fill="#59616b">${tick:,.0f}</text>'
        )

    parts.extend([
        f'<line x1="{fmt(plot_left)}" y1="{fmt(plot_top)}" x2="{fmt(plot_left)}" y2="{fmt(plot_bottom)}" stroke="#6b7280" stroke-width="1"/>',
        f'<line x1="{fmt(plot_left)}" y1="{fmt(plot_bottom)}" x2="{fmt(plot_right)}" y2="{fmt(plot_bottom)}" stroke="#6b7280" stroke-width="1"/>',
    ])

    for index, day in enumerate(dates):
        label = escape(day[5:].replace("-", "/"))
        parts.append(
            f'<text x="{fmt(px(index))}" y="{fmt(x_label_y)}" font-size="10" text-anchor="middle" fill="#59616b">{label}</text>'
        )

    if carried:
        if len(carried) >= 2:
            point_string = " ".join(
                f"{fmt(px(i))},{fmt(py(carried[day][0]))}"
                for i, day in enumerate(dates) if day in carried
            )
            parts.append(
                f'<polyline points="{point_string}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
            )
        for index, day in enumerate(dates):
            if day not in carried:
                continue
            price, is_actual, source_day = carried[day]
            if is_actual:
                fill, stroke, stroke_width = color, "#ffffff", "1.2"
                label = f"Actual quote: ${price:,.2f} on {source_day}"
            else:
                fill, stroke, stroke_width = "#ffffff", color, "2.2"
                label = f"Chart-only carry-forward: ${price:,.2f}, original quote {source_day}"
            parts.append(
                f'<circle cx="{fmt(px(index))}" cy="{fmt(py(price))}" r="4.6" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"><title>{escape(label)}</title></circle>'
            )
    else:
        parts.append(
            f'<text x="{fmt((plot_left + plot_right) / 2)}" y="111" font-size="12" text-anchor="middle" fill="#7b8490">No verified in-stock price in this window</text>'
        )

    parts.append("</g>")
    return "\n".join(parts)

def build_svg(series_list: list[dict[str, Any]], dates: list[str]) -> str:
    rows = math.ceil(len(series_list) / COLUMNS)
    svg_height = PAGE_TOP + rows * CARD_HEIGHT + max(rows - 1, 0) * OUTER_GAP_Y + PAGE_BOTTOM
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{svg_height}" viewBox="0 0 {SVG_WIDTH} {svg_height}" role="img" aria-label="Seven-day USD price history for {len(series_list)} hardware products">',
        '<rect width="100%" height="100%" fill="#f7f8fa"/>',
        '<text x="24" y="34" font-size="23" font-weight="700" fill="#171a1f">PC Hardware Price Monitor</text>',
        f'<text x="24" y="58" font-size="12" fill="#5d6672">USD · latest {len(dates)} available dates · verified new in-stock offers only</text>',
        '<circle cx="32" cy="77" r="4.5" fill="#374151" stroke="#ffffff" stroke-width="1.2"/>',
        '<text x="43" y="81" font-size="11" fill="#4b5563">Actual quote</text>',
        '<circle cx="142" cy="77" r="4.5" fill="#ffffff" stroke="#374151" stroke-width="2"/>',
        '<text x="153" y="81" font-size="11" fill="#4b5563">Chart-only carry-forward</text>',
    ]
    for index, series in enumerate(series_list):
        col = index % COLUMNS
        row = index // COLUMNS
        x = OUTER_X + col * (CARD_WIDTH + OUTER_GAP_X)
        y = PAGE_TOP + row * (CARD_HEIGHT + OUTER_GAP_Y)
        parts.append(chart_group(series, dates, x, y))
    parts.append("</svg>")
    return "\n".join(parts)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="price_history.json",
                        help="Input price history JSON (default: price_history.json)")
    parser.add_argument("--series-id", help="Optional: include only one named series in the SVG")
    parser.add_argument("--output", help="Write SVG XML to this file; default stdout")
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read valid JSON from {args.input}: {exc}", file=sys.stderr)
        return 2

    series_list = data.get("series")
    if not isinstance(series_list, list) or not series_list:
        print("ERROR: input JSON has no non-empty 'series' array", file=sys.stderr)
        return 2

    all_dates = sorted({
        str(obs.get("date"))
        for series in series_list
        for obs in series.get("observations", [])
        if isinstance(obs, dict) and obs.get("date")
    })
    dates = all_dates[-7:]
    if not dates:
        print("ERROR: no observation dates found", file=sys.stderr)
        return 2

    selected = [
        series for series in series_list
        if not args.series_id or series.get("id") == args.series_id
    ]
    if args.series_id and not selected:
        print(f"ERROR: unknown series id: {args.series_id}", file=sys.stderr)
        return 2

    svg = build_svg(selected, dates) + "\n"
    if args.output:
        Path(args.output).write_text(svg, encoding="utf-8")
    else:
        sys.stdout.write(svg)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
