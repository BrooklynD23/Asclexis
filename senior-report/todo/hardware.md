# Hardware: what the repo records, what is unknown, and a benchmark plan

Local working note for the senior report (TODO register: "hardware specs + hardware benchmark run"). Not committed. Built 2026-11-24.

**Sources.** Cited files are identical on `origin/main` (`d9c46952`) and in the working tree, so line numbers hold on both. Short citations name the file as first given in the same section (for example `judge-laya/00-README.md` is `docs/research/2026-10-22-judge-laya/00-README.md`). Files that are being untracked are pinned to `d9c46952` where cited (`workflow-optimization-quiet-box.md@d9c46952`, `report-draft.md@d9c46952`, `senior-report-showcase-plan.md@d9c46952`).

**Labels.** *Recorded* = written in a repo file (cited). *Measured now* = run in this session. *Derived* = arithmetic on recorded values, not run on a machine. *Unknown* = owner to fill. Nothing here is an owner-reported fact unless it says so.

**Privacy.** The GPU host's network name is recorded at `docs/reviews/2026-10-28/qwen3-4b-tier.md:61`. It is not copied here.

**Name check.** The phrase "Windows check box" does not occur in the repo. The nearest records are the Windows-run checks listed under section 1. Treat the Windows host as the one meant, and confirm.

---

## 1. Machines the repo describes

| Name in repo | What it is | Recorded specs | Where | Status |
|---|---|---|---|---|
| **GPU box**, "quiet box", "model host", "RTX 3080 machine", folders `rsi-runs/*-gpubox` | Windows host running WSL2 (Linux side). The working machine from 2026-10-20 ("continue on the GPU machine"). Holds the local models, the RTX 3080, and the timing runs | Ryzen 9 5900X, 12 cores / 24 threads; 37 GiB RAM and 49 GiB swap as seen by WSL; RTX 3080 10 GiB; driver 610.88; Ollama 0.40.5; WSL kernel 6.6.114.1-microsoft-standard-WSL2 | `workflow-optimization-quiet-box.md@d9c46952:L35-42`; `qwen3-4b-tier.md:61-64`; `kv-prefix-measure.md:29,57`; `gc5-model-host-evidence.md:20`; `queue.md:77` | Recorded and measured inside WSL on 2026-10-21 to 2026-11-11. Windows-side totals unknown |
| **Laptop**, "dev machine", "this laptop" | Windows laptop running WSL2. CPU only, no GPU, no Ollama. The dev machine until 2026-10-20 | 6 vCPU and 22 GiB in WSL (2026-10-20). CPU model not recorded. A 12.4 GB reading exists too (section 4) | `gc5-real-model-evidence.md:20`; `owner-decisions-2026-09-27.md:176` (MM-HOST: "This laptop lacks the resource to meaningfully run this test"); `queue.md:77`; `packaging-decision.md:85` | RAM conflict. Otherwise unknown |
| **Windows box**, "Windows machine", "Windows desktop" | Owner's native Windows environment: `dev.bat` and `dev.ps1`, Windows vitest and Windows E2E runs, Windows Python 3.13.7 backend runs (Sept 2026) | None recorded (no CPU, RAM, GPU or Windows build) | `docs/dev/setup.md:15-17`; `test_legacy_eval_gate.py:62`; `owner-decisions-2026-09-27.md` (NPM-AUDIT-SCHED); `mvp-rows-plan.md:140` (Windows box run) | Whether it is the GPU box is unconfirmed. The WSL2 layout suggests it is, but nothing says so |
| **CI runners** (GitHub-hosted) | `ubuntu-latest` for most jobs; `ubuntu-24.04` for the four E2E shards and the nightly gates | Not recorded in the repo | `.github/workflows/ci.yml:22-548`; `nightly-gates.yml:32`; `2026-09-30-CI01-cpu-torch-ci-disk.md:8` (E2E Smoke failed with "No space left on device") | Runner specs unknown. Check the GitHub docs on the run date |
| **This sandbox** (the agent's container) | Not owner hardware. Dry-run host only | *Measured now:* 4 vCPU Intel Xeon at 2.30 GHz, 15 GiB RAM, Ubuntu 24.04.5, kernel 6.18.44, no GPU (`nvidia-smi` absent), 58 GB free on `/` | measured with `nproc`, `free`, `lscpu`, `nvidia-smi` | Do not use for benchmark numbers |
| **Mac** | None recorded | none | `mvp-rows-plan.md:737` ("Mac stays unencrypted until someone tests it on a Mac") | Unknown whether the owner has one |

---

## 2. Known specs of the GPU box

- **CPU.** Ryzen 9 5900X, 12 cores and 24 threads. *Recorded:* `nproc` = 24 (`workflow-optimization-quiet-box.md@d9c46952:L39`); `judge-nli-tune/00-README.md:8` gives "12 physical cores / 24 SMT threads". `pyslot.sh:4` records the 24-logical-CPU measurement of 2026-11-11.
- **RAM.** 37 GiB and 32 GiB free at 2026-11-11 21:50 PST, as seen by WSL (`workflow-optimization-quiet-box.md@d9c46952:L40`). `.wslconfig` caps memory and swap, but the values are not recorded (`:45`). Windows-side total: *Unknown.*
- **GPU.** NVIDIA GeForce RTX 3080, 10240 MiB. Idle use was 1199-1210 MiB on 2026-10-22 (`kv-prefix-measure.md:29,57`) and 501 MiB on 2026-10-27 (`kv-numctx-verify.md:62`). Driver 610.88 (`qwen3-4b-tier.md:63`); `judge-laya-ft/00-README.md:318` shows CUDA UMD 13.3. Model variant (Founders or AIB, power limit) is *Unknown.*
- **Whether the GPU is usable.** *Recorded:*
  - The default venv has the CPU build of torch (`torch 2.14.1+cpu`, `torch.cuda.is_available()` False) (`gc5-model-host-evidence.md:22`).
  - A separate venv `~/hc-mm4/.../.venv-linux` has `torch 2.14.1+cu130` and was used for GPU latency (`don-ner-measure.md:70`).
  - The llama-cpp-python 0.3.35 build reports `llama_supports_gpu_offload()` = false (`qwen3-4b-tier.md:63`). So llama.cpp tiers run on the CPU.
  - A CUDA wheel for llama.cpp is a box action that is still open (`queue.md:484`, row LLAMA-GPU-LAYERS).
- **Ollama.** 0.40.5 at `127.0.0.1:11434` (`kv-prefix-measure.md:8`). Default `keep_alive` 5 min (`kv-prefix-measure.md:55`); default context 4096 (`kv-prefix-measure.md:111`).
- **OS.** Windows host, version and build *Unknown*. WSL2 kernel 6.6.114.1-microsoft-standard-WSL2 (`qwen3-4b-tier.md:61`). WSL distro and version *Unknown.*
- **Disk.** All worktrees live on the Windows mount `/mnt/e` (`workflow-optimization-quiet-box.md@d9c46952:L87`). `dev.sh` refuses `/mnt/*` unless `HC_ALLOW_WINDOWS_MOUNT=1` (`docs/dev/setup.md:57`). Capacity and type of the SSD *Unknown.*
- **Python and packages.** `~/venvs/asclexis-311`: Python 3.11.17, llama-cpp-python 0.3.35, transformers 5.20.1, sentence-transformers 6.1.0 (`qwen3-4b-tier.md:65`; `judge-nli-tune/00-README.md:88`). CUDA venv `~/hc-mm4`: Python 3.12.3 (`judge-laya-ft/00-README.md:249`).
- **Load behaviour.** Quiet threshold is load1 below 1.5 (`scripts/quiet_run.sh:35`). Load average reached 13 to 18 during the 2026-10-28 runs (`qwen3-4b-tier.md:66`). Slots are 6 of about 2 GB each (`pyslot.sh:4`; raised from 3 on 2026-11-12, `queue.md:1285`).

## 3. Laptop (pre-2026-10-20)

- Windows laptop, WSL2, 6 vCPU, 22 GiB, CPU only (`gc5-real-model-evidence.md:20`). This matches the "6-vCPU / 22 GiB" figure in the slot rules (section 4).
- CPU model, GPU (integrated or none) and Windows build: *Unknown.*
- Owner, 2026-10-15: "This laptop lacks the resource to meaningfully run this test" (`owner-decisions-2026-09-27.md:176`).

## 4. Conflicts and stale records (report as findings, do not fix here)

1. **Laptop RAM.** 22 GiB in `gc5-real-model-evidence.md:20` (2026-10-20). 12.4 GB in `packaging-decision.md:85` (2026-10-01). "12 GB RAM, 6 cores, WSL2" in `audit/2026-09-25/waves/wave-2.md:35`, `handoff-2026-10-02-wave3.md:29` and `handoff-2026-10-08-wave4.md:55`. Most likely one laptop with different `.wslconfig` memory caps on different dates. *Unverified.* The owner should confirm.
2. **Slot rules were sized for the laptop.** `RUNBOOK.md` line 3 and `pyslot.sh:4` describe a 24-CPU, 37 GiB box. The quiet-box doc says "the sizing rules are calibrated to a smaller box" (6 vCPU, 22 GiB) and that it "could not tell when the CPU count changed" (`workflow-optimization-quiet-box.md@d9c46952:L45`). The 6-vCPU figure matches the laptop record in item 1 above, not the GPU box.
3. **Three-system CI claim.** `mvp-rows-plan.md:137,140,737` says the SQLCipher workflow `.github/workflows/sqlcipher-platforms.yml` runs on Windows, macOS and Ubuntu, and that "CI on all three systems" was tested. On `origin/main`, `git ls-tree origin/main .github/workflows/` lists only `ci.yml`, `nightly-gates.yml` and `npm-audit.yml`. Every `runs-on` is Ubuntu. The matrix workflow is not on `origin/main`.
4. **Mid-tier model.** Phi-4-mini in `download_models.py:101`, `model_selector.py` (repo `bartowski/microsoft_Phi-4-mini-instruct-GGUF`) and `docs/model_tiers/README.md:13`. Phi-3-mini in `hardware_detection.py:33` (comment), `core/config.py:91` (`default_chat_model = "phi-3-mini"`), `config/.env.example:85` (`DEFAULT_CHAT_MODEL=phi-3-mini`) and `:159`, `docs/04_local_models_inference_plan.md:131` and `features/03_features_prd.md:138`.
5. **Unmeasured speed claims.** `docs/model_tiers/tier3_high.md:59-61` gives "~10-20 tok/s CPU, ~50-80 GPU 6 GB, ~100+ GPU 12 GB". No measurement in the repo supports these. `llama-bench` was never built (`qwen3-4b-tier.md:117`), so no llama.cpp `pp`/`tg` figures come from the standard tool.
6. **Hardware-based recommendation.** See section 5. The app's own detection would recommend the `high` tier (BioMistral-7B) on the GPU box. The measured runs used Gemma 4, Llama and Qwen tiers instead. This is a product question for the owner.

## 5. What the app would recommend (derived, not run)

Rule (`hardware_detection.py:51-57`, `339-361`): effective RAM = RAM + min(24, VRAM − 8) when VRAM ≥ 8 GB. The first tier in `TIER_ORDER` whose RAM and disk requirements are met wins. `gemma4-12b` is skipped without a GPU boost.

| Machine | Effective RAM (GB) | Derived tier | Check |
|---|---|---|---|
| GPU box: 37 GiB, RTX 3080 10 GiB | 37 + min(24, 2) ≈ 39 | `high` (needs 32 GB RAM, 5 GB disk) | Not run. Confirm with `scripts/detect_hardware.py --json` |
| Laptop: 22 GiB, no GPU | 22 | `mid` (needs 16 GB) | Not run |
| Recorded 2026-10-01 box: 12.4 GB, no GPU | 12.4 | `gemma4-e4b` (needs 12 GB) | Matches the logged recommendation (`packaging-decision.md:85`) |

The last row is a check that the rule reproduces a logged result.

## 6. Measurements already in the repo (reuse with the source; re-run before quoting in the report)

| Quantity | Value | Box and runtime | Source |
|---|---|---|---|
| Decode, gemma4:e4b, Ollama | **172-186 tok/s** (derived: `eval_count` / `eval_duration` over 14 rows) | GPU, RTX 3080, Ollama 0.40.5 | `kv-prefix-measure.md:199-212` (derived). `eval_count` includes any thinking tokens (see item 1, `kv-prefix-measure.md:448`) |
| Prefill, gemma4:e4b, cold | **2,779-3,134 tok/s** (derived, 7 cold rows) | same | `kv-prefix-measure.md:199-212` (derived) |
| Cold load, gemma4:e4b | 6.8-7.7 s | same | `kv-prefix-measure.md:193,199-212` |
| Full request, cold | 6-14 s | same | `kv-prefix-measure.md:193` |
| VRAM, gemma4:e4b | 5,986-6,514 MiB at num_ctx 4096 to 32768; "100% GPU" | same | `kv-prefix-measure.md:261-272` |
| Decode, Qwen3-4B, llama.cpp | 13.0 tok/s (4 threads); 13.5 tok/s (8 threads); tg128 mean | CPU only, loaded box (load 13-18) | `qwen3-4b-tier.md:26` |
| Decode, Phi-4-mini, llama.cpp | 13.2 tok/s (4 threads); 14.4 tok/s (8 threads) | same | `qwen3-4b-tier.md:27` |
| Prefill pp512, llama.cpp | 68-100 tok/s (Phi-4-mini at 4 threads 68.3; the other three 92-100), flagged "not usable for comparison" (loaded box) | same | `qwen3-4b-tier.md:24-25` |
| Judge p50 / p95, one answer | Gemma 4 e4b 110 / 160 ms; qwen3:8b 41 / 57 ms; llama3.1:8b 37 / 49 ms; gemma3:12b 294 / 348 ms (GPU) | GPU, Ollama | `judge-laya/00-README.md:24-27`. Owner bound: judge adds ≤ 2 s p95 (`:33`) |
| Laya fine-tuned, judge | 27 / 44 ms (GPU) | GPU | `judge-laya/00-README.md:28` |
| NLI cross-encoder (xsmall), judge | 27 / 34 ms (CPU); 23 / 35 ms (GPU) | CPU and GPU | `judge-nli-tune/00-README.md:22` |
| DeBERTa PII detector, `obi` candidate, per record | p50 133.5 ms / p95 185.7 ms (CPU, 8 threads); p50 19.7 ms / p95 28.2 ms (GPU) | CPU and GPU | `don-ner-measure.md:124` |
| RapidOCR, per page | 3.62 CPU-s single-thread (3.25 s wall); 36.5 CPU-s with default threads on a contended box | CPU | `rapidocr/00-README.md:186-187`. The product fixes threads at 1 (`extract.py:189-190`) |
| NLI predict, per call | median 76.1 ms, p95 142.7 ms (model host); median 60.5 ms (laptop) | CPU | `gc5-model-host-evidence.md:36`; `gc5-real-model-evidence.md` |
| Embedding (all-MiniLM-L6-v2) throughput | **Not measured anywhere in the repo** | — | — |

---

## 7. Benchmark plan

### 7.1 Ground rules (from the repo)

- Run on the GPU box first, then the laptop (CPU only), then the Windows box if it is a separate machine.
- Model runs never share the machine with pytest, Playwright or vitest. Hold the slots with `scripts/hold_slots.sh <cmd>` (holds pyslot locks 1 to 8). For timing, use `scripts/quiet_run.sh [--max-wait S] <cmd>`: it needs load1 < 1.5, no foreign playwright/vite/pytest/uvicorn, and ports 3000, 4173, 5173 and 8000 free (`RUNBOOK.md` quiet-box rules; `quiet_run.sh:3,35`). The 60 s generation timeout skews abstain counts when work shares the box (`workflow-optimization-quiet-box.md@d9c46952:L45`).
- Synthetic data only. Use `src/frontend/e2e/fixtures/synthetic-lab.pdf` and generated text. The real-lab run is a separate owner-run TODO (`senior-report/todo/real_lab_eval.md`).
- Localhost only. Ollama stays at `127.0.0.1:11434`. Never point a benchmark at a remote host.
- Record the state before and after each run: `uptime; nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu --format=csv; ollama ps`.
- Counts: cold n ≥ 3 (unload first), warm n ≥ 5. Report median and p95. Report the first call of a per-page run (model load) separately.
- Record `llama_supports_gpu_offload()` with every llama.cpp number, so a CPU-only build is never reported as GPU.

### 7.2 Capture the environment (once per box per session)

Linux or WSL:
```
nproc; lscpu | grep -E 'Model name|^CPU\(s\)|Thread|Core'; free -h; head -2 /etc/os-release; uname -r
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
ollama --version; ollama list; ollama ps
~/venvs/asclexis-311/bin/python -c "import torch, llama_cpp; print(torch.__version__, torch.cuda.is_available(), llama_cpp.__version__, llama_cpp.llama_supports_gpu_offload())"
cd src/backend && ~/venvs/asclexis-311/bin/python scripts/detect_hardware.py --json
```

Windows (PowerShell):
```
Get-ComputerInfo -Property OsName,OsVersion,OsBuildNumber,CsTotalPhysicalMemory
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion
wsl --version; wsl -l -v
Get-Content $env:USERPROFILE\.wslconfig
```
`Win32_VideoController.AdapterRAM` is capped at 4 GB in WMI. Use `nvidia-smi` for VRAM.

### 7.3 Tier models: tokens per second and time to first token

| Tier (`download_models.py`, `model_selector.py`) | Model | Ollama tag (GPU) | GGUF repo (llama.cpp, CPU) |
|---|---|---|---|
| `low` | Qwen2.5-0.5B-Instruct Q4_K_M | none in repo | `Qwen/Qwen2.5-0.5B-Instruct-GGUF` (`model_selector.py:53`) |
| `gemma4-e2b` | Gemma 4 E2B | `gemma4:e2b` (`download_models.py:89`) | `unsloth/gemma-4-e2b-it-GGUF` (`:62`) |
| `gemma4-e4b` | Gemma 4 E4B | `gemma4:e4b` (`:97`) | `unsloth/gemma-4-e4b-it-GGUF` (`:75`) |
| `mid` | Phi-4-mini-instruct Q4 | none in repo | `bartowski/microsoft_Phi-4-mini-instruct-GGUF` (`:102`) |
| `gemma4-12b` | Gemma 4 12B | `gemma4:12b` (`:111`) | `ggml-org/gemma-4-12b-it-GGUF` (`:115`) |
| `high` | BioMistral-7B | none in repo | `BioMistral/BioMistral-7B-GGUF` (`:127`) |

Judge candidates already measured in the repo, run again only if needed: `llama3.1:8b`, `qwen3:8b`, `gemma3:12b` (Ollama).

**Prompt.** About 2,500 tokens of synthetic text, written into the bench folder from the repo root. Check the count against `prompt_eval_count` on the first call and adjust the repeat count:
```
python3 -c "print(('Synthetic CBC line: hemoglobin 13.1 g/dL, reference 12-16. ' * 160))" > senior-report/todo/hardware-bench/prompt_2500.txt
```

**Ollama (GPU).** Script: `bench_ollama.py`. It unloads the model, then times one cold call and one warm call. Prefill, decode, load and TTFT come from Ollama's own counters. Localhost only.
```
cd /home/user/Asclexis      # repo root, so scripts/hold_slots.sh resolves
scripts/hold_slots.sh python3 senior-report/todo/hardware-bench/bench_ollama.py gemma4:e4b senior-report/todo/hardware-bench/prompt_2500.txt
```
Repeat for each Ollama tag. The script does not send `think`, which matches the app today. `kv-prefix-measure.md:448` found gemma4:e4b spending its output budget on thinking, and `eval_count` counts those tokens. For a thinking model with thinking off (qwen3:8b), pass `think=False` in the `generate(...)` call. The flag is accepted by `core/llm/ollama_provider.py:152-154`.

**llama.cpp (CPU, the app's default runner).** Script: `bench_llama.py`. Runs through `ModelRunner`, so the app's own provider settings apply. Each call uses a unique prefix, so no prompt cache is reused. Decode = 255 / (t256 − t1). TTFT ≈ t1.
```
cd src/backend
for n in 4 6 8 12; do
  LLM_PROVIDER=llama_cpp LLM_MODEL=/abs/path/to/model.gguf INFERENCE_THREADS=$n CUDA_VISIBLE_DEVICES= \
    PYTHONPATH=. ~/venvs/asclexis-311/bin/python ../../senior-report/todo/hardware-bench/bench_llama.py ../../senior-report/todo/hardware-bench/prompt_2500.txt
done
```
`INFERENCE_THREADS` maps to `settings.inference_threads` (`core/config.py:93`). Wrap each sweep in `scripts/hold_slots.sh`. Run once with the CUDA wheel and once without, and record which one loaded.

### 7.4 Extraction latency per page

Script: `bench_extract.py`. It calls `ExtractModule.extract_from_pdf` (`modules/extract.py:398`) and `extract_from_scanned_pdf` (`:897`).
```
cd src/backend
PAGES=$(pdfinfo ../../src/frontend/e2e/fixtures/synthetic-lab.pdf | awk '/^Pages/{print $2}')
PYTHONPATH=. ~/venvs/asclexis-311/bin/python ../../senior-report/todo/hardware-bench/bench_extract.py \
  ../../src/frontend/e2e/fixtures/synthetic-lab.pdf "$PAGES" text
```
For the scanned path, make an image-only copy of the same synthetic pages (`pdftoppm -r 200 -png`, then `img2pdf` or ImageMagick `convert`), and run with `scanned`. Use only synthetic pages. Check the call signatures at `extract.py:398` and `:897` before the first run. The script was syntax-checked only. Stop if a call needs a real profile or database context.

### 7.5 Embedding throughput

Script: `bench_embed.py`. Model: the bundled all-MiniLM-L6-v2 (`modules/embeddings.py:19`, bundle path from `resolve_embedding_model_dir`). The bundle is fetched with `python scripts/download_models.py embedding` (`docs/dev/setup.md:82`).
```
cd src/backend
PYTHONPATH=. ~/venvs/asclexis-311/bin/python ../../senior-report/todo/hardware-bench/bench_embed.py cpu
PYTHONPATH=. ~/hc-mm4/src/backend/.venv-linux/bin/python ../../senior-report/todo/hardware-bench/bench_embed.py cuda   # CUDA venv only
```

### 7.6 Tier recommendation check

`cd src/backend && ~/venvs/asclexis-311/bin/python scripts/detect_hardware.py --json` on each box. Compare with section 5.

### 7.7 Results template

| Date | Box | Runtime | Model (tier) | Quant | Threads or GPU | Cold load s | Prefill tok/s | Decode tok/s (median, p95) | TTFT s | Peak VRAM MiB or RSS MiB | Load1 before/after | `llama_supports_gpu_offload` | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | | | |

Per-page and embedding results go in a second table with: input (synthetic file and page count), first-call time, median and p95 per page, and box state.

---

## 8. Owner fill-in (unknowns)

| Item | GPU box | Laptop | Windows box (if separate) |
|---|---|---|---|
| Physical make and model | ____ | ____ | ____ |
| CPU model | Ryzen 9 5900X (recorded) — confirm | ____ | ____ |
| RAM, Windows total | ____ (37 GiB seen by WSL) | ____ (22 GiB or 12.4 GB?) | ____ |
| `.wslconfig` memory and swap caps | ____ | ____ | ____ |
| GPU model, variant | RTX 3080 10 GiB (recorded) — confirm | none? | ____ |
| Windows edition, version, build | ____ | ____ | ____ |
| WSL distro and version | ____ | ____ | ____ |
| SSD type; free space on C: and E: | ____ | ____ | ____ |
| Python used for product runs | 3.11.17 venv; 3.12.3 CUDA venv (recorded) | not recorded | 3.13.7 (Sept 2026, recorded) |
| Used for the live demo or E2E recording? | ____ | no (MM-HOST) | ____ |
| Is the Windows box the same machine as the GPU box? | ____ | — | ____ |

Also needed:
- **Mac.** Does the owner have one? Has SQLCipher ever been run on macOS?
- **CI runner specs.** Accept "not recorded" or record them from the GitHub docs on the run date.
- **Second self-hosted runner** (quiet-box doc §8 Q6, option K). Unanswered. Public-repo risk at `workflow-optimization-quiet-box.md@d9c46952:L111`.
- **Quiet window** (quiet-box §8 Q2). Unanswered: fixed overnight window with a 30-minute daytime cap?
- **CUDA wheel for llama.cpp** on the GPU box (`queue.md:484`). Box action, not recorded as done.
- **`gemma4:12b` pulled on the model host** (`2026-11-08-batch-1107f-0-plan.md:50`). Recorded as an owner action; not recorded as done.
- **Tier default.** Is `high` acceptable as the GPU box's recommendation (section 5)?

Answered and recorded: raise pyslot slots from 3 to 6 (`queue.md:1285`, answered 2026-11-12).

---

## 9. Stale or wrong records to report as findings

Repeated from section 4 for the findings list:

- Mid tier: Phi-4-mini (download script, model selector, tier README) vs Phi-3-mini (hardware comment, `core/config.py:91` default, `config/.env.example:85,159`, `04_local_models_inference_plan.md`, `03_features_prd.md`).
- `tier3_high.md:59-61` speed claims are not measured.
- `mvp-rows-plan.md:737` claims CI on three systems; `origin/main` has only Ubuntu runners.
- Slot rules (`RUNBOOK` and `pyslot.sh`) were sized for the laptop (6 vCPU, 22 GiB), not the GPU box.
- Laptop RAM conflict (22 GiB vs 12.4 GB vs 12 GB).

---

## 10. Files in this folder

- `senior-report/todo/hardware-bench/bench_ollama.py`, `bench_llama.py`, `bench_extract.py`, `bench_embed.py`. Syntax-checked only (`python3 -m py_compile`) in the sandbox. Not run against any model host. Not committed.
