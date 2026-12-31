"""Prepare a reversible launcher repair without applying it."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from .self_repair import diagnose

def prepare(root):
    root = Path(root).resolve()
    target = root / "start_gui.ps1"
    original = target.read_bytes()
    data = diagnose(root)
    if not data["ready_candidates"]:
        raise RuntimeError("No verified interpreter")
    interpreter = data["ready_candidates"][0]
    import os
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    subprocess.run([interpreter, "-c", "import pixel_bot.interface.control_center"], cwd=root, env=env, check=True, timeout=30)
    proposed = "$ErrorActionPreference = 'Stop'\nSet-Location $PSScriptRoot\n$env:PYTHONPATH = Join-Path $PSScriptRoot 'src'\n& '" + interpreter.replace("'", "''") + "' -m pixel_bot.interface.control_center\n"
    return {"target": str(target), "original_sha256": hashlib.sha256(original).hexdigest(), "candidate": proposed, "import_test": "passed", "mode": "preview_only", "execution_allowed": False}

if __name__ == "__main__":
    print(json.dumps(prepare(Path.cwd()), indent=2))
