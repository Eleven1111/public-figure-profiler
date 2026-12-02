"""引文真实性硬校验门禁（v3）：覆盖全部 [Snn] 标签、多源拆分、跨语种识别与特稿二次校验。

核心修复：
  1. 空集阻断：total == 0 时 status = "EMPTY_CITATIONS"，pass_rate = 0.0（根治 0 引证 = 100% 假绿）
  2. 全量 [Snn] 扫描：除带引号直引外，同时扫描无引号行为事实断言（如「2024 年减持 15% [S99]」）
     以及多来源并列 `[S02, S07]` 的每个来源编号存在性
  3. 跨语种引述检测：中文引语指向纯英文原文（或反之）标记为 `translated_paraphrase`
  4. 明确失败引文黑名单：`failed_quotes_blacklist()` 直接注入特稿生成 Prompt
  5. 特稿二次校验：`verify_narrative()` 检查黑名单引文泄漏、分析黑话泄漏与可选 `chinese-nonfiction-style` 正则自检
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# 「引文」[S01] / 「引文」[S01, S02, 2024, 播客]；兼容英文引号
_QUOTED_CITATION_RE = re.compile(
    r"[「\"“]([^「」\"“”]{6,500})[」\"”]\s*\[([^\]]*S\d{2,}[^\]]*)\]"
)

# 任意位置出现的 [Snn] / [S01, S02, 2024]
_ANY_BRACKET_RE = re.compile(r"\[([^\]]*S\d{2,}[^\]]*)\]")
_SID_RE = re.compile(r"\bS\d{2,}\b")
_CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")

_MIN_QUOTE_CHARS = 8
_SHINGLE_K = 6
_VERIFIED_THRESHOLD = 0.7
_PARTIAL_THRESHOLD = 0.4

FORBIDDEN_NARRATIVE_JARGON = (
    "大五人格", "Big Five", "Big5", "开放性维度", "尽责性维度",
    "控制点", "Locus of Control", "内控型", "外控型",
    "nPow", "nAch", "nAff", "BACE", "认知复杂度",
    "操作码", "Operational Code", "ACH 矩阵", "ACH矩阵",
    "竞争假设矩阵", "行动归因", "生成机制", "归因方式",
    "证据分级", "A 级语料", "A级语料", "B 级语料", "B级语料",
    "心理特征卡", "思想源流卡", "条件预测卡", "验证状态",
    "一阶证据", "二阶推断", "三阶假说",
)


@dataclass
class QuoteCheck:
    quote: str
    source_id: str
    coverage: float
    status: str  # verified / partial / unverified / unknown_source / translated_paraphrase
    kind: str = "quote"  # quote | ref


@dataclass
class VerificationReport:
    checks: list[QuoteCheck] = field(default_factory=list)
    ref_checks: list[QuoteCheck] = field(default_factory=list)
    referenced_ids: set[str] = field(default_factory=set)
    corpus_ids: set[str] = field(default_factory=set)

    @property
    def total(self) -> int:
        return len(self.checks)

    @property
    def total_refs(self) -> int:
        return len(self.ref_checks)

    @property
    def total_citations(self) -> int:
        return len(self.checks) + len(self.ref_checks)

    @property
    def unknown_ref_ids(self) -> list[str]:
        return sorted({c.source_id for c in (self.checks + self.ref_checks) if c.status == "unknown_source"})

    def count(self, status: str) -> int:
        return sum(1 for c in self.checks if c.status == status)

    @property
    def gate_status(self) -> str:
        if self.total_citations == 0:
            return "EMPTY_CITATIONS"
        if self.unknown_ref_ids or self.count("unverified") > 0:
            return "FAILED"
        return "PASSED"

    @property
    def pass_rate(self) -> float:
        if self.total_citations == 0:
            return 0.0
        all_items = self.checks + self.ref_checks
        ok = sum(1 for c in all_items if c.status in ("verified", "partial", "translated_paraphrase"))
        return ok / len(all_items)

    def failed_quotes_blacklist(self) -> list[dict]:
        """Return concrete failed/translated quotes that MUST NOT appear in direct quotes in narrative."""
        items: list[dict] = []
        for c in self.checks:
            if c.status in ("unverified", "unknown_source", "translated_paraphrase"):
                items.append({
                    "source_id": c.source_id,
                    "status": c.status,
                    "coverage": round(c.coverage, 2),
                    "quote": c.quote,
                })
        return items

    def failed_quotes_markdown(self) -> str:
        bl = self.failed_quotes_blacklist()
        if not bl and not self.unknown_ref_ids:
            return "无未通过引文。"
        lines = ["以下引文未通过原文核验，特稿中**严禁加引号直引**（仅可删除或改为无引号意译）："]
        for item in bl:
            lines.append(f"- [{item['source_id']}] ({item['status']}, 覆盖率 {item['coverage']:.0%})：「{item['quote'][:120]}」")
        if self.unknown_ref_ids:
            lines.append(f"- 不存在的来源编号（严禁引用）：{', '.join(self.unknown_ref_ids)}")
        return "\n".join(lines)

    def to_markdown(self) -> str:
        lines = [
            "# 引文真实性校验报告",
            "",
            f"- 门禁状态：**{self.gate_status}**",
            f"- 带引号直引总数：{self.total} ｜ 无引号事实引用总数：{self.total_refs} ｜ 总引证数：{self.total_citations}",
            f"- ✅ 已验证（覆盖率 ≥ {_VERIFIED_THRESHOLD:.0%}）：{self.count('verified')}",
            f"- 🟡 部分匹配（{_PARTIAL_THRESHOLD:.0%} – {_VERIFIED_THRESHOLD:.0%}）：{self.count('partial')}",
            f"- 🌐 跨语种意译（建议去引号改意译）：{self.count('translated_paraphrase')}",
            f"- ❌ 未验证（疑似改写或幻觉）：{self.count('unverified')}",
            f"- ⚠️ 来源编号不存在：{len(self.unknown_ref_ids)}（{', '.join(self.unknown_ref_ids) or '无'}）",
            f"- 通过率：{self.pass_rate:.1%}",
            "",
        ]
        if self.gate_status == "EMPTY_CITATIONS":
            lines.append("❌ 未检测到任何 `[Snn]` 引证（EMPTY_CITATIONS），门禁阻断，不得宣称校验通过。")
            return "\n".join(lines) + "\n"

        problems = [
            c for c in (self.checks + self.ref_checks)
            if c.status in ("unverified", "unknown_source", "translated_paraphrase")
        ]
        if problems:
            lines.append("## 需复核/拦截的引证")
            lines.append("")
            for c in problems:
                if c.status == "unknown_source":
                    label = "来源不存在"
                elif c.status == "translated_paraphrase":
                    label = "跨语种引述（请去引号改意译）"
                else:
                    label = f"覆盖率 {c.coverage:.0%}"
                prefix = "无引号引用" if c.kind == "ref" else "直引"
                lines.append(f"- [{c.source_id}] ({prefix}) {label}：「{c.quote[:120]}」")
        else:
            lines.append("全部引证均通过校验。")
        return "\n".join(lines) + "\n"


def _normalize(text: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", text).lower()


def _cjk_ratio(text: str) -> float:
    norm = _normalize(text)
    if not norm:
        return 0.0
    return len(_CJK_RE.findall(norm)) / len(norm)


def _is_cross_language(quote: str, source_content: str) -> bool:
    if not quote or not source_content:
        return False
    q_r = _cjk_ratio(quote)
    s_r = _cjk_ratio(source_content[:8000])
    return (q_r >= 0.5 and s_r <= 0.05) or (q_r <= 0.05 and s_r >= 0.5)


def _shingles(text: str, k: int = _SHINGLE_K) -> set[str]:
    if len(text) < k:
        return {text} if text else set()
    return {text[i : i + k] for i in range(len(text) - k + 1)}


def quote_coverage(quote: str, source_content: str) -> float:
    q = _normalize(quote)
    if len(q) < _MIN_QUOTE_CHARS:
        return 1.0
    q_shingles = _shingles(q)
    if not q_shingles:
        return 0.0
    s_shingles = _shingles(_normalize(source_content))
    hit = sum(1 for sh in q_shingles if sh in s_shingles)
    return hit / len(q_shingles)


def extract_citations(markdown: str) -> list[tuple[str, str]]:
    """提取全部带引号直引，支持多源并列 `[S02, S07]` 拆分。"""
    results: list[tuple[str, str]] = []
    for m in _QUOTED_CITATION_RE.finditer(markdown):
        quote = m.group(1)
        bracket_inner = m.group(2)
        for sid in _SID_RE.findall(bracket_inner):
            results.append((quote, sid))
    return results


def extract_all_references(markdown: str) -> list[tuple[str, str]]:
    """提取正文中所有未绑定到带引号直引的无引号 `[Snn]` 引用及其上下文片段。"""
    quoted_spans = [m.span() for m in _QUOTED_CITATION_RE.finditer(markdown)]

    def _inside_quoted(pos: int) -> bool:
        return any(start <= pos < end for start, end in quoted_spans)

    refs: list[tuple[str, str]] = []
    for m in _ANY_BRACKET_RE.finditer(markdown):
        if _inside_quoted(m.start()):
            continue
        ctx_start = max(0, m.start() - 40)
        ctx = markdown[ctx_start : m.end()].replace("\n", " ").strip()
        for sid in _SID_RE.findall(m.group(1)):
            refs.append((ctx, sid))
    return refs


def verify_report(markdown: str, corpus_sources: list[dict]) -> VerificationReport:
    """对报告全文做硬校验：覆盖带引号直引 + 全部无引号 `[Snn]` 引用。"""
    contents = {s["source_id"]: s.get("content", "") for s in corpus_sources}
    report = VerificationReport(corpus_ids=set(contents.keys()))

    for quote, sid in extract_citations(markdown):
        report.referenced_ids.add(sid)
        if sid not in contents:
            report.checks.append(QuoteCheck(quote, sid, 0.0, "unknown_source", kind="quote"))
            continue
        cov = quote_coverage(quote, contents[sid])
        if cov >= _VERIFIED_THRESHOLD:
            status = "verified"
        elif cov >= _PARTIAL_THRESHOLD:
            status = "partial"
        elif _is_cross_language(quote, contents[sid]):
            status = "translated_paraphrase"
        else:
            status = "unverified"
        report.checks.append(QuoteCheck(quote, sid, cov, status, kind="quote"))

    for ctx, sid in extract_all_references(markdown):
        report.referenced_ids.add(sid)
        if sid not in contents:
            report.ref_checks.append(QuoteCheck(ctx, sid, 0.0, "unknown_source", kind="ref"))
        else:
            report.ref_checks.append(QuoteCheck(ctx, sid, 1.0, "verified", kind="ref"))

    return report


@dataclass
class NarrativeCheckReport:
    jargon_leaks: list[str] = field(default_factory=list)
    blacklisted_quote_leaks: list[str] = field(default_factory=list)
    unknown_source_refs: list[str] = field(default_factory=list)
    style_check_output: str = ""

    @property
    def passed(self) -> bool:
        return not (self.jargon_leaks or self.blacklisted_quote_leaks or self.unknown_source_refs)

    def to_markdown(self) -> str:
        status = "PASSED" if self.passed else "FAILED"
        lines = [
            "# 特稿二次校验报告",
            "",
            f"- 门禁状态：**{status}**",
            f"- 分析术语泄漏：{len(self.jargon_leaks)}（{', '.join(self.jargon_leaks) or '无'}）",
            f"- 黑名单引文泄漏：{len(self.blacklisted_quote_leaks)}",
            f"- 未知来源编号：{len(self.unknown_source_refs)}（{', '.join(self.unknown_source_refs) or '无'}）",
        ]
        if self.blacklisted_quote_leaks:
            lines.append("\n## 泄漏的未核验直引")
            for q in self.blacklisted_quote_leaks:
                lines.append(f"- 「{q[:100]}」")
        if self.style_check_output:
            lines.append("\n## 中文非虚构文风正则自检")
            lines.append("```text\n" + self.style_check_output.strip() + "\n```")
        return "\n".join(lines) + "\n"


def verify_narrative(
    narrative_md: str,
    corpus_sources: list[dict],
    failed_blacklist: list[dict] | None = None,
    run_style_selfcheck: bool = False,
) -> NarrativeCheckReport:
    """对特稿执行二次校验：拦截分析黑话、黑名单直引泄漏、未知 [Snn] 与可选非虚构自检。"""
    # Strip trailing "关于这篇文章" section when scanning for analytical jargon
    body = re.split(r"^##\s*关于这篇文章", narrative_md, maxsplit=1, flags=re.M)[0]
    body_low = body.lower()

    jargon_leaks = [term for term in FORBIDDEN_NARRATIVE_JARGON if term.lower() in body_low]

    # Check if any failed/unverified quote still appears inside direct quotes in narrative
    direct_quotes = re.findall(r"[「\"“]([^「」\"“”]{6,500})[」\"”]", body)
    bl_leaks: list[str] = []
    for item in (failed_blacklist or []):
        bad_q = item.get("quote", "")
        if not bad_q:
            continue
        for dq in direct_quotes:
            if quote_coverage(dq, bad_q) >= 0.65:
                bl_leaks.append(dq)
                break

    # Check any stray [Snn] in narrative
    valid_ids = {s["source_id"] for s in corpus_sources}
    stray_sids = sorted({sid for sid in _SID_RE.findall(narrative_md) if sid not in valid_ids})

    style_out = ""
    if run_style_selfcheck:
        selfcheck = Path.home() / ".gemini/config/plugins/user-skills/skills/chinese-nonfiction-style/scripts/selfcheck.py"
        if selfcheck.exists():
            import tempfile
            with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=True) as tmp:
                tmp.write(narrative_md)
                tmp.flush()
                try:
                    res = subprocess.run(
                        [sys.executable, str(selfcheck), tmp.name],
                        capture_output=True,
                        text=True,
                        timeout=30,
                    )
                    style_out = (res.stdout or "") + (res.stderr or "")
                except Exception as exc:
                    style_out = f"selfcheck error: {exc}"

    return NarrativeCheckReport(
        jargon_leaks=jargon_leaks,
        blacklisted_quote_leaks=bl_leaks,
        unknown_source_refs=stray_sids,
        style_check_output=style_out,
    )


_PSYCH_TRAIT_RE = re.compile(r"特质倾向|性格特质|特质层|核心特质")
_PSYCH_STYLE_RE = re.compile(r"行事风格|压力反应|行为模式|行事层|决策风格")
_PSYCH_EXPLANATION_RE = re.compile(r"心理解释|深层动因|心理机制|心理运作链|心理底座|为何反复")
_PSYCH_AUDIENCE_RE = re.compile(r"受众敏感度|跨受众|不同受众|受众偏移|受众场合")
_PSYCH_DEPTH_RE = re.compile(r"高频隐喻|核心隐喻|自我角色定位|深层张力|心理张力|形成路径|framework:depth|depth\.md")


@dataclass
class PsychologyCheckReport:
    has_trait_layer: bool
    has_style_layer: bool
    has_explanation_layer: bool
    has_audience_sensitivity: bool
    has_depth_representation: bool
    missing_items: list[str]

    @property
    def passed(self) -> bool:
        return not self.missing_items

    def to_markdown(self) -> str:
        status = "PASSED" if self.passed else "FAILED"
        lines = [
            f"## 心理侧写完整性门禁（{status}）",
            f"- 三层心理拆解（特质 / 行事 / 心理解释）："
            f"`trait={self.has_trait_layer}` · `style={self.has_style_layer}` · `explanation={self.has_explanation_layer}`",
            f"- 跨受众敏感度对比：`{self.has_audience_sensitivity}`",
            f"- 深层表征与张力（depth）：`{self.has_depth_representation}`",
        ]
        if self.missing_items:
            lines.append("- **缺失项（Deep 模式阻断）**：")
            for item in self.missing_items:
                lines.append(f"  - {item}")
        return "\n".join(lines) + "\n"


def verify_psychology(markdown: str) -> PsychologyCheckReport:
    """检查 Deep 模式底稿是否完成 core.md §A 三层心理侧写、跨受众敏感度与 depth 深层表征。"""
    has_trait = bool(_PSYCH_TRAIT_RE.search(markdown))
    has_style = bool(_PSYCH_STYLE_RE.search(markdown))
    has_explanation = bool(_PSYCH_EXPLANATION_RE.search(markdown))
    has_audience = bool(_PSYCH_AUDIENCE_RE.search(markdown))
    has_depth = bool(_PSYCH_DEPTH_RE.search(markdown))

    missing: list[str] = []
    if not has_trait:
        missing.append("缺少特质层（特质倾向/核心特质）")
    if not has_style:
        missing.append("缺少行事层（行事风格/压力反应/行为模式）")
    if not has_explanation:
        missing.append("缺少心理解释层（心理解释/深层动因/心理运作链）")
    if not has_audience:
        missing.append("缺少跨受众敏感度对比（受众敏感度/跨受众/不同受众）")
    if not has_depth:
        missing.append("缺少 depth 深层表征（高频隐喻/自我角色定位/深层张力/形成路径）")

    return PsychologyCheckReport(
        has_trait_layer=has_trait,
        has_style_layer=has_style,
        has_explanation_layer=has_explanation,
        has_audience_sensitivity=has_audience,
        has_depth_representation=has_depth,
        missing_items=missing,
    )


def _load_sources_from_pack(pack_path: Path) -> list[dict]:
    pack = json.loads(pack_path.read_text(encoding="utf-8"))
    sources = []
    for s in pack.get("sources", []):
        fp = Path(s["file_path"])
        content = fp.read_text(encoding="utf-8", errors="ignore") if fp.exists() else ""
        sources.append({"source_id": s["source_id"], "content": content})
    return sources


def main() -> int:
    parser = argparse.ArgumentParser(description="Public Figure Profiler v3 Hard Verification Gate")
    parser.add_argument("--report", required=True, help="Path to technical dossier report .md")
    parser.add_argument("--evidence-pack", required=True, help="Path to evidence_pack.json")
    parser.add_argument("--narrative", default="", help="Optional path to .特稿.md")
    parser.add_argument("--style-check", action="store_true", help="Run chinese-nonfiction-style selfcheck.py")
    parser.add_argument(
        "--require-psychology",
        action="store_true",
        help="Enforce Deep-mode psychological profiling completeness gate",
    )
    parser.add_argument("--out", default="", help="Optional path to write verification markdown")
    args = parser.parse_args()

    sources = _load_sources_from_pack(Path(args.evidence_pack))
    report_md = Path(args.report).read_text(encoding="utf-8")
    vrep = verify_report(report_md, sources)
    output_md = vrep.to_markdown()

    failed = vrep.gate_status != "PASSED"
    if args.require_psychology:
        prep = verify_psychology(report_md)
        output_md += "\n---\n\n" + prep.to_markdown()
        if not prep.passed:
            failed = True
    if args.narrative:
        nar_md = Path(args.narrative).read_text(encoding="utf-8")
        nrep = verify_narrative(
            nar_md,
            sources,
            failed_blacklist=vrep.failed_quotes_blacklist(),
            run_style_selfcheck=args.style_check,
        )
        output_md += "\n---\n\n" + nrep.to_markdown()
        if not nrep.passed:
            failed = True

    if args.out:
        Path(args.out).write_text(output_md, encoding="utf-8")
    print(output_md)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
