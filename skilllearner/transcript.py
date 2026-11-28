"""유튜브 링크 → 영상 정보와 자막 텍스트.

1순위: 유튜브 자막(youtube-transcript-api)
2순위: 자막이 없으면 오디오를 내려받아 로컬 Whisper(faster-whisper)로 받아쓰기
"""

from __future__ import annotations

import json
import re
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class TranscriptError(Exception):
    """자막을 얻지 못했을 때. 메시지는 사용자에게 그대로 보여준다."""


@dataclass
class VideoText:
    video_id: str
    title: str
    channel: str
    text: str
    source: str  # "captions" | "whisper"
    language: str


def parse_video_id(url: str) -> str:
    """여러 형태의 유튜브 링크에서 11자리 영상 ID를 꺼낸다."""
    url = url.strip()
    if _ID_RE.match(url):
        return url
    if "://" not in url:
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.").removeprefix("m.")
    candidate = ""
    if host == "youtu.be":
        candidate = parsed.path.lstrip("/").split("/")[0]
    elif host.endswith("youtube.com") or host.endswith("youtube-nocookie.com"):
        query = urllib.parse.parse_qs(parsed.query)
        if "v" in query:
            candidate = query["v"][0]
        else:
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
                candidate = parts[1]
    if not _ID_RE.match(candidate):
        raise TranscriptError("유튜브 영상 링크가 아닌 것 같아요. 영상 페이지 주소를 그대로 붙여 넣어 주세요.")
    return candidate


def fetch_metadata(video_id: str) -> tuple[str, str]:
    """(제목, 채널명). 실패해도 앱이 멈추지 않도록 기본값을 돌려준다."""
    url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(
        f"https://www.youtube.com/watch?v={video_id}")
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data.get("title") or video_id, data.get("author_name") or ""
    except Exception:
        return video_id, ""


def fetch_captions(video_id: str, languages: list[str]) -> tuple[str, str]:
    """유튜브 자막을 가져온다. (텍스트, 언어코드)"""
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import (
        NoTranscriptFound, TranscriptsDisabled, VideoUnavailable,
    )

    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=languages)
    except NoTranscriptFound:
        # 원하는 언어가 없으면 있는 자막 아무거나 사용 (모델이 번역해서 요약한다)
        transcripts = list(api.list(video_id))
        if not transcripts:
            raise
        fetched = transcripts[0].fetch()
    except (TranscriptsDisabled, VideoUnavailable):
        raise
    text = " ".join(s.text.replace("\n", " ") for s in fetched.snippets if s.text.strip())
    return text, getattr(fetched, "language_code", "")


def transcribe_with_whisper(video_id: str, model_size: str,
                            on_progress: Callable[[str], None] | None = None) -> tuple[str, str]:
    """오디오를 내려받아 로컬 Whisper로 받아쓴다. (텍스트, 언어코드)"""
    try:
        import yt_dlp
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptError(
            "이 영상에는 자막이 없어요. 받아쓰기를 하려면 `pip install faster-whisper`로 "
            "Whisper를 설치해 주세요.") from exc

    with tempfile.TemporaryDirectory(prefix="skilllearner-") as tmp:
        if on_progress:
            on_progress("오디오 내려받는 중")
        opts = {
            "format": "bestaudio/best",
            "outtmpl": str(Path(tmp) / "audio.%(ext)s"),
            "quiet": True,
            "no_warnings": True,
            "noprogress": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
        files = list(Path(tmp).glob("audio.*"))
        if not files:
            raise TranscriptError("영상 오디오를 내려받지 못했어요. 인터넷 연결을 확인해 주세요.")

        if on_progress:
            on_progress(f"Whisper({model_size})로 받아쓰는 중")
        model = WhisperModel(model_size, device="auto", compute_type="int8")
        segments, info = model.transcribe(str(files[0]), vad_filter=True)
        text = " ".join(seg.text.strip() for seg in segments)
        return text, info.language


def get_video_text(url: str, languages: list[str], whisper_model: str = "small",
                   use_whisper: bool = True,
                   on_progress: Callable[[str], None] | None = None) -> VideoText:
    video_id = parse_video_id(url)
    title, channel = fetch_metadata(video_id)

    caption_error: Exception | None = None
    try:
        text, lang = fetch_captions(video_id, languages)
        if text.strip():
            return VideoText(video_id, title, channel, text, "captions", lang)
    except Exception as exc:  # 자막이 없거나 막힌 경우 Whisper로 넘어간다
        caption_error = exc

    if not use_whisper:
        raise TranscriptError(
            f"자막을 가져오지 못했어요 ({type(caption_error).__name__}). "
            "설정에서 Whisper 받아쓰기를 켜면 자막 없는 영상도 쓸 수 있어요.")

    if on_progress:
        on_progress("자막이 없어 직접 받아쓰기로 전환")
    text, lang = transcribe_with_whisper(video_id, whisper_model, on_progress)
    if not text.strip():
        raise TranscriptError("영상에서 말소리를 찾지 못했어요. 말로 설명하는 영상인지 확인해 주세요.")
    return VideoText(video_id, title, channel, text, "whisper", lang)
