"""Build a constrained repair proposal from verified diagnostics."""
import json
from pathlib import Path
from uuid import uuid4
from .self_repair import diagnose
from pixel_bot.magi.cli import main

def proposal(root):
    data = diagnose(root)
    ready = data["ready_candidates"]
    if not ready:
        raise RuntimeError("No verified candidate")
    return ["--dry-run", "--no-memory-write", "--goal=Evaluate explicit Python interpreter for GUI launcher",
            "--context=Read-only diagnostics; evaluate an explicit interpreter against the current launcher.",
            "--evidence=Current launcher: " + data["launcher"],
            "--evidence=" + json.dumps(data["environments"], separators=(",", ":")),
            "--evidence=Candidate interpreter: " + ready[0],
            "--constraint=No execution or file changes; require import test and rollback plan.",
            "--constraint=Preserve MAGI and existing project files."]

if __name__ == "__main__":
    root = Path.cwd()
    report = root / "workspace" / ("self-repair-" + uuid4().hex + ".json")
    report.parent.mkdir(exist_ok=True)
    raise SystemExit(main(proposal(root) + ["--provider=rules", "--report", str(report)]))
