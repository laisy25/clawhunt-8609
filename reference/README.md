# 参考成品 · 巷口小馆晚高峰

零构建、零外网、无运行时依赖的原生 HTML/CSS/JavaScript 实现，对应 `brief.md` 的全部点餐与 KDS 行为。

## 启动

在**仓库根**执行：

```sh
python -m http.server 8609 --bind 127.0.0.1
```

打开：

- 点餐页：<http://127.0.0.1:8609/reference/index.html?table=A03&clock=12:30>
- 后厨 KDS：<http://127.0.0.1:8609/reference/kds.html?clock=12:30>

`table` 可省略（默认 A01）；`clock` 可省略（按本机时间，每 30 秒按本机分钟刷新；显式传入合法 `clock` 时保持固定，供测试与演示复现）。两个页面在同一浏览器同一源下共享 `localStorage` 键 `shdc:v1:state`，并通过 BroadcastChannel 与 `storage` 事件同步。

也可以直接用近期 Chromium 打开 `index.html` / `kds.html`；建议使用上面的静态服务器，以便完整验证跨标签同步与本地存储。

## 目录

```
reference/
├── index.html            点餐页
├── kds.html              后厨出餐台
├── css/style.css         设计令牌、响应式、动效降级
├── js/data.js            由 input/generate.py 生成的数据 bundle（勿手改）
├── js/pricing.js         纯函数：规格/会员价/满减/券/服务费/打包费/分账（整数分）
├── js/availability.js    供应时段与售罄/库存可售性
├── js/store.js           localStorage + BroadcastChannel 状态与降级
├── js/app.js             点餐页渲染、对话框、键盘、提交
├── js/kds.js             KDS 渲染、状态机、退菜、沽清、超时
├── assets/logo.svg       自绘标记
├── assets/icons/*.svg    16 个自绘菜品图标（由生成器同步）
└── README.md             本文件
```

## 纯函数与测试

`js/pricing.js` 与 `js/availability.js` 同时支持浏览器全局与 Node `require`：

```js
const P = require("./js/pricing.js");
const A = require("./js/availability.js");
```

- `P.priceCart({lines, member, mode, couponId, windowNow, menu, promotions})` 返回逐项金额；全部整数分。
- `P.splitBill(total, n)`：前 `total % n` 人各多 1 分。
- `P.normalizeModifiers / unitPrice / modifierKey / halfUpPercent / formatYuan`。
- `A.availability(item, state, minutes, menu)`：返回 `sold_out | off_window | out_of_stock | available`。

仓库根的测试直接调用这些函数与参考成品：

```sh
python tests/oracle.py --check      # 独立 Python 复算 20+4 组向量、4 个可售性场景
node tests/engine.test.js           # JS 引擎与 oracle 逐分比较（562 条断言）
python -m pytest tests/e2e -q       # Playwright，17 个端到端用例
```

E2E 需要可选安装的 pytest 9.2.0、Playwright 1.62.0 和其 Chromium；这些不是运行参考成品的依赖。

## 口径要点

- 供应时段午餐 `[11:00,14:00)`、晚餐 `[17:00,21:00)`；其他时间只允许 `windows: ["all"]` 的菜品。
- 可售性优先级：`soldOut`（今日售罄）→ 非供应时段 → 库存 ≤ 0（已售完）。
- 计价顺序：商品小计（会员价 + 规格加价）→ 满减（最高命中档）→ 1 张券（先门槛、会员、时段资格）→ 券后 → 堂食 10% 服务费 / 外带每份打包费 → 合计。
- 百分比券与服务费四舍五入到分（半入）：`floor((x * p + 50) / 100)`；券折扣不超过券前金额。
- 若已选券因购物车、会员或模式变化而失效，自动取消并提示。
- 冷菜/饮品下单即「待制作」；热菜/主食/烤物/汤羹先「待起菜」，整单「起菜」后才能开始制作。
- 退菜只在待起菜/待制作时可用；清库存回补 `qty`；退款按 `unitCents × qty`，**不重算**满减/券/服务费，订单合计不变。
- 超时：仍有未完成行，且 `max(0, kdsClock - placedAt) > 15`。
- 外带订单号 `OUT-0001`，堂食 `A03-0001`；`seq` 每次成功提交递增。
- 分账 2–6 人，等于订单合计；不持久化。
- 本地存储不可用时进入内存模式并显示 `storage-banner`；刷新回到初始状态。
- 「重置演示数据」清空 Orders、cart、stock、soldOut、seq、会员、模式、券并广播给其他标签页。

完整的字段、状态机、`data-testid` 契约和可访问性要求在 `../brief.md` 和 `../rubric.md`。

## 已知边界

- 一个浏览器上下文代表一台「桌边设备」；不提供账号登录、真实支付、打印、后端、跨设备网络同步。
- 文件、菜名、库存、促销与桌台均为虚构数据；不接入任何真实门店系统。
- 分账只是展示；没有支付、退款、发票等真实资金流。
- 退菜后不重算整单优惠（这是本题的明确口径，不是遗漏）。
- 跨日经营（例如 23:30 下单次日 00:10 看 KDS）不在范围；KDS 时钟早于下单时间按已等 0 分计。
- 浏览器兼容以近期 Chromium 为准；未承诺 Safari/Firefox 的像素级一致。

## 来源与许可

参考实现、数据和图标均为原创合成（AI 制作），授权与来源见 `../SOURCES.md`、`../LICENSE`、`../LICENSE-DOCS.md`。
