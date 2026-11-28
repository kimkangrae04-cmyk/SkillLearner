"""앱 실행: python -m skilllearner"""

from __future__ import annotations

import sys

import webview

from .api import Api
from .db import Store
from .paths import data_dir, resource_path


def _redirect_output_when_windowed() -> None:
    """창 모드 실행 파일에는 콘솔이 없어 출력이 None이다. 오류 기록을 로그 파일로 보낸다."""
    if sys.stdout is None or sys.stderr is None:
        log = open(data_dir() / "skilllearner.log", "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def main() -> None:
    _redirect_output_when_windowed()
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


if __name__ == "__main__":
    main()
