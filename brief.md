# 巷口小馆 · 晚高峰

**Visual Coding · 网站开发 · 餐饮点餐 · 专家**

> 交付一个可在本机离线运行的点餐网页与后厨出餐台（KDS）：顾客扫码点餐、选规格、看真实到手价；后厨按起菜节奏出餐、退菜、沽清；同一桌的点单与后厨状态实时同步。难点是结算口径、不可售重校验、重复提交、跨页状态与可访问性，不是堆页面。

本文件是最终口径，描述**要交付什么、规则是什么、怎么判定**。素材在 `input/`，参考成品在 `reference/`，验收表在 `rubric.md`。三轮历史沟通见 `task/round-1.md`、`task/round-2.md`、`task/round-3.md`；若有冲突，以本文件为准。

---

## 1. 场景与目标

「巷口小馆」是一家虚构的小馆，午市 11:00–14:00、晚市 17:00–21:00 营业。顾客在桌上扫码，用手机完成点餐；店员/后厨在平板或电脑上看 KDS（Kitchen Display System）。

必须做到：

1. **点餐页**：读 `input/` 的数据渲染 48 道菜（6 类），支持搜索与分类、规格加价、购物车合并与改量、会员价、满减、券、堂食服务费/外带打包费、分账，以及本桌/本机已下订单。
2. **后厨 KDS**：新订单在不刷新页面的情况下到达另一标签页；按凉菜/饮品自动起菜，热菜/主食需要人工「起菜」；支持开始制作、出餐、退菜（未起菜或待制作时）、超时提示、沽清（86）管理。
3. **一致性与可信度**：计价全程整数分、取整规则明确；修改购物车或会员状态后，不合规的券要自动失效；提交失败/重复提交不产生第二单、不多扣库存；刷新后状态还在；本地存储不可用时仍能演示，但要明确告知。
4. **可访问**：仅键盘能完成点餐并提交；对话框有可访问名称、焦点陷阱、Esc 关闭与回焦；正文与关键控件达到 WCAG 2.2 AA 对比度；移动端目标尺寸至少 44×44 CSS px；320–1440 宽度无页面级横向滚动。
5. **可验证**：实现 `rubric.md` 所列的 `data-testid`、状态属性与 `localStorage` 契约，使检查和自动测试能读取同一组事实。

## 2. 运行与边界

- 运行环境：近期 Chromium（桌面或移动模拟）。由本机静态文件服务器提供，例如在包根执行 `python3 -m http.server 8609` 后访问 `/reference/index.html` 与 `/reference/kds.html`。
- **无构建、无外网、无运行时第三方依赖**：HTML/CSS/原生 JavaScript；不得请求 CDN、外部字体、图片、埋点或后端。图标用 `reference/assets/icons/` 的自绘 SVG；字体用系统字体栈，不打包字体文件。
- 可用 Node.js 20+ 运行纯函数测试，用 Python 3.10+ 运行 oracle 与静态服务器；pytest/Playwright/Chromium 仅在跑 E2E 时需要，不属于参考成品的运行时依赖。
- 页面入口：
  - `reference/index.html?table=A03&clock=12:30`（点餐）
  - `reference/kds.html?clock=12:30`（后厨）
- 查询参数：
  - `table`：可选。省略时用 `input/tables.json` 的 `defaultTable`；出现但不在 12 桌中时，必须是阻断性错误页，不显示菜单、不显示购物车条。
  - `clock`：可选，`HH:MM`（24 小时制）。合法则作为「服务时钟」；缺失或非法时用本机当前时间，并按 30 秒左右的粒度刷新（定时器在后台标签可能被浏览器节流）。测试固定传 `clock`，实现不得忽略它而读取真实时间。
  - 当前供应时段由服务时钟按第 3 节计算；`table` 与 `clock` 仅影响本页，不写入订单以外的持久状态。
- 刷新页面保留购物车、会员开关、堂食/外带、订单、库存、沽清与 KDS 状态。点餐页与 KDS 在同一浏览器的同一源下相互同步（BroadcastChannel 或 `storage` 事件均可；不要求跨设备网络同步）。
- 重置按钮清空本机状态并恢复初始数据（包括订单、seq、库存、沽清、购物车、会员、模式、券）。重置后另一标签页也要收到同步。

## 3. 数据与时间

数据源（唯一事实源）：

- `input/menu.json`：`restaurant`、`modifierGroups`、`categories`、`items`、`windows`。字段定义见 `input/README.md`。
- `input/promotions.json`：满减档位、5 张券、服务费率、打包费。
- `input/tables.json`：12 张虚构桌台 A01–A12。
- `input/design-tokens.json` + `input/design/*.png` + `input/design/icons/*.svg`：视觉输入。
- `reference/js/data.js` 是由 `input/generate.py` 生成的浏览器 bundle，内容必须与上述 JSON 一致；不得手工修改成另一份数据。

服务时钟与供应时段（半开区间，左闭右开）：

- 午市 `11:00 ≤ t < 14:00`；晚市 `17:00 ≤ t < 21:00`；其余为「非供应时段」。
- 每道菜的 `windows` 为 `["all"]`、`["lunch"]` 或 `["dinner"]`。`all` 始终可售；`lunch`/`dinner` 仅在对应时段可售，非供应时段只显示并允许 `all` 菜。
- 菜品的 `course` 决定 KDS 起菜行为：`cold`（凉菜）与 `drink`（饮品）在提交后自动进入「待制作」；`hot`（热炒/烤物）与 `staple`（主食/汤羹）先进入「待起菜」，必须由 KDS 人工「起菜」后才进入「待制作」。
- 截止时间：`overtimeMinutes = 15`。KDS 的已等时间 `elapsed = max(0, kdsClock - order.placedAtMinutes)`；订单仍有未完成行（待起菜/待制作/制作中）且 `elapsed > 15` 时标为超时。KDS 时钟早于下单时刻按 0 计；不处理跨日。

金额与数量：

- 所有金额为**整数分**；显示为 `¥123.75` 形式。`data-cents` 永远是整数分，折扣也存正数（只在文案前加 `-`）。
- 数量必须是正整数。单品每行数量不超过 `item.maxQty`；同一 `itemId` 的所有行数量合计不超过当时的 `stock`。

## 4. 可售性、规格与购物车

### 4.1 可售性

对每道菜按以下顺序判定，取第一个命中的原因：

1. `soldOut[itemId] === true`（KDS 停售或初始 `initialSoldOut`）→「今日售罄」；
2. 菜品 `windows` 不含 `all`，且不含当前供应时段 →「非供应时段」；
3. `stock[itemId] <= 0` →「已售完」；
4. 否则可售。

不可售的菜品卡片必须 `disabled` 并在卡片上显示原因文字；购物车里已经存在的不可售行不能静默删除，必须标记为失效并显示原因，阻止提交，直到用户移除。

### 4.2 规格与单价

每道菜的 `modifierGroups` 决定可选项：

- `required: true` 且 `kind: "single"` 的组必须**恰好选 1 项**；`kind: "multiple"`（本数据里均为可选加料）可选 0 到多项。界面打开时，必选组默认选中第一项。
- 未选必选组、同组多选、选择了菜品未声明的组或未知选项，都必须被判定为非法，不能加入购物车。
- `baseCents = member && item.memberPriceCents != null ? item.memberPriceCents : item.priceCents`；
- `unitCents = baseCents + Σ 已选选项的 deltaCents`；会员价只替换基础价，规格加价不随会员打折。
- 同一 `itemId` 且规格集合与备注都相同的行要合并数量；规格或备注不同则分行。
- 每行可加的剩余上限 = `min(item.maxQty - 本行已有数量, stock[itemId] - 该菜在购物车中的总数量)`；不得超过，超过时给出可理解的提示。
- 会员开关（`member`）在点餐页头部；切换后菜单价格与购物车立即重算。模式（堂食 `dine_in` / 外带 `takeaway`）也在头部切换并持久化。

### 4.3 购物车

- 打开购物车后，每行显示名称、规格/备注、数量步进、行小计与移除；数量减到 1 以下应移除或禁用减号，不能产生 0 或负数。
- 底部购物车条显示总件数与商品小计（`Σ unitCents × qty`，不含满减/券/服务费/打包费）。
- 购物车为空时可打开，显示空态，提交必须禁用。
- 失效行/超库存行要显示「失效原因」，提交按钮必须禁用；移除后如无其他问题要恢复可提交。

## 5. 计价规则（必须逐项复现）

以下 `itemSubtotal` 指购物车所有行的 `unitCents × qty` 之和（**加入规格加价后、任何折扣之前**）。全程整数运算，禁止用浮点累计金额。

1. **满减**：在 `promotions.fullReduction.tiers` 中取 `thresholdCents ≤ itemSubtotal` 的最高门槛档，得到 `fullReduction`；没有命中则为 0。`afterFull = itemSubtotal - fullReduction`。满减按 `itemSubtotal` 判定，不叠加多档。
2. **券资格**（每单最多用 1 张，也可不用）：同时满足才可用：
   - `itemSubtotal ≥ coupon.minSpendCents`；
   - 若 `coupon.memberOnly` 为真，`member` 必须为真；
   - 若 `coupon.windows` 是数组，当前供应时段必须命中（例如 `C-LUNCH90` 只在午市可用）。
   - 资格判定顺序：先门槛，再会员，再时段。不可用的券在选择器中 `disabled`，并显示原因（差多少、仅会员、仅午市等）。
3. **券折扣**（仅在合格时）：
   - `fixed`：`min(valueCents, afterFull)`；
   - `percent`：`min(capCents, halfUp(afterFull × percentOff / 100), afterFull)`；
   - `halfUp(x) = floor(x + 0.5)`，等价于整数算式 `floor((afterFull × percentOff + 50) / 100)`；券折扣不能把 `afterFull` 变成负数。
4. **券后**：`afterCoupon = afterFull - couponDiscount`。
5. **服务费**（仅堂食）：`serviceCharge = halfUp(afterCoupon × serviceChargePercent / 100)`，本数据费率 10%。
6. **打包费**（仅外带）：`packagingFee = packagingFeeCents × 总数量`，本数据每份 100 分。
7. **合计**：`total = afterCoupon + serviceCharge + packagingFee`。
8. 展示时逐项列出：商品小计、满减、券、服务费（堂食 10%）、打包费（外带 ¥1.00/份）、合计；即使某行是 0 也保留占位，便于核对。`sum-item/full/coupon/service/packaging/total` 的 `data-cents` 必须为正整数分。
9. 如果用户已选券后，编辑购物车、切换会员或模式导致券不再合格：必须**自动取消所选券**并给出提示，不能继续按旧折扣计算。切换会员使 `C-MEM20` 失效是必测场景。
10. 固定示例（供核对）：会员、12:30 午市、堂食；山椒鸡丝凉面（会员 2500 + 溏心蛋 300）+ 慢炖牛腩饭（大份：会员 3800 + 800，×2）+ 酸梅汤（会员 1000，×2）→ 商品小计 14000；满减 1500；午市 9 折券折扣 1250；券后 11250；服务费 1125；合计 **12375**。同一单改为外带 → 服务费 0、打包费 5×100=500、合计 **11750**。3 人分账各 4125；4 人为 3094/3094/3094/3093；6 人为 2063/2063/2063/2062/2062/2062。

## 6. 提交、订单与分账

### 6.1 提交校验

点击「提交订单」时（按当时最新状态）必须再次校验：

- 购物车非空；每行 `qty` 为正整数且 ≤ 单品上限；该菜所有行合计 ≤ 当前库存；
- 每行仍可售（见 4.1）；每行的规格仍合法；
- 所选券若存在则必须合格（或已经被自动取消）。

任何一项不通过：不产生订单、不扣库存、不扣券，保留购物车并说明原因。校验通过后：

- 生成订单号：堂食 `桌台号-4位序号`（如 `A03-0001`），外带 `OUT-4位序号`（如 `OUT-0001`）；序号来自全局 `seq`，每次成功提交 +1。`seq` 从 0 开始，重置后归零。
- 订单快照包含：`id, seq, table, tableLabel, mode, member, placedAtMinutes, placedAtLabel, lines, itemSubtotal, fullReduction, afterFull, couponId, couponName, couponDiscount, afterCoupon, serviceCharge, packagingFee, totalCents, totalQuantity`（字段名可按 `localStorage` 契约，但语义必须齐全）。
- 每个订单行包含：`lineId = 订单号-L1、L2…`、`itemId, name, qty, unitCents, lineTotalCents, modifiers, modifierIds, note, course, status`。初始 `status`：`cold`/`drink` 为 `queued`；`hot`/`staple` 为 `waiting`。
- 扣减每道菜 `stock` 的本单数量（按 `itemId` 汇总），清空购物车与所选券，并在本桌/本机订单区显示新订单与成功提示。
- **防重**：提交处理中禁用/忽略再次点击；快速双击或重复触发只允许产生一张订单，库存只扣一次。成功提交后购物车清空，页面刷新后同一订单仍在。

### 6.2 订单列表与分账

- 点餐页「已下订单」显示当前上下文的订单：堂食时为本桌（`table` 相同）；外带时为外带订单。按 `seq` 倒序（最新在前）。每张订单卡片展示订单号、时间、行状态摘要、合计与「分账」。
- 订单行状态映射：`waiting` 待起菜，`queued` 待制作，`cooking` 制作中，`ready` 已出餐，`void` 已退菜。
- 「分账」对话框允许 2–6 人（`splitMin`/`splitMax`）：等额分摊，余数 R 分由前 R 位各多 1 分，`sum(shares) === order.totalCents`；默认 2 人。分账只读订单合计，不重新计算优惠、不改订单；人数改变立即重算。分账结果是界面展示，不必持久化。

## 7. 后厨 KDS

`reference/kds.html` 读同一份 `localStorage`，显示所有订单，不按桌台筛选。页面没有任何外网依赖。

### 7.1 订单卡片与状态机

- 订单卡片元素带 `data-order-id`、`data-open`（是否仍有 `waiting/queued/cooking` 行，`true`/`false`）与 `data-overtime`（是否超时，`true`/`false`）。
- 行状态只能按以下方向变化，非法转移的按钮不得出现：
  - `waiting`（待起菜）→（整单「起菜」）→ `queued`；
  - `waiting` 或 `queued` →（退菜）→ `void`；
  - `queued` →（开始制作）→ `cooking`；
  - `cooking` →（出餐）→ `ready`。
- 整单「起菜」把该单所有 `waiting` 行变为 `queued`；没有 `waiting` 行时不显示起菜按钮。按钮文案可标出数量。
- 每行只会出现与其状态相符的操作按钮：`waiting` 行只有「退菜」；`queued` 行有「开始制作」和「退菜」；`cooking` 行只有「出餐」；`ready`/`void` 无操作。
- 订单所有行都到 `ready` 或 `void` 时算完成；完成单保留显示，但不得计入超时。
- **退菜**：只允许在 `waiting` 或 `queued` 时退；立即把该行设为 `void`，恢复该菜库存 `stock[itemId] += qty`（库存只回补一次），并记录该行退款 `unitCents × qty`（按提交时的单价，**不重新计算**满减/券/服务费，订单合计不变）。`cooking`/`ready` 不允许退菜。界面显示一行退菜退款合计，并标注「按单价、不重算」的口径。
- **超时**：对仍有未完成行的订单，`elapsed > 15` 即超时；超时订单一律显示红色「超时」文字徽标与 `data-overtime="true"`，顶栏「超时订单」计数 +1。完成后超时标记消失。
- 顶栏统计 `stat-waiting`、`stat-queued`、`stat-cooking`、`stat-ready`、`stat-overtime`，`data-count` 与文本均为数字：
  - waiting/queued/cooking/ready 统计**行数**（不是份数），覆盖所有订单；
  - overtime 统计超时订单数。
- 订单卡片排序：未完成在前、完成在后；同类按 `seq` 倒序，新单靠前。新订单到达时通过 `aria-live` 宣告。
- 页面内不刷新即可看到点餐页新提交的订单（同一浏览器、同源）。测试要求更严格的「1 秒内」到达。

### 7.2 沽清（86）

- KDS 侧栏按分类列出全部 48 项，每项有「停售/恢复」按钮（`data-testid="soldout-<itemId>"`），当前数量。停售即 `soldOut[itemId] = true`；恢复为 `false`。
- 停售后点餐页立即把该菜卡片置为不可售（原因「今日售罄」），购物车中已存在的该菜行变为失效并阻止提交；恢复后重新可售。已提交的订单不受 86 影响（仍可起菜/退菜/出餐）。
- 86 与 `stock` 互不动：86 不改库存数字；退菜只回补因下单而扣的库存。

## 8. 持久化、同步与降级

### 8.1 存储契约

使用 `localStorage`，键名 **`shdc:v1:state`**，值是 JSON，至少包含：

```json
{
  "version": 1,
  "seq": 0,
  "member": false,
  "mode": "dine_in",
  "couponId": null,
  "cart": [{ "itemId": "C01", "modifierIds": ["spice:none", "addon:egg"], "note": "", "qty": 1 }],
  "orders": [],
  "soldOut": { "G03": true },
  "stock": { "C01": 30 }
}
```

- `soldOut` 与 `stock` 需要覆盖全部 48 项；缺失项按输入初始值补全；非法/损坏的 JSON 不得让页面崩溃，回退到初始状态。
- 语法合法但语义非法的状态也不得让页面崩溃：例如 `cart` 行的规格缺失必选项/含未知规格，或 `orders` 行缺少关键字段、金额不是整数。实现应丢弃对应非法行/订单（或整体回退初始状态），使菜单、购物车对话框与 KDS 仍可使用。
- 每次成功操作都要写回并广播；刷新后 `cart / orders / stock / soldOut / member / mode / couponId / seq` 必须与刷新前一致（同一版本内）。
- 测试与评分会读取该键来核对库存守恒、订单数量与是否重复提交；额外字段允许，但不能改变上述字段语义。
- 提交需具有请求级幂等性：同一份购物车在一次提交过程中不能产生第二张订单（`seq` 只加 1，库存只扣一次）。具体实现可以用请求号、签名或同步锁；验收看结果。

### 8.2 同步与降级

- 在同一个浏览器上下文的两个标签页（点餐页与 KDS、或两个点餐页）之间，通过 `BroadcastChannel` 和/或 `window` 的 `storage` 事件同步；接收方要重绘，不得要求刷新。提交后 KDS 1 秒内出现 `ticket-<orderId>`；KDS 停售后点餐页同样无需刷新。
- 若 `localStorage` 被浏览器禁用/抛错：页面仍可打开与操作（内存状态），但要在页面显示 `data-testid="storage-banner"` 的持续提示，说明「存储不可用：本页可继续点餐，但刷新后数据不会保留，也无法与后厨同步」；刷新后回到初始状态。测试通过初始化脚本让 `localStorage` 抛 `SecurityError` 模拟。

## 9. 访问、视觉与响应式

### 9.1 视觉

- 设计令牌：`input/design-tokens.json`；米纸底 `#F6F0E4`、表面 `#FFFDF7`、墨色 `#1E2B23`、主色 `#1F5D45`、强调 `#B4471F`、KDS 深色主题（`#141B17` / `#1E2822` / `#F2ECDD` / `#E1B55C` 等）。主按钮/选中态主色用 `#1F5D45`；KDS 主操作按钮用 `#E1B55C`。
- 三张参考图：`input/design/01-menu-390x844.png`（点餐）、`02-cart-390x844.png`（购物车结算）、`03-kds-1440x900.png`（KDS）。参考图用于对齐布局、层级、间距和状态表达，不要求逐像素复刻；但以下要成立：
  - 390×844 点餐：品牌头部/桌台/时钟、搜索框、分类栏、菜品卡、底部购物车条完整；菜品卡显示图标、名称、描述、标签/售罄、价格；长描述截断不撑破卡片。
  - 390×844 购物车：底部/居中对话框，行、数量步进、移除、优惠券、费用明细、合计、提交；失效行有显著且带文字的警示。
  - 1440×900 KDS：顶栏、5 张统计卡、左侧订单卡、右侧沽清栏；深色背景、浅色文字、金色主按钮；状态与操作按钮清晰。
- 不使用外部图片/图标/字体；图标在 `reference/assets/icons/` 与 `input/design/icons/` 保持一致（`input/generate.py` 生成）。
- 文字对比度：正文与关键操作文字达到至少 4.5:1；大字号或图形至少 3:1。焦点可见：键盘聚焦时有明确 outline（≥2px，与背景有可见差异）。

### 9.2 可访问与响应

- 仅用键盘（Tab/Shift+Tab/Enter/Space/Escape）能完成：打开菜品 → 选规格（默认已选必选）→ 加购 → 打开购物车 → 选券 → 提交；对话框内焦点不逃出，Esc 关闭后焦点回到触发按钮（菜品对话框回到菜品卡）。
- 对话框有可访问名称（`aria-label` 或 `aria-labelledby`），关闭按钮可被键盘访问；购物车件数/合计的变化通过 `aria-live="polite"` 区域播报；加载/错误不依赖纯颜色（同时有文字）。
- 所有可见交互控件（按钮、选择器、步进、关闭、分类、开关）高度至少 44 CSS px；按钮类宽度也至少 44 CSS px。关键内容不得被底部购物车条永久遮挡（页面底部留出安全间距）。
- 320、390、768、1024、1440 宽度下，`document.documentElement.scrollWidth ≤ window.innerWidth`（允许 1px 取整误差）；弹层自身也不得产生横向溢出。KDS 在 1024×768 与 1440×900 下不出现页面级横向滚动。
- 尊重 `prefers-reduced-motion`（有不依赖动画的完整操作路径即可）。

## 10. 测试契约（`data-testid` 与属性）

实现要提供以下锚点；文本与视觉可自由设计，但这些锚点、数值属性和状态语义是评分器读取事实的接口。缺失或数值错误会直接导致对应 rubric 项无法通过。

### 10.1 点餐页

- 头部：`table-label`、`clock-label`、`member-toggle`（checkbox）、`mode-dine`、`mode-takeaway`（`aria-pressed`）。
- 菜单：`search`、`cat-all`、`cat-<categoryId>`（`aria-pressed`）、`dish-<itemId>`（button；不可售时 `disabled`；`data-item-id`、`data-available="true|false"`）、`menu-empty`。
- 菜品对话框：`dish-dialog`、`dish-close`、`dish-qty-inc`、`dish-qty-dec`、`dish-qty`、`dish-note`、`dish-unit`（`data-cents`）、`dish-total`（`data-cents`）、`dish-stock`、`dish-add`、`dish-error`、`mod-<groupId>-<optionId>`。必选单选项默认选中第一项；加料为多选。
- 购物车条与对话框：`cart-open`、`cart-count`、`cart-bar-total`（`data-cents`）、`cart-dialog`、`cart-close`、`cart-line`（`data-item-id`、`data-valid="true|false"`）、`line-qty`、`line-inc`、`line-dec`、`line-remove`、`line-total`（`data-cents`）、`line-problem`、`coupon-select`、`coupon-hint`、`sum-item`、`sum-full`、`sum-coupon`、`sum-service`、`sum-packaging`、`sum-total`（后六个都带 `data-cents`）、`cart-warn`、`submit-order`、`toast`、`storage-banner`。
- 订单与分账：`order-success`、`order-success-id`、`order-card`（`data-order-id`）、`order-id`、`order-total`（`data-cents`）、`orders-empty`、`reset-data`、`split-open`（`data-order-id`）、`split-dialog`、`split-close`、`split-count`、`split-row`（每行带 `data-cents`）、`split-total`（`data-cents`）。
- 提交按钮在购物车为空或存在无效行时必须 `disabled`；加购/改量/移除后费用与数量即时更新。

### 10.2 后厨 KDS

- 顶栏：`kds-clock`、`stat-waiting`、`stat-queued`、`stat-cooking`、`stat-ready`、`stat-overtime`（均带 `data-count` 与数字文本）、`storage-banner`。
- 订单：`ticket-<orderId>`（`data-order-id`、`data-open`、`data-overtime`）、`overtime-<orderId>`（超时时可见）、`ticket-fire-<orderId>`（有等待行时可见）、`kds-line`（`data-line-id`、`data-item-id`、`data-status`）、`start-<lineId>`、`serve-<lineId>`、`void-<lineId>`。`lineId` 按订单行序生成：`<orderId>-L1`、`-L2`…。
- 沽清：`soldout-<itemId>`（`aria-pressed` 反映是否停售），列表覆盖全部 48 项；`kds-empty` 在无订单时显示。

### 10.3 状态与值

- 行状态值只能是 `waiting | queued | cooking | ready | void`；模式值只能是 `dine_in | takeaway`。
- `data-cents` 是整数分（正数；折扣也写正数，不允许 `"¥123.75"` 或浮点数）。
- 所有显示文本用简体中文与 `¥` 符号；数量与时间可带单位。

## 11. 评分与参考

- 验收表见 `rubric.md`：视觉 V1–V6、功能 F1–F16、定量 Q1–Q10、来源 S1–S3，全部为可判定的「是/否」。每一项写明了检查方法、证据和通过条件。
- 可复现检查：
  - `python tests/oracle.py --check`（独立复算，不引用 `reference/`）；
  - `node tests/engine.test.js`（参考实现的纯函数与独立向量逐分比对）；
  - 可选 `python -m pytest tests/e2e -q`（需 pytest/Playwright/Chromium；覆盖交互、键盘、对比度、响应式、跨标签页、存储降级与运行时改价）。
- `reference/` 是参考成品；它只依赖 `input/` 派生数据与自绘素材。`tests/` 是验收辅助，不是参考成品的运行时依赖。

## 12. 非目标

真实支付/退款、发票、打印机、会员账号体系、后端数据库、跨设备网络同步、外卖骑手、预订/排队、跨日营业、实时价格接口、第三方地图/支付/字体/图片、真实门店/人员/顾客数据、原生 App 或小程序、营销内容。超出本需求的功能不参与评分，也不应破坏以上行为。

> 本题目包的全部数据、品牌、人物、桌台与文本为虚构合成；不来自真实门店、真实顾客或生产系统。来源与许可见 `SOURCES.md` 与 `LICENSE*`。
