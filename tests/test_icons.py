import re
import sqlite3
from pathlib import Path

from skilllearner import forge
from skilllearner.db import Store
from skilllearner.icons import MOTIFS, guess_icon, resolve_icon

WEB = Path(__file__).resolve().parent.parent / "skilllearner" / "web"


def test_js_and_python_motif_lists_match():
    js = (WEB / "icons.js").read_text(encoding="utf-8")
    block = js[js.index("const SIGIL_MOTIFS"):js.index("};", js.index("const SIGIL_MOTIFS"))]
    js_keys = set(re.findall(r"^\s{2}(\w+):", block, re.M))
    assert js_keys == set(MOTIFS)


def test_guess_and_resolve():
    assert guess_icon("정밀 칼질", "요리") == "blade"
    assert guess_icon("깃 브랜치 전략", "프로그래밍") == "terminal"
    assert guess_icon("데드리프트 힙힌지", "운동") == "dumbbell"
    assert guess_icon("알 수 없는 것", "기타") == "star"
    assert resolve_icon("gear", "아무거나", "x") == "gear"
    assert resolve_icon("not-a-motif", "첫 문장 훅", "글쓰기") == "pen"


def test_normalize_skill_keeps_valid_icon():
    assert forge.normalize_skill({"name": "a", "icon": "camera"}, "t")["icon"] == "camera"
    assert forge.normalize_skill({"name": "칼질", "icon": "??"}, "t")["icon"] == "blade"


def test_old_database_is_migrated(tmp_path):
    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE skills (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL,
          rarity TEXT NOT NULL, description TEXT NOT NULL, effect TEXT NOT NULL, steps TEXT NOT NULL,
          tips TEXT NOT NULL, practice TEXT NOT NULL, video_id TEXT NOT NULL, video_title TEXT NOT NULL,
          channel TEXT NOT NULL DEFAULT '', transcript_source TEXT NOT NULL, notes TEXT NOT NULL,
          acquired_at TEXT NOT NULL, last_reviewed_at TEXT NOT NULL, stability REAL NOT NULL,
          review_count INTEGER NOT NULL DEFAULT 0);
        INSERT INTO skills(name, category, rarity, description, effect, steps, tips, practice, video_id,
          video_title, transcript_source, notes, acquired_at, last_reviewed_at, stability)
        VALUES('정밀 칼질','요리','rare','d','e','[]','[]','p','dQw4w9WgXcQ','t','captions','n',
          '2026-11-01T00:00:00+00:00','2026-11-01T00:00:00+00:00',2.0);
    """)
    conn.commit()
    conn.close()
    skills = Store(db).list_skills(decay_enabled=True)
    assert skills[0]["icon"] == "blade"  # 예전 스킬도 이름으로 아이콘을 받는다
