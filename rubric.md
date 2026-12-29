# 验收 rubric · 巷口小馆 · 晚高峰

**类型：** Visual Coding · 网站开发 · 餐饮点餐 · 专家
**对象：** 按 `brief.md` 交付的点餐页 + KDS 实现（参考成品在 `reference/`）
**规模：** 35 项二值判据 —— 视觉 V1–V6、功能 F1–F16、定量 Q1–Q10、来源 S1–S3

每一项只有「是」或「否」：**是** = 全部条件成立并有证据；**否** = 任一条件不成立或缺少证据。没有部分分。建议 35 项全部为「是」才判为达标；可在表后记录未通过项与证据位置。自动检查可复跑（见 `evidence/INDEX.md`），人工项以表和截图为准。

编写参照：WCAG 2.2 AA 的可测条目（对比度、焦点可见、键盘、目标尺寸、非颜色提示）与餐饮 POS 常见验收口径（金额逐项、库存守恒、出单与退菜、沽清、分账）。**没有具名的人类专业从业者参与编写、审阅或背书**；来源与制作方式已在 `SOURCES.md` 如实披露。

判定用到的固定口径：金额均为整数分；`data-cents` 为整数分；半入（half-up）；供应时段左闭右开；可售性顺序为 售罄 → 非供应时段 → 库存 ≤ 0；保留 6 档「订单-行」状态 `waiting/queued/cooking/ready/void`。

---

## 视觉 V1–V6

| ID | 是 / 否 判据 | 检查方法与证据 |
| --- | --- | --- |
| **V1** | **是**：390×844 下点餐页的品牌与桌台/时钟、会员与模式控件、搜索框、分类栏、菜品卡、底部购物车条顺序齐全，与 `input/design/01-menu-390x844.png` 的层级和配色基调一致；文档无横向滚动。**否**：缺任一区块，或出现遮挡/溢出/横向滚动。 | 在 390×844 打开 `index.html?table=A03&clock=12:30`；对照参考图与 `evidence/screenshots/01-menu-390.png`；`test_responsive_no_horizontal_overflow` 检查版面宽度。 |
| **V2** | **是**：设计令牌落地——页面底 `#F6F0E4`、卡片表面 `#FFFDF7`、主操作 `#1F5D45`（文字 `#FFFDF7`）、强调 `#B4471F`、卡片圆角 14px；正文、菜品描述、价格、购物车条等关键文本对比度 ≥ 4.5:1。**否**：任一令牌值明显偏离，或关键文本对比度 < 4.5:1。 | `input/design-tokens.json` 对照 `tests/e2e/test_app.py::test_contrast_and_touch_targets` 的 computed-style/对比度结果；`evidence/e2e.txt`。 |
| **V3** | **是**：1440×900 下 KDS 顶栏、5 张统计卡、订单卡区、右侧沽清栏完整可见，与 `input/design/03-kds-1440x900.png` 的深色操作台布局一致；1024×768 与 1440×900 均无页面级横向滚动。**否**：缺区块、重叠、或任一宽度横向滚动。 | 打开 `kds.html?clock=12:30`（有订单时）；对照参考图与 `evidence/screenshots/05-kds-1440.png`；`test_responsive_no_horizontal_overflow`、`test_contrast_and_touch_targets`。 |
| **V4** | **是**：不可售菜（售罄/非时段/已售完）、失效购物车行、超时单都有「文字 + 视觉」双通道提示，文字清楚写原因；失效行的提交被禁用；不可售卡片的 `disabled` 为 true。**否**：只靠颜色、原因缺失、失效仍可提交。 | `test_catalog_search_availability_and_offline_requests`、`test_kds_soldout_syncs_to_diner_cart_and_restores`、`test_kds_overtime_badge_and_clears_when_complete`；`evidence/screenshots/06-invalid-cart-390.png`、`07-kds-overtime-1440.png`。 |
| **V5** | **是**：KDS 深色主题落地——底 `#141B17`、卡面 `#1E2822`、文字 `#F2ECDD`、主按钮 `#E1B55C`（深色字）；KDS 正文与操作文字对比度 ≥ 4.5:1。**否**：关键色值偏离或对比度不足。 | `test_contrast_and_touch_targets` 的 KDS 部分；`evidence/e2e.txt`；参考图 03。 |
| **V6** | **是**：键盘聚焦时 outline 可见（≥ 2px、与背景可区分）；点餐页与 KDS 中可见的按钮/选择器/步进/开关高度均 ≥ 44 CSS px，按钮类宽度也 ≥ 44；关键按钮（加购/提交/起菜/出餐/退菜）达到同一尺寸。**否**：焦点不可见或任一可见交互目标小于 44×44（四舍五入 1px 容差）。 | `test_contrast_and_touch_targets`（`small_targets`）、`test_keyboard_only_checkout_and_escape_focus`（outline）；`evidence/e2e.txt`。 |

---

## 功能 F1–F16

| ID | 是 / 否 判据 | 检查方法与证据 |
| --- | --- | --- |
| **F1** | **是**：菜单从 `input/menu.json` 读取，显示 6 类 48 品；分类切换、按名称/描述/标签/过敏原搜索、空结果态都可用。**否**：数量不对、分类/搜索无响应、空态缺失。 | `test_catalog_search_availability_and_offline_requests`；参考 `menu-empty`。 |
| **F2** | **是**：菜品详情中必选单选组（辣度、份量）默认选第一项且只能选一项，可选加料可多选；规格改变时单价与数量小计即时更新；缺必选/未知选项/同组多选被拒绝。**否**：没有必选约束或价格不随规格变化。 | `test_member_modifier_unit_price_merge_and_line_quantity`；`tests/engine.test.js` 的 M1–M5；`tests/oracle.py`。 |
| **F3** | **是**：相同菜品+规格+备注合并为一行，不同规格分行；购物车可加减、移除；行小计与购物车条件数、商品小计正确；超 `maxQty` 或库存时不可继续加。**否**：重复行不合并、数量/金额错、可超上限。 | `test_member_modifier_unit_price_merge_and_line_quantity`；oracle 的库存/数量向量。 |
| **F4** | **是**：会员开关影响有 `memberPriceCents` 的菜品并即时重算；堂食/外带切换分别启用服务费/打包费；切换后购物车与明细更新，刷新后保留。**否**：会员价不生效、模式切换不重算或未持久化。 | `test_checkout_vector_breakdown_order_record_and_stock`、`test_takeaway_packaging_and_service_switch`、`test_reload_persistence_and_reset`。 |
| **F5** | **是**：非供应时段的菜不可点并显示「非供应时段」；初始售罄/库存 0 不可点；已入车后在另一标签停售或库存不足时，行变失效、禁止提交，移除后恢复；菜品数量不超过库存与 `maxQty`。**否**：任一状态仍可加购/提交或原因缺失。 | `test_catalog_search_availability_and_offline_requests`、`test_kds_soldout_syncs_to_diner_cart_and_restores`；oracle 的 4 个可售性场景 × 48 项。 |
| **F6** | **是**：满减命中最高档；券按门槛 → 会员 → 时段判定，不可用选项禁用并给出原因；每单最多一张；已选券因改车/取消会员/切模式失效时自动取消并提示。**否**：错误叠加、不可用券仍生效、失效后仍按旧折扣计价。 | `test_coupon_eligibility_and_member_switch_drops_member_coupon`；oracle V05/V06/V07/V08/V12/V13/V16/V18。 |
| **F7** | **是**：购物车/明细逐项显示商品小计、满减、券、服务费（堂食 10%）、打包费（外带 ¥1.00/份）、合计；数值变化即时更新；零值行也保留。**否**：缺少任一行、只显示总额、数值与规则不符。 | `test_checkout_vector_breakdown_order_record_and_stock`、`test_takeaway_packaging_and_service_switch`；`evidence/screenshots/02-cart-390.png`。 |
| **F8** | **是**：提交时重新校验可售/库存/规格；成功时生成顺序订单号（`A03-0001` / `OUT-0001`）、扣库存、清空购物车与券、显示成功与订单卡；失败时保留购物车并说明原因。**否**：未校验、未扣库存、订单号错、失败仍清空。 | `test_checkout_vector_breakdown_order_record_and_stock`、`test_double_click_creates_one_order_and_one_stock_decrement`、`test_takeaway_packaging_and_service_switch`；`evidence/screenshots/03-order-card-390.png`。 |
| **F9** | **是**：双击或快速重复提交只产生一张订单，`seq` 只加 1，库存只扣一次；无「购物车为空」之外的脏数据。**否**：产生第二张订单或多扣库存。 | `test_double_click_creates_one_order_and_one_stock_decrement`；`tests/e2e` 断言 `len(orders)==1`、`seq==1`、库存值。 |
| **F10** | **是**：`localStorage['shdc:v1:state']` 持久化并刷新恢复购物车、会员、模式、券、订单与库存；重置按钮恢复初始库存/售罄/序号/空车/空订单，且其他标签页同步；语法损坏或语义非法的存储状态（含订单 `modifiers` 数组中的 null/无 label 元素）被回退/清理，页面仍可用。**否**：刷新丢状态、重置不完整、或损坏状态导致页面/购物车/KDS 崩溃。 | `test_reload_persistence_and_reset`（含损坏 JSON、语义非法 cart、坏订单与嵌套非法 modifier）、`test_storage_unavailable_degrades`；store 结构与 `brief.md` 8.1 一致。 |
| **F11** | **是**：同一源的两个标签页无需刷新同步：点餐提交后 KDS ≤1 秒内出现订单卡；KDS 起菜/制作/出餐/退菜/停售/恢复反映到点餐页；点餐页操作也反映到 KDS。**否**：必须刷新或跨标签不同步。 | `test_kds_cross_tab_state_machine_and_void_restores_stock`、`test_kds_soldout_syncs_to_diner_cart_and_restores`；时间断言 1500ms 内可见。 |
| **F12** | **是**：KDS 冷/饮品初始 `queued`，热/主食初始 `waiting`；整单「起菜」→ 待制作 → 开始制作 → 出餐；每行只显示当前状态允许的按钮；全部出餐/退菜后订单完成并标记 `data-open=false`；仍有未完成行且已等 >15 分钟时显示超时与 `data-overtime=true`，完成后清除；未传 `clock` 时按本机时间每约 30 秒刷新（传入固定 `clock` 不影响）。**否**：状态越级、非法按钮出现、订单无法收尾、超时不更新，或省略 `clock` 时时钟/等待分钟完全不变。 | `test_kds_cross_tab_state_machine_and_void_restores_stock`、`test_kds_overtime_badge_and_clears_when_complete`（含 Playwright clock 的省略 `clock` 场景）；`evidence/screenshots/05-kds-1440.png`、`07-kds-overtime-1440.png`。 |
| **F13** | **是**：退菜仅在待起菜/待制作可用；退后行标已退菜、库存加回该行 `qty`（只加一次）、退款按 `unitCents×qty`、订单合计不变、对账显示退菜金额；制作中/已出餐无退菜按钮。**否**：可退已制作/已出餐行、退菜不回补或多补、重算订单折扣。 | `test_kds_cross_tab_state_machine_and_void_restores_stock`；`test_kds_overtime...`（不出现退菜按钮的隐含约束）；截图与 `evidence/e2e.txt`。 |
| **F14** | **是**：沽清面板覆盖全部 48 项；点「停售」后点餐页即时标「今日售罄」且车行失效，点「恢复」后重新可点；已提交订单不受影响；`aria-pressed` 反映状态。**否**：面板缺项、不同步、已下订单被破坏。 | `test_kds_soldout_syncs_to_diner_cart_and_restores`（含 `soldout-*[aria-pressed]` 共 48 项的断言）；对照 `evidence/screenshots/06-invalid-cart-390.png`。 |
| **F15** | **是**：分账 2–6 人可切换；默认 2 人；每行显示金额且合计等于订单合计；余分按前 R 位分配；切换人数即时更新；不改变订单/优惠。**否**：合计不等、余分规则错、超范围或改写订单。 | `test_split_bill_rounding`；oracle 的 5 组 split；`evidence/screenshots/04-split-390.png`。 |
| **F16** | **是**：仅用键盘可完成选菜→规格→加购→开购物车→提交；沉浸式对话框有可访问名称、焦点不逃逸、Esc 可关、关后回焦触发按钮；购物车变更经 `aria-live` 播报；正文/操作对比度与触控尺寸满足 V2/V5/V6；按钮/状态不只用颜色区分。**否**：键盘走不通、Esc 失败、焦点丢在背景、对比度/尺寸不达标。 | `test_keyboard_only_checkout_and_escape_focus`、`test_contrast_and_touch_targets`；`brief.md` 9–10 的 DOM/可访问要求。 |

---

## 定量 Q1–Q10

所有数值都要用 `data-cents` 或订单/存储中的整数分核对。`tests/oracle.py` 是独立 Python 复算，`tests/engine.test.js` 再让参考 JS 引擎与它逐项比对（562 条断言）。

| ID | 是 / 否 判据 | 检查方法与证据 |
| --- | --- | --- |
| **Q1** | **是**：示例单 V03 的 `itemSubtotal=14000`、`fullReduction=1500`、`couponDiscount=1250`、`serviceCharge=1125`、`packagingFee=0`、`total=12375`（分；会员、12:30 午市、堂食、午市 9 折券）；外带同单 V04 `total=11750`。**否**：任一数字不等。 | `tests/engine.test.js`（V03/V04）；`tests/oracle.py`；`evidence/oracle.txt`；UI `sum-total` 与 `test_checkout...` / `test_takeaway...`。 |
| **Q2** | **是**：满减取最高命中档——9999 分不触发（合成 X1），10000 分触发 1500，20000 分触发 3500，30000 分触发 6000；同档不叠加。**否**：任一门槛/档位/减免额不等。 | oracle 合成 X1/X2 与 V09/V10/V11；`tests/engine.test.js`。 |
| **Q3** | **是**：券资格判定正确——V05（18:30 用午市券）不生效；V06（非会员+午市券）生效；V07（会员+会员券）生效；V08（非会员+会员券）不生效；V16（11600 用满 15000 券）不生效；每单最多一张。**否**：任一资格或折扣状态相反。 | oracle/engine 的 V05/V06/V07/V08/V16 等；`couponEligible`、`appliedCouponId` 与 `couponDiscount` 断言。 |
| **Q4** | **是**：百分比券封顶与取整正确——V12 30000 用 8.5 折券封顶 3000；V13 15000 用 8.5 折券为 2025；合成 X3 350 的 15% 为 53（52.5 半入）；X4 券不把券前金额减成负数（3000 券减免 3000）；V18 固定券 1000。**否**：任一数值不等。 | oracle/engine：V12、V13、V18、X3、X4；`halfUpPercent` 直接断言。 |
| **Q5** | **是**：服务费/打包费取整正确——V13 服务费 `halfUp(11475×10%)=1148`；V15 外带打包费 `8×100=800`；V04 `5×100=500`；合成 X1 `halfUp(9999×10%)=1000`；V20 `total=10010`。**否**：任一金额不等或用了浮点/银行家舍入。 | oracle/engine 的 V13/V15/V04/X1/V20；`halfUpPercent(9999,10)=1000` 等直接断言。 |
| **Q6** | **是**：分账结果精确——12375 分：2 人 `[6188,6187]`、3 人各 4125、4 人 `[3094,3094,3094,3093]`、6 人 `[2063,2063,2063,2062,2062,2062]`；10001 分 3 人 `[3334,3334,3333]`；所有分账之和等于原总额。**否**：任一分配或总和不等。 | oracle 的 S1–S5；`test_split_bill_rounding`；`P.splitBill`。 |
| **Q7** | **是**：库存守恒——V03 提交后 C01 30→29、S01 20→18、D01 60→58；KDS 退菜 D01 后 58→60；不出现负库存；重置后恢复初始库存；`stock` 总和变化等于净下单量减净退菜量。**否**：库存与订单/退菜不守恒或出现负值。 | `test_checkout_vector_breakdown_order_record_and_stock`、`test_kds_cross_tab...`（D01=60）、`test_reload_persistence_and_reset`；直接读 `shdc:v1:state`。 |
| **Q8** | **是**：重复提交只生成 1 张订单；`seq` 只增加 1；同一菜品库存只扣一次；订单行数、状态与数量与实际提交一致。**否**：出现 2 张订单、`seq` 增加 2 或库存多扣。 | `test_double_click_creates_one_order_and_one_stock_decrement`；`test_checkout...` 的 `len(lines)=3`。 |
| **Q9** | **是**：KDS 统计与超时精确——V03 初始 `waiting=1, queued=2, cooking=0, ready=0, overtime=0`；起菜后 `queued=3, waiting=0`；开始制作 S01 后 `cooking=1, queued=2`；出餐后 `ready=1`；12:30 下单、12:50 看 KDS 时 `elapsed=20`、`overtime=1`；全部出餐后 `overtime=0`。**否**：任一计数不等或按份数而非行数统计。 | `test_kds_cross_tab...`、`test_kds_overtime...`；`stat-*` 的 `data-count`。 |
| **Q10** | **是**：引擎与 UI 不硬编码示例金额——将 `D01` 普通价由 1200 改为 1300、会员价由 1000 改为 1100 后，2 杯 D01 的堂食总额为 2860；再打开会员后为 2420（`data-testid="sum-total"`）。**否**：仍显示旧值或硬编码值。 | `test_runtime_reprice_is_not_hardcoded`（运行时覆盖 `data.js`）；oracle 的合成向量亦证明 `priceCart` 使用传入数据。 |

---

## 来源 S1–S3

| ID | 是 / 否 判据 | 检查方法与证据 |
| --- | --- | --- |
| **S1** | **是**：`SOURCES.md` 逐类说明来源与制作方式：全部题面、数据、设计图、代码、测试为 AI 在本单指令下原创制作；无真实客户委托、无真人设计师/工程师署名；未声称满足「真实委托脱敏或从业者制作」的来源路径，亦未声称买方确认；不含第三方图片/字体/数据。**否**：缺披露、虚构委托/署名、或把 AI 来源说成已获认可。 | 阅读 `SOURCES.md`；检查素材/代码/设计来源声明与 `input/README.md`、`reference/README.md` 一致；`MANIFEST.sha256` 提供逐文件哈希；`LICENSE`/`LICENSE-DOCS.md` 对应文件。 |
| **S2** | **是**：`LICENSE`（MIT，代码/测试，含 `input/generate.py`）与 `LICENSE-DOCS.md`（CC0-1.0，题面/数据/设计稿/文档）范围不冲突并覆盖复制、AI 模型训练、评测、改写加工与再分发；不含真实个人数据、生产数据、有效凭证或第三方权利；生效范围以交付文本为准。**否**：缺许可、许可范围不足或相互矛盾、含受限内容。 | 阅读 `LICENSE`、`LICENSE-DOCS.md`、`SOURCES.md`；`input/SHA256SUMS`、`MANIFEST.sha256` 与 `identify.py`。 |
| **S3** | **是**：场景为「餐饮点餐 · Visual Coding · 专家」，全新制作；`identify.py` 可输出题面与输入的 SHA-256；`MANIFEST.sha256` 覆盖全部交付文件；`tests/cross_check.py` 对同型公开题包 #10718/#9836 的文件级比较为 0 个逐字节相同文件（仅覆盖可比样本，不作全平台语义无重复保证）；参考成品不发起外部请求。**否**：命中大量相同文件、场景/题型不符或证据缺失。 | `python identify.py`、`python tests/cross_check.py`、`python scripts/file_manifest.py --check`；`evidence/identify.txt`、`evidence/cross-check.txt`；`test_catalog...` 的请求断言。 |

---

## 复跑与人工复核

```sh
# 1) 独立复算与参考引擎（无需浏览器）
python tests/oracle.py --check
node tests/engine.test.js

# 2) 浏览器端到端（需可选的 pytest + Playwright + Chromium）
python -m pytest tests/e2e -q

# 3) 指纹与去重
python identify.py
python tests/cross_check.py
```

- **自动**：Q1–Q10、F1–F16 的大部分行为、V2/V4/V5/V6 的量化部分由上述命令覆盖；`evidence/` 保存原始输出与截图。
- **人工**：V1/V3 的版面对照，V4 的文字与视觉状态，F16 的键盘可操作性（E2E 有自动流程，但人仍可复走）。人工判定时请在对应项写明「是/否 + 截图/步骤」。
- 若修改素材或数据，请重跑 `python input/generate.py`、`python tests/oracle.py --write-vectors`、`node tests/engine.test.js`、E2E 与 `tests/capture_evidence.py`，并更新 `input/SHA256SUMS`、`evidence/` 与本表。

## 已知限制（不构成隐含加分项）

- 不包含真实支付、打印、后端、账号、跨设备网络同步；分账仅为展示。
- 退菜明确采用「按提交单价退款，不重算整单优惠」口径；如业务改为重算，需要另立版本。
- 不保证 Chromium 之外的逐像素一致；Firefox/WebKit 仅建议做冒烟。
- 本题包的来源为 AI 原创合成，不是真实委托脱敏，也不是具名从业者作品；该来源路径是否被买方接受未经确认。
