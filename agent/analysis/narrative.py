"""Step 7.5 — 特稿版（纽约客风格人物特稿）生成。

特稿是技术版报告的**叙事化翻译**，不是另一次分析：输入为已完成的技术
markdown 报告 + 硬校验生成的失败引文黑名单，输出为零黑话、面向普通读者的人物特稿。
"""
from __future__ import annotations

from pathlib import Path

BANNED_TERMS = [
    "生成机制", "引擎", "回推检验", "残差", "决定性货币", "双重身位",
    "核心张力", "补偿策略", "强化循环", "身份支柱", "防御", "核心冲突",
    "归因", "ACH", "置信度", "nAch", "nPow", "Big Five", "大五",
    "框架", "维度", "编码", "图式", "控制点", "操作码",
]


def build_narrative_prompt(
    person: str,
    purpose: str,
    technical_markdown: str,
    narrative_template: str,
    verification_summary: str = "",
    technical_filename: str = "",
    technical_json: str = "",
    failed_quotes_block: str = "",
) -> str:
    """组装特稿生成 prompt（显式注入失败引文黑名单，堵住断链传话漏洞）。"""
    banned = "、".join(BANNED_TERMS)
    verify_parts: list[str] = []
    if verification_summary:
        verify_parts.append(f"**引文校验摘要：** {verification_summary}")
    if failed_quotes_block and failed_quotes_block.strip() != "无未通过引文。":
        verify_parts.append(failed_quotes_block.strip())
    verify_note = (
        "\n\n" + "\n\n".join(verify_parts) + "\n"
        "凡未通过校验或属跨语种意译的引语，正文一律不得直接加引号引用，只能删除或改为无引号意译。"
        if verify_parts
        else ""
    )
    tech_ref = technical_filename or "证据与决策底稿"

    system_block = f"""你是一位为《纽约客》（The New Yorker）撰写人物特稿的资深作者。
你将拿到一份关于「{person}」的、已完成的《证据与决策底稿》，
你的任务是把它改写成一篇面向普通读者的人物特稿。

这是**翻译与再叙事**，不是重新分析：所有结论、成因判断、预测都已在底稿里给出，
你只负责让它们以《纽约客》的笔法被普通人读懂、读进去——不得引入底稿中没有的新结论。

行文遵循干净克制的现代非虚构白话：严禁「不是…而是…」机械二元转折、严禁「让人想问一个问题」「这是个很小的细节，值得多想一想」等元评论跳戏、严禁近距离词撞车。

---

{narrative_template}"""

    user_block = f"""# 任务

把下面这份关于「{person}」的《证据与决策底稿》，改写成一篇《纽约客》风格的人物特稿。

**分析目的（供你把握重点）：** {purpose}

## 绝对红线（违反即失败）

1. **零分析黑话**：下列分析标签严禁出现在正文，须全部改写为具体行为与处境——
   {banned}。
   人物实际讨论的思想、理论、作者可以进入正文，解释其原义及人物如何使用它。
2. **保留分析深度与反例**：底稿中最重要的性格特质、压力取舍、思想源流与反例都须有具体片段承载；
   不强造单一形成原因，不以公司立场代替人物性格。
3. **局限随判断出现**：区分本人自述、推断与仅思想相似；预测保留触发条件、时限与反证条件。
4. **严禁虚构与黑名单直引**：不得编造底稿中没有的场景细节（天气、神态、未记录对话）。{verify_note}

## 文末附注（固定四块）

正文后用 `---` 分隔，标题用 `## 关于这篇文章`，包含：
核心解释的地位（证据与竞争解释）、证伪条件（1 条具体可观察反证）、
证据与局限（事实 vs 推断、最大资料缺口）、主要来源 + 指引查底稿 `{tech_ref}`。

直接输出特稿全文（Markdown），不要任何前言或解释。

---

# 证据与决策底稿（你的素材来源）

{technical_markdown}"""

    if technical_json:
        user_block += (
            "\n\n---\n\n"
            "# 极简 Ledger 数据（补充核对）\n\n"
            "仅用于核对结论与预测边界；**不要**把字段名、英文键或评分写进特稿正文。\n\n"
            f"```json\n{technical_json}\n```"
        )

    return f"<system>\n{system_block}\n</system>\n\n<user>\n{user_block}\n</user>"


def write_narrative(
    output_dir: Path,
    slug: str,
    date_str: str,
    narrative_text: str,
    output_suffix: str = "",
) -> Path:
    """写出 <slug>_<date><suffix>.特稿.md。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_{output_suffix}" if output_suffix else ""
    path = output_dir / f"{slug}_{date_str}{suffix}.特稿.md"
    path.write_text(narrative_text.strip() + "\n", encoding="utf-8")
    return path
