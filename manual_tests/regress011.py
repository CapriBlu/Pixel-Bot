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


class Shared:
    """Reuse only identical prompts at the same position within a pair."""
    def __init__(self, client):
        self.client = client
        self.cancel = client.cancel
        self.cache = {}

    def check(self):
        self.client.check()

    def complete(self, messages, schema):
        self.index += 1
        key = self.index, json.dumps([messages, schema], sort_keys=True)
        if key not in self.cache:
            start = monotonic()
            reply = self.client.complete(messages, schema)
            self.cache[key] = reply, monotonic()-start
        reply, elapsed = self.cache[key]
        self.elapsed += elapsed
        return reply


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

        from pixel_bot.magi.nemotron import deliberate
        from pixel_bot.magi.models import MagiProposal
        from baseline011.magi.nemotron import deliberate as old
        from baseline011.magi.models import MagiProposal as OldProposal

        cases = json.loads(Path("manual_tests/blind010.json").read_text())
        assert len(cases) == len({x["goal"] for x in cases}) == 100
        client = LocalLlama(LocalConfig(enabled=True))
        with Path("workspace/regress011final.jsonl").open("x", encoding="utf-8") as out:
            for i, case in enumerate(cases, 1):
                if i not in (56,62,65,80):
                    continue
                assert set(case) == {"goal","evidence"}
                shared = Shared(client)
                row = {"i":i}
                for key, fn, cls in [("before", old, OldProposal), ("after", deliberate, MagiProposal)]:
                    shared.elapsed = 0
                    shared.index = 0
                    result = fn(cls(case["goal"], evidence=tuple(case["evidence"])), shared)
                    m = result.metadata
                    assert result.requires_creator_review and not m.get("execution_allowed")
                    row[key] = dict(status=result.status.value, error=m.get("error"),
                                    valid=m["valid"], seconds=round(shared.elapsed,3),
                                    simulation=m.get("simulation_candidate", m["preflight"]=="approve"),
                                    lesson=m.get("lesson_id"), reasons=m.get("review_reasons",[]), retries=m["retries"])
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
