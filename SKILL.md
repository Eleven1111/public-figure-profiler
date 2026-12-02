---
name: public-figure-profiler
description: "基于公开语料证据链深度剖析公众人物性格、压力取舍、思想源流与带证伪标准的未来行为预测（Deep 默认双产出：纽约客特稿 + 证据底稿）。"
---

# Public Figure Profiler（v3 薄传感器 + Core v3 + 推敲品控）

唯一源码真源：`/Users/na/na/Claudecode/public-figure-profiler`（下称 `$REPO`）。

## 启动范围与伦理边界
- 从用户请求提取人物、目的、模式（默认 `Deep`，要简短结论则 `Quick`）、时间窗（默认未来 6–12 个月）；仅同名歧义时询问。
- 只分析可核实公开记录与用户提供材料；不做临床诊断，不从外貌/身份推断心理，不编造童年经历，不把公司/权限约束直接归因个人性格。

## 主执行流（宿主原生模式，零额外 API 费）

1. **纯脚本采集（0 LLM Token）**：运行薄传感器拉取三线语料（行动/一手长访谈/批评与源流）并自动预读 `dossiers/<slug>/` 待结算预测：
   ```bash
   $REPO/.venv/bin/python $REPO/scripts/collect_evidence.py --person "<人物>" [--role "<职务>"] [--x-handle "<handle>"] [--mode deep|quick]
   ```
   读体检单 `health_check.md`；若关键轨道缺失（如 A 级长访谈 < 2 或批评源 = 0），用 `ego-browser` 或定向检索补抓 1 轮。

2. **加载精简分析内核**：必读 `$REPO/references/frameworks/core.md` 与 `$REPO/references/output-schema.md`。**Deep 模式人物剖析默认双挂 `core.md` + `depth.md`**，另按需加挂 **0–1 个场景透镜**（商业尽调 → `interests.md`；政治/战略 → `operational-code.md`）；仅 `Quick` 或纯单一商业/政策尽调可省略 `depth.md`。除非用户点名，**不加载** `references/archive/` 旧量表。

3. **撰写《证据与决策底稿.md》**：
   - 若 `evidence_pack.json` 含历史 `open_predictions`，必须先写「历史预测到期复盘与认知修正（Diff）」。
   - Deep 模式第 4 节必须完成 `core.md §A` 三层心理拆解（`特质倾向 → 行事风格 → 心理解释`）与跨受众敏感度对比，并保留 `depth.md` 深层张力/隐喻表征，严禁用公司政策时间线替代人物心理侧写。
   - 关键事实与原话标 `[Snn]`；英文原文转中文表述时去引号改意译 + `[Snn]`。
   - 文末附 ≤60 行极简 Ledger JSON（仅 `claims_summary`、`contradictions`、`prior_prediction_reviews`、`falsifiable_predictions`，置信度用 `high|medium|low`）。

4. **硬校验门禁（必跑）**：
   ```bash
   $REPO/.venv/bin/python -m agent.analysis.verify --report <底稿.md> --evidence-pack <evidence_pack.json> --require-psychology
   ```
   Deep 模式必带 `--require-psychology`（Quick 模式可省略）；`EMPTY_CITATIONS`、心理侧写缺项或 `unknown_source` / `unverified` 时先修正底稿或导出失败引文黑名单。

5. **Deep 模式默认同步交付《纽约客》人物特稿（`.特稿.md`）**：
   - 按 `$REPO/references/narrative-template.md` 将底稿翻译为面向普通读者的非虚构特稿（严禁黑名单直引与分析黑话，保留反例与文末「关于这篇文章」）。
   - 对特稿跑二次校验与非虚构自检：
     ```bash
     $REPO/.venv/bin/python -m agent.analysis.verify --report <底稿.md> --evidence-pack <evidence_pack.json> --narrative <特稿.md> --style-check
     ```
   - 重要人物定稿可选走 1 轮 `tuiqiao`（推敲）新鲜上下文审读。

6. **双向档案落库**：
   ```bash
   $REPO/.venv/bin/python -m agent.dossier update --person "<人物>" --input <底稿.md>
   ```

> 可选无人值守批处理：`$REPO/.venv/bin/python -m agent.agent --person "<人物>" --evidence-pack <evidence_pack.json> --analysis-backend codex|openai`（模型名通过环境变量 `PROFILER_MODEL` 指定，严禁硬编码）。
