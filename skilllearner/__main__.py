"""앱 실행: python -m skilllearner
삭제 마법사: python -m skilllearner --uninstall  (Windows 제거 프로그램이 호출)
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import webview

from .paths import data_dir, resource_path


def _redirect_output_when_windowed(log_dir: Path) -> None:
    """창 모드 실행 파일에는 콘솔이 없어 출력이 None이다. 오류 기록을 로그 파일로 보낸다."""
    if sys.stdout is None or sys.stderr is None:
        log = open(log_dir / "skilllearner.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def run_app() -> None:
    from .api import Api
    from .db import Store

    _redirect_output_when_windowed(data_dir())
    store = Store(data_dir() / "skilllearner.db")
    api = Api(store)
    window = webview.create_window(
        "SkillLearner",
        url=str(resource_path("web", "index.html")),
        js_api=api,
        width=1280,
        height=800,
        min_size=(980, 640),
        background_color="#07080c",
    )
    api.attach_window(window)
    webview.start()


def run_uninstaller() -> int:
    from .uninstall import UninstallApi

    # 스킬 기록 폴더를 지울 수 있도록 로그는 임시 폴더에 남긴다
    _redirect_output_when_windowed(Path(tempfile.gettempdir()))
    api = UninstallApi()
    window = webview.create_window(
        "SkillLearner 삭제",
        url=str(resource_path("web", "uninstall.html")),
        js_api=api,
        width=640,
        height=800,
        min_size=(560, 600),
        background_color="#07080c",
    )
    api.attach_window(window)
    webview.start()
    return api.exit_code


def main() -> None:
    if "--uninstall" in sys.argv:
        sys.exit(run_uninstaller())
    run_app()


if __name__ == "__main__":
    main()
