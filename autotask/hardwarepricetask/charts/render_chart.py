#!/usr/bin/env python3
"""Render the canonical seven-day hardware price JSON with the repository SVG template.

Usage:
  python3 render_chart.py [price_history.json] [output.svg]

No third-party packages are required.
"""
from __future__ import annotations

import html
import json
import math
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parent / "price_history.json"
CONFIG_PATH = HERE / "chart_config.json"
TEMPLATE_PATH = HERE / "chart_template.svg"

def esc(value):
    return html.escape(str(value), quote=True)

def money(value):
    return f"${value:,.2f}"

def load_inputs(data_path):
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    if len(config["series"]) != 14:
        raise ValueError(f"Config must define 14 series, got {len(config['series'])}")
    if len(data.get("series", [])) != 14:
        raise ValueError(f"Price history must contain 14 series, got {len(data.get('series', []))}")
    return data, config, template

def date_window(data, days):
    dates = sorted({s.get("date") for s in data.get("snapshots", []) if s.get("date")})
    if not dates:
        dates = sorted({o.get("date") for series in data["series"] for o in series.get("observations", []) if o.get("date")})
    return dates[-days:]

def y_ticks(values):
    lo, hi = min(values), max(values)
    if math.isclose(lo, hi):
        pad = max(abs(lo) * 0.12, 5.0)
        lo, hi = max(0, lo - pad), hi + pad
    else:
        pad = (hi - lo) * 0.12
        lo, hi = max(0, lo - pad), hi + pad
    step = (hi - lo) / 3 if hi > lo else 1
    ticks = [lo + step * i for i in range(4)]
    return lo, hi, ticks

def render_panel(series_cfg, series_data, dates, x, y, width, height):
    label = series_cfg["label"]
    color = series_cfg["color"]
    obs_by_date = {o.get("date"): o for o in series_data.get("observations", [])}
    actual = {}
    for day in dates:
        obs = obs_by_date.get(day)
        price = obs.get("price_usd") if obs else None
        if isinstance(price, (int, float)) and price > 0 and obs.get("status") == "verified_in_stock":
            actual[day] = float(price)

    # Chart-only carry-forward: never modifies source JSON.
    plotted = []
    last_value = None
    last_source_date = None
    for day in dates:
        if day in actual:
            last_value, last_source_date = actual[day], day
            plotted.append((day, last_value, "actual", last_source_date))
        elif last_value is not None:
            plotted.append((day, last_value, "carried", last_source_date))
        else:
            plotted.append((day, None, "missing", None))

    vals = [p[1] for p in plotted if p[1] is not None]
    latest_actual = actual.get(dates[-1]) if dates else None
    latest_label = money(latest_actual) if latest_actual is not None else "No verified quote"
    parts = [f'<g transform="translate({x},{y})">']
    parts.append(f'<rect class="card" x="0" y="0" width="{width}" height="{height}" rx="12"/>')
    parts.append(f'<text class="series-title" x="18" y="25">{esc(label)}</text>')
    parts.append(f'<text class="latest-price" x="{width-18}" y="25" text-anchor="end" fill="{color}">{esc(latest_label)}</text>')

    plot_x, plot_y = 76, 43
    plot_w, plot_h = width - 100, height - 73
    if vals:
        lo, hi, ticks = y_ticks(vals)
        for tick in ticks:
            yy = plot_y + plot_h - ((tick - lo) / (hi - lo)) * plot_h
            parts.append(f'<line class="grid-line" x1="{plot_x}" y1="{yy:.1f}" x2="{plot_x+plot_w}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="axis-label" x="{plot_x-9}" y="{yy+4:.1f}" text-anchor="end">{money(tick)}</text>')
        coords = []
        for i, (day, value, kind, source_day) in enumerate(plotted):
            xx = plot_x + (plot_w * i / max(1, len(dates)-1))
            yy = plot_y + plot_h - ((value - lo) / (hi - lo)) * plot_h if value is not None else None
            coords.append((xx, yy, kind, day, value, source_day))
            if i < len(dates):
                parts.append(f'<text class="date-label" x="{xx:.1f}" y="{plot_y+plot_h+17}" text-anchor="middle">{esc(day[5:])}</text>')
        # Draw only segments whose two endpoints have values; no zero substitution or area fill.
        for a, b in zip(coords, coords[1:]):
            if a[1] is not None and b[1] is not None:
                dash = ' stroke-dasharray="5 4"' if a[2] == "carried" or b[2] == "carried" else ""
                parts.append(f'<line class="series-line" x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="{color}"{dash}/>')
        for xx, yy, kind, day, value, source_day in coords:
            if yy is None:
                continue
            if kind == "actual":
                parts.append(f'<circle class="actual-point" cx="{xx:.1f}" cy="{yy:.1f}" r="5.2" fill="{color}"><title>{esc(day)} · {money(value)} · verified actual quote</title></circle>')
            else:
                parts.append(f'<circle class="carried-point" cx="{xx:.1f}" cy="{yy:.1f}" r="5.2" stroke="{color}"><title>{esc(day)} · {money(value)} · carried from {esc(source_day)} (chart only)</title></circle>')
    else:
        parts.append(f'<text class="axis-label" x="{width/2}" y="{height/2+8}" text-anchor="middle">No verified price in this seven-day window</text>')
        for i, day in enumerate(dates):
            xx = plot_x + ((width-100) * i / max(1, len(dates)-1))
            parts.append(f'<text class="date-label" x="{xx:.1f}" y="{height-12}" text-anchor="middle">{esc(day[5:])}</text>')
    parts.append('</g>')
    return "".join(parts), latest_actual

def render(data, config, template):
    dates = date_window(data, config.get("days", 7))
    by_id = {s.get("id"): s for s in data.get("series", [])}
    layout = config["layout"]
    cols = layout["columns"]
    cw, ch = layout["card_width"], layout["card_height"]
    gx, gy = layout["gap_x"], layout["gap_y"]
    pad, header = layout["padding"], layout["header_height"]
    rows = math.ceil(len(config["series"]) / cols)
    panels = []
    issues = []
    for index, cfg in enumerate(config["series"]):
        sx = by_id.get(cfg["id"])
        if sx is None:
            issues.append(f'missing series id: {cfg["id"]}')
            continue
        col, row = index % cols, index // cols
        panel, latest_actual = render_panel(
            cfg, sx, dates,
            pad + col * (cw + gx),
            header + row * (ch + gy),
            cw, ch
        )
        panels.append(panel)
        if dates:
            obs = next((o for o in sx.get("observations", []) if o.get("date") == dates[-1]), None)
            source_latest = obs.get("price_usd") if obs and obs.get("status") == "verified_in_stock" else None
            if source_latest != latest_actual:
                issues.append(f'latest-price mismatch: {cfg["id"]}')
    canvas_width = pad * 2 + cols * cw + max(0, cols - 1) * gx
    expected_height = header + rows * ch + max(0, rows - 1) * gy + 54
    svg = template.replace('width="1600" height="1260" viewBox="0 0 1600 1260"',
                           f'width="{canvas_width}" height="{expected_height}" viewBox="0 0 {canvas_width} {expected_height}"')
    svg = svg.replace('y="1230"', f'y="{expected_height-28}"')
    svg = svg.replace("{{TITLE}}", esc(config["title"]))
    subtitle = f'{config["subtitle"]} · {dates[0]} to {dates[-1]}' if dates else config["subtitle"]
    svg = svg.replace("{{SUBTITLE}}", esc(subtitle))
    svg = svg.replace("{{PANELS}}", "".join(panels))
    svg = svg.replace('width="1600"', f'width="{canvas_width}"')
    # The fixed legend is positioned near the bottom of the dynamically sized SVG.
    svg = svg.replace('height="1260"', f'height="{expected_height}"').replace('viewBox="0 0 1600 1260"', f'viewBox="0 0 {canvas_width} {expected_height}"')
    if issues:
        raise ValueError("Chart validation failed: " + "; ".join(issues))
    if "{{" in svg:
        raise ValueError("Unresolved template token remains")
    if "<polygon" in svg or "<path" in svg or "fill-opacity" in svg:
        raise ValueError("Forbidden area/triangle/path geometry detected")
    return svg, len(panels), dates

def main():
    data_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_DATA
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "hardware_price_dashboard.svg"
    data, config, template = load_inputs(data_path)
    svg, count, dates = render(data, config, template)
    output_path.write_text(svg, encoding="utf-8")
    print(f"Rendered {count}/14 series for {dates[0]}..{dates[-1]} -> {output_path}")
    print("Validation: no area fill, no triangle/polygon markers, no zero-fill for missing values.")

if __name__ == "__main__":
    main()
