"""Build the v3 analysis prompt (Core v3 + Deep default depth + <=1 scenario lens + prior dossier + slim Ledger JSON)."""
from __future__ import annotations

import re


def split_prompt_messages(prompt_text: str) -> tuple[str, str]:
    """Extract (system, user) strings from `<system>...</system><user>...</user>` for SDK backends."""
    sys_m = re.search(r"<system>\s*(.*?)\s*</system>", prompt_text, re.S)
    usr_m = re.search(r"<user>\s*(.*?)\s*</user>", prompt_text, re.S)
    if sys_m and usr_m:
        return sys_m.group(1), usr_m.group(1)
    return "", prompt_text


def build_prompt(
    person: str,
    purpose: str,
    mode: str,
    frameworks: list[str],
    corpus_sources: list[dict],
    adequacy: str,
    agent_md: str,
    framework_docs: str,
    output_schema: str,
    markers_block: str = "",
    prior_dossier_block: str = "",
) -> str:
    """Assemble system + user content for analysis (no forced pseudo-quantitative markers)."""
    adequacy_notes = {
        "sufficient": "",
        "sparse": "\n⚠️ 语料偏少（独立 A/B 级来源不足 3 篇），整体置信度上限为 `medium`。",
        "insufficient": (
            "\n⚠️ 语料不足（仅有 C/D 级来源），"
            "所有结论置信度最高为 `low`，以探索性草稿模式输出。"
        ),
    }

    MAX_TOTAL_CHARS = 150_000
    PER_SOURCE_LIMITS = {"A": 25_000, "B": 15_000, "C": 3_000, "D": 1_000}

    sorted_sources = sorted(
        corpus_sources,
        key=lambda s: "ABCD".index(s.get("grade", "D")),
    )

    corpus_lines = []
    total_chars = 0
    for s in sorted_sources:
        meta = [
            f"等级: {s.get('grade', '?')}",
            f"来源: {s.get('source') or s.get('url', '用户提供')}",
        ]
        if s.get("published_date"):
            meta.append(f"发布: {s['published_date']}")
        if s.get("origin") or s.get("platform"):
            meta.append(f"渠道: {s.get('origin') or s.get('platform')}")
        if s.get("title"):
            meta.append(f"标题: {s['title']}")
        if s.get("stance") and s["stance"] != "neutral":
            meta.append(f"立场: {s['stance']}")
        if s.get("syndication_of"):
            meta.append(f"同源转载自: {s['syndication_of']}（引证时算同一独立来源）")
        header = f"[{s['source_id']} | " + " | ".join(meta) + "]"
        content = s["content"]
        limit = PER_SOURCE_LIMITS.get(s.get("grade", "D"), 1_000)
        if len(content) > limit:
            content = content[:limit] + "\n[...截断...]"
        remaining = MAX_TOTAL_CHARS - total_chars
        if remaining <= 0:
            break
        if len(content) > remaining:
            content = content[:remaining] + "\n[...总量上限截断...]"
        total_chars += len(content)
        corpus_lines.append(f"{header}\n{content}")

    corpus_text = "\n\n---\n\n".join(corpus_lines)
    framework_list = ", ".join(frameworks)

    system_block = f"""{agent_md}

---

# 本次激活的分析框架

{framework_docs}

---

# 输出格式规范（v3）

{output_schema}"""

    prior_section = f"{prior_dossier_block}\n\n" if prior_dossier_block else ""
    optional_markers = f"{markers_block}\n\n" if markers_block else ""

    user_block = (
        f"请对以下公开人物进行{'深度' if mode == 'deep' else '快速'}洞察分析。\n\n"
        f"**分析目标：** {person}\n"
        f"**分析目的：** {purpose}\n"
        f"**分析模式：** {mode.upper()} MODE\n"
        f"**本次激活框架：** {framework_list}"
        f"{adequacy_notes[adequacy]}\n\n"
        f"{prior_section}"
        f"**已收集语料（共 {len(corpus_sources)} 篇，已预分配 source_id）：**\n\n"
        f"{corpus_text if corpus_sources else '（无语料，无法分析）'}\n\n"
        f"{optional_markers}"
        "请严格遵循 Core v3 认识论边界，聚焦真实取舍、压力反应、发言推理链、思想源流与言行对账。\n\n"
        "**输出结构（强制）：**\n"
        "1. **先输出完整《证据与决策底稿》（Markdown）** — 关键事实与原话必须标注 `[Snn]`；"
        "若英文原文需中文引述，去引号改意译并标 `[Snn]`，不得伪造中文直引。\n"
        "2. **文末仅附一个 ≤60 行的极简 Ledger ```json ... ``` 代码块** — 只含需落库的 "
        "`claims_summary`、`contradictions`、`prior_prediction_reviews`、`falsifiable_predictions`，"
        "不要把整篇报告再翻译一遍成 JSON。"
    )

    return f"<system>\n{system_block}\n</system>\n\n<user>\n{user_block}\n</user>"
