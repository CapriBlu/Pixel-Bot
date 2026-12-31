"""Collect fresh, reproducible repair evidence without changing the launcher."""
import hashlib
import json
import subprocess
import sys
import os
from pathlib import Path
from .repair_preview import prepare

def collect(root):
    root = Path(root).resolve()
    plan = prepare(root)
    target = Path(plan["target"])
    before = hashlib.sha256(target.read_bytes()).hexdigest()
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    result = subprocess.run([sys.executable, "-m", "pixel_bot.developer.repair_rollback_test"], cwd=root, env=env, capture_output=True, text=True, timeout=60)
    after = hashlib.sha256(target.read_bytes()).hexdigest()
    checks = {"import": plan["import_test"] == "passed", "rollback_exit": result.returncode == 0, "rollback_markers": {"REPLACEMENT_OK", "ROLLBACK_OK", "ORIGINAL_UNCHANGED"}.issubset(set(result.stdout.splitlines())), "original_hash": before == after == plan["original_sha256"]}
    return {"checks": checks, "sha256_before": before, "sha256_after": after, "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr, "magi_evidence": [name+": expected=1 actual="+str(int(v)) for name,v in checks.items()], "all_passed": all(checks.values()), "execution_allowed": False}

if __name__ == "__main__":
    report = collect(Path.cwd())
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["all_passed"] else 1)
