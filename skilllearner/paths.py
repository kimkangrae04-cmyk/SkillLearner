"""앱 데이터 폴더와 번들 리소스 경로."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "SkillLearner"


def data_dir() -> Path:
    """사용자 데이터(DB, 설정)를 저장할 폴더. OS별 표준 위치를 사용한다."""
    override = os.environ.get("SKILLLEARNER_DATA_DIR")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_NAME
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_NAME.lower()
    base.mkdir(parents=True, exist_ok=True)
    return base


def resource_path(*parts: str) -> Path:
    """PyInstaller로 묶였을 때도 동작하는 리소스 경로."""
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return root.joinpath("skilllearner", *parts)
