import json
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

import pytest

from pixel_bot.magi.local_llama import MODEL, LocalConfig, LocalError, LocalLlama


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.server.paths.append(self.path)
            self.server.started.set()
            status, body = self.server.answers[self.path]
            if status == 0:
                self.server.stop.wait(2)
                return
            self.send_response(status)
            self.send_header("Location", "http://127.0.0.1:1/")
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_POST(self):
            self.server.body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.do_GET()

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as httpd:
        httpd.paths, httpd.started, httpd.stop = [], Event(), Event()
        httpd.answers = {
            "/health": (200, {"status": "ok"}),
            "/v1/models": (200, {"data": [{"id": MODEL}]}),
            "/v1/chat/completions": (200, {"ok": True}),
        }
        thread = Thread(target=httpd.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield httpd
        finally:
            httpd.stop.set()
            httpd.shutdown()
            thread.join()


def test_loopback(server, monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    client = LocalLlama(LocalConfig(enabled=True, port=server.server_port))
    client.check()
    assert client.complete([{"content": "perché"}], {}) == {"ok": True}
    assert server.paths == list(server.answers)
    assert server.body["max_tokens"] == 192
    assert server.body["messages"][0]["content"] == "perché"
    assert "tools" not in server.body


@pytest.mark.parametrize("reply,code", [
    ((302, {}), "http_302"), ((200, {}), "unhealthy"),
    ((200, {"text": "a" * 33000}), "oversize"), ((0, {}), "timeout"),
])
def test_fail_closed(server, reply, code):
    server.answers["/health"] = reply
    with pytest.raises(LocalError, match=code):
        LocalLlama(LocalConfig(True, server.server_port, timeout=0.4)).check()
    assert server.paths == ["/health"]


def test_wrong_model(server):
    server.answers["/v1/models"] = (200, {"data": [{"id": "different"}]})
    with pytest.raises(LocalError, match="wrong_model"):
        LocalLlama(LocalConfig(True, server.server_port)).check()


def test_cancel_in_flight(server):
    server.answers["/health"] = (0, {})
    client = LocalLlama(LocalConfig(True, server.server_port))
    worker = Thread(target=lambda: (server.started.wait(1), client.cancel.set()))
    worker.start()
    with pytest.raises(LocalError, match="cancelled"):
        client.check()
    worker.join()


def test_offline():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        with pytest.raises(LocalError, match="connection"):
            LocalLlama(LocalConfig(True, sock.getsockname()[1])).check()


def test_disabled_and_context(server):
    with pytest.raises(LocalError, match="disabled"):
        LocalLlama(LocalConfig(port=server.server_port)).check()
    with pytest.raises(LocalError, match="context"):
        LocalLlama(LocalConfig(True, server.server_port)).complete([{"content": "à"*900}], {})
    assert not server.paths


@pytest.mark.parametrize("options", [dict(port=0), dict(timeout=float("nan")),
                                    dict(max_tokens=999), dict(context=9000), dict(enabled="1")])
def test_invalid_config(options):
    with pytest.raises(ValueError):
        LocalConfig(**options)
