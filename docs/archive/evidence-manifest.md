# Evidence manifest: RSI raw logs

**Last Updated:** 2026-12-09
**Owner:** Project Lead
**Refresh Trigger:** A raw log is removed from the repo, or a new RSI run's logs are archived off-repo

> **Historical Reference.** This file records evidence that no longer lives in the repo. It is not an active tracker.

The ten RSI telemetry logs (`rsi-log.jsonl`, `session-log.jsonl`) under `docs/agentic/rsi-runs/` were removed from the public repo on owner decision Q2 of 2026-12-09 (row DOCS-TRANSCRIPTS-OUT). The owner keeps a private copy off-repo at `~/hc-quiet-logs/agentic-transcripts-archive/`, with the same relative paths. Git history still holds the bytes: the last commit that contains them is `234959f4`. The logs are metadata-only telemetry (tool names, ok and exit codes, durations, error classes, file paths). To verify a copy, run `sha256sum` on each file and compare with the table, or run `sha256sum -c` on a file built from it.

| path | bytes | lines | sha256 |
|---|---|---|---|
| `docs/agentic/rsi-runs/2026-10-21-laptop/rsi-log.jsonl` | 84031 | 348 | 9eb2cd50f5f26a02fe622ceb1590c4c29f1cae0d053152863377dd9a547ce883 |
| `docs/agentic/rsi-runs/2026-10-21-laptop/session-log.jsonl` | 615273 | 2698 | d56f67bd72f58a59cd925e7faa678fb5647f15090b555503fb42eb86b620bd40 |
| `docs/agentic/rsi-runs/2026-10-22-gpubox/rsi-log.jsonl` | 768470 | 3167 | a5be095219c53d575289abd320017af6fbace1218869bc678267e07da06cb16a |
| `docs/agentic/rsi-runs/2026-10-22-gpubox/session-log.jsonl` | 1118496 | 4657 | e8ba4b32eb67b01e635bb0d9d5c2cd1a495f54d8c8ed1cb2c90bbc7f5210f1a3 |
| `docs/agentic/rsi-runs/2026-10-24-gpubox/rsi-log.jsonl` | 610643 | 2518 | 0dc867e684bf7b1260d561402b9110d0f3bce40907a8dafa6433189bd64a886d |
| `docs/agentic/rsi-runs/2026-10-24-gpubox/session-log.jsonl` | 1386336 | 5600 | 305d5eacd6a580e3d65740e5500d21450e9243f9c2819493b6232f179d6a5513 |
| `docs/agentic/rsi-runs/2026-10-26-gpubox/rsi-log.jsonl` | 715007 | 2951 | 0cf8cc44b6823694c150437cbcdeae4f0829e58ac0ba66a89e9279ea33db99ef |
| `docs/agentic/rsi-runs/2026-10-26-gpubox/session-log.jsonl` | 2382354 | 9668 | 6a426a182daa1ac59352c733e2f6f916b42aab727486e7fea99c7afa53162d47 |
| `docs/agentic/rsi-runs/2026-10-31-gpubox/rsi-log.jsonl` | 1285037 | 5299 | 326f41d2c6f9141a13c3584c7ae8889cc30361ddb2ef0a3bb9a2bc77be2c0d0f |
| `docs/agentic/rsi-runs/2026-10-31-gpubox/session-log.jsonl` | 1483489 | 5982 | 459ea2b0b76be978f1b2d791c0e3117d2a7e2a1704d2e995638ba22450ccbdaf |
