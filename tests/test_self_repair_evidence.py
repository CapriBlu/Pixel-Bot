from hashlib import sha256
from types import SimpleNamespace
import pytest
from pixel_bot.developer import repair_evidence, repair_proposal, repair_rollback_test


@pytest.mark.parametrize("markers,passed", [
    ("REPLACEMENT_OK\nROLLBACK_OK\nORIGINAL_UNCHANGED\n", True),
    ("REPLACEMENT_OK\nORIGINAL_UNCHANGED\n", False),
])
def test_evidence_names_checks_and_never_grants_execution(tmp_path, monkeypatch, markers, passed):
    launcher = tmp_path / "start_gui.ps1"
    original = b"original launcher"
    launcher.write_bytes(original)
    monkeypatch.setattr(repair_evidence, "prepare", lambda root: {
        "target": str(launcher), "import_test": "passed",
        "original_sha256": sha256(original).hexdigest(),
    })
    monkeypatch.setattr(repair_evidence.subprocess, "run", lambda *a, **k:
        SimpleNamespace(returncode=0, stdout=markers, stderr=""))
    result = repair_evidence.collect(tmp_path)
    assert result["all_passed"] is passed
    assert result["execution_allowed"] is False
    assert "rollback_markers: expected=1 actual=" + str(int(passed)) in result["magi_evidence"]
    assert launcher.read_bytes() == original


def test_rollback_copy_restores_original(tmp_path, monkeypatch, capsys):
    launcher = tmp_path / "start_gui.ps1"
    original = b"original"
    launcher.write_bytes(original)
    monkeypatch.setattr(repair_rollback_test, "prepare", lambda root: {
        "target": str(launcher), "original_sha256": sha256(original).hexdigest(),
        "candidate": "replacement",
    })
    repair_rollback_test.test(tmp_path)
    assert launcher.read_bytes() == original
    assert "ROLLBACK_OK" in capsys.readouterr().out


def test_proposal_reflects_current_launcher(tmp_path, monkeypatch):
    monkeypatch.setattr(repair_proposal, "diagnose", lambda root: {
        "launcher": "explicit interpreter", "environments": [],
        "ready_candidates": ["python.exe"],
    })
    args = repair_proposal.proposal(tmp_path)
    assert "--dry-run" in args and "--no-memory-write" in args
    assert "--evidence=Current launcher: explicit interpreter" in args
