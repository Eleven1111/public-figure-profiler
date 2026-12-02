"""Deterministic rule-based quality control (0 LLM tokens).

Replaces the legacy DeepSeek LLM `check_relevance` and fixes the `mention_count < 2`
bug that silently dropped first-person blogs, open letters, and Q&A transcripts.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

_FIRST_PERSON_ESSAY_RE = re.compile(
    r"(^|\n)\s*(Q:|A:|问：|答：|I think|I believe|我认为|我觉得|股东信|公开信|内部信)",
    re.I,
)


def _build_variants(person_name: str, bio: dict | None = None) -> list[str]:
    variants: list[str] = []
    if bio:
        variants.extend(bio.get("name_variants", []) or [])
        variants.extend(bio.get("aliases", []) or [])
    if person_name and person_name not in variants:
        variants.insert(0, person_name)

    # For multi-word English names like "Dario Amodei", also allow surname / first name
    # when checking title or Q&A transcripts (e.g. "AMODEI:" or "Dario:")
    extra: list[str] = []
    for v in variants:
        parts = v.strip().split()
        if len(parts) >= 2 and all(p.isascii() for p in parts):
            for part in parts:
                if len(part) >= 4 and part not in variants and part not in extra:
                    extra.append(part)
    return [v for v in (variants + extra) if v and len(v.strip()) >= 2]


def score_relevance(
    text: str,
    person_name: str,
    *,
    title: str = "",
    url: str = "",
    bio: dict | None = None,
    official_domains: list[str] | None = None,
) -> dict:
    """Deterministic relevance scoring (0–10 scale, 0 LLM calls).

    Pass criteria:
    - Official/personal domain match -> 9.5 (is_primary=True)
    - Title mentions person or variant (case-insensitive) -> >= 8.0
    - Body mentions person/variant >= 2 times -> >= 7.0
    - Body mentions person/variant >= 1 time AND has first-person/Q&A markers -> 7.5
      (prevents killing first-person blogs, open letters, and shareholder letters)
    """
    bio = bio or {}
    variants = _build_variants(person_name, bio)
    primary_variants = [v for v in ([person_name] + list(bio.get("name_variants", []) or [])) if v]

    text_low = (text or "").lower()
    title_low = (title or "").lower()
    url_low = (url or "").lower()
    host = urlparse(url_low).netloc.removeprefix("www.") if url_low else ""

    # 1. Personal / official domain match (e.g., darioamodei.com)
    domains = list(official_domains or []) + list(bio.get("official_domains", []) or [])
    person_slug = re.sub(r"[^a-z0-9]", "", person_name.lower())
    if host and (
        any(d.lower() in host for d in domains if d)
        or (len(person_slug) >= 6 and person_slug in host.replace("-", "").replace(".", ""))
    ):
        return {
            "score": 9.5,
            "mentions": max(1, sum(text_low.count(v.lower()) for v in variants)),
            "reason": "official/personal domain match",
            "is_primary": True,
        }

    title_hit = any(v.lower() in title_low for v in variants)
    primary_mentions = sum(text_low.count(v.lower()) for v in primary_variants)
    all_mentions = sum(text_low.count(v.lower()) for v in variants)
    has_fp_markers = bool(_FIRST_PERSON_ESSAY_RE.search(text[:3000]))

    if title_hit and (all_mentions >= 1 or has_fp_markers):
        return {
            "score": 8.5 if has_fp_markers or primary_mentions >= 2 else 8.0,
            "mentions": all_mentions,
            "reason": "title match",
            "is_primary": has_fp_markers or primary_mentions >= 2,
        }

    if primary_mentions >= 2 or all_mentions >= 3:
        return {
            "score": 8.0 if has_fp_markers else 7.0,
            "mentions": all_mentions,
            "reason": "multi-mention body match",
            "is_primary": has_fp_markers,
        }

    if all_mentions >= 1 and has_fp_markers:
        return {
            "score": 7.5,
            "mentions": all_mentions,
            "reason": "first-person/Q&A with mention",
            "is_primary": True,
        }

    if title_hit:
        return {
            "score": 6.5,
            "mentions": all_mentions,
            "reason": "title-only match",
            "is_primary": False,
        }

    return {
        "score": 0.0,
        "mentions": all_mentions,
        "reason": "insufficient relevance",
        "is_primary": False,
    }


def check_relevance(text: str, bio: dict, person_name: str, title: str = "", url: str = "") -> dict:
    """Backward-compatible entry point (now 100% deterministic, 0 LLM tokens)."""
    return score_relevance(
        text=text,
        person_name=person_name,
        title=title,
        url=url,
        bio=bio,
    )


def report_status(state: dict) -> dict:
    """Evaluate current acquisition state and determine if stopping criteria are met."""
    ab = state.get("ab_count", 0)
    total = state.get("total", 0)
    iteration = state.get("iteration", 0)
    critical = state.get("critical_count")

    if ab >= 5 and total >= 10:
        if critical is not None and critical < 1 and iteration < 12:
            return {
                **state,
                "should_stop": False,
                "reason": "missing_critical_sources",
            }
        return {**state, "should_stop": True, "reason": "sufficient"}
    if iteration >= 25:
        return {**state, "should_stop": True, "reason": "max_iterations"}
    return {**state, "should_stop": False, "reason": "continue"}
