#!/usr/bin/env python3
"""Generate all synthetic inputs and the browser data bundle for 巷口小馆.

Deterministic: no random source, no network, standard library only.
Run from the repository root:

    python input/generate.py

It rewrites input/menu.json, input/promotions.json, input/tables.json,
input/design-tokens.json, input/design/icons/*.svg, reference/assets/icons/*.svg,
reference/assets/logo.svg and reference/js/data.js.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "input"
REFERENCE = ROOT / "reference"

RESTAURANT = {
    "name": "巷口小馆",
    "tagline": "灶火不熄，巷口等你",
    "currency": "CNY",
    "currencySymbol": "¥",
    "timezone": "Asia/Shanghai",
    "splitMin": 2,
    "splitMax": 6,
    "overtimeMinutes": 15,
}

# ---------------------------------------------------------------------------
# Modifiers
# ---------------------------------------------------------------------------
MODIFIER_GROUPS = {
    "spice": {
        "label": "辣度",
        "required": True,
        "kind": "single",
        "options": [
            {"id": "none", "label": "不辣", "deltaCents": 0},
            {"id": "mild", "label": "微辣", "deltaCents": 0},
            {"id": "medium", "label": "中辣", "deltaCents": 0},
            {"id": "hot", "label": "特辣", "deltaCents": 0},
        ],
    },
    "portion": {
        "label": "份量",
        "required": True,
        "kind": "single",
        "options": [
            {"id": "regular", "label": "标准份", "deltaCents": 0},
            {"id": "large", "label": "大份", "deltaCents": 800},
        ],
    },
    "addon": {
        "label": "加料",
        "required": False,
        "kind": "multiple",
        "options": [
            {"id": "egg", "label": "溏心蛋", "deltaCents": 300},
            {"id": "peanut", "label": "花生碎", "deltaCents": 200},
            {"id": "noodle", "label": "加面", "deltaCents": 400},
        ],
    },
}

CATEGORIES = [
    {"id": "cold", "name": "凉菜", "subtitle": "开胃小碟", "icon": "plate-cold"},
    {"id": "hot", "name": "热炒", "subtitle": "灶火现炒", "icon": "plate-stirfry"},
    {"id": "staple", "name": "主食", "subtitle": "扎实管饱", "icon": "bowl-rice"},
    {"id": "grill", "name": "烤物", "subtitle": "炭火慢烤", "icon": "plate-grill"},
    {"id": "soup", "name": "汤羹", "subtitle": "暖胃一碗", "icon": "bowl-soup"},
    {"id": "drink", "name": "饮品", "subtitle": "解辣解腻", "icon": "cup-cold"},
]

# id, name, description, category, price, memberPrice, course, icon, modifiers,
# stock, maxQty, windows, allergens, tags, initialSoldOut
RAW_ITEMS = [
    # 凉菜 (8)
    ("C01", "山椒鸡丝凉面", "手撕鸡丝配山椒油，凉面筋道，酸辣开胃。", "cold", 2800, 2500, "cold", "bowl-noodle",
     ["spice", "addon"], 30, 5, "all", ["面筋", "芝麻"], ["招牌", "爽口"], False),
    ("C02", "椒麻黄瓜", "现拍黄瓜拌青花椒油，清脆带麻。", "cold", 1200, 1000, "cold", "plate-cold",
     ["spice"], 40, 5, "all", [], ["爽口", "素食"], False),
    ("C03", "凉拌木耳", "黑木耳配香醋与小米椒，脆爽解腻。", "cold", 1600, 1400, "cold", "plate-cold",
     ["spice", "addon"], 30, 5, "all", ["芝麻"], ["素食"], False),
    ("C04", "口水鸡", "冰皮鸡肉浸红油，花生碎与芝麻提香。", "cold", 3200, 2900, "cold", "plate-cold",
     ["spice", "addon"], 20, 3, "all", ["花生", "芝麻"], ["招牌", "下酒"], False),
    ("C05", "糖醋小排", "小排先炸后煨，酸甜挂汁，骨香入味。", "cold", 3600, 3200, "cold", "plate-cold",
     [], 16, 2, "all", ["大豆"], ["下饭"], False),
    ("C06", "麻酱菠菜", "焯水菠菜拌芝麻酱，清爽绵香。", "cold", 1800, 1600, "cold", "plate-cold",
     ["addon"], 24, 4, "all", ["芝麻"], ["素食"], False),
    ("C07", "醉香毛豆", "毛豆以花雕醉卤浸泡，咸鲜回甘。", "cold", 1400, 1200, "cold", "plate-cold",
     [], 30, 5, "all", ["大豆"], ["下酒"], False),
    ("C08", "手撕茄子", "烤茄子撕条拌蒜泥，软糯鲜香，晚市限定。", "cold", 2200, 1900, "cold", "eggplant",
     ["spice"], 18, 4, "dinner", ["大豆"], ["晚市限定"], False),
    # 热炒 (10)
    ("H01", "青椒小炒肉", "五花肉与青椒大火爆炒，锅气足。", "hot", 4200, 3800, "hot", "plate-stirfry",
     ["spice"], 20, 3, "all", ["大豆"], ["下饭"], False),
    ("H02", "干煸四季豆", "四季豆煸至起皱，肉末芽菜添香。", "hot", 2800, 2500, "hot", "plate-stirfry",
     ["spice"], 25, 4, "all", [], ["下饭"], False),
    ("H03", "宫保鸡丁", "鸡丁滑嫩，花生与干椒同炒，酸甜微辣。", "hot", 3800, 3400, "hot", "plate-stirfry",
     ["spice", "addon"], 22, 3, "all", ["花生", "大豆"], ["招牌"], False),
    ("H04", "番茄炒蛋", "沙瓤番茄配嫩炒蛋，家常不腻。", "hot", 2600, 2300, "hot", "egg",
     [], 26, 4, "all", ["蛋"], ["家常"], False),
    ("H05", "麻婆豆腐", "嫩豆腐裹牛肉末与豆瓣酱，麻辣烫口。", "hot", 3000, 2700, "hot", "tofu",
     ["spice"], 24, 4, "all", ["大豆"], ["下饭"], False),
    ("H06", "蒜蓉西兰花", "西兰花急火快炒，蒜香清亮。", "hot", 2400, 2100, "hot", "plate-stirfry",
     [], 26, 4, "all", [], ["素食"], False),
    ("H07", "鱼香肉丝", "肉丝配木耳笋丝，鱼香汁酸甜微辣。", "hot", 3600, 3200, "hot", "plate-stirfry",
     ["spice"], 22, 3, "all", ["大豆"], ["下饭"], False),
    ("H08", "黑椒牛柳", "牛柳大火快炒，黑椒汁浓，晚市限定。", "hot", 5200, 4700, "hot", "plate-stirfry",
     ["spice"], 12, 2, "dinner", ["大豆"], ["晚市限定"], False),
    ("H09", "午市快炒时蔬", "当日时蔬蒜蓉快炒，午市限定。", "hot", 2200, 1900, "hot", "plate-stirfry",
     ["addon"], 20, 4, "lunch", [], ["午市限定", "素食"], False),
    ("H10", "香辣虾球", "去壳虾球与干辣椒同炒，每日限量。", "hot", 5800, 5300, "hot", "shrimp",
     ["spice"], 2, 2, "dinner", ["甲壳类"], ["限量"], False),
    # 主食 (8)
    ("S01", "慢炖牛腩饭", "牛腩小火慢炖三小时，浓汁拌饭。", "staple", 4200, 3800, "staple", "bowl-rice",
     ["portion", "addon"], 20, 5, "all", ["大豆"], ["招牌"], False),
    ("S02", "招牌卤肉饭", "卤肉丁肥瘦相间，卤汁浸饭。", "staple", 3400, 3000, "staple", "bowl-rice",
     ["portion", "addon"], 24, 5, "all", ["大豆"], ["招牌"], False),
    ("S03", "山菌鸡汤面", "山菌与鸡汤熬底，细面吸汤。", "staple", 3200, 2900, "staple", "bowl-noodle",
     ["portion", "addon"], 20, 5, "all", ["面筋"], [], False),
    ("S04", "葱油拌面", "现熬葱油拌细面，酱香浓郁。", "staple", 2400, 2100, "staple", "bowl-noodle",
     ["portion", "addon"], 24, 5, "all", ["面筋", "大豆"], [], False),
    ("S05", "腊味煲仔饭", "腊肠腊肉与米同煲，锅巴焦香，晚市限定。", "staple", 4600, 4200, "staple", "bowl-rice",
     ["portion", "addon"], 14, 3, "dinner", ["大豆"], ["晚市限定"], False),
    ("S06", "素三鲜蒸饺（6只）", "香菇、粉丝与青菜作馅，现蒸上桌。", "staple", 2600, 2300, "staple", "dumpling",
     ["addon"], 18, 3, "all", ["面筋", "大豆"], ["素食"], False),
    ("S07", "午市套餐·鸡腿饭", "酱烤鸡腿配时蔬与米饭，午市限定。", "staple", 3900, 3500, "staple", "bowl-rice",
     ["spice", "addon"], 20, 3, "lunch", ["大豆"], ["午市限定"], False),
    ("S08", "白米饭", "五常米现蒸，粒粒分明。", "staple", 400, 300, "staple", "bowl-rice",
     [], 200, 10, "all", [], [], False),
    # 烤物 (8)
    ("G01", "炭烤松阪肉", "松阪肉炭火慢烤，边缘焦脆，晚市限定。", "grill", 4800, 4400, "hot", "plate-grill",
     ["spice"], 14, 2, "dinner", ["大豆"], ["晚市限定", "限量"], False),
    ("G02", "炭烤鸡翅（2只）", "鸡翅腌后炭烤，刷蜂蜜酱油。", "grill", 3200, 2900, "hot", "chicken-wing",
     ["spice"], 18, 3, "all", ["大豆", "芝麻"], [], False),
    ("G03", "烤茄子", "整茄炭烤后剖开，铺蒜蓉与青椒。", "grill", 2000, 1700, "hot", "eggplant",
     ["spice", "addon"], 20, 4, "all", ["大豆", "芝麻"], ["炭烤"], True),
    ("G04", "烤玉米", "甜玉米刷酱油炭烤，焦香带甜。", "grill", 1200, 1000, "hot", "corn",
     ["spice"], 30, 5, "all", [], ["素食"], False),
    ("G05", "炭烤羊肉串（3串）", "羊腿肉现穿现烤，孜然辣椒面。", "grill", 3600, 3200, "hot", "plate-grill",
     ["spice"], 20, 3, "dinner", [], ["晚市限定"], False),
    ("G06", "蒜香烤蘑菇", "口蘑酿蒜蓉，炭火烤出汁水。", "grill", 2400, 2100, "hot", "mushroom",
     [], 20, 4, "all", [], ["素食"], False),
    ("G07", "炭烤掌中宝", "鸡脆骨炭烤，爽脆有嚼劲，晚市限定。", "grill", 3800, 3400, "hot", "plate-grill",
     ["spice"], 16, 3, "dinner", ["大豆"], ["晚市限定"], False),
    ("G08", "芝士烤红薯", "蜜薯烤软，铺芝士焗至融化。", "grill", 1800, 1600, "hot", "plate-grill",
     [], 22, 3, "all", ["乳"], ["素食"], False),
    # 汤羹 (6)
    ("T01", "番茄蛋花汤", "番茄熬汤，蛋花轻盈，酸甜暖胃。", "soup", 1600, 1400, "staple", "bowl-soup",
     [], 30, 4, "all", ["蛋"], [], False),
    ("T02", "菌菇豆腐汤", "三种菌菇与嫩豆腐同煮，清鲜。", "soup", 1800, 1600, "staple", "mushroom",
     [], 28, 4, "all", ["大豆"], ["素食"], False),
    ("T03", "酸辣汤", "木耳、豆腐与蛋花，胡椒酸辣。", "soup", 1800, 1600, "staple", "bowl-soup",
     ["spice"], 28, 4, "all", ["蛋", "大豆"], ["素食"], False),
    ("T04", "冬瓜排骨汤", "排骨与冬瓜慢炖，清甜不腻。", "soup", 2600, 2300, "staple", "bowl-soup",
     [], 18, 2, "all", [], ["暖胃"], False),
    ("T05", "午市例汤（小份）", "每日午市轮换例汤，售完即止。", "soup", 800, 700, "staple", "bowl-soup",
     [], 40, 2, "lunch", ["蛋"], ["午市限定"], False),
    ("T06", "紫菜蛋花汤", "紫菜与蛋花，清爽咸鲜。", "soup", 1200, 1000, "staple", "bowl-soup",
     [], 30, 4, "all", ["蛋"], [], False),
    # 饮品 (8)
    ("D01", "酸梅汤", "乌梅与山楂慢熬，冰镇解腻。", "drink", 1200, 1000, "drink", "cup-cold",
     [], 60, 10, "all", [], ["招牌"], False),
    ("D02", "青提气泡水", "青提果泥与气泡水现调，清爽低甜。", "drink", 1800, 1600, "drink", "cup-cold",
     [], 40, 6, "all", [], [], False),
    ("D03", "冰镇豆浆", "现磨黄豆，冰镇后更顺口。", "drink", 1000, 900, "drink", "cup-cold",
     [], 50, 6, "all", ["大豆"], [], False),
    ("D04", "桂花米酿", "糯米酒酿配桂花，微甜带酒香。", "drink", 1600, 1400, "drink", "cup-tea",
     [], 30, 4, "all", ["米"], ["含微量酒精"], False),
    ("D05", "柠檬红茶", "锡兰红茶现萃，加鲜柠檬片。", "drink", 1400, 1200, "drink", "cup-tea",
     [], 40, 6, "all", [], [], False),
    ("D06", "冷萃乌龙", "高山乌龙低温冷萃，回甘清冽。", "drink", 1600, 1400, "drink", "cup-tea",
     [], 30, 6, "all", [], [], False),
    ("D07", "晚市特调·陈皮山楂饮", "陈皮与山楂同煮，酸甜生津，晚市限定。", "drink", 2000, 1800, "drink", "cup-cold",
     [], 16, 4, "dinner", [], ["晚市限定"], False),
    ("D08", "午市例饮·绿豆沙", "绿豆熬沙，绵密解暑，午市限定。", "drink", 1200, 1000, "drink", "cup-cold",
     [], 20, 4, "lunch", [], ["午市限定"], False),
]

PROMOTIONS = {
    "fullReduction": {
        "basis": "itemSubtotal",
        "tiers": [
            {"thresholdCents": 10000, "reduceCents": 1500},
            {"thresholdCents": 20000, "reduceCents": 3500},
            {"thresholdCents": 30000, "reduceCents": 6000},
        ],
    },
    "coupons": [
        {
            "id": "C-NEW10",
            "name": "新客满80减10",
            "type": "fixed",
            "valueCents": 1000,
            "minSpendCents": 8000,
            "memberOnly": False,
            "windows": None,
        },
        {
            "id": "C-MEM20",
            "name": "会员满120减20",
            "type": "fixed",
            "valueCents": 2000,
            "minSpendCents": 12000,
            "memberOnly": True,
            "windows": None,
        },
        {
            "id": "C-LUNCH90",
            "name": "午市9折券",
            "type": "percent",
            "percentOff": 10,
            "capCents": 2500,
            "minSpendCents": 6000,
            "memberOnly": False,
            "windows": ["lunch"],
        },
        {
            "id": "C-20030",
            "name": "满200减30",
            "type": "fixed",
            "valueCents": 3000,
            "minSpendCents": 20000,
            "memberOnly": False,
            "windows": None,
        },
        {
            "id": "C-15CAP30",
            "name": "8.5折券（封顶30）",
            "type": "percent",
            "percentOff": 15,
            "capCents": 3000,
            "minSpendCents": 15000,
            "memberOnly": False,
            "windows": None,
        },
    ],
    "serviceChargePercent": 10,
    "packagingFeeCents": 100,
    "serviceChargeModes": ["dine_in"],
    "packagingModes": ["takeaway"],
}

TABLES = {
    "defaultTable": "A01",
    "tables": [
        {"id": "A01", "label": "1号桌", "seats": 2},
        {"id": "A02", "label": "2号桌", "seats": 2},
        {"id": "A03", "label": "3号桌", "seats": 4},
        {"id": "A04", "label": "4号桌", "seats": 4},
        {"id": "A05", "label": "5号桌", "seats": 4},
        {"id": "A06", "label": "6号桌", "seats": 6},
        {"id": "A07", "label": "7号桌", "seats": 6},
        {"id": "A08", "label": "8号桌", "seats": 4},
        {"id": "A09", "label": "9号桌", "seats": 2},
        {"id": "A10", "label": "10号桌", "seats": 4},
        {"id": "A11", "label": "11号桌", "seats": 6},
        {"id": "A12", "label": "12号桌", "seats": 4},
    ],
}

TOKENS = {
    "color": {
        "paper": "#F6F0E4",
        "surface": "#FFFDF7",
        "ink": "#1E2B23",
        "muted": "#5C675E",
        "primary": "#1F5D45",
        "primaryInk": "#FFFDF7",
        "accent": "#B4471F",
        "accentSoft": "#F4DED2",
        "line": "#D9D0BE",
        "danger": "#A62B23",
        "ok": "#2E6B3E",
        "gold": "#7A5C16",
        "kdsBg": "#141B17",
        "kdsSurface": "#1E2822",
        "kdsInk": "#F2ECDD",
        "kdsMuted": "#AEB8AF",
        "kdsLine": "#34423A",
        "kdsAccent": "#E1B55C",
        "kdsDanger": "#F08A6E",
    },
    "font": {
        "sans": "\"Noto Sans SC\", \"PingFang SC\", \"Microsoft YaHei\", system-ui, sans-serif",
        "serif": "\"Noto Serif SC\", \"Songti SC\", \"SimSun\", serif",
    },
    "radius": {"sm": "8px", "md": "14px", "lg": "22px", "pill": "999px"},
    "space": {"1": "4px", "2": "8px", "3": "12px", "4": "16px", "5": "24px", "6": "32px", "7": "48px"},
    "touchMin": "44px",
}

ICON_FILES = [
    "bowl-noodle", "bowl-rice", "bowl-soup", "plate-cold", "plate-stirfry",
    "plate-grill", "cup-cold", "cup-tea", "dumpling", "eggplant", "corn",
    "chicken-wing", "tofu", "shrimp", "mushroom", "egg",
]

ICON_LABELS = {
    "bowl-noodle": "汤面碗", "bowl-rice": "米饭碗", "bowl-soup": "汤碗",
    "plate-cold": "凉菜盘", "plate-stirfry": "热炒盘", "plate-grill": "烤物盘",
    "cup-cold": "冷饮杯", "cup-tea": "茶杯", "dumpling": "蒸饺",
    "eggplant": "茄子", "corn": "玉米", "chicken-wing": "鸡翅",
    "tofu": "豆腐", "shrimp": "虾", "mushroom": "蘑菇", "egg": "煎蛋",
}

# Simple, original vector glyphs. No text, no external art.
BG = {
    "bowl-noodle": "#EBD9BC", "bowl-rice": "#E7DEC8", "bowl-soup": "#E3D3B8",
    "plate-cold": "#E6E2CF", "plate-stirfry": "#EBD2B6", "plate-grill": "#E8D7BC",
    "cup-cold": "#DCE8D8", "cup-tea": "#E8DFC8", "dumpling": "#EDE0C8",
    "eggplant": "#E4D8C4", "corn": "#EDE1B8", "chicken-wing": "#EAD8BF",
    "tofu": "#E6E2CF", "shrimp": "#EBD9C6", "mushroom": "#E1D8C1", "egg": "#EDE4C8",
}


def icon_body(key: str) -> str:
    cream = "#FFFDF7"
    green = "#1F5D45"
    leaf = "#7FA06D"
    gold = "#E8C57A"
    red = "#B4471F"
    ink = "#1E2B23"
    if key == "bowl-noodle":
        return f"""
<path d="M22 48h52c-2 18-12 28-26 28S24 66 22 48z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M22 48h52" stroke="{green}" stroke-width="5"/>
<path d="M30 58c6-7 14-7 20 0s14 7 20 0" fill="none" stroke="{gold}" stroke-width="4" stroke-linecap="round"/>
<path d="M60 22 43 50M71 26 53 52" stroke="{red}" stroke-width="3" stroke-linecap="round"/>
<path d="M38 28c-3-4 2-7-1-11M51 24c-3-4 2-7-1-11" fill="none" stroke="{leaf}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "bowl-rice":
        return f"""
<path d="M20 50h56c-2 17-12 26-28 26S22 67 20 50z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M30 50c2-13 30-13 34 0" fill="{gold}"/>
<circle cx="51" cy="40" r="13" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M44 36l3 3M53 33l3 3M48 44l3 3" stroke="{green}" stroke-width="3" stroke-linecap="round"/>
<path d="M24 58h48" stroke="{green}" stroke-width="5"/>
<path d="M40 24c-3-4 2-7-1-11M56 24c-3-4 2-7-1-11" fill="none" stroke="{leaf}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "bowl-soup":
        return f"""
<path d="M20 49h56c-2 17-12 27-28 27S22 66 20 49z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M20 49h56" stroke="{green}" stroke-width="5"/>
<ellipse cx="48" cy="48" rx="20" ry="6" fill="{gold}" stroke="{ink}" stroke-width="2"/>
<path d="M37 58c5 4 12 4 18 0" fill="none" stroke="{red}" stroke-width="3" stroke-linecap="round"/>
<path d="M60 30c8 1 11 8 8 14" fill="none" stroke="{ink}" stroke-width="3" stroke-linecap="round"/>
<path d="M38 26c-3-4 2-7-1-11M52 24c-3-4 2-7-1-11" fill="none" stroke="{leaf}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "plate-cold":
        return f"""
<ellipse cx="48" cy="54" rx="32" ry="18" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<ellipse cx="48" cy="52" rx="23" ry="12" fill="none" stroke="{green}" stroke-width="2"/>
<path d="M28 50c8-6 14-6 20 0M42 58c8-6 14-6 20 0M50 45c7-5 13-5 19 0" fill="none" stroke="{leaf}" stroke-width="4" stroke-linecap="round"/>
<circle cx="55" cy="50" r="3" fill="{red}"/><circle cx="39" cy="56" r="3" fill="{gold}"/>
<path d="M30 28c-2-5 3-6 1-11M46 24c-2-5 3-6 1-11" fill="none" stroke="{ink}" stroke-width="2.5" stroke-linecap="round" opacity=".45"/>
"""
    if key == "plate-stirfry":
        return f"""
<ellipse cx="48" cy="55" rx="32" ry="17" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M24 49c9-12 27-15 44-4-3 7-14 10-24 9-8-1-15-2-20-5z" fill="{gold}"/>
<circle cx="39" cy="48" r="4" fill="{red}"/><circle cx="52" cy="52" r="4" fill="{green}"/><circle cx="60" cy="45" r="3.5" fill="{leaf}"/>
<path d="M34 40c-2-5 3-6 1-11M50 36c-2-5 3-6 1-11" fill="none" stroke="{ink}" stroke-width="2.5" stroke-linecap="round" opacity=".45"/>
<path d="M22 64c10 6 42 6 52 0" fill="none" stroke="{green}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "plate-grill":
        return f"""
<ellipse cx="48" cy="57" rx="31" ry="16" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M27 30l42 26M69 30 27 56" stroke="{ink}" stroke-width="2.5" stroke-linecap="round"/>
<rect x="32" y="37" width="12" height="10" rx="3" fill="{red}" transform="rotate(32 38 42)"/>
<rect x="45" y="43" width="12" height="10" rx="3" fill="{gold}" transform="rotate(32 51 48)"/>
<rect x="55" y="34" width="11" height="9" rx="3" fill="{leaf}" transform="rotate(32 60 38)"/>
<path d="M26 36c-2-5 3-6 1-11M71 40c-2-5 3-6 1-11" fill="none" stroke="{ink}" stroke-width="2.5" stroke-linecap="round" opacity=".4"/>
"""
    if key == "cup-cold":
        return f"""
<path d="M32 26h32l-5 50H37z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M35 30h26l-2 22H37z" fill="{gold}" opacity=".85"/>
<rect x="42" y="34" width="9" height="9" rx="2" fill="#BFDDD6" stroke="{ink}" stroke-width="2" transform="rotate(12 46 38)"/>
<rect x="51" y="43" width="8" height="8" rx="2" fill="#BFDDD6" stroke="{ink}" stroke-width="2"/>
<path d="M59 17 50 34" stroke="{red}" stroke-width="4" stroke-linecap="round"/>
<circle cx="65" cy="30" r="5" fill="{leaf}"/>
"""
    if key == "cup-tea":
        return f"""
<path d="M27 34h38v28c0 9-7 14-19 14S27 71 27 62z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M65 42c13 0 13 20 0 20" fill="none" stroke="{ink}" stroke-width="4"/>
<ellipse cx="46" cy="35" rx="19" ry="6" fill="{gold}" stroke="{ink}" stroke-width="3"/>
<path d="M39 24c-3-4 2-7-1-11M51 26c-3-4 2-7-1-11" fill="none" stroke="{leaf}" stroke-width="3" stroke-linecap="round"/>
<path d="M27 56h38" stroke="{green}" stroke-width="4" opacity=".6"/>
"""
    if key == "dumpling":
        return f"""
<path d="M18 62c0-14 11-24 24-24 10 0 17 5 20 12 6-2 14 3 16 12z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M25 55c6-7 16-7 22 0M42 47c6-6 14-6 20 0" fill="none" stroke="{ink}" stroke-width="2.5" stroke-linecap="round"/>
<path d="M28 38c-2-5 3-6 1-11M46 30c-2-5 3-6 1-11" fill="none" stroke="{green}" stroke-width="2.5" stroke-linecap="round" opacity=".6"/>
<path d="M19 68h62" stroke="{gold}" stroke-width="5" stroke-linecap="round"/>
"""
    if key == "eggplant":
        return f"""
<path d="M38 28c13-8 32 3 34 20 2 17-11 30-27 30-13 0-22-8-22-20 0-13 6-23 15-30z" fill="#7C5A8A" stroke="{ink}" stroke-width="3"/>
<path d="M34 30c5-7 11-8 17-5-2 5-7 8-13 7z" fill="{leaf}" stroke="{ink}" stroke-width="2"/>
<path d="M30 49c7 11 19 17 33 17" fill="none" stroke="{cream}" stroke-width="3" stroke-linecap="round" opacity=".65"/>
<circle cx="58" cy="58" r="2" fill="{cream}"/><circle cx="47" cy="65" r="2" fill="{cream}"/>
<path d="M62 22c8-6 14-5 19 0" fill="none" stroke="{green}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "corn":
        return f"""
<path d="M48 20c14 0 22 18 20 40-2 14-9 22-20 22s-18-8-20-22c-2-22 6-40 20-40z" fill="{gold}" stroke="{ink}" stroke-width="3"/>
<path d="M34 28c-11 4-16 14-14 26 7-2 13-8 16-16zM62 28c11 4 16 14 14 26-7-2-13-8-16-16z" fill="{leaf}" stroke="{ink}" stroke-width="2"/>
<path d="M39 36h18M38 46h20M39 56h18M40 66h16M48 30v44" stroke="{ink}" stroke-width="2" opacity=".55"/>
"""
    if key == "chicken-wing":
        return f"""
<path d="M26 58c-4-14 6-29 22-32 11-2 20 5 22 15 2 12-6 21-18 22-5 0-9 3-12 8-6-2-11-6-14-13z" fill="{gold}" stroke="{ink}" stroke-width="3"/>
<path d="M61 27c7-4 14-2 16 4 2 5-2 10-8 10" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<path d="M30 47c7 2 13 7 17 15M39 36c6 2 12 7 15 14" fill="none" stroke="{red}" stroke-width="3" stroke-linecap="round" opacity=".7"/>
<circle cx="58" cy="52" r="2" fill="{ink}"/>
"""
    if key == "tofu":
        return f"""
<rect x="21" y="46" width="25" height="22" rx="4" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<rect x="45" y="36" width="26" height="24" rx="4" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<rect x="35" y="55" width="24" height="19" rx="4" fill="#F0E3C6" stroke="{ink}" stroke-width="3"/>
<path d="M27 53l8 5M51 44l9 6M40 63l8 4" stroke="{green}" stroke-width="3" stroke-linecap="round"/>
<circle cx="31" cy="60" r="2.5" fill="{red}"/><circle cx="50" cy="50" r="2.5" fill="{red}"/><circle cx="59" cy="66" r="2.5" fill="{leaf}"/>
"""
    if key == "shrimp":
        return f"""
<path d="M68 34c-17-10-40 0-40 20 0 12 10 21 23 21 8 0 14-3 18-9-11 2-24-2-28-11-4-9 3-17 13-19 7-1 13-1 20 3-1-3-3-5-6-5z" fill="#E7A07C" stroke="{ink}" stroke-width="3"/>
<path d="M62 64c5 4 11 5 17 3-3-5-7-8-12-9z" fill="{red}" stroke="{ink}" stroke-width="2.5"/>
<path d="M32 40c8-7 20-9 31-5" fill="none" stroke="{cream}" stroke-width="3" stroke-linecap="round" opacity=".6"/>
<circle cx="52" cy="45" r="2.5" fill="{ink}"/>
<path d="M56 30c1-5 4-8 8-9M62 33c4-3 8-4 12-3" fill="none" stroke="{ink}" stroke-width="2" stroke-linecap="round"/>
"""
    if key == "mushroom":
        return f"""
<path d="M22 49c0-18 12-29 27-29s26 11 26 29c-9 4-8 3-18 3H40c-8 0-9 1-18-3z" fill="#D9B28A" stroke="{ink}" stroke-width="3"/>
<path d="M40 51c0 8-2 14-6 19 5 5 13 5 18 0-3-5-4-11-4-19z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<circle cx="37" cy="35" r="4" fill="{cream}" stroke="{ink}" stroke-width="2"/>
<circle cx="56" cy="42" r="3.5" fill="{cream}" stroke="{ink}" stroke-width="2"/>
<circle cx="50" cy="28" r="3" fill="{cream}" stroke="{ink}" stroke-width="2"/>
<path d="M70 64c2-4 2-7 1-10" fill="none" stroke="{leaf}" stroke-width="3" stroke-linecap="round"/>
"""
    if key == "egg":
        return f"""
<path d="M18 55c0-13 13-23 31-23 16 0 30 9 30 21 0 14-15 23-31 23-18 0-30-9-30-21z" fill="{cream}" stroke="{ink}" stroke-width="3"/>
<circle cx="50" cy="52" r="12" fill="{gold}" stroke="{ink}" stroke-width="3"/>
<path d="M43 49c2-3 6-4 9-3" fill="none" stroke="{cream}" stroke-width="3" stroke-linecap="round"/>
<circle cx="33" cy="57" r="2" fill="{ink}" opacity=".4"/><circle cx="65" cy="60" r="2" fill="{ink}" opacity=".4"/>
<path d="M24 30 40 22" stroke="{red}" stroke-width="4" stroke-linecap="round"/>
"""
    raise KeyError(key)


def make_icon_svg(key: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" role="img" '
        f'aria-label="{ICON_LABELS[key]}">\n'
        f'  <rect width="96" height="96" rx="24" fill="{BG[key]}"/>\n'
        f'{icon_body(key)}'
        f'</svg>\n'
    )


LOGO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="巷口小馆标记">
  <circle cx="32" cy="32" r="31" fill="#1F5D45"/>
  <path d="M14 35h36c-2 12-8 18-18 18s-16-6-18-18z" fill="#FFFDF7"/>
  <path d="M14 35h36" stroke="#E1B55C" stroke-width="4"/>
  <path d="M24 22c-3-4 2-7-1-11M34 22c-3-4 2-7-1-11" fill="none" stroke="#F2ECDD" stroke-width="3" stroke-linecap="round"/>
  <path d="M25 13l10 11M35 13l7 9" stroke="#B4471F" stroke-width="2.5" stroke-linecap="round"/>
</svg>
"""


def validate(menu, promotions, tables):
    ids = [i["id"] for i in menu["items"]]
    assert len(ids) == 48, len(ids)
    assert len(set(ids)) == len(ids), "duplicate item id"
    assert len(menu["categories"]) == 6
    by_id = {i["id"]: i for i in menu["items"]}
    for item in menu["items"]:
        assert item["category"] in {c["id"] for c in menu["categories"]}
        assert item["course"] in {"cold", "hot", "staple", "drink"}
        assert item["windows"] in (["all"], ["lunch"], ["dinner"])
        assert item["icon"] in ICON_FILES, item["icon"]
        assert 0 < item["maxQty"] <= 10
        assert item["stock"] >= 0
        assert item["priceCents"] > 0 and item["priceCents"] % 100 == 0
        assert item["memberPriceCents"] is None or item["memberPriceCents"] < item["priceCents"]
        for group_id in item["modifierGroups"]:
            assert group_id in menu["modifierGroups"]
        for group_id in item["modifierGroups"]:
            group = menu["modifierGroups"][group_id]
            if group["required"]:
                assert group["kind"] == "single"
    tiers = promotions["fullReduction"]["tiers"]
    assert tiers == sorted(tiers, key=lambda t: t["thresholdCents"])
    assert len(promotions["coupons"]) == 5
    cids = [c["id"] for c in promotions["coupons"]]
    assert len(set(cids)) == len(cids)
    for c in promotions["coupons"]:
        if c["type"] == "percent":
            assert 0 < c["percentOff"] < 100 and c["capCents"] > 0
        else:
            assert c["type"] == "fixed" and c["valueCents"] > 0
        assert c["minSpendCents"] >= 0
    assert len(tables["tables"]) == 12
    assert by_id["G03"]["initialSoldOut"] is True
    assert by_id["H10"]["stock"] == 2
    assert by_id["C01"]["memberPriceCents"] == 2500
    assert by_id["S01"]["memberPriceCents"] == 3800
    assert by_id["D01"]["memberPriceCents"] == 1000
    return by_id


def main():
    items = []
    for (item_id, name, desc, category, price, member, course, icon, mods, stock,
         max_qty, windows, allergens, tags, sold_out) in RAW_ITEMS:
        items.append({
            "id": item_id,
            "name": name,
            "description": desc,
            "category": category,
            "priceCents": price,
            "memberPriceCents": member,
            "course": course,
            "windows": ["all"] if windows == "all" else [windows],
            "stock": stock,
            "initialSoldOut": sold_out,
            "maxQty": max_qty,
            "icon": icon,
            "modifierGroups": mods,
            "allergens": allergens,
            "tags": tags,
        })
    menu = {
        "schemaVersion": 1,
        "restaurant": RESTAURANT,
        "modifierGroups": MODIFIER_GROUPS,
        "categories": CATEGORIES,
        "items": items,
        "windows": {
            "lunch": {"label": "午市", "startMinute": 660, "endMinute": 840},
            "dinner": {"label": "晚市", "startMinute": 1020, "endMinute": 1260},
        },
    }
    validate(menu, PROMOTIONS, TABLES)

    INPUT.mkdir(parents=True, exist_ok=True)
    (INPUT / "menu.json").write_text(
        json.dumps(menu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (INPUT / "promotions.json").write_text(
        json.dumps(PROMOTIONS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (INPUT / "tables.json").write_text(
        json.dumps(TABLES, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (INPUT / "design-tokens.json").write_text(
        json.dumps(TOKENS, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    icons_dir = INPUT / "design" / "icons"
    icons_dir.mkdir(parents=True, exist_ok=True)
    ref_icons = REFERENCE / "assets" / "icons"
    ref_icons.mkdir(parents=True, exist_ok=True)
    for key in ICON_FILES:
        svg = make_icon_svg(key)
        (icons_dir / f"{key}.svg").write_text(svg, encoding="utf-8", newline="\n")
        (ref_icons / f"{key}.svg").write_text(svg, encoding="utf-8", newline="\n")
    (REFERENCE / "assets").mkdir(parents=True, exist_ok=True)
    (REFERENCE / "assets" / "logo.svg").write_text(LOGO_SVG, encoding="utf-8", newline="\n")

    bundle = {
        "menu": menu,
        "promotions": PROMOTIONS,
        "tables": TABLES,
        "tokens": TOKENS,
    }
    data_js = (
        "/* Generated by input/generate.py. Do not edit by hand. */\n"
        "window.SHDC_DATA = " + json.dumps(bundle, ensure_ascii=False, indent=2) + ";\n"
    )
    (REFERENCE / "js" / "data.js").write_text(data_js, encoding="utf-8", newline="\n")
    print("generated: 48 items, 6 categories, 3 modifier groups, 5 coupons, 12 tables, 16 icons")


if __name__ == "__main__":
    main()
