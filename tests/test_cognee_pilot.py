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
