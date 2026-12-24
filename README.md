# Demo Store (`Trail Shell Jacket`)

A minimal, self-contained HTML fixture used to test the Playwright and Surfsky product availability monitor in [`./monitor.py`](./monitor.py).

It deliberately models nine product variants (3 colors × 3 sizes) with simulated asynchronous updates—it is not a real retailer.

## Files

- `index.html` — Single-page fixture with inline CSS and JavaScript (no build step or external dependencies).

## Behavior

- Defaults to **Black / M** (`TSJ-BLK-M`) on initial load.
- Selecting a color or size button toggles `aria-pressed="true"` on the active option, sets `aria-busy="true"` on `#variant`, and updates the panel after a 150 ms delay to simulate a backend inventory request.
- Uses `Intl.NumberFormat("en-US", { style: "currency", currency: "USD" })` to format prices.

## Inventory Matrix

| Color | Size | SKU | Price | Availability |
| --- | --- | --- | ---: | --- |
| Black | S | `TSJ-BLK-S` | $129.00 | In stock |
| Black | M | `TSJ-BLK-M` | $129.00 | Out of stock |
| Black | L | `TSJ-BLK-L` | $134.00 | In stock |
| Olive | S | `TSJ-OLV-S` | $129.00 | Out of stock |
| Olive | M | `TSJ-OLV-M` | $129.00 | In stock |
| Olive | L | `TSJ-OLV-L` | $134.00 | Out of stock |
| Slate | S | `TSJ-SLT-S` | $139.00 | In stock |
| Slate | M | `TSJ-SLT-M` | $139.00 | In stock |
| Slate | L | `TSJ-SLT-L` | $144.00 | Out of stock |

## DOM Contract

`../monitor.py` relies on the following selectors and attributes:

- `#colors button` and `#sizes button` — Variant option buttons whose visible text identifies each color and size.
- `#variant` — Live region (`aria-live="polite"`) exposing:
  - `aria-busy` (`"true"` while updating, `"false"` once rendered)
  - `data-variant` (`"<Color>|<Size>"`, e.g. `Black|M`)
- `[data-testid="sku"]` — Variant SKU string
- `[data-testid="price"]` — Formatted USD price string
- `[data-testid="stock"]` — `"In stock"` or `"Out of stock"`

## Usage

### Serve locally

From this directory:

```bash
python -m http.server 8000
```

Then open `http://localhost:8000` in a browser, or run the monitor locally from the parent `example/` directory:

```bash
python monitor.py --local --url http://localhost:8000
```

You can also pass a [`file://`](https://developer.mozilla.org/en-US/docs/Web/API/FileSystemDirectoryHandle) URL when using `--local`.

### Run with Surfsky

When running `monitor.py` without `--local`, the script requires a public `https://` URL. Host `index.html` on any static site over HTTPS and pass that URL via `--url` or `TARGET_URL`.

### Simulating stock or price changes

Edit the `inventory` object inside `index.html` (each entry is `["<SKU>", <price>, <inStockBoolean>]`), then re-run `monitor.py` with the same `--state` file to verify `STOCK` and `PRICE` change detection.

## Accompanying article

Read the full article [Build a product availability monitor with Playwright and Surfsky](https://eunit.me/blog/build-a-product-availability-monitor-with-playwright-and-surfsky) on [Eunit.me](https://eunit.me/).
