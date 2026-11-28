"""앱 실행: python -m skilllearner"""

from __future__ import annotations

import webview

from .api import Api
from .db import Store
from .paths import data_dir, resource_path


def main() -> None:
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
