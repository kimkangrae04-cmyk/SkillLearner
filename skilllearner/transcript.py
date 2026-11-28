"""유튜브 링크 → 영상 정보와 자막 텍스트.

1순위: 유튜브 자막 (사람이 만든 자막 > 자동 생성 자막)
2순위: 자막이 없으면 오디오를 내려받아 로컬 Whisper(faster-whisper)로 받아쓰기
말한 내용은 시간 구간(Segment)과 함께 보존해서 구간별 요약과 화면 글자 맞추기에 쓴다.
"""

from __future__ import annotations

import json
import re
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class TranscriptError(Exception):
    """자막을 얻지 못했을 때. 메시지는 사용자에게 그대로 보여준다."""


@dataclass
class Segment:
    start: float
    end: float
    text: str


@dataclass
class VideoMeta:
    video_id: str
    title: str
    channel: str = ""
    description: str = ""
    duration: float = 0.0
    chapters: list[tuple[float, str]] = field(default_factory=list)


@dataclass
class VideoText:
    video_id: str
    title: str
    channel: str
    segments: list[Segment]
    source: str              # "captions" | "auto_captions" | "whisper"
    language: str
    description: str = ""
    duration: float = 0.0
    chapters: list[tuple[float, str]] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(s.text for s in self.segments)

    @property
    def speech_may_have_typos(self) -> bool:
        """자동 생성 자막·Whisper 받아쓰기는 고유명사 오타가 잦다."""
        return self.source != "captions"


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


def fetch_metadata(video_id: str) -> VideoMeta:
    """제목·채널·설명·챕터·길이. yt-dlp로 먼저 시도하고, 안 되면 oEmbed(제목·채널만)."""
    try:
        import yt_dlp

        opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False)
        chapters = [(float(c.get("start_time") or 0), str(c.get("title") or ""))
                    for c in (info.get("chapters") or [])]
        return VideoMeta(video_id, info.get("title") or video_id,
                         info.get("channel") or info.get("uploader") or "",
                         (info.get("description") or "")[:4000],
                         float(info.get("duration") or 0), chapters)
    except Exception:
        pass
    url = "https://www.youtube.com/oembed?format=json&url=" + urllib.parse.quote(
        f"https://www.youtube.com/watch?v={video_id}")
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return VideoMeta(video_id, data.get("title") or video_id, data.get("author_name") or "")
    except Exception:
        return VideoMeta(video_id, video_id)


def fetch_captions(video_id: str, languages: list[str]) -> tuple[list[Segment], str, bool]:
    """유튜브 자막. (구간 목록, 언어코드, 자동 생성 여부). 사람이 만든 자막을 먼저 고른다."""
    from youtube_transcript_api import YouTubeTranscriptApi
    from youtube_transcript_api._errors import NoTranscriptFound

    api = YouTubeTranscriptApi()
    transcripts = api.list(video_id)
    chosen = None
    for finder in ("find_manually_created_transcript", "find_generated_transcript"):
        try:
            chosen = getattr(transcripts, finder)(languages)
            break
        except NoTranscriptFound:
            continue
    if chosen is None:
        available = list(transcripts)
        if not available:
            raise NoTranscriptFound(video_id, languages, transcripts)
        chosen = available[0]   # 원하는 언어가 없으면 있는 자막 아무거나 (모델이 번역해서 요약)
    fetched = chosen.fetch()
    segments = [Segment(float(s.start), float(s.start) + float(s.duration), s.text.replace("\n", " ").strip())
                for s in fetched.snippets if s.text.strip()]
    return segments, getattr(fetched, "language_code", ""), bool(getattr(fetched, "is_generated", False))


def download_audio(video_id: str, folder: Path) -> Path:
    import yt_dlp

    opts = {"format": "bestaudio/best", "outtmpl": str(folder / "audio.%(ext)s"),
            "quiet": True, "no_warnings": True, "noprogress": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
    files = list(folder.glob("audio.*"))
    if not files:
        raise TranscriptError("영상 오디오를 내려받지 못했어요. 인터넷 연결을 확인해 주세요.")
    return files[0]


def transcribe_with_whisper(video_id: str, model_size: str,
                            on_progress: Callable[[str], None] | None = None,
                            hint: str = "") -> tuple[list[Segment], str]:
    """오디오를 내려받아 로컬 Whisper로 받아쓴다. hint(제목 등)는 고유명사 인식을 돕는다."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptError(
            "이 영상에는 자막이 없어요. 받아쓰기를 하려면 `pip install faster-whisper`로 "
            "Whisper를 설치해 주세요.") from exc

    with tempfile.TemporaryDirectory(prefix="skilllearner-") as tmp:
        if on_progress:
            on_progress("오디오 내려받는 중")
        audio = download_audio(video_id, Path(tmp))
        if on_progress:
            on_progress(f"Whisper({model_size})로 받아쓰는 중")
        model = WhisperModel(model_size, device="auto", compute_type="int8")
        segments, info = model.transcribe(str(audio), vad_filter=True,
                                          initial_prompt=hint[:200] or None)
        result = [Segment(float(seg.start), float(seg.end), seg.text.strip())
                  for seg in segments if seg.text.strip()]
        return result, info.language


def get_video_text(url: str, languages: list[str], whisper_model: str = "small",
                   use_whisper: bool = True,
                   on_progress: Callable[[str], None] | None = None) -> VideoText:
    video_id = parse_video_id(url)
    meta = fetch_metadata(video_id)

    def build(segments: list[Segment], source: str, lang: str) -> VideoText:
        duration = meta.duration or (segments[-1].end if segments else 0.0)
        return VideoText(video_id, meta.title, meta.channel, segments, source, lang,
                         meta.description, duration, meta.chapters)

    caption_error: Exception | None = None
    try:
        segments, lang, generated = fetch_captions(video_id, languages)
        if segments:
            return build(segments, "auto_captions" if generated else "captions", lang)
    except Exception as exc:  # 자막이 없거나 막힌 경우 Whisper로 넘어간다
        caption_error = exc

    if not use_whisper:
        raise TranscriptError(
            f"자막을 가져오지 못했어요 ({type(caption_error).__name__}). "
            "설정에서 Whisper 받아쓰기를 켜면 자막 없는 영상도 쓸 수 있어요.")

    if on_progress:
        on_progress("자막이 없어 직접 받아쓰기로 전환")
    segments, lang = transcribe_with_whisper(video_id, whisper_model, on_progress, hint=meta.title)
    if not segments:
        raise TranscriptError("영상에서 말소리를 찾지 못했어요. 말로 설명하는 영상인지 확인해 주세요.")
    return build(segments, "whisper", lang)


def fmt_time(seconds: float) -> str:
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
