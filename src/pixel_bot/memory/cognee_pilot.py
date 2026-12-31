"""Opt-in synthetic-only Cognee pilot. Never import from the production loop."""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import sys
import time

# Only these developer-authored fixtures may cross the memory boundary.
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


def configure(root: Path) -> None:
    root = root.resolve(strict=True)
    # A dedicated marker created manually prevents accidental use on real data.
    if not (root / ".pixel-mem001-synthetic").is_file() or root.name != "PixelMEM001":
        raise ValueError("Dedicated synthetic pilot directory required")
    os.chdir(root)
    if (root / ".env").exists():
        raise ValueError("Unexpected environment file")
    for key in list(os.environ):
        if key.startswith(("COGNEE_", "LLM_", "EMBEDDING_", "FALLBACK_", "OPENAI_", "ANTHROPIC_", "AZURE_", "HF_", "HUGGINGFACE_", "AWS_", "GOOGLE_", "BAML_", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY")):
            del os.environ[key]
    os.environ.update({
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
        "LITELLM_LOCAL_MODEL_COST_MAP": "True",
        "LOG_LEVEL": "WARNING",
        "NO_PROXY": "127.0.0.1,localhost",
    })


def connection_guard(event, args):
    # Python-level guard, not an OS sandbox. Only fixed lab loopback is allowed.
    if event == "socket.connect":
        address = args[1]
        if not isinstance(address, tuple) or address[:2] != ("127.0.0.1", 18957):
            raise PermissionError("External socket connection blocked")


async def run(mode: str, root: Path) -> None:
    configure(root)
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    sys.addaudithook(connection_guard)
    import cognee
    import psutil
    start = time.perf_counter()
    if mode == "write":
        for fixture in FIXTURES:
            result = await cognee.remember(
                fixture, dataset_name=DATASET, self_improvement=False,
                extractor="llm", chunk_size=128, run_in_background=False,
            )
            if getattr(result, "status", None) == "errored":
                raise RuntimeError("remember failed")
        result = {"written": len(FIXTURES)}
    elif mode == "read":
        checks = []
        for query, marker in QUERIES:
            found = await cognee.search(
                query_text=query, query_type=cognee.SearchType.CHUNKS,
                datasets=[DATASET], top_k=1,
            )
            checks.append(marker in str(found))
        result = {"checks": checks}
    else:
        raise ValueError("Invalid mode")
    info = psutil.Process().memory_info()
    result.update(seconds=round(time.perf_counter() - start, 3),
                  rss_bytes=info.rss, peak_rss_bytes=getattr(info, "peak_wset", info.rss),
                  pid=os.getpid())
    print(json.dumps(result), flush=True)
    if mode == "read" and not all(result["checks"]):
        raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("write", "read"):
        raise SystemExit("Usage: cognee_pilot.py write|read <dedicated lab path>")
    asyncio.run(run(sys.argv[1], Path(sys.argv[2])))
