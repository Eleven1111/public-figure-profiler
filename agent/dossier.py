"""人物档案库（v3 双向闭环）：分析前读取旧认知与未结算预测，分析后合并去重并校准。

dossiers/<slug>/
├── dossier.json          # 档案元信息 + 历次分析记录
├── claims.json           # 稳定结论注册表，跨次合并，带变更历史
├── predictions.jsonl     # 可证伪预测台账（统一 high/medium/low 置信度 + 相似情境去重）
└── diffs/diff_<date>.md  # 与上一次分析的结论对比

CLI:
  python -m agent.dossier list --person <name>
  python -m agent.dossier resolve --person <name> --id P001 --outcome hit|miss|void [--note "..."]
  python -m agent.dossier calibration --person <name>
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_DOSSIER_DIR = Path("./dossiers")

_CONF_ORDER = {"low": 0, "medium": 1, "high": 2}


def normalize_confidence(raw: str | None) -> str:
    """统一置信度枚举为 high / medium / low，兼容历史中文键值（如 '高（70%+）'）。"""
    if not raw:
        return "medium"
    s = str(raw).strip().lower()
    if s in _CONF_ORDER:
        return s
    if "高" in s or "high" in s:
        return "high"
    if "低" in s or "low" in s:
        return "low"
    return "medium"


def _slugify(name: str) -> str:
    slug = name.strip().lower()
    slug = re.sub(r"[^\w\s\u4e00-\u9fff]", "", slug)
    slug = re.sub(r"[\s-]+", "_", slug)
    return slug.strip("_")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(path: Path, default):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            return default
    return default


def _dump_json(path: Path, data) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _prediction_shingles(text: str, k: int = 3) -> set[str]:
    norm = re.sub(r"[^\w\u4e00-\u9fff]+", "", (text or "").lower())
    if not norm:
        return set()
    if len(norm) < k:
        return {norm}
    return {norm[i : i + k] for i in range(len(norm) - k + 1)}


def _is_similar_prediction(a: dict, b: dict, threshold: float = 0.55) -> bool:
    """Detect duplicate/near-duplicate predictions across consecutive runs."""
    ta = f"{a.get('scenario', '')} {a.get('behavior', '')}".strip()
    tb = f"{b.get('scenario', '')} {b.get('behavior', '')}".strip()
    if not ta or not tb:
        return False
    sa, sb = _prediction_shingles(ta), _prediction_shingles(tb)
    if not sa or not sb:
        return False
    jaccard = len(sa & sb) / len(sa | sb)
    if jaccard >= threshold:
        return True
    # Also check scenario-only high overlap (>= 0.65)
    sca, scb = _prediction_shingles(a.get("scenario", "")), _prediction_shingles(b.get("scenario", ""))
    if sca and scb and (len(sca & scb) / len(sca | scb)) >= 0.65:
        return True
    return False


# ── 分析前读取（打通双向闭环）──────────────────────────────────────────────────


def load_prior_dossier(
    person: str,
    slug: str = "",
    base_dir: Path = DEFAULT_DOSSIER_DIR,
) -> dict:
    """分析前加载该人物的历史 claims 与 open 状态预测。"""
    target_slug = slug or _slugify(person)
    dossier_dir = base_dir / target_slug
    if not dossier_dir.exists() and person:
        alt = base_dir / person.strip()
        if alt.exists():
            dossier_dir = alt

    if not dossier_dir.exists():
        return {
            "exists": False,
            "dossier_dir": str(dossier_dir),
            "claims": [],
            "open_predictions": [],
            "resolved_count": 0,
        }

    claims = _load_json(dossier_dir / "claims.json", [])
    if isinstance(claims, dict):
        claims = claims.get("claims", [])

    all_preds = _read_ledger(dossier_dir / "predictions.jsonl")
    open_preds = [p for p in all_preds if p.get("status", "open") == "open"]
    resolved_count = len(all_preds) - len(open_preds)

    return {
        "exists": True,
        "dossier_dir": str(dossier_dir),
        "claims": claims,
        "open_predictions": open_preds,
        "resolved_count": resolved_count,
    }


def format_prior_dossier_prompt(prior: dict) -> str:
    """将历史档案格式化为分析 Prompt 注入块，强制触发「历史预测到期复盘与认知修正」。"""
    if not prior or not prior.get("exists"):
        return ""
    claims = prior.get("claims", [])
    open_preds = prior.get("open_predictions", [])
    if not claims and not open_preds:
        return ""

    lines = [
        "## 历史人物档案（自动预读 — 必须对照本次新语料复盘）",
        "",
        "请在本报告中增加 **「历史预测到期复盘与认知修正（Diff）」** 一节："
        "对照新采集事实逐条判定下列待结算预测（`hit / miss / untriggered / insufficient_data`），"
        "说明哪些旧判断被强化、修正或推翻；已在台账中的相似预测勿重复新增。",
        "",
    ]
    if open_preds:
        lines.append(f"### 待结算历史预测（{len(open_preds)} 条）")
        for p in open_preds[:12]:
            conf = normalize_confidence(p.get("confidence"))
            lines.append(
                f"- **{p.get('id', '?')}** ({p.get('run', '')}, {conf}): "
                f"情境「{p.get('scenario', '')}」→ 预测「{p.get('behavior', '')}」"
                f"（时限：{p.get('horizon', '未定')}）"
            )
        lines.append("")
    if claims:
        lines.append(f"### 历史核心结论摘要（前 {min(len(claims), 8)} 条）")
        for c in claims[:8]:
            conf = normalize_confidence(c.get("confidence"))
            lines.append(f"- [{c.get('key', '?')}] ({conf}) {str(c.get('claim', ''))[:160]}")
        lines.append("")
    return "\n".join(lines)


# ── claims 提取与合并 ──────────────────────────────────────────────────────────


_FRAMEWORK_KEYS = {
    "core_profile", "big5", "loc", "cit", "lta",
    "motives", "values_hierarchy", "interests", "dark_triad", "operational_code", "depth",
}


def extract_claims(report_json: dict) -> list[dict]:
    """从报告 JSON 抽取结论条目：支持 v3 极简 Ledger JSON 及 v1/v2 兼容结构。"""
    claims: list[dict] = []

    # v3 极简 Ledger JSON: claims_summary
    for item in report_json.get("claims_summary") or []:
        if isinstance(item, dict) and item.get("key") and item.get("claim"):
            claims.append({
                "key": str(item["key"]),
                "claim": str(item["claim"]),
                "confidence": normalize_confidence(item.get("confidence")),
                "source_ids": item.get("source_ids", []),
            })

    # 兼容 v1/v2 框架结构
    frameworks: dict = dict(report_json.get("frameworks") or {})
    for key in _FRAMEWORK_KEYS:
        if key not in frameworks and isinstance(report_json.get(key), dict):
            frameworks[key] = report_json[key]

    seen_keys = {c["key"] for c in claims}
    for fw_name, fw in frameworks.items():
        if not isinstance(fw, dict):
            continue
        k = f"framework:{fw_name}"
        if k in seen_keys:
            continue
        findings = fw.get("findings") or fw.get("decision_function") or ""
        if not findings:
            findings = json.dumps(
                {fk: fv for fk, fv in fw.items() if fk not in ("source_ids",)},
                ensure_ascii=False,
            )[:600]
        claims.append({
            "key": k,
            "claim": findings,
            "confidence": normalize_confidence(fw.get("confidence")),
            "source_ids": fw.get("source_ids", []),
        })
        seen_keys.add(k)

    mental = report_json.get("integrated_mental_model") or report_json.get("synthesis") or {}
    for key in ("core_drive", "decision_function", "interest_constraints"):
        k = f"synthesis:{key}"
        if mental.get(key) and k not in seen_keys:
            claims.append({
                "key": k,
                "claim": str(mental[key]),
                "confidence": normalize_confidence(report_json.get("overall_confidence")),
                "source_ids": [],
            })
            seen_keys.add(k)

    for c in report_json.get("ach_matrices") or report_json.get("contradictions") or []:
        if not isinstance(c, dict):
            continue
        topic = c.get("tension") or c.get("topic", "")
        if topic:
            k = f"contradiction:{topic[:60]}"
            if k in seen_keys:
                continue
            selected = next((h for h in c.get("hypotheses", []) if h.get("selected")), None)
            claim = selected.get("label", "") if selected else c.get("interpretation", "")
            claims.append({
                "key": k,
                "claim": claim,
                "confidence": normalize_confidence(c.get("confidence")),
                "source_ids": c.get("source_ids", []),
            })
            seen_keys.add(k)
    return claims


def merge_claims(
    existing: list[dict], new_claims: list[dict], date_str: str
) -> tuple[list[dict], list[str]]:
    """合并新结论进注册表，返回 (merged, diff_lines)。"""
    by_key = {c["key"]: c for c in existing}
    diff_lines: list[str] = []

    for nc in new_claims:
        key = nc["key"]
        nc_conf = normalize_confidence(nc.get("confidence"))
        old = by_key.get(key)
        if old is None:
            by_key[key] = {
                **nc,
                "confidence": nc_conf,
                "first_seen": date_str,
                "last_confirmed": date_str,
                "status": "active",
                "history": [],
            }
            diff_lines.append(f"+ 新增 [{key}]：{nc['claim'][:120]}")
            continue

        changed = False
        old_conf_str = normalize_confidence(old.get("confidence"))
        old_conf = _CONF_ORDER[old_conf_str]
        new_conf = _CONF_ORDER[nc_conf]
        if nc["claim"].strip() != old["claim"].strip():
            diff_lines.append(
                f"~ 修订 [{key}]：\n    旧：{old['claim'][:120]}\n    新：{nc['claim'][:120]}"
            )
            changed = True
        elif new_conf > old_conf:
            diff_lines.append(f"↑ 强化 [{key}]：置信度 {old_conf_str} → {nc_conf}")
            changed = True
        elif new_conf < old_conf:
            diff_lines.append(f"↓ 削弱 [{key}]：置信度 {old_conf_str} → {nc_conf}")
            changed = True

        if changed:
            old.setdefault("history", []).append({
                "date": old["last_confirmed"],
                "claim": old["claim"],
                "confidence": old_conf_str,
            })
            old["claim"] = nc["claim"]
            old["confidence"] = nc_conf
        else:
            old["confidence"] = old_conf_str
        old["last_confirmed"] = date_str
        old["source_ids"] = nc.get("source_ids", old.get("source_ids", []))

    stale = [k for k in by_key if k not in {c["key"] for c in new_claims}]
    for k in stale:
        if by_key[k].get("status") == "active":
            diff_lines.append(f"? 本次未覆盖 [{k}]（保留，未确认）")

    return list(by_key.values()), diff_lines


# ── 预测台账 ──────────────────────────────────────────────────────────────────


def extract_predictions(report_json: dict) -> list[dict]:
    raw = report_json.get("falsifiable_predictions")
    if raw:
        normalized = []
        for p in raw:
            if not isinstance(p, dict):
                continue
            normalized.append({
                "scenario": p.get("trigger") or p.get("scenario", ""),
                "behavior": p.get("predicted_behavior") or p.get("behavior", ""),
                "horizon": p.get("time_horizon") or p.get("horizon", ""),
                "confidence": normalize_confidence(p.get("confidence")),
                "based_on": p.get("source_ids") or p.get("based_on", []),
                "falsification_condition": p.get("falsification_condition", ""),
            })
        return normalized
    synthesis = report_json.get("synthesis") or {}
    return [
        {**p, "confidence": normalize_confidence(p.get("confidence"))}
        for p in (synthesis.get("top_predictions") or [])
        if isinstance(p, dict)
    ]


def append_predictions(
    ledger_path: Path, predictions: list[dict], date_str: str
) -> int:
    """落库新预测：统一置信度枚举，并对已有 open 预测做相似情境去重。"""
    existing = _read_ledger(ledger_path)
    open_existing = [e for e in existing if e.get("status", "open") == "open"]
    next_idx = len(existing) + 1
    added = 0
    changed_existing = False

    for p in predictions:
        norm_p = {
            "scenario": p.get("scenario", ""),
            "behavior": p.get("behavior", ""),
            "horizon": p.get("horizon", ""),
            "confidence": normalize_confidence(p.get("confidence")),
            "based_on": p.get("based_on", []),
            "falsification_condition": p.get("falsification_condition", ""),
        }
        dup = next((e for e in open_existing if _is_similar_prediction(e, norm_p)), None)
        if dup is not None:
            # 归并更新最近确认日期与来源，而非盲目追加重复条目
            dup["last_confirmed"] = date_str
            dup["confidence"] = norm_p["confidence"]
            changed_existing = True
            continue

        entry = {
            "id": f"P{next_idx:03d}",
            "run": date_str,
            **norm_p,
            "created": _now(),
            "status": "open",
        }
        existing.append(entry)
        open_existing.append(entry)
        next_idx += 1
        added += 1

    if added > 0 or changed_existing:
        _write_ledger(ledger_path, existing)
    return added


def _read_ledger(ledger_path: Path) -> list[dict]:
    if not ledger_path.exists():
        return []
    entries = []
    for line in ledger_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def _write_ledger(ledger_path: Path, entries: list[dict]) -> None:
    with ledger_path.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def resolve_prediction(
    dossier_dir: Path, pred_id: str, outcome: str, note: str = ""
) -> dict:
    if outcome not in ("hit", "miss", "void"):
        raise ValueError("outcome 必须是 hit / miss / void")
    ledger_path = dossier_dir / "predictions.jsonl"
    entries = _read_ledger(ledger_path)
    target = next((e for e in entries if e["id"] == pred_id), None)
    if target is None:
        raise ValueError(f"未找到预测 {pred_id}")
    target["status"] = outcome
    target["resolved_at"] = _now()
    if note:
        target["resolution_note"] = note
    _write_ledger(ledger_path, entries)
    return target


def calibration_stats(dossier_dir: Path) -> dict:
    """按标准化置信度（high/medium/low）统计预测命中率。"""
    entries = _read_ledger(dossier_dir / "predictions.jsonl")
    stats: dict[str, dict[str, int]] = {}
    for e in entries:
        conf = normalize_confidence(e.get("confidence"))
        bucket = stats.setdefault(conf, {"open": 0, "hit": 0, "miss": 0, "void": 0})
        st = e.get("status", "open")
        bucket[st] = bucket.get(st, 0) + 1
    result: dict = {"by_confidence": stats, "total": len(entries)}
    for conf, b in stats.items():
        resolved = b["hit"] + b["miss"]
        result.setdefault("hit_rate", {})[conf] = (
            b["hit"] / resolved if resolved else None
        )
    return result


# ── 主入口 ────────────────────────────────────────────────────────────────────


def update_dossier(
    person: str,
    slug: str,
    report_json: dict,
    date_str: str,
    backend_suffix: str = "",
    base_dir: Path = DEFAULT_DOSSIER_DIR,
) -> Path:
    """分析完成后调用：结算旧预测、合并 claims、去重落库新预测、生成 diff。"""
    dossier_dir = base_dir / slug
    (dossier_dir / "diffs").mkdir(parents=True, exist_ok=True)

    meta_path = dossier_dir / "dossier.json"
    meta = _load_json(meta_path, {"person": person, "slug": slug, "created": _now(), "runs": []})
    meta["updated"] = _now()
    meta["runs"].append({
        "date": date_str,
        "backend": backend_suffix or "default",
        "mode": report_json.get("mode", ""),
        "frameworks": report_json.get("frameworks_enabled", []),
    })
    _dump_json(meta_path, meta)

    # 若报告 JSON 含 prior_prediction_reviews，自动结算对应旧预测
    for rev in report_json.get("prior_prediction_reviews") or []:
        if not isinstance(rev, dict):
            continue
        pid = rev.get("id", "")
        outcome = rev.get("status", "")
        if pid and outcome in ("hit", "miss", "void"):
            try:
                resolve_prediction(dossier_dir, pid, outcome, rev.get("evidence", ""))
            except ValueError:
                pass

    claims_path = dossier_dir / "claims.json"
    existing = _load_json(claims_path, [])
    is_first_run = not existing
    merged, diff_lines = merge_claims(existing, extract_claims(report_json), date_str)
    _dump_json(claims_path, merged)

    n_preds = append_predictions(
        dossier_dir / "predictions.jsonl", extract_predictions(report_json), date_str
    )

    if not is_first_run:
        diff_md = [
            f"# {person} 结论变更 — {date_str}",
            "",
            f"> 本次新增预测入账：{n_preds} 条（相似预测已归并去重）",
            "",
        ]
        diff_md.extend(diff_lines if diff_lines else ["（与上次分析无结论变化）"])
        (dossier_dir / "diffs" / f"diff_{date_str}.md").write_text(
            "\n".join(diff_md) + "\n", encoding="utf-8"
        )

    return dossier_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="人物档案库 CLI (v3)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="列出档案的 claims 与预测")
    p_list.add_argument("--person", required=True)
    p_list.add_argument("--dossier-dir", default=str(DEFAULT_DOSSIER_DIR))

    p_resolve = sub.add_parser("resolve", help="判定一条预测的结果")
    p_resolve.add_argument("--person", required=True)
    p_resolve.add_argument("--id", required=True)
    p_resolve.add_argument("--outcome", required=True, choices=["hit", "miss", "void"])
    p_resolve.add_argument("--note", default="")
    p_resolve.add_argument("--dossier-dir", default=str(DEFAULT_DOSSIER_DIR))

    p_cal = sub.add_parser("calibration", help="按置信度统计预测命中率")
    p_cal.add_argument("--person", required=True)
    p_cal.add_argument("--dossier-dir", default=str(DEFAULT_DOSSIER_DIR))

    p_upd = sub.add_parser("update", help="从报告 JSON 或含 JSON 块的 Markdown 更新档案")
    p_upd.add_argument("--person", required=True)
    p_upd.add_argument("--input", required=True, help="Path to .json or .md report containing ledger JSON")
    p_upd.add_argument("--dossier-dir", default=str(DEFAULT_DOSSIER_DIR))

    args = parser.parse_args()
    base = Path(args.dossier_dir)
    slug = _slugify(args.person)

    if args.cmd == "update":
        raw_text = Path(args.input).read_text(encoding="utf-8")
        if args.input.endswith(".json"):
            data = json.loads(raw_text)
        else:
            matches = re.findall(r"```json\s*(\{.*?\})\s*```", raw_text, re.S)
            if not matches:
                print("未在报告中找到 ```json Ledger 代码块", file=sys.stderr)
                sys.exit(1)
            data = json.loads(matches[-1])
        date_str = datetime.now().strftime("%Y%m%d_%H%M")
        d = update_dossier(args.person, slug, data, date_str, backend_suffix="skill", base_dir=base)
        print(f"✓ 已更新档案: {d}")
        return

    dossier_dir = base / slug
    if not dossier_dir.exists():
        alt = base / args.person.strip()
        dossier_dir = alt if alt.exists() else dossier_dir
    if not dossier_dir.exists():
        print(f"档案不存在: {dossier_dir}", file=sys.stderr)
        sys.exit(1)

    if args.cmd == "list":
        claims = _load_json(dossier_dir / "claims.json", [])
        preds = _read_ledger(dossier_dir / "predictions.jsonl")
        print(f"## Claims ({len(claims)})")
        for c in claims:
            print(f"- [{c['key']}] ({normalize_confidence(c.get('confidence'))}, {c.get('status')}) {c['claim'][:100]}")
        print(f"\n## Predictions ({len(preds)})")
        for p in preds:
            print(
                f"- {p['id']} [{p['status']}] ({normalize_confidence(p.get('confidence'))}) "
                f"{p.get('scenario','')[:60]} → {p.get('behavior','')[:60]}"
            )
    elif args.cmd == "resolve":
        entry = resolve_prediction(dossier_dir, args.id, args.outcome, args.note)
        print(f"✓ {entry['id']} → {entry['status']}")
    elif args.cmd == "calibration":
        print(json.dumps(calibration_stats(dossier_dir), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
