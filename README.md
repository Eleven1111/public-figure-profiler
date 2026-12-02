# Public Figure Profiler (v3)

基于公开语料证据链深度剖析公众人物的**真实决策函数**（注意什么、相信什么、在压力下保什么/弃什么、受何种思想模型驱动），以**《纽约客》级非虚构人物特稿 + 可溯源《证据与决策底稿》**双轨交付，并用**可结算预测台账**持续校准认知。

---

## 核心特性（Feature Overview）

- **零 Token 纯脚本薄传感器（`scripts/collect_evidence.py`）**：按「现状与行动 / 一手长访谈 / 批评与思想源流」三条证据线并发采集，打通 `defuddle`、`yt-dlp` + `youtube-transcript-api 1.2+`、`xreach` 与 Tavily/DDG，内置 URL/Hash/Shingle 三级去重、同源转载归组与中英混合真实篇幅计量（`length_units`）。
- **精简推理内核（Core v3 + Deep 默认双挂 `depth` + 按需场景透镜）**：终结传统多量表填表通胀，Deep 人物剖析默认双挂 `core.md` + `depth.md`（另可选挂 `interests` / `operational-code`），确保三层心理侧写、跨受众敏感度与认识论边界、发言推理链、思想源流、言行对账、ACH 矩阵和条件预测卡完整落地。
- **硬校验门禁（`agent/analysis/verify.py`）**：全量扫描带引号直引与无引号 `[Snn]` 事实引用，支持多源拆分 `[S02, S07]` 与跨语种意译识别；`0 引证` 直接阻断为 `EMPTY_CITATIONS`；Deep 模式启用 `--require-psychology` 强校验三层心理侧写、跨受众敏感度与深层表征；导出失败引文黑名单并在特稿生成后执行二次校验。
- **双向人物档案库（`agent/dossier.py`）**：分析前自动预读历史 `claims.json` 与 `open` 状态预测，触发到期复盘与认知修正（Diff）；分析后统一 `high|medium|low` 置信度枚举并对相似情境自动归并去重。
- **宿主原生优先 + 无硬编码模型批处理**：在 Antigravity / Codex 中直接以 Skill 驱动（零额外 API 成本），同时保留支持 `codex` / `claude` / `openai` 兼容接口的可选批处理 CLI。

---

## 安装与使用（Installation & Usage）

### 1. 环境准备

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

在项目根目录创建 `.env`（已被 `.gitignore` 忽略，**切勿提交真实密钥**）：

```env
TAVILY_API_KEY=your_tavily_key_here
# 可选：若使用批处理 OpenAI 兼容后端
# PROFILER_API_KEY=your_key
# PROFILER_MODEL=your_model_name
```

可选本机增强工具：`defuddle`（网页转干净 Markdown）、`yt-dlp`（YouTube 检索）、`xreach`（X/Twitter 时间线）。

### 2. 主推荐用法（三步工作流 / Skill 模式）

```bash
# Step 1: 零 LLM Token 三线采集 + 自动预读历史档案
.venv/bin/python scripts/collect_evidence.py --person "Dario Amodei" --role "Anthropic CEO" --mode deep

# Step 2: 由当前宿主前沿模型基于 evidence_pack.json 与 references/frameworks/core.md
#         撰写《证据与决策底稿.md》（文末附 <=60 行 Ledger JSON）与《纽约客》特稿 .特稿.md

# Step 3: 硬校验门禁 + 特稿二次校验 + 双向档案落库
.venv/bin/python -m agent.analysis.verify \
  --report profiles/dario_amodei_20261202.md \
  --evidence-pack artifacts/dario_amodei_20261202/evidence_pack.json \
  --narrative profiles/dario_amodei_20261202.特稿.md \
  --style-check

.venv/bin/python -m agent.dossier update \
  --person "Dario Amodei" \
  --input profiles/dario_amodei_20261202.md
```

### 3. 可选无人值守批处理 CLI

```bash
PROFILER_MODEL=<your-model> .venv/bin/python -m agent.agent \
  --person "Dario Amodei" \
  --evidence-pack artifacts/dario_amodei_20261202/evidence_pack.json \
  --object-type business \
  --analysis-backend codex
```

### 4. 档案管理与预测校准

```bash
.venv/bin/python -m agent.dossier list --person "Dario Amodei"
.venv/bin/python -m agent.dossier resolve --person "Dario Amodei" --id P001 --outcome hit --note "已于 2026-10 公告兑现"
.venv/bin/python -m agent.dossier calibration --person "Dario Amodei"
```

---

## 输出结构与校验（Output Structure）

| 产物 | 说明 |
|---|---|
| `artifacts/<slug>_<ts>/evidence_pack.json` | 结构化证据包（含三线统计、历史待结算预测与 `S01..Snn` 索引） |
| `artifacts/<slug>_<ts>/health_check.md` | ≤20 行《三线语料覆盖体检单》与缺口告警 |
| `profiles/<slug>_<ts>.特稿.md` | **主阅读交付**：《纽约客》风格人物特稿（零分析黑话 + 文末「关于这篇文章」） |
| `profiles/<slug>_<ts>.md` | **查证底稿**：《证据与决策底稿》+ 文末 ≤60 行极简 Ledger JSON |
| `profiles/<slug>_<ts>.verification.md` | 硬校验报告（直引覆盖率、无引号 `[Snn]` 存在性、特稿二次校验） |
| `dossiers/<slug>/` | 跨时间复利档案（`claims.json`、`predictions.jsonl`、`diffs/`） |

---

## 目录树（Directory Tree）

```text
public-figure-profiler/
├── SKILL.md                        # 薄入口 Skill（<=50 行）
├── scripts/
│   └── collect_evidence.py         # 纯脚本三线薄传感器（0 LLM Token）
├── agent/
│   ├── agent.py                    # 可选批处理编排器
│   ├── dossier.py                  # 双向人物档案库与预测校准 CLI
│   ├── acquisition/tools/          # 确定性采集工具（youtube / search / podcast / quality / audio）
│   ├── analysis/
│   │   ├── prompt.py               # v3 Prompt 组装（无伪定量注入）
│   │   ├── narrative.py            # 特稿翻译 Prompt（注入失败引文黑名单）
│   │   ├── verify.py               # 硬校验门禁 + 特稿二次校验 CLI
│   │   └── runner.py               # 无硬编码模型后端（codex / claude / openai）
│   └── corpus/
│       ├── dedupe.py               # URL / Hash / Shingle 三级去重与同源转载标记
│       └── grader.py               # A/B/C/D 评级、立场分类与中英 length_units
├── references/
│   ├── frameworks/                 # Core v3 + depth（Deep 默认双挂）+ 2 场景透镜（interests / operational-code）
│   ├── archive/                    # 已归档 8 个传统量表（仅显式点名时按需加载）
│   ├── output-schema.md            # v3 底稿规范与 <=60 行极简 Ledger JSON
│   ├── narrative-template.md       # 《纽约客》人物特稿模板
│   └── validation-cases.md         # 认识论边界情境检验集
├── tests/                          # 140+ 单元测试（含 verify.py 变异测试）
├── LICENSE                         # MIT License
└── README.md
```

---

## 设计哲学（Design Philosophy）

1. **工程的归脚本，推理的归大模型**：采集、去重、篇幅计量与引文回查全部由确定性 Python 脚本以 0 LLM Token 完成；大模型只专注高密度一手语料的细读、竞争假设证伪与非虚构叙事。
2. **反伪定量、反填表通胀**：删掉噪声词频锚点与 8 重重叠量表，只保留 Core v3 底座、Deep 模式默认双挂的 `depth` 心理成因透镜与至多一个场景透镜。
3. **证据门禁绝不假绿**：0 引证即阻断，无引号行为事实断言同样校验来源存在性，未通过核验的引文硬性禁止进入特稿直引。
4. **跨时间复利**：人物认知不是一次性静态文本，每次重跑强制对账旧预测，沉淀可检验的判断校准曲线。

---

## 许可证（License）

本项目基于 [MIT License](LICENSE) 开源。
