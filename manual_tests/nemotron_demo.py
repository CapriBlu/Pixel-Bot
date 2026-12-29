"""Interactive Windows dry run. The server lives only for this manual trial."""
import json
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
    if not server.is_file() or not (folder / MODEL).is_file():
        raise SystemExit("Installazione Nemotron non trovata.")
    config = LocalConfig(enabled=True, timeout=1)
    print("MAGI | Simulazione locale, solo dati di prova. Nessuna azione.")
    goal = input("Proposta (Invio per esempio, Ctrl+C per uscire): ").strip()
    goal = goal or "Verificare il formato data con tre casi sintetici in un test isolato."
    report = Path("workspace") / f"nemotron-{uuid4().hex}.json"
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
    try:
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
        code = main(["--dry-run", "--provider", "nemotron", "--goal=" + goal,
                     "--report", str(report)])
        data = json.loads(report.read_text(encoding="utf-8"))
        print("\nSolo pareri. La decisione spetta a te.")
        for item in data["opinions"]:
            print(item["role"].upper(), item["status"], item["summary"])
            print("  Verifica richiesta:", *item["conditions"])
        print("Rapporto:", report.resolve())
        return code
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)


if __name__ == "__main__":
    try:
        raise SystemExit(demo())
    except KeyboardInterrupt:
        raise SystemExit("Prova annullata.")
