"""삭제 마법사: 앱과 함께 지울 것(AI 모델, Ollama, Whisper 모델, 스킬 기록)을 고르고 용량을 보여준다.

Windows 설치 파일(Inno Setup)의 제거 프로그램이 `SkillLearner.exe --uninstall`로 이 마법사를 띄운다.
종료 코드 0이면 제거를 계속하고, 2면 제거를 취소한다.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

from . import setup
from .paths import data_dir

EXIT_CONTINUE = 0
EXIT_CANCEL = 2


def folder_size(path: Path) -> int:
    total = 0
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for name in files:
            try:
                total += (Path(root) / name).stat().st_size
            except OSError:
                pass
    return total


def ollama_models_dir() -> Path:
    custom = os.environ.get("OLLAMA_MODELS")
    return Path(custom) if custom else Path.home() / ".ollama" / "models"


def ollama_program_dir() -> Path | None:
    exe = setup.ollama_executable()
    if exe is None:
        return None
    return exe.parent


def whisper_cache_dirs() -> list[Path]:
    hub = Path(os.environ.get("HF_HUB_CACHE")
               or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    if not hub.exists():
        return []
    return sorted(p for p in hub.glob("models--Systran--faster-whisper-*") if p.is_dir())


def app_dir() -> Path | None:
    """설치된 앱 폴더 (실행 파일로 실행 중일 때만)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def installed_mode() -> bool:
    folder = app_dir()
    return bool(folder and any(folder.glob("unins*.exe")))


def ollama_models_with_size(base_url: str) -> list[dict] | None:
    try:
        with urllib.request.urlopen(base_url.rstrip("/") + "/api/tags", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return [{"name": m["name"], "size": int(m.get("size", 0))} for m in data.get("models", [])]


def collect_items(base_url: str, recommended: set[str]) -> dict:
    """화면에 보여줄 삭제 항목 목록."""
    items: list[dict] = []

    folder = app_dir()
    items.append({
        "id": "app", "label": "SkillLearner 프로그램",
        "desc": "앱 파일" if installed_mode() else "이 버전은 압축 파일로 받은 휴대용 버전이라 앱 폴더는 직접 지워야 해요",
        "size": folder_size(folder) if folder else 0,
        "checked": installed_mode(), "locked": True,
    })

    models = ollama_models_with_size(base_url)
    if models is None and setup.ollama_executable() is not None:
        if setup.start_ollama(base_url, wait_seconds=10):
            models = ollama_models_with_size(base_url)
    if models:
        for m in models:
            items.append({
                "id": f"model:{m['name']}", "label": f"AI 모델 {m['name']}",
                "desc": ("SkillLearner 설정 마법사가 받은 모델" if m["name"] in recommended
                         else "다른 프로그램에서도 쓸 수 있는 모델이에요"),
                "size": m["size"], "checked": False, "locked": False,
            })
    else:
        size = folder_size(ollama_models_dir())
        if size:
            items.append({
                "id": "model:*", "label": "AI 모델 전체 (Ollama)",
                "desc": "Ollama가 꺼져 있어 모델별로 나누지 못했어요. 받은 모델을 모두 지워요",
                "size": size, "checked": False, "locked": False,
            })

    program = ollama_program_dir()
    if program is not None:
        items.append({
            "id": "ollama", "label": "Ollama 프로그램",
            "desc": "다른 AI 앱도 Ollama를 쓸 수 있어요. 쓰지 않는다면 함께 지우세요",
            "size": folder_size(program), "checked": False, "locked": False,
        })

    whisper = whisper_cache_dirs()
    if whisper:
        items.append({
            "id": "whisper", "label": "Whisper 받아쓰기 모델",
            "desc": ", ".join(p.name.replace("models--Systran--faster-whisper-", "") for p in whisper),
            "size": sum(folder_size(p) for p in whisper), "checked": True, "locked": False,
        })

    items.append({
        "id": "userdata", "label": "내 스킬 기록과 설정",
        "desc": "습득한 스킬, 복습 기록, 설정. 다시 설치했을 때 이어서 쓰려면 남겨 두세요",
        "size": folder_size(data_dir()), "checked": False, "locked": False,
    })
    return {"items": items, "installed": installed_mode()}


# ---------- 실제 삭제 ----------
def _delete_model(base_url: str, name: str) -> None:
    req = urllib.request.Request(base_url.rstrip("/") + "/api/delete",
                                 data=json.dumps({"model": name}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="DELETE")
    with urllib.request.urlopen(req, timeout=60):
        pass


def _stop_ollama() -> None:
    if sys.platform == "win32":
        for image in ("ollama app.exe", "ollama.exe"):
            subprocess.run(["taskkill", "/F", "/IM", image], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)  # type: ignore[attr-defined]
    else:
        subprocess.run(["pkill", "-f", "ollama"], capture_output=True)
    time.sleep(1.5)


def _ollama_uninstaller() -> Path | None:
    if sys.platform != "win32":
        return None
    import winreg  # Windows 전용

    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            root = winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                key = winreg.OpenKey(root, winreg.EnumKey(root, i))
                name = winreg.QueryValueEx(key, "DisplayName")[0]
                if str(name).strip().lower().startswith("ollama"):
                    cmd = winreg.QueryValueEx(key, "UninstallString")[0]
                    return Path(str(cmd).strip().strip('"'))
            except OSError:
                continue
    program = ollama_program_dir()
    if program:
        found = sorted(program.glob("unins*.exe"))
        if found:
            return found[0]
    return None


def _uninstall_ollama() -> None:
    _stop_ollama()
    uninstaller = _ollama_uninstaller()
    program = ollama_program_dir()
    if uninstaller and uninstaller.exists():
        subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                       creationflags=subprocess.CREATE_NO_WINDOW)  # type: ignore[attr-defined]
        # Inno Setup 제거 프로그램은 자신을 복사해 다시 실행하므로, 폴더가 사라질 때까지 기다린다
        deadline = time.monotonic() + 180
        while program and program.exists() and time.monotonic() < deadline:
            if not any(program.glob("*.exe")):
                break
            time.sleep(1)
    elif program and program.exists():
        shutil.rmtree(program, ignore_errors=True)


def perform(selected: list[str], base_url: str,
            on_progress: Callable[[str, str, str], None]) -> list[dict]:
    """선택한 항목을 지운다. on_progress(id, state, message). 항목별 결과를 돌려준다."""
    results = []
    chosen = set(selected) - {"app"}
    model_ids = sorted(i for i in chosen if i.startswith("model:"))

    def step(item_id: str, fn: Callable[[], None]) -> None:
        on_progress(item_id, "running", "")
        try:
            fn()
            on_progress(item_id, "done", "")
            results.append({"id": item_id, "ok": True})
        except Exception as exc:  # 한 항목이 실패해도 나머지는 계속 지운다
            msg = f"{type(exc).__name__}: {exc}"
            on_progress(item_id, "error", msg)
            results.append({"id": item_id, "ok": False, "error": msg})

    for item_id in model_ids:
        name = item_id.split(":", 1)[1]
        if name == "*":
            def wipe() -> None:
                _stop_ollama()
                shutil.rmtree(ollama_models_dir(), ignore_errors=False)
            step(item_id, wipe)
        else:
            step(item_id, lambda n=name: _delete_model(base_url, n))

    if "ollama" in chosen:
        step("ollama", _uninstall_ollama)

    if "whisper" in chosen:
        def wipe_whisper() -> None:
            for p in whisper_cache_dirs():
                shutil.rmtree(p)
        step("whisper", wipe_whisper)

    if "userdata" in chosen:
        step("userdata", lambda: shutil.rmtree(data_dir()))

    return results


# ---------- 화면용 API ----------
def read_settings() -> dict:
    """DB를 잠그지 않도록 설정만 읽고 바로 닫는다 (스킬 기록을 지울 수 있어야 하므로)."""
    from .db import Store

    path = data_dir() / "skilllearner.db"
    if not path.exists():
        from .db import DEFAULT_SETTINGS
        return dict(DEFAULT_SETTINGS)
    store = Store(path)
    try:
        return store.get_settings()
    finally:
        store.close()


class UninstallApi:
    def __init__(self) -> None:
        self._window = None
        self.exit_code = EXIT_CANCEL   # 창을 그냥 닫으면 제거 취소
        self._settings = read_settings()

    def attach_window(self, window) -> None:
        self._window = window

    def get_items(self) -> dict:
        recommended = {m["name"] for m in setup.RECOMMENDED_MODELS + setup.VISION_MODELS}
        return {"ok": True, "data": collect_items(self._settings["ollama_url"], recommended)}

    def run(self, selected: list) -> dict:
        def progress(item_id: str, state: str, message: str) -> None:
            if self._window is not None:
                payload = json.dumps({"id": item_id, "state": state, "message": message}, ensure_ascii=False)
                self._window.evaluate_js(f"window.onUninstallProgress && window.onUninstallProgress({payload})")
        results = perform([str(s) for s in selected or []], self._settings["ollama_url"], progress)
        self.exit_code = EXIT_CONTINUE
        return {"ok": True, "data": results}

    def finish(self, proceed: bool) -> dict:
        self.exit_code = EXIT_CONTINUE if proceed else EXIT_CANCEL
        if self._window is not None:
            self._window.destroy()
        return {"ok": True, "data": None}
