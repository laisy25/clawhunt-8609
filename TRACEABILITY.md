# 追溯表 · 客户验收 / 三轮需求 / 代码 / 测试 / rubric

用途：让验收方不依赖口头说明，可以沿任一需求找到实现、可复跑检查和 rubric 判据。测试全名见 `tests/e2e/test_app.py`、`tests/engine.test.js`、`tests/oracle.py`；证据在 `evidence/`。

## 一、客户五条验收的落点

| 客户验收 | 交付物 | 验证 / 证据 | 结果 |
| --- | --- | --- | --- |
| 1. 完整题包：原始需求、输入素材、参考成品、rubric 四部分同目录/仓库 | `brief.md`、`task/round-1..3.md`；`input/`；`reference/`；`rubric.md` | `README.md` 四部分表；`identify.py --write-sums`；目录/文件清单；`rubric.md` 35 行 | 全部同仓；`input/SHA256SUMS` 覆盖本目录全部输入文件（见该文件清单） |
| 2. 参考成品干净环境可运行、逐条对应需求、达交付水准 | `reference/index.html`、`reference/kds.html`、`reference/js/*`、`reference/css/style.css` | 无构建、无外网、无运行时依赖；`python3 -m http.server 8609`；`tests/oracle.py --check`、`node tests/engine.test.js`、`python -m pytest tests/e2e -q`、`scripts/clean_run.py` | **562** 条引擎断言通过；**17** 个 E2E 通过；净环境 **CLEAN RUN PASS**（`evidence/clean-run.txt`） |
| 3. rubric 对视觉、功能、定量各有可判定（是/否）条件 | `rubric.md` | 35 项：视觉 V1–V6、功能 F1–F16、定量 Q1–Q10、来源 S1–S3；每项写「是/否」判据、检查方法、证据；`tests/` 可复跑 | 35/35 项有判据；可复跑检查覆盖 Q1–Q10、F1–F16 的主要行为与 V2/V4/V5/V6 的量化条件；V1/V3 及少量展示细节按截图与步骤人工对照 |
| 4. 素材来源与授权说明，覆盖训练并允许改写 | `SOURCES.md`、`LICENSE`、`LICENSE-DOCS.md`、`input/SHA256SUMS`、`MANIFEST.sha256`、`identify.py` | 来源逐类表；AI 制作与未确认来源路径的披露；MIT（代码/测试）+ CC0 1.0（题面/数据/设计/文档/向量）；无第三方素材/真实数据/凭证 | 已附；详见 `SOURCES.md` §1、§2、§5 |
| 5. 指定场景与题型、不与其他单重复 | `brief.md`（餐饮点餐 · Visual Coding · 专家）；全部内容新作 | 与同型公开题包 #10718/#9836 做文件级 SHA-256 比较；`identify.py` 题面/输入指纹 | **0** 个逐字节相同文件（`evidence/cross-check.txt`）；比较范围见该文件，不宣称语义全平台唯一 |

## 二、三轮需求 → 实现 / 测试 / rubric

### 第 1 轮（扫码点餐首版）

| 需求 | 实现位置 | 检查 | rubric |
| --- | --- | --- | --- |
| 手机扫码、桌台识别、默认 A01、非法桌台阻断 | `reference/js/app.js` URL 参数处理、`reference/index.html` 头部 | `test_invalid_table_shows_blocking_error`、`test_catalog...`（table-label） | F1、F8 |
| 读数据渲染 48 品、6 分类、搜索、空态 | `app.js` `renderMenu`/`itemMatchesQuery`；`input/menu.json` | `test_catalog_search_availability_and_offline_requests` | F1、Q10 |
| 规格必选/可选、加价、数量与单价即时更新 | `reference/js/pricing.js` `normalizeModifiers`/`unitPrice`；`app.js` 的 `dishDialog` | `test_member_modifier_unit_price_merge_and_line_quantity`；`engine.test.js` M1–M5 | F2、Q10 |
| 购物车合并、加减、移除、行小计 | `app.js` `renderCart`/`changeLineQty`/`addFromDialog` | `test_member_modifier...`（合并/改量） | F3、F7 |
| 会员价开关、满减、券、堂食服务费/外带打包费、展示 | `pricing.js` `priceCart`、`COUPON` 资格；`app.js` `renderCart` | `test_checkout_vector...`、`test_takeaway...`、`test_coupon_eligibility...`；oracle V01–V20 | F4、F6、F7、Q1–Q5 |
| 设计令牌、图标、两张手机参考图 | `input/design-tokens.json`、`input/design/icons/`、`reference/css/style.css` | `test_contrast_and_touch_targets`；`evidence/screenshots/01-menu-390.png`、`02-cart-390.png` | V1、V2、V4、V6 |

### 第 2 轮（口径修正）

| 需求 | 实现位置 | 检查 | rubric |
| --- | --- | --- | --- |
| 午市 11–14、晚市 17–21；`all/lunch/dinner`；`clock` 参数 | `availability.js` `currentWindow`/`availability`；`app.js` 启动参数 | `test_catalog...`（12:30/15:00/18:30）；oracle 4 个可售性场景 ×48 项 | F5 |
| 初始售罄、库存 0、下单扣减、超库存/单份上限 | `app.js` `addFromDialog`/`submitOrder`；`store.js`；`availability.js` | `test_catalog...`、`test_double_click...`、`test_kds_soldout...` | F5、F8、Q7 |
| 会员价 → 满减（最高档）→ 券 → 服务费/打包费；半入到分；券不超券前金额 | `pricing.js` `priceCart`/`halfUpPercent`/`fullReductionFor`/`coupon...` | oracle V01–V20 + 合成 X1–X4；`test_checkout...`；`test_coupon...` | Q1–Q5、F4、F6 |
| 券资格：门槛、会员限定、午市限定、封顶；不可用禁用并说明原因 | `pricing.js` `couponStatus`；`app.js` `couponOptionHtml`/`couponReasonText` | `test_coupon_eligibility...`；oracle/engine V05/V06/V07/V08/V12/V16/V18 | F6、Q3、Q4 |
| 已选券因改车/取消会员失效时自动取消并提示 | `app.js` `pruneCoupon`/`transact`；`store.js` | `test_coupon_eligibility...`（取消会员后 `couponId=null`） | F6 |
| 刷新保存购物车/会员/模式/券/订单/库存；`shdc:v1:state` | `store.js` 版本化状态、`sanitize`、`writeState` | `test_reload_persistence_and_reset`；`test_storage_unavailable_degrades` | F10、F4 |
| 损坏/语义非法存储状态：损坏 JSON、规格缺失或未知、订单结构损坏（含 `modifiers` 数组内 null/无 label 元素）时不崩溃 | `store.js` `sanitize`/`validOrder`/`normalizedModifierIds`；加载时降级 | `test_reload_persistence_and_reset`（`{broken`、缺规格 cart、坏订单、嵌套非法 modifier） | F10 |
| 需求中“共用规则/数据，别写死” | `pricing.js`/`availability.js` 接受 menu/promotions 参数；`data.js` 由 `generate.py` 生成 | oracle 独立输入；`test_runtime_reprice_is_not_hardcoded` | Q10、F1 |

### 第 3 轮（后厨与最终交付）

| 需求 | 实现位置 | 检查 | rubric |
| --- | --- | --- | --- |
| KDS 页面显示所有订单；实时到达；深色布局、5 个统计、右侧沽清 | `reference/kds.html`、`reference/js/kds.js`、`reference/css/style.css` | `test_kds_cross_tab...`；`evidence/screenshots/05-kds-1440.png` | V3、V5、F11、F12 |
| 冷菜/饮品自动待制作；热菜/主食先待起菜；整单起菜；开始制作；出餐 | `kds.js` `ticketHtml` 与事件委托；`app.js` 提交时初始化 `status` | `test_kds_cross_tab...`；oracle 订单状态规则 | F12、Q9 |
| 退菜仅待起菜/待制作；回补库存；按单价退款；不回算优惠；合计不变 | `kds.js` 退菜分支；`app.js` 初始 `status` | `test_kds_cross_tab...`（D01 58→60；退款文案）；`test_kds_overtime...` | F13、Q7 |
| 超时 15 分钟、`data-overtime`、超时计数与完成清零 | `kds.js` `isOvertime`/`ticketHtml`/统计；`app.js`/`kds.js` 省略 `clock` 时 30 秒刷新；`menu.restaurant.overtimeMinutes` | `test_kds_overtime...`（固定 clock + Playwright clock 的实机时钟） | F12、Q9 |
| 沽清 48 项、停售/恢复、前台卡片与购物车失效/恢复、已下订单不受影响 | `kds.js` `renderSoldout`/事件；`app.js` `availability`/`cartLineProblem` | `test_kds_soldout...` | F14、F5、V4 |
| 点餐页与 KDS 跨标签同步：提交/KDS 操作/停售/重置 | `store.js` `BroadcastChannel` + `storage` 事件 | `test_kds_cross_tab...`、`test_kds_soldout...`、`test_reload...` | F10、F11 |
| 双击/重复提交只生成一单，序列号与库存只加/扣一次 | `app.js` `submitOrder` 的同步锁、`cartRequestId` 校验；`store.js` | `test_double_click...` | F9、Q8 |
| 存储禁用时内存运行、提示、刷新回到初始 | `store.js` 的 `storageOk`/降级；`app.js` 顶部 banner | `test_storage_unavailable_degrades` | F10 |
| 分账 2–6 人、等额、余分前几位、合计等于订单合计 | `app.js` `fillSplitDialog`/`openSplit`；`pricing.js` `splitBill` | `test_split_bill_rounding`；oracle S1–S5 | F15、Q6 |
| 只用键盘、对话框可访问名称/焦点陷阱/Esc 回焦、aria-live | `app.js` 原生 `<dialog>`、`showModal`、显式聚焦关闭按钮；`aria-live` 区域 | `test_keyboard_only_checkout_and_escape_focus` | F16、V6 |
| 令牌、对比度、触控 44px、320–1440 无横向滚动、KDS 1024/1440 | `style.css`；`design-tokens.json` | `test_contrast_and_touch_targets`、`test_responsive_no_horizontal_overflow` | V1–V6、F16 |
| 重置演示数据、来源/许可、去重、最终证据 | `app.js` reset；`SOURCES.md`/`LICENSE*`；`identify.py`/`cross_check.py`；`scripts/file_manifest.py` | `test_reload_persistence_and_reset`；`evidence/identify.txt`、`evidence/cross-check.txt`、`MANIFEST.sha256` | F10、S1–S3 |

## 三、验证版本与命令

- 工作版本：交付仓库 `main` 分支的最终提交（提交号在平台交付说明中给出）。本仓库内测试记录由 `scripts/clean_run.py` 在**隔离的临时副本**上重跑生成；运行环境和工具版本见 `evidence/env.txt`。
- 核心命令：`python tests/oracle.py --check`、`node tests/engine.test.js`、`python -m pytest tests/e2e -q`、`python scripts/clean_run.py`、`python identify.py --write-sums`、`python tests/cross_check.py <pack dirs>`。
- 本次结果：oracle 通过；引擎 **562** 条断言通过；E2E **17 passed**；净环境 **CLEAN RUN PASS**；文件级去重 **0** 个相同文件（针对公开 #10718/#9836）。详情见 `evidence/INDEX.md`。

## 四、未覆盖 / 已知限制

- 未做真实支付、打印、后端、账号、跨设备网络同步、跨日营业、原生 App/小程序。
- 退菜按本题口径「按提交单价退款、不重算整单优惠」，不是真实 POS 的通用做法；没有支付退款流水。
- 只验证近期 Chromium；Safari/Firefox 没做像素级验证。
- 来源为 AI 原创合成，**不是**真实委托脱敏，**也不是**具名从业者作品；该来源路径没有买方确认。若买方要求真人制作/审阅/署名，需另行补足。
- 所有比较仅覆盖交付物本身；`cross_check` 的 0 相同只针对列出的两个公开题包与比较时的文件内容，不构成全平台语义无重复保证。
