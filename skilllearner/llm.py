"""로컬 Ollama 서버와 통신한다. 외부 라이브러리 없이 표준 라이브러리만 쓴다."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any


class LLMError(Exception):
    """로컬 AI 호출 실패. 메시지는 사용자에게 그대로 보여준다."""


class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:7b",
                 timeout: float = 600):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _request(self, path: str, payload: dict | None = None, timeout: float | None = None) -> dict:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            self.base_url + path, data=data,
            headers={"Content-Type": "application/json"},
            method="POST" if data is not None else "GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "ignore")
            if exc.code == 404 and "model" in body:
                raise LLMError(
                    f"'{self.model}' 모델이 설치돼 있지 않아요. 터미널에서 "
                    f"`ollama pull {self.model}`을 실행해 주세요.") from exc
            raise LLMError(f"로컬 AI가 오류를 돌려줬어요 ({exc.code}): {body[:200]}") from exc
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            raise LLMError(
                f"로컬 AI({self.base_url})에 연결하지 못했어요. Ollama가 실행 중인지 확인해 주세요.") from exc

    def list_models(self) -> list[str]:
        data = self._request("/api/tags", timeout=5)
        return sorted(m["name"] for m in data.get("models", []))

    def chat(self, system: str, user: str, schema: dict | None = None,
             temperature: float = 0.3) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            "options": {"temperature": temperature, "num_ctx": 8192},
        }
        if schema is not None:
            payload["format"] = schema
        data = self._request("/api/chat", payload)
        return data.get("message", {}).get("content", "")

    def chat_json(self, system: str, user: str, schema: dict) -> dict:
        last_error: Exception | None = None
        for _ in range(2):  # 작은 모델은 가끔 JSON을 깨뜨리므로 한 번 더 시도
            raw = self.chat(system, user, schema=schema)
            try:
                return parse_json_loose(raw)
            except ValueError as exc:
                last_error = exc
        raise LLMError(f"AI 응답을 해석하지 못했어요. 더 큰 모델을 써 보세요. ({last_error})")


def parse_json_loose(raw: str) -> dict:
    """코드 블록이나 앞뒤 잡음이 섞인 JSON도 최대한 읽어 낸다."""
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("JSON 객체가 없습니다")
        try:
            value = json.loads(text[start:end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError(str(exc)) from exc
    if not isinstance(value, dict):
        raise ValueError("JSON 객체가 아닙니다")
    return value
