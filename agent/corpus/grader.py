"""语料评级与立场分类：纯规则确定性计算，零 LLM 依赖。

等级定义（参考 Core v3）：
  A 级 — 长篇未剪辑访谈、播客原稿、听证会证词、完整对谈转录
  B 级 — 专题深访、圆桌发言、深度特稿与高质量调查报道
  C 级 — 公开信、长文博客、Substack、X 长帖（self-thread）
  D 级 — 声明、PR 稿、演讲摘录、新闻快讯、维基百科
"""

from __future__ import annotations

import re
from dataclasses import dataclass


# ── 中英混合真实篇幅计量 ──────────────────────────────────────────────────────

_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
_EN_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")


def length_units(text: str) -> int:
    """准确统计中英混合文本篇幅：每个 CJK 汉字计 1，每个英文词计 1。

    修复此前 `len(content.split())` 将 3,500 字中文长文计为 33 词的失真。
    """
    if not text:
        return 0
    cjk_count = len(_CJK_RE.findall(text))
    en_count = len(_EN_WORD_RE.findall(text))
    return cjk_count + en_count


# ── 基于域名和长度的启发式规则 ────────────────────────────────────────────────


A_GRADE_HINTS = {
    "lexfridman.com",
    "huberman",
    "tim.blog",
    "dwarkeshpatel.com",
    "dwarkesh.com",
    "xiaoyuzhoufm.com",
    "darioamodei.com",
    "paulgraham.com",
}

B_GRADE_HINTS = {
    "newyorker.com",
    "theatlantic.com",
    "wired.com",
    "ft.com",
    "economist.com",
    "bloomberg.com",
    "technologyreview.com",
    "latepost.com",
    "mp.weixin.qq.com",
    "caixin.com",
    "lifeweek.com.cn",
    "36kr.com",
    "huxiu.com",
    "theinformation.com",
    "stratechery.com",
    "bilibili.com",
}

C_GRADE_HINTS = {
    "substack.com",
    "medium.com",
    "x.com",
    "twitter.com",
    "blog",
    "personal",
}

D_GRADE_HINTS = {
    "wikipedia.org",
    "prnewswire",
    "businesswire",
    "reuters.com/article",
    "apnews.com",
}


@dataclass
class GradeSignal:
    grade: str  # A / B / C / D
    reason: str


# ── 立场分类（对抗性语料识别）──────────────────────────────────────────────

_CRITICAL_MARKERS = [
    # 中文
    "做空", "起诉", "诉讼", "指控", "质疑", "争议", "丑闻", "调查报告",
    "维权", "举报", "处罚", "罚款", "监管约谈", "离职员工", "批评",
    "翻车", "塌房", "造假", "欺诈", "失信",
    # 英文
    "lawsuit", "sued", "fraud", "scandal", "controversy", "criticism",
    "critics", "whistleblower", "short seller", "short-seller", "sec filing",
    "investigation", "allegation", "accused", "fined", "settlement",
]

# 明确的第一人称一手文档信号（不因出现"采访/interview"字样就把三方报道误标为第一人称）
_PRIMARY_FIRSTPERSON_TITLE_MARKERS = [
    "transcript", "full interview", "podcast", "q&a", "shareholder letter",
    "open letter", "访谈全文", "对话全文", "完整对话", "实录", "专访全文",
    "股东信", "公开信", "内部信", "演讲全文", "ama",
]

_FIRSTPERSON_BODY_RE = re.compile(
    r"(我认为|我觉得|我们的|我个人|我想说|问：|答：|Q:|A:|I think|I believe|we decided|my view)",
    re.I,
)


def classify_stance(content: str, title: str = "") -> str:
    """启发式立场分类：critical / first_person / neutral。

    修复此前两处误判：
    1. 不再将仅含"采访/对话/interview"字样的第三方报道一律判为 first_person；
    2. 本人一手专访实录/公开信中回应外界质疑，保留为 first_person 而非踢进 critical/other。
    """
    title_low = (title or "").lower()
    head = (content or "")[:4000]
    text_low = (title_low + " " + head).lower()

    is_primary_fp_title = any(m in title_low for m in _PRIMARY_FIRSTPERSON_TITLE_MARKERS)
    is_primary_fp_body = any(m in head.lower() for m in ("访谈实录", "访谈全文", "完整对话", "股东信", "公开信", "shareholder letter", "full transcript"))
    fp_body_hits = len(_FIRSTPERSON_BODY_RE.findall(head))
    is_strong_fp = is_primary_fp_title or is_primary_fp_body or fp_body_hits >= 5

    critical_hits = sum(1 for m in _CRITICAL_MARKERS if m in text_low)

    # 明确一手实录/公开信优先保住 first_person（除非标题本身明确是起诉/做空/调查报告）
    critical_title_hits = sum(1 for m in _CRITICAL_MARKERS if m in title_low)
    if is_strong_fp and critical_title_hits == 0:
        return "first_person"

    if critical_hits >= 2:
        return "critical"

    if is_strong_fp or fp_body_hits >= 2:
        return "first_person"

    return "neutral"


def _heuristic_grade(url: str, content: str, title: str = "") -> GradeSignal:
    """基于域名、URL 路径和真实篇幅的规则评级。"""
    u = (url or "").lower()
    t = (title or "").lower()
    units = length_units(content) if content else 0
    char_count = len(content) if content else 0

    if "wikipedia.org" in u:
        return GradeSignal("D", "wikipedia/background")

    if "youtube.com" in u or "youtu.be" in u or "bilibili.com" in u:
        if units >= 2500 or char_count >= 12000:
            return GradeSignal("A", "long video transcript")
        if units >= 800 or char_count >= 4000:
            return GradeSignal("B", "medium video transcript")
        return GradeSignal("C", "short video transcript")

    if re.search(
        r"(congressional|senate hearing|testimony|听证会|证词)", t + " " + u, re.I
    ):
        return GradeSignal("A", "testimony/hearing")

    if re.search(r"(transcript|全文|实录|完整对话|深访|长谈)", t + " " + u, re.I) and (
        units >= 1200 or char_count >= 4000
    ):
        return GradeSignal("A", "transcript/long")

    for hint in A_GRADE_HINTS:
        if hint in u:
            if units >= 1500 or char_count >= 6000:
                return GradeSignal("A", f"domain:{hint}")
            return GradeSignal("B", f"domain:{hint} (short)")

    for hint in B_GRADE_HINTS:
        if hint in u:
            if units >= 1200 or char_count >= 4000:
                return GradeSignal("B", f"quality media:{hint}")
            return GradeSignal("C", f"quality media:{hint} (short)")

    for hint in C_GRADE_HINTS:
        if hint in u:
            if units >= 400 or char_count >= 1200:
                return GradeSignal("C", f"primary/social:{hint}")
            return GradeSignal("D", f"primary/social:{hint} (short)")

    for hint in D_GRADE_HINTS:
        if hint in u:
            return GradeSignal("D", f"PR/wire:{hint}")

    if units >= 1800 or char_count >= 6000:
        return GradeSignal("B", "long article")
    if units >= 500 or char_count >= 1800:
        return GradeSignal("C", "medium article")
    if units >= 100:
        return GradeSignal("D", "short snippet")

    return GradeSignal("D", "minimal content")


def grade_source(source: dict) -> GradeSignal:
    """对单个语料源评级。"""
    if source.get("grade") in ("A", "B", "C", "D"):
        return GradeSignal(source["grade"], "user-specified")

    return _heuristic_grade(
        url=source.get("source", "") or source.get("url", ""),
        content=source.get("content", ""),
        title=source.get("title", ""),
    )


def grade_all(sources: list[dict]) -> list[dict]:
    """批量评级，写回 source['grade']、source['grade_reason'] 和 source['length_units']。"""
    for s in sources:
        sig = grade_source(s)
        s["grade"] = sig.grade
        s["grade_reason"] = sig.reason
        s["length_units"] = length_units(s.get("content", ""))
    return sources
