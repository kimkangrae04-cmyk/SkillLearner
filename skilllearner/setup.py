"""첫 실행 설정 마법사: Ollama 확인·실행·설치, AI 모델 받기.

Ollama는 공식 GitHub 릴리스의 설치 파일을 그대로 받아 실행한다 (MIT 라이선스).
설치 창에서 사용자가 직접 확인을 누르므로 몰래 설치하지 않는다.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

OLLAMA_INSTALLER_URL = "https://github.com/ollama/ollama/releases/latest/download/OllamaSetup.exe"
OLLAMA_DOWNLOAD_PAGE = "https://ollama.com/download"

# 사용자가 직접 확인할 수 있게 보여주는 공식 출처 (화면에서는 이 키로만 열 수 있다)
OFFICIAL_LINKS = {
    "ollama_site": "https://ollama.com",
    "ollama_download": OLLAMA_DOWNLOAD_PAGE,
    "ollama_releases": "https://github.com/ollama/ollama/releases/latest",
    "ollama_source": "https://github.com/ollama/ollama",
    "ollama_license": "https://github.com/ollama/ollama/blob/main/LICENSE",
    "qwen_library": "https://ollama.com/library/qwen2.5",
    "qwen_license": "https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/main/LICENSE",
    "qwen_vl_library": "https://ollama.com/library/qwen2.5vl",
    "qwen_vl_license": "https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct/blob/main/LICENSE",
    "windows_ocr_lang": "https://support.microsoft.com/windows/language-packs-for-windows-a5094319-a92d-18de-5b53-1cfc697cfca8",
}

# 마법사에서 고를 수 있는 모델. 모두 Apache 2.0 라이선스.
RECOMMENDED_MODELS = [
    {"name": "qwen2.5:7b", "size": "약 4.7GB", "need": "그래픽카드 메모리 8GB 이상 권장",
     "license": "Apache-2.0", "default": True},
    {"name": "qwen2.5:14b", "size": "약 9GB", "need": "그래픽카드 메모리 12GB 이상 권장 (더 정확함)",
     "license": "Apache-2.0", "default": False},
]

# 화면 글자 읽기용 비전 모델 (선택). 3B·72B는 Apache-2.0이 아니라서 7B만 제공한다.
VISION_MODELS = [
    {"name": "qwen2.5vl:7b", "size": "약 6GB", "need": "그래픽카드 메모리 8GB 이상 권장",
     "license": "Apache-2.0", "default": True},
]

Progress = Callable[[dict], None]


class SetupError(Exception):
    """마법사 단계 실패. 메시지는 사용자에게 그대로 보여준다."""


def is_windows() -> bool:
    return sys.platform == "win32"


def windows_supported() -> bool:
    """Ollama는 Windows 10 22H2(빌드 19045) 이상을 요구한다."""
    if not is_windows():
        return True
    try:
        build = int(platform.version().split(".")[2])
    except (IndexError, ValueError):
        return True  # 확인할 수 없으면 막지 않는다
    return build >= 19045


def ollama_executable() -> Path | None:
    found = shutil.which("ollama")
    if found:
        return Path(found)
    if is_windows():
        local = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
        if local.exists():
            return local
    elif sys.platform == "darwin":
        app = Path("/Applications/Ollama.app/Contents/Resources/ollama")
        if app.exists():
            return app
    return None


def list_models(base_url: str, timeout: float = 3) -> list[str] | None:
    """실행 중이면 설치된 모델 목록, 꺼져 있으면 None."""
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return sorted(m["name"] for m in data.get("models", []))
    except (urllib.error.URLError, OSError, ValueError):
        return None


def model_present(model: str, models: list[str]) -> bool:
    """'qwen2.5:7b'와 'qwen2.5:7b-instruct' 같은 이름 차이는 정확히 비교하고, 태그 생략은 latest로 본다."""
    wanted = model if ":" in model else f"{model}:latest"
    return any(m == wanted for m in models)


def status(base_url: str, model: str) -> dict:
    models = list_models(base_url)
    running = models is not None
    return {
        "platform": sys.platform,
        "windows_supported": windows_supported(),
        "installed": running or ollama_executable() is not None,
        "running": running,
        "models": models or [],
        "model": model,
        "model_ready": running and model_present(model, models or []),
        "can_auto_install": is_windows(),
        "download_page": OLLAMA_DOWNLOAD_PAGE,
        "installer_url": OLLAMA_INSTALLER_URL,
        "links": OFFICIAL_LINKS,
        "recommended": RECOMMENDED_MODELS,
    }


def start_ollama(base_url: str, wait_seconds: float = 20) -> bool:
    """설치돼 있지만 꺼진 Ollama를 켠다. 켜지면 True."""
    if list_models(base_url) is not None:
        return True
    exe = ollama_executable()
    if exe is None:
        return False
    flags = 0
    if is_windows():
        app = exe.parent / "ollama app.exe"   # 트레이 앱이 서버도 함께 켠다
        flags = subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS  # type: ignore[attr-defined]
        cmd = [str(app)] if app.exists() else [str(exe), "serve"]
    else:
        cmd = [str(exe), "serve"]
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     stdin=subprocess.DEVNULL, creationflags=flags, close_fds=True)
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if list_models(base_url) is not None:
            return True
        time.sleep(1)
    return False


def download_file(url: str, dest: Path, on_progress: Progress | None = None,
                  cancel: threading.Event | None = None) -> Path:
    req = urllib.request.Request(url, headers={"User-Agent": "SkillLearner"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as out:
            total = int(resp.headers.get("Content-Length") or 0)
            done = 0
            last = 0.0
            while True:
                if cancel is not None and cancel.is_set():
                    raise SetupError("다운로드를 취소했어요.")
                chunk = resp.read(1024 * 512)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                now = time.monotonic()
                if on_progress and (now - last > 0.25 or done == total):
                    last = now
                    on_progress({"completed": done, "total": total})
    except urllib.error.URLError as exc:
        raise SetupError(f"내려받지 못했어요. 인터넷 연결을 확인해 주세요. ({exc.reason})") from exc
    return dest


def install_ollama(on_progress: Progress | None = None,
                   cancel: threading.Event | None = None) -> None:
    """공식 설치 파일을 내려받아 실행한다 (Windows 전용). 설치 창은 사용자가 직접 진행한다."""
    if not is_windows():
        raise SetupError("자동 설치는 Windows에서만 돼요. Ollama 홈페이지에서 설치해 주세요.")
    if not windows_supported():
        raise SetupError("Ollama는 Windows 10 22H2 이상에서 동작해요. Windows 업데이트 후 다시 시도해 주세요.")
    target = Path(tempfile.gettempdir()) / "OllamaSetup.exe"
    download_file(OLLAMA_INSTALLER_URL, target, on_progress, cancel)
    try:
        os.startfile(str(target))  # type: ignore[attr-defined]  # Windows 설치 창 열기 (UAC 포함)
    except OSError as exc:
        raise SetupError(f"설치 파일을 열지 못했어요: {exc}") from exc


def pull_model(base_url: str, model: str, on_progress: Progress | None = None,
               cancel: threading.Event | None = None) -> None:
    """Ollama의 /api/pull로 모델을 받는다. 진행 상황을 한 줄씩 전달한다."""
    payload = json.dumps({"model": model, "stream": True}).encode("utf-8")
    req = urllib.request.Request(base_url.rstrip("/") + "/api/pull", data=payload,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            last = 0.0
            for raw in resp:
                if cancel is not None and cancel.is_set():
                    raise SetupError("모델 받기를 취소했어요. 다시 누르면 이어서 받아요.")
                line = raw.decode("utf-8").strip()
                if not line:
                    continue
                event = json.loads(line)
                if "error" in event:
                    raise SetupError(f"모델을 받지 못했어요: {event['error']}")
                now = time.monotonic()
                if on_progress and (now - last > 0.25 or event.get("status") == "success"):
                    last = now
                    on_progress({
                        "status": event.get("status", ""),
                        "completed": event.get("completed", 0),
                        "total": event.get("total", 0),
                    })
    except urllib.error.URLError as exc:
        raise SetupError("Ollama에 연결하지 못했어요. Ollama가 켜져 있는지 확인해 주세요.") from exc
