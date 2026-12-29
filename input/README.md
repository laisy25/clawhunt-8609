# 输入素材说明

本目录是题目包的「输入素材」部分（四部分之一）。所有内容为虚构合成：店名、菜名、价格、桌台、人员叙述与时间均为本项目原创，不对应任何真实门店、真实顾客或生产系统。

## 文件清单

| 文件 | 内容 |
| --- | --- |
| `menu.json` | 48 道菜、6 个分类、3 个规格组、时段与库存；含菜品 id、名称、描述、分类、普通价/会员价（分）、KDS 出菜类别、供应时段、库存、初始售罄、每份上限、图标键、规格组、过敏原、标签 |
| `promotions.json` | 满减 3 档、5 张优惠券（固定额 / 百分比 + 封顶、门槛、会员限定、时段限定）、服务费率、打包费 |
| `tables.json` | 12 张虚构桌台（A01–A12）与默认桌台 |
| `design-tokens.json` | 颜色、系统字体栈、圆角、间距与最小触控尺寸（44px） |
| `design/01-menu-390x844.png` | 点餐页参考图（390×844，12:30、A03 桌、会员关闭、空购物车） |
| `design/02-cart-390x844.png` | 购物车与结算参考图（390×844，会员开启，3 行商品、午市 9 折券） |
| `design/03-kds-1440x900.png` | 后厨 KDS 参考图（1440×900，含一张订单与一张「制作中」） |
| `design/icons/*.svg` | 16 个自绘菜品图标源文件；与 `reference/assets/icons/` 相同 |
| `generate.py` | 数据与图标的确定性生成器（只用 Python 标准库）；重跑会重写上述 JSON、图标和 `reference/js/data.js` |
| `SHA256SUMS` | 本目录关键源文件的 SHA-256 清单（在最后一次生成与截图后计算） |

## 数据口径

### menu.json

- `restaurant`：品牌与题目参数。`splitMin` / `splitMax` 为分账人数范围（2–6），`overtimeMinutes` 为超时门槛（15）。
- `windows.lunch` = 11:00–14:00、`windows.dinner` = 17:00–21:00，均为**左闭右开**（14:00 整已不在午市，17:00 整进入晚市）。
- `categories`：`cold` 凉菜、`hot` 热炒、`staple` 主食、`grill` 烤物、`soup` 汤羹、`drink` 饮品。
- `modifierGroups`：
  - `spice`：必选单选，不辣/微辣/中辣/特辣，加价均为 0；
  - `portion`：必选单选，标准份 0 / 大份 +800 分；
  - `addon`：可选多选，溏心蛋 +300、花生碎 +200、加面 +400 分。
- `items[]` 字段：
  - `id`、`name`、`description`、`category`、`icon`、`modifierGroups`、`allergens`、`tags`；
  - `priceCents`：普通价（整数分）；`memberPriceCents`：会员价或 `null`；
  - `course`：`cold | hot | staple | drink`，决定 KDS 初始是待制作还是待起菜；
  - `windows`：`["all"]` / `["lunch"]` / `["dinner"]`；
  - `stock`：初始库存；`initialSoldOut`：初始是否售罄；`maxQty`：单个菜品行的最大份数。
- 示例：`C01` 山椒鸡丝凉面 2800/2500，`S01` 慢炖牛腩饭 4200/3800（大份 +800），`D01` 酸梅汤 1200/1000，`G03` 烤茄子初始售罄，`H10` 香辣虾球库存 2。

### promotions.json

- `fullReduction.tiers`：满足 `thresholdCents`（按 `itemSubtotal`）的最高档减 `reduceCents`；不会叠加多档。
- `coupons[]`：`id`、`name`、`type`（`fixed` / `percent`）、`valueCents` 或 `percentOff` + `capCents`、`minSpendCents`、`memberOnly`、`windows`（`null` 或 `["lunch"]` 等）。
- `serviceChargePercent`：堂食服务费率 10。
- `packagingFeeCents`：外带每份打包费 100 分。
- 券的资格、叠加顺序和取整在 `brief.md` 第 5 节完整定义；本文件只描述数据。

### tables.json

- `tables[]`：`id`（A01–A12）、`label`（1号桌–12号桌）、`seats`。
- `defaultTable` 为 A01；URL 的 `?table=` 合法值来自此表。

### design-tokens.json

- `color`：米纸底 `#F6F0E4`、表面 `#FFFDF7`、墨色 `#1E2B23`、静音文字 `#5C675E`、主色 `#1F5D45`、主色文字 `#FFFDF7`、强调 `#B4471F`、KDS 深色主题色等。
- `font.sans` / `font.serif`：系统字体栈；**不打包字体文件**。
- `radius`、`space`、`touchMin`。

## 参考图与参考成品的关系

三张参考图由参考成品在同一份数据下截图得到（`tests/capture_evidence.py` 可重建），用于对齐品牌、布局、信息层级和状态表达。它们不是第三方设计稿，也不复制任何外部图片或字体。`reference/` 是参考成品；`tests/e2e` 是验收辅助。

## 重新生成

在仓库根执行：

```sh
python input/generate.py
python tests/capture_evidence.py   # 需要可选安装的 Playwright + Chromium
```

`generate.py` 不含随机源、网络和第三方依赖；重跑后除 `SHA256SUMS` 外的输入与图标应逐字节一致（截图 PNG 由浏览器重新编码，尺寸与画面一致）。`SHA256SUMS` 在最终素材定稿后由维护者更新。

## 来源与许可

全部为原创合成与 AI 制作，详见 `../SOURCES.md`。素材与数据按 CC0-1.0 提供；`generate.py` 与测试按 MIT 提供。没有真实个人数据、生产数据、有效凭证或未获授权的第三方内容。
