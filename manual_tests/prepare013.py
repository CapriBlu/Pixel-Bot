"""Restore the fixed baseline package in the ignored workspace for benchmarking."""
import subprocess
from pathlib import Path

root = Path("workspace/baseline013/magi")
root.mkdir(parents=True, exist_ok=True)
paths = subprocess.check_output(
    ["git","ls-tree","-r","--name-only","970e966","src/pixel_bot/magi"]
).decode().splitlines()
for path in paths:
    if path.endswith(".py"):
        (root/Path(path).name).write_bytes(subprocess.check_output(
            ["git","show","970e966:"+path]))
# Match exception identity across both clients.
(root/"local_llama.py").write_text("from pixel_bot.magi.local_llama import *\n")
