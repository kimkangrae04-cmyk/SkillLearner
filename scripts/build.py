"""설치용 실행 파일 만들기: python scripts/build.py

결과물은 dist/SkillLearner/ 폴더에 생긴다 (Windows는 SkillLearner.exe).
"""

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
    str(ROOT / "run.py"),
]

subprocess.run(args, check=True, cwd=ROOT)
print("\n완료: dist/SkillLearner/")
