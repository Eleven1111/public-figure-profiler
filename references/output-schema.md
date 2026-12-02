# 输出格式规范

> 所有引证必须带 `[Snn]` 来源编号，对应报告末尾的**参考文献**章节。
> 禁止模型自造 URL；source_id 必须来自当次分析的语料清单。

---

## Markdown 报告模板（Deep Mode）

```markdown
# [人物名] 认知与心理画像

> 分析模式：Deep | 分析日期：YYYY-MM-DD
> 用语说明：所有结论均基于公开表达，使用「呈现出……倾向」等措辞，不构成临床诊断。
> 启用框架：core, big5, loc, cit, lta, operational-code（示例）

---

## 分析元信息

| 项目 | 内容 |
|------|------|
| 分析目的 | [用户指定目的] |
| 语料来源 | A级: N篇 / B级: N篇 / C级: N篇 / D级: N篇 |
| 语料时间跨度 | YYYY – YYYY |
| 启用的分析框架 | core + big5 + loc + cit + ... |
| 整体置信度上限 | 高 / 中 / 低（受语料充分性影响） |

---

## 先验 vs 实际（偏差追踪）

| 分析前预设 | 验证结果 | 说明 |
|-----------|---------|------|
| [印象1] | ✓ 证实 / ✗ 推翻 / ~ 部分成立 | 「…」[S02] |
| [印象2] | ... | ... |

---

## 认知转折点时间轴

- [年份]：[事件] → [认知/表达的具体变化]，依据「…」[S04]
- [年份]：[事件] → [变化]，依据「…」[S07]

若无明显转折点，注明「在现有语料范围内，核心表达保持一致」。

---

## 言行三角验证

| 言语结论 | 言语证据 | 行为记录 | 判定 |
|---------|---------|---------|------|
| [结论] | 「…」[S02] | [可核实行为][S07] | 言行一致 / 言行背离 / 无行为数据 |

> 言行背离条目已转入矛盾日志。若语料无行为类证据，在此声明并在研究局限性中重申。

---

## 矛盾日志（ACH 竞争性假设矩阵）

> 矛盾点是最高诊断价值的信号，优先列出。每个矛盾点必须输出 ACH 矩阵。

### 矛盾 1：[主题]
- **场合 A**（[年份]，面向[受众]）：「[原文引证]」[S03]
- **场合 B**（[年份]，面向[受众]）：「[原文引证]」[S08]

**ACH 矩阵**（+ 一致 / − 不一致 / 0 无关）：

| 证据 | H1 情境策略 | H2 真实转变 | H3 自我矛盾 | H4 利益驱动 |
|------|------------|------------|------------|------------|
| 「…」[S03] | + | − | 0 | + |
| [行为记录][S07] | 0 | − | 0 | + |

- **判定：** [综合证据质量与判别力后的首选假设或未裁决]；次优假设：[…]；判别所需缺失证据：[…]
- **置信度：** 高/中/低

---

## 画像主体

> 下列各节按启用的框架依次展开。每节评估可预测性；有依据的预测集中输出，不足则注明原因。

### §1 人格与行事风格（core）

（按 core.md 的 Layer 1 输出）

### §2 认知结构（core）

（按 core.md 的 Layer 2 输出）

### §3 心理表征与叙事（core）

（按 core.md 的 Layer 3 输出）

### §4 受众敏感度（core）

（按 core.md 的受众敏感度维度输出）

### §5 Big Five 人格基线（big5）

（按 big5.md 模板）

### §6 控制点画像（loc）

（按 loc.md 模板）

### §7 关键事件分析（cit）

（按 cit.md 模板）

### §8 领导特质分析（lta，按激活框架）

（按 lta.md 模板）

### §9 代码操作分析（operational-code，按激活框架）

（按 operational-code.md 模板）

### §10 三动机分析（motives，按激活框架）

（按 motives.md 模板）

### §11 价值观层级（values-hierarchy，按激活框架）

（按 values-hierarchy.md 模板：宣称性 vs 显示性排序 + 取舍时刻）

### §12 利益结构图谱（interests，按激活框架）

（按 interests.md 模板：相关方图谱 + 资产脆弱度 + 激励拐点）

### §13 早期适应不良图式倾向（ems，按激活框架）

（按 ems.md 模板）

### §14 暗黑三联征倾向（dark-triad，按激活框架）

（按 dark-triad.md 模板，需通过伦理门槛）

---

## 四项核心洞察（Deep Mode 强制，缺证据明确标注）

### 性格特质、行事风格与心理画像
[按 core 心理特征卡展开：特质倾向及范围、常态与压力表现、具体互动/行动顺序、可能在意的目标、推断链、得失、替代解释、反例及分层置信度。每项有可定位片段；缺乏压力材料时标未知。机制不能全部写成同一个抽象品质。]

### 认知结构解剖
[选高价值问答/论证，列出片段位置、主张、前提、推理跳步、证据标准、面对反例改了哪一层、实际应用与边界；区分本人陈述和分析推断。思想来源回指下节源流卡。]

### 决策模式与案例
[逐事件列出当时信息、选项、权限、约束、实际选择、纠错及来源；归纳条件规则而非人格标签]

### 思想源流与知识背景
| 发言锚点 | 思想来源及原义 | 接触/自述影响证据与时间 | 吸收、改造或反对 | 应用与修订 | 连接状态、替代来源与缺口 |
|---|---|---|---|---|---|
| [片段 ID / Snn] | [具体作品/人物 + 原义出处或未核实] | [Snn 或未知] | [具体变化] | [Snn 或未知] | [自述/应用支持/仅相似/未知，分别判断] |

[解释这些思想怎样在同一人物身上组合或冲突；学历、阅读清单单独说明，不算已完成思想源流。]

## 综合心智模型（Deep Mode 强制）

> 全部框架结论的一页式整合——"此人的决策函数"。

- **核心驱动：** [主导动机 + 组合类型]
- **价值排序（显示性前 3）：** 1. … 2. … 3. …
- **利益约束：** 最脆弱资产 [...]；最近激励拐点 [...]
- **认知风格：** [不确定性处理 + 矛盾信息处理方式]
- **决策函数：** 当 [输入] 出现时，此人先 [认知操作]，按 [价值排序] 取舍，在 [利益约束] 内选择 [典型行为]。
- **跨框架冲突：** [冲突项及证据更支持哪边；无则注明]
- **条件预测（0–3 条，置信度独立评估）：**
  1. [情境 + 可观察行为 + 时限]（置信度及理由：…，依据来源：…）
  2. …
  3. …

---

## 条件预测卡

[每项依 core 预测卡：信息截止日期、触发、行为、权限与约束、起止日期、响应期限、来源、替代情景、领先信号、证伪条件、结算数据及置信度理由。触发概率与条件行为概率分开；无依据可零项。]

## 置信度总览

| 维度 / 框架 | 置信度 | 引证数 | 说明 |
|-------------|--------|--------|------|
| 人格与行事风格 | 高/中/低 | N | |
| Big Five | 高/中/低 | N | |
| 控制点 | 高/中/低 | N | |
| 关键事件 | 高/中/低 | N | |
| ...（按启用框架） | | | |

---

## 研究局限性

- 所有结论仅基于公开表现，不反映私人情境
- 公开人物在镜头前有角色压力，需区分表演性表达与稳定特征
- [语料不足/语言限制/时间跨度等具体局限]
- [若启用 EMS 或 Dark Triad，重申"不构成临床诊断"]

---

## 参考文献

> 以下为本次分析引用的全部来源。每条带唯一 `Snn` 编号，正文引证用 `[Snn]` 回指。
> 格式：`[Snn] 标题. 发布者/作者. 发布日期 | 等级 | 来源 URL/路径 | 抓取日期`

- [S01] *长文标题*. 作者/出版方. 2024-11-11 | A级 | https://example.com/interview | 抓取于 2026-04-17
- [S02] ... 

（按 source_id 顺序列出所有语料）
```

---

## Quick Mode 输出模板

```markdown
# [人物名] 快速侧写

> 分析模式：Quick | 基于 [N] 篇来源 | [日期]
> 启用框架：core + big5（快速模式默认仅 2 个框架）

## 核心发现 1：[标题]

[2-3句分析]

> 引证：「[原文]」[S02, 2024, 播客]

**条件预测（有依据时）：** 若[触发]，在[起止日期/响应期限]内出现[可观察行为]；证伪条件[条件]，替代走向[行为]，置信度及理由[说明]。

---

## 核心发现 2-3（证据不足可少于 3 条） ...

---

## 参考文献

- [S01] ...
- [S02] ...

*完整侧写请使用 Deep Mode。*
```

---

## JSON Schema（Deep Mode）

```json
{
  "subject": "string — 人物全名",
  "analysis_date": "string — ISO8601 格式",
  "mode": "deep",
  "purpose": "string — 分析目的",
  "frameworks_enabled": [
    "core",
    "big5",
    "loc",
    "cit",
    "lta",
    "operational-code"
  ],
  "corpus": {
    "a_level": "number",
    "b_level": "number",
    "c_level": "number",
    "d_level": "number",
    "time_span": "string — 例：2019-2026",
    "total_sources": "number"
  },
  "priors": [
    "string — 分析前的先验印象"
  ],
  "inflection_points": [
    {
      "year": "number",
      "event": "string",
      "shift": "string",
      "source_ids": [
        "S04"
      ]
    }
  ],
  "contradictions": [
    {
      "topic": "string",
      "statement_a": {
        "context": "string",
        "content": "string",
        "source_id": "S03"
      },
      "statement_b": {
        "context": "string",
        "content": "string",
        "source_id": "S08"
      },
      "ach_matrix": [
        {
          "evidence": "string（证据描述 + source_id）",
          "h1_situational": "+|-|0",
          "h2_genuine_shift": "+|-|0",
          "h3_self_contradiction": "+|-|0",
          "h4_interest_driven": "+|-|0"
        }
      ],
      "interpretation": "situational_strategy | genuine_shift | self_contradiction | interest_driven | unresolved | constraint_change",
      "runner_up": "string — 次优假设",
      "missing_evidence": "string — 判别所需缺失证据"
    }
  ],
  "word_deed_checks": [
    {
      "claim": "string — 言语结论",
      "speech_source_ids": [
        "S02"
      ],
      "action_source_ids": [
        "S07"
      ],
      "verdict": "consistent | divergent | no_action_data"
    }
  ],
  "frameworks": {
    "core": {
      "personality": {
        "energy_direction": "...",
        "...": "..."
      },
      "cognitive_structure": {
        "...": "..."
      },
      "psychological_representations": {
        "...": "..."
      },
      "audience_sensitivity": {
        "...": "..."
      }
    },
    "big5": {
      "openness": "high|medium|low",
      "conscientiousness": "...",
      "extraversion": "...",
      "agreeableness": "...",
      "neuroticism": "...",
      "findings": "string",
      "source_ids": [
        "S02",
        "S04"
      ],
      "confidence": "high|medium|low"
    },
    "loc": {
      "work_achievement": "strong_internal|internal|context_dependent|external|strong_external",
      "interpersonal": "...",
      "sociopolitical": "...",
      "overall": "...",
      "attribution_bias": "self_serving | stable_internal | stable_external",
      "findings": "string",
      "source_ids": [
        "..."
      ],
      "confidence": "..."
    },
    "cit": {
      "critical_incidents": [
        {
          "title": "string",
          "date": "YYYY-MM-DD",
          "situation": "string",
          "tension": "string",
          "action": "string (原文引证)",
          "result": "string",
          "reflection": "string",
          "signal": "string",
          "source_ids": [
            "S04"
          ]
        }
      ],
      "cross_event_patterns": [
        "string"
      ],
      "behavior_prediction": "string"
    },
    "lta": {
      "need_for_power": "high|medium|low",
      "belief_in_control": "...",
      "conceptual_complexity": "...",
      "self_confidence": "...",
      "task_vs_affective": "task|balanced|affective",
      "distrust_of_others": "...",
      "ingroup_bias": "...",
      "leadership_type": "challenge_constraints|respect_constraints|mixed",
      "findings": "string",
      "source_ids": [
        "..."
      ],
      "confidence": "..."
    },
    "operational_code": {
      "philosophical": {
        "p1_nature": "conflict|harmony|mixed",
        "p2_optimism": "optimistic|pessimistic|conditional",
        "p3_predictability": "high|medium|low",
        "p4_driving_force": "individual|group|system|chance",
        "p5_control_over_history": "high|medium|low"
      },
      "instrumental": {
        "i1_best_approach": "string",
        "i2_efficiency_vs_prudence": "efficiency|prudence|balanced",
        "i3_risk": "active|avoid|diversify",
        "i4_timing": "preemptive|wait|reactive",
        "i5_means_ranking": [
          "string"
        ]
      },
      "source_ids": [
        "..."
      ],
      "confidence": "..."
    },
    "motives": {
      "n_achievement": "high|medium|low",
      "n_power": "high|medium|low",
      "n_affiliation": "high|medium|low",
      "dominant": "nAch|nPow|nAff",
      "combination_type": "string — 见 motives.md 组合表",
      "motive_conflict_case": "string — 动机冲突实例",
      "lta_npow_consistency": "consistent|inconsistent|n/a",
      "findings": "string",
      "source_ids": [
        "..."
      ],
      "confidence": "high|medium|low"
    },
    "values_hierarchy": {
      "stated_ranking": [
        "string — Schwartz 价值名"
      ],
      "revealed_ranking": [
        "string"
      ],
      "tradeoff_moments": [
        {
          "event": "string",
          "values_in_conflict": [
            "string",
            "string"
          ],
          "actual_choice": "string",
          "source_ids": [
            "..."
          ]
        }
      ],
      "stated_vs_revealed_gaps": [
        "string"
      ],
      "core_values": [
        "string"
      ],
      "confidence": "high|medium|low"
    },
    "interests": {
      "stakeholders": [
        {
          "party": "string",
          "they_depend_on": "string",
          "subject_depends_on": "string",
          "leverage": "strong|even|weak",
          "temperature": "close|functional|tense"
        }
      ],
      "asset_vulnerability_ranking": [
        "string — 最脆弱在前"
      ],
      "stated_vs_revealed_preferences": [
        {
          "topic": "string",
          "stated": "string",
          "actual_flow": "string",
          "consistent": "true|false"
        }
      ],
      "incentive_inflection_points": [
        {
          "window": "string",
          "change": "string",
          "predicted_shift": "string"
        }
      ],
      "source_ids": [
        "..."
      ],
      "confidence": "high|medium|low"
    },
    "ems": {
      "observed_schemas": [
        {
          "schema": "entitlement_grandiosity",
          "domain": "impaired_limits",
          "confidence": "high|medium|low",
          "source_ids": [
            "S02",
            "S05",
            "S08",
            "S11"
          ],
          "cross_context_count": "number"
        }
      ],
      "stable_schemas": [
        "..."
      ],
      "situational_schemas": [
        "..."
      ],
      "disclaimer": "不构成临床诊断"
    },
    "dark_triad": {
      "enabled": "true|false",
      "narcissism": "grandiose|vulnerable|mixed|low|N/A",
      "machiavellianism": "high|medium|low|N/A",
      "psychopathy": "signal|none|N/A",
      "bigfive_crosscheck": "consistent|partial|inconsistent",
      "source_ids": [
        "..."
      ],
      "ethical_note": "string"
    }
  },
  "synthesis": {
    "core_drive": "string — 主导动机 + 组合类型",
    "value_ranking_top3": [
      "string"
    ],
    "interest_constraints": "string — 最脆弱资产 + 最近激励拐点",
    "cognitive_style": "string",
    "decision_function": "string — 一句话决策函数",
    "cross_framework_conflicts": [
      "string"
    ],
    "top_predictions": [
      {
        "id": "P01",
        "scenario": "string — 具体情境",
        "behavior": "string — 可观察行为",
        "horizon": "string — 时间范围，如 12个月内",
        "confidence": "high|medium|low",
        "based_on": [
          "motives",
          "interests"
        ],
        "as_of": "YYYY-MM-DD",
        "source_ids": [],
        "window_start": "YYYY-MM-DD",
        "window_end": "YYYY-MM-DD",
        "response_deadline": "string",
        "constraints": [],
        "alternative": "string",
        "leading_indicators": [],
        "falsifier": "string",
        "resolution_source": "string",
        "confidence_reason": "string",
        "baseline": "string|unknown",
        "status": "pending"
      }
    ],
    "psychological_mechanisms": [
      {
        "observation": "string",
        "mechanism_hypothesis": "string",
        "alternative": "string",
        "counterevidence": "string",
        "source_ids": [
          "S01"
        ],
        "confidence": "low|medium"
      }
    ],
    "psychological_profile": [
      {
        "id": "T01",
        "trait_and_scope": "string",
        "baseline_behavior": "string",
        "pressure_response": "string|unknown",
        "passage_ids": [],
        "action_source_ids": [],
        "inference_steps": [],
        "possible_concern": "string|unknown",
        "benefit_and_cost": "string — 标明事实或推断",
        "alternative": "string",
        "counterevidence": "string|not_found_in_reviewed_material",
        "update_condition": "string",
        "observation_confidence": "high|medium|low",
        "mechanism_confidence": "medium|low|unknown"
      }
    ],
    "passage_analyses": [
      {
        "id": "E01",
        "source_id": "S01",
        "locator": "string — 段落或时间戳",
        "context_and_question": "string",
        "claim": "string",
        "premises": [],
        "reasoning_steps": [],
        "response_to_challenge": "string|unknown",
        "influence_clues": []
      }
    ],
    "cognitive_map": {
      "problem_frame": "string",
      "premises": [],
      "causal_links": [],
      "evidence_standard": "string",
      "update_cases": [],
      "boundaries": [],
      "source_ids": []
    },
    "decision_cases": [
      {
        "date": "YYYY-MM-DD",
        "information_then": "string",
        "options": [],
        "authority": "string|unknown",
        "constraints": [],
        "choice": "string",
        "result": "string|unknown",
        "revision": "string|unknown",
        "source_ids": []
      }
    ],
    "knowledge_lineage": [
      {
        "origin": "string",
        "contact_date": "string|unknown",
        "contact_evidence": "string|unknown",
        "concept": "string",
        "application": "string|unknown",
        "status": "contact_verified|application_supported|similarity_only|unknown",
        "source_ids": [],
        "missing_links": [],
        "id": "K01",
        "passage_ids": [],
        "original_proposition": "string|unverified",
        "original_source_ids": [],
        "self_reported_influence": "string|unknown",
        "adoption_or_modification": "string|unknown",
        "application_source_ids": [],
        "revision": "string|unknown",
        "competing_origins": [],
        "edge_evidence": [
          {
            "link": "string — 接触/影响/应用等具体连接",
            "status": "documented|self_reported|inferred|similarity_only|unknown",
            "source_ids": []
          }
        ]
      }
    ]
  },
  "priors_validation": {
    "confirmed": [
      "string"
    ],
    "refuted": [
      "string"
    ],
    "new_findings": [
      "string"
    ]
  },
  "overall_confidence": "high|medium|low",
  "corpus_adequacy": "sufficient|sparse|insufficient",
  "limitations": [
    "string"
  ],
  "sources": [
    {
      "source_id": "S01",
      "title": "string",
      "url_or_path": "string",
      "grade": "A|B|C|D",
      "published_date": "YYYY-MM-DD|unknown",
      "accessed_date": "YYYY-MM-DD",
      "origin": "user_file|web_search|youtube|wikipedia",
      "word_count": "number",
      "language": "zh|en|other"
    }
  ]
}
```

## 结构兼容说明

以上 JSON 为字段模板，不是可执行的 JSON Schema 校验器。新增洞察位于 synthesis 内；保留既有顶层字段及预测的 id/scenario/behavior/horizon/confidence/based_on。来源等级缺失时相关统计用 null 并在 limitations 解释；缺证据用空数组或明确 unknown，不制造来源；未知概率不填数值。新增预测详情在报告 JSON 中保存，现有 predictions.jsonl 是否保留全部字段取决于运行时代码，不能声称台账已有完整支持。
