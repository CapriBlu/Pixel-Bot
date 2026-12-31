"""Test reversible launcher replacement on an isolated copy."""
import hashlib
import tempfile
from pathlib import Path
from .repair_preview import prepare

def digest(data):
    return hashlib.sha256(data).hexdigest()

def test(root):
    plan = prepare(root)
    original = Path(plan["target"]).read_bytes()
    assert digest(original) == plan["original_sha256"]
    with tempfile.TemporaryDirectory(prefix="pixel-repair-") as folder:
        target = Path(folder) / "start_gui.ps1"
        backup = Path(folder) / "start_gui.ps1.bak"
        target.write_bytes(original)
        backup.write_bytes(target.read_bytes())
        assert digest(backup.read_bytes()) == plan["original_sha256"]
        candidate = plan["candidate"].encode("utf-8")
        try:
            target.write_bytes(candidate)
            assert target.read_bytes() == candidate
            print("REPLACEMENT_OK")
        finally:
            target.write_bytes(backup.read_bytes())
        assert digest(target.read_bytes()) == plan["original_sha256"]
        print("ROLLBACK_OK")
    assert Path(plan["target"]).read_bytes() == original
    print("ORIGINAL_UNCHANGED")

if __name__ == "__main__":
    test(Path.cwd())
