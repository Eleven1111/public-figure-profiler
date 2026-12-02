# AGENTS.md — public-figure-profiler (v3)

## Scope & Architecture
- Host-native thin-sensor profiler: zero-token three-track evidence collector (`scripts/collect_evidence.py`) + Core v3 (`references/frameworks/core.md` + `depth.md` default in Deep mode) + hard citation/psychology verifier (`agent/analysis/verify.py`) + bidirectional dossier store (`agent/dossier.py`). Full workflow: `SKILL.md`.

## Commands
```bash
# Tests
.venv/bin/python -m pytest -q

# Standard 3-step pipeline
.venv/bin/python scripts/collect_evidence.py --person "<name>" --mode deep
.venv/bin/python -m agent.analysis.verify --report <draft.md> --evidence-pack <evidence_pack.json> --require-psychology
.venv/bin/python -m agent.dossier update --person "<name>" --input <draft.md>
```

## Hard Boundaries
- Public repo: never commit `.env`, API keys, `docs/superpowers/`, personal dossiers, or local home paths.
- Never hardcode model IDs (batch backend uses `PROFILER_MODEL` env var).
- Zero-citation reports must fail closed (`EMPTY_CITATIONS`); Deep reports require `--require-psychology`.
