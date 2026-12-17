# Hardware Price Chart Templates

This directory contains the reusable SVG template, series styling configuration, and dependency-free Python renderer for the hardware price monitoring report.

## Files

- `chart_template.svg` — shared SVG document shell and visual styles.
- `chart_config.json` — all 14 series IDs, labels, fixed HEX colors, and rendering constraints.
- `render_chart.py` — fills the template from the canonical price history and writes a complete SVG dashboard.

## Layout\n\nThe current layout is a single column. Change `layout.columns`, `card_width`, `card_height`, and spacing in `chart_config.json` to adjust the dashboard without rewriting the renderer. The renderer calculates the SVG canvas dimensions from these settings.\n\n## Render

From this directory:

```bash
python3 render_chart.py
```

Or provide explicit input and output paths:

```bash
python3 render_chart.py ../price_history.json ./hardware_price_dashboard.svg
```

The renderer uses only the Python standard library.

## Layout and scale

The report uses 14 vertically stacked small-multiple panels (one column, fourteen rows) so each chart has enough horizontal room to read its date axis and USD scale. Each hardware series has its own USD vertical scale, so high-priced GPUs cannot flatten the CPU, memory, or SSD charts. All panels share the same seven calendar dates on the horizontal axis.

## Data behavior

- Only observations with `status = "verified_in_stock"` and a positive numeric `price_usd` are actual plotted prices.
- Actual observations are solid circles in the series' fixed color.
- Missing days after a prior actual observation may be shown as chart-only carry-forward values using hollow circles and dashed connecting segments.
- A missing day before the first actual observation remains blank.
- Carry-forward values are never written back to `price_history.json`.
- Every configured series gets a panel, even when it has only one or zero actual prices.
- The latest actual price label is checked against the last date's source observation.

## Visual constraints

- Line + circle chart only; no area chart or area fill.
- No triangles, polygons, or decorative point shapes.
- No implicit SVG fill colors on data markers.
- Missing values are never replaced by zero.
- Lines connect only adjacent renderable dates; there is no fabricated drop to zero.
- Every series uses its fixed HEX color.
- Y-axis bounds are calculated independently per series from the values being displayed.

## Important integration note

The daily automation should read this directory as the single source of chart rendering rules, pass the canonical JSON to `render_chart.py`, and embed or display the generated SVG in its report. It should not hand-author a second chart implementation in the task prompt.

The current canonical JSON is the input contract. The renderer intentionally fails if the configured 14 series are missing or if the latest displayed actual price does not match the source JSON.
