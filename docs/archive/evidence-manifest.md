# Evidence manifest: RSI raw logs and stillness-nav evidence logs

**Last Updated:** 2026-12-14
**Owner:** Project Lead
**Refresh Trigger:** A raw or evidence log is removed from the repo, or a new RSI run's logs are archived off-repo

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

## Stillness-nav evidence logs

The 198 raw evidence logs under `docs/reviews/2026-11-02/stillness-nav-evidence/logs/` (5535835 bytes: 46 `.jsonl`, 127 `.log`, 19 `.txt`, 6 gzipped `.json.gz` miss traces) were removed from the public repo on owner decision STILLNESS-LOGS-Q (2026-12-10, row STILLNESS-LOGS-OUT). The owner copies them into the same private store as the RSI logs (`~/hc-quiet-logs/agentic-transcripts-archive/`, same repo-relative paths) from commit `b8ea95a1` before this change merges. Git history still holds the bytes: the last commit that contains them is `b8ea95a1`. `README.md`, `l0-2026-10-27/` (including `RECOVERY.md`) and `run/` stay in the repo. Before removal the 198 files were scanned with deterministic regexes (`.gz` read decompressed) for twelve classes: password, bearer token, JWT, API key, secret or token key=value, private key, email, phone, SSN, "Patient <Name>", date of birth and MRN. Counts: password-shaped `key=value` 6, every other class 0. All 6 password-shaped hits are the Chromium NetLog constant `"ERR_PKCS12_IMPORT_BAD_PASSWORD":-701` inside the `wrap-C` and `wrap-E` `.json.gz` traces (3 files each); they are false positives, not credentials. A looser match on the bare word "password" adds 16 more mentions, none a credential: 10 are the test-name filter `Enter your password` in the wrap B logs of the aborted first attempt, and 6 are the Chromium flag `--password-store=basic` in the wrap C and wrap E traces. To verify a copy, run `sha256sum` on each file and compare with the table, or run `sha256sum -c` on a file built from it. Lines are `wc -l` of the stored file; `n/a (gzip)` marks the compressed traces.

| path | bytes | lines | sha256 |
|---|---|---|---|
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/instrumented-GREEN.diff.txt` | 2483 | 45 | a920fcb4b2084a1cd1d25e1395b3107cb855c094fef5d730b73364a1fc241f0f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/instrumented-RED.diff.txt` | 2483 | 45 | ed634ddfc3e4a82816ebe338d4ecd86592cd35f1d53eea9715d5f4393222d9d6 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/quiet-callers-meds-care.log` | 10982 | 126 | 3a7651e4a296c9132e91d2ddb844c3116f390dcc41472aedaed77e2c31fed582 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/quiet-selftests.log` | 31282 | 348 | de61ccab2e42e7ebf2d852572c449b08b36382380fff09c991b6dd842eb9e7d2 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-green-callers.log` | 42067 | 472 | 6642499b7faf0af302b8d01065e0f07f47504ea9f9f9f3a5f9f48dee8d682a36 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-green-shell009.log` | 13640 | 140 | de34cc5d7649f65c5d9c74515a37802115b3b86db443995913c8e67fd2f755ce |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-green.log` | 9179 | 104 | 4f366e14568ef5cd4e63f1c77371d3477269338eed4b60f67371d1a3ae049e73 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-mutant-allkinds.log` | 11479 | 165 | f93e729f3507afa0ba96449485cfac8cd72a1d730b67e3a23996ea138679b973 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-mutant-nosettle.log` | 29886 | 383 | 0d473cb533959960c97c9e572e719699bf904d69f68ed02fb6810ad3cced8fa9 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-red-de-rerun.log` | 5178 | 70 | e76ca844bc5f2667e1cbfd24b448a267de62536086a848c4b0a4c2cc52a53466 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/tests-red.log` | 20497 | 267 | 28a3db4bc4f1fa3540033b05fc7a534c44601384e0f545e2367422d3edb42ca1 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner.log` | 14736 | 124 | 7454e05863d91c3275535442b3d8cf9ee58b27ec18e31fe9ad274abcf8ccffaf |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A1.jsonl` | 9677 | 10 | 2b31e90ef3767d86fdbad08c55f8ab152c03a2045f371adfeec2b46f481a9446 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A1.log` | 18216 | 83 | f248fac14fffd22d7d5f401e9eae496b2ab317045df647f794ec69b3e7341c3f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A1.precheck.log` | 2781 | 21 | eb6065406af52777ef8a1491ab2b43ea654eda8de6c5f4b749475bf57dde69f5 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A2.jsonl` | 9774 | 10 | 4187c304e838bf98e069758960b09254df26e4a0e2992e294993c9a8bb554a18 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A2.log` | 18305 | 83 | 742e450f302adcf308f901a3b1f977ff78221ee729269092dd221d1bcb52bf52 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A2.precheck.log` | 2781 | 21 | b0296d74d6e2b4bd3b7c9064c28a9ceb7289257ec67d1de69ac56b8c57f767de |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A3.jsonl` | 9647 | 10 | 8b9e90e0bc739f14b4e34e50bcadeb919bc4409c12bc38ed7fe55ae10a53fac5 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A3.log` | 18178 | 83 | 853f1582daa24e6b931b307e9e7b6b64f7203fa390239953de0bd3e9ae1842da |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/A3.precheck.log` | 2781 | 21 | 5cb91ab42d31f16857fe7787ec62eb3a19a000923f81246c715f895a6a23cd75 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/server-A-dev.log` | 72 | 4 | 74787b62381e0de6f3b134555b4f3ae15daad30b80c6050b03f44a45b0b8a6f0 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/warmA.jsonl` | 9498 | 10 | 439408d4ae92b6c90e48c12a3716f2c871c1d1e1243afec14b716f4afb51d8a8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/warmA.log` | 18294 | 83 | cdb918c0fad89ecd6215f6f1be8d2977a8811938ee9150b611574c9aec220adb |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green-verify-runner/warmA.precheck.log` | 2784 | 21 | a0a72ee7ad251693609fc2fa264c0ee10d2ff77c1e8f156941b5ea8c7ebda35c |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green.log` | 9473 | 89 | 199066a155af490a3e39b6c36a229607b42120f8032927cf226cfa11aff8e989 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A1.jsonl` | 9796 | 10 | 0069c3e6fd9527594739dd739fab3b2e96300115db9934997e1b60bbda5a0143 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A1.log` | 18334 | 83 | 90cac64389ede100fd03c4f0e2e2463b63b7400adbf38afdced6156e6794df77 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A1.precheck.log` | 1727 | 14 | c15e8856c95e5ba30d7d60281bc9dbc2fd7406c17a8fc5a45b236f2e25e319fb |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A2.jsonl` | 9520 | 10 | 635ad0a6a4ed5c852a7aaa22bf43a530ce77d87393574fda7fb63185a48c2536 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A2.log` | 18047 | 83 | 6d6cfae2ddc21d2d97c0af4323f817a07596339041ef173c6b4ffb7700e27165 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A2.precheck.log` | 1727 | 14 | c492987fcb10e51f7bc3ac613e863edfd1d64edc382a05be7570ac299696ae9e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A3.jsonl` | 9664 | 10 | 43fba672a3bd10b2fc920869c5c427851f0795b97c2a07e7bd26dc3fa81d19f7 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A3.log` | 18191 | 83 | d021aa92cfb7cd09ded23601fa72d0db0c952047df2f604fdf9a2c305126b98d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/A3.precheck.log` | 1727 | 14 | 4f5dd5a17a16aa3516eb95051e48a74ac8060b1d16f8ade66221de884f570399 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/server-A-dev.log` | 72 | 4 | 07d41823be3e900779ba38054e283bb9caa7d7021b0a277874fb4b196edb86da |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/tally.txt` | 3170 | 36 | 0fd02dcacc42a8f41ec62dd4ead7a35acfc43451e68fba7367895c7f34721de8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/warmA.jsonl` | 9502 | 10 | 9f775c9dd1ccd6a43c8816bb89a043a80125763024d9eaabcce1d079bf2d2597 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/warmA.log` | 18304 | 83 | 6c1e5ce224841fc99a0064288231526d69b5abbcd6c59572f9ff94d2a2c22d1e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-green/warmA.precheck.log` | 1731 | 14 | f0617bd6855105a3b186f6856e475900a4dbd821d515d3e89885b008ae9303aa |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red.log` | 9855 | 91 | 2ae2f6b7e959a7747efd9560411631ae255243e1bb30a890d0b6143ba6ffe1d4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A1.jsonl` | 11370 | 10 | 90679fa10b2aedb07bac8c5d62f91cf27026cab40cbe8081e5af25506817bf3e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A1.log` | 21473 | 83 | 6c8b09f057332db30eb1ac36328d945f80eb63cf367696aaeaa2a7b5cd5c34a6 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A1.precheck.log` | 1942 | 15 | 2c26269027c8c90866b7644050e33e52d4ef8d7e849e637190829e5c8e2467ac |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A2.jsonl` | 10964 | 10 | 2a35b55d890f94f86d7012711b3fdda64e663c35946b42b326cdb2e68871eaa6 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A2.log` | 20937 | 83 | f0e553249f4d5960ff35eb62702b11a3b854ae21f72373fbf2e455eb92d9522b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A2.precheck.log` | 1761 | 14 | e0e8ef16558b8e0cd189d50b6cfecefd3cb836c21d8e8853c2c0b348580ddacb |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A3.jsonl` | 11428 | 10 | d5dabf57e61a5bc98c7fd3bba21f6e5147d7dcda1a1e47689ebcc8ef02d0189e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A3.log` | 21841 | 83 | 92320fde979a92b5c40467e528930e2a40e583e2d5340dbfb8419ae2973a5e30 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/A3.precheck.log` | 1761 | 14 | df25cdb8dd0959a35e74dc325c6c939bac7035119870dc2aeb472ca217f98cd5 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/server-A-dev.log` | 72 | 4 | b6dbac6e2183007650a9ee9d3c837b32a0db21c53295dca0701393729fe2e849 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/tally.txt` | 3182 | 36 | bf273a44d641fbe480eef73f53e6b8e10f7b83f2124f1ea71d19914cdbf41814 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/warmA.jsonl` | 9221 | 10 | d6158a89ad443839a9a0f7384df326dba78c698d0d86eff89e7273568ec606e0 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/warmA.log` | 18019 | 83 | 62dff33063022aff659ddd87ca5ea91ce9eae0acde64b5dbdfab9f7e4f768f7e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-A-red/warmA.precheck.log` | 1764 | 14 | 2a48b7c0d847ed8c7bd7c3136c34c18bd24a188011bfd0e80156bb9723dcd894 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner.log` | 9391 | 89 | c5f0b9ebacc32d029205c8d01a8a35972e398584cf1db597cc4caf5a050e5669 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M1.jsonl` | 8498 | 5 | 49101e27d700af479058877adc9ffa8c38fa7002a5b0daee8f3395107e41473b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M1.log` | 17397 | 63 | 0429e092ecb6469aef0f0138b5f4df9e220dc162285fee85cd2a8e2a077261ed |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M1.precheck.log` | 1713 | 14 | 4ef7ddf41e9544b85bf3c6c80502925c0599e35fb0d80ac3ccfe972d3d4703f4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M2.jsonl` | 8339 | 5 | 52b7d648b82f7f5cae9517e78c513915b4f2ea4c47f6db37d2c7c23ccf5230e4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M2.log` | 17085 | 63 | 198fed4668047753d87ade8222853146445ccde7171fd8fd85475c778b084a14 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M2.precheck.log` | 1713 | 14 | 35b0a6f9a269762abd387e3659cb44d884d44a25a4c92f6c48154aceec355b93 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M3.jsonl` | 8557 | 5 | 69de5d8d06d7dd075b96a0da726a1eb532a8169391d404d9374d214330374a32 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M3.log` | 17517 | 63 | adc6fe94153ae94c5bec79e5876a0bab774217802858173143151e5888dec16c |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/M3.precheck.log` | 1713 | 14 | 355c3ba879cd09577001051a7d6377ec02ffd04fd55c7838bb38d4e27ee038de |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/server-M-dev.log` | 72 | 4 | 9f2cf6f54ec2f4d125e4f773fceacc2fb47e51863ed10e8d1cbf67b7b608f486 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/warmM.jsonl` | 9545 | 10 | 19ac0e495df4d5863f9e4744605e09447ff525903ea861730a2bf172cccd703f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/warmM.log` | 18357 | 83 | 39f3c5904638bfddfd4626aa939c5b78bcaee1c04b6c7df4d4b64c44aeb62b76 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant-verify-runner/warmM.precheck.log` | 1716 | 14 | e08b468f2236de1da73630f056b55451f56c875a7079c7baef93ba6720b0f4a4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant.log` | 11093 | 98 | d5c5f4a8ce3bfa58937105aa29bdf8b8d0d069bca5e629824eee78f436c55b38 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M1.jsonl` | 8506 | 5 | 4a70e4c7d73b4013689c0915b9a270a68b9be1520263d594b6413907e448972c |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M1.log` | 17422 | 63 | 0c8fc0a6c436fbe983f1fb93845ddead0d0c1ac38da96b36af0a03915f7c1945 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M1.precheck.log` | 2270 | 17 | 63d9a5046dfbeff1576c3f9c015dcb679ec8dd7a71ce943ce414af71dea1a2f4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M2.jsonl` | 8851 | 5 | b1c968fa797ee020438f96014a313d8f0a131d3f19c29cec5d83d80bfafe746a |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M2.log` | 17986 | 63 | 1aa6829a1d19f8132b653e243a6fdcbd594614b1456c4ca826e27e3ca7445607 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M2.precheck.log` | 2270 | 17 | 32ece2887797d1648f4c786c991ddf8c7fdbdae410d94d9ebb0cbe493ab36f4d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M3.jsonl` | 8298 | 5 | 47ede42e66a1dec23dff44a057d455f560ce59f8da15e0ec109cc49c30548584 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M3.log` | 16998 | 63 | 7ec6d07c7fbf9ffd88e9da6172697e06cd05b919708e96b561bb5d43c39d3197 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/M3.precheck.log` | 2270 | 17 | acf502bb7fe6972d5405473df755eaefd7cc5e5429c572486e646fa0d3da8b3f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/server-M-dev.log` | 73 | 4 | e18f487aca3bdb4d46b5941c54e083b5408e800bc12e612b66ad28979b174758 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/tally.txt` | 1714 | 19 | 3dd637331fd5b38807b8aa1f84f0f16cd2afb51d464925b1cba417b64771f73c |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/warmM.jsonl` | 9516 | 10 | 28b1d3654e25f94e1c0b64d574e71de7261d6bed7449c44b9f35bf491705487f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/warmM.log` | 18315 | 83 | 0fb4e77f0398723540b7fc644aa9a3dc0e2a1b6741c870e7cbc334dabd70f7ad |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-M-mutant/warmM.precheck.log` | 1730 | 14 | cd3ea6e49efb0a500f8fca1b2178bef0f3121b69d08acf23b7b1dfefd750cd99 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P1.jsonl` | 6254 | 5 | a6ef036ae0ab8217c6192b5c8c6a794cda31376af31a0de62c982a67d4f362ed |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P1.log` | 13071 | 63 | 1c5b104cdd72f2b4f3b88e7ce8008e5bf780ee5dd75e07fbba203f271f42bf50 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P1.precheck.log` | 2808 | 21 | f6aa89bc95eb7a3976f1d993813db1d04bdf740451e81aff740116f71e22fe20 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P2.jsonl` | 6333 | 5 | 8e83da329397e1d6ecc05b97e35637c27cced934a42ac409e49058b8cccb8b7e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P2.log` | 13137 | 63 | acbf32964184a4a97b6bcb1573b30e3a8a3deb5723b278ddd9d83c5e750fa6d2 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P3.jsonl` | 6342 | 5 | 4cd336deecb1cfc9c160658ec1e43cb0dfb084961c22f8e72ff1796c4f030711 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/P3.log` | 13158 | 63 | 4d55582628ef5b49a58eacd920283142a00b284af03b80694e21076b48b4a4e8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/warmP.jsonl` | 6340 | 5 | 2864ccf0bdcc5d893f252ea30b152acc15ac9881e904ba522ecb3571f587488d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/warmP.log` | 13179 | 63 | 62a6f2bf0a0347ec70d6cc6d9f25f8214c147e64c400a2d235991300f06437f3 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green-verify-runner/wrapP.log` | 14118 | 120 | d91d18a7f37df04d816f2210fba7e4c32d13c9b55eec823d2062953c48f79f30 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green.log` | 9575 | 89 | 9f04444bba3a32c11f67b4998071cc8abc3f9ff785f008a559fdbc7796600d71 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P1.jsonl` | 6208 | 5 | 7459a15ab9c991e69eb9e726f7a60cd47f45d90b98e52c2a0f772090050e403b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P1.log` | 13028 | 63 | 2727239549deef542af748e0ae66aad7979a7c706d03fb523c868e2a3389be96 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P1.precheck.log` | 1754 | 14 | b2d8aca2daeeb9b1d048cacaa475850e05eecb9cf7bc91ac4091fde509c2f2cc |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P2.jsonl` | 6206 | 5 | 4554588f1c6b0b5f05e1089d44b116a180769140532a4e4fd0c3aac1207c7747 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P2.log` | 13022 | 63 | d7c1441dc630f8db924efc5f0c52d0ccb78c884becc34f5939f268cae89a8ed6 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P2.precheck.log` | 1754 | 14 | 8741e72cc12beeb4f60bca0a7c8386085e89b684b8f49928d5357316b24d6315 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P3.jsonl` | 6342 | 5 | 935dd17614efa59b5d76a68608a3bcb498007a4b16de9845586f058bedafadf3 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P3.log` | 13158 | 63 | 9ceece19ffaf506066f7d8d27a15a5289958961bcca32008b5e5a44f9355093c |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/P3.precheck.log` | 1754 | 14 | c0ff2bee19f1ce79a70375d812b771ce43d806c3b408ebe324b033f9dc324645 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/server-P-preview.log` | 39 | 1 | ecbd7eb35ac4acd913ff89a5390ee30069b6e910709e5626dc3f8fc34eadb53f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/tally.txt` | 1737 | 19 | 55aa3b3abb71dbe07320dc5bb309a7b4bd3add02969d235388b5306187528116 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/warmP.jsonl` | 6233 | 5 | 5341812e59986af398055ed537e3f9183d60f1738fa7a60f7094aa4c1c61cfd9 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/warmP.log` | 13066 | 63 | 7ac9b26c8f4ef8d2fa27d9dad1111a0ebddad33640d71f58f1e75dcc9f43bd05 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/task2/wrap-P-green/warmP.precheck.log` | 1757 | 14 | 4d1fef91fb943df605d59323e1193cad08c316e6d2f7ecb992f2325b4f564995 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/trace-summary-3-baseline-misses.txt` | 4794 | 32 | 082f94c023482809927b858cf847b9f26611997f007c006dff25597ffe848064 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/trace-summary-comparison.txt` | 15241 | 93 | ecd49d8f879a23505195b41810c69ee390a0116cc9ddfd1a7f836f017af23f71 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/trace-summary-search-misses.txt` | 4558 | 30 | 97015faa6ac2bc97574aae05d156fa27e21143a61aca6fd9c9049174ae84fbc4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A.log` | 8725 | 84 | a1725483795f6c3050688a2024ee85b9fa511f141e8554049e0c6ea929cf8414 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A1.jsonl` | 10484 | 10 | fca132de6b65e4c9263e6253fdfb35a9356a65b8a83edec4af43f2e108cabb63 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A1.log` | 20170 | 83 | c5467d6323f8681fef269a44171f91663e31cd76f859ee9487efbd5b6c25f0cc |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A1.precheck.log` | 1579 | 13 | 4469477150e788a4127df543f3ef017e09d5845bf42594d272ec43b1747a7b6d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A2.jsonl` | 11203 | 10 | 08cf87c06cbe1650d0c8b56482342860dab4d6877cf709c0393e33547cb97e8f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A2.log` | 21362 | 83 | b77169ecefaa65aa87a654a683d955bfb6f0652b6b84470fa36ed627cfc552c6 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A2.precheck.log` | 1579 | 13 | 6221f28de88d6ad716251e02fa6e7472d785510215ebaed05739c514ddf566e8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A3.jsonl` | 10364 | 10 | 39ef329763f1e65bb30add9554025fd5ddbcc0b0f0afa04913e75bd820a36e61 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A3.log` | 20198 | 83 | 074dcd7971838a1f261eb3f285920e677b9aeeb4c40e4a862b23b34a39e11783 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/A3.precheck.log` | 1579 | 13 | a092b528cea603e7d38921fbcf8ecdc995bfe534544556cd654bdc11fb8cc773 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/server-A-dev.log` | 73 | 4 | 97316b7caf14057b9b578fc2b4877bf9550e43aca34642a16614cc7fcadd73e8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/tally-warmup-uncounted.txt` | 1225 | 16 | 4fca69d676108ca2bd695c2e369d5ea0c0426c7fb50f5531c8fa979750c3e098 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/tally.txt` | 3183 | 36 | 246d2299bd04a42986642b8901fee079b1c338e41bdf9e015806da52dc53c71e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/warmA.jsonl` | 9196 | 10 | 55f0bd8d97ccb33196dfc8d5421695760276ed054cec067a694df68f4517f1b3 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/warmA.log` | 17903 | 83 | f5a965f133a9a95b071d49d6ba8d64d3e57f5d9d1d1c18457f2063491d82132e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-A/warmA.precheck.log` | 1582 | 13 | fbf38217a3106ef565ed610e34cb43ed8e8da0c143df6d607346f0e2757fb84b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted.log` | 8157 | 75 | 3472cd616540f7f39951dcd50f90a1e6ca7dfb729fd6eeb559d7e8a24485b889 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/B1.jsonl` | 133631 | 92 | 00a9855c5bf6548f096ca83e026f933625a852d16705f833791923d598aaf15f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/B1.log` | 251813 | 719 | 36f641440344eeec24ed76434e1f7d3ce36ac594f49e7736a631091e5da6235d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/B1.precheck.log` | 2487 | 20 | c4658eb6c77c7976bac263393672cfc5b92cc098ed9b97be8a6c27164933938f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/server-B-dev.log` | 257 | 7 | c6ff8171675c51ffdc496b16ffc3ff5ec155ac771035406d9f8c1487c24ed650 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/server-B-nohmr.log` | 72 | 4 | 216b78fee2990562a7777b96eabe460a2f3b2bef33938cce9dcaeb0186c82ae9 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/server-B-preview.log` | 39 | 1 | ecbd7eb35ac4acd913ff89a5390ee30069b6e910709e5626dc3f8fc34eadb53f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/tally.txt` | 2785 | 58 | 27b4fc2248bb5a6f55aed6f91a22e85237f9731945a27da9ad1c9dffe1d45aec |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/warmB.jsonl` | 0 | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/warmB.log` | 8253 | 247 | 686926701983c654ba1d5f7ff19cd7cdfa2fd9ca9f734ace6219fb8e762f07b8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B-attempt1-aborted/warmB.precheck.log` | 2490 | 20 | 889165bf6a242e51a589dc2e977d3b11afb1eeed3a949d56d44006a4ce95b4a5 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B.log` | 13913 | 121 | a4a14f2f6f8dc7361e12f3838476ebeab69d832c6b4395a074b08c98a0b71815 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B1.jsonl` | 221169 | 160 | 0f0b9189700ddd44fb4127519d05c7485634db5f438e7a1f6bac9eda5619370f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B1.log` | 414630 | 1185 | fb4b0683f90dfba84d1d1ac9ac9ef79bdc1fcd6946943ee11c828c666bf9e748 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B1.precheck.log` | 2407 | 19 | 18db49ff867da5ce7a021261ba0cade52e023d63a16923f74a34d95ff8ee8852 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B2.jsonl` | 220555 | 160 | c2f2a8cf16dae83f71d522c2e6f289fd847fa474e76677407aea2d8fe5fe685d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B2.log` | 413799 | 1185 | 08caddfbc304787891c3185d3dc5ae2c0c99a1e71e8fa96e4308049377692fa8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B2.precheck.log` | 3115 | 23 | 42de5711a0e923f7ac48a57fb62adf8489c9a23de7b8cbf224a71d8e20e7783b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B3.jsonl` | 221035 | 160 | 715da020ded8a49e257b65ee83418773bd1682abcf02819844f0f911b34dc330 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B3.log` | 414883 | 1185 | 958fcbc67c41d9844245c41c18c61445084bf48acc7d0920b42051b934629ca8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/B3.precheck.log` | 3115 | 23 | 6ef88b2b199cdb30c618827eb3669c42ad6f0e0ceec2a915da463add41c1fb5d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/server-B-dev.log` | 72 | 4 | b4bae0d755c84131438067f69232327cf2735a5ddb04e2c19393adadf0362cfa |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/server-B-nohmr.log` | 72 | 4 | cee4ef0f49b20c8907fe8b10857725ee9ddf01493ea970ee40c99255838d703d |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/server-B-preview.log` | 39 | 1 | ecbd7eb35ac4acd913ff89a5390ee30069b6e910709e5626dc3f8fc34eadb53f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/tally-warmup-uncounted.txt` | 3828 | 48 | 4e269a5934cc733dc8b22fc79cab72e2eb9c06c4f6e754c84fd5c8093ee643a2 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/tally.txt` | 55818 | 576 | 3ff306c48f2b8a74d0ff381e84707a3c5e0fa2801f98cbe67f5ef4769d632c65 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/verdict.txt` | 2036 | 20 | 6a739c50ec5a65c79ec583ccac5d5e057ab17e6cd5451a319d25d89dde04d5cb |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/warmB.jsonl` | 28139 | 30 | 80021c69809ede62ee80e7fcb0a5ee7ef62d75bc38c06be711d811cb05fdcff2 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/warmB.log` | 51976 | 203 | f1d482e773bd9e6564f952ca25db9c729a468803977c86f4682fe4e376c6d5be |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-B/warmB.precheck.log` | 2410 | 19 | 496c296cd7af8091392d9164e82a77f4d3ddb7c4a0a44360bc260affc2b065ea |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C.log` | 10722 | 90 | ccd9c86312a6e1ee8c5a96a3b9979f49e74a910d9b7448f23cad15ca22f81b5b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C.b1.trace.base.probe.care.c1.json.gz` | 229801 | n/a (gzip) | 0fce34045d7b3c24f08b38b27a77caba91955ad2c8b82b7228be8779a59cf0bf |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C.b1.trace.base.probe.care.c2.json.gz` | 230135 | n/a (gzip) | adf37caedc8e1b5247c4f6a4c14b230b0ce8397c8529c3c29ea62ac0ffc8265a |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C.b1.trace.base.probe.notif.c2.json.gz` | 354622 | n/a (gzip) | 5aef53e88151165ac06fa1871545ef905e8166c1bc89dd885f60bd6f9b61ad52 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C1.jsonl` | 22744 | 50 | dddf5212f34479126316fc7a1f0e36dd0949cfafb259f9dbb7b76afa21875820 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C1.log` | 45544 | 263 | 9e61c4b23a660d0780a0f68e95c0e0451b373047c9f64f515639f287e4ba9701 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C1.precheck.log` | 2484 | 18 | 42739f1ade2b0bd9524c2f94d8ed177e71fa7a7704cbfd8a7bd82ed25d207110 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C2.jsonl` | 0 | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C2.log` | 373 | 6 | a063c34289d57dc686415abccbc88b3286afb36b86bf45c768795c3a4744be16 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/C2.precheck.log` | 2484 | 18 | 463652938360e7852c91ba7d138eb50827dece1532e84c41ac9d060b8575b69b |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/server-C-dev.log` | 72 | 4 | ce3fae6c3b34731d1dee01e8fc42ce66c0eda32480702df1db7f6a1aa4dbadc1 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/tally.txt` | 1096 | 14 | da07ffb16c0e9ba4936ef3af4b44c8aa0556dd32449fa7d0a5b0245b14bde601 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/warmC.jsonl` | 9292 | 10 | 46e387f20542d7205675806a1751dcbb7dd1ae159309e28fcdadaa5724cd43ae |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/warmC.log` | 18086 | 83 | 16ecbc065560033c86f825338f168a32c83b72703db242a35b33de5d0f849bff |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-C/warmC.precheck.log` | 2487 | 18 | e67be2aad6b0409e7af592be2c4bb147e262f3702c7a4870fbcbca6a70087a28 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D.log` | 12738 | 103 | d9883ac9877cdecf2763dfbbaa87c92065f2b7e233727976f26665113900d849 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D1.jsonl` | 7833 | 9 | 73b3f2d87731397db4929e2c78615b7b85d9ee155db0229b68239626a76052f3 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D1.log` | 13331 | 83 | cbc02017fc4b79af20295091ad0b9ef4c050baa2b6b44f1b0ca3c85d9fb7ab04 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D1.precheck.log` | 3123 | 22 | 89760f96548d7d0148214b6bfb48a3c3f7524af180fdf3f3420230d6c4b596a5 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D2.jsonl` | 9150 | 5 | fdfe9eac57f4a7fd550e6f2a6e0496326df63d682fce9b319029fb366334355f |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D2.log` | 10901 | 64 | 278d24334813b2159d0d1d5a5dcf85aab7829ce29053e2b2529ced500e1e6f40 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/D2.precheck.log` | 2942 | 21 | 91d5117f73b7a954a359790d59f745e29bfa8df2a72bc5e74af1ab7f5b7cfd8a |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/server-D-dev.log` | 72 | 4 | afd22c8f638d764962e6bd87e1c2dd1b79d616022d5bad31b6a036552eb356fb |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/tally-D1.txt` | 1301 | 21 | 839a8c9527440145dc86e47fccaa5296ea19334cc264a837a7a76e1f2aca9311 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/tally-D2.txt` | 610 | 9 | df4c7f1fe4def7bd58d72031595ac0e31156a885c19e7648c5074b8c4d10d25e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/warmD.jsonl` | 9510 | 10 | acaecc3d741d41e5f93172516a50d5d0108bce2019da16f67de26f020e30d3f7 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/warmD.log` | 18304 | 83 | 6b63720d26b388a80610a70e21ff91f3f18661e90f62843a942f75905a31f2f8 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-D/warmD.precheck.log` | 2945 | 21 | ca22dd32c81a5dea59b987b906e2473f993796841baddf1d8380a612ba9d47f2 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E.log` | 7650 | 68 | 0a841a531ebcf354a8e5962e1e2cbbe8a5569eeedd4472879efdef760fac90aa |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/Cs.b1.trace-search.base.probe.search.c1.json.gz` | 252348 | n/a (gzip) | bfa06930e875bcfff31c2e288f57dda76f9514adc2624a000cb40e1361fc9cb4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/Cs.b1.trace-search.base.probe.search.c4.json.gz` | 258823 | n/a (gzip) | ac615e4323186680980bab70afd51aa03d283eb98d8f5a347fbcb1a5a532ece4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/Cs.b1.trace-search.base.probe.search.c5.json.gz` | 257779 | n/a (gzip) | 64938c0da28ae4b1a5760619ad860fe42dc618a9c0df3b1fdc2e4c8bc0b5df72 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/E1.jsonl` | 7457 | 20 | ba93b75e7200b707256b9845485a80eb575609317562a82858198a51b1ee4a73 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/E1.log` | 15356 | 123 | 5eeeda9a8da21dbd45b9966984427addc4d7cffb086422e5ebb15ca85ce33243 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/E1.precheck.log` | 2303 | 17 | 7ab579c0c045f36a2a72472972fe622fbf939b7a1c596a5320ff0a686cde0213 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/server-E-dev.log` | 72 | 4 | b5b3bcc498013a0334636c4d1c6b1284589945f5ce7107d937d949b33ebf3e65 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/tally.txt` | 652 | 9 | 90358f53c891268ec89be3176be0370485bd0d509801c5ff12641edbe50cbe84 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/warmE.jsonl` | 9525 | 10 | be3c5e93d6feecebd155325c96eb83f0c2a08bdfd0c7f14def1ae60c1a1e30b4 |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/warmE.log` | 18316 | 83 | 3350be805afbf700a2fa3575a74d99e0c730bb890e8cd49df3a537a490ed381e |
| `docs/reviews/2026-11-02/stillness-nav-evidence/logs/wrap-E/warmE.precheck.log` | 2306 | 17 | 0f1aa87645e069f9cabc2e6c74ec4dddb9e3981160342b4ddb17972b48e49c95 |
