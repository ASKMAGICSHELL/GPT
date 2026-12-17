# PC Hardware Price History

This directory stores the rolling seven-calendar-day, source-backed **in-stock purchasable price** history for the hardware monitoring task.

## Canonical file

- `price_history.json` — canonical machine-readable history. It contains 14 monitored series, one observation slot per series per date, original-currency and USD fields, FX metadata, source URLs, and purchase-availability status.

## Monitoring scope

### DDR5 memory

Only one physical desktop DDR5 DIMM is monitored for each capacity:

| Series | Requirement | Fixed chart color |
|---|---|---|
| 16GB | Single module, not a kit | `#009E73` |
| 32GB | Single module, not a kit | `#0072B2` |
| 64GB | Single module, not a kit | `#E69F00` |

- 128GB modules are excluded.
- Multi-module kits are excluded, even when their combined capacity equals a monitored capacity.
- Existing desktop-memory scope is retained: laptop SODIMM and ECC/Registered memory are excluded unless the user changes the scope.

### Other monitored series

- CPUs: Ryzen 7 9800X3D, Ryzen 9 9950X, Ryzen 9 9950X3D2 Dual Edition, Intel Core Ultra 7 270K Plus.
- GPUs: Radeon RX 9070 XT, GeForce RTX 5070 Ti, RTX 5080, RTX 5090.
- SSDs: PCIe NVMe M.2 1TB, 2TB, and 4TB.

## Strict price eligibility

Only record the lowest price for a **new item that is currently verifiably purchasable and in stock in the seller's local market**.

A qualifying offer must have evidence such as an in-stock status with an active purchase path, a working add-to-cart path, or confirmed local pickup availability. A listing page showing a price alone is insufficient.

Exclude:
- out-of-stock products, preorders, waitlists, and unavailable listings;
- bundle-only, build-only, or system-purchase prices;
- used, refurbished, open-box, or otherwise non-new goods;
- prices whose purchase availability cannot be verified.

The seller does not need to ship to Taiwan. Local purchase or pickup in the seller's own market is sufficient. Do not add unverified shipping, import duty, or tax to the item price.

## Data fields and currency

For every qualifying observation, retain:
- date and collection timestamp;
- exact product name, SKU, and relevant specification;
- original currency and original purchasable price;
- USD-converted price;
- FX rate, FX date, and FX source;
- seller/market, product URL, and source evidence;
- stock and purchase-availability status.

Use the latest documented FX rate available at or before collection time. Never use a future rate. Missing or unverified prices must be `null`.

## Historical migration

The original 2026-12-11 through 2026-12-17 CoolPC snapshots are listing archives, not proof of stock or purchase availability. Under the new strict rule, their former numeric prices have been removed from active price fields. The original values remain recoverable from the prior Git commit history, but are not treated as valid in-stock observations.

The old memory series were replaced with 16GB, 32GB, and 64GB single-module series. The previous 32GB/64GB kits and 128GB kit are no longer monitored.

## Updating the rolling window

1. Read this JSON before collecting data.
2. Collect only the current day's quotes using available product-search, retailer, and browser-crawling plugins.
3. Verify local purchase availability for each candidate; do not require shipping to Taiwan.
4. Select only the lowest qualifying in-stock price for each series and market observation.
5. Record original currency, USD conversion, FX metadata, exact SKU, source URL, collection time, and purchase evidence.
6. If no qualifying offer can be verified, store `null` and an explicit missing/unverified status.
7. Reruns on the same date must replace that date's record (idempotent update).
8. Preserve earlier verified observations unchanged; retain only the latest seven calendar dates.
9. Validate JSON syntax, dates, series count, duplicate records, and source evidence before committing.

## Chart rules

- Charts use the latest seven calendar dates.
- Missing values remain null in the JSON.
- Carry-forward is allowed only in chart rendering, using a distinct hollow marker and identifying the original quote date.
- Actual in-stock observations use solid markers.
- Fixed HEX chart colors must remain stable across reports.


## Report chart generation (single SVG in one AppBlock)

The report chart generator is `chart_generator.py`. It reads the canonical
`price_history.json` and emits **one standalone SVG XML document** containing
all 14 monitored series. It does not emit DIL markup or save external chart
assets by default.

Run from this directory:

```bash
python3 chart_generator.py price_history.json > hardware_prices.svg
```

Or write to a selected output file:

```bash
python3 chart_generator.py price_history.json --output hardware_prices.svg
```

The report-generation step must pass the complete SVG XML output into **one**
AppBlock HTML container as inline SVG. Do not create 14 AppBlocks, do not use a
Markdown image URL, and do not manually recalculate chart coordinates. Python
owns filtering, date selection, scales, ticks, points, and SVG generation; the
model only transfers the generated SVG XML into the container.

Rendering rules:
- One SVG root contains 14 subcharts arranged in a single column, with one full-width card per row.
- Each subchart retains its fixed series color and independent USD Y-axis.
- Use the latest seven dates present in the input observations.
- Only verified new in-stock prices are actual observations; null or
  unverified values are never plotted as actual prices.
- Chart-only carry-forward begins after the first verified in-stock quote.
  Carried points are hollow and include the original quote date in their SVG
  title; actual observations are solid.
- Carry-forward is never written back to `price_history.json`.
- A series with no verified quote in the selected window displays an explicit
  no-data message rather than an invented or stale price.

Portable regression fixture: tests/test_price_history.json contains synthetic observations for all 14 series, including missing data and carry-forward cases. Run python3 chart_generator.py tests/test_price_history.json --output tests/test_output.svg and parse the output as XML to verify the generated SVG. The fixture is synthetic and must never be used as market-price data.

Compatibility note: the output is standard inline SVG XML. If the ChatGPT
AppBlock/HTML rendering contract changes, the report must explicitly flag
that `chart_generator.py` or the HTML wrapper needs an update before relying
on its chart output.
