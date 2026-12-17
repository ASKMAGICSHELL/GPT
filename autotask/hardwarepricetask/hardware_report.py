#!/usr/bin/env python3
"""Generate one standalone SVG containing the 14 hardware price charts.

Input: price_history.json
Output: one SVG XML document (stdout by default, or --output FILE).
The SVG is intended to be embedded inline in a single HTML/AppBlock container.
No third-party dependencies are required.
"""
from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import re
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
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
CARD_HEIGHT = 330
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

    plot_left, plot_right = 66.0, CARD_WIDTH - 18.0
    plot_top, plot_bottom = 82.0, 258.0
    x_label_y = 292.0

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
        f'<text x="18" y="27" font-size="20" font-weight="700" fill="#20242a">{name}</text>',
    ]

    for tick in ticks:
        gy = py(tick)
        parts.append(
            f'<line x1="{fmt(plot_left)}" y1="{fmt(gy)}" x2="{fmt(plot_right)}" y2="{fmt(gy)}" fill="none" stroke="#e5e7eb" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{fmt(plot_left - 9)}" y="{fmt(gy + 3.5)}" font-size="14" text-anchor="end" fill="#59616b">${tick:,.0f}</text>'
        )

    parts.extend([
        f'<line x1="{fmt(plot_left)}" y1="{fmt(plot_top)}" x2="{fmt(plot_left)}" y2="{fmt(plot_bottom)}" fill="none" stroke="#6b7280" stroke-width="1"/>',
        f'<line x1="{fmt(plot_left)}" y1="{fmt(plot_bottom)}" x2="{fmt(plot_right)}" y2="{fmt(plot_bottom)}" fill="none" stroke="#6b7280" stroke-width="1"/>',
    ])

    for index, day in enumerate(dates):
        label = escape(day[5:].replace("-", "/"))
        parts.append(
            f'<text x="{fmt(px(index))}" y="{fmt(x_label_y)}" font-size="14" text-anchor="middle" fill="#59616b">{label}</text>'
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
            f'<text x="{fmt((plot_left + plot_right) / 2)}" y="174" font-size="15" text-anchor="middle" fill="#7b8490">No verified in-stock price in this window</text>'
        )

    parts.append("</g>")
    return "\n".join(parts)

def build_svg(series_list: list[dict[str, Any]], dates: list[str]) -> str:
    rows = math.ceil(len(series_list) / COLUMNS)
    svg_height = PAGE_TOP + rows * CARD_HEIGHT + max(rows - 1, 0) * OUTER_GAP_Y + PAGE_BOTTOM
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_WIDTH}" height="{svg_height}" viewBox="0 0 {SVG_WIDTH} {svg_height}" role="img" aria-label="Seven-day USD price history for {len(series_list)} hardware products">',
        '<rect width="100%" height="100%" fill="#f7f8fa" stroke="none"/>',
        '<text x="24" y="34" font-size="28" font-weight="700" fill="#171a1f">PC Hardware Price Monitor</text>',
        f'<text x="24" y="62" font-size="15" fill="#5d6672">USD · latest {len(dates)} available dates · verified new in-stock offers only</text>',
        '<circle cx="32" cy="84" r="5.5" fill="#374151" stroke="#ffffff" stroke-width="1.2"/>',
        '<text x="43" y="89" font-size="13" fill="#4b5563">Actual quote</text>',
        '<circle cx="158" cy="84" r="5.5" fill="#ffffff" stroke="#374151" stroke-width="2"/>',
        '<text x="171" y="89" font-size="13" fill="#4b5563">Chart-only carry-forward</text>',
    ]
    for index, series in enumerate(series_list):
        col = index % COLUMNS
        row = index // COLUMNS
        x = OUTER_X + col * (CARD_WIDTH + OUTER_GAP_X)
        y = PAGE_TOP + row * (CARD_HEIGHT + OUTER_GAP_Y)
        parts.append(chart_group(series, dates, x, y))
    parts.append("</svg>")
    return "\n".join(parts)

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content)
        temp_name = tmp.name
    Path(temp_name).replace(path)


def make_appblock_html(encoded: str, manifest: dict[str, Any]) -> str:
    expected_b64 = manifest["base64_characters"]
    expected_bytes = manifest["svg_bytes"]
    expected_hash = manifest["svg_sha256"]
    expected_charts = manifest["chart_count"]
    return f'''<div id="hardware-price-chart-root" style="width:100%;height:720px;overflow-y:auto;overflow-x:hidden">
  <div id="hardware-price-chart-status" role="status">正在验证图表数据…</div>
  <div id="hardware-price-chart-content"></div>
</div>
<script>
(async function () {{
  const encoded = "{encoded}";
  const expectedBase64Length = {expected_b64};
  const expectedByteLength = {expected_bytes};
  const expectedSha256 = "{expected_hash}";
  const expectedChartCount = {expected_charts};
  const status = document.getElementById("hardware-price-chart-status");
  const content = document.getElementById("hardware-price-chart-content");
  try {{
    if (encoded.length !== expectedBase64Length) {{
      throw new Error("Base64 长度不匹配：" + encoded.length + "/" + expectedBase64Length);
    }}
    const binary = atob(encoded);
    const compressed = Uint8Array.from(binary, c => c.charCodeAt(0));
    const stream = new Blob([compressed]).stream().pipeThrough(new DecompressionStream("gzip"));
    const buffer = await new Response(stream).arrayBuffer();
    if (buffer.byteLength !== expectedByteLength) {{
      throw new Error("SVG 字节数不匹配：" + buffer.byteLength + "/" + expectedByteLength);
    }}
    const digest = await crypto.subtle.digest("SHA-256", buffer);
    const actualHash = Array.from(new Uint8Array(digest), b => b.toString(16).padStart(2, "0")).join("");
    if (actualHash !== expectedSha256) {{
      throw new Error("SVG SHA-256 校验失败");
    }}
    const svgText = new TextDecoder("utf-8", {{fatal:true}}).decode(buffer);
    const parsed = new DOMParser().parseFromString(svgText, "image/svg+xml");
    if (parsed.querySelector("parsererror")) throw new Error("SVG XML 解析失败");
    const svg = parsed.documentElement;
    if (svg.localName !== "svg" || svg.namespaceURI !== "http://www.w3.org/2000/svg") {{
      throw new Error("文档根节点不是有效 SVG");
    }}
    const chartCount = svg.querySelectorAll('g[transform^="translate("]').length;
    if (chartCount !== expectedChartCount) {{
      throw new Error("图表数量不匹配：" + chartCount + "/" + expectedChartCount);
    }}
    content.replaceChildren(document.importNode(svg, true));
    status.textContent = "验证通过 · " + chartCount + " 张图表 · SHA-256 匹配";
    status.style.color = "#16803c";
  }} catch (error) {{
    status.textContent = "图表加载失败：" + (error && error.message ? error.message : String(error));
    status.style.color = "#b42318";
    throw error;
  }}
}})();
</script>
'''


def build(input_path: Path, output_dir: Path, expected_charts: int = 14) -> dict[str, Any]:
    raw_json = input_path.read_bytes()
    data = json.loads(raw_json.decode("utf-8"))
    series_list = data.get("series")
    if not isinstance(series_list, list) or not series_list:
        raise ValueError("input JSON has no non-empty 'series' array")
    if len(series_list) != expected_charts:
        raise ValueError(f"expected {expected_charts} series, got {len(series_list)}")

    all_dates = sorted({
        str(obs.get("date"))
        for series in series_list
        for obs in series.get("observations", [])
        if isinstance(obs, dict) and obs.get("date")
    })
    if not all_dates:
        raise ValueError("no observation dates found")
    try:
        latest_date = date.fromisoformat(all_dates[-1])
    except ValueError as exc:
        raise ValueError(f"invalid observation date: {all_dates[-1]}") from exc
    # Always render seven consecutive calendar days, even if some dates have no observation.
    dates = [(latest_date - timedelta(days=offset)).isoformat()
             for offset in range(6, -1, -1)]

    svg_text = build_svg(series_list, dates) + "\n"
    svg_bytes = svg_text.encode("utf-8")
    root = ET.fromstring(svg_bytes)
    if root.tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("generated document root is not SVG")
    chart_count = len(root.findall(".//{http://www.w3.org/2000/svg}g"))
    if chart_count != expected_charts:
        raise ValueError(f"generated SVG chart count mismatch: {chart_count}")

    compressed = gzip.compress(svg_bytes, compresslevel=9, mtime=0)
    encoded = base64.b64encode(compressed).decode("ascii")
    script_bytes = Path(__file__).read_bytes()
    manifest = {
        "manifest_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "input_file": input_path.name,
        "input_sha256": sha256(raw_json),
        "builder_file": Path(__file__).name,
        "builder_sha256": sha256(script_bytes),
        "date_window": {"start": dates[0], "end": dates[-1], "count": len(dates)},
        "chart_count": chart_count,
        "svg_bytes": len(svg_bytes),
        "svg_sha256": sha256(svg_bytes),
        "gzip_bytes": len(compressed),
        "base64_characters": len(encoded),
        "rendering": "native-inline-svg",
        "compression": "gzip",
    }
    html_text = make_appblock_html(encoded, manifest)
    html_bytes = html_text.encode("utf-8")

    match = re.search(r'const encoded = "([A-Za-z0-9+/=]+)";', html_text)
    if not match or len(match.group(1)) != manifest["base64_characters"]:
        raise ValueError("generated HTML Base64 payload failed length validation")
    decoded = gzip.decompress(base64.b64decode(match.group(1), validate=True))
    if decoded != svg_bytes or sha256(decoded) != manifest["svg_sha256"]:
        raise ValueError("generated HTML payload failed round-trip SHA-256 validation")

    output_dir.mkdir(parents=True, exist_ok=True)
    atomic_write(output_dir / "hardware_charts_appblock.html", html_bytes)
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    atomic_write(output_dir / "manifest.json", manifest_bytes)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Build hardware SVG charts and AppBlock HTML in one step.")
    parser.add_argument("input", nargs="?", default="price_history.json",
                        help="Input price history JSON (default: price_history.json)")
    parser.add_argument("--output-dir", default=None,
                        help="Temporary directory for generated HTML and manifest (default: a new system temp directory)")
    parser.add_argument("--expected-charts", type=int, default=14,
                        help="Expected number of monitored series (default: 14)")
    args = parser.parse_args()
    try:
        output_dir = Path(args.output_dir) if args.output_dir else Path(tempfile.mkdtemp(prefix="hardware_report_"))
        manifest = build(Path(args.input), output_dir, args.expected_charts)
    except (OSError, ValueError, json.JSONDecodeError, ET.ParseError, gzip.BadGzipFile) as exc:
        print(f"ERROR: build failed: {exc}", file=sys.stderr)
        return 2
    print("Build successful")
    print(f"Charts: {manifest['chart_count']}")
    print(f"SVG: {manifest['svg_bytes']} bytes · SHA-256 {manifest['svg_sha256']}")
    print(f"GZIP: {manifest['gzip_bytes']} bytes")
    print(f"Base64: {manifest['base64_characters']} characters")
    print(f"HTML: {output_dir / 'hardware_charts_appblock.html'}")
    print(f"Manifest: {output_dir / 'manifest.json'}")
    print(f"Output directory: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())