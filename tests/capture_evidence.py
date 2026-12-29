#!/usr/bin/env python3
"""Regenerate the three input design boards and the evidence screenshots.

    python tests/capture_evidence.py

Requires Playwright + Chromium (the app itself does not). Starts a local
static server, uses only local files, and writes PNGs into input/design/ and
evidence/screenshots/.
"""
from __future__ import annotations

import functools
import http.server
import os
import threading
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DESIGN = ROOT / "input" / "design"
EVIDENCE = ROOT / "evidence" / "screenshots"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: D401
        return


def start_server():
    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


def add_dish(page, item_id, qty=1, mods=()):
    page.locator(f'[data-testid="dish-{item_id}"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).to_be_visible()
    for mod in mods:
        page.locator(f'[data-testid="mod-{mod}"]').check()
    for _ in range(qty - 1):
        page.locator('[data-testid="dish-qty-inc"]').click()
    page.locator('[data-testid="dish-add"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()


def setup_vector(page, member=True):
    if member:
        page.locator("#member-toggle").check(force=True)
    add_dish(page, "C01", 1, ("spice-none", "addon-egg"))
    add_dish(page, "S01", 2, ("portion-large",))
    add_dish(page, "D01", 2)


def open_cart(page):
    page.locator('[data-testid="cart-open"]').click()
    expect(page.locator('[data-testid="cart-dialog"]')).to_be_visible()
    page.evaluate("document.querySelector('#cart-dialog .dialog-scroll').scrollTop = 0")


def submit(page):
    page.locator('[data-testid="submit-order"]').click()
    expect(page.locator('[data-testid="order-success"]')).to_be_visible()


def main():
    DESIGN.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(key, None)
    httpd, base = start_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--no-proxy-server"])
            # 1) menu, 390×844
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
            page = ctx.new_page()
            page.goto(f"{base}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(DESIGN / "01-menu-390x844.png"))
            page.screenshot(path=str(EVIDENCE / "01-menu-390.png"))
            ctx.close()

            # 2) cart, 390×844 + order + split evidence
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
            page = ctx.new_page()
            page.goto(f"{base}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")
            setup_vector(page, member=True)
            open_cart(page)
            page.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
            page.screenshot(path=str(DESIGN / "02-cart-390x844.png"))
            page.screenshot(path=str(EVIDENCE / "02-cart-390.png"))
            submit(page)
            page.locator('[data-testid="order-card"]').screenshot(path=str(EVIDENCE / "03-order-card-390.png"))
            page.locator('[data-testid="split-open"]').click()
            expect(page.locator('[data-testid="split-dialog"]')).to_be_visible()
            page.locator('[data-testid="split-count"]').select_option("3")
            expect(page.locator('[data-testid="split-row"]')).to_have_count(3)
            page.screenshot(path=str(EVIDENCE / "04-split-390.png"))
            ctx.close()

            # 3) KDS, 1440×900, with an active ticket
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
            diner = ctx.new_page()
            diner.goto(f"{base}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")
            setup_vector(diner, member=True)
            open_cart(diner)
            diner.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
            submit(diner)
            kds = ctx.new_page()
            kds.goto(f"{base}/reference/kds.html?clock=12:30", wait_until="networkidle")
            expect(kds.locator('[data-testid="ticket-A03-0001"]')).to_be_visible()
            kds.locator('[data-testid="ticket-fire-A03-0001"]').click()
            kds.locator('[data-testid="kds-line"][data-item-id="S01"] [data-testid^="start-"]').click()
            expect(kds.locator('[data-testid="kds-line"][data-item-id="S01"]')).to_have_attribute("data-status", "cooking")
            kds.wait_for_timeout(3000)  # let the "开始制作" toast fade before documenting
            kds.screenshot(path=str(DESIGN / "03-kds-1440x900.png"))
            kds.screenshot(path=str(EVIDENCE / "05-kds-1440.png"))
            ctx.close()

            # 4) 86 -> invalid cart line, 390×844
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, locale="zh-CN")
            diner = ctx.new_page()
            diner.goto(f"{base}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")
            diner.locator("#member-toggle").check(force=True)
            add_dish(diner, "D05", 1)
            add_dish(diner, "D06", 1)
            kds = ctx.new_page()
            kds.goto(f"{base}/reference/kds.html?clock=12:30", wait_until="networkidle")
            kds.locator('[data-testid="soldout-D05"]').click()
            expect(diner.locator('[data-testid="dish-D05"]')).to_be_disabled()
            open_cart(diner)
            expect(diner.locator('[data-testid="cart-line"][data-item-id="D05"]')).to_have_attribute("data-valid", "false")
            diner.screenshot(path=str(EVIDENCE / "06-invalid-cart-390.png"))
            ctx.close()

            # 5) overtime KDS, 1440×900
            ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="zh-CN")
            diner = ctx.new_page()
            diner.goto(f"{base}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")
            add_dish(diner, "C01", 1, ("spice-none",))
            open_cart(diner)
            submit(diner)
            kds = ctx.new_page()
            kds.goto(f"{base}/reference/kds.html?clock=12:50", wait_until="networkidle")
            expect(kds.locator('[data-testid="ticket-A03-0001"]')).to_have_attribute("data-overtime", "true")
            expect(kds.locator('[data-testid="overtime-A03-0001"]')).to_be_visible()
            kds.screenshot(path=str(EVIDENCE / "07-kds-overtime-1440.png"))
            ctx.close()

            browser.close()
    finally:
        httpd.shutdown()

    print("wrote design boards:")
    for name in ["01-menu-390x844.png", "02-cart-390x844.png", "03-kds-1440x900.png"]:
        path = DESIGN / name
        print(f"  input/design/{name} ({path.stat().st_size} bytes)")
    print("wrote evidence screenshots:")
    for path in sorted(EVIDENCE.glob("*.png")):
        print(f"  evidence/screenshots/{path.name} ({path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
