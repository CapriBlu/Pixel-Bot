"""Read-only Python environment diagnostics for Pixel Bot."""
import json
import subprocess
import sys
from pathlib import Path

def diagnose(root):
    root = Path(root).resolve()
    launcher = (root / "start_gui.ps1").read_text(encoding="utf-8-sig")
    modules = ["mss", "PIL", "pyautogui", "pygetwindow", "pyperclip", "dotenv"]
    candidates = [Path(sys.executable), root / ".venv/Scripts/python.exe", root.parent / "Pixel-Bot/.venv/Scripts/python.exe"]
    probe = "import importlib.util,json; print(json.dumps({m:importlib.util.find_spec(m) is not None for m in " + repr(modules) + "}))"
    results = []
    for path in dict.fromkeys(candidates):
        row = {"python": str(path), "exists": path.is_file()}
        if row["exists"]:
            try:
                p = subprocess.run([str(path), "-I", "-c", probe], capture_output=True, text=True, timeout=15, check=True)
                row["modules"] = json.loads(p.stdout)
                row["ready"] = all(row["modules"].values())
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                row["error"] = str(exc)
        results.append(row)
    return {"launcher": launcher, "environments": results, "ready_candidates": [r["python"] for r in results if r.get("ready")], "mode": "read_only"}

if __name__ == "__main__":
    print(json.dumps(diagnose(Path.cwd()), indent=2))
