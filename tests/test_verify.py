"""引文真实性硬校验门禁测试（含 Mutation Check 变异验证）。"""
from agent.analysis.verify import (
    extract_all_references,
    extract_citations,
    quote_coverage,
    verify_narrative,
    verify_psychology,
    verify_report,
)


CORPUS = [
    {
        "source_id": "S01",
        "content": "我认为简单和常识的力量是最重要的，这顿饭对我最大的意义可能让我意识到简单和常识的力量。活着是创业的第一要务。",
    },
    {
        "source_id": "S02",
        "content": "He said the company would focus on long-term value, not quarterly metrics, because real moats take a decade to build.",
    },
]


def test_extract_citations_cn_and_multi_source():
    md = "结论一「简单和常识的力量」[S01, 2016, 博客]，结论二「不存在的引文片段」[S01, S02]。"
    cites = extract_citations(md)
    assert ("简单和常识的力量", "S01") in cites
    assert ("不存在的引文片段", "S01") in cites
    assert ("不存在的引文片段", "S02") in cites


def test_quote_coverage_verbatim_high():
    assert quote_coverage("这顿饭对我最大的意义可能让我意识到简单和常识的力量", CORPUS[0]["content"]) > 0.9


def test_quote_coverage_fabricated_low():
    assert quote_coverage("我们要不惜一切代价赢得这场战争的全面胜利", CORPUS[0]["content"]) < 0.3


def test_quote_coverage_tolerates_punctuation_changes():
    quote = "活着，是创业的第一要务"
    assert quote_coverage(quote, CORPUS[0]["content"]) >= 0.7


def test_verify_report_statuses():
    md = (
        "「活着是创业的第一要务」[S01, 2016, 博客]\n"
        "「彻底虚构的一段从未出现过的引文内容啊」[S01]\n"
        "「任意引文指向不存在的来源编号」[S99]\n"
    )
    report = verify_report(md, CORPUS)
    assert report.total == 3
    assert report.count("verified") == 1
    assert report.count("unverified") == 1
    assert report.count("unknown_source") == 1
    assert report.gate_status == "FAILED"
    assert "S99" in report.to_markdown()
    assert len(report.failed_quotes_blacklist()) == 2


def test_mutation_empty_citations_blocked():
    """Mutation Check 1: 0 citations MUST NOT pass (no false green)."""
    report = verify_report("没有任何引证的报告", CORPUS)
    assert report.total_citations == 0
    assert report.gate_status == "EMPTY_CITATIONS"
    assert report.pass_rate == 0.0
    assert "EMPTY_CITATIONS" in report.to_markdown()


def test_mutation_unquoted_fake_source_blocked():
    """Mutation Check 2: unquoted behavior claim citing non-existent [S99] MUST be blocked."""
    md = "2024 年底他减持了 15% 的股权并辞去董事会职务 [S99]。"
    refs = extract_all_references(md)
    assert len(refs) == 1 and refs[0][1] == "S99"
    report = verify_report(md, CORPUS)
    assert report.gate_status == "FAILED"
    assert "S99" in report.unknown_ref_ids


def test_cross_language_quote_detected():
    md = "「公司将专注于长期价值而不是季度指标」[S02]。"
    report = verify_report(md, CORPUS)
    assert report.count("translated_paraphrase") == 1
    assert len(report.failed_quotes_blacklist()) == 1


def test_verify_narrative_catches_jargon_and_blacklisted_quotes():
    nar = (
        "他是一个典型的内控型决策者，具有很高的 nPow 和认知复杂度。\n"
        "他曾经说：「彻底虚构的一段从未出现过的引文内容啊」。\n"
    )
    bl = [{"source_id": "S01", "status": "unverified", "coverage": 0.0, "quote": "彻底虚构的一段从未出现过的引文内容啊"}]
    nrep = verify_narrative(nar, CORPUS, failed_blacklist=bl)
    assert not nrep.passed
    assert "内控型" in nrep.jargon_leaks
    assert "nPow" in nrep.jargon_leaks
    assert len(nrep.blacklisted_quote_leaks) == 1


def test_verify_psychology_passes_full_three_layer_dossier():
    md = (
        "## 四、性格特质、心理侧写与压力下的真实取舍\n"
        "- **特质倾向**：高审慎、强秩序感与高认知复杂度 [S01]。\n"
        "- **行事风格**：危机时刻先定底线再求共识 [S01]。\n"
        "- **心理解释**：底层存在对失控的防御与道德自洽需求 [S02]。\n"
        "### 跨受众敏感度对比\n"
        "面对同行播客与监管机构时修辞明显偏移 [S02]。\n"
        "### 深层张力与高频隐喻\n"
        "反复使用物理边界隐喻，构成长期深层张力 [S01]。\n"
    )
    prep = verify_psychology(md)
    assert prep.passed
    assert prep.missing_items == []
    assert "PASSED" in prep.to_markdown()


def test_verify_psychology_blocks_business_only_dossier():
    """Guard test: a business/policy-only dossier without explanation/audience/depth MUST FAIL."""
    md = (
        "## 四、性格特质、压力反应与真实取舍\n"
        "2024 年公司调整了商业定价与云厂商合作条款，在监管压力下采取了务实妥协 [S01]。\n"
        "在商业竞争中更重视长期护城河与企业客户留存 [S02]。\n"
    )
    prep = verify_psychology(md)
    assert not prep.passed
    assert not prep.has_explanation_layer
    assert not prep.has_audience_sensitivity
    assert not prep.has_depth_representation
    assert len(prep.missing_items) == 3
    assert "FAILED" in prep.to_markdown()
