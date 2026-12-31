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


## Runtime validation, 2026-12-31
- Cognee 1.6.21 installed: 469.325 seconds; 1,695,551,106 bytes SDK.
- pip check: no broken requirements; pinned snapshot 173 packages.
- pip-audit: 173 audited, 1 vulnerability in Pillow 13.0.0
  (CVE-2026-137940; no fixed PyPI release available at check).
  Text-only synthetic pilot allowed; no production activation or image input.
  Source: https://github.com/advisories/GHSA-rr9w-vmjp-9cg9
- FastEmbed MiniLM-L6-v2 produced 384 dimensions. Download/prewarm 77.402 s;
  cache 91,104,211 bytes. TikToken cl100k/o200k vocabulary prefetch 7.345 s.
- Inherited environment now allowlisted, pilot profile and temp isolated;
  Python audit hook blocks external TCP/UDP/DNS; the exact Windows stdlib
  socketpair fallback is allowed only for its private loopback listener.
  Actual subprocess test verifies 3 outbound operations denied and private
  socketpair still works. This is not a native-code/OS sandbox.
- Full regression suite 367/367 (8.23 s) before socketpair adjustment;
  targeted tests after adjustment: 15/15.
- Attempt 1 stopped at relational migration due to Windows private socketpair.
  Attempt 2 stopped at tokenizer download due to offline guard. Both retained
  under lab attempt1 and attempt2; no data from real projects.
- Internal model server bound only to 127.0.0.1:18957 (CPU, 4 threads),
  UI disabled. Synthetic-only write/read retry is running; live performance
  and persistence must be recorded before claiming completion.

## Handover validation (2026-12-31)
Local Nemotron generated a review plan at 81.96 tokens/s. Human/Commander review identified missing OS reboot verification and incorrect attribution of Pixel regression tests to Cognee.
Third independent read with model stopped: exit 0, checks true/true, queries 3.987s and 0.126s, total 6.693s, peak RSS 617295872 bytes.
Pilot persistence across processes verified. Full OS reboot, native network isolation and Pillow CVE remediation remain open. No production activation.

2026-12-31: OS reboot 03:13:38; read-only manual recovery exit=0, checks true/true, total 13.581 s, peak RSS 617041920 bytes. Automatic PS1 launch blocked or failed under Restricted policy; no policy change. One-time shortcut retired after successful manual test. Production activation remains blocked by dependency audit.

2026-12-31 final re-audit: 355 passed, 1 skipped, 10.42 s, exit 0. Earlier 367-test result used a different test environment/collection; counts not directly comparable. Dependency re-audit exit 1: Pillow 13.0.0 CVE-2026-137940, no fix listed. Pilot only; production gate remains closed pending remediation and native isolation.
