#!/usr/bin/env python3
"""Generate DIL <Chart> component source from canonical price_history.json."""
from __future__ import annotations
import argparse, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parent / "price_history.json"
DEFAULT_CONFIG = HERE / "chart_config.json"
DEFAULT_OUTPUT = HERE / "examples" / "chart_components.md"
CHART_COMPONENT_CONTRACT_VERSION = "1"
GENERATOR_VERSION = "1.0.0"

def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def build_points(series, dates, carry_forward):
    by_date = {o["date"]: o for o in series.get("observations", []) if o.get("date")}
    result, last_actual = [], None
    for day in dates:
        obs = by_date.get(day, {})
        price = obs.get("price_usd")
        valid = obs.get("status") == "verified_in_stock" and isinstance(price, (int, float)) and not isinstance(price, bool) and price > 0
        if valid:
            last_actual = float(price)
            result.append({"date": day, "price": round(last_actual, 4), "kind": "actual"})
        elif carry_forward and last_actual is not None:
            result.append({"date": day, "price": round(last_actual, 4), "kind": "carried"})
        else:
            result.append({"date": day, "price": None, "kind": "missing"})
    return result

def component_source(label, points):
    payload = {
        "chartType": "line",
        "xKey": "date",
        "series": [{"dataKey": "price", "label": label, "valuePrefix": "$"}],
        "data": [{"date": p["date"][5:], "price": p["price"]} for p in points],
    }
    return f'<Chart content={{{json.dumps(payload, ensure_ascii=False, separators=(",", ":"))}}} />'

def generate(data, config, carry_forward=False):
    cfg_series, data_series = config.get("series", []), data.get("series", [])
    if len(cfg_series) != 14: raise ValueError(f"Expected 14 configured series; found {len(cfg_series)}")
    if len(data_series) != 14: raise ValueError(f"Expected 14 data series; found {len(data_series)}")
    by_id = {s.get("id"): s for s in data_series}
    dates = sorted({s.get("date") for s in data.get("snapshots", []) if s.get("date")})
    if not dates:
        dates = sorted({o.get("date") for s in data_series for o in s.get("observations", []) if o.get("date")})
    dates = dates[-int(config.get("days", 7)):]
    if not dates: raise ValueError("No dates found")
    output = [
        "# " + config.get("title", "Hardware Price Monitor") + " — Chart components", "",
        f"Data window: {dates[0]} to {dates[-1]} · USD · {len(cfg_series)} series", "",
        f"> **Chart compatibility notice:** Targets ChatGPT Chart component contract v{CHART_COMPONENT_CONTRACT_VERSION} (generator v{GENERATOR_VERSION}). If Chart schema, supported props, or rendering behavior changes, update and retest chart_generator.py before relying on it. The daily brief must explicitly report detected compatibility changes or required generator updates; never silently omit charts or fall back to SVG.", "",
        "Each hardware series is emitted as its own Chart component to preserve independent price scales.", ""
    ]
    actual_count = 0
    for cfg in cfg_series:
        source = by_id.get(cfg["id"])
        if source is None: raise ValueError("Configured series missing from data: " + cfg["id"])
        points = build_points(source, dates, carry_forward)
        count = sum(p["kind"] == "actual" for p in points)
        actual_count += count
        latest = next((p["price"] for p in reversed(points) if p["kind"] == "actual"), None)
        latest_text = f"\${latest:,.2f}" if latest is not None else "none"
        payload = {
            "chartType": "line",
            "xKey": "date",
            "series": [{"dataKey": "price", "label": cfg["label"], "valuePrefix": "$"}],
            "data": [{"date": p["date"][5:], "price": p["price"]} for p in points],
        }
        component = "<Chart content={" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "} />"
        output.extend(["## " + cfg["label"], "", f"Verified actual observations: {count} · Latest actual: {latest_text}", "", component, ""])
    manifest = {
        "generator_version": GENERATOR_VERSION,
        "chart_component_contract_version": CHART_COMPONENT_CONTRACT_VERSION,
        "series_count": len(cfg_series),
        "date_window": dates,
        "actual_observation_count": actual_count,
        "carry_forward_enabled": carry_forward,
        "compatibility_notice_required": True
    }
    fence = chr(96) * 3
    output.extend(["## Generation manifest", "", fence + "json", json.dumps(manifest, ensure_ascii=False, indent=2), fence, ""])
    return "\n".join(output), manifest

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", nargs="?", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--carry-forward", action="store_true")
    args = parser.parse_args()
    data, config = load_json(args.data), load_json(args.config)
    content, manifest = generate(data, config, args.carry_forward)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content, encoding="utf-8")
    print(json.dumps({"output": str(args.output), **manifest}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
