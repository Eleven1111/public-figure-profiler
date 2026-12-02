"""语料清洗、去重与分级纯函数层。

子模块：
  dedupe — URL 规范化、内容哈希、Jaccard 去重与同源转载标记
  grader — 证据等级（A/B/C/D）与立场分类
"""

from .dedupe import (
    canonical_url,
    content_hash,
    dedupe_sources,
    independent_ab_count,
    mark_syndication,
)
from .grader import classify_stance, grade_all, grade_source

__all__ = [
    "canonical_url",
    "content_hash",
    "dedupe_sources",
    "independent_ab_count",
    "mark_syndication",
    "classify_stance",
    "grade_all",
    "grade_source",
]
