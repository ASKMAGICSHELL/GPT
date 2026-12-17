#!/usr/bin/env python3
"""Generate ChatGPT SVG-component (DIL) markup from price_history.json.

The output is component markup, not a standalone SVG document. Print it to stdout
so the report-generation step can insert it as real DIL structure in its reply.
No third-party dependencies are required.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from html import escape
from pathlib import Path
from typing import Any

WIDTH = 640
HEIGHT = 340
LEFT, RIGHT, TOP, BOTTOM = 68, 602, 66, 276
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


def nice_ticks(low: float, high: float, count: int = 5) -> list[float]:
    if high <= low:
        pad = max(abs(high) * 0.08, 1.0)
        low, high = low - pad, high + pad
    raw = (high - low) / max(count - 1, 1)
    power = 10 ** math.floor(math.log10(raw))
    fraction = raw / power
    step = (1 if fraction <= 1 else 2 if fraction <= 2 else
            2.5 if fraction <= 2.5 else 5 if fraction <= 5 else 10) * power
    start = math.floor(low / step) * step
    end = math.ceil(high / step) * step
    ticks = []
    v = start
    while v <= end + step * 1e-8 and len(ticks) < 20:
        ticks.append(0.0 if abs(v) < step * 1e-8 else v)
        v += step
    return ticks


def valid_price(obs: dict[str, Any]) -> float | None:
    price = obs.get("price_usd")
    status = str(obs.get("status", "")).lower()
    stock = str(obs.get("stock_status", "")).lower()
    if price is None or not isinstance(price, (int, float)) or price <= 0:
        return None
    if status not in {"verified_in_stock", "verified"}:
        return None
    if stock not in {"in_stock", "available", "verified_in_stock"}:
        return None
    return float(price)


def svg_chart(series: dict[str, Any], dates: list[str]) -> str:
    name = escape(str(series.get("name", series.get("id", "Unnamed series"))))
    color = str(series.get("chart_color") or FIXED_COLORS.get(str(series.get("id")), COLORS_FALLBACK))
    if not (len(color) == 7 and color.startswith("#") and
            all(c in "0123456789abcdefABCDEF" for c in color[1:])):
        color = COLORS_FALLBACK

    by_date = {str(o.get("date")): o for o in series.get("observations", [])
               if isinstance(o, dict)}
    actual: dict[str, float] = {}
    for day in dates:
        obs = by_date.get(day, {})
        value = valid_price(obs)
        if value is not None:
            actual[day] = value

    carried: dict[str, tuple[float, bool]] = {}
    last: float | None = None
    last_day: str | None = None
    for day in dates:
        if day in actual:
            last, last_day = actual[day], day
            carried[day] = (last, True)
        elif last is not None:
            carried[day] = (last, False)

    values = [v for v, _ in carried.values()]
    if values:
        lo, hi = min(values), max(values)
        span = hi - lo
        pad = max(span * 0.15, abs(hi) * 0.04, 1.0)
        ticks = nice_ticks(max(0, lo - pad), hi + pad)
    else:
        ticks = [0, 1, 2, 3, 4]
    y_min, y_max = min(ticks), max(ticks)
    if y_max == y_min:
        y_max = y_min + 1

    def x_at(i: int) -> float:
        return LEFT + (RIGHT - LEFT) * (i / max(len(dates) - 1, 1))

    def y_at(v: float) -> float:
        return BOTTOM - (v - y_min) / (y_max - y_min) * (BOTTOM - TOP)

    out = [
        f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" width="100%">',
        f'<text x="20" y="25" fontSize="15" fontWeight="bold" fill="#222222">{name}</text>',
        '<text x="20" y="43" fontSize="10" fill="#666666">USD · seven calendar days · verified in-stock offers</text>',
    ]
    for tick in ticks:
        y = y_at(tick)
        out.append(f'<line x1="{LEFT}" y1="{fmt(y)}" x2="{RIGHT}" y2="{fmt(y)}" stroke="#dddddd" strokeWidth="1"/>')
        out.append(f'<text x="{LEFT-9}" y="{fmt(y+4)}" fontSize="10" textAnchor="end" fill="#555555">${tick:,.0f}</text>')

    out.extend([
        f'<line x1="{LEFT}" y1="{TOP}" x2="{LEFT}" y2="{BOTTOM}" stroke="#333333" strokeWidth="1.3"/>',
        f'<line x1="{LEFT}" y1="{BOTTOM}" x2="{RIGHT}" y2="{BOTTOM}" stroke="#333333" strokeWidth="1.3"/>',
    ])
    for i, day in enumerate(dates):
        label = escape(day[5:].replace("-", "/"))
        out.append(f'<text x="{fmt(x_at(i))}" y="294" fontSize="10" textAnchor="middle" fill="#555555">{label}</text>')

    points = [(i, carried[day][0]) for i, day in enumerate(dates) if day in carried]
    if points:
        point_string = " ".join(f"{fmt(x_at(i))},{fmt(y_at(v))}" for i, v in points)
        out.append(f'<polyline points="{point_string}" fill="none" stroke="{color}" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>')
        for i, day in enumerate(dates):
            if day not in carried:
                continue
            value, is_actual = carried[day]
            marker_fill = color if is_actual else "#ffffff"
            marker_stroke = "#ffffff" if is_actual else color
            marker_sw = "1.5" if is_actual else "2.5"
            out.append(f'<circle cx="{fmt(x_at(i))}" cy="{fmt(y_at(value))}" r="5" fill="{marker_fill}" stroke="{marker_stroke}" strokeWidth="{marker_sw}"/>')
        out.append(f'<circle cx="90" cy="322" r="4.5" fill="{color}" stroke="#ffffff" strokeWidth="1"/>')
        out.append('<text x="101" y="326" fontSize="10" fill="#333333">Actual observation</text>')
        out.append(f'<circle cx="270" cy="322" r="4.5" fill="#ffffff" stroke="{color}" strokeWidth="2"/>')
        out.append('<text x="281" y="326" fontSize="10" fill="#333333">Chart-only carry-forward</text>')
    else:
        out.append('<text x="335" y="170" fontSize="13" textAnchor="middle" fill="#777777">No verified in-stock price in this window</text>')
    out.append('</svg>')
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="price_history.json",
                        help="Input price history JSON (default: price_history.json)")
    parser.add_argument("--series-id", help="Generate only the named series")
    parser.add_argument("--output", help="Write generated DIL markup to this file; default stdout")
    args = parser.parse_args()

    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read valid JSON from {args.input}: {exc}", file=sys.stderr)
        return 2

    series_list = data.get("series")
    if not isinstance(series_list, list):
        print("ERROR: input JSON has no 'series' array", file=sys.stderr)
        return 2
    all_dates = sorted({str(o.get("date")) for s in series_list
                        for o in s.get("observations", []) if o.get("date")})
    dates = all_dates[-7:]
    if not dates:
        print("ERROR: no observation dates found", file=sys.stderr)
        return 2

    selected = [s for s in series_list
                if not args.series_id or s.get("id") == args.series_id]
    if args.series_id and not selected:
        print(f"ERROR: unknown series id: {args.series_id}", file=sys.stderr)
        return 2

    markup = "\n\n".join(svg_chart(s, dates) for s in selected)
    if args.output:
        Path(args.output).write_text(markup + "\n", encoding="utf-8")
    else:
        sys.stdout.write(markup + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
