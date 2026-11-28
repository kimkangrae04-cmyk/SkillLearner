import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCKED = json.loads((ROOT / "tests" / "fixtures" / "icons_locked_v0.2.1.json").read_text(encoding="utf-8"))


def _js_object(src: str, name: str) -> dict:
    start = src.index(f"const {name}")
    block = src[start:src.index("};", start)]
    return dict(re.findall(r'^\s{2}(\w+):\s*"([^"]*)"', block, re.M))


def test_original_41_icons_are_unchanged():
    """사용자 지시: 기존 41종 아이콘은 지시 전까지 절대 변경하지 않는다."""
    src = (ROOT / "skilllearner" / "web" / "icons.js").read_text(encoding="utf-8")
    motifs = _js_object(src, "SIGIL_MOTIFS")
    frames = _js_object(src, "SIGIL_FRAMES")
    assert len(LOCKED["motifs"]) == 41
    for key, path in LOCKED["motifs"].items():
        assert motifs.get(key) == path, f"고정된 아이콘 '{key}'가 바뀌었어요"
    assert frames == LOCKED["frames"]
