import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from skilllearner import forge, visual
from skilllearner.api import Api
from skilllearner.db import Store
from skilllearner.transcript import Segment, VideoText


# ---------- 대본 만들기 ----------
def test_timeline_interleaves_speech_and_screen():
    segs = [Segment(130, 133, "간단히 말해서 올림픽대로가 막히면"), Segment(133, 136, "그냥 마포대기를 타면 되는 거예요")]
    screen = [visual.ScreenText(134, 137, "그냥 마포대교를 타면 되는 거예요")]
    timeline = forge.build_timeline(segs, screen)
    lines = timeline.splitlines()
    assert lines[0].startswith("[2:10] 말: 간단히 말해서 올림픽대로가 막히면 그냥 마포대기")
    assert lines[1] == "[2:14] 화면: 그냥 마포대교를 타면 되는 거예요"


def test_timeline_blocks_by_20_seconds():
    segs = [Segment(i * 5, i * 5 + 5, f"문장{i}") for i in range(10)]
    lines = forge.build_timeline(segs).splitlines()
    assert [ln.split("]")[0] for ln in lines] == ["[0:00", "[0:20", "[0:40"]


def test_chunk_lines_keeps_lines():
    text = "\n".join(f"[0:{i:02d}] 말: " + "가" * 50 for i in range(60))
    chunks = forge.chunk_lines(text, max_chars=1000)
    assert all(len(c) <= 1000 for c in chunks)
    assert sum(c.count("\n") + 1 for c in chunks) == 60


def test_context_includes_chapters_and_description():
    video = VideoText("dQw4w9WgXcQ", "영어 스피킹", "채널", [], "auto_captions", "ko",
                      "올림픽대로 마포대교 비유", 400.0, [(0.0, "인트로"), (129.0, "대체 표현")])
    ctx = forge.build_context(video)
    assert "챕터: 0:00 인트로; 2:09 대체 표현" in ctx and "설명: 올림픽대로 마포대교 비유" in ctx
    assert "길이: 6:40 (400초)" in ctx
    assert video.speech_may_have_typos


def test_normalize_sections_cleans_and_sorts():
    data = {"overview": " 개요 ", "sections": [
        {"title": "뒤", "detail": "d", "kind": "skill", "ranges": [{"start": 300, "end": 330}]},
        {"title": "앞", "detail": "d", "kind": "이상한값", "ranges": [{"start": "50", "end": 40}, {"start": 9999, "end": 9999}]},
        {"title": "", "detail": "제목 없음"},
        "문자열",
    ]}
    out = forge.normalize_sections(data, duration=400)
    assert out["overview"] == "개요"
    assert [s["title"] for s in out["sections"]] == ["앞", "뒤"]
    assert out["sections"][0]["kind"] == "knowledge"
    assert out["sections"][0]["ranges"] == [{"start": 50, "end": 50}]   # 끝<시작 보정, 길이 밖 구간 제거


# ---------- 화면 글자 ----------
def test_clean_and_merge_repeats():
    assert visual.clean_text("NONE") == ""
    assert visual.clean_text("- 마포대교\n\n  NONE. ") == "마포대교"
    merged = visual.merge_repeats([
        visual.ScreenText(0, 2, "올림픽대로가 막히면"), visual.ScreenText(2, 4, "올림픽대로가 막히면."),
        visual.ScreenText(4, 6, ""), visual.ScreenText(6, 8, "마포대교를 타면"),
    ])
    assert [(m.start, m.end, m.text) for m in merged] == [(0, 4, "올림픽대로가 막히면."), (6, 8, "마포대교를 타면")]


def test_sample_changed_frames_detects_subtitle_change(tmp_path):
    av = pytest.importorskip("av")
    from PIL import Image, ImageDraw

    path = tmp_path / "v.mp4"
    with av.open(str(path), "w") as out:
        stream = out.add_stream("mpeg4", rate=10)
        stream.width, stream.height = 320, 180
        for i in range(100):                        # 10초
            img = Image.new("RGB", (320, 180), (30, 30, 40))
            d = ImageDraw.Draw(img)
            # 4초마다 바뀌는 "자막" (화면 아래 일부만 바뀜)
            d.rectangle([60, 140, 60 + 40 * ((i // 40) + 1), 165], fill=(250, 250, 250))
            frame = av.VideoFrame.from_image(img)
            for packet in stream.encode(frame):
                out.mux(packet)
        for packet in stream.encode():
            out.mux(packet)
    frames = visual.sample_changed_frames(path, interval=1.0, max_frames=50)
    times = [round(t) for t, _ in frames]
    assert times == [0, 4, 8]


class FakeVision(BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"models": [{"name": "qwen2.5vl:7b"}]}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeVision.seen.append(req)
        body = json.dumps({"message": {"content": "그냥 마포대교를 타면 되는 거예요"}}).encode()
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def vision_server():
    FakeVision.seen = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeVision)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_vl_reader_sends_image(vision_server):
    from PIL import Image

    text = visual.read_with_vl(vision_server, "qwen2.5vl:7b", Image.new("RGB", (1280, 720)))
    assert text == "그냥 마포대교를 타면 되는 거예요"
    msg = FakeVision.seen[0]["messages"][0]
    assert msg["images"] and "Transcribe" in msg["content"]
    assert FakeVision.seen[0]["options"]["temperature"] == 0


def test_pick_engine(vision_server):
    assert visual.pick_engine("off", vision_server, "qwen2.5vl:7b", "ko")[0] is None
    assert visual.pick_engine("auto", vision_server, "qwen2.5vl:7b", "ko")[0] == "vl"
    engine, reason = visual.pick_engine("auto", "http://127.0.0.1:1", "qwen2.5vl:7b", "ko")
    assert engine is None and "qwen2.5vl:7b" in reason          # 리눅스 테스트 환경엔 Windows OCR 없음


def test_acquire_uses_screen_text_for_auto_captions(tmp_path, monkeypatch):
    import skilllearner.api as api_mod

    store = Store(tmp_path / "t.db")
    seen_prompts = []

    class Client:
        model = "fake"
        def __init__(self, *a, **k): pass
        def list_models(self): return ["fake"]
        def chat(self, system, user, schema=None, temperature=0.3): return "- 노트"
        def chat_json(self, system, user, schema):
            seen_prompts.append(user)
            if "questions" in schema["properties"]:
                return {"questions": []}
            if "sections" in schema["properties"]:
                return {"overview": "o", "sections": []}
            return {"name": "대체 표현 우회로", "category": "언어 학습", "rarity": "rare", "icon": "chat",
                    "description": "d", "effect": "e", "steps": ["s"], "tips": [], "practice": "p"}

    monkeypatch.setattr(api_mod, "OllamaClient", Client)
    monkeypatch.setattr(api_mod, "get_video_text", lambda url, **k: VideoText(
        "dQw4w9WgXcQ", "영어 스피킹", "채널", [Segment(130, 136, "그냥 마포대기를 타면 되는 거예요")],
        "auto_captions", "ko", "", 300.0))
    monkeypatch.setattr(api_mod.visual, "pick_engine", lambda *a: ("vl", ""))
    monkeypatch.setattr(api_mod.visual, "read_screen_text",
                        lambda *a, **k: [visual.ScreenText(131, 136, "그냥 마포대교를 타면 되는 거예요")])
    res = Api(store).acquire("https://youtu.be/dQw4w9WgXcQ")
    assert res["ok"] and res["data"]["screen_lines"] == 1
    assert any("화면: 그냥 마포대교를 타면" in p for p in seen_prompts)
    skill = store.get_skill(res["data"]["id"], True)
    assert skill["screen_source"] == "vl:qwen2.5vl:7b"


def test_screen_setting_validation(tmp_path):
    store = Store(tmp_path / "t.db")
    assert store.save_settings({"screen_text": "winocr"})["screen_text"] == "winocr"
    assert store.save_settings({"screen_text": "hack"})["screen_text"] == "winocr"
