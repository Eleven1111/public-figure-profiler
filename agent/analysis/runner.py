"""Run analysis via optional batch backends (Codex CLI / Claude CLI / OpenAI-compatible SDK).

v3 changes:
- Zero hardcoded model IDs (all defaults read from env vars `PROFILER_MODEL` /
  `PROFILER_CLAUDE_MODEL` / `PROFILER_CODEX_MODEL`; if unset, the backend uses its own default).
- Resolves Codex via `/opt/homebrew/bin/codex` first, then PATH.
- Adds `openai` (OpenAI-compatible / Gemini OpenAI endpoint) SDK backend with true
  `system` / `user` message separation via `split_prompt_messages`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Literal

from .prompt import split_prompt_messages


AnalysisBackend = Literal["claude", "codex", "openai"]


def _resolve_codex_bin() -> str:
    homebrew = Path("/opt/homebrew/bin/codex")
    if homebrew.exists() and os.access(homebrew, os.X_OK):
        return str(homebrew)
    return shutil.which("codex") or "codex"


def run_backend(
    prompt_text: str,
    backend: AnalysisBackend = "codex",
    model: str | None = None,
) -> str:
    """Run an analysis backend and return its raw text output."""
    if backend == "claude":
        effective = model or os.environ.get("PROFILER_CLAUDE_MODEL") or os.environ.get("PROFILER_MODEL")
        return _run_claude(prompt_text, effective)
    if backend == "codex":
        effective = model or os.environ.get("PROFILER_CODEX_MODEL") or os.environ.get("PROFILER_MODEL")
        return _run_codex(prompt_text, effective)
    if backend == "openai":
        effective = model or os.environ.get("PROFILER_MODEL")
        return _run_openai_sdk(prompt_text, effective)
    raise ValueError(f"unsupported analysis backend: {backend}")


def run_analysis(
    prompt_text: str,
    backend: AnalysisBackend = "codex",
    model: str | None = None,
    output_dir: Path | None = None,
    slug: str = "",
    date_str: str = "",
    output_suffix: str = "",
) -> tuple[str, str | None]:
    """Run analysis backend, extract trailing Ledger JSON, and optionally write files."""
    full_text = run_backend(prompt_text, backend, model)
    markdown, json_data = _extract_json(full_text)

    if output_dir and slug and date_str:
        _write_outputs(
            Path(output_dir),
            slug,
            date_str,
            markdown,
            json_data,
            output_suffix,
            raw_text=full_text,
        )

    return markdown, json_data


_MAX_OUTPUT_TOKENS = "64000"
_CLAUDE_RETRIES = 3
_CLAUDE_BACKOFF_SECONDS = [20, 45, 90]


def _run_claude(prompt_text: str, model: str | None) -> str:
    """Run Claude Code CLI in non-interactive stream-json mode."""
    model_label = model or "default"
    print(
        f"[analysis] Calling claude --model {model_label} (corpus {len(prompt_text):,} chars)",
        file=sys.stderr,
    )

    env = {**os.environ, "CLAUDE_CODE_MAX_OUTPUT_TOKENS": _MAX_OUTPUT_TOKENS}
    cmd = ["claude"]
    if model:
        cmd.extend(["--model", model])
    cmd.extend([
        "--mcp-config", '{"mcpServers":{}}',
        "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
        "--output-format", "stream-json", "--verbose", "-p",
    ])

    last_err = ""
    for attempt in range(_CLAUDE_RETRIES + 1):
        try:
            result = subprocess.run(
                cmd, input=prompt_text, capture_output=True, text=True,
                timeout=1800, env=env,
            )
        except FileNotFoundError:
            raise RuntimeError(
                "claude CLI not found in PATH. Prefer host Skill mode or `--analysis-backend codex|openai`."
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError("claude CLI timed out after 30 minutes")

        if result.returncode == 0:
            collected = _collect_stream_json(result.stdout)
            if collected.strip():
                return collected
            last_err = "claude 返回空输出"
        else:
            last_err = (
                f"claude CLI exited {result.returncode}: "
                f"{(result.stderr[:300] or result.stdout[:300])}"
            )

        if attempt < _CLAUDE_RETRIES:
            backoff = _CLAUDE_BACKOFF_SECONDS[
                min(attempt, len(_CLAUDE_BACKOFF_SECONDS) - 1)
            ]
            print(
                f"⚠️  claude 调用失败（{last_err[:120]}），"
                f"{backoff}s 后重试 {attempt + 1}/{_CLAUDE_RETRIES}...",
                file=sys.stderr,
            )
            time.sleep(backoff)

    raise RuntimeError(last_err)


def _collect_stream_json(stdout: str) -> str:
    _STREAM_EVENT_TYPES = {"system", "assistant", "user", "result", "stream_event"}
    texts: list[str] = []
    saw_event = False
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(ev, dict):
            continue
        etype = ev.get("type")
        if etype not in _STREAM_EVENT_TYPES:
            continue
        saw_event = True
        if etype == "assistant":
            for blk in ev.get("message", {}).get("content", []):
                if isinstance(blk, dict) and blk.get("type") == "text":
                    texts.append(blk.get("text", ""))
        elif etype == "result" and ev.get("is_error"):
            raise RuntimeError(
                f"claude 返回错误结果: {ev.get('subtype') or ev.get('api_error_status')}"
            )

    if not saw_event:
        return stdout
    return "".join(texts)


def _run_codex(prompt_text: str, model: str | None) -> str:
    """Run Codex CLI non-interactively via `/opt/homebrew/bin/codex`."""
    codex_bin = _resolve_codex_bin()
    model_label = model or "default"
    print(
        f"[analysis] Calling {codex_bin} exec --model {model_label} "
        f"(corpus {len(prompt_text):,} chars)",
        file=sys.stderr,
    )

    output_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="profiler_codex_", suffix=".md", delete=False
        ) as tmp:
            output_path = Path(tmp.name)

        cmd = [
            codex_bin,
            "exec",
            "--ignore-user-config",
            "-c",
            'model_reasoning_effort="high"',
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "--ephemeral",
            "--color",
            "never",
            "--output-last-message",
            str(output_path),
        ]
        if model:
            cmd.extend(["--model", model])
        cmd.append("-")

        result = subprocess.run(
            cmd,
            input=prompt_text,
            capture_output=True,
            text=True,
            timeout=1800,
        )
    except FileNotFoundError:
        raise RuntimeError(f"codex CLI not found at {codex_bin}.")
    except subprocess.TimeoutExpired:
        raise RuntimeError("codex CLI timed out after 30 minutes")

    if result.returncode != 0:
        if output_path and output_path.exists():
            output_path.unlink(missing_ok=True)
        err = result.stderr[:500] or result.stdout[:500]
        raise RuntimeError(f"codex CLI exited {result.returncode}: {err}")

    if output_path and output_path.exists():
        try:
            final_text = output_path.read_text(encoding="utf-8").strip()
        finally:
            output_path.unlink(missing_ok=True)
        if final_text:
            return final_text

    return result.stdout


def _run_openai_sdk(prompt_text: str, model: str | None) -> str:
    """Direct OpenAI-compatible SDK call with true system/user message separation."""
    import openai

    api_key = os.environ.get("PROFILER_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("PROFILER_API_KEY or OPENAI_API_KEY must be set for openai backend.")
    if not model:
        raise RuntimeError("Set --model or PROFILER_MODEL env var for openai backend.")

    base_url = os.environ.get("PROFILER_BASE_URL") or os.environ.get("OPENAI_BASE_URL")
    client = openai.OpenAI(api_key=api_key, base_url=base_url) if base_url else openai.OpenAI(api_key=api_key)
    sys_msg, usr_msg = split_prompt_messages(prompt_text)
    messages = []
    if sys_msg:
        messages.append({"role": "system", "content": sys_msg})
    messages.append({"role": "user", "content": usr_msg})

    resp = client.chat.completions.create(model=model, messages=messages)
    return resp.choices[0].message.content or ""


def _extract_json(full_text: str) -> tuple[str, str | None]:
    """Extract the LAST ```json ... ``` code block (v3 Ledger JSON) from report text."""
    matches = list(re.finditer(r"```json\s*(\{.*?\})\s*```", full_text, re.DOTALL))
    if not matches:
        return full_text, None

    last = matches[-1]
    candidate = last.group(1)
    try:
        json.loads(candidate)
    except ValueError:
        return full_text, None

    markdown = (full_text[: last.start()] + full_text[last.end() :]).strip()
    return markdown, candidate


def _write_outputs(
    output_dir: Path,
    slug: str,
    date_str: str,
    markdown: str,
    json_data: str | None,
    output_suffix: str = "",
    raw_text: str = "",
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"_{output_suffix}" if output_suffix else ""
    md_path = output_dir / f"{slug}_{date_str}{suffix}.md"
    md_path.write_text(markdown, encoding="utf-8")
    if json_data:
        json_path = output_dir / f"{slug}_{date_str}{suffix}.json"
        json_path.write_text(json_data, encoding="utf-8")
    if raw_text:
        raw_path = output_dir / f"{slug}_{date_str}{suffix}.raw.txt"
        raw_path.write_text(raw_text, encoding="utf-8")
