#!/usr/bin/env python3
"""Independent pricing / availability oracle for 巷口小馆.

This file intentionally does not import or execute any code under reference/.
It reads only input/menu.json and input/promotions.json, implements the rules
from brief.md in plain Python, and writes the fixed vectors consumed by
tests/engine.test.js.  All money is integer cents.

    python tests/oracle.py --write-vectors
    python tests/oracle.py --check
    python tests/oracle.py
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "input"
VECTORS_PATH = ROOT / "tests" / "vectors.json"


# ---------------------------------------------------------------------------
# Independent implementation of the rules
# ---------------------------------------------------------------------------
def load_inputs():
    menu = json.loads((INPUT / "menu.json").read_text(encoding="utf-8"))
    promotions = json.loads((INPUT / "promotions.json").read_text(encoding="utf-8"))
    return menu, promotions


def half_up_percent(amount_cents: int, percent: int) -> int:
    return (amount_cents * percent + 50) // 100


def parse_clock(text: str):
    if not isinstance(text, str) or ":" not in text:
        return None
    hh, mm = text.split(":", 1)
    try:
        h, m = int(hh), int(mm)
    except ValueError:
        return None
    if not (0 <= h <= 23 and 0 <= m <= 59):
        return None
    return h * 60 + m


def current_window(minutes, menu):
    windows = menu.get("windows", {})
    for key in ("lunch", "dinner"):
        spec = windows.get(key)
        if spec and spec["startMinute"] <= minutes < spec["endMinute"]:
            return key
    return None


def normalize_modifiers(item, selected, menu):
    """Return (ok, errors, resolved_list, delta_cents)."""
    groups = menu.get("modifierGroups", {})
    allowed = list(item.get("modifierGroups", []))
    errors = []
    seen = {}
    for raw in selected or []:
        if not isinstance(raw, str) or ":" not in raw:
            errors.append("wrong_format")
            continue
        group_id, option_id = raw.split(":", 1)
        if group_id not in allowed:
            errors.append("group_not_allowed")
            continue
        group = groups.get(group_id)
        if not group:
            errors.append("unknown_group")
            continue
        option = None
        for candidate in group.get("options", []):
            if candidate["id"] == option_id:
                option = candidate
                break
        if option is None:
            errors.append("unknown_option")
            continue
        seen.setdefault(group_id, {})[option_id] = option
    resolved = []
    for group_id in allowed:
        group = groups.get(group_id)
        if group is None:
            continue
        picked = seen.get(group_id, {})
        if group.get("required"):
            if not picked:
                errors.append("missing_required")
                continue
            if group.get("kind") == "single" and len(picked) > 1:
                errors.append("too_many")
                continue
        for option in group.get("options", []):
            if option["id"] in picked:
                resolved.append({
                    "groupId": group_id,
                    "optionId": option["id"],
                    "label": option["label"],
                    "deltaCents": option["deltaCents"],
                })
    # Extra allowed groups without a selection are silent.
    delta = sum(entry["deltaCents"] for entry in resolved)
    return (len(errors) == 0), sorted(set(errors)), resolved, delta


def unit_price(item, selected, member, menu):
    ok, errors, resolved, delta = normalize_modifiers(item, selected, menu)
    if not ok:
        raise ValueError(f"invalid modifiers for {item['id']}: {errors}")
    base = item["memberPriceCents"] if (member and item.get("memberPriceCents") is not None) else item["priceCents"]
    return base, delta, base + delta, resolved


def coupon_status(coupon, item_subtotal, member, window_now):
    if item_subtotal < coupon["minSpendCents"]:
        return False, "min_spend", coupon["minSpendCents"] - item_subtotal
    if coupon.get("memberOnly") and not member:
        return False, "member_only", 0
    if isinstance(coupon.get("windows"), list):
        if window_now is None or window_now not in coupon["windows"]:
            return False, "window", 0
    return True, None, 0


def full_reduction(subtotal, promotions):
    chosen = 0
    for tier in sorted(promotions["fullReduction"]["tiers"], key=lambda t: t["thresholdCents"]):
        if subtotal >= tier["thresholdCents"]:
            chosen = tier["reduceCents"]
    return chosen


def price_cart(menu, promotions, lines, member, mode, coupon_id, window_now):
    """Independent money calculation matching brief.md's precedence."""
    items = {item["id"]: item for item in menu["items"]}
    coupons = {coupon["id"]: coupon for coupon in promotions["coupons"]}
    unit_cents = []
    line_totals = []
    total_quantity = 0
    item_subtotal = 0
    for line in lines:
        item = items[line["itemId"]]
        _base, _delta, unit, _resolved = unit_price(item, line.get("modifierIds", []), member, menu)
        qty = line["qty"]
        unit_cents.append(unit)
        line_totals.append(unit * qty)
        total_quantity += qty
        item_subtotal += unit * qty

    full = full_reduction(item_subtotal, promotions)
    after_full = item_subtotal - full
    coupon = coupons.get(coupon_id) if coupon_id else None
    if coupon is None:
        eligible, reason, shortfall = False, None, 0
    else:
        eligible, reason, shortfall = coupon_status(coupon, item_subtotal, member, window_now)
    if eligible:
        if coupon["type"] == "fixed":
            discount = min(coupon["valueCents"], after_full)
        else:
            discount = min(coupon["capCents"], half_up_percent(after_full, coupon["percentOff"]), after_full)
    else:
        discount = 0
    applied_coupon_id = coupon["id"] if eligible else None
    after_coupon = after_full - discount
    service = half_up_percent(after_coupon, promotions["serviceChargePercent"]) if mode == "dine_in" else 0
    packaging = promotions["packagingFeeCents"] * total_quantity if mode == "takeaway" else 0
    total = after_coupon + service + packaging

    return {
        "itemSubtotal": item_subtotal,
        "fullReduction": full,
        "afterFull": after_full,
        "couponEligible": eligible,
        "couponReason": reason,
        "couponDiscount": discount,
        "appliedCouponId": applied_coupon_id,
        "afterCoupon": after_coupon,
        "serviceCharge": service,
        "packagingFee": packaging,
        "total": total,
        "totalQuantity": total_quantity,
        "unitCents": unit_cents,
        "lineTotals": line_totals,
    }


def split_equal(total: int, n: int):
    base, remainder = divmod(total, n)
    return [base + (1 if index < remainder else 0) for index in range(n)]


def availability(item, sold_out, stock, minutes, menu):
    if sold_out.get(item["id"]) is True:
        return "sold_out"
    window_now = current_window(minutes, menu)
    allowed = item.get("windows", ["all"])
    if "all" not in allowed and window_now not in allowed:
        return "off_window"
    remaining = stock.get(item["id"], item["stock"])
    if remaining <= 0:
        return "out_of_stock"
    return "available"


# ---------------------------------------------------------------------------
# Fixed vectors
# ---------------------------------------------------------------------------
def line(item_id, qty=1, mods=()):
    return {"itemId": item_id, "qty": qty, "modifierIds": list(mods)}


def build_real_vectors(menu, promotions):
    raw = [
        ("V01", "非会员 1 杯酸梅汤，堂食服务费", "12:30", False, "dine_in", None,
         [line("D01", 1)]),
        ("V02", "会员 1 杯酸梅汤，会员价 + 服务费", "12:30", True, "dine_in", None,
         [line("D01", 1)]),
        ("V03", "会员午市：凉面加蛋 + 牛腩饭大份×2 + 酸梅汤×2，午市9折券", "12:30", True, "dine_in", "C-LUNCH90",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V04", "同 V03 外带：无服务费，按份收打包费", "12:30", True, "takeaway", "C-LUNCH90",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V05", "同 V03 晚市 18:30：午市券不可用", "18:30", True, "dine_in", "C-LUNCH90",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V06", "同 V03 非会员：会员价失效，午市券仍可用", "12:30", False, "dine_in", "C-LUNCH90",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V07", "同 V03 会员用满120减20", "12:30", True, "dine_in", "C-MEM20",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V08", "同 V03 非会员用会员券：会员限定不可用", "12:30", False, "dine_in", "C-MEM20",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V09", "商品小计恰为 10000：一档满减", "12:30", True, "dine_in", None,
         [line("S01", 2, ["portion:regular"]), line("D01", 1), line("T01", 1)]),
        ("V10", "商品小计恰为 20000：二档满减", "12:30", True, "dine_in", None,
         [line("S01", 3, ["portion:regular"]), line("H01", 2, ["spice:none"]), line("D01", 1)]),
        ("V11", "商品小计恰为 30000：三档满减", "12:30", True, "dine_in", None,
         [line("S01", 5, ["portion:regular"]), line("H01", 2, ["spice:none"]), line("D01", 1), line("D05", 2)]),
        ("V12", "30000 用 8.5 折券：封顶 30 生效", "12:30", True, "dine_in", "C-15CAP30",
         [line("S01", 5, ["portion:regular"]), line("H01", 2, ["spice:none"]), line("D01", 1), line("D05", 2)]),
        ("V13", "15000 用 8.5 折券：服务费 1147.5 分四舍五入", "12:30", True, "dine_in", "C-15CAP30",
         [line("S01", 3, ["portion:regular"]), line("D01", 1), line("C02", 2, ["spice:none"]), line("S08", 2)]),
        ("V14", "15000 用午市9折券", "12:30", True, "dine_in", "C-LUNCH90",
         [line("S01", 3, ["portion:regular"]), line("D01", 1), line("C02", 2, ["spice:none"]), line("S08", 2)]),
        ("V15", "15000 用 8.5 折券并外带：打包费 8 份", "12:30", True, "takeaway", "C-15CAP30",
         [line("S01", 3, ["portion:regular"]), line("D01", 1), line("C02", 2, ["spice:none"]), line("S08", 2)]),
        ("V16", "11600 用 8.5 折券：未达满150门槛", "12:30", True, "dine_in", "C-15CAP30",
         [line("S01", 2, ["portion:regular"]), line("S01", 1, ["portion:regular", "addon:peanut"])]),
        ("V17", "14000 无券：只用满减", "12:30", True, "dine_in", None,
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V18", "14000 用满80减10", "12:30", True, "dine_in", "C-NEW10",
         [line("C01", 1, ["spice:none", "addon:egg"]), line("S01", 2, ["portion:large"]), line("D01", 2)]),
        ("V19", "9000 未达满减门槛", "12:30", True, "dine_in", None,
         [line("D01", 9)]),
        ("V20", "晚市限量虾球×2：10600 触发满减", "18:30", True, "dine_in", None,
         [line("H10", 2, ["spice:hot"])]),
    ]
    vectors = []
    for (vid, title, clock, member, mode, coupon_id, lines) in raw:
        minutes = parse_clock(clock)
        window_now = current_window(minutes, menu)
        expect = price_cart(menu, promotions, lines, member, mode, coupon_id, window_now)
        vectors.append({
            "id": vid,
            "title": title,
            "clock": clock,
            "member": member,
            "mode": mode,
            "couponId": coupon_id,
            "lines": lines,
            "expect": expect,
        })
    return vectors


def synthetic_inputs():
    items = [
        ("X1", 9999), ("X2", 10000), ("X3", 350), ("X4", 3000),
    ]
    menu = {
        "schemaVersion": 1,
        "restaurant": {"name": "边界测试", "splitMin": 2, "splitMax": 6, "overtimeMinutes": 15},
        "modifierGroups": {},
        "categories": [{"id": "test", "name": "测试", "subtitle": "", "icon": "bowl-rice"}],
        "items": [
            {
                "id": item_id, "name": "测试 " + item_id, "description": "", "category": "test",
                "priceCents": price, "memberPriceCents": None, "course": "hot",
                "windows": ["all"], "stock": 10, "initialSoldOut": False, "maxQty": 10,
                "icon": "bowl-rice", "modifierGroups": [], "allergens": [], "tags": [],
            }
            for item_id, price in items
        ],
        "windows": {
            "lunch": {"label": "午市", "startMinute": 660, "endMinute": 840},
            "dinner": {"label": "晚市", "startMinute": 1020, "endMinute": 1260},
        },
    }
    promotions = {
        "fullReduction": {
            "basis": "itemSubtotal",
            "tiers": [
                {"thresholdCents": 10000, "reduceCents": 1500},
                {"thresholdCents": 20000, "reduceCents": 3500},
                {"thresholdCents": 30000, "reduceCents": 6000},
            ],
        },
        "coupons": [
            {"id": "C-P15", "name": "15% 测试券", "type": "percent", "percentOff": 15,
             "capCents": 10000, "minSpendCents": 0, "memberOnly": False, "windows": None},
            {"id": "C-BIG", "name": "5000 分测试券", "type": "fixed", "valueCents": 5000,
             "minSpendCents": 0, "memberOnly": False, "windows": None},
        ],
        "serviceChargePercent": 10,
        "packagingFeeCents": 100,
    }
    raw = [
        ("X1", "9999：未达满10000门槛；服务费 999.9 分进位", "dine_in", None, [line("X1")]),
        ("X2", "10000：恰好触发满10000减1500", "dine_in", None, [line("X2")]),
        ("X3", "350 用 15% 券：券 52.5 分进位，服务费 29.7 分进位", "dine_in", "C-P15", [line("X3")]),
        ("X4", "3000 用 5000 分券：券额不超过券前小计", "dine_in", "C-BIG", [line("X4")]),
    ]
    vectors = []
    for (vid, title, mode, coupon_id, lines) in raw:
        expect = price_cart(menu, promotions, lines, False, mode, coupon_id, None)
        vectors.append({
            "id": vid, "title": title, "member": False, "mode": mode,
            "couponId": coupon_id, "lines": lines, "expect": expect,
        })
    return menu, promotions, vectors


def build_availability(menu):
    items = menu["items"]
    cases_raw = [
        ("A1", "12:30 午市；烤茄子初始售罄", "12:30", {"G03": True}, {}),
        ("A2", "15:00 非供应时段；只有全天菜可点", "15:00", {"G03": True}, {}),
        ("A3", "18:30 晚市；烤茄子售罄、虾球库存 0", "18:30", {"G03": True}, {"H10": 0}),
        ("A4", "12:30 KDS 停售柠檬红茶", "12:30", {"G03": True, "D05": True}, {}),
    ]
    cases = []
    for case_id, title, clock, sold_out, stock in cases_raw:
        minutes = parse_clock(clock)
        expected = {}
        for item in items:
            expected[item["id"]] = availability(item, sold_out, stock, minutes, menu)
        cases.append({
            "id": case_id, "title": title, "clock": clock,
            "soldOut": sold_out, "stock": stock, "expect": expected,
        })
    return cases


def build_splits():
    raw = [
        ("S1", 12375, 2), ("S2", 12375, 3), ("S3", 12375, 4),
        ("S4", 12375, 6), ("S5", 10001, 3),
    ]
    return [
        {"id": cid, "totalCents": total, "n": n, "expect": split_equal(total, n)}
        for cid, total, n in raw
    ]


def build_modifier_cases():
    return [
        {"id": "M1", "itemId": "S01", "selected": [], "expectValid": False, "expectErrors": ["missing_required"]},
        {"id": "M2", "itemId": "C01", "selected": ["spice:none", "spice:mild"], "expectValid": False,
         "expectErrors": ["too_many"]},
        {"id": "M3", "itemId": "C01", "selected": ["spice:none", "unknown:x"], "expectValid": False,
         "expectErrors": ["group_not_allowed"]},
        {"id": "M4", "itemId": "C01", "selected": ["spice:none", "addon:egg"], "expectValid": True,
         "expectErrors": []},
        {"id": "M5", "itemId": "S01", "selected": ["portion:regular", "addon:peanut"], "expectValid": True,
         "expectErrors": []},
    ]


def build_document():
    menu, promotions = load_inputs()
    syn_menu, syn_promo, syn_vectors = synthetic_inputs()
    doc = {
        "schema": 1,
        "note": "Generated by tests/oracle.py. Independent Python implementation; do not edit by hand.",
        "real": {
            "vectors": build_real_vectors(menu, promotions),
        },
        "synthetic": {
            "menu": syn_menu,
            "promotions": syn_promo,
            "vectors": syn_vectors,
        },
        "availability": build_availability(menu),
        "splits": build_splits(),
        "modifiers": build_modifier_cases(),
    }
    return doc


def print_summary(doc):
    print("oracle: real vectors:", len(doc["real"]["vectors"]))
    for vector in doc["real"]["vectors"]:
        e = vector["expect"]
        print(
            f"  {vector['id']}  {vector['clock']}  {vector['mode']:<8} member={str(vector['member']):<5} "
            f"coupon={str(vector['couponId']):<10} subtotal={e['itemSubtotal']:>6} full={e['fullReduction']:>5} "
            f"coupon={e['couponDiscount']:>5} service={e['serviceCharge']:>5} pack={e['packagingFee']:>4} "
            f"total={e['total']:>6}"
        )
    print("oracle: synthetic vectors:", len(doc["synthetic"]["vectors"]))
    for vector in doc["synthetic"]["vectors"]:
        e = vector["expect"]
        print(f"  {vector['id']}: subtotal={e['itemSubtotal']} full={e['fullReduction']} "
              f"coupon={e['couponDiscount']} service={e['serviceCharge']} total={e['total']}")
    print("oracle: availability cases:", len(doc["availability"]))
    print("oracle: split cases:", len(doc["splits"]))
    print("oracle: modifier cases:", len(doc["modifiers"]))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--write-vectors", action="store_true", help="write tests/vectors.json")
    parser.add_argument("--check", action="store_true", help="recompute and compare with tests/vectors.json")
    args = parser.parse_args()
    doc = build_document()
    if args.write_vectors:
        VECTORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        VECTORS_PATH.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {VECTORS_PATH.relative_to(ROOT)}")
    if args.check:
        existing = json.loads(VECTORS_PATH.read_text(encoding="utf-8"))
        if existing != doc:
            print("vectors.json is stale; rerun: python tests/oracle.py --write-vectors")
            return 1
        print("vectors.json matches the independent oracle")
    print_summary(doc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
