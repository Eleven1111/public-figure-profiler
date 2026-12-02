"""单元测试：语料清洗与分级纯函数层。

仅测试可确定性的逻辑：
  - dedupe（URL 规范化、内容哈希、Jaccard 相似度）
  - grader（启发式评级）
"""

from __future__ import annotations

import pytest

from agent.corpus.dedupe import (
    canonical_url,
    content_hash,
    dedupe_sources,
)
from agent.corpus.grader import grade_source, grade_all


# ── canonical_url ────────────────────────────────────────────────────────────


class TestCanonicalUrl:
    def test_strips_www(self):
        assert canonical_url("https://www.example.com/a") == "https://example.com/a"

    def test_strips_trailing_slash(self):
        assert canonical_url("https://example.com/a/") == "https://example.com/a"

    def test_lowercases(self):
        assert canonical_url("HTTPS://EXAMPLE.COM/A") == "https://example.com/a"

    def test_removes_utm_params(self):
        u = canonical_url("https://example.com/a?utm_source=x&q=1")
        assert "utm_" not in u
        assert "q=1" in u

    def test_removes_tracking_fields(self):
        u = canonical_url("https://example.com/a?fbclid=xx&gclid=yy&ref=z")
        assert "fbclid" not in u
        assert "gclid" not in u
        assert "ref=" not in u

    def test_empty_returns_empty(self):
        assert canonical_url("") == ""


# ── content_hash ─────────────────────────────────────────────────────────────


class TestContentHash:
    def test_same_text_same_hash(self):
        assert content_hash("hello world") == content_hash("hello world")

    def test_whitespace_normalized(self):
        assert content_hash("hello  world") == content_hash("hello world")
        assert content_hash("hello\n\nworld") == content_hash("hello world")

    def test_different_text_different_hash(self):
        assert content_hash("apple") != content_hash("banana")


# ── dedupe_sources ───────────────────────────────────────────────────────────


class TestDedupeSources:
    def test_empty_input(self):
        assert dedupe_sources([]) == []

    def test_url_dedup(self):
        sources = [
            {"source": "https://example.com/a", "content": "one"},
            {"source": "https://www.example.com/a", "content": "different content here"},
        ]
        result = dedupe_sources(sources)
        assert len(result) == 1

    def test_content_hash_dedup(self):
        sources = [
            {"source": "https://a.com/x", "content": "identical content " * 50},
            {"source": "https://b.com/y", "content": "identical content " * 50},
        ]
        result = dedupe_sources(sources)
        assert len(result) == 1

    def test_jaccard_dedup(self):
        base = "The quick brown fox jumps over the lazy dog. " * 50
        similar = base + " Extra sentence."
        sources = [
            {"source": "https://a.com/1", "content": base},
            {"source": "https://b.com/2", "content": similar},
        ]
        result = dedupe_sources(sources)
        assert len(result) == 1

    def test_different_content_kept(self):
        sources = [
            {"source": "https://a.com/1", "content": "Apples are red fruits grown on trees worldwide. " * 50},
            {"source": "https://b.com/2", "content": "Python is a programming language used for data science. " * 50},
        ]
        result = dedupe_sources(sources)
        assert len(result) == 2

    def test_short_content_skips_jaccard(self):
        sources = [
            {"source": "https://a.com/1", "content": "short text a"},
            {"source": "https://b.com/2", "content": "short text b"},
        ]
        result = dedupe_sources(sources)
        assert len(result) == 2


# ── grader ──────────────────────────────────────────────────────────────────


class TestGrader:
    def test_wikipedia_always_d(self):
        s = {"source": "https://en.wikipedia.org/wiki/X", "content": "long content " * 2000}
        assert grade_source(s).grade == "D"

    def test_user_specified_a_preserved(self):
        s = {"grade": "A", "source": "/local/file.txt", "content": "x"}
        assert grade_source(s).grade == "A"

    def test_long_youtube_is_a(self):
        s = {
            "source": "https://youtube.com/watch?v=abc",
            "content": "x" * 15000,
        }
        assert grade_source(s).grade == "A"

    def test_short_youtube_is_c(self):
        s = {
            "source": "https://youtube.com/watch?v=abc",
            "content": "x" * 1000,
        }
        assert grade_source(s).grade == "C"

    def test_testimony_in_title_is_a(self):
        s = {
            "source": "https://congress.gov/whatever",
            "title": "Congressional Testimony on AI",
            "content": "x" * 1000,
        }
        assert grade_source(s).grade == "A"

    def test_quality_media_long_is_b(self):
        s = {
            "source": "https://newyorker.com/magazine/article",
            "content": "x" * 10000,
        }
        assert grade_source(s).grade == "B"

    def test_minimal_content_is_d(self):
        s = {"source": "https://unknown.com/a", "content": "too short"}
        assert grade_source(s).grade == "D"

    def test_grade_all_writes_back(self):
        sources = [
            {"source": "https://en.wikipedia.org/wiki/X", "content": "x"},
            {"source": "https://unknown.com/long", "content": "a " * 5000},
        ]
        grade_all(sources)
        assert sources[0]["grade"] == "D"
        assert "grade_reason" in sources[0]
        assert sources[1]["grade"] in ("B", "C", "D")
