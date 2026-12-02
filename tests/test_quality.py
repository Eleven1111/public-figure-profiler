"""Tests for deterministic rule-based quality control (0 LLM tokens)."""
from __future__ import annotations

from agent.acquisition.tools.quality import check_relevance, report_status, score_relevance


def test_check_relevance_multi_mention():
    bio = {"name_variants": ["Sam Altman", "Altman"]}
    text = "Sam Altman discussed AI safety in an interview. Sam Altman said OpenAI will release new models."
    result = check_relevance(text, bio, "Sam Altman")
    assert result["score"] >= 7.0
    assert result["mentions"] >= 2


def test_score_relevance_preserves_first_person_personal_blog():
    """Personal blog / essay should NOT be dropped even if full name appears 0-1 times."""
    text = "I think the pace of AI progress is underestimated. In this essay, I will explain why..."
    result = score_relevance(
        text,
        "Dario Amodei",
        title="Machines of Loving Grace",
        url="https://darioamodei.com/machines-of-loving-grace",
    )
    assert result["score"] >= 9.0
    assert result["is_primary"] is True


def test_score_relevance_preserves_first_person_qa_single_mention():
    text = "问：您如何看待行业竞争？\n答：我认为雷军一直坚持的长期主义很关键。"
    result = score_relevance(text, "雷军", title="专访实录")
    assert result["score"] >= 7.0
    assert result["is_primary"] is True


def test_score_relevance_rejects_unrelated_text():
    text = "Weather forecast for Tokyo tomorrow: sunny with light breeze."
    result = score_relevance(text, "Sam Altman", title="Tokyo Weather")
    assert result["score"] == 0.0
    assert result["mentions"] == 0


def test_report_status_stops_when_sufficient():
    res = report_status({"ab_count": 5, "total": 10, "iteration": 5, "critical_count": 2})
    assert res["should_stop"] is True
    assert res["reason"] == "sufficient"


def test_report_status_waits_for_critical_sources():
    res = report_status({"ab_count": 6, "total": 12, "iteration": 5, "critical_count": 0})
    assert res["should_stop"] is False
    assert res["reason"] == "missing_critical_sources"
