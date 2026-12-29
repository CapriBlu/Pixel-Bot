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


def demo():
    folder = Path.home() / "AI" / "Nemotron-4B"
    server = folder / "llama-b13508-cuda12" / "llama-server.exe"
    global MODEL
    if "qwen" in sys.argv:
        MODEL = transport.MODEL = "Qwen3-8B-Q4_K_M.gguf"
        folder = folder.parent
    if not server.is_file() or not (folder / MODEL).is_file():
        raise SystemExit("Installazione Nemotron non trovata.")
    config = LocalConfig(enabled=True, timeout=1)
    print("MAGI | Simulazione locale, solo dati di prova. Nessuna azione.")
    with socket.socket() as test:
        if test.connect_ex(("127.0.0.1", config.port)) == 0:
            raise SystemExit("Porta locale occupata. Nessun processo modificato.")
    print("Caricamento del modello e consultazione dei tre ruoli...")
    proc = subprocess.Popen(
        [str(server), "-m", MODEL, "--offline", "-ngl", "99", "-c", "2048",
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
                LocalLlama(config).check()
                break
            except LocalError:
                sleep(0.25)
        else:
            raise SystemExit("Server non disponibile. Prova interrotta.")
        if proc.poll() is not None:
            raise SystemExit("Server arrestato.")

        from pixel_bot.magi.nemotron import _consult as deliberate
        from pixel_bot.magi.models import MagiProposal
        from pixel_bot.magi.providers import build_default_providers
        from pixel_bot.magi.council import MagiCouncil
        cases = json.loads(Path("manual_tests/cases100.json").read_text())
        assert len(cases) == 100
        client = LocalLlama(LocalConfig(enabled=True))
        with Path("workspace/nem009.jsonl").open("x", encoding="utf-8") as out:
            for i, case in enumerate(cases, 1):
                proposal = MagiProposal(case["goal"], evidence=tuple(case["evidence"]))
                start = monotonic()
                result = deliberate(proposal, client)
                row = dict(i=i, goal=proposal.goal, before=result.status.value,
                           error=result.metadata.get("error"), seconds=round(monotonic()-start,3),
                           raw=result.metadata.get("model_status"), valid=result.metadata["valid"],
                           review=result.requires_creator_review, retries=result.metadata["retries"])
                print(json.dumps(row), file=out, flush=True)
                print(i, flush=True)
        return 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
        if release:
            release()


if __name__ == "__main__":
    try:
        raise SystemExit(demo())
    except KeyboardInterrupt:
        raise SystemExit("Prova annullata.")
