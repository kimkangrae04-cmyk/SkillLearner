"""영상 화면 속 글자(입힌 자막, 슬라이드, 화면 텍스트) 읽기.

1. 저화질(480p 이하) 영상만 내려받는다 (소리 없이, 임시 폴더, 끝나면 삭제).
2. 일정 간격으로 장면을 뽑되, 이전 장면과 달라진 것만 남긴다 (자막 한 줄만 바뀌어도 잡히도록 화면을 칸으로 나눠 비교).
3. 남은 장면의 글자를 읽는다.
   - Qwen2.5-VL (Ollama 비전 모델, 가장 정확)
   - Windows 내장 OCR (추가 다운로드 없음, 빠르지만 덜 정확)
4. 같은 글자가 이어지면 하나로 합쳐 시간 구간과 함께 돌려준다.
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import io
import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

VISION_MODEL = "qwen2.5vl:7b"
NO_TEXT = "NONE"
VL_PROMPT = (
    "Transcribe every piece of text visible in this video frame exactly as written: burned-in subtitles, "
    "captions, slide text, titles, labels. Keep the original language and spelling. Output only the text, "
    f"one line per text line, no explanations. If there is no readable text, output {NO_TEXT}."
)

Progress = Callable[[str], None]


@dataclass
class ScreenText:
    start: float
    end: float
    text: str


class ScreenTextError(Exception):
    """화면 글자 읽기 실패. 영상 습득은 계속하고 이유만 알려준다."""


# ---------- 엔진 확인 ----------
def vision_model_installed(base_url: str, model: str = VISION_MODEL) -> bool:
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=3) as resp:
            names = {m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])}
    except (urllib.error.URLError, OSError, ValueError):
        return False
    wanted = model if ":" in model else f"{model}:latest"
    return wanted in names


def windows_ocr_status(lang: str = "ko") -> dict:
    """{'available': bool, 'reason': str}. Windows 한국어 OCR 팩이 있어야 한다."""
    if sys.platform != "win32":
        return {"available": False, "reason": "Windows에서만 쓸 수 있어요."}
    try:
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine
    except ImportError:
        return {"available": False, "reason": "Windows OCR 구성 요소를 불러오지 못했어요."}
    try:
        if not OcrEngine.is_language_supported(Language(lang)):
            return {"available": False,
                    "reason": "Windows 한국어 OCR 팩이 없어요. 설정 → 시간 및 언어 → 언어에서 한국어를 추가하면 함께 설치돼요."}
    except Exception as exc:  # WinRT 호출 실패
        return {"available": False, "reason": f"Windows OCR을 확인하지 못했어요: {exc}"}
    return {"available": True, "reason": ""}


def pick_engine(preference: str, base_url: str, vision_model: str, lang: str) -> tuple[str | None, str]:
    """(엔진 이름 또는 None, 사용자에게 보여줄 이유)."""
    if preference == "off":
        return None, "화면 글자 읽기가 꺼져 있어요."
    vl = preference in ("auto", "vl") and vision_model_installed(base_url, vision_model)
    if vl:
        return "vl", ""
    if preference in ("auto", "winocr"):
        win = windows_ocr_status(lang)
        if win["available"]:
            return "winocr", ""
        if preference == "winocr":
            return None, win["reason"]
    return None, f"화면 글자를 읽을 모델이 없어요. 설정에서 {vision_model} 모델을 받거나 Windows OCR을 쓸 수 있어요."


# ---------- 영상 받기와 장면 뽑기 ----------
def download_low_res_video(video_id: str, folder: Path) -> Path:
    import yt_dlp

    opts = {
        "format": "bv*[height<=480][ext=mp4]/bv*[height<=480]/wv*/worst",
        "outtmpl": str(folder / "video.%(ext)s"),
        "quiet": True, "no_warnings": True, "noprogress": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
    files = [f for f in folder.glob("video.*") if f.suffix != ".part"]
    if not files:
        raise ScreenTextError("화면을 읽으려고 영상을 내려받았지만 실패했어요.")
    return files[0]


def _grid_diff(a, b, cells: int = 4) -> float:
    """두 축소 흑백 이미지를 칸으로 나눠, 가장 많이 바뀐 칸의 평균 밝기 차이."""
    w, h = a.size
    pa, pb = a.load(), b.load()
    worst = 0.0
    cw, ch = w // cells, h // cells
    for gx in range(cells):
        for gy in range(cells):
            total = 0
            for x in range(gx * cw, (gx + 1) * cw):
                for y in range(gy * ch, (gy + 1) * ch):
                    total += abs(pa[x, y] - pb[x, y])
            worst = max(worst, total / (cw * ch))
    return worst


def sample_changed_frames(video_path: Path, interval: float, max_frames: int,
                          threshold: float = 7.0, on_progress: Progress | None = None):
    """[(초, PIL 이미지)] — 이전에 남긴 장면과 달라진 장면만."""
    import av

    kept = []
    last_thumb = None
    next_t = 0.0
    with av.open(str(video_path)) as container:
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        for frame in container.decode(stream):
            if frame.time is None or frame.time < next_t:
                continue
            next_t = frame.time + interval
            img = frame.to_image()
            thumb = img.convert("L").resize((64, 36))
            if last_thumb is None or _grid_diff(thumb, last_thumb) >= threshold:
                kept.append((float(frame.time), img))
                last_thumb = thumb
                if on_progress and len(kept) % 10 == 0:
                    on_progress(f"바뀐 장면 {len(kept)}개 찾음")
    if len(kept) > max_frames:   # 너무 많으면 고르게 줄인다
        step = len(kept) / max_frames
        kept = [kept[int(i * step)] for i in range(max_frames)]
    return kept


# ---------- 글자 읽기 ----------
def _jpeg_b64(img, max_width: int = 960) -> str:
    if img.width > max_width:
        img = img.resize((max_width, round(img.height * max_width / img.width)))
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=82)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def read_with_vl(base_url: str, model: str, img) -> str:
    payload = {
        "model": model, "stream": False, "options": {"temperature": 0},
        "messages": [{"role": "user", "content": VL_PROMPT, "images": [_jpeg_b64(img)]}],
    }
    req = urllib.request.Request(base_url.rstrip("/") + "/api/chat", data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as resp:
        text = json.loads(resp.read().decode("utf-8")).get("message", {}).get("content", "")
    return clean_text(text)


class WindowsOcr:
    def __init__(self, lang: str = "ko"):
        from winrt.windows.globalization import Language
        from winrt.windows.media.ocr import OcrEngine

        self.engine = OcrEngine.try_create_from_language(Language(lang))
        if self.engine is None:
            raise ScreenTextError("Windows OCR을 시작하지 못했어요.")

    def read(self, img) -> str:
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.storage.streams import DataWriter

        # 작은 글자를 잘 읽도록 세로 720 정도로 키운다
        if img.height < 720:
            img = img.resize((round(img.width * 720 / img.height), 720))
        rgba = img.convert("RGBA")
        writer = DataWriter()
        writer.write_bytes(rgba.tobytes())
        bitmap = SoftwareBitmap.create_copy_from_buffer(
            writer.detach_buffer(), BitmapPixelFormat.RGBA8, rgba.width, rgba.height)

        async def run():
            return await self.engine.recognize_async(bitmap)

        result = asyncio.run(run())
        return clean_text("\n".join(line.text for line in result.lines))


def clean_text(text: str) -> str:
    lines = [ln.strip(" \t-•*`\"'") for ln in (text or "").splitlines()]
    lines = [ln for ln in lines if ln and ln.upper() != NO_TEXT and not ln.upper().startswith(NO_TEXT + ".")]
    return "\n".join(lines).strip()


def merge_repeats(items: list[ScreenText], similarity: float = 0.85) -> list[ScreenText]:
    """같은 글자가 이어지는 장면을 하나로 합친다."""
    merged: list[ScreenText] = []
    for item in items:
        if not item.text:
            continue
        if merged and difflib.SequenceMatcher(None, merged[-1].text, item.text).ratio() >= similarity:
            merged[-1].end = item.end
            if len(item.text) > len(merged[-1].text):
                merged[-1].text = item.text
            continue
        merged.append(ScreenText(item.start, item.end, item.text))
    return merged


def read_screen_text(video_id: str, engine: str, base_url: str, vision_model: str,
                     duration: float, lang: str = "ko", on_progress: Progress | None = None,
                     cancel: threading.Event | None = None) -> list[ScreenText]:
    # 긴 영상일수록 간격을 넓혀 최대 장면 수를 지킨다 (VL은 장면당 몇 초씩 걸린다)
    max_frames = 120 if engine == "vl" else 300
    interval = max(2.0, (duration or 600) / (max_frames * 1.5))
    with tempfile.TemporaryDirectory(prefix="skilllearner-video-") as tmp:
        if on_progress:
            on_progress("화면을 읽으려고 저화질 영상을 내려받는 중")
        try:
            video = download_low_res_video(video_id, Path(tmp))
        except ScreenTextError:
            raise
        except Exception as exc:
            raise ScreenTextError(f"영상을 내려받지 못했어요: {exc}") from exc
        if on_progress:
            on_progress("바뀐 장면 찾는 중")
        frames = sample_changed_frames(video, interval, max_frames, on_progress=on_progress)

        reader = WindowsOcr(lang) if engine == "winocr" else None
        raw: list[ScreenText] = []
        for i, (t, img) in enumerate(frames):
            if cancel is not None and cancel.is_set():
                break
            if on_progress:
                on_progress(f"화면 글자 읽는 중 ({i + 1}/{len(frames)})")
            try:
                text = reader.read(img) if reader else read_with_vl(base_url, vision_model, img)
            except Exception:
                continue   # 한 장면이 실패해도 나머지는 계속 읽는다
            end = frames[i + 1][0] if i + 1 < len(frames) else t + interval
            raw.append(ScreenText(t, end, text))
    return merge_repeats(raw)
