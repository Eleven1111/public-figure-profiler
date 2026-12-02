"""YouTube transcript extraction (youtube-transcript-api 1.2+) and safe audio download."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def search_youtube(query: str, max_results: int = 5) -> list[dict]:
    """Search YouTube via yt-dlp and extract available transcripts."""
    cmd = [
        "yt-dlp",
        f"ytsearch{max_results}:{query}",
        "--print", "%(id)s\t%(title)s\t%(webpage_url)s\t%(upload_date)s",
        "--no-download",
        "--quiet",
        "--no-warnings",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"[youtube] yt-dlp failed: {exc}", file=sys.stderr)
        return []

    items = []
    for line in result.stdout.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        vid_id, title, url = parts[0], parts[1], parts[2]
        raw_date = parts[3] if len(parts) >= 4 else ""
        pub_date = (
            f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
            if len(raw_date) == 8 and raw_date.isdigit()
            else ""
        )
        transcript = _get_transcript(vid_id)
        items.append({
            "url": url,
            "video_id": vid_id,
            "title": title,
            "content": transcript,
            "published_date": pub_date,
        })
    return items


def _get_transcript(video_id: str) -> str:
    """Extract subtitles using youtube-transcript-api 1.2+ instance `.fetch()` API."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        return ""

    api = YouTubeTranscriptApi()
    for langs in (["zh-Hans", "zh-Hant", "zh"], ["en"]):
        try:
            fetched = api.fetch(video_id, languages=langs)
            texts = []
            for snippet in fetched:
                text = getattr(snippet, "text", None)
                if text is None and isinstance(snippet, dict):
                    text = snippet.get("text", "")
                if text:
                    texts.append(text.strip())
            if texts:
                return " ".join(texts)
        except Exception:
            continue
    return ""


@contextmanager
def download_audio_ctx(url: str, max_duration_sec: int = 1800) -> Iterator[Path | None]:
    """Context manager that downloads audio to a temporary directory and always cleans up."""
    with tempfile.TemporaryDirectory(prefix="profiler_audio_") as tmp:
        tmp_dir = Path(tmp)
        output_template = str(tmp_dir / "audio.%(ext)s")
        cmd = [
            "yt-dlp",
            url,
            "--extract-audio",
            "--audio-format", "mp3",
            "--audio-quality", "5",
            "--match-filter", f"duration < {max_duration_sec}",
            "-o", output_template,
            "--quiet",
            "--no-warnings",
        ]
        try:
            subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
            print(f"[audio] download failed: {exc}", file=sys.stderr)
            yield None
            return

        mp3_files = list(tmp_dir.glob("*.mp3"))
        yield mp3_files[0] if mp3_files else None


def download_audio(url: str, max_duration_sec: int = 1800) -> Path | None:
    """Legacy wrapper — prefer `download_audio_ctx`. Cleans up temp dir on failure."""
    tmp_dir = Path(tempfile.mkdtemp(prefix="profiler_audio_"))
    output_template = str(tmp_dir / "audio.%(ext)s")
    cmd = [
        "yt-dlp",
        url,
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "5",
        "--match-filter", f"duration < {max_duration_sec}",
        "-o", output_template,
        "--quiet",
        "--no-warnings",
    ]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=300, check=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
        print(f"[audio] download failed: {exc}", file=sys.stderr)
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return None

    mp3_files = list(tmp_dir.glob("*.mp3"))
    if not mp3_files:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return None
    return mp3_files[0]
