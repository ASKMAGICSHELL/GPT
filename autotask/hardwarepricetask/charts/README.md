# Hardware Price Chart Component Generator

This directory targets ChatGPT's native `<Chart>` component instead of generating SVG/PNG artwork.

## Files

- `chart_config.json` — 14 monitored series and chart policy.
- `chart_generator.py` — reads canonical `price_history.json` and emits DIL `<Chart>` component source.
- `examples/chart_components.md` — generated example from canonical data.

The previous `chart_template.svg` and `render_chart.py` are legacy artifacts and are not used by this workflow.

## Generate

```bash
python3 chart_generator.py
python3 chart_generator.py --carry-forward
```

Default behavior preserves missing dates as `null`. Carry-forward is opt-in and affects chart data only; it never modifies canonical JSON.

## Final response integration

The script emits one `<Chart>` component per hardware series, preserving independent price scales and ensuring all 14 series have a component, including series without verified prices. The automation/model must insert these as actual DIL components in the final brief, not as a code block or external image URL.

## Chart component compatibility

- `CHART_COMPONENT_CONTRACT_VERSION` is a manually maintained marker, not an automatic live API detector.
- The generator targets the documented Chart contract: `chartType`, `xKey`, `series`, and `data`.
- If Chart schema, supported props, or rendering behavior changes, update and retest `chart_generator.py` before relying on it.
- The daily brief must explicitly report any detected compatibility change, unconfirmed compatibility, or required generator update. Never silently omit charts or fall back to SVG/image hosting.
- Native Chart controls its own palette; configured HEX colors are metadata only unless the component exposes a supported color prop.

## Validation

The generator fails if config/data do not both contain exactly 14 series, a configured ID is missing, or no date window can be determined. It emits a manifest with date window, contract version, and verified observation count.
