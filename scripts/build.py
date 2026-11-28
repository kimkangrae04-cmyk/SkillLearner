"""설치용 실행 파일 만들기: python scripts/build.py

결과물은 dist/SkillLearner/ 폴더에 생긴다 (Windows는 SkillLearner.exe).
함께 묶인 패키지의 라이선스 파일은 dist/SkillLearner/licenses/ 에 복사한다.
"""

import importlib.metadata as md
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "SkillLearner"
BUNDLED = ["pywebview", "youtube-transcript-api", "yt-dlp", "faster-whisper", "ctranslate2",
           "av", "pillow", "winrt-runtime", "winrt-Windows.Media.Ocr", "winrt-Windows.Graphics.Imaging",
           "winrt-Windows.Storage.Streams", "winrt-Windows.Globalization", "winrt-Windows.Foundation"]
LICENSE_RE = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.I)

args = [
    sys.executable, "-m", "PyInstaller",
    "--noconfirm",
    "--windowed",
    "--name", "SkillLearner",
    "--icon", str(ROOT / "skilllearner" / "assets" / "app.ico"),
    "--add-data", f"{ROOT / 'skilllearner' / 'web'}{os.pathsep}skilllearner/web",
    "--collect-all", "webview",
    "--collect-submodules", "youtube_transcript_api",
    "--collect-submodules", "yt_dlp",
]

# 설치돼 있으면 함께 묶는다: Whisper(받아쓰기), PyAV(장면 추출), winrt(Windows OCR)
for package in ("faster_whisper", "ctranslate2", "av", "winrt"):
    if importlib.util.find_spec(package):
        args += ["--collect-all", package]

args.append(str(ROOT / "run.py"))
subprocess.run(args, check=True, cwd=ROOT)


def requirement_names(dist: md.Distribution) -> list[str]:
    names = []
    for req in dist.requires or []:
        if "extra ==" in req:
            continue
        names.append(re.split(r"[\s;<>=!~\[(]", req, maxsplit=1)[0])
    return names


def copy_licenses() -> int:
    """묶인 패키지와 그 의존성의 라이선스 파일을 licenses/<패키지>/ 로 복사한다."""
    target = DIST / "licenses"
    target.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    queue = list(BUNDLED)
    copied = 0
    while queue:
        name = queue.pop()
        key = name.lower().replace("_", "-")
        if key in seen:
            continue
        seen.add(key)
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            continue
        queue.extend(requirement_names(dist))
        for f in dist.files or []:
            if LICENSE_RE.search(f.name) or "licenses" in f.parts:
                src = Path(dist.locate_file(f))
                if src.is_file():
                    dest = target / dist.metadata["Name"] / f.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dest)
                    copied += 1
    py_license = Path(sys.base_prefix) / "LICENSE.txt"
    if py_license.exists():
        (target / "Python").mkdir(exist_ok=True)
        shutil.copy2(py_license, target / "Python" / "LICENSE.txt")
        copied += 1
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", DIST / "THIRD_PARTY_LICENSES.md")
    return copied


count = copy_licenses()
print(f"\nDone: dist/SkillLearner/ ({count} license files copied)")
