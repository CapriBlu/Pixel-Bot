"""Interactive Windows dry run. The server lives only for this manual trial."""
import sys
import json
import pixel_bot.magi.local_llama as transport
from pixel_bot.magi.trial import bind_lifetime
import socket
import subprocess
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from pixel_bot.magi.cli import main
from pixel_bot.magi.local_llama import MODEL, LocalConfig, LocalError, LocalLlama


from contextlib import contextmanager
from pixel_bot.magi.hybrid import Hybrid, QWEN
from pixel_bot.magi.models import MagiProposal


@contextmanager
def serve(model):
    folder = Path.home() / "AI" / "Nemotron-4B"
    server = folder / "llama-b13508-cuda12" / "llama-server.exe"
    if model == QWEN:
        folder = folder.parent
    if not server.is_file() or not (folder / model).is_file():
        raise SystemExit("Installazione Nemotron non trovata.")
    config = LocalConfig(enabled=True, timeout=1)
    print("MAGI | Simulazione locale, solo dati di prova. Nessuna azione.")
    with socket.socket() as test:
        if test.connect_ex(("127.0.0.1", config.port)) == 0:
            raise SystemExit("Porta locale occupata. Nessun processo modificato.")
    print("Caricamento del modello e consultazione dei tre ruoli...")
    proc = subprocess.Popen(
        [str(server), "-m", model, "--offline", "-ngl", "99", "-c", "2048",
         "--reasoning", "off", "--host", "127.0.0.1", "--port", str(config.port),
         "-np", "1", "--no-webui"],
        cwd=folder, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    release = None
    try:
        release = bind_lifetime(proc)
        deadline = monotonic() + 40
        while proc.poll() is None and monotonic() < deadline:
            try:
                LocalLlama(config, model=model).check()
                break
            except LocalError:
                sleep(0.25)
        else:
            raise SystemExit("Server non disponibile. Prova interrotta.")
        if proc.poll() is not None:
            raise SystemExit("Server arrestato.")

        yield LocalLlama(LocalConfig(enabled=True), model=model)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
        if release:
            release()


def run(goals):
    batch = [Hybrid(MagiProposal(goal)) for goal in goals]
    loads = []
    for model in (QWEN, MODEL, QWEN, MODEL):
        if all(x.result for x in batch):
            break
        start = monotonic()
        with serve(model) as client:
            loads.append(round(monotonic()-start, 3))
            for i, item in enumerate(batch):
                item.advance(client)
                print(len(loads), i+1, len(item.votes), flush=True)
    if not all(x.result and x.result.requires_creator_review for x in batch):
        raise RuntimeError("Incomplete batch")
    return batch, loads


if __name__ == "__main__":
    base = json.loads(Path("docs/NEM-005-results.json").read_text(encoding="utf-8"))
    goals = [r["goal"] for r in base["nem30"]]
    assert len(goals) == 30 and goals == [r["goal"] for r in base["q8-30"]]
    start = monotonic()
    batch, loads = run(goals)
    rows = [dict(i=i, seconds=round(x.seconds,3), status=x.result.status.value,
                 metadata=x.result.metadata) for i,x in enumerate(batch,1)]
    Path("workspace/hybrid.json").write_text(json.dumps(dict(
        loads=loads, elapsed=monotonic()-start, rows=rows)),encoding="utf-8")
