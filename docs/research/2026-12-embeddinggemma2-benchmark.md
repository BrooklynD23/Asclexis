# EmbeddingGemma 2 benchmark (E-B): results and recommendation

**Recommendation: no-go for now.** Keep all-MiniLM-L6-v2 as the only embedding model and do not build the opt-in feature (E-C) on this evidence. EmbeddingGemma 2 ranks the right chunk higher (MRR@10 +0.069, nDCG@10 +0.058), but it finds no more of the right chunks in the top 10 that the chat path actually retrieves (recall@10 0.939 vs 0.947), and it costs about 17 times the disk, 3 times the RAM and 10 to 20 times the CPU time per chunk and per query.

Model facts and sources: [2026-12-embeddinggemma2.md](2026-12-embeddinggemma2.md). Raw output: [2026-12-embeddinggemma2-benchmark.json](2026-12-embeddinggemma2-benchmark.json). Script: `src/backend/scripts/bench_embeddings.py`. Fixture: `src/backend/tests/fixtures/retrieval_eval/v1.json`.

## Setup

- **Data.** 182 synthetic documents written by a model for this benchmark (lab panels, imaging, visit notes, discharge summaries, medication lists, pathology), chunked by the product chunker with default settings into 196 chunks. 61 queries with labelled relevant chunks: 20 exact, 16 paraphrase and 25 lay ("sugar test", "kidney numbers", "water pill"). No real patient data. Near-miss distractors are deliberate (several lipid panels and A1c results on different dates, left vs right knee, chest X-ray vs chest CT).
- **Models.** all-MiniLM-L6-v2 from the bundled directory, no prompts, 384 dims. EmbeddingGemma 2 (`google/embeddinggemma-2@f9972ac2`), text-only load (271M parameters), card prompts (`task: search result | query: ` and `title: none | text: `), 768 dims and MRL 256 (the card lists 768/512/256/128; 384 is not supported). Both loaded from local directories with the Hugging Face libraries forced offline.
- **Machine.** This WSL dev box: 24 CPUs (torch used 12 threads), RTX 3080 10 GB, Python 3.11.17, torch 2.14.1+cu130, transformers 5.20.1, sentence-transformers 6.1.0. Load average 1.2 before the run, no pytest or Ollama model running. Quality comes from the CPU float32 run; CUDA float32 scores agree to within 6e-7.
- **Seeds and hashes.** Seed 1234; fixture sha256 `4e8ed13b45fe55e0...` (full value in the JSON); git `85a93393`.

## Results (measured 2026-12-05)


Fixture `v1.json` sha256 `4e8ed13b45fe55e0`, 196 chunks, 61 queries. Quality from the cpu fp32 run. Seed 1234, git 85a93393700e84ea64fa3ecd650f4c0469aed84a.

### Quality, overall

| model | dim | R@1 | R@5 | R@10 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|---|
| minilm | 384 | 0.421 | 0.878 | 0.947 | 0.865 | 0.834 |
| embeddinggemma2 | 768 | 0.540 | 0.908 | 0.939 | 0.934 | 0.892 |
| embeddinggemma2 | 256 | 0.518 | 0.885 | 0.937 | 0.928 | 0.882 |

### Quality by query style

| model | dim | style | n | R@1 | R@5 | R@10 | MRR@10 | nDCG@10 |
|---|---|---|---|---|---|---|---|---|
| minilm | 384 | exact | 20 | 0.512 | 0.925 | 0.963 | 0.896 | 0.879 |
| minilm | 384 | paraphrase | 16 | 0.479 | 0.927 | 0.969 | 0.896 | 0.900 |
| minilm | 384 | lay | 25 | 0.310 | 0.810 | 0.920 | 0.820 | 0.756 |
| embeddinggemma2 | 768 | exact | 20 | 0.663 | 0.975 | 0.975 | 1.000 | 0.968 |
| embeddinggemma2 | 768 | paraphrase | 16 | 0.500 | 0.885 | 0.906 | 0.919 | 0.884 |
| embeddinggemma2 | 768 | lay | 25 | 0.467 | 0.870 | 0.930 | 0.891 | 0.837 |
| embeddinggemma2 | 256 | exact | 20 | 0.663 | 0.975 | 0.975 | 1.000 | 0.969 |
| embeddinggemma2 | 256 | paraphrase | 16 | 0.458 | 0.870 | 0.927 | 0.913 | 0.881 |
| embeddinggemma2 | 256 | lay | 25 | 0.440 | 0.823 | 0.913 | 0.880 | 0.813 |

### Cosine score distributions (information only; share is at or above 0.7)

| model | dim | pairs | n | min | p5 | p25 | median | p75 | p95 | max | mean | >=0.7 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minilm | 384 | relevant | 133 | 0.198 | 0.281 | 0.423 | 0.552 | 0.658 | 0.815 | 0.868 | 0.544 | 0.226 |
| minilm | 384 | irrelevant | 11823 | -0.192 | -0.024 | 0.063 | 0.130 | 0.206 | 0.339 | 0.773 | 0.140 | 0.000 |
| embeddinggemma2 | 768 | relevant | 133 | 0.618 | 0.680 | 0.739 | 0.777 | 0.806 | 0.868 | 0.894 | 0.774 | 0.895 |
| embeddinggemma2 | 768 | irrelevant | 11823 | 0.487 | 0.563 | 0.598 | 0.624 | 0.655 | 0.707 | 0.841 | 0.628 | 0.063 |
| embeddinggemma2 | 256 | relevant | 133 | 0.663 | 0.700 | 0.754 | 0.795 | 0.826 | 0.882 | 0.907 | 0.792 | 0.947 |
| embeddinggemma2 | 256 | irrelevant | 11823 | 0.482 | 0.578 | 0.617 | 0.645 | 0.677 | 0.728 | 0.865 | 0.648 | 0.127 |

Max abs score difference against the quality device: minilm 384: max_abs_score_diff_cuda_vs_cpu = 4.77e-07; embeddinggemma2 768: max_abs_score_diff_cuda_vs_cpu = 4.17e-07; embeddinggemma2 256: max_abs_score_diff_cuda_vs_cpu = 5.96e-07.

### Performance (one fresh process per row)

| model | device | dtype | status | cold load s | embed ms/chunk | query p50 ms | query p95 ms | peak RSS MB | peak torch alloc MB | peak torch reserved MB | params M | disk MB | bytes/chunk by dim |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| minilm | cpu | float32 | ok | 4.01 | 7.90 | 8.8 | 9.8 | 1119 | n/a | n/a | 22.7 | 87 | 384:1536 |
| minilm | cuda | float32 | ok | 4.51 | 0.70 | 8.3 | 13.6 | 1391 | 209 | 274 | 22.7 | 87 | 384:1536 |
| embeddinggemma2 | cpu | float32 | ok | 7.41 | 129.03 | 84.6 | 97.8 | 3405 | n/a | n/a | 271.0 | 1455 | 768:3072 / 256:1024 |
| embeddinggemma2 | cuda | float32 | ok | 7.94 | 5.94 | 57.4 | 73.7 | 2458 | 2070 | 2410 | 271.0 | 1455 | 768:3072 / 256:1024 |
| embeddinggemma2 | cuda | bfloat16 | ok | 7.30 | 3.78 | 69.3 | 90.0 | 1921 | 1378 | 1580 | 271.0 | 1455 | 768:3072 / 256:1024 |

Prompts used: {"embeddinggemma2": {"query": "task: search result | query: ", "document": "title: none | text: "}}

Environment: python 3.11.17, torch 2.14.1+cu130, transformers 5.20.1, sentence-transformers 6.1.0, cpu count 24, torch threads 12, devices {"cpu": "x86_64", "cuda": "NVIDIA GeForce RTX 3080"}.

Recall@1 cannot reach 1.0 for a query with more than one relevant chunk, so read it against the other model, not as an absolute.

### Is the quality gain real? (paired, per query)

A paired bootstrap over the 61 queries (10,000 resamples, seed 1234, EmbeddingGemma 2 at 768 minus MiniLM, CUDA float32). This was a one-off analysis script, not part of the committed benchmark.

| metric | mean difference | 95% CI | EG2 better / worse / tied |
|---|---|---|---|
| MRR@10 | +0.069 | -0.002 to +0.143 | 11 / 5 / 45 |
| nDCG@10 | +0.058 | +0.002 to +0.112 | 24 / 10 / 27 |
| recall@10 | -0.008 | -0.051 to +0.034 | 3 / 5 / 53 |

By style (MRR@10): exact +0.104 (3 better, 0 worse of 20), paraphrase +0.023 (1 / 1 of 16), lay +0.071 (7 better, 4 worse of 25).

### Run-to-run variation

An earlier full run on the same box (before the review fixes, with one label fewer on q59 and a 2048-token cap) gave identical quality numbers apart from q59, and CPU timings of 152.9 ms per chunk and 106.2 ms per query for EmbeddingGemma 2 (vs 129.0 and 84.6 here) and 7.9 and 8.4 ms for MiniLM. Treat the latency ratios as a range: 16-19x per chunk and 10-13x per query on CPU.

## Recommendation and reasons

**No-go for now.** Reasons, most important first:

1. **No gain where the product looks.** The chat path retrieves the top 10 user chunks (`modules/rag.py:260`, `top_k: int = 10`; the call at `:1325` does not override it). Recall@10 is equal within noise (0.939 vs 0.947; 3 queries better, 5 worse). The gains are in ordering inside the top 10 (MRR, nDCG, recall@1), which matters less when all 10 chunks go to the model.
2. **The gain is small and uncertain on this set.** The MRR@10 interval crosses zero; nDCG@10 clears it by 0.002. The set has 61 queries and was written by a model, so it measures direction, not size. Lay queries, the case that motivated the test, improve (MRR +0.071) but EmbeddingGemma 2 is worse on 4 of the 25.
3. **The costs are large and certain.** On CPU (the product requirements install CPU torch, and not every patient machine has a GPU): 16-19x the embed time per chunk (about 0.13-0.15 s against 8 ms, so a 2,000-chunk re-index takes about 4-5 minutes instead of 16 s), 10-13x the query time (85-106 ms against 8-9 ms), 3x the peak RAM (3.4 GB against 1.1 GB), 1.8x the cold load, 17x the disk (1,455 MB against 87 MB) and 2x (768) or 0.67x (256) the vector storage per chunk.
4. **New dependencies.** `torchvision` (needed even for text) and `sentence-transformers>=6.1.0`.
5. **256 dims is nearly as good as 768** (nDCG@10 0.882 vs 0.892), so if this is revisited, 256 keeps vector storage below MiniLM's.

What would change the answer: a larger labelled set from real (consented, redacted) question patterns showing a recall@10 gain on lay queries, or a product change that keeps fewer than 10 chunks (then ranking quality would matter more).

### Score distributions (information only)

EmbeddingGemma 2 scores everything high: the median irrelevant pair is 0.62 (768) and 6.3% of irrelevant pairs reach 0.7, against 0% for MiniLM. Its relevant and irrelevant ranges overlap (relevant p5 0.68, irrelevant p95 0.71). Any cut-off tuned for MiniLM would not carry over. No threshold is proposed; retrieval has none today, and the 0.7 in tests is unchanged.

## What E-C would need (only on an owner "go")

- **Dependencies.** `sentence-transformers>=6.1.0` (the repo floor is `>=2.2.0`) and `torchvision`, which the loader imports even for text-only use (measured: `ImportError: EmbeddingGemma2VideoProcessor requires the Torchvision library`). Both change the install footprint on every platform, including the Windows one-click path.
- **Fetch.** An opt-in `download_models.py embedding --model embeddinggemma2` target pinned to `google/embeddinggemma-2@f9972ac22e696a105c482202646979e33e4b5a1e`, with a sha256 per file, reusing the existing pin and checksum tests per entry. The download is 1.49 GB (one file holding the text, vision and audio weights). This PR does not add the target; the manual fetch command is in the research note.
- **Model registry.** `modules/embeddings.py` gains entries {name, repo, revision, SHA map, dims, query/document prompts}. Unlike MiniLM, EmbeddingGemma 2 needs different prompts for queries and documents, `max_seq_length` set explicitly (the default is unbounded), `float32` or `bfloat16` (never `float16`), and `config_kwargs={"vision_config": None, "audio_config": None}`.
- **Re-index.** Per-profile re-embed of every chunk, swapping rows only after all succeed (embed-before-delete), and flipping the active-model setting only after the swap, because search filters on `model_name` and returns `[]` for rows that have not been re-embedded. At the measured CPU rate a re-index takes about 0.13-0.15 s per chunk, 16-19 times MiniLM's.
- **Settings UI.** Model choice with the download size, a re-index progress bar, and the CPU and RAM cost stated plainly.
- **Offline tests.** Extend the no-network tests (`test_embedding_bundle.py`, `test_embedding_no_network.py`) to the new entry; HC-EMB tests for model selection, dimension mismatch, search filtered by model and re-index over HTTP through `route_client`.
- **Thresholds.** None is added. The score distributions above are information only. The 0.7 in tests stays unchanged and does not transfer to EmbeddingGemma 2.

## How to reproduce

```bash
# one-time, outside the repo (no token needed; see the research note)
HF_HUB_DISABLE_TELEMETRY=1 python -c "from huggingface_hub import snapshot_download; snapshot_download('google/embeddinggemma-2', revision='f9972ac22e696a105c482202646979e33e4b5a1e', local_dir='$HOME/models/embeddinggemma2')"
# a bench venv with CUDA torch, torchvision, sentence-transformers 6.1.0, transformers 5.20.1
cd src/backend
python scripts/bench_embeddings.py --minilm-dir models/embeddings/all-MiniLM-L6-v2 \
    --gemma-dir ~/models/embeddinggemma2 --out-dir ~/asclexis-evals/embed-bench --devices cpu,cuda --repeats 3
```

No pytest and no Ollama model may be running at the same time; the run takes about 4-5 minutes on this box.
