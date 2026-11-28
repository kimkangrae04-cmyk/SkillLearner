"""설치용 실행 파일 만들기: python scripts/build.py

결과물은 dist/SkillLearner/ 폴더에 생긴다 (Windows는 SkillLearner.exe).
"""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

args = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",
    "--windowed",
    "--name", "SkillLearner",
    "--add-data", f"{ROOT / 'skilllearner' / 'web'}{os.pathsep}skilllearner/web",
    "--collect-all", "webview",
    "--collect-submodules", "youtube_transcript_api",
    "--collect-submodules", "yt_dlp",
]

# Whisper가 설치돼 있으면 함께 묶는다 (자막 없는 영상 받아쓰기용)
for package in ("faster_whisper", "ctranslate2"):
    if importlib.util.find_spec(package):
        args += ["--collect-all", package]

args.append(str(ROOT / "run.py"))

subprocess.run(args, check=True, cwd=ROOT)
print("\nDone: dist/SkillLearner/")
