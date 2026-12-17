# PC Hardware Price History

This directory stores the rolling seven-day source-backed price history used by the hardware monitoring task.

## Files

- `price_history.json` — canonical machine-readable history. It contains 7 dated Taiwan retail snapshots (2026-12-11 through 2026-12-17), 15 monitored series, raw TWD listing prices, USD conversions, FX metadata, source snapshot URLs, and bundle-only candidates.
- This README documents the schema and update rules.

## Sources

1. [CoolPC Price Tracker](https://github.com/TroyWhiteTW/coolpc-crawler) — daily CSV snapshots scraped from CoolPC's online estimator. Each snapshot records product category, subcategory, product name, TWD price, remarks, and scrape timestamp.
2. [Yahoo Finance USD/TWD historical prices](https://finance.yahoo.com/quote/USDTWD%3DX/history/) — USD/TWD daily closes used for conversion.

The raw source CSV files are linked individually in `price_history.json`. The selected snapshots are:
- 2026-12-11 — [coolpc_20261211_075914.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261211_075914.csv) (2026-12-11 07:59:14 Taiwan time)
- 2026-12-12 — [coolpc_20261212_082354.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261212_082354.csv) (2026-12-12 08:23:54 Taiwan time)
- 2026-12-13 — [coolpc_20261213_070106.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261213_070106.csv) (2026-12-13 07:01:06 Taiwan time)
- 2026-12-14 — [coolpc_20261214_064535.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261214_064535.csv) (2026-12-14 06:45:35 Taiwan time)
- 2026-12-15 — [coolpc_20261215_112918.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261215_112918.csv) (2026-12-15 11:29:18 Taiwan time)
- 2026-12-16 — [coolpc_20261216_065506.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261216_065506.csv) (2026-12-16 06:55:06 Taiwan time)
- 2026-12-17 — [coolpc_20261217_063354.csv](https://raw.githubusercontent.com/TroyWhiteTW/coolpc-crawler/main/output/coolpc_20261217_063354.csv) (2026-12-17 06:33:54 Taiwan time)

## Data rules

- Keep raw source currency and raw price (`price_twd`) unchanged.
- `price_usd` is derived as TWD divided by the latest USD/TWD close available at or before the snapshot timestamp. Weekend dates carry forward the prior available close. Do not use a later FX close for an earlier snapshot.
- Bundle-only offers (for example, `限搭機` or `任搭價`) never count as standalone prices. Preserve them in `bundle_only_candidate_*` fields.
- Split DDR5 32GB single modules from 32GB kits; 64GB and 128GB kit observations are separate series.
- SSD capacity buckets include M.2 PCIe NVMe only; 2.5-inch SATA products are excluded.
- Record the exact selected listing name and source CSV for every observation.
- A listing is not proof of stock. Keep `stock_status: "not_verified"` unless a source explicitly confirms stock.
- Use `null` for a missing standalone quote. Never fill missing raw prices with a carried-forward plotting value. Carry-forward, if needed, belongs only in chart rendering metadata.

## Updating the rolling window

1. Read the existing `price_history.json` from this directory before searching.
2. Fetch only the new day's CoolPC ALL snapshot and the latest FX close available at that snapshot time.
3. Recalculate only the new date's observations; preserve previous dated observations and source references unchanged.
4. If the task is run more than once on the same date, replace that date's observation rather than duplicating it.
5. Retain the latest seven calendar dates in the rolling window. Keep missing days explicit; do not invent prices.
6. Validate JSON syntax and all source URLs before committing the updated file.

## Important limitations

This archive contains one dated snapshot per day, not a continuous price feed. Prices are Taiwan retail listing prices, not confirmed transaction prices. The CoolPC source does not consistently expose stock status or direct product URLs, so the source CSV is retained as the audit trail.
