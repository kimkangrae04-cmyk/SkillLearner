import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from skilllearner import uninstall
from skilllearner.db import Store


class FakeOllama(BaseHTTPRequestHandler):
    models = {"qwen2.5:7b": 4_700_000_000, "llama3.2:latest": 2_000_000_000}
    deleted: list[str] = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = json.dumps({"models": [{"name": n, "size": s} for n, s in self.models.items()]}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_DELETE(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.deleted.append(req["model"])
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()


@pytest.fixture
def server():
    FakeOllama.deleted = []
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    data = tmp_path / "appdata"
    monkeypatch.setenv("SKILLLEARNER_DATA_DIR", str(data))
    hub = tmp_path / "hf" / "hub"
    whisper = hub / "models--Systran--faster-whisper-small"
    whisper.mkdir(parents=True)
    (whisper / "model.bin").write_bytes(b"x" * 1000)
    (hub / "models--other--model").mkdir()
    monkeypatch.setenv("HF_HUB_CACHE", str(hub))
    monkeypatch.setattr(uninstall.setup, "ollama_executable", lambda: None)
    data.mkdir(parents=True)
    Store(data / "skilllearner.db").close()
    return tmp_path


def test_folder_size(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f").write_bytes(b"1234")
    (tmp_path / "g").write_bytes(b"12")
    assert uninstall.folder_size(tmp_path) == 6
    assert uninstall.folder_size(tmp_path / "missing") == 0


def test_collect_items(server, fake_home):
    data = uninstall.collect_items(server, {"qwen2.5:7b"})
    items = {i["id"]: i for i in data["items"]}
    assert items["app"]["locked"] is True
    assert items["model:qwen2.5:7b"]["size"] == 4_700_000_000
    assert "SkillLearner" in items["model:qwen2.5:7b"]["desc"]
    assert "다른 프로그램" in items["model:llama3.2:latest"]["desc"]
    assert items["whisper"]["size"] == 1000 and items["whisper"]["desc"] == "small"
    assert "ollama" not in items          # 설치돼 있지 않으면 항목이 없다
    assert items["userdata"]["checked"] is False   # 스킬 기록은 기본으로 남긴다
    assert all(not i["checked"] for k, i in items.items() if k.startswith("model:"))


def test_perform_deletes_only_selected(server, fake_home):
    events = []
    results = uninstall.perform(
        ["app", "model:qwen2.5:7b", "whisper"], server, lambda *e: events.append(e))
    assert FakeOllama.deleted == ["qwen2.5:7b"]
    assert all(r["ok"] for r in results)
    hub = fake_home / "hf" / "hub"
    assert not (hub / "models--Systran--faster-whisper-small").exists()
    assert (hub / "models--other--model").exists()          # 다른 모델은 건드리지 않는다
    assert (fake_home / "appdata" / "skilllearner.db").exists()  # 선택 안 한 스킬 기록은 남는다
    assert ("model:qwen2.5:7b", "done", "") in events


def test_perform_userdata_and_error_reporting(fake_home):
    results = uninstall.perform(["userdata", "model:gone"], "http://127.0.0.1:1", lambda *e: None)
    by_id = {r["id"]: r for r in results}
    assert by_id["userdata"]["ok"] is True
    assert not (fake_home / "appdata" / "skilllearner.db").exists()
    assert by_id["model:gone"]["ok"] is False      # 실패해도 나머지는 계속 진행


def test_uninstall_api_exit_codes(fake_home, server, monkeypatch):
    api = uninstall.UninstallApi()
    assert api.exit_code == uninstall.EXIT_CANCEL   # 창을 그냥 닫으면 취소
    api.finish(True)
    assert api.exit_code == uninstall.EXIT_CONTINUE
    api.finish(False)
    assert api.exit_code == uninstall.EXIT_CANCEL
