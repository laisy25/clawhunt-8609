# 巷口小馆 · 晚高峰

**Visual Coding · 网站开发 · 餐饮点餐 · 专家**

**ClawHunt #8609 · 题目包（四部分）· 参考成品可离线运行**

一句话：**用一份原创菜单、促销与桌台数据，交付一台「同桌点餐 + 确定性结算 + 后厨 KDS 联动」的网页；难点是优惠优先级与取整、不可售重校验、防重复提交、跨标签同步和键盘可达，而不是页面数量。**

> 这是一个**题目包**（给评测/训练用的一道完整题），不是面向真实餐厅的生产系统。全部内容为原创合成与 AI 制作；**不是真实委托脱敏，也没有真人设计师/工程师署名**。来源披露见 [SOURCES.md](SOURCES.md)。
>
> 说明：`input/design/` 的三张参考图由参考成品在同一份数据下实拍生成，**不是独立第三方或具名设计师的设计稿**；图标与设计令牌为自绘/原创，详见 [`input/README.md`](input/README.md)。

---

## 包里有什么（客户验收的“四部分”）

| 部分 | 在哪里 | 说明 |
| --- | --- | --- |
| **1. 原始需求** | [`brief.md`](brief.md)、[`task/round-1.md`](task/round-1.md)、[`task/round-2.md`](task/round-2.md)、[`task/round-3.md`](task/round-3.md) | 三轮虚构委托（首版点餐 → 价格/时段/券口径 → KDS/退菜/同步/分账/可访问）与最终合并口径；不是简单堆需求 |
| **2. 输入素材** | [`input/`](input/) | 48 品菜单、6 类、3 个规格组、5 张券、3 档满减、12 桌、令牌、3 张参考图、16 个自绘 SVG 图标、生成器与数据字典 |
| **3. 参考成品** | [`reference/`](reference/) | 零构建、零外网、无运行时依赖的原生 HTML/CSS/JS：`index.html`（点餐/结算/分账）+ `kds.html`（后厨出餐台）；构建/运行说明在 [`reference/README.md`](reference/README.md) |
| **4. 验收 rubric 与证据** | [`rubric.md`](rubric.md)、[`tests/`](tests/)、[`evidence/`](evidence/)、[`TRACEABILITY.md`](TRACEABILITY.md) | 35 项「是/否」判据（V6/F16/Q10/S3）；独立 Python oracle、Node 引擎断言、Playwright E2E、实跑输出与截图；来源/许可在 [`SOURCES.md`](SOURCES.md)、`LICENSE*` |

附加：`identify.py`（题面与输入指纹）、`tests/cross_check.py`（与同型公开题包的文件级去重）、`scripts/clean_run.py`（临时目录一键复跑）。

## 30 秒启动参考成品

在**仓库根**：

```sh
python3 -m http.server 8609 --bind 127.0.0.1
```

- 点餐页：<http://127.0.0.1:8609/reference/index.html?table=A03&clock=12:30>
- 后厨 KDS：<http://127.0.0.1:8609/reference/kds.html?clock=12:30>

参考成品只依赖浏览器和静态文件服务，无 npm、无构建、无外网请求、无第三方字体或图片。`table`、`clock` 省略时的行为见 `brief.md`。可选的自动检查需要 Node.js 20+，E2E 还需要 pytest / Playwright / Chromium（见下文）。

## 快速验收（可复跑）

```sh
# 1) 独立 Python 复算（不 import 参考实现）
python tests/oracle.py --check

# 2) 参考 JS 引擎 vs 独立向量，562 条断言
node tests/engine.test.js

# 3) 浏览器端到端（可选工具，不随包分发）
python -m pip install -r tests/requirements-e2e.txt
python -m playwright install chromium
python -m pytest tests/e2e -q

# 4) 指纹、全仓库哈希、去重、净环境复跑
python identify.py --write-sums
python scripts/file_manifest.py --check
python tests/cross_check.py <另一个解压题包目录>
python scripts/clean_run.py
```

固定向量与预期金额在 [`tests/vectors.json`](tests/vectors.json) 中；`tests/oracle.py` 计算并生成它，`tests/engine.test.js` 用它逐分核对参考实现。核心数字示例：

- 会员、12:30 午市、堂食、午市 9 折券：商品小计 14000 → 满减 1500 → 券 1250 → 券后 11250 → 服务费 1125 → **合计 12375 分**；同单外带 **11750 分**。
- 15000 分用 8.5 折券（封顶 30）：服务费 `1147.5` 分半入为 1148，**合计 12623 分**。
- 12375 分分账：3 人各 4125；4 人为 3094/3094/3094/3093；6 人为 2063/2063/2063/2062/2062/2062。
- 运行时把酸梅汤普通价改成 1300 分后，2 杯堂食应付 2860 分（证明不是硬编码）。

### 本次交付的实跑结果

| 检查 | 结果 | 证据 |
| --- | --- | --- |
| 独立 Python oracle | 20 组真实数据向量 + 4 组合成边界向量 + 4 个可售性场景 × 48 项 + 5 组 split + 5 组规格校验，全部一致 | [`evidence/oracle.txt`](evidence/oracle.txt) |
| Node 引擎断言 | **562 assertions PASS** | [`evidence/engine.txt`](evidence/engine.txt) |
| Playwright E2E | **17 passed**（键盘、对比度、触控、320–1440、跨标签、存储降级、双击防重、实时改价、损坏/非法状态恢复、省略 `clock` 的实时时钟等） | [`evidence/e2e.txt`](evidence/e2e.txt) |
| 净环境复跑 | 临时目录复制 → `generate.py` 确定性（53 文件未变）→ oracle → engine → E2E → **CLEAN RUN PASS** | [`evidence/clean-run.txt`](evidence/clean-run.txt) |
| 同型公开题包去重 | 与 #10718、#9836 两个公开题包比较：**0 个逐字节相同文件** | [`evidence/cross-check.txt`](evidence/cross-check.txt) |
| 截图 | 7 张证据截图与 3 张输入设计稿，390×844 / 1440×900 | [`evidence/screenshots/`](evidence/screenshots/) |
| 运行环境 | 版本与说明见 evidence/env.txt | [`evidence/env.txt`](evidence/env.txt) |

详细结果与每条命令的说明见 [`evidence/INDEX.md`](evidence/INDEX.md)。

## 目录结构

```
clawhunt-8609/
├── README.md                 本文件
├── brief.md                  最终题目口径（原始需求汇总）
├── rubric.md                 35 项二值验收表
├── TRACEABILITY.md           客户验收清单与三轮需求 → 代码/测试/rubric 追溯
├── SOURCES.md                来源、制作方式、授权范围（如实披露）
├── LICENSE (MIT)            代码/测试/工具
├── LICENSE-DOCS.md (CC0)    题面/数据/设计/文档/向量
├── MANIFEST.sha256           全仓库（除自身）SHA-256 清单；file_manifest.py 可核验
├── identify.py              题面与输入指纹；--write-sums 生成 input/SHA256SUMS
├── task/                    round-1..3.md 三轮演进
├── input/                   menu.json / promotions.json / tables.json /
│                            design-tokens.json / design/ PNG+icons /
│                            generate.py / README.md / SHA256SUMS
├── reference/               参考成品（index.html、kds.html、css、js、assets）
├── tests/                   oracle.py、vectors.json、engine.test.js、
│                            e2e/test_app.py、capture_evidence.py、cross_check.py
├── scripts/clean_run.py     复制到临时目录后一键复跑
├── scripts/file_manifest.py 生成/核对根 MANIFEST.sha256
├── evidence/                本次实跑的原始输出、截图、指纹、去重、环境
├── pytest.ini               E2E 的测试路径配置
└── .gitattributes / .gitignore
```

## 客户五条验收标准对照

| 客户验收原文 | 本包对应 | 证据 |
| --- | --- | --- |
| 1. 完整「餐饮点餐·Visual Coding·专家」题：原始需求、输入素材、参考成品、rubric 四部分齐全，放一个目录/仓库 | `brief.md` + `task/`；`input/`；`reference/`；`rubric.md`；同仓 | 目录表；`TRACEABILITY.md`；`identify.py`；`evidence/identify.txt` |
| 2. 参考成品能在干净环境启动运行，与原始需求逐条对应，可达交付水准 | 零构建/零外网/零运行时依赖；`python3 -m http.server` 即可；三轮需求逐条落在实现、测试与 rubric 上 | `tests/oracle.py`（20+4 向量）、`engine.test.js`（562）、`pytest`（17）、`scripts/clean_run.py`（PASS）；`TRACEABILITY.md` |
| 3. rubric 对视觉、功能、定量结果各有可判定（是/否）的达标条件 | 35 项：V1–V6、F1–F16、Q1–Q10、S1–S3，每项写有是/否判据、方法或证据 | `rubric.md`；可复跑检查覆盖 Q1–Q10 与 F1–F16 的主要行为；V1/V3 及少量展示细节按截图与步骤人工对照 |
| 4. 附素材来源与授权说明（覆盖训练并允许改写） | 来源表（按类别并说明全部文件为 AI 制作）、AI 制作与来源披露、MIT + CC0、训练/评测/改写/再分发范围 | `SOURCES.md`、`LICENSE`、`LICENSE-DOCS.md`；`input/SHA256SUMS`、`MANIFEST.sha256` |
| 5. 属指定场景与题型，不与其他单重复 | 餐饮点餐 · Visual Coding 网站开发 · 专家；三轮场景；题面/数据/视觉/代码全新；同型公开包文件级比较 0 相同 | `brief.md`；`evidence/cross-check.txt`（比较对象、计数、命令）；`identify.py` |

`rubric.md` 的已知边界与不与人工评审绑定的声明也在表尾列出；其中「来源」一条只作如实披露，不声称满足 “真实委托脱敏 / 从业者制作” 路径，也不声称已获买家确认。若买方要求真人从业者制作、审阅或署名，需要另行组织；本仓库没有这类署名或背书。

## 相关公开工作（不是本交付的一部分）

同一个公开展示账号下有两份更早的 **Visual Coding 题包**（结构相近、场景不同，与本题无关的网页游戏/数据看板）；本包把「题面 + 素材 + 离线参考 + 独立复算 + 证据 + 许可」的包装方式作为结构参照，**未复用其场景、数据、代码或图片**。它们的平台验收状态未在此核实，不作为已验收案例引用：

- `EAVES POST · 檐上邮差`（平台跳跃，中等）：<https://github.com/laisy25/clawhunt-9836-eaves-post>
- `舆情监测台`（数据看板，专家）：<https://github.com/laisy25/clawhunt-10718-voice-dashboard>

`tests/cross_check.py` 的文件级去重结果见 `evidence/cross-check.txt`。该结果只覆盖比较时的文件内容，不构成对所有可能题包的语义无重复保证。

## 边界与限制

- 不包含真实支付/退款、后厨打印、后端、账号、库存预测或跨设备网络同步；这是题目包/参考实现，不是生产系统。
- 退菜采用本题明确规定：「按提交单价退款、不回算满减/券/服务费」；不是通用餐饮系统的唯一合理做法。
- 浏览器矩阵以近期 Chromium 为验证目标；Safari/Firefox 未做像素级保证。
- 来源为 AI 原创合成，不是真实委托，也没有真人从业者署名或背书；这一来源路径未经买方确认（如不接受，应走其他来源路径）。
- 标准许可文本（MIT/CC0）本身不被重新许可；浏览器、pytest、Playwright 等工具不随包分发。

## 许可

- 代码、测试、工具脚本：**MIT**，见 [LICENSE](LICENSE)。
- 题面、数据、设计、文档、测试向量与证据文本：**CC0 1.0**，见 [LICENSE-DOCS.md](LICENSE-DOCS.md)。
- 覆盖 AI 模型训练、评测、改写加工与再分发；来源、排除项与制作方式见 [SOURCES.md](SOURCES.md)。
