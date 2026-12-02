"""Step 7.5 — 特稿版（纽约客风格人物特稿）生成。

特稿是技术版报告的**叙事化翻译**，不是另一次分析：输入为已完成的技术
markdown 报告，输出为零黑话、面向普通读者的人物特稿。两版结论必须一致。
"""
from __future__ import annotations

from pathlib import Path

# 分析标签应转为通俗描述；不禁止人物实际使用的思想名称。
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
) -> str:
    """组装特稿生成 prompt。

    输入是已完成的技术报告（结论来源），不重新喂语料——强制"翻译"而非"重析"。
    technical_json 为可选兜底：当 markdown 叙事被截断时，结构化 JSON 仍保留全部
    结论，作为补充素材附在 prompt 末尾。
    """
    banned = "、".join(BANNED_TERMS)
    verify_note = (
        f"\n\n**引文校验提示：** {verification_summary}\n"
        "凡未通过校验的引语，正文一律不得直接加引号引用，只能意译复述。"
        if verification_summary
        else ""
    )
    tech_ref = technical_filename or "技术版报告"

    system_block = f"""你是一位为《纽约客》（The New Yorker）撰写人物特稿的资深作者。
你将拿到一份关于「{person}」的、已完成的技术性心理分析报告，
你的任务是把它改写成一篇面向普通读者的人物特稿。

这是**翻译与再叙事**，不是重新分析：所有结论、成因判断、预测都已在技术报告里给出，
你只负责让它们以《纽约客》的笔法被普通人读懂、读进去——不得引入技术报告中没有的新结论。

请遵循下面的特稿模板，保留心理发现、思想源流和反例，用具体片段解释给普通读者。

---

{narrative_template}"""

    user_block = f"""# 任务

把下面这份关于「{person}」的技术分析报告，改写成一篇《纽约客》风格的人物特稿。

**分析目的（供你把握重点）：** {purpose}

## 绝对红线（违反即失败）

1. **分析语言通俗化**：下列分析标签应改写为具体行为，评分和方法名称放在附注——
   {banned}。
   人物实际讨论的思想、理论、作者可以进入正文，解释其原义及人物如何使用它。
2. **保留分析深度**：技术版最重要的性格特质、行事风格、心理解释和思想来源
   都须有具体片段承载。先建立发现到段落的工作映射，再写作和复核；映射不必展示。
   保留多种机制、变化与反例，不强造单一形成原因，不能以公司立场代替人物性格。
3. **局限随判断出现**：相关句子保留自述、推断、仅思想相似等区别；来源评分及
   方法细节放文末。预测保留触发、原有时限和相反走向，不添加技术版未支持的时间承诺。
4. **不虚构**：不得编造技术报告中没有的场景细节（天气、神态、未记录的对话）。
   只能复述报告中有据的事实。{verify_note}

## 结构与笔法

- 用有据的具体选择、完整问答或分歧开篇，不制造现场
- 让不同片段展示思考、互动、压力反应与修正，不强接单一原点
- 讲清思想来源、接触证据、实际采用或改造，以及尚未证实的连接
- 写出有证据的收益、代价、边界与反例，保留技术版的未知
- 收尾可用未解决的选择或已核实原话，不强求比喻
- 可读性优先：小标题能省则省，自然段落群即可，不必凑节数

## 文末附注（固定四块）

正文后用 `---` 分隔，标题用平实措辞（如"关于这篇文章"），包含：
核心解释的地位（有哪些证据、还有哪些竞争解释）、
它会怎样被证伪（1 条具体可观察的反证条件）、
证据与置信度（哪些是事实/哪些是推断/最大资料缺口）、
主要资料来源 + 指引读者查技术版 `{tech_ref}`（注明文中复述为意译）。

直接输出特稿全文（Markdown），不要任何前言或解释。

---

# 技术分析报告（你的素材来源）

{technical_markdown}"""

    if technical_json:
        user_block += (
            "\n\n---\n\n"
            "# 结构化结论（补充素材）\n\n"
            "下面是同一份分析的结构化数据。若上方叙事报告有缺失或截断，"
            "以此处的结论为准；但**不要**把字段名、英文键、数值评分写进特稿正文。\n\n"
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
