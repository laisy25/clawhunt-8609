# 证据索引

本次记录生成于 **2026-12-29（Asia/Shanghai）**，在最终提交之前对工作树执行；最终 `main` 提交的 40 位提交号写在仓库外的平台交付说明里（仓库无法包含自身提交的哈希）。测试环境与工具版本见 [`env.txt`](env.txt)。

证据由维护者依次运行下列命令生成（这些命令都在仓库内，不依赖仓库外的文件），文本统一为 UTF-8 / LF：

```sh
python identify.py --write-sums
python tests/oracle.py --check
node tests/engine.test.js
python -m pytest tests/e2e -q --no-header --tb=short
python tests/cross_check.py <pack-10718> <pack-9836>
python scripts/clean_run.py
python scripts/file_manifest.py --check   # 根 MANIFEST.sha256；在最终提交树上复核
```

## 文本记录

| 文件 | 内容 | 本次结果 |
| --- | --- | --- |
| [`identify.txt`](identify.txt) | 题面组（brief / rubric / 三轮任务）与 `input/` 输入的逐文件 SHA-256、briefKey、inputKey、联合 key；`--write-sums` 同时写 `input/SHA256SUMS` | 25 个输入文件；三个组合 key 已输出 |
| [`oracle.txt`](oracle.txt) | 独立 Python 复算：20 组真实数据向量 + 4 组合成边界向量 + 4 个可售性场景 × 48 项 + 5 组 split + 5 组规格校验 | 全部通过（`vectors.json matches the independent oracle`） |
| [`engine.txt`](engine.txt) | 参考 JS 引擎（`reference/js/pricing.js`、`availability.js`）与 `tests/vectors.json` 逐分比较 | **PASS: 562 assertions** |
| [`e2e.txt`](e2e.txt) | pytest / Playwright 17 个端到端用例（点餐、结算、券、KDS、退菜、86、刷新持久化、存储禁用降级、损坏或语义非法状态恢复（含嵌套 modifier 元素）、分账、键盘、对比度、响应式、运行时改价、非法桌台；含固定 `clock` 与省略 `clock` 的实机时钟测试） | **17 passed** |
| [`cross-check.txt`](cross-check.txt) | 与两个公开同型题包的文件级 SHA-256 比较 | **0 个逐字节相同文件** |
| [`clean-run.txt`](clean-run.txt) | 将整个仓库复制到新的临时目录后：`generate.py` 确定性检查 → oracle → engine → E2E | `generate` 53 文件未变；**CLEAN RUN PASS** |
| [`env.txt`](env.txt) | OS、Python、Node、pytest、Playwright、Chromium 版本；运行时与测试依赖说明 | 已记录；不含个人路径或凭据 |

## 截图（`screenshots/`）

| 文件 | 维度 / 状态 | 用途 |
| --- | --- | --- |
| [`01-menu-390.png`](screenshots/01-menu-390.png) | 390×844，A03 桌、12:30、会员关、空车 | 点餐页版面对照（V1/V2/F1） |
| [`02-cart-390.png`](screenshots/02-cart-390.png) | 390×844，会员开、V03 三行、午市 9 折券 | 购物车/折扣明细（F6/F7、Q1） |
| [`03-order-card-390.png`](screenshots/03-order-card-390.png) | 390×844 全页截图中的订单卡区域 | 订单结构、行状态与合计（F8/F12） |
| [`04-split-390.png`](screenshots/04-split-390.png) | 390×844，分账 3 人 | 分账结果（F15/Q6） |
| [`05-kds-1440.png`](screenshots/05-kds-1440.png) | 1440×900，V03 订单；起菜后 S01 为制作中 | KDS 版面、统计与状态机（V3/V5/F11/F12） |
| [`06-invalid-cart-390.png`](screenshots/06-invalid-cart-390.png) | 390×844，KDS 停售 D05 后的失效购物车行 | 86 同步、失效状态与提交禁用（V4/F5/F14） |
| [`07-kds-overtime-1440.png`](screenshots/07-kds-overtime-1440.png) | 1440×900，12:30 下单、KDS 12:50，已等 20 分 | 超时徽标与计数（F12/Q9） |

三张输入设计稿（`input/design/01-menu-390x844.png`、`02-cart-390x844.png`、`03-kds-1440x900.png`）由 `tests/capture_evidence.py` 在同一份合成数据下生成；`reference/` 参考成品可与它们对照。重建命令：`python tests/capture_evidence.py`（需要可选安装的 Playwright + Chromium）。

## 去重对象

`cross_check.py` 比较的是两个从公开 GitHub 仓库克隆的同型题包（浅克隆，快照提交号如下，比较结果见 `cross-check.txt`）：

- `laisy25/clawhunt-10718-voice-dashboard` @ `a4fa682d4b2f3eaba9bc17cc0636932fc5f275e7` — 27 个文件
- `laisy25/clawhunt-9836-eaves-post` @ `9d7c03bfc971ed29a657ed35565ec7c7bc925b38` — 83 个文件

比较忽略 `.git`、`__pycache__`、`.pytest_cache` 与 `node_modules`。结果是 0 个逐字节相同的文件；这不等于跨所有可能题包的语义无重复证明，且这两个仓库的平台验收状态未在此核实。

## 版本、清单与复跑约定

- 根 [`MANIFEST.sha256`](../MANIFEST.sha256) 覆盖除自身外的全部交付文件（含 `reference/`、`tests/`、`evidence/`）；`python scripts/file_manifest.py --check` 可核验。`input/SHA256SUMS` 是输入子集。
- 记录针对的是本次最终提交前的工作树；参考实现、数据、测试与生成脚本在记录后不再改变（除文档/证据文本外）。最终提交号见平台交付说明。
- 复跑步骤：见仓库根 `README.md` 的「快速验收」与 `rubric.md` 的「复跑与人工复核」。
- 任何对 `input/`、`rubric.md`、`brief.md` 或 `task/` 的修改，都应重跑 `python identify.py --write-sums`、`python tests/oracle.py --check`、`node tests/engine.test.js`、`python -m pytest tests/e2e -q`、`tests/cross_check.py` 与 `scripts/clean_run.py`，并更新本索引。
