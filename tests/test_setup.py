import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from skilllearner import setup
from skilllearner.api import Api
from skilllearner.db import Store


class FakeOllama(BaseHTTPRequestHandler):
    models: list[str] = []
    pull_error = False

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/api/tags":
            self._json({"models": [{"name": m} for m in self.models]})
        elif self.path == "/file.bin":
            body = b"x" * 3_000_000
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length))
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        if FakeOllama.pull_error:
            self.wfile.write(b'{"error":"pull model manifest: file does not exist"}\n')
            return
        for done in (0, 500, 1000):
            line = {"status": "pulling abc", "completed": done, "total": 1000}
            self.wfile.write((json.dumps(line) + "\n").encode())
        self.wfile.write(b'{"status":"success"}\n')
        FakeOllama.models.append(req["model"])

    def _json(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def server():
    FakeOllama.models = []
    FakeOllama.pull_error = False
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    httpd.handle_error = lambda *a: None  # 클라이언트가 먼저 끊는 취소 테스트의 잡음 숨김
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()


def test_status_when_ollama_off(monkeypatch):
    monkeypatch.setattr(setup, "ollama_executable", lambda: None)
    st = setup.status("http://127.0.0.1:1", "qwen2.5:7b")
    assert st["running"] is False and st["installed"] is False and st["model_ready"] is False


def test_status_and_pull(server):
    st = setup.status(server, "qwen2.5:7b")
    assert st["running"] is True and st["model_ready"] is False

    events = []
    setup.pull_model(server, "qwen2.5:7b", events.append)
    assert events[-1]["status"] == "success"
    assert setup.status(server, "qwen2.5:7b")["model_ready"] is True


def test_pull_error_is_reported(server):
    FakeOllama.pull_error = True
    with pytest.raises(setup.SetupError, match="모델을 받지 못했어요"):
        setup.pull_model(server, "qwen2.5:7b")


def test_pull_cancel(server):
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(setup.SetupError, match="취소"):
        setup.pull_model(server, "qwen2.5:7b", cancel=cancel)


def test_model_present_exact_match():
    assert setup.model_present("qwen2.5:7b", ["qwen2.5:7b"])
    assert not setup.model_present("qwen2.5:7b", ["qwen2.5:7b-instruct", "qwen2.5:14b"])
    assert setup.model_present("llama3", ["llama3:latest"])


def test_download_file_reports_progress(server, tmp_path):
    events = []
    out = setup.download_file(f"{server}/file.bin", tmp_path / "f.bin", events.append)
    assert out.stat().st_size == 3_000_000
    assert events[-1] == {"completed": 3_000_000, "total": 3_000_000}


def test_install_refused_off_windows(monkeypatch):
    monkeypatch.setattr(setup, "is_windows", lambda: False)
    with pytest.raises(setup.SetupError, match="Windows"):
        setup.install_ollama()


def test_api_pull_saves_model_and_rejects_unknown(server, tmp_path):
    store = Store(tmp_path / "t.db")
    store.save_settings({"ollama_url": server})
    api = Api(store)
    assert api.setup_pull_model("evil/model:latest")["ok"] is False

    res = api.setup_pull_model("qwen2.5:14b")
    assert res["ok"] and res["data"]["model_ready"] is True
    assert store.get_settings()["ollama_model"] == "qwen2.5:14b"
