"""Bounded llama.cpp transport. No credentials, proxies, redirects or tool calls."""
from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException
from threading import Event, Thread
from time import monotonic

MAX_BODY = 32_768
MODEL = "NVIDIA-Nemotron3-Nano-4B-Q4_K_M.gguf"


class LocalError(Exception):
    """Only fixed diagnostic codes may cross the reporting boundary."""


def _unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate")
        result[key] = value
    return result


def decode(raw: str) -> dict:
    try:
        data = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise LocalError("json") from None
    if not isinstance(data, dict):
        raise LocalError("object")
    return data


@dataclass(frozen=True)
class LocalConfig:
    enabled: bool = False
    port: int = 18947
    timeout: float = 15
    max_tokens: int = 192
    context: int = 2048

    def __post_init__(self):
        if type(self.enabled) is not bool or type(self.port) is not int or not 1 <= self.port <= 65535:
            raise ValueError("Invalid local configuration")
        if type(self.timeout) not in (int, float) or not 0 < self.timeout <= 120:
            raise ValueError("Invalid timeout")
        if type(self.max_tokens) is not int or not 64 <= self.max_tokens <= 384:
            raise ValueError("Invalid token limit")
        if type(self.context) is not int or not 1024 <= self.context <= 2048:
            raise ValueError("Invalid context limit")


class LocalLlama:
    def __init__(self, config: LocalConfig, cancel: Event | None = None, *, model: str | None = None):
        self.model = model or MODEL
        self.config = config
        self.cancel = cancel if cancel is not None else Event()

    def _request(self, path: str, payload: dict | None = None) -> dict:
        if not self.config.enabled:
            raise LocalError("disabled")
        if self.cancel.is_set():
            raise LocalError("cancelled")
        body = json.dumps(payload, ensure_ascii=False).encode() if payload else None
        conn = HTTPConnection("127.0.0.1", self.config.port, timeout=self.config.timeout)
        stop = Event()
        deadline = monotonic() + self.config.timeout

        # A socket timeout alone does not stop a slowly trickling response.
        def interrupt(sock):
            while not stop.wait(0.05):
                if self.cancel.is_set() or monotonic() >= deadline:
                    try:
                        sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                    return

        try:
            conn.connect()
            Thread(target=interrupt, args=(conn.sock,), daemon=True).start()
            if self.cancel.is_set():
                raise LocalError("cancelled")
            conn.request("POST" if body else "GET", path, body, {"Content-Type": "application/json"})
            with conn.getresponse() as response:
                if response.status != 200:
                    raise LocalError(f"http_{response.status}")
                raw = response.read(MAX_BODY + 1)
                if len(raw) > MAX_BODY:
                    raise LocalError("oversize")
                if response.length:
                    raise LocalError("incomplete")
        except TimeoutError:
            raise LocalError("timeout") from None
        except (HTTPException, OSError):
            if self.cancel.is_set():
                raise LocalError("cancelled") from None
            if monotonic() >= deadline:
                raise LocalError("timeout") from None
            raise LocalError("connection") from None
        finally:
            stop.set()
            conn.close()
        if self.cancel.is_set() or monotonic() >= deadline:
            raise LocalError("cancelled" if self.cancel.is_set() else "timeout")
        try:
            return decode(raw.decode("utf-8"))
        except UnicodeError:
            raise LocalError("encoding") from None

    def check(self):
        if self._request("/health").get("status") != "ok":
            raise LocalError("unhealthy")
        models = self._request("/v1/models").get("data")
        if not isinstance(models, list) or not any(
            isinstance(item, dict) and item.get("id") == self.model for item in models
        ):
            raise LocalError("wrong_model")

    def complete(self, messages: list[dict], schema: dict) -> dict:
        # UTF-8 bytes conservatively bound text tokens. Reserve chat template space.
        size = sum(len(m["content"].encode()) for m in messages)
        if size + self.config.max_tokens + 160 > self.config.context:
            raise LocalError("context")
        return self._request("/v1/chat/completions", {
            "model": self.model, "messages": messages, "stream": False,
            "max_tokens": self.config.max_tokens, "temperature": 0,
            "response_format": {"type": "json_object", "schema": schema},
        })
