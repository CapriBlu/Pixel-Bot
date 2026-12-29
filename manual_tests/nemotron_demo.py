"""Interactive Windows dry run. The server lives only for this manual trial."""
import json
import sys
from pixel_bot.magi.trial import bind_lifetime, history
import socket
import subprocess
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

from pixel_bot.magi.cli import main
from pixel_bot.magi.local_llama import MODEL, LocalConfig, LocalError, LocalLlama


def demo():
    root = Path("workspace/nemotron-private")
    if sys.argv[1:] in (["show"], ["clear"]):
        print(history(root, sys.argv[1]))
        return 0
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
        code = main(["--dry-run", "--provider", "nemotron", "--goal=" + goal,
                     "--report", str(report)])
        data = json.loads(report.read_text(encoding="utf-8"))
        print("\nSolo pareri. La decisione spetta a te.")
        for item in data["opinions"]:
            print(item["role"].upper(), item["status"], item["summary"])
            print("  Verifica richiesta:", *item["conditions"])
        meta = data["metadata"]
        print("Voto del modello:", meta.get("model_status", "incompleto"))
        print("Motivazioni diverse:", meta.get("distinct_reasons", 0))
        grouped = {}
        for name, flags in meta.get("review_flags", {}).items():
            for flag in flags:
                grouped.setdefault(flag, []).append(name)
        for flag, names in grouped.items():
            print("Da approfondire", ", ".join(names), flag)
        print("Valutazione preliminare:", meta["reason"], "| Evidenze:", meta["evidence_check"])
        print(meta.get("review_note", ""), meta.get("review_reasons", []))
        if meta.get("lesson_id"):
            print("Lezione MAGI", meta["lesson_id"], meta["lesson_note"])
        if meta.get("simulation_candidate"):
            print("Candidato per sola simulazione. Nessuna autorizzazione operativa.")
        if meta.get("disagreement"):
            print("Esito delle regole:", meta["rules_status"])
            for role, note in meta["cross_check"].items():
                print("Confronto", role, note)
        if meta.get("policy"):
            print("Controllo permessi:", data["recommended_action"])
        print("Rapporto:", report.resolve())
        if sys.argv[1:] == ["save"]:
            from types import SimpleNamespace
            from pixel_bot.magi.models import DecisionStatus
            rows = history(root, "save", SimpleNamespace(
                status=DecisionStatus(data["status"]), metadata=meta))
            print("Prove memorizzate:", len(rows))
        return code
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
