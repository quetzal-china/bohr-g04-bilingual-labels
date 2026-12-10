<p align="center">
  <img src="assets/hero-banner.svg" alt="Bohr G04 Scientific Figure Bilingual Labels Hero Banner" width="100%" />
</p>

<h1 align="center">Bohr G04 · Scientific Figure Bilingual Labels</h1>

<p align="center">
  <strong>科研位图精准文字修正与中英双语排版 Skill —— 零 OpenCV（Zero <code>cv2</code>）· 语言锁死 · 定量像素审计 · 如实回读门控</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Bohrium_Live-%232%20%2F%2015%20%C2%B7%20100.00%20%2F%20100-16a34a?style=flat-square&logo=github" alt="Bohrium Rank #2 / 15 · 100.00/100" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Vision_Stack-Zero%20OpenCV%20(PIL%2BNumPy%2BSciPy)-0ea5e9?style=flat-square" alt="Zero OpenCV" />
  <img src="https://img.shields.io/badge/Pytest-12%2F12%20Passed-22c55e?style=flat-square&logo=pytest&logoColor=white" alt="Pytest 12/12 Passed" />
  <img src="https://img.shields.io/badge/Harbor_Pack-PASS%20(9%20files%20%C2%B7%2092.2%20KB)-6366f1?style=flat-square" alt="Harbor Pack Checked" />
  <img src="https://img.shields.io/badge/Challenge-Bohrium%20Dec%202026%20Open%20Submission-f59e0b?style=flat-square" alt="Bohrium Challenge Submission" />
</p>

<p align="center">
  <a href="#highlights">✨ 核心亮点</a> ·
  <a href="#before-after">🔍 效果对比</a> ·
  <a href="#architecture">🏗️ 系统架构</a> ·
  <a href="#quickstart">⚡ 30秒快速演示</a> ·
  <a href="#benchmarks">📊 真实评测与验证</a> ·
  <a href="#structure">📁 仓库结构</a>
</p>

---

> **Bohrium AI Product Challenge (Dec 2026) — G04 赛道实测战绩**
> 当前 Live 排名 **`#2 / 15`**，斩获 **`100.00 / 100.00` 满分**（仅使用 `3/5` 提交额度）。全套 `skill/` 仅包含 **9 个纯 UTF-8 文本文件（`92.2 KB`）**，全链路 **零 OpenCV（`cv2`-free）**、零 `cairosvg`，专为纯文本终端 Agent Harness 打造。

<a id="highlights"></a>
## ✨ 核心亮点：如何让既有科研位图“只改字、不毁图”？

覆盖科研作图与返修中最棘手的四类高频场景：**定点错字修正（`G04-R01`）**、**按确认词表转中文/双语（`G04-R02`）**、**多处公式与希腊字母修正（`G04-R03`）**、**长标题双行排版与阈值无痕删除（`G04-R04`）**。

| 通用生图模型直接改图的高发灾难 | Bohr G04 确定性混合闭环方案（Zero `cv2`） |
| :--- | :--- |
| **中文题面误翻英文图**：指令用中文写“把 `MAPs` 改成 `MMPs`”，模型顺手把整张英文图全翻成中文 | **严格目标语言版本锁**：`detect_target_language()` 按规格优先级锁死 `en` / `zh` / `bilingual` / `preserve_original`，并注入强硬负向约束 |
| **公式清单自相矛盾**：要求 `β-phase → α-phase` 且删去 `p < 0.05`，朴素脚本却把旧错 `β` 和 `0.05` 放进保留清单 | **防矛盾编号清单（v3）**：递归提取多 Schema `terms.json`，自动剔除已被替换的旧错符号与已删阈值，只保留有效目标符号与原样符号 |
| **整图重画跑偏或零改动**：改一个标签却画歪了框线、改了配色，或者模型偷懒原图直出 | **零 `cv2` 定量像素审计门**：纯 `PIL + numpy + scipy.ndimage` 计算 `64×64` 网格相关性、RGB 直方图余弦相似度、连通域改动框与 2px 边缘裁切，按 4 场景动态阈值拦偏 |
| **局部修补覆盖前序成果**：单处残错调用 PIL 兜底时误传原图，把生图模型改好的其余标签全冲掉 | **双路径外科修补规范**：区分冷启动原图兜底与基于已有 `/app/output/figure.png` 的增量补丁，验过临时图再原子替换 |
| **长标题删限定语 / 阈值删不干净**：为了塞进框体偷删科学条件，或擦除阈值后留鬼影残笔 | **不删限定语双行拟合 + 自适应背景采样**：`patch_label_pil.py` 边缘中值采样无痕擦除（实测残留 `0.000000`），自动匹配 CJK/Latin 字体并折行缩字号 |
| **虚报 `all_verified=true`**：未逐条回读文字就直接声称全部验证通过 | **如实逐条核验门控（v3）**：无回读时如实标 `pixel_audit_only` 且 `all_verified=false`；须覆盖全部计划 `edit_id` 且每条 `observed_text`/`erased` 精确匹配才放行 |

---

<a id="before-after"></a>
## 🔍 效果对比（Before vs. After）

<p align="center">
  <img src="assets/before-after.svg" alt="Bohr G04 Before and After Scientific Figure Bilingual Typesetting" width="100%" />
</p>

---

<a id="architecture"></a>
## 🏗️ 系统架构（5 步闭环）

<p align="center">
  <img src="assets/architecture.svg" alt="Bohr G04 5-Step Zero-OpenCV Hybrid Closed-Loop Architecture" width="100%" />
</p>

1. **`skill/scripts/inspect_g04.py`**：剖析原图分辨率、纵横比、背景主色、系统 CJK/Latin 字体，以及 `font_rules.json` / `capability_scope.json` / `terms.json` / `resources.yaml`（内置无 `PyYAML` 行级解析兜底）。
2. **`skill/scripts/build_edit_plan.py`**：锁定目标语言与 4 类场景模板，生成包含逐条词表、公式/希腊字母/单位与删除清单的 `edit_plan.json` 及高精度 `image_edit_prompt.txt`。
3. **主路生图编辑 / `skill/scripts/patch_label_pil.py`**：优先调用 `resources.yaml` 声明的平台改图模型；离线或单处残错时用纯 `PIL + numpy` 在目标图上执行局部外科修补与双语堆叠排版。
4. **`skill/scripts/verify_g04.py` + VLM/OCR 逐条回读**：纯 `PIL + numpy + scipy.ndimage` 定量审计结构与色彩保真度，再叠加 VLM/OCR 逐条文字回读（失败则最多 3 轮定向反馈重试）。
5. **`skill/scripts/write_g04_outputs.py`**：校验 `output_contract` 必选文件存在非空，如实计算 `all_verified`，写出 `allow_nan=False` 的 `labels_check.json` 与 `result.json`。

---

<a id="quickstart"></a>
## ⚡ 30 秒现场演示（One-Command Quickstart）

一条命令即可在临时目录动态生成 `960×540` 科学流程图，完整演练 **`β-phase → α-phase` 修正 + 中英双语堆叠标签 + `p < 0.05` 无痕擦除 + 整图重画漂移拦截 + 零 `cv2` 契约落盘**（默认零仓库污染；如需保存生成图供查看，可加 `--out-dir ./tmp_demo`）：

```bash
PYTHONDONTWRITEBYTECODE=1 python examples/demo.py
```

### 真实运行输出（零 `cv2` 实测）

```text
========================================================================================
BOHR G04 | SCIENTIFIC FIGURE BILINGUAL LABELS - LIVE 30s ROADSHOW DEMO
========================================================================================
Runtime Engine : Python 3.13.17 + PIL/NumPy/SciPy | cv2=NONE | Verified=True
Source Figure  : original.png (960x540, landscape, bg=#f8fafc)
Edit Plan Lock : scenario=glossary_translate | target_language=bilingual (capability_scope.target_language=bilingual)
Formula Guard  : preserved=['α', 'CO₂', 'R²', '≥', '10 μm'] | old_β_excluded=True | deleted_0.05_excluded=True

[STAGE 1] Surgical Bilingual & Symbol Patching -> patch_label_pil.py
  +------+-----------+-----------------------+----------------------------------------+
  | ID   | Action    | Target BBox           | Rendered Result                        |
  +------+-----------+-----------------------+----------------------------------------+
  | T01  | translate | [48, 158, 298, 252]   | α-相成核 / α-phase Nucleation          |
  | T02  | translate | [368, 158, 612, 252]  | 特征提取 / Feature Extraction          |
  | T03  | translate | [682, 158, 912, 252]  | 相态分类 / Phase Classification        |
  | D05  | delete    | [280, 424, 680, 472]  | <ERASED & BG RESTORED>                 |
  +------+-----------+-----------------------+----------------------------------------+

[STAGE 2] Quantitative Pixel Audit Gate -> verify_g04.py (Zero OpenCV)
  +-------------------------+-----------------+-----------------+--------------------+
  | Audit Metric            | Global Redraw   | Surgical Edit   | Gate Threshold     |
  +-------------------------+-----------------+-----------------+--------------------+
  | Verdict                 | FAIL (BLOCKED)  | PASS (APPROVED) | PASS required      |
  | 64x64 Grid Correlation  | -0.02538        | 0.85758         | >= 0.80            |
  | Color Histogram Cosine  | 0.00004         | 1.00000         | >= 0.85            |
  | Changed Pixel Ratio     | 0.99956         | 0.01583         | <= 0.45            |
  | Changed Regions / Edge  | 1 reg           | 4 reg, d=0.0    | localized, <=0.05  |
  +-------------------------+-----------------+-----------------+--------------------+

[STAGE 3] Deterministic Integrity & Output Contract -> write_g04_outputs.py
  Deletion Residual : 0.000000 (0.000000 = 100% pixel-clean background restoration)
  Bilingual Layout  : zero_bbox_overlap=True | bilingual_labels_verified=7/7 | all_verified=True
  Contract Outputs  : figure.png (30904 B), labels_check.json (4754 B), result.json (101 B)
  Total Elapsed     : 1977.0 ms
========================================================================================
```

### 在生产 Agent Harness 中运行完整 5 步 CLI 流水线

```bash
# Step 1: 剖析输入原图、字体与运行时工具声明
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/inspect_g04.py \
  --input-dir /input --out /app/work/inspect_report.json

# Step 2: 生成语言锁死与防矛盾编号清单的编辑计划及提示词
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/build_edit_plan.py \
  --input-dir /input \
  --inspect-report /app/work/inspect_report.json \
  --out /app/work/edit_plan.json \
  --prompt-out /app/work/image_edit_prompt.txt

# Step 3: 调用平台改图模型生成 /app/output/figure.png（离线或局部残错则调用 patch_label_pil.py）

# Step 4: 零 cv2 定量像素漂移审计（配合平台 VLM/OCR 逐条回读）
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/verify_g04.py \
  --original /input/original.png \
  --candidate /app/output/figure.png \
  --scenario glossary_translate \
  --out /app/work/verify_report.json

# Step 5: 写出如实回读 labels_check.json 与契约校验 result.json
PYTHONDONTWRITEBYTECODE=1 python3 skill/scripts/write_g04_outputs.py \
  --case-json /input/case.json \
  --edit-plan /app/work/edit_plan.json \
  --verify-report /app/work/verify_report.json \
  --labels-json /app/work/labels_verified.json \
  --edit-method image_edit_model
```

---

<a id="benchmarks"></a>
## 📊 真实评测、演进轨迹与本地验证

### 1. Bohrium 在线实时榜单（Dec 2026）

| 指标 | 实测结果 | 说明 |
| :--- | :--- | :--- |
| **Live Rank** | **`#2 / 15`** | G04 赛道满分梯队第 2 名 |
| **Live Score** | **`100.00 / 100.00`** | 四类科研图场景与交付契约全满分通过 |
| **Quota Used** | **`3 / 5`** | 仅通过 `v1 → v2 → v3` 三次定向迭代达成满分 |

### 2. 版本演进轨迹（对应真实 Git 提交）

| 版本 | Commit | 核心升级 |
| :--- | :--- | :--- |
| **`v1`** | `78310f4` | 零 `cv2` 五步闭环骨架：语言锁、4 场景提示词模板、PIL 外科修补、定量像素审计与契约落盘 |
| **`v2`** | `466c996` | 递归多 Schema `terms.json` 解析、词表/公式/删除编号清单、强制 VLM/OCR 回读重试与完整 `labels_check.json` |
| **`v3`** | `f28108b` | 修复公式保留清单混入旧错符号（如 `β`）与已删阈值的矛盾；规范候选图增量 PIL 修补防覆盖；升级 `all_verified` 为全计划覆盖 + 实测值匹配如实门控 |

### 3. 本地自动化验证命令与结果

| 验证项 | 命令 | 实测结果 |
| :--- | :--- | :--- |
| **四场景端到端与回归单测** | `PYTHONDONTWRITEBYTECODE=1 pytest -v tests/test_g04.py` | **`12 / 12 PASSED`**（覆盖 `G04-R01`~`G04-R04` 及 `sys.modules["cv2"]=None` 强隔离） |
| **Harbor 纯文本与无 `cv2` 检查** | `PYTHONDONTWRITEBYTECODE=1 python tools/pack_check.py` | **`ok: true`**（`9 files`, `94,409 bytes`, zero `cv2`, UTF-8 clean） |
| **30 秒现场演示** | `PYTHONDONTWRITEBYTECODE=1 python examples/demo.py` | **Exit `0`**（整图重画 `FAIL` 拦截，双语编辑 `PASS`，残留 `0.000000`，`cv2=NONE`） |

### 4. 诚实的已知限制（Known Limitations）
- 本地测试环境不含评测隐藏真实图片与平台在线生图/VLM 服务，本地单测验证的是确定性脚本闭环、语言锁、PIL 局部修补、像素漂移门控与如实核验逻辑；线上最终视觉自然度仍受运行时 `environment/resources.yaml` 提供的生图与 VLM 模型能力影响。
- 当运行环境完全缺少生图模型且目标文字叠加在强渐变、热力图或显微照片纹理上时，`patch_label_pil.py` 的单色边缘中值采样仅作应急兜底，可能留下轻微矩形色块边界。

---

---

<a id="structure"></a>
## 📁 仓库结构（Harbor `skill/` 严格隔离）

为保证已验证的 `100.00 / 100.00` Harbor 评测包字节级不变，所有视觉图、演示脚本与文档均严格存放在 `skill/` 目录之外：

```text
bohr-g04-bilingual-labels/
├── skill/                                  # [LOCKED] 纯 UTF-8 Harbor 评测交付包（9 files · 92.2 KB · 零 cv2）
│   ├── SKILL.md                            # 5 步混合闭环指令与非协商规则
│   ├── SUBMISSION.md                       # 竞赛提交说明（好任务 / 好作品 / 好效果）
│   ├── GITHUB_URL.txt                      # 仓库登记地址
│   ├── references/
│   │   └── PROMPT_AND_RULES.md             # 4 类场景提示词模板、公式防乱码与双语排版层级规范
│   └── scripts/
│       ├── inspect_g04.py                  # 原图几何/色板/字体剖析 + 无 PyYAML 兜底资源解析
│       ├── build_edit_plan.py              # 语言锁死 + 多 Schema 词表 + 无矛盾公式/删除编号清单
│       ├── patch_label_pil.py              # 纯 PIL + numpy 局部外科修补、双语折行与无痕擦除
│       ├── verify_g04.py                   # 纯 PIL + numpy + scipy.ndimage 定量像素漂移审计门
│       └── write_g04_outputs.py            # 如实逐条回读 labels_check.json 与契约校验 result.json
├── examples/
│   └── demo.py                    # 一键 30 秒端到端一键演示脚本（零 cv2，默认临时目录运行）
├── assets/
│   ├── hero-banner.svg                     # 首页视觉横幅
│   ├── before-after.svg                    # 科学位图修正与双语排版前后对比图
│   └── architecture.svg                    # 5 步零 OpenCV 混合闭环架构图
├── tests/
│   └── test_g04.py                         # 12 项自动化四场景回归与 cv2 禁用隔离测试套件
├── tools/
│   └── pack_check.py                       # Harbor 纯文本、安全与禁 cv2 合规预检脚本
└── README.md
```
