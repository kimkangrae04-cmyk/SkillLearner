from datetime import timedelta

import pytest

from skilllearner import forge, mastery
from skilllearner.api import Api
from skilllearner.db import Store
from skilllearner.llm import parse_json_loose
from skilllearner.transcript import Segment, TranscriptError, VideoText, parse_video_id


# ---------- 링크 파싱 ----------
@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtube.com/watch?v=dQw4w9WgXcQ&t=42s&list=abc",
    "https://youtu.be/dQw4w9WgXcQ?si=xyz",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com/embed/dQw4w9WgXcQ",
    "youtube.com/live/dQw4w9WgXcQ",
    "dQw4w9WgXcQ",
])
def test_parse_video_id(url):
    assert parse_video_id(url) == "dQw4w9WgXcQ"


@pytest.mark.parametrize("url", ["https://example.com/watch?v=dQw4w9WgXcQ", "그냥 글자", "https://youtu.be/short"])
def test_parse_video_id_rejects(url):
    with pytest.raises(TranscriptError):
        parse_video_id(url)


# ---------- 망각 곡선 ----------
def test_retention_decays_and_stability_grows():
    now = mastery.now_utc()
    fresh = mastery.retention(now, 2.0, now)
    later = mastery.retention(now - timedelta(days=2), 2.0, now)
    assert fresh == pytest.approx(1.0)
    assert later == pytest.approx(0.3679, abs=1e-3)
    assert mastery.next_stability(2.0, 1.0) > 2.0
    assert mastery.next_stability(2.0, 0.0) < 2.0
    assert mastery.next_stability(2.0, 0.0) >= mastery.MIN_STABILITY


def test_days_until_review_hits_threshold():
    now = mastery.now_utc()
    days = mastery.days_until_review(now, 10.0, now)
    at_due = mastery.retention(now - timedelta(days=days), 10.0, now)
    assert at_due == pytest.approx(mastery.REVIEW_THRESHOLD, abs=1e-6)


# ---------- 텍스트 처리 ----------
def test_chunk_text_respects_limit():
    text = "가나다라. " * 3000 + "x" * 20000  # 문장부호 없는 긴 덩어리 포함
    chunks = forge.chunk_text(text, max_chars=1000)
    assert all(len(c) <= 1000 for c in chunks)
    assert sum(len(c) for c in chunks) >= len(text.replace("  ", " ").strip()) - len(chunks) * 2


def test_parse_json_loose():
    assert parse_json_loose('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_loose('결과입니다: {"a": [1,2]} 끝') == {"a": [1, 2]}
    with pytest.raises(ValueError):
        parse_json_loose("JSON 없음")


def test_normalize_quiz_drops_bad_questions():
    raw = [
        {"question": "좋은 문제", "choices": ["a", "b", "c", "d"], "answer_index": 2, "hint": "h", "explanation": "e"},
        {"question": "범위 밖 정답", "choices": ["a", "b"], "answer_index": 5, "hint": "", "explanation": ""},
        {"question": "", "choices": ["a", "b"], "answer_index": 0},
        {"question": "중복 보기", "choices": ["a", "a", "b", "c"], "answer_index": 0},
        "문자열",
    ]
    quiz = forge.normalize_quiz(raw)
    assert [q["question"] for q in quiz] == ["좋은 문제"]


def test_normalize_skill_fills_defaults():
    skill = forge.normalize_skill({"rarity": "MYTHIC", "steps": "- 하나\n- 둘"}, "영상 제목")
    assert skill["name"] == "영상 제목"
    assert skill["rarity"] == "rare"
    assert skill["steps"] == ["하나", "둘"]


# ---------- 저장소 + 퀴즈 힌트 흐름 ----------
SKILL = {"name": "정밀 칼질", "category": "요리", "rarity": "rare", "description": "d",
         "effect": "e", "steps": ["s1"], "tips": ["t1"], "practice": "p"}
QUIZ = [{"question": "q", "choices": ["a", "b", "c", "d"], "answer_index": 1,
         "hint": "힌트", "explanation": "해설"}]


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "t.db")


def test_settings_roundtrip(store):
    assert store.get_settings()["decay_enabled"] is True
    store.save_settings({"decay_enabled": False, "quiz_count": 99, "unknown": 1})
    s = store.get_settings()
    assert s["decay_enabled"] is False
    assert s["quiz_count"] == 10


def test_quiz_hint_then_reveal(store):
    sid = store.add_skill(SKILL, {"video_id": "dQw4w9WgXcQ", "title": "t", "source": "captions"}, "notes", QUIZ)
    qid = store.get_quiz(sid)[0]["id"]
    assert "answer_index" not in store.get_quiz(sid)[0]  # 정답은 화면에 미리 보내지 않는다

    first_wrong = store.check_answer(qid, 0, attempt=1)
    assert first_wrong == {"correct": False, "hint": "힌트"}

    second_wrong = store.check_answer(qid, 2, attempt=2)
    assert second_wrong["correct"] is False and second_wrong["answer_index"] == 1
    assert "hint" not in second_wrong

    right = store.check_answer(qid, 1, attempt=2)
    assert right["correct"] is True and right["explanation"] == "해설"


def test_decay_toggle_and_review(store):
    sid = store.add_skill(SKILL, {"video_id": "dQw4w9WgXcQ", "title": "t", "source": "captions"}, "n", QUIZ)
    store._conn.execute("UPDATE skills SET last_reviewed_at = ?",
                        ((mastery.now_utc() - timedelta(days=5)).isoformat(),))
    on = store.get_skill(sid, decay_enabled=True)
    off = store.get_skill(sid, decay_enabled=False)
    assert on["mastery"] < 0.2 and on["state"] == "rusty"
    assert off["mastery"] == 1.0 and off["state"] == "sharp" and off["days_until_review"] is None

    store.record_review(sid, 1.0)
    after = store.get_skill(sid, decay_enabled=True)
    assert after["mastery"] == pytest.approx(1.0, abs=1e-3)
    assert after["review_count"] == 1
    assert after["stability"] > mastery.INITIAL_STABILITY


# ---------- 습득 전체 흐름 (가짜 AI·자막) ----------
class FakeClient:
    def __init__(self, *a, **k):
        self.model = "fake"

    def list_models(self):
        return ["fake"]

    def chat(self, system, user, schema=None, temperature=0.3):
        return "- 노트"

    def chat_json(self, system, user, schema):
        if "questions" in schema["properties"]:
            return {"questions": QUIZ}
        if "sections" in schema["properties"]:
            return {"overview": "칼질 요약", "sections": [
                {"title": "고양이 손", "detail": "d", "kind": "skill", "ranges": [{"start": 0, "end": 5}]}]}
        return dict(SKILL)


def test_acquire_end_to_end(store, monkeypatch):
    import skilllearner.api as api_mod
    monkeypatch.setattr(api_mod, "OllamaClient", FakeClient)
    monkeypatch.setattr(api_mod, "get_video_text", lambda url, **k: VideoText(
        "dQw4w9WgXcQ", "칼질 강의", "채널", [Segment(0, 5, "자막 내용입니다.")], "captions", "ko"))
    api = Api(store)

    res = api.acquire("https://youtu.be/dQw4w9WgXcQ")
    assert res["ok"] and res["data"]["quiz_count"] == 1
    again = api.acquire("https://youtu.be/dQw4w9WgXcQ")
    assert again["data"]["duplicate"] is True

    skills = api.list_skills()["data"]
    assert len(skills) == 1 and skills[0]["name"] == "정밀 칼질"
    detail = api.get_skill(skills[0]["id"])["data"]
    assert detail["video_title"] == "칼질 강의" and detail["acquired_at"]
    assert detail["overview"] == "칼질 요약"
    assert detail["sections"][0]["ranges"] == [{"start": 0, "end": 5}]
    assert detail["screen_source"] == ""   # 사람이 만든 자막이라 화면 읽기를 건너뜀


def test_acquire_reports_bad_link(store):
    res = Api(store).acquire("https://example.com")
    assert res["ok"] is False and "유튜브" in res["error"]
