"""SQLite 저장소: 스킬, 퀴즈, 복습 기록, 설정."""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from . import mastery
from .icons import resolve_icon

DEFAULT_SETTINGS = {
    "decay_enabled": True,          # 망각 곡선 켜기/끄기
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:7b",
    "output_language": "ko",
    "use_whisper": True,
    "whisper_model": "small",
    "quiz_count": 5,
    "screen_text": "auto",          # 화면 글자 읽기: auto | vl | winocr | off
    "vision_model": "qwen2.5vl:7b",
    "screen_text_always": False,    # 사람이 만든 자막이 있어도 화면 글자를 읽을지
}

CHOICES = {"screen_text": {"auto", "vl", "winocr", "off"}, "output_language": {"ko", "en"}}

SCHEMA = """
CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    rarity TEXT NOT NULL,
    description TEXT NOT NULL,
    effect TEXT NOT NULL,
    steps TEXT NOT NULL,
    tips TEXT NOT NULL,
    practice TEXT NOT NULL,
    video_id TEXT NOT NULL,
    video_title TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT '',
    transcript_source TEXT NOT NULL,
    notes TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    last_reviewed_at TEXT NOT NULL,
    stability REAL NOT NULL,
    review_count INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    question TEXT NOT NULL,
    choices TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    hint TEXT NOT NULL,
    explanation TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    reviewed_at TEXT NOT NULL,
    score REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS layouts (
    slot INTEGER PRIMARY KEY,          -- 0: 지금 배치, 1~3: 프리셋
    name TEXT NOT NULL,
    positions TEXT NOT NULL,           -- {"스킬 id": [x, y]}
    saved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Store:
    def __init__(self, path: Path | str):
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        self._conn.executescript(SCHEMA)
        self._migrate()
        self._lock = threading.Lock()  # pywebview는 API 호출을 여러 스레드에서 실행한다

    # ---------- 내 데이터 완전히 삭제 ----------
    WIPE_TABLES = ("reviews", "quiz_questions", "skills", "layouts", "settings")

    def data_counts(self) -> dict:
        with self._lock:
            count = lambda t: self._conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            return {
                "skills": count("skills"),
                "reviews": count("reviews"),
                "quiz": count("quiz_questions"),
                "presets": self._conn.execute(
                    "SELECT COUNT(*) FROM layouts WHERE slot IN (1, 2, 3)").fetchone()[0],
                "custom_layout": self._conn.execute(
                    "SELECT COUNT(*) FROM layouts WHERE slot = 0").fetchone()[0] > 0,
                "custom_settings": count("settings"),
            }

    def wipe_all(self) -> None:
        """모든 표의 내용을 지우고, 지운 자리까지 덮어써서 파일에서 복구할 수 없게 한다."""
        with self._lock:
            self._conn.execute("PRAGMA secure_delete = ON")   # 지운 내용을 0으로 덮어쓴다
            with self._conn:
                for table in self.WIPE_TABLES:
                    self._conn.execute(f"DELETE FROM {table}")
                self._conn.execute("DELETE FROM sqlite_sequence")   # 번호도 처음부터
            self._conn.execute("VACUUM")                            # 빈 페이지를 없애 파일을 새로 쓴다

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _migrate(self) -> None:
        cols = {r["name"] for r in self._conn.execute("PRAGMA table_info(skills)")}
        added = {
            "icon": "TEXT NOT NULL DEFAULT ''",              # v0.2.1 스킬 아이콘
            "sections": "TEXT NOT NULL DEFAULT '[]'",        # v0.2.3 구간별 핵심
            "overview": "TEXT NOT NULL DEFAULT ''",
            "screen_source": "TEXT NOT NULL DEFAULT ''",     # v0.2.3 화면 글자 읽기에 쓴 엔진
        }
        for name, decl in added.items():
            if name not in cols:
                self._conn.execute(f"ALTER TABLE skills ADD COLUMN {name} {decl}")
        self._conn.commit()

    # ---------- 설정 ----------
    def get_settings(self) -> dict:
        with self._lock:
            rows = self._conn.execute("SELECT key, value FROM settings").fetchall()
        settings = dict(DEFAULT_SETTINGS)
        for row in rows:
            if row["key"] in settings:
                settings[row["key"]] = json.loads(row["value"])
        return settings

    def save_settings(self, values: dict) -> dict:
        current = self.get_settings()
        with self._lock, self._conn:
            for key, value in values.items():
                if key not in DEFAULT_SETTINGS:
                    continue
                expected = type(DEFAULT_SETTINGS[key])
                if expected is bool:
                    value = bool(value)
                elif expected is int:
                    value = max(1, min(10, int(value)))
                else:
                    value = str(value).strip() or current[key]
                    if key in CHOICES and value not in CHOICES[key]:
                        value = current[key]
                self._conn.execute(
                    "INSERT INTO settings(key, value) VALUES(?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value)),
                )
        return self.get_settings()

    # ---------- 스킬 ----------
    def add_skill(self, skill: dict, video: dict, notes: str, quiz: list[dict],
                  extras: dict | None = None) -> int:
        now = mastery.now_utc().isoformat()
        with self._lock, self._conn:
            cur = self._conn.execute(
                """INSERT INTO skills(name, category, rarity, description, effect, steps, tips,
                   practice, video_id, video_title, channel, transcript_source, notes,
                   acquired_at, last_reviewed_at, stability, icon)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (skill["name"], skill["category"], skill["rarity"], skill["description"],
                 skill["effect"], json.dumps(skill["steps"], ensure_ascii=False),
                 json.dumps(skill["tips"], ensure_ascii=False), skill["practice"],
                 video["video_id"], video["title"], video.get("channel", ""),
                 video["source"], notes, now, now, mastery.INITIAL_STABILITY,
                 resolve_icon(skill.get("icon"), skill["name"], skill["category"])),
            )
            skill_id = cur.lastrowid
            self._insert_quiz(skill_id, quiz)
            extras = extras or {}
            self._conn.execute(
                "UPDATE skills SET sections = ?, overview = ?, screen_source = ? WHERE id = ?",
                (json.dumps((extras.get("summary") or {}).get("sections", []), ensure_ascii=False),
                 (extras.get("summary") or {}).get("overview", ""), extras.get("screen_source", ""), skill_id))
        return skill_id

    def _insert_quiz(self, skill_id: int, quiz: list[dict]) -> None:
        self._conn.executemany(
            """INSERT INTO quiz_questions(skill_id, question, choices, answer_index, hint, explanation)
               VALUES(?,?,?,?,?,?)""",
            [(skill_id, q["question"], json.dumps(q["choices"], ensure_ascii=False),
              q["answer_index"], q["hint"], q["explanation"]) for q in quiz],
        )

    def set_summary(self, skill_id: int, summary: dict, screen_source: str | None = None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE skills SET sections = ?, overview = ? WHERE id = ?",
                (json.dumps(summary.get("sections", []), ensure_ascii=False), summary.get("overview", ""), skill_id))
            if screen_source is not None:
                self._conn.execute("UPDATE skills SET screen_source = ? WHERE id = ?", (screen_source, skill_id))

    def replace_quiz(self, skill_id: int, quiz: list[dict]) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM quiz_questions WHERE skill_id = ?", (skill_id,))
            self._insert_quiz(skill_id, quiz)

    def find_by_video(self, video_id: str) -> int | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT id FROM skills WHERE video_id = ?", (video_id,)).fetchone()
        return row["id"] if row else None

    def list_skills(self, decay_enabled: bool) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM skills ORDER BY acquired_at DESC").fetchall()
        return [self._present(row, decay_enabled, full=False) for row in rows]

    def get_skill(self, skill_id: int, decay_enabled: bool) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM skills WHERE id = ?", (skill_id,)).fetchone()
        return self._present(row, decay_enabled, full=True) if row else None

    def get_notes(self, skill_id: int) -> str:
        with self._lock:
            row = self._conn.execute("SELECT notes FROM skills WHERE id = ?", (skill_id,)).fetchone()
        return row["notes"] if row else ""

    def delete_skill(self, skill_id: int) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM skills WHERE id = ?", (skill_id,))

    def _present(self, row: sqlite3.Row, decay_enabled: bool, full: bool) -> dict:
        value = mastery.retention(row["last_reviewed_at"], row["stability"]) if decay_enabled else 1.0
        data = {
            "id": row["id"],
            "name": row["name"],
            "category": row["category"],
            "rarity": row["rarity"],
            "icon": resolve_icon(row["icon"], row["name"], row["category"]),
            "description": row["description"],
            "acquired_at": row["acquired_at"],
            "last_reviewed_at": row["last_reviewed_at"],
            "review_count": row["review_count"],
            "mastery": round(value, 3),
            "state": mastery.state_label(value) if decay_enabled else "sharp",
            "days_until_review": (round(mastery.days_until_review(
                row["last_reviewed_at"], row["stability"]), 1) if decay_enabled else None),
        }
        if full:
            data.update({
                "effect": row["effect"],
                "steps": json.loads(row["steps"]),
                "tips": json.loads(row["tips"]),
                "practice": row["practice"],
                "video_id": row["video_id"],
                "video_title": row["video_title"],
                "channel": row["channel"],
                "transcript_source": row["transcript_source"],
                "screen_source": row["screen_source"],
                "overview": row["overview"],
                "sections": json.loads(row["sections"] or "[]"),
                "stability": round(row["stability"], 2),
                "history": self._history(row["id"]),
                "quiz_count": self._quiz_count(row["id"]),
            })
        return data

    def _history(self, skill_id: int) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT reviewed_at, score FROM reviews WHERE skill_id = ? ORDER BY reviewed_at DESC LIMIT 20",
                (skill_id,)).fetchall()
        return [dict(r) for r in rows]

    def _quiz_count(self, skill_id: int) -> int:
        with self._lock:
            return self._conn.execute(
                "SELECT COUNT(*) FROM quiz_questions WHERE skill_id = ?", (skill_id,)).fetchone()[0]

    # ---------- 스킬 맵 배치 ----------
    PRESET_SLOTS = (1, 2, 3)

    @staticmethod
    def _clean_positions(positions: dict) -> dict:
        clean = {}
        for key, value in (positions or {}).items():
            try:
                x, y = float(value[0]), float(value[1])
                clean[str(int(key))] = [round(x, 1), round(y, 1)]
            except (TypeError, ValueError, IndexError):
                continue
        return clean

    def get_layout(self, slot: int = 0) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM layouts WHERE slot = ?", (int(slot),)).fetchone()
        if row is None:
            return None
        return {"slot": row["slot"], "name": row["name"],
                "positions": json.loads(row["positions"]), "saved_at": row["saved_at"]}

    def set_layout(self, slot: int, positions: dict, name: str = "") -> dict:
        slot = int(slot)
        if slot not in (0, *self.PRESET_SLOTS):
            raise ValueError("프리셋 슬롯은 1, 2, 3번만 있어요.")
        clean = self._clean_positions(positions)
        name = (str(name).strip() or (f"프리셋 {slot}" if slot else "지금 배치"))[:30]
        now = mastery.now_utc().isoformat()
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO layouts(slot, name, positions, saved_at) VALUES(?,?,?,?) "
                "ON CONFLICT(slot) DO UPDATE SET name=excluded.name, positions=excluded.positions, "
                "saved_at=excluded.saved_at",
                (slot, name, json.dumps(clean), now))
        return self.get_layout(slot)

    def delete_layout(self, slot: int) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM layouts WHERE slot = ?", (int(slot),))

    def list_presets(self) -> list[dict]:
        presets = []
        for slot in self.PRESET_SLOTS:
            layout = self.get_layout(slot)
            presets.append({"slot": slot, "empty": layout is None,
                            "name": layout["name"] if layout else "",
                            "saved_at": layout["saved_at"] if layout else None,
                            "count": len(layout["positions"]) if layout else 0})
        return presets

    # ---------- 퀴즈 ----------
    def get_quiz(self, skill_id: int) -> list[dict]:
        """정답은 빼고 문제와 보기만 돌려준다 (채점은 check_answer에서)."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, question, choices FROM quiz_questions WHERE skill_id = ? ORDER BY id",
                (skill_id,)).fetchall()
        return [{"id": r["id"], "question": r["question"], "choices": json.loads(r["choices"])}
                for r in rows]

    def check_answer(self, question_id: int, choice: int, attempt: int) -> dict:
        """첫 번째로 틀리면 힌트만, 두 번째로 틀리면 정답과 해설을 돌려준다."""
        with self._lock:
            row = self._conn.execute(
                "SELECT answer_index, hint, explanation FROM quiz_questions WHERE id = ?",
                (question_id,)).fetchone()
        if row is None:
            raise ValueError("문제를 찾지 못했어요.")
        correct = int(choice) == row["answer_index"]
        result = {"correct": correct}
        if correct or attempt >= 2:
            result.update(answer_index=row["answer_index"], explanation=row["explanation"])
        else:
            result["hint"] = row["hint"]
        return result

    def record_review(self, skill_id: int, score: float) -> None:
        score = max(0.0, min(1.0, float(score)))
        now = mastery.now_utc().isoformat()
        with self._lock, self._conn:
            row = self._conn.execute(
                "SELECT stability FROM skills WHERE id = ?", (skill_id,)).fetchone()
            if row is None:
                raise ValueError("스킬을 찾지 못했어요.")
            self._conn.execute(
                "UPDATE skills SET stability = ?, last_reviewed_at = ?, review_count = review_count + 1 "
                "WHERE id = ?",
                (mastery.next_stability(row["stability"], score), now, skill_id))
            self._conn.execute(
                "INSERT INTO reviews(skill_id, reviewed_at, score) VALUES(?,?,?)",
                (skill_id, now, score))
