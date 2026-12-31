# PIXEL-MEM-001 | Isolated Cognee pilot

## Plan and gates (2026-12-31)
Problem: Pixel's memory package is empty; MAGI has bounded validated lessons,
but no general persistent knowledge engine. This is a staged macro change.
Do not modify MAGI policies, Developer Agent, GUI, production data or the
parallel OSS-005 worktree. Human review before activation.

- Worktree C:\Dev\Pixel-Bot-MEM001, branch feature/pixel-mem-001, base 0659e86.
- Upstream Cognee v1.6.21, tag 847de5bcbb5371ed49cb460c3308b83f1a28ba8a,
  Apache-2.0; Python 3.10-3.14; security policy supports latest releases.
- CVE-2026-58473/GHSA-49f7-whx5-4256 affects versions <1.5.0 per GH advisory.
  Avoid HTTP/API server; review dependency audit before activation.
- Dedicated SDK venv and data root outside Git, no cloud, telemetry disabled.
- Pilot only: fixed synthetic examples and queries, no input from customers,
  environment files, repository contents, logs, arbitrary user prompts or secrets.
  No automatic learning, no tool execution, no direct integration with MAGI.
- Model endpoints must be loopback; embedding model downloaded independently,
  warmed before offline test. Single writer, bounded execution, fail closed.
- Criteria: fresh process retrieval, known positive and negative checks,
  reproducible package lock, dependency audit, no external traffic with payload,
  baseline and regression suite, elapsed time/peak RAM/disk. No production release.
- Rollback: discard this isolated branch/worktree after review; remove only pilot
  data and SDK venv if requested. Original worktree not changed.

## Verified baseline
MSI Katana 15 B12VFK: 16,866,463,744 RAM bytes, 8,282,592 KiB free at
sampling; RTX 4060 Laptop 8188 MiB total, 7956 MiB free; C: 43,669,835,776
bytes free. Python 3.12.10. Baseline 352 passed in 7.62s (wall 8.04s).
The system Python lacks project dependencies; tests used existing Pixel-Bot
venv and OSS-002/003 paths. Primary worktree has uncommitted OSS-005 changes.
Installation and live runtime benchmarks are not yet verified.

Sources:
https://github.com/topoteretes/cognee/tree/v1.6.21
https://github.com/advisories/GHSA-49f7-whx5-4256
https://docs.cognee.ai/setup-configuration/security
https://docs.cognee.ai/how-to-guides/cognee-sdk/deployment/deployment-options
