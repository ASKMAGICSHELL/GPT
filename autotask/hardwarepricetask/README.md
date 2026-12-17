# PC Hardware Price History and Report Builder

This directory stores the rolling seven-calendar-day, source-backed new, verifiably purchasable, in-stock price history and the single-script report builder.

## Canonical files

- price_history.json — canonical machine-readable price history for 14 monitored series.
- hardware_report.py — the only required builder script; generates SVG, compresses it, creates AppBlock-compatible HTML, and writes the latest successful manifest.json.
- manifest.json — diagnostic record for the latest successful build only; overwrite it after each successful build and commit it with the updated price history.
- output/hardware_charts_appblock.html — generated transient AppBlock source; do not commit it.

## Monitoring scope

### DDR5 memory

Only one physical desktop DDR5 DIMM is monitored for each capacity:

| Series | Requirement | Fixed chart color |
|---|---|---|
| 16GB | Single module, not a kit | #009E73 |
| 32GB | Single module, not a kit | #0072B2 |
| 64GB | Single module, not a kit | #E69F00 |

128GB modules and multi-module kits are excluded. Laptop SODIMM and ECC/Registered memory are excluded unless the user changes the scope.

### Other monitored series

- CPUs: Ryzen 7 9800X3D, Ryzen 9 9950X, Ryzen 9 9950X3D2 Dual Edition, Intel Core Ultra 7 270K Plus.
- GPUs: Radeon RX 9070 XT, GeForce RTX 5070 Ti, RTX 5080, RTX 5090.
- SSDs: PCIe NVMe M.2 1TB, 2TB, and 4TB.

## Strict price eligibility

Only record the lowest price for a new item that is currently verifiably purchasable and in stock in the seller's local market. A price-only listing is insufficient.

Exclude out-of-stock products, preorders, waitlists, unavailable listings, bundle-only/build-only/system-purchase prices, used/refurbished/open-box goods, and offers whose purchase availability cannot be verified.

The seller does not need to ship to Taiwan. Local purchase or pickup in the seller's own market is sufficient. Do not add unverified shipping, import duty, or tax to the item price.

For every qualifying observation, retain date/time, exact product/SKU, original currency and price, USD price, FX rate/date/source, seller/market, product URL, source evidence, and stock/purchase status. Missing or unverified prices must be null.

## Updating price history

1. Read this JSON before collecting data.
2. Collect current-day quotes using product-search, retailer, and browser-crawling sources.
3. Verify local purchase availability for each candidate.
4. Select the lowest qualifying in-stock price for each series and market observation.
5. Record the original price, USD conversion, FX metadata, SKU, source URL, collection time, and purchase evidence.
6. If no qualifying offer can be verified, store null and an explicit missing/unverified status.
7. Reruns on the same date replace that date's record (idempotent update).
8. Preserve earlier observations unchanged and retain the latest seven calendar dates.
9. Validate JSON syntax, dates, series count, duplicates, and source evidence before committing.

## Chart rules and rendering architecture

No Chart component or charting JavaScript library is used.

- Python generates one standalone SVG XML document containing all 14 subcharts in two columns. Each card remains 586 × 330 px; card titles, axis labels, and date labels use enlarged type. The AppBlock viewport is fixed at 720 px high with vertical scrolling.
- Python owns filtering, date selection, scales, ticks, labels, fixed colors, line coordinates, and marker geometry.
- Each subchart has its own USD Y-axis.
- Only verified new in-stock prices are actual observations. Actual markers are solid.
- Chart-only carry-forward begins after the first verified quote. Carried markers are hollow and identify the original quote date in the SVG title.
- Carry-forward is never written back to price_history.json.
- A series with no verified quote in the selected window displays an explicit no-data message.
- The SVG is GZIP-compressed and Base64-encoded by Python, then embedded in a self-contained HTML fragment.
- AppBlock runs browser-native JavaScript using DecompressionStream("gzip"), validates Base64 length, decompressed byte length, SHA-256, XML/SVG root, and chart count, then inserts the SVG into the DOM.
- The browser's native SVG engine renders the charts. The browser does not recalculate or redraw chart geometry.

## Build one complete AppBlock source

Run from this directory:

    python3 hardware_report.py price_history.json

Optional output directory:

    python3 hardware_report.py price_history.json --output-dir output

The script creates:

- output/hardware_charts_appblock.html — complete HTML/JavaScript fragment to copy verbatim into one AppBlock.
- manifest.json — metadata for the latest successful build.

The build validates the exact embedded Base64 payload by decoding it and checking that the recovered SVG bytes and SHA-256 match the original SVG before publishing either output. Failed builds do not overwrite the last successful manifest or HTML.

AppBlock integration: read the generated HTML file and place its complete contents inside one AppBlock body. AppBlock does not load a local Termux path directly; the source must be transferred into the response. Do not manually retype, shorten, or reconstruct the Base64 payload. The browser performs an independent validation after transfer.

## Manifest and version control

manifest.json is a rolling diagnostic file: keep only the latest successful build. It records input and builder SHA-256, build time, date window, chart count, SVG bytes/hash, GZIP bytes, and Base64 character count.

Commit price_history.json and manifest.json together after a successful build. Commit hardware_report.py when the builder changes. Do not commit generated output/hardware_charts_appblock.html; it is a build artifact that is embedded in the report.

## Regression tests

The synthetic fixture tests/test_price_history.json contains all 14 series and includes missing-price and carry-forward cases. It is test-only and must never be used as market-price data.

Run:

    python3 -m unittest discover -s tests -v

The test builds a complete AppBlock HTML fragment, extracts and decompresses its embedded payload, verifies byte length and SHA-256, parses the SVG as XML, checks all 14 chart groups, and confirms that browser-native decompression and validation code are present.

## Compatibility rule

If the ChatGPT AppBlock/HTML rendering contract changes, the report must explicitly flag that hardware_report.py or the AppBlock integration needs an update before relying on the chart output. This pipeline uses native inline SVG, not the ChatGPT Chart component.
