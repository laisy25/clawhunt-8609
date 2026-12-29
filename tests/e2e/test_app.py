"""End-to-end checks for the 巷口小馆 reference implementation.

Run from the repository root:

    python -m pytest tests/e2e -q

Needs pytest, Playwright and Chromium. The reference app itself needs neither.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import re
import threading
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = ""


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def server():
    global BASE_URL

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, fmt, *args):  # noqa: D401 - silence request logs
            return

    handler = functools.partial(QuietHandler, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    BASE_URL = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield BASE_URL
    httpd.shutdown()


@pytest.fixture(scope="session")
def browser(server):
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        os.environ.pop(key, None)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-proxy-server"])
        yield browser
        browser.close()


@pytest.fixture
def contexts(browser):
    created = []

    def make(viewport=(390, 844), init_script=None, extra_http_headers=None):
        context = browser.new_context(
            viewport={"width": viewport[0], "height": viewport[1]},
            locale="zh-CN",
            timezone_id="Asia/Shanghai",
            extra_http_headers=extra_http_headers,
        )
        if init_script:
            context.add_init_script(init_script)
        created.append(context)
        return context

    yield make
    for context in created:
        context.close()


@pytest.fixture
def errors():
    items = []
    yield items
    assert items == [], "browser emitted errors: " + repr(items)


def watch(page, errors):
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))
    page.on(
        "console",
        lambda msg: errors.append(f"console.{msg.type}: {msg.text}") if msg.type == "error" else None,
    )
    return page


def open_diner(context, errors, table="A03", clock="12:30"):
    page = watch(context.new_page(), errors)
    page.goto(f"{BASE_URL}/reference/index.html?table={table}&clock={clock}", wait_until="networkidle")
    return page


def open_kds(context, errors, clock="12:30"):
    page = watch(context.new_page(), errors)
    page.goto(f"{BASE_URL}/reference/kds.html?clock={clock}", wait_until="networkidle")
    return page


# ---------------------------------------------------------------------------
# Action helpers
# ---------------------------------------------------------------------------
def add_dish(page, item_id, qty=1, mods=()):
    page.locator(f'[data-testid="dish-{item_id}"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).to_be_visible()
    for mod in mods:
        page.locator(f'[data-testid="mod-{mod}"]').check()
    for _ in range(qty - 1):
        page.locator('[data-testid="dish-qty-inc"]').click()
    page.locator('[data-testid="dish-add"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()


def set_member(page, on=True):
    checkbox = page.locator("#member-toggle")
    if checkbox.is_checked() != on:
        checkbox.check(force=True) if on else checkbox.uncheck(force=True)


def open_cart(page):
    page.locator('[data-testid="cart-open"]').click()
    expect(page.locator('[data-testid="cart-dialog"]')).to_be_visible()


def close_cart(page):
    page.locator('[data-testid="cart-close"]').click()
    expect(page.locator('[data-testid="cart-dialog"]')).not_to_be_visible()


def setup_vector_cart(page, member=True):
    set_member(page, member)
    add_dish(page, "C01", 1, ("spice-none", "addon-egg"))
    add_dish(page, "S01", 2, ("portion-large",))
    add_dish(page, "D01", 2)


def sums(page):
    keys = ["sum-item", "sum-full", "sum-coupon", "sum-service", "sum-packaging", "sum-total"]
    return {key: int(page.locator(f'[data-testid="{key}"]').get_attribute("data-cents")) for key in keys}


def state(page):
    return page.evaluate("JSON.parse(localStorage.getItem('shdc:v1:state'))")


def submit(page):
    page.locator('[data-testid="submit-order"]').click()
    expect(page.locator('[data-testid="order-success"]')).to_be_visible()


def kds_stats(page):
    return {
        key: int(page.locator(f'[data-testid="stat-{key}"]').get_attribute("data-count"))
        for key in ["waiting", "queued", "cooking", "ready", "overtime"]
    }


def kds_ticket(page, order_id="A03-0001"):
    return page.locator(f'[data-testid="ticket-{order_id}"]')


def kds_line(page, item_id, order_id="A03-0001"):
    return page.locator(f'[data-testid="ticket-{order_id}"] [data-testid="kds-line"][data-item-id="{item_id}"]')


def contrast(page, selector, background_selector=None):
    return page.evaluate(
        """([sel, bgSel]) => {
          const parse = (c) => {
            const m = c.match(/rgba?\\(([^)]+)\\)/);
            if (!m) return null;
            const p = m[1].split(',').map((x) => parseFloat(x));
            return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
          };
          const lum = (c) => {
            const v = [c.r, c.g, c.b].map((x) => {
              x /= 255;
              return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
            });
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
          };
          const el = document.querySelector(sel);
          if (!el) throw new Error('missing ' + sel);
          const bgEl = bgSel ? document.querySelector(bgSel) : el;
          let bg = getComputedStyle(bgEl).backgroundColor;
          let cursor = bgEl;
          while (cursor && (bg === 'rgba(0, 0, 0, 0)' || bg === 'transparent')) {
            cursor = cursor.parentElement;
            bg = cursor ? getComputedStyle(cursor).backgroundColor : 'rgb(255, 255, 255)';
          }
          const fg = parse(getComputedStyle(el).color);
          const b = parse(bg);
          if (!fg || !b) throw new Error('unparsed color for ' + sel);
          const l1 = lum(fg), l2 = lum(b);
          return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        }""",
        [selector, background_selector],
    )


def small_targets(page, extra=""):
    return page.evaluate(
        """(extra) => {
          const selector = 'button, select, label.switch, label.mod-option' + (extra ? ', ' + extra : '');
          const nodes = Array.from(document.querySelectorAll(selector));
          const out = [];
          for (const el of nodes) {
            const style = getComputedStyle(el);
            if (style.display === 'none' || style.visibility === 'hidden' || el.offsetParent === null) continue;
            const rect = el.getBoundingClientRect();
            if (rect.width < 43.5 || rect.height < 43.5) {
              out.push({ tag: el.tagName, testid: el.getAttribute('data-testid') || '', w: Math.round(rect.width), h: Math.round(rect.height) });
            }
          }
          return out;
        }""",
        extra,
    )


def active_testid(page):
    return page.evaluate(
        "document.activeElement && (document.activeElement.getAttribute('data-testid') || document.activeElement.getAttribute('data-focus-key'))"
    )


def tab_until(page, testid, limit=200):
    for _ in range(limit):
        page.keyboard.press("Tab")
        if active_testid(page) == testid:
            return True
    return False


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_catalog_search_availability_and_offline_requests(contexts, errors):
    context = contexts()
    requests = []
    page = watch(context.new_page(), errors)
    page.on("request", lambda req: requests.append(req.url))
    page.goto(f"{BASE_URL}/reference/index.html?table=A03&clock=12:30", wait_until="networkidle")

    assert page.locator('[data-testid^="dish-"][data-item-id]').count() == 48
    expect(page.locator('[data-testid="dish-G03"]')).to_be_disabled()
    assert "今日售罄" in page.locator('[data-testid="dish-G03"]').inner_text()
    expect(page.locator('[data-testid="dish-H09"]')).to_be_enabled()
    expect(page.locator('[data-testid="dish-H08"]')).to_be_disabled()
    assert "非供应时段" in page.locator('[data-testid="dish-H08"]').inner_text()
    assert "午市" in page.locator('[data-testid="clock-label"]').inner_text()

    page.locator("#search").fill("酸梅")
    expect(page.locator('[data-testid^="dish-"][data-item-id]')).to_have_count(1)
    expect(page.locator('[data-testid="dish-D01"]')).to_be_visible()
    page.locator("#search").fill("不存在的菜")
    expect(page.locator('[data-testid^="dish-"][data-item-id]')).to_have_count(0)
    expect(page.locator('[data-testid="menu-empty"]')).to_be_visible()
    page.locator("#search").fill("")
    page.locator('[data-testid="cat-hot"]').click()
    expect(page.locator('[data-testid^="dish-"][data-item-id]')).to_have_count(10)
    page.locator('[data-testid="cat-all"]').click()
    expect(page.locator('[data-testid^="dish-"][data-item-id]')).to_have_count(48)

    # 15:00 has no service window: only "all" dishes stay available.
    page.goto(f"{BASE_URL}/reference/index.html?table=A03&clock=15:00", wait_until="networkidle")
    expect(page.locator('[data-testid="dish-H09"]')).to_be_disabled()
    assert "非供应时段" in page.locator('[data-testid="dish-H09"]').inner_text()
    expect(page.locator('[data-testid="dish-C01"]')).to_be_enabled()
    assert "非供应时段" in page.locator('[data-testid="clock-label"]').inner_text()

    # 18:30: dinner-only dishes become available; lunch-only ones stay off.
    page.goto(f"{BASE_URL}/reference/index.html?table=A03&clock=18:30", wait_until="networkidle")
    expect(page.locator('[data-testid="dish-G01"]')).to_be_enabled()
    expect(page.locator('[data-testid="dish-H09"]')).to_be_disabled()
    expect(page.locator('[data-testid="dish-H10"]')).to_be_enabled()

    external = [url for url in requests if not url.startswith(BASE_URL)]
    assert external == [], f"unexpected external requests: {external[:3]}"


def test_member_modifier_unit_price_merge_and_line_quantity(contexts, errors):
    page = open_diner(contexts(), errors)
    set_member(page, True)

    page.locator('[data-testid="dish-C01"]').click()
    expect(page.locator('[data-testid="mod-spice-none"]')).to_be_checked()
    expect(page.locator('[data-testid="dish-unit"]')).to_have_attribute("data-cents", "2500")
    page.locator('[data-testid="mod-addon-egg"]').check()
    expect(page.locator('[data-testid="dish-unit"]')).to_have_attribute("data-cents", "2800")
    page.locator('[data-testid="dish-add"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()

    # Same item + same modifiers merges into one cart line.
    add_dish(page, "C01", 1, ("spice-none", "addon-egg"))
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("2")
    live_text = page.locator('[data-testid="cart-live"]').text_content()
    assert "购物车" in live_text and "2" in live_text

    page.locator('[data-testid="dish-S01"]').click()
    expect(page.locator('[data-testid="dish-unit"]')).to_have_attribute("data-cents", "3800")
    page.locator('[data-testid="mod-portion-large"]').check()
    expect(page.locator('[data-testid="dish-unit"]')).to_have_attribute("data-cents", "4600")
    page.locator('[data-testid="dish-qty-inc"]').click()
    expect(page.locator('[data-testid="dish-total"]')).to_have_attribute("data-cents", "9200")
    page.locator('[data-testid="dish-add"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()

    open_cart(page)
    expect(page.locator('[data-testid="cart-line"]')).to_have_count(2)
    c01_line = page.locator('[data-testid="cart-line"][data-item-id="C01"]')
    s01_line = page.locator('[data-testid="cart-line"][data-item-id="S01"]')
    expect(c01_line.locator('[data-testid="line-qty"]')).to_have_text("2")
    expect(c01_line.locator('[data-testid="line-total"]')).to_have_attribute("data-cents", "5600")
    expect(s01_line.locator('[data-testid="line-qty"]')).to_have_text("2")
    expect(s01_line.locator('[data-testid="line-total"]')).to_have_attribute("data-cents", "9200")
    expect(page.locator('[data-testid="sum-item"]')).to_have_attribute("data-cents", "14800")

    s01_line.locator('[data-testid="line-dec"]').click()
    expect(s01_line.locator('[data-testid="line-qty"]')).to_have_text("1")
    expect(page.locator('[data-testid="sum-item"]')).to_have_attribute("data-cents", "10200")
    s01_line.locator('[data-testid="line-inc"]').click()
    expect(s01_line.locator('[data-testid="line-qty"]')).to_have_text("2")
    expect(page.locator('[data-testid="sum-item"]')).to_have_attribute("data-cents", "14800")


def test_checkout_vector_breakdown_order_record_and_stock(contexts, errors):
    page = open_diner(contexts(), errors)
    setup_vector_cart(page, member=True)
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("5")
    open_cart(page)
    page.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
    assert sums(page) == {
        "sum-item": 14000,
        "sum-full": 1500,
        "sum-coupon": 1250,
        "sum-service": 1125,
        "sum-packaging": 0,
        "sum-total": 12375,
    }
    submit(page)
    expect(page.locator('[data-testid="order-success-id"]')).to_have_text("A03-0001")
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    expect(page.locator('[data-testid="order-total"]')).to_have_attribute("data-cents", "12375")
    expect(page.locator('[data-testid="order-id"]')).to_have_text("A03-0001")
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("0")

    saved = state(page)
    assert saved["seq"] == 1
    assert seen_order_lines(saved) == 3
    assert saved["orders"][0]["totalCents"] == 12375
    assert saved["orders"][0]["placedAtLabel"] == "12:30"
    assert saved["stock"]["C01"] == 29
    assert saved["stock"]["S01"] == 18
    assert saved["stock"]["D01"] == 58
    assert saved["orders"][0]["couponName"] == "午市9折券"


def seen_order_lines(saved):
    return len(saved["orders"][0]["lines"])


def test_double_click_creates_one_order_and_one_stock_decrement(contexts, errors):
    page = open_diner(contexts(), errors)
    set_member(page, True)
    add_dish(page, "C01", 2, ("spice-none", "addon-egg"))
    open_cart(page)
    page.locator('[data-testid="submit-order"]').dblclick()
    expect(page.locator('[data-testid="order-success"]')).to_be_visible()
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    saved = state(page)
    assert len(saved["orders"]) == 1
    assert saved["seq"] == 1
    assert saved["stock"]["C01"] == 28
    assert saved["orders"][0]["totalCents"] == 5600 + 560  # 2*(2500+300) + 10% service


def test_takeaway_packaging_and_service_switch(contexts, errors):
    page = open_diner(contexts(), errors)
    setup_vector_cart(page, member=True)
    page.locator('[data-testid="mode-takeaway"]').click()
    expect(page.locator('[data-testid="mode-takeaway"]')).to_have_attribute("aria-pressed", "true")
    assert "外带自取" in page.locator('[data-testid="table-label"]').inner_text()
    open_cart(page)
    page.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
    assert sums(page) == {
        "sum-item": 14000,
        "sum-full": 1500,
        "sum-coupon": 1250,
        "sum-service": 0,
        "sum-packaging": 500,
        "sum-total": 11750,
    }
    submit(page)
    expect(page.locator('[data-testid="order-success-id"]')).to_have_text("OUT-0001")
    expect(page.locator('[data-testid="order-id"]')).to_have_text("OUT-0001")
    expect(page.locator('[data-testid="order-total"]')).to_have_attribute("data-cents", "11750")
    assert "外带自取" in page.locator('[data-testid="order-card"]').inner_text()


def test_coupon_eligibility_and_member_switch_drops_member_coupon(contexts, errors):
    page = open_diner(contexts(), errors)
    setup_vector_cart(page, member=True)
    open_cart(page)
    select = page.locator('[data-testid="coupon-select"]')
    assert select.locator('option[value="C-MEM20"]').is_enabled()
    assert select.locator('option[value="C-LUNCH90"]').is_enabled()
    assert select.locator('option[value="C-15CAP30"]').is_disabled()  # 14000 < 15000
    assert select.locator('option[value="C-20030"]').is_disabled()  # 14000 < 20000
    select.select_option("C-MEM20")
    assert sums(page)["sum-coupon"] == 2000
    assert sums(page)["sum-total"] == 11550
    close_cart(page)

    set_member(page, False)
    # The selected member-only coupon is pruned immediately by the app.
    assert state(page)["couponId"] is None
    open_cart(page)
    expect(page.locator('[data-testid="coupon-select"]')).to_have_value("")
    assert page.locator('[data-testid="coupon-select"] option[value="C-MEM20"]').is_disabled()
    assert sums(page)["sum-item"] == 15500
    assert sums(page)["sum-service"] == 1400
    assert sums(page)["sum-total"] == 15400


def test_kds_cross_tab_state_machine_and_void_restores_stock(contexts, errors):
    context = contexts()
    diner = open_diner(context, errors)
    kds = open_kds(context, errors)
    setup_vector_cart(diner, member=True)
    open_cart(diner)
    diner.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
    submit(diner)

    ticket = kds_ticket(kds)
    expect(ticket).to_be_visible(timeout=1000)
    assert kds_stats(kds) == {"waiting": 1, "queued": 2, "cooking": 0, "ready": 0, "overtime": 0}
    expect(kds.locator('[data-testid="ticket-fire-A03-0001"]')).to_be_visible()
    expect(kds_line(kds, "S01").locator('[data-testid^="void-"]')).to_be_visible()
    assert kds_line(kds, "S01").locator('[data-testid^="start-"]').count() == 0

    kds.locator('[data-testid="ticket-fire-A03-0001"]').click()
    assert kds_stats(kds) == {"waiting": 0, "queued": 3, "cooking": 0, "ready": 0, "overtime": 0}
    expect(kds_line(kds, "S01").locator('[data-testid^="start-"]')).to_be_visible()

    kds_line(kds, "S01").locator('[data-testid^="start-"]').click()
    assert kds_stats(kds) == {"waiting": 0, "queued": 2, "cooking": 1, "ready": 0, "overtime": 0}
    assert kds_line(kds, "S01").locator('[data-testid^="void-"]').count() == 0
    kds_line(kds, "S01").locator('[data-testid^="serve-"]').click()
    assert kds_stats(kds) == {"waiting": 0, "queued": 2, "cooking": 0, "ready": 1, "overtime": 0}

    kds_line(kds, "D01").locator('[data-testid^="void-"]').click()
    expect(kds_line(kds, "D01")).to_have_attribute("data-status", "void")
    saved = state(kds)
    assert saved["stock"]["D01"] == 60
    assert kds_stats(kds)["queued"] == 1
    assert "退菜退款" in ticket.inner_text()

    kds_line(kds, "C01").locator('[data-testid^="start-"]').click()
    kds_line(kds, "C01").locator('[data-testid^="serve-"]').click()
    expect(ticket).to_have_attribute("data-open", "false")
    expect(kds.locator('[data-testid="ticket-fire-A03-0001"]')).to_have_count(0)
    assert kds_stats(kds) == {"waiting": 0, "queued": 0, "cooking": 0, "ready": 2, "overtime": 0}
    expect(diner.locator('[data-testid="order-card"]')).to_contain_text("已完成（含退菜）")
    expect(diner.locator('[data-testid="order-card"]')).to_contain_text("已退菜")


def test_kds_soldout_syncs_to_diner_cart_and_restores(contexts, errors):
    context = contexts()
    diner = open_diner(context, errors)
    kds = open_kds(context, errors)
    assert kds.locator('[data-testid^="soldout-"][aria-pressed]').count() == 48
    set_member(diner, True)
    add_dish(diner, "D05", 1)
    add_dish(diner, "D06", 1)
    open_cart(diner)
    assert sums(diner)["sum-item"] == 2600  # member prices: 1200 + 1400

    kds.locator('[data-testid="soldout-D05"]').click()
    expect(kds.locator('[data-testid="soldout-D05"]')).to_have_text("恢复")
    expect(diner.locator('[data-testid="dish-D05"]')).to_be_disabled()
    assert "今日售罄" in diner.locator('[data-testid="dish-D05"]').inner_text()
    line = diner.locator('[data-testid="cart-line"][data-item-id="D05"]')
    expect(line).to_have_attribute("data-valid", "false")
    expect(line.locator('[data-testid="line-problem"]')).to_contain_text("今日售罄")
    expect(diner.locator('[data-testid="submit-order"]')).to_be_disabled()
    expect(diner.locator('[data-testid="cart-warn"]')).to_contain_text("失效菜品")

    line.locator('[data-testid="line-remove"]').click()
    expect(diner.locator('[data-testid="cart-line"]')).to_have_count(1)
    expect(diner.locator('[data-testid="submit-order"]')).to_be_enabled()
    close_cart(diner)

    kds.locator('[data-testid="soldout-D05"]').click()
    expect(kds.locator('[data-testid="soldout-D05"]')).to_have_text("停售")
    expect(diner.locator('[data-testid="dish-D05"]')).to_be_enabled()


def test_kds_overtime_badge_and_clears_when_complete(contexts, errors):
    context = contexts()
    diner = open_diner(context, errors)
    set_member(diner, True)
    add_dish(diner, "C01", 1, ("spice-none",))
    open_cart(diner)
    submit(diner)

    kds = open_kds(context, errors, clock="12:50")
    ticket = kds_ticket(kds)
    expect(ticket).to_be_visible()
    expect(ticket).to_have_attribute("data-overtime", "true")
    expect(kds.locator('[data-testid="overtime-A03-0001"]')).to_be_visible()
    assert kds_stats(kds)["overtime"] == 1
    assert "已等 20 分" in ticket.inner_text()

    # Finish the only line: the ticket is no longer overtime.
    kds_line(kds, "C01").locator('[data-testid^="start-"]').click()
    kds_line(kds, "C01").locator('[data-testid^="serve-"]').click()
    expect(ticket).to_have_attribute("data-open", "false")
    expect(ticket).to_have_attribute("data-overtime", "false")
    assert kds_stats(kds)["overtime"] == 0

    # Without ?clock=, both pages follow the live local time and the KDS
    # 30-second tick advances elapsed/overtime. Playwright's clock API makes
    # this deterministic.
    live_context = contexts()
    live_diner = watch(live_context.new_page(), errors)
    live_diner.clock.install(time="2026-12-29T12:30:00+08:00")
    live_diner.goto(f"{BASE_URL}/reference/index.html?table=A03", wait_until="networkidle")
    expect(live_diner.locator('[data-testid="clock-label"]')).to_have_text("午市 · 12:30")
    add_dish(live_diner, "D01", 1)
    open_cart(live_diner)
    submit(live_diner)

    live_kds = watch(live_context.new_page(), errors)
    live_kds.clock.install(time="2026-12-29T12:30:00+08:00")
    live_kds.goto(f"{BASE_URL}/reference/kds.html", wait_until="networkidle")
    live_ticket = live_kds.locator('[data-testid="ticket-A03-0001"]')
    expect(live_ticket).to_be_visible()
    expect(live_ticket).to_have_attribute("data-overtime", "false")
    live_kds.clock.run_for(16 * 60 * 1000)
    expect(live_kds.locator('[data-testid="kds-clock"]')).to_have_text("12:46")
    expect(live_ticket).to_have_attribute("data-overtime", "true")
    expect(live_kds.locator('[data-testid="stat-overtime"]')).to_have_attribute("data-count", "1")


def test_split_bill_rounding(contexts, errors):
    page = open_diner(contexts(), errors)
    setup_vector_cart(page, member=True)
    open_cart(page)
    page.locator('[data-testid="coupon-select"]').select_option("C-LUNCH90")
    submit(page)
    page.locator('[data-testid="split-open"]').click()
    expect(page.locator('[data-testid="split-dialog"]')).to_be_visible()
    expect(page.locator('[data-testid="split-total"]')).to_have_attribute("data-cents", "12375")
    rows = page.locator('[data-testid="split-row"]')
    expect(rows).to_have_count(2)
    assert [int(rows.nth(i).get_attribute("data-cents")) for i in range(2)] == [6188, 6187]

    for n, expected in [
        ("3", [4125, 4125, 4125]),
        ("4", [3094, 3094, 3094, 3093]),
        ("6", [2063, 2063, 2063, 2062, 2062, 2062]),
    ]:
        page.locator('[data-testid="split-count"]').select_option(n)
        expect(rows).to_have_count(len(expected))
        got = [int(rows.nth(i).get_attribute("data-cents")) for i in range(len(expected))]
        assert got == expected, (n, got)
        assert sum(got) == 12375
        expect(page.locator('[data-testid="split-total"]')).to_have_attribute("data-cents", "12375")


def test_reload_persistence_and_reset(contexts, errors):
    page = open_diner(contexts(), errors)
    set_member(page, True)
    add_dish(page, "D01", 9)
    open_cart(page)
    page.locator('[data-testid="coupon-select"]').select_option("C-NEW10")
    assert sums(page)["sum-total"] == 8800  # 9000 - 1000 + 800
    close_cart(page)

    page.reload(wait_until="networkidle")
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("9")
    expect(page.locator("#member-toggle")).to_be_checked()
    open_cart(page)
    expect(page.locator('[data-testid="coupon-select"]')).to_have_value("C-NEW10")
    assert sums(page)["sum-total"] == 8800
    submit(page)
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)

    page.reload(wait_until="networkidle")
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    expect(page.locator('[data-testid="order-id"]')).to_have_text("A03-0001")
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("0")
    expect(page.locator("#member-toggle")).to_be_checked()

    page.locator('[data-testid="reset-data"]').click()
    expect(page.locator('[data-testid="order-card"]')).to_have_count(0)
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("0")
    expect(page.locator("#member-toggle")).not_to_be_checked()
    expect(page.locator('[data-testid="orders-empty"]')).to_be_visible()
    saved = state(page)
    assert saved["seq"] == 0
    assert saved["orders"] == []
    assert saved["cart"] == []
    assert saved["stock"]["D01"] == 60

    # A corrupt stored value must fall back to the initial menu, not crash.
    page.evaluate("localStorage.setItem('shdc:v1:state', '{broken')")
    page.reload(wait_until="networkidle")
    expect(page.locator('[data-testid^="dish-"][data-item-id]')).to_have_count(48)
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("0")
    expect(page.locator("#member-toggle")).not_to_be_checked()

    # Syntactically valid JSON but semantically invalid state: a cart line
    # missing its required modifier and a malformed order must be dropped,
    # not allowed to crash pricing or rendering.
    page.evaluate(
        """() => {
          localStorage.setItem('shdc:v1:state', JSON.stringify({
            version: 1, seq: 5, requestSeq: 0, member: true, mode: 'dine_in', couponId: null,
            cart: [
              { itemId: 'C01', modifierIds: [], qty: 1 },
              { itemId: 'C01', modifierIds: ['spice:none', 'addon:egg'], qty: 1 }
            ],
            orders: [
              { id: 'A03-0009', seq: 9, table: 'A03', mode: 'dine_in', tableLabel: '3号桌',
                placedAtLabel: '12:00', placedAtMinutes: 720, member: true,
                lines: [{ itemId: 'C01' }], packagingFee: 0, serviceCharge: 0,
                totalCents: 'oops', totalQuantity: 1 },
              { id: 'A03-0010', seq: 10, table: 'A03', mode: 'dine_in', tableLabel: '3号桌',
                placedAtLabel: '12:01', placedAtMinutes: 721, member: true, lines: [
                  { lineId: 'A03-0010-L1', itemId: 'C01', name: '山椒鸡丝凉面', qty: 1,
                    unitCents: 2800, lineTotalCents: 2800, modifiers: [],
                    modifierIds: ['spice:none'], note: '', course: 'cold', status: 'queued' }
                ], packagingFee: 0, serviceCharge: 280, totalCents: 3080, totalQuantity: 1 },
              { id: 'A03-0011', seq: 11, table: 'A03', mode: 'dine_in', tableLabel: '3号桌',
                placedAtLabel: '12:02', placedAtMinutes: 722, member: true, lines: [
                  { lineId: 'A03-0011-L1', itemId: 'C01', name: '山椒鸡丝凉面', qty: 1,
                    unitCents: 2800, lineTotalCents: 2800, modifiers: [null],
                    modifierIds: ['spice:none'], note: '', course: 'cold', status: 'queued' }
                ], packagingFee: 0, serviceCharge: 280, totalCents: 3080, totalQuantity: 1 }
            ],
            soldOut: {}, stock: {}
          }));
        }"""
    )
    page.reload(wait_until="networkidle")
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("1")
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    expect(page.locator('[data-testid="order-id"]')).to_have_text("A03-0010")
    open_cart(page)
    expect(page.locator('[data-testid="cart-line"]')).to_have_count(1)
    expect(page.locator('[data-testid="sum-total"]')).to_have_attribute("data-cents", "3080")
    close_cart(page)
    expect(page.locator('[data-testid="cart-live"]')).to_contain_text("购物车")

    # The same state must not crash the KDS either; the order with a null
    # modifier element is dropped while the valid order remains visible.
    kds = open_kds(page.context, errors)
    expect(kds.locator('[data-testid="ticket-A03-0010"]')).to_be_visible()
    expect(kds.locator('[data-testid="ticket-A03-0011"]')).to_have_count(0)
    expect(kds.locator('[data-testid="ticket-A03-0010"]')).to_contain_text("山椒鸡丝凉面")


def test_storage_unavailable_degrades(contexts, errors):
    denied = (
        "Object.defineProperty(window, 'localStorage', { configurable: true, "
        "get() { throw new DOMException('blocked for test', 'SecurityError'); } });"
    )
    context = contexts(init_script=denied)
    page = open_diner(context, errors)
    expect(page.locator('[data-testid="storage-banner"]')).to_be_visible()
    assert "存储不可用" in page.locator('[data-testid="storage-banner"]').inner_text()
    set_member(page, True)
    add_dish(page, "C01", 1, ("spice-none", "addon-egg"))
    open_cart(page)
    submit(page)
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    page.reload(wait_until="networkidle")
    expect(page.locator('[data-testid="order-card"]')).to_have_count(0)
    expect(page.locator('[data-testid="storage-banner"]')).to_be_visible()


def test_keyboard_only_checkout_and_escape_focus(contexts, errors):
    page = open_diner(contexts(), errors)
    assert tab_until(page, "dish-C01"), "could not tab to the first dish"
    outline = page.evaluate(
        "(() => { const s = getComputedStyle(document.activeElement); return {style: s.outlineStyle, width: s.outlineWidth}; })()"
    )
    assert outline["style"] != "none" and outline["width"] not in ("0px", "0"), outline

    page.keyboard.press("Enter")
    expect(page.locator('[data-testid="dish-dialog"]')).to_be_visible()
    expect(page.locator('[data-testid="dish-close"]')).to_be_focused()
    page.wait_for_timeout(150)
    page.keyboard.press("Escape")
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()
    assert active_testid(page) == "dish-C01"

    page.keyboard.press("Enter")
    expect(page.locator('[data-testid="dish-dialog"]')).to_be_visible()
    assert tab_until(page, "dish-add")
    page.keyboard.press("Enter")
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()
    expect(page.locator('[data-testid="cart-count"]')).to_have_text("1")

    assert tab_until(page, "cart-open", limit=120), "could not tab to the cart bar"
    page.keyboard.press("Enter")
    expect(page.locator('[data-testid="cart-dialog"]')).to_be_visible()
    assert tab_until(page, "submit-order", limit=20), "could not tab to submit"
    page.keyboard.press("Enter")
    expect(page.locator('[data-testid="order-success"]')).to_be_visible()
    expect(page.locator('[data-testid="order-card"]')).to_have_count(1)
    saved = state(page)
    assert saved["orders"][0]["totalCents"] == 2800 + 280


def test_contrast_and_touch_targets(contexts, errors):
    context = contexts()
    page = open_diner(context, errors)

    # Open a dish dialog to include its labels in the target-size check.
    page.locator('[data-testid="dish-C01"]').click()
    expect(page.locator('[data-testid="dish-dialog"]')).to_be_visible()
    offenders = small_targets(page, "label.mod-option")
    assert offenders == [], f"small targets in dish dialog: {offenders}"
    page.keyboard.press("Escape")
    expect(page.locator('[data-testid="dish-dialog"]')).not_to_be_visible()

    for selector in [
        "body",
        '[data-testid="dish-D01"] .dish-desc',
        '[data-testid="dish-D01"] .price-now',
        '[data-testid="cart-open"]',
        '[data-testid="cat-all"]',
    ]:
        ratio = contrast(page, selector)
        assert ratio >= 4.5, (selector, ratio)

    add_dish(page, "D01", 1)
    open_cart(page)
    for selector in [
        '[data-testid="cart-open"]',
        ".primary-btn",
        ".breakdown dt",
        ".coupon-row label",
        ".cart-line-name",
        ".cart-line-mod",
    ]:
        ratio = contrast(page, selector)
        assert ratio >= 4.5, (selector, ratio)
    offenders = small_targets(page)
    assert offenders == [], f"small targets in cart: {offenders}"
    submit(page)

    kds = open_kds(context, errors)
    expect(kds_ticket(kds)).to_be_visible()
    for selector in [
        "body",
        ".kds-brand h1",
        ".kds-stat-label",
        ".ticket-line-name",
        ".ticket-line-mod",
        ".kds-btn-primary",
        ".soldout-name",
    ]:
        ratio = contrast(kds, selector)
        assert ratio >= 4.5, (selector, ratio)
    offenders = small_targets(kds)
    assert offenders == [], f"small targets in KDS: {offenders}"


def test_responsive_no_horizontal_overflow(contexts, errors):
    context = contexts()
    page = open_diner(context, errors)
    for width, height in [(320, 720), (390, 844), (768, 1024), (1024, 768), (1440, 900)]:
        page.set_viewport_size({"width": width, "height": height})
        overflow = page.evaluate(
            "Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth"
        )
        assert overflow <= 1, (width, overflow)
    add_dish(page, "D01", 1)
    open_cart(page)
    for width, height in [(320, 720), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        overflow = page.evaluate(
            "Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth"
        )
        assert overflow <= 1, ("cart", width, overflow)
        dialog_overflow = page.evaluate(
            "(() => { const d = document.querySelector('[data-testid=\"cart-dialog\"]'); return d.scrollWidth - d.clientWidth; })()"
        )
        assert dialog_overflow <= 1, ("cart dialog", width, dialog_overflow)
    submit(page)

    kds = open_kds(context, errors)
    expect(kds_ticket(kds)).to_be_visible()
    for width, height in [(1024, 768), (1440, 900)]:
        kds.set_viewport_size({"width": width, "height": height})
        overflow = kds.evaluate(
            "Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth"
        )
        assert overflow <= 1, ("kds", width, overflow)


def test_runtime_reprice_is_not_hardcoded(contexts, errors):
    data_path = ROOT / "reference" / "js" / "data.js"
    raw = data_path.read_text(encoding="utf-8")
    marker = "window.SHDC_DATA = "
    start = raw.index(marker) + len(marker)
    end = raw.rindex(";")
    bundle = json.loads(raw[start:end])
    for item in bundle["menu"]["items"]:
        if item["id"] == "D01":
            item["priceCents"] = 1300
            item["memberPriceCents"] = 1100
    patched = raw[:start] + json.dumps(bundle, ensure_ascii=False, indent=2) + raw[end:]

    context = contexts()
    context.route(
        "**/reference/js/data.js",
        lambda route: route.fulfill(status=200, content_type="application/javascript", body=patched),
    )
    page = open_diner(context, errors)
    add_dish(page, "D01", 2)
    open_cart(page)
    expect(page.locator('[data-testid="sum-total"]')).to_have_attribute("data-cents", "2860")
    close_cart(page)
    set_member(page, True)
    open_cart(page)
    expect(page.locator('[data-testid="sum-total"]')).to_have_attribute("data-cents", "2420")


def test_invalid_table_shows_blocking_error(contexts, errors):
    page = open_diner(contexts(), errors, table="ZZZ")
    expect(page.locator(".fatal")).to_be_visible()
    assert "桌台无效" in page.locator("body").inner_text()
    expect(page.locator(".cartbar")).to_be_hidden()
    assert page.locator('[data-testid="dish-C01"]').count() == 0
