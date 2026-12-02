#!/usr/bin/env python3
"""Public Figure Profiler v3 — 纯脚本薄传感器（0 LLM Token 消耗）。

按「三条证据线」确定性并发采集公开语料：
  - Track 1 (actions): 现状、公告、人事/股权/诉讼/监管与近期关键行动
  - Track 2 (interviews): 本人长访谈、YouTube 字幕、播客原稿、博客与 X 长帖
  - Track 3 (critics_lineage): 批评质疑、反例争议与明确提及的思想源流/书籍/导师

接入本机现成工具链：
  - `defuddle` (主) + `trafilatura` (备) 正文提取
  - `yt-dlp` + `youtube-transcript-api 1.2+` (`fetch()`) YouTube 字幕
  - `xreach` X/Twitter 时间线（指定 `--x-handle` 时）
  - Tavily / DuckDuckGo 网页检索
  - 自动预读 `dossiers/<slug>/` 历史认知与未结算预测
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# Allow running directly via `python scripts/collect_evidence.py`
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent.acquisition.tools.quality import score_relevance
from agent.acquisition.tools.search import _search
from agent.acquisition.tools.youtube import search_youtube
from agent.corpus.dedupe import canonical_url, dedupe_sources, independent_ab_count, mark_syndication
from agent.corpus.grader import classify_stance, grade_all, length_units


def _load_env() -> None:
    """Load key=value pairs from repo `.env` without requiring python-dotenv."""
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _slugify(name: str) -> str:
    s = re.sub(r"\s+", "_", name.strip())
    s = re.sub(r"[^\w\u4e00-\u9fff-]", "", s)
    return s.lower() or "person"


def _detect_langs(person: str, lang_arg: str) -> list[str]:
    if lang_arg and lang_arg != "auto":
        return [x.strip().lower() for x in lang_arg.split(",") if x.strip()]
    has_cjk = bool(re.search(r"[\u4e00-\u9fff]", person))
    return ["zh", "en"] if has_cjk else ["en"]


def _extract_with_defuddle(url: str, timeout: int = 20) -> str:
    """Use local `defuddle parse <url> --md` to extract clean Markdown."""
    if not url or not shutil.which("defuddle"):
        return ""
    try:
        res = subprocess.run(
            ["defuddle", "parse", url, "--md"],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if res.returncode == 0 and len(res.stdout.strip()) >= 300:
            return res.stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        pass
    return ""


def _extract_with_trafilatura(url: str) -> str:
    """Fallback clean text extractor via trafilatura."""
    if not url:
        return ""
    try:
        import trafilatura
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            text = trafilatura.extract(downloaded, include_comments=False, favor_recall=True)
            if text and len(text.strip()) >= 300:
                return text.strip()
    except Exception:
        pass
    return ""


def _enrich_fulltext(item: dict) -> dict:
    """Upgrade thin search snippets to full clean Markdown via defuddle -> trafilatura."""
    url = item.get("url", "")
    content = item.get("content", "") or ""
    if not url or url.startswith("local://") or "youtube.com" in url or "youtu.be" in url:
        return item
    if len(content) >= 2000:
        return item

    extracted = _extract_with_defuddle(url) or _extract_with_trafilatura(url)
    if len(extracted) > len(content):
        return {**item, "content": extracted}
    return item


def _fetch_x_timeline(handle: str, count: int = 15) -> list[dict]:
    """Fetch recent tweets / threads via local `xreach` CLI when handle is provided."""
    if not handle or not shutil.which("xreach"):
        return []
    clean_handle = handle.lstrip("@")
    try:
        res = subprocess.run(
            ["xreach", "tweets", clean_handle, "-n", str(count), "--json"],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return []
        data = json.loads(res.stdout)
        tweets = data if isinstance(data, list) else data.get("tweets", data.get("items", []))
        if not tweets:
            return []
        lines = []
        for tw in tweets:
            text = tw.get("text") or tw.get("full_text") or ""
            created = tw.get("created_at") or tw.get("date") or ""
            if text:
                lines.append(f"[{created}] {text}")
        if not lines:
            return []
        return [{
            "url": f"https://x.com/{clean_handle}",
            "title": f"@{clean_handle} X/Twitter 近期公开发言合集 ({len(lines)} 条)",
            "content": "\n\n".join(lines),
            "published_date": datetime.now().strftime("%Y-%m-%d"),
            "track": "interviews",
            "platform": "x",
        }]
    except Exception:
        return []


def _load_local_corpus(paths_arg: str) -> list[dict]:
    if not paths_arg:
        return []
    items: list[dict] = []
    for raw in paths_arg.split(","):
        p = Path(raw.strip()).expanduser()
        if not p.exists():
            continue
        files = [p] if p.is_file() else sorted(f for f in p.rglob("*") if f.is_file())
        for f in files:
            if f.suffix.lower() not in {".txt", ".md", ".json", ".srt", ".vtt"}:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore").strip()
            if not text:
                continue
            items.append({
                "url": f"local://{f.name}",
                "title": f.stem,
                "content": text,
                "published_date": "",
                "track": "interviews",
                "platform": "local",
                "grade": "A",
            })
    return items


def _build_queries(person: str, role: str, langs: list[str], mode: str) -> list[tuple[str, str, int]]:
    """Return list of (track, query, max_results) for the 3 deterministic tracks."""
    year = datetime.now().year
    ctx = f" {role}" if role else ""
    queries: list[tuple[str, str, int]] = []
    per_q = 4 if mode == "deep" else 2

    if "zh" in langs:
        queries.extend([
            ("actions", f'"{person}"{ctx} {year} OR {year - 1} 最新 决策 股权 融资 人事 公告', per_q),
            ("interviews", f'"{person}" 访谈全文 OR 完整对话 OR 晚点 OR 张小珺 OR 播客', per_q),
            ("interviews", f'"{person}" 内部信 OR 公开信 OR 演讲全文', max(2, per_q - 1)),
            ("critics_lineage", f'"{person}" 争议 OR 质疑 OR 诉讼 OR 离职员工 OR 失败', per_q),
            ("critics_lineage", f'"{person}" 推荐的书 OR 影响最深 OR 导师 OR 思想', max(2, per_q - 1)),
        ])

    if "en" in langs:
        queries.extend([
            ("actions", f'"{person}"{ctx} {year} OR {year - 1} decision announcement board governance', per_q),
            ("interviews", f'"{person}" podcast transcript OR "full interview" OR Dwarkesh OR "Lex Fridman"', per_q),
            ("interviews", f'"{person}" essay OR "open letter" OR blog', max(2, per_q - 1)),
            ("critics_lineage", f'"{person}" criticism OR controversy OR lawsuit OR "former employees"', per_q),
            ("critics_lineage", f'"{person}" books influenced OR mentor OR intellectual influence', max(2, per_q - 1)),
        ])

    return queries


def _load_prior_dossier(dossier_dir: Path, person: str) -> dict:
    """Pre-read existing dossier claims & open predictions for longitudinal diff."""
    slug_dir = dossier_dir / _slugify(person)
    if not slug_dir.exists():
        # Also try exact person name directory (legacy dossiers use raw Chinese name)
        alt = dossier_dir / person.strip()
        slug_dir = alt if alt.exists() else slug_dir

    result = {
        "exists": False,
        "dossier_path": str(slug_dir),
        "claims": [],
        "open_predictions": [],
        "resolved_predictions_count": 0,
    }
    if not slug_dir.exists():
        return result

    result["exists"] = True
    claims_file = slug_dir / "claims.json"
    if claims_file.exists():
        try:
            raw = json.loads(claims_file.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                result["claims"] = raw[:20]
            elif isinstance(raw, dict):
                result["claims"] = raw.get("claims", [])[:20]
        except Exception:
            pass

    pred_file = slug_dir / "predictions.jsonl"
    if pred_file.exists():
        open_preds = []
        resolved = 0
        for line in pred_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                p = json.loads(line)
            except json.JSONDecodeError:
                continue
            if p.get("status", "open") == "open":
                open_preds.append(p)
            else:
                resolved += 1
        result["open_predictions"] = open_preds
        result["resolved_predictions_count"] = resolved

    return result


def collect_evidence(
    person: str,
    *,
    aliases: list[str] | None = None,
    role: str = "",
    langs: list[str] | None = None,
    mode: str = "deep",
    x_handle: str = "",
    local_corpus: str = "",
    dossier_dir: Path | None = None,
    output_dir: Path | None = None,
    max_sources: int | None = None,
    skip_youtube: bool = False,
) -> dict:
    """Run deterministic 3-track collection and write evidence_pack.json + numbered texts."""
    _load_env()
    langs = langs or _detect_langs(person, "auto")
    max_sources = max_sources or (24 if mode == "deep" else 10)
    dossier_dir = dossier_dir or (REPO_ROOT / "dossiers")
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    output_dir = output_dir or (REPO_ROOT / "artifacts" / f"{_slugify(person)}_{ts}")
    sources_dir = output_dir / "sources"
    sources_dir.mkdir(parents=True, exist_ok=True)

    bio = {"name_variants": [person] + (aliases or [])}
    raw_items: list[dict] = _load_local_corpus(local_corpus)
    queries = _build_queries(person, role, langs, mode)

    # Concurrent deterministic collection across web search, YouTube, and X
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        web_futs = {
            pool.submit(_search, q, limit): (track, q)
            for track, q, limit in queries
        }
        yt_fut = None
        if not skip_youtube:
            yt_q = f"{person} interview OR podcast" if "en" in langs else f"{person} 访谈 OR 专访"
            yt_fut = pool.submit(search_youtube, yt_q, 4 if mode == "deep" else 2)
        x_fut = pool.submit(_fetch_x_timeline, x_handle) if x_handle else None

        for fut, (track, _) in web_futs.items():
            try:
                for r in fut.result():
                    raw_items.append({
                        "url": r.get("url", ""),
                        "title": r.get("title", ""),
                        "content": r.get("content", ""),
                        "published_date": r.get("published_date", ""),
                        "track": track,
                        "platform": "web",
                    })
            except Exception as exc:
                print(f"[collect] web search error: {exc}", file=sys.stderr)

        if yt_fut is not None:
            try:
                for yt in yt_fut.result():
                    if yt.get("content"):
                        raw_items.append({
                            **yt,
                            "track": "interviews",
                            "platform": "youtube",
                        })
            except Exception as exc:
                print(f"[collect] youtube error: {exc}", file=sys.stderr)

        if x_fut is not None:
            try:
                raw_items.extend(x_fut.result())
            except Exception as exc:
                print(f"[collect] xreach error: {exc}", file=sys.stderr)

    # Pre-dedupe by canonical URL before expensive full-text extraction
    pre_seen: set[str] = set()
    url_deduped: list[dict] = []
    pre_dup_count = 0
    for item in raw_items:
        cu = canonical_url(item.get("url", ""))
        if cu and cu in pre_seen:
            pre_dup_count += 1
            continue
        if cu:
            pre_seen.add(cu)
        url_deduped.append(item)

    # Concurrent full-text enrichment via defuddle / trafilatura
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        enriched = list(pool.map(_enrich_fulltext, url_deduped))

    # Rule-based relevance filter (0 LLM tokens)
    relevant: list[dict] = []
    dropped_irrelevant = 0
    for item in enriched:
        if item.get("platform") == "local":
            relevant.append(item)
            continue
        rel = score_relevance(
            text=item.get("content", ""),
            person_name=person,
            title=item.get("title", ""),
            url=item.get("url", ""),
            bio=bio,
        )
        if rel["score"] >= 6.0 and len((item.get("content") or "").strip()) >= 120:
            item["relevance_score"] = rel["score"]
            item["relevance_reason"] = rel["reason"]
            relevant.append(item)
        else:
            dropped_irrelevant += 1

    # Full 3-stage dedupe (canonical URL + content hash + Shingle Jaccard)
    before_dedupe = len(relevant)
    deduped = dedupe_sources(relevant, jaccard_threshold=0.75)
    dropped_dup_total = pre_dup_count + (before_dedupe - len(deduped))

    # Grade, stance, length_units, sort, cap, number, syndication
    grade_all(deduped)
    for s in deduped:
        s["stance"] = classify_stance(s.get("content", ""), s.get("title", ""))

    grade_rank = {"A": 0, "B": 1, "C": 2, "D": 3}
    deduped.sort(key=lambda s: (grade_rank.get(s.get("grade", "D"), 3), -s.get("length_units", 0)))
    selected = deduped[:max_sources]

    for idx, s in enumerate(selected, start=1):
        s["source_id"] = f"S{idx:02d}"
    mark_syndication(selected)

    # Persist numbered full-text source files
    manifest_sources: list[dict] = []
    for s in selected:
        sid = s["source_id"]
        fpath = sources_dir / f"{sid}.txt"
        header = (
            f"# [{sid}] {s.get('title', '')}\n"
            f"- URL: {s.get('url', '')}\n"
            f"- Track: {s.get('track', '')} | Grade: {s.get('grade', '')} | "
            f"Stance: {s.get('stance', '')} | LengthUnits: {s.get('length_units', 0)} | "
            f"IndependentID: {s.get('independent_id', '')}\n"
            f"- Date: {s.get('published_date', '')}\n\n"
        )
        fpath.write_text(header + (s.get("content") or ""), encoding="utf-8")
        manifest_sources.append({
            "source_id": sid,
            "title": s.get("title", ""),
            "url": s.get("url", ""),
            "platform": s.get("platform", "web"),
            "track": s.get("track", ""),
            "grade": s.get("grade", "D"),
            "grade_reason": s.get("grade_reason", ""),
            "stance": s.get("stance", "neutral"),
            "length_units": s.get("length_units", 0),
            "independent_id": s.get("independent_id", ""),
            "syndication_of": s.get("syndication_of", ""),
            "published_date": s.get("published_date", ""),
            "file_path": str(fpath),
        })

    prior_dossier = _load_prior_dossier(dossier_dir, person)
    stats = _compute_stats(selected, dropped_dup_total, dropped_irrelevant, prior_dossier)
    health_md = _format_health_check(person, output_dir, stats, manifest_sources)
    (output_dir / "health_check.md").write_text(health_md, encoding="utf-8")

    pack = {
        "schema_version": "3.0",
        "person": person,
        "aliases": aliases or [],
        "role": role,
        "mode": mode,
        "collected_at": datetime.now().isoformat(timespec="seconds"),
        "output_dir": str(output_dir),
        "stats": stats,
        "prior_dossier": prior_dossier,
        "sources": manifest_sources,
    }
    (output_dir / "evidence_pack.json").write_text(
        json.dumps(pack, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return pack


def _compute_stats(
    selected: list[dict],
    dropped_dup_total: int,
    dropped_irrelevant: int,
    prior_dossier: dict,
) -> dict:
    tracks = {"actions": 0, "interviews": 0, "critics_lineage": 0}
    grades = {"A": 0, "B": 0, "C": 0, "D": 0}
    stances = {"first_person": 0, "critical": 0, "neutral": 0}
    platforms: dict[str, int] = {}

    for s in selected:
        t = s.get("track", "actions")
        tracks[t] = tracks.get(t, 0) + 1
        g = s.get("grade", "D")
        grades[g] = grades.get(g, 0) + 1
        st = s.get("stance", "neutral")
        stances[st] = stances.get(st, 0) + 1
        pl = s.get("platform", "web")
        platforms[pl] = platforms.get(pl, 0) + 1

    ind_ab = independent_ab_count(selected)
    gaps: list[str] = []
    if grades["A"] < 2:
        gaps.append(f"A 级长访谈不足（当前 {grades['A']} 篇，建议 >= 2 篇）")
    if tracks["actions"] < 2:
        gaps.append("Track 1 近期行动/公告偏少")
    if stances["critical"] < 1:
        gaps.append("缺少批评/反例来源（critical == 0）")

    return {
        "total_sources": len(selected),
        "independent_ab_count": ind_ab,
        "grades": grades,
        "tracks": tracks,
        "stances": stances,
        "platforms": platforms,
        "dropped_duplicates": dropped_dup_total,
        "dropped_irrelevant": dropped_irrelevant,
        "prior_open_predictions": len(prior_dossier.get("open_predictions", [])),
        "gaps": gaps,
    }


def _format_health_check(
    person: str,
    output_dir: Path,
    stats: dict,
    sources: list[dict],
) -> str:
    g = stats["grades"]
    t = stats["tracks"]
    st = stats["stances"]
    gap_str = "；".join(stats["gaps"]) if stats["gaps"] else "无明显缺口"
    top_preview = ", ".join(
        f"{s['source_id']}({s['grade']}/{s['length_units']}u)" for s in sources[:5]
    )
    lines = [
        f"## 三线语料覆盖体检单 — {person}",
        f"- 证据包目录: `{output_dir}` (0 LLM Token)",
        f"- 总条数: {stats['total_sources']}（去重剔除 {stats['dropped_duplicates']} 条，无关过滤 {stats['dropped_irrelevant']} 条）",
        f"- 等级分布: A={g['A']} / B={g['B']} / C={g['C']} / D={g['D']} ｜ 独立 A/B={stats['independent_ab_count']}",
        f"- 三线分布: 行动={t['actions']} ｜ 一手访谈={t['interviews']} ｜ 批评与源流={t['critics_lineage']}",
        f"- 立场分布: first_person={st['first_person']} ｜ critical={st['critical']} ｜ neutral={st['neutral']}",
        f"- 渠道分布: {stats['platforms']}",
        f"- 历史档案待结算预测: {stats['prior_open_predictions']} 条",
        f"- Top 语料: {top_preview or '无'}",
        f"- 缺口告警: {gap_str}",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Public Figure Profiler v3 Thin Sensor Collector (0 LLM Tokens)")
    parser.add_argument("--person", required=True, help="Target person name")
    parser.add_argument("--aliases", default="", help="Comma-separated aliases")
    parser.add_argument("--role", default="", help="Role/org disambiguation hint")
    parser.add_argument("--lang", default="auto", help="auto | zh | en | zh,en")
    parser.add_argument("--mode", choices=["deep", "quick"], default="deep")
    parser.add_argument("--x-handle", default="", help="Optional X/Twitter handle for xreach")
    parser.add_argument("--local-corpus", default="", help="Comma-separated local files or dirs")
    parser.add_argument("--dossier-dir", default=str(REPO_ROOT / "dossiers"))
    parser.add_argument("--output-dir", default="")
    parser.add_argument("--max-sources", type=int, default=0)
    parser.add_argument("--skip-youtube", action="store_true")
    args = parser.parse_args()

    aliases = [a.strip() for a in args.aliases.split(",") if a.strip()]
    out_dir = Path(args.output_dir) if args.output_dir else None
    pack = collect_evidence(
        person=args.person,
        aliases=aliases,
        role=args.role,
        langs=_detect_langs(args.person, args.lang),
        mode=args.mode,
        x_handle=args.x_handle,
        local_corpus=args.local_corpus,
        dossier_dir=Path(args.dossier_dir),
        output_dir=out_dir,
        max_sources=args.max_sources or None,
        skip_youtube=args.skip_youtube,
    )
    health_path = Path(pack["output_dir"]) / "health_check.md"
    print(health_path.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
