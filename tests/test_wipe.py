import pytest

from skilllearner import uninstall
from skilllearner.api import Api
from skilllearner.db import Store

SECRET = "아무도모르는비밀스킬이름"
SKILL = {"name": SECRET, "category": "요리", "rarity": "rare", "description": "d", "effect": "e",
         "steps": ["s"], "tips": [], "practice": "p", "icon": "blade"}
QUIZ = [{"question": "q", "choices": ["a", "b"], "answer_index": 0, "hint": "h", "explanation": "x"}]


@pytest.fixture
def setup_data(tmp_path, monkeypatch):
    data = tmp_path / "appdata"
    data.mkdir()
    monkeypatch.setenv("SKILLLEARNER_DATA_DIR", str(data))
    monkeypatch.setattr(uninstall.setup, "ollama_executable", lambda: None)
    store = Store(data / "skilllearner.db")
    sid = store.add_skill(SKILL, {"video_id": "dQw4w9WgXcQ", "title": "t", "source": "captions"}, "노트 " * 2000, QUIZ)
    store.record_review(sid, 1.0)
    store.set_layout(0, {str(sid): [10, 10]})
    store.set_layout(2, {str(sid): [5, 5]}, "내 프리셋")
    store.save_settings({"decay_enabled": False})
    (data / "skilllearner.log").write_text("오류 기록", encoding="utf-8")
    (data / "cache").mkdir()
    (data / "cache" / "x.bin").write_bytes(b"x")
    (data / "old-export.json").write_text("{}")
    return store, data


def test_summary_counts(setup_data):
    store, data = setup_data
    d = Api(store).data_summary()["data"]
    assert d["counts"] == {"skills": 1, "reviews": 1, "quiz": 1, "presets": 1,
                           "custom_layout": True, "custom_settings": 1}
    assert d["size"] > 0 and d["folder"] == str(data)


def test_wipe_requires_exact_confirmation(setup_data):
    store, _ = setup_data
    api = Api(store)
    assert api.delete_all_data("ㅇㅇ")["ok"] is False
    assert store.data_counts()["skills"] == 1          # 아무것도 지워지지 않음


def test_wipe_deletes_everything_unrecoverably(setup_data):
    store, data = setup_data
    res = Api(store).delete_all_data("삭제")
    assert res["ok"] and res["data"]["failed"] == 0
    assert store.data_counts() == {"skills": 0, "reviews": 0, "quiz": 0, "presets": 0,
                                   "custom_layout": False, "custom_settings": 0}
    assert store.get_settings()["decay_enabled"] is True        # 설정은 기본값으로
    # 지운 스킬 이름이 DB 파일 어디에도 남지 않는다 (복구 불가)
    raw = (data / "skilllearner.db").read_bytes()
    assert SECRET.encode("utf-8") not in raw
    assert (data / "skilllearner.log").read_text() == ""        # 로그 비움
    assert not (data / "cache").exists() and not (data / "old-export.json").exists()
    # 지운 뒤에도 앱은 그대로 쓸 수 있다
    sid = store.add_skill(SKILL, {"video_id": "dQw4w9WgXcQ", "title": "t", "source": "captions"}, "n", QUIZ)
    assert sid == 1


def test_wipe_passes_only_allowed_extras(setup_data, monkeypatch):
    store, _ = setup_data
    seen = []
    monkeypatch.setattr(uninstall, "perform", lambda ids, url, cb: seen.extend(ids) or [{"id": i, "ok": True} for i in ids])
    Api(store).delete_all_data("삭제", ["model:qwen2.5:7b", "whisper", "ollama", "app", "userdata"])
    assert seen == ["model:qwen2.5:7b", "whisper"]   # 프로그램 삭제 항목은 여기서 다루지 않는다


def test_wipe_refused_while_acquiring(setup_data):
    store, _ = setup_data
    api = Api(store)
    api._busy.acquire()
    try:
        assert api.delete_all_data("삭제")["ok"] is False
    finally:
        api._busy.release()
    assert store.data_counts()["skills"] == 1
