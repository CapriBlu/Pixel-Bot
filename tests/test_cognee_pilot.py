from pathlib import Path
import pytest

from pixel_bot.memory import cognee_pilot as pilot


def test_pilot_rejects_non_lab(tmp_path):
    with pytest.raises(ValueError):
        pilot.configure(tmp_path)


def test_pilot_rejects_unmarked_lab(tmp_path):
    path = tmp_path / "PixelMEM001"
    path.mkdir()
    with pytest.raises(ValueError):
        pilot.configure(path)


def test_pilot_rejects_env_file(tmp_path, monkeypatch):
    path = tmp_path / "PixelMEM001"
    path.mkdir()
    (path / ".pixel-mem001-synthetic").touch()
    (path / ".env").touch()
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError):
        pilot.configure(path)


@pytest.mark.parametrize("address", [
    ("example.com", 443), ("127.0.0.1", 18947), ("::1", 18957), "pipe",
])
def test_guard_rejects_other_connections(address):
    with pytest.raises(PermissionError):
        pilot.connection_guard("socket.connect", (None, address))


def test_guard_permits_only_dedicated_model():
    pilot.connection_guard("socket.connect", (None, ("127.0.0.1", 18957)))


def test_fixture_queries_have_distinct_verifiable_markers():
    assert len(pilot.FIXTURES) == len(pilot.QUERIES) == 2
    for i, (_, marker) in enumerate(pilot.QUERIES):
        assert marker in pilot.FIXTURES[i]
        assert marker not in pilot.FIXTURES[1 - i]


def test_configuration_isolates_inherited_settings(tmp_path, monkeypatch):
    root = tmp_path / "PixelMEM001"
    root.mkdir()
    (root / ".pixel-mem001-synthetic").touch()
    fake_env = {
        "PATH": "fixture",
        "DATABASE_URL": "synthetic-do-not-use",
        "POSTHOG_API_KEY": "synthetic-do-not-use",
        "ARBITRARY_SECRET": "synthetic-do-not-use",
        "LLM_ENDPOINT": "https://example.invalid",
        "USERPROFILE": "synthetic-do-not-use",
    }
    monkeypatch.setattr(pilot.os, "environ", fake_env)
    monkeypatch.chdir(tmp_path)
    pilot.configure(root)
    assert fake_env["PATH"] == "fixture"
    assert "DATABASE_URL" not in fake_env
    assert "ARBITRARY_SECRET" not in fake_env
    assert "POSTHOG_API_KEY" not in fake_env
    assert fake_env["LLM_ENDPOINT"] == "http://127.0.0.1:18957/v1"
    assert fake_env["USERPROFILE"] == str(root / "profile")
    assert fake_env["TELEMETRY_DISABLED"] == "true"
    assert fake_env["HF_HUB_OFFLINE"] == "1"
    assert fake_env["IMPROVE_AUTO_ENABLED"] == "false"


@pytest.mark.parametrize("event", ["socket.getaddrinfo","socket.gethostbyname","socket.gethostbyname_ex"])
def test_guard_denies_external_dns(event):
    with pytest.raises(PermissionError):
        pilot.connection_guard(event, ("example.invalid",))
    pilot.connection_guard(event, ("127.0.0.1",))


def test_guard_denies_external_datagram():
    with pytest.raises(PermissionError):
        pilot.connection_guard("socket.sendto", (None, ("192.0.2.1", 53)))


def test_guard_real_python_audit_hook():
    import subprocess
    import sys
    script = """
import socket, sys
from pixel_bot.memory.cognee_pilot import connection_guard
sys.addaudithook(connection_guard)
actions = [
    lambda: socket.getaddrinfo('example.invalid', 443),
    lambda: socket.socket().connect(('192.0.2.1', 443)),
    lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b'synthetic', ('192.0.2.1', 53)),
]
for action in actions:
    try:
        action()
    except PermissionError:
        pass
    else:
        raise AssertionError('external network operation allowed')
a,b=socket.socketpair()
a.sendall(b'x')
assert b.recv(1)==b'x'
a.close(); b.close()
print('3/3 denied')
"""
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run([sys.executable, "-c", script],
                            cwd=root, env={**__import__("os").environ, "PYTHONPATH": str(root / "src")},
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert "3/3 denied" in result.stdout
