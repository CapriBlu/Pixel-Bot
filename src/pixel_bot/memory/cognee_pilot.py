"""Opt-in synthetic-only Cognee pilot. Never import from the production loop."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import socket
import sys
import time

FIXTURES = (
    "Synthetic lesson ORCHID-47: a visual test failed because a mobile button had low contrast. "
    "The validated correction was to increase contrast and rerun the three viewport tests.",
    "Synthetic lesson MAPLE-82: a retry duplicated a database write. "
    "The validated correction was an idempotency key and a duplicate-write test.",
)
QUERIES = (
    ("ORCHID-47 mobile button contrast", "ORCHID-47"),
    ("MAPLE-82 duplicate database write", "MAPLE-82"),
)
DATASET = "pixel_mem001_synthetic"
OS_KEYS = frozenset(("SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "PATH", "PATHEXT",
                    "COMSPEC", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE",
                    "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMDATA"))


def configure(root: Path) -> None:
    root = root.resolve(strict=True)
    if not (root / ".pixel-mem001-synthetic").is_file() or root.name != "PixelMEM001":
        raise ValueError("Dedicated synthetic pilot directory required")
    if (root / ".env").exists():
        raise ValueError("Unexpected environment file")
    os.chdir(root)
    # Isolate all inherited settings, not just known API-key prefixes.
    for key in list(os.environ):
        if key.upper() not in OS_KEYS:
            del os.environ[key]
    for name in ("profile", "tmp", "profile/appdata", "profile/localappdata"):
        (root / name).mkdir(parents=True, exist_ok=True)
    os.environ.update({
        "HOME": str(root / "profile"),
        "USERPROFILE": str(root / "profile"),
        "APPDATA": str(root / "profile/appdata"),
        "LOCALAPPDATA": str(root / "profile/localappdata"),
        "TEMP": str(root / "tmp"),
        "TMP": str(root / "tmp"),
        "USERNAME": "pixel-synthetic",
        "TELEMETRY_DISABLED": "true",
        "RUNTIME__DLTHUB_TELEMETRY": "false",
        "IMPROVE_AUTO_ENABLED": "false",
        "ALLOW_CYPHER_QUERY": "false",
        "SYSTEM_ROOT_DIRECTORY": str(root / "system"),
        "DATA_ROOT_DIRECTORY": str(root / "data"),
        "GRAPH_DATABASE_PROVIDER": "ladybug",
        "VECTOR_DB_PROVIDER": "lancedb",
        "DB_PROVIDER": "sqlite",
        "LLM_PROVIDER": "custom",
        "LLM_MODEL": "openai/pixel-nemotron",
        "LLM_ENDPOINT": "http://127.0.0.1:18957/v1",
        "LLM_API_KEY": "local-placeholder",
        "EMBEDDING_PROVIDER": "fastembed",
        "EMBEDDING_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
        "EMBEDDING_DIMENSIONS": "384",
        "FASTEMBED_CACHE_PATH": str(root / "models"),
        "HF_HOME": str(root / "models"),
        "TIKTOKEN_CACHE_DIR": str(root / "tokenizer-cache"),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "LITELLM_LOCAL_MODEL_COST_MAP": "True",
        "LOG_LEVEL": "WARNING",
        "NO_PROXY": "127.0.0.1,localhost",
    })


def connection_guard(event, args):
    # Python-level guard, not an OS sandbox.
    if event in ("socket.connect", "socket.sendto"):
        address = args[1]
        # Windows asyncio creates a private socketpair on an ephemeral loopback
        # listener. Allow only the exact stdlib implementation and its own peer.
        if event == "socket.connect" and isinstance(address, tuple):
            caller = sys._getframe(1)
            fallback = getattr(socket, "_fallback_socketpair", None)
            if fallback is not None and caller.f_code is fallback.__code__:
                listener = caller.f_locals.get("lsock")
                if (listener is not None and caller.f_locals.get("csock") is args[0]
                        and address[:2] == listener.getsockname()[:2]
                        and address[0] in ("127.0.0.1", "::1")):
                    return
        if not isinstance(address, tuple) or address[:2] != ("127.0.0.1", 18957):
            raise PermissionError("External socket connection blocked")
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex"):
        if args[0] not in ("127.0.0.1", "localhost"):
            raise PermissionError("External DNS blocked")


async def run(mode: str, root: Path) -> None:
    configure(root)
    sys.addaudithook(connection_guard)
    start_total = time.perf_counter()
    import cognee
    import psutil
    start = time.perf_counter()
    if mode == "write":
        for fixture in FIXTURES:
            receipt = await cognee.remember(
                fixture, dataset_name=DATASET, self_improvement=False,
                extractor="llm", chunk_size=128, run_in_background=False,
            )
            if receipt.status != "completed" or receipt.after_run_error:
                raise RuntimeError("remember failed")
        result = {"written": len(FIXTURES)}
    elif mode == "read":
        checks, query_seconds = [], []
        for i, (query, marker) in enumerate(QUERIES):
            qstart = time.perf_counter()
            found = await cognee.search(
                query_text=query, query_type=cognee.SearchType.CHUNKS,
                datasets=[DATASET], top_k=1,
            )
            query_seconds.append(round(time.perf_counter() - qstart, 3))
            rendered = str(found)
            checks.append(marker in rendered and QUERIES[1-i][1] not in rendered)
        result = {"checks": checks, "query_seconds": query_seconds}
    else:
        raise ValueError("Invalid mode")
    info = psutil.Process().memory_info()
    result.update(seconds=round(time.perf_counter() - start, 3),
                  total_seconds=round(time.perf_counter() - start_total, 3),
                  rss_bytes=info.rss, peak_rss_bytes=getattr(info, "peak_wset", info.rss),
                  pid=os.getpid())
    print(json.dumps(result), flush=True)
    if mode == "read" and not all(result["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("write", "read"):
        raise SystemExit("Usage: cognee_pilot.py write|read <dedicated lab path>")
    asyncio.run(run(sys.argv[1], Path(sys.argv[2])))
