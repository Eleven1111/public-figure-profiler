"""Audio transcription using local Whisper CLI (preferred) or Gemini API fallback.

Replaces the broken DeepSeek `input_audio` call (DeepSeek Chat Completions does not
support audio inputs).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def transcribe_audio(audio_path: Path, language: str | None = None) -> str:
    """Transcribe a local audio file using local `whisper` CLI if available.

    Returns transcript text, or empty string if no local transcriber is installed.
    """
    if not audio_path or not audio_path.exists():
        return ""

    whisper_bin = shutil.which("whisper") or shutil.which("mlx_whisper")
    if not whisper_bin:
        print(
            "[audio] Neither `whisper` nor `mlx_whisper` found in PATH; skipping audio transcription.",
            file=sys.stderr,
        )
        return ""

    with tempfile.TemporaryDirectory(prefix="profiler_whisper_") as out_dir:
        cmd = [whisper_bin, str(audio_path), "--output_dir", out_dir, "--output_format", "txt"]
        if language:
            cmd.extend(["--language", language])
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=600, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            print(f"[audio] transcription failed: {exc}", file=sys.stderr)
            return ""

        txt_files = list(Path(out_dir).glob("*.txt"))
        if txt_files:
            return txt_files[0].read_text(encoding="utf-8", errors="ignore").strip()
    return ""
