import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv
from playwright.sync_api import Page, expect, sync_playwright

load_dotenv()


def collect_variants(page: Page, url: str) -> dict:
    response = page.goto(url, wait_until="domcontentloaded", timeout=30_000)
    if response is not None and not response.ok:
        raise RuntimeError(f"Product page returned HTTP {response.status}")

    panel = page.locator("#variant")
    expect(panel).to_have_attribute("aria-busy", "false", timeout=10_000)
    expect(panel.get_by_test_id("sku")).not_to_be_empty()

    colors = page.locator("#colors").get_by_role("button")
    sizes = page.locator("#sizes").get_by_role("button")
    expect(colors.first).to_be_visible()
    expect(sizes.first).to_be_visible()
    color_names = colors.all_text_contents()
    size_names = sizes.all_text_contents()
    variants = {}

    for color in color_names:
        page.locator("#colors").get_by_role("button", name=color, exact=True).click()

        for size in size_names:
            page.locator("#sizes").get_by_role("button", name=size, exact=True).click()

            # Wait for this specific combination, not just any SKU change.
            expect(panel).to_have_attribute("data-variant", f"{color}|{size}")
            expect(panel).to_have_attribute("aria-busy", "false")

            sku = panel.get_by_test_id("sku").inner_text().strip()
            status = panel.get_by_test_id("stock").inner_text().strip()
            price = panel.get_by_test_id("price").inner_text().strip()

            if not sku or not price or status not in {"In stock", "Out of stock"}:
                raise ValueError(f"Incomplete variant: {color} / {size}")
            if sku in variants:
                raise ValueError(f"Duplicate SKU: {sku}")

            variants[sku] = {
                "color": color,
                "size": size,
                "price": price,
                "status": status,
            }

    expected = len(color_names) * len(size_names)
    if not variants or len(variants) != expected:
        raise RuntimeError("Incomplete collection. Baseline not updated.")

    return variants


def capture(url: str, local: bool) -> dict:
    with sync_playwright() as pw:
        if local:
            browser = pw.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL") or None)
            try:
                return collect_variants(browser.new_page(), url)
            finally:
                browser.close()

        base = os.environ["SURFSKY_API_BASE_URL"].rstrip("/")
        token = os.environ["SURFSKY_API_TOKEN"]
        if urlparse(base).scheme != "https":
            raise ValueError("Use the HTTPS API URL from your Surfsky dashboard.")
        headers = {"X-Cloud-Api-Token": token}

        response = requests.post(
            f"{base}/profiles/one_time",
            headers=headers,
            json={},
            timeout=120,
        )
        response.raise_for_status()
        session = response.json()
        session_id = session["internal_uuid"]

        try:
            # The cloud browser already exists; no local Chromium is needed.
            browser = pw.chromium.connect_over_cdp(session["ws_url"])
            try:
                context = browser.contexts[0]
                page = context.pages[0] if context.pages else context.new_page()
                return collect_variants(page, url)
            finally:
                browser.close()
        finally:
            # Closing a CDP client does not necessarily stop remote Chrome.
            stop = requests.post(
                f"{base}/profiles/{session_id}/stop",
                headers=headers,
                timeout=30,
            )
            stop.raise_for_status()


def load_previous(path: Path, url: str) -> dict | None:
    if not path.exists():
        return None

    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if snapshot["url"] != url:
        raise ValueError("Baseline belongs to another URL; use a different state file.")
    return snapshot["variants"]


def compare(previous: dict | None, current: dict) -> list[str]:
    if previous is None:
        return [f"Baseline saved with {len(current)} variants."]

    changes = []
    for sku, item in sorted(current.items()):
        label = f"{item['color']} / {item['size']} ({sku})"
        if sku not in previous:
            changes.append(f"NEW: {label}")
            continue

        old = previous[sku]
        for field in ("status", "price"):
            if old[field] != item[field]:
                label_type = "STOCK" if field == "status" else "PRICE"
                changes.append(
                    f"{label_type}: {label}: {old[field]} -> {item[field]}"
                )

    for sku in sorted(previous.keys() - current.keys()):
        item = previous[sku]
        changes.append(f"REMOVED: {item['color']} / {item['size']} ({sku})")

    return changes


def save_snapshot(path: Path, url: str, variants: dict) -> None:
    snapshot = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "url": url,
        "variants": variants,
    }
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=os.getenv("TARGET_URL"))
    parser.add_argument("--state", type=Path, default=Path("stock_state.json"))
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()

    if not args.url:
        parser.error("Set TARGET_URL or pass --url.")
    scheme = urlparse(args.url).scheme
    if scheme not in ({"http", "https", "file"} if args.local else {"https"}):
        parser.error("Use a public HTTPS demo URL for Surfsky.")

    previous = load_previous(args.state, args.url)
    current = capture(args.url, args.local)
    changes = compare(previous, current)
    save_snapshot(args.state, args.url, current)

    for message in changes or ["No stock or price changes detected."]:
        print(message)


if __name__ == "__main__":
    main()
