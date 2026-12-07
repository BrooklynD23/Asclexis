# EmbeddingGemma 2: research notes (E-A)

Phase E-A of the EmbeddingGemma 2 evaluation. Owner decision 2026-12-05: benchmark EmbeddingGemma 2 first; all-MiniLM-L6-v2 stays the bundled default either way. The benchmark is in [2026-12-embeddinggemma2-benchmark.md](2026-12-embeddinggemma2-benchmark.md).

Web facts fetched 2026-12-06 UTC (2026-12-05 local) by a research agent; the orchestrator re-fetched the HF API, `config_sentence_transformers.json`, `sentence_bert_config.json`, `modules.json` and the card, and confirmed the repo id, sha, `gated: False`, `apache-2.0`, prompt strings, MRL dims (no 384), file sizes and the float16 warning. Runtime facts are in "Runtime checks" below and were measured on the dev box.

Marks: **VERIFIED** = read from a primary source fetched in this session, or measured. **UNVERIFIED** = not confirmed, with the reason.

## Result

EmbeddingGemma 2 exists on primary sources as `google/embeddinggemma-2`. It is one multimodal checkpoint, not a separate text-only repo. Text-only is a load option on that checkpoint. The predecessor `google/embeddinggemma-300m` is gated and its raw files return 401 without a token.

## 1. Repo id and commit sha

| Item | Value | Mark |
|---|---|---|
| Main repo | `google/embeddinggemma-2` | VERIFIED (HF API, 200) |
| Text-only repo | none found under `google/` | VERIFIED by search (see Search log) |
| `sha` (API `/api/models/…` and `/revision/main` agree) | `f9972ac22e696a105c482202646979e33e4b5a1e` | VERIFIED |
| `createdAt` / `lastModified` | 2026-09-14T14:53:42Z / 2026-10-28T07:19:46Z | VERIFIED |
| Launch date | Oct 06, 2026 (Google blog dateline) | VERIFIED |
| arXiv 2610.37364 v1 | submitted 27 Oct 2026, v2 9 Nov 2026 | VERIFIED |

Repo created 2026-09-14, three weeks before the launch post. The API does not say when it became public; UNVERIFIED.

## 2. Licence

- HF YAML and API `cardData.license`: `apache-2.0` (VERIFIED).
- Card body: "License: Apache 2.0", linking to `https://ai.google.dev/gemma/docs/gemma_4_license`. That page is titled "Apache License 2.0" and carries the full Apache License, Version 2.0, January 2004 text (VERIFIED).
- Launch blog: "released under a commercially permissive Apache 2.0 license" (VERIFIED).
- ai.google.dev overview: "EmbeddingGemma 2 is provided with open weights and licensed under the Apache 2.0 License" (VERIFIED).
- The card still says: "Deployments must adhere to the Gemma Prohibited Use Policy" (VERIFIED, README). This is a use policy, not a licence change.
- The Gemma Terms of Use do not apply to EG2 by the card's own statements. The Gemma Terms page says it covers Gemma models listed in its appendix and "For Gemma 4 terms, see the Gemma 4 license" (VERIFIED).

## 3. Gating

| Model | HF API `gated` | Raw file without token | Gate text in HTML | Mark |
|---|---|---|---|---|
| `google/embeddinggemma-2` | `False` | 200 (README, config, sentence-transformers JSON) | none found | VERIFIED |
| `google/embeddinggemma-300m` | `manual` | 401 "Access to model … is restricted" | "you're required to review and agree to Google's usage license"; "you have to accept the conditions to access its files" | VERIFIED |

No token was used. Download with a token and licence acceptance for the predecessor was not tested.

## 4. Text-only variant and file sizes

- No separate text-only repo. The card says to load text-only with `SentenceTransformer(..., config_kwargs={"vision_config": None, "audio_config": None})`, giving an effective 270M (VERIFIED, card "Selective Encoder Loading").
- Parameters: card says 740M total = 130M backbone + 140M embedder (text 270M) + 170M vision + 300M audio. API safetensors total is 744,371,512 (BF16). The 4M gap is not explained; UNVERIFIED.
- Sizes from `?blobs=true`: only `model.safetensors` is a weight file.

| File | Bytes |
|---|---|
| `model.safetensors` (BF16, all modalities) | 1,488,915,288 (about 1.39 GiB) |
| Sum of all safetensors | 1,488,915,288 |

- Whether loading with vision/audio set to None skips those tensors from the file, and how much memory that saves, is UNVERIFIED. The download is the single whole file.

## 5. sentence-transformers and transformers

| Requirement | Source | Mark |
|---|---|---|
| sentence-transformers `>=6.1.0` | `config_sentence_transformers.json` `requirements` block; reason: older versions mishandle multimodal dict inputs | VERIFIED |
| Card install line | `pip install -U sentence-transformers transformers` (no version pin) | VERIFIED |
| transformers minimum | not stated on card or HF docs page | VERIFIED (absence) |
| transformers that first ships `embedding_gemma2` | GitHub tree: dir absent at tag `v5.18.0` (404; tag exists), present at `v5.19.0` (200). `gemma4` present at both. Inferred minimum **5.19.0** | VERIFIED tree, inferred minimum |
| transformers 5.19.0 PyPI upload | 2026-10-06 | VERIFIED |
| sentence-transformers 6.1.0 PyPI upload | 2026-09-18 (GitHub release page: "released this 18 Sep") | VERIFIED |
| Dev venv: sentence-transformers 6.1.0 | meets `>=6.1.0` | VERIFIED (orchestrator ran `import sentence_transformers` in the venv) |
| Dev venv: transformers 5.20.1 | meets inferred `>=5.19.0` (5.20.1 PyPI upload 2026-10-16) | VERIFIED (orchestrator ran the import; the arch loads) |

**Repo pin:** `src/backend/requirements.txt:84` reads `sentence-transformers>=2.2.0` (VERIFIED by grep). That floor does not enforce EG2's `>=6.1.0`. A resolver may install 2.x or 5.x. The dev venv passes, but the repo as pinned does not guarantee support.

Usage (VERIFIED, card Quick start):

```python
from sentence_transformers import SentenceTransformer
model = SentenceTransformer("google/embeddinggemma-2")
query_emb = model.encode(query, prompt_name="SearchQuery")
doc_emb = model.encode(document, prompt_name="Document")
print(model.similarity(query_emb, doc_emb))
```

The transformers docs page (served under the v5.25.0 docs path) shows `encode_query`/`encode_document` usage and says sentence-transformers `>=6.1.0` handles prompts and pooling (VERIFIED).

Module chain (VERIFIED, `modules.json`): Transformer, then Pooling (`mean`, `include_prompt: true`, `embedding_dimension: 768`), then Normalize.

## 6. Prompts

Verified from `config_sentence_transformers.json`:

| Prompt name | Exact string |
|---|---|
| `query` | `task: search result \| query: ` |
| `document` | `title: none \| text: ` |
| `SearchQuery` | `task: search result \| query: ` |
| `Document` | `title: none \| text: ` |
| `QuestionAnswering` | `task: question answering \| query: ` |
| `FactChecking` | `task: fact checking \| query: ` |
| `CodeRetrieval` | `task: code retrieval \| query: ` |
| `Classification` | `task: classification \| query: ` |
| `Clustering` | `task: clustering \| query: ` |
| `SentenceSimilarity` | `task: sentence similarity \| query: ` |

- Other keys exist (`BitextMining`, `Reranking`, `Retrieval`, `Retrieval-query`, `Retrieval-document`, `STS`, `PairClassification`, `MultilabelClassification`, `InstructionRetrieval`, `Summarization`). Note `Summarization` maps to `task: sentence similarity | query: `, and `InstructionRetrieval` maps to code retrieval. VERIFIED.
- Titled documents: `title: {title} | text: {content}`. `prompt_name="Document"` gives `title: none`. Titled documents must be prefixed by hand (VERIFIED, card).
- Prefixes are for text only. Pass images, video and audio without a prefix (VERIFIED, card).

Predecessor (`google/embeddinggemma-300m`): query `task: search result | query: `, document `title: none | text: `. Verified from the HF blog's printout of `model.prompts` and the ai.google.dev card. Its `config_sentence_transformers.json` itself was not read (401), so the full key list is UNVERIFIED.

## 7. Matryoshka (MRL) dimensions

- Supported: **768 (native), 512, 256, 128**. The card says "The supported dimensions are 768, 512, 256, and 128." (VERIFIED.)
- **384 is not supported.** (VERIFIED, card.)
- Must re-normalize after truncating. Use `truncate_dim=` and `normalize_embeddings=True` in `encode` (VERIFIED, card).
- Queries and documents must share a dimension (VERIFIED, card).

EG2 scores by dimension (VERIFIED, card table, full-precision checkpoint):

| Dim | MTEB multilingual v2 | MTEB eng v2 | MTEB code v1 | MIEB lite | MMEB v2 overall | MSEB retrieval | MAEB |
|---|---|---|---|---|---|---|---|
| 768 | 61.36 | 68.46 | 78.68 | 65.67 | 59.01 | 69.54 | 49.87 |
| 512 | 61.17 | 68.41 | 77.24 | 65.34 | 58.38 | 69.18 | 49.76 |
| 256 | 60.41 | 67.78 | 76.18 | 64.16 | 56.24 | 66.76 | 49.13 |
| 128 | 57.89 | 65.68 | 71.41 | 59.97 | 45.65 | 56.71 | 47.28 |

The card says minimal loss down to 256. It says 128 "is best suited to text-only workloads" and "degrades multimodal quality substantially".

Predecessor (`google/embeddinggemma-300m`): MRL 768, 512, 256, 128 (VERIFIED, ai.google.dev card and HF blog). Not 384.

## 8. Max sequence length

- Card: 8,192-token context window, shared across modalities (VERIFIED).
- `sentence_bert_config.json` has **no `max_seq_length`** key. It holds only `modality_config` (VERIFIED).
- `tokenizer_config.json` `model_max_length` is 1e30 (sentinel) (VERIFIED).
- Top-level `config.json` has no `max_position_embeddings`. It sits under `text_config` at 262144. `text_config.sliding_window` is 512 (VERIFIED).
- sentence-transformers 6.1.0 `transformer.py`: `max_seq_length` reads `tokenizer.model_max_length`. It caps that at config `max_position_embeddings` only when the top-level config has it (lines 866-883, 1138-1152). Per that code, ST's default cap would be the sentinel, not 8,192. Not run: UNVERIFIED. Recommend setting `model.max_seq_length = 8192` explicitly after checking behaviour.
- Card vs config: card says "Sliding Window 1024 tokens"; `config.json` says 512 (VERIFIED, both). Unresolved.
- Predecessor: "Maximum input context length of 2K" (ai.google.dev card) and "2k-token context window" (HF blog). Exact 2,048 not stated on the cards read. ST value UNVERIFIED (its `sentence_bert_config.json` is gated).

## 9. Precision and other caveats

- **Do not use float16.** Activation range exceeds float16. The model returns NaN or silently degraded embeddings without an error. Use bfloat16 or float32 (VERIFIED, card). Card code:

```python
dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
model = SentenceTransformer("google/embeddinggemma-2", model_kwargs={"torch_dtype": dtype})
```

- Predecessor says the same: "NOTE: EmbeddingGemma activations do not support float16. Please use float32 or bfloat16 as appropriate for your hardware." (VERIFIED, HF rendered README at `https://huggingface.co/google/embeddinggemma-300m`; raw file 401.)
- Re-normalize after truncation (VERIFIED).
- Titled documents need manual prefixes (VERIFIED).
- Pre-training data cutoff January 2025 (VERIFIED, card).
- Pooling is mean. The transformers docs say pooling is mask-aware mean with L2 normalization in float32 (VERIFIED).
- Multimodal inputs use `<|image|>`, `<|video|>`, `<|audio|>` placeholders. Out of scope for text-only use (VERIFIED, card).
- Card notes that encoder-disable config "differs among model libraries" (VERIFIED). Behaviour in ST 6.1.0 UNVERIFIED.
- Kaggle page: fetched, no model content in static HTML (JS shell). UNVERIFIED.

## 10. Published scores

EG2 vs EG1 (EG1 numbers from the ai.google.dev EG1 card, "Full Precision Checkpoint"):

| Benchmark (mean task) | EG2 768d | EG1 768d | Diff | EG2 128d | EG1 128d |
|---|---|---|---|---|---|
| MTEB multilingual v2 | 61.36 | 61.15 | +0.21 | 57.89 | 58.23 |
| MTEB eng v2 | 68.46 | 69.67 | **-1.21** | 65.68 | 66.66 |
| MTEB code v1 | 78.68 | 68.76 | +9.92 | 71.41 | 62.96 |

- EG1 512/256 for reference: multilingual 60.71 / 59.68; eng 69.18 / 68.37; code 68.48 / 66.74 (VERIFIED).
- EG2 eng v2 is lower than EG1 eng v2 by 1.21. EG2 card does not mention this. Both cards use the same benchmark names. Protocol parity is UNVERIFIED.
- Multimodal numbers (MIEB, MMEB v2, MSEB, MAEB) are on the EG2 card only. EG1 has none.
- No retrieval-only text score (for example BEIR) on either card. MSEB (Retrieval) is audio retrieval.

## Brief claims check

| Claim | Result | Mark |
|---|---|---|
| Released 2026-10-06 | Google blog dateline "Oct 06, 2026" | VERIFIED |
| Apache 2.0 | Confirmed; card links Apache text | VERIFIED |
| ~740M params | Card says 740M; API 744,371,512 | VERIFIED (small gap) |
| Text-only ~270M variant | Same checkpoint, load option, not separate repo | VERIFIED, **corrected** |
| 768-dim | Yes | VERIFIED |
| MRL 512/256/128 | Yes, plus 768 | VERIFIED |
| 8K context | 8,192 tokens | VERIFIED |
| Predecessor `google/embeddinggemma-300m` | Exists; gated manual; Gemma Terms; 300M (card), 308M (overview/blog), 302.9M (API F32 total) | VERIFIED |

## Predecessor: google/embeddinggemma-300m

| Item | Value | Mark |
|---|---|---|
| Repo | `google/embeddinggemma-300m` | VERIFIED |
| sha | `57c266a740f537b4dc058e1b0cda161fd15afa75` (lastModified 2025-09-25) | VERIFIED |
| Gated | `manual` (API); raw 401; HTML requires accepting usage license | VERIFIED |
| Licence | `gemma` (API tags and cardData); ai.google.dev "Terms of Use : Terms" | VERIFIED |
| Params | 300M (card), 308M (overview, blog), F32 total 302,863,104 (API) | VERIFIED |
| Weights | `model.safetensors` 1,211,486,072 B; `2_Dense` and `3_Dense` 9,437,272 B each (sum 1,230,360,616 B) | VERIFIED |
| Prefixes | query `task: search result \| query: `; document `title: none \| text: ` | VERIFIED (HF blog printout) |
| MRL | 768, 512, 256, 128 | VERIFIED |
| Context | 2K | VERIFIED (card, blog) |
| fp16 | not supported; use float32 or bfloat16 | VERIFIED (rendered HF README) |
| ST requirement | `sentence-transformers>=5.0.0` (HF blog, Sep 2025; blog also pins transformers 4.56.0 preview) | VERIFIED (blog); card now unpinned |
| Usage | `encode_query`, `encode_document`, `similarity` | VERIFIED (rendered HF README) |
| Prompt JSON and sentence_bert_config | 401 | UNVERIFIED |

The predecessor is a usable fallback only with a Hugging Face token and accepted licence. The fallback is not needed if EG2 is used, since EG2 is reachable with no token.

## Discrepancies

1. Card "Sliding Window 1024" vs `config.json` `sliding_window` 512.
2. Card 740M vs API 744,371,512 params.
3. EG1 params: 300M (card) vs 308M (overview, blog) vs 302.9M (API).
4. EG2 English MTEB v2 is below EG1 (68.46 vs 69.67).
5. Licence: HF YAML and card say Apache 2.0; the card links a Gemma 4 licence URL that resolves to the Apache text page. Consistent; noted only because the URL name is misleading.
6. Repo pin `sentence-transformers>=2.2.0` vs model floor `>=6.1.0`.
7. Web search summary said EG2 is "740M total, 270M text, Apache 2.0, 8K". Matches primary sources. It also named a non-Google repo `0x3/embeddinggemma-2`, which was ignored.

## Search log

- WebSearch, query "EmbeddingGemma 2 Google text embedding model Hugging Face" (standard mode). Returned ai.google.dev localized model_card_2 pages, `huggingface.co/0x3/embeddinggemma-2` (non-Google, ignored), and the EG1 HF blog. Used as leads only.
- HF API search `https://huggingface.co/api/models?search=embeddinggemma&limit=100`: up to 100 results (limit=100), including `google/embeddinggemma-2`, `google/embeddinggemma-300m`, several third-party conversions (`litert-community/embeddinggemma-2-740m-litert-lm`, `onnx-community/embeddinggemma-2-ONNX`, `unsloth/embeddinggemma-2-GGUF`, `ggml-org/embeddinggemma-2-GGUF`). None is primary; not used.
- HF API `?author=google&search=embedding&limit=100`: four results. Only `google/embeddinggemma-2`, `google/embeddinggemma-300m` and two `-qat` variants. No text-only google repo.
- HF API probes (anonymous): `google/embeddinggemma2`, `google/embeddinggemma-2-300m`, `google/embeddinggemma-2-740m`, `google/embeddinggemma-2-270m` all returned 401 (not found).

## Runtime checks (measured 2026-12-05, dev box)

Weights fetched once to a directory outside the repo, pinned to the sha above (no token needed):

```bash
HF_HUB_DISABLE_TELEMETRY=1 python -c "from huggingface_hub import snapshot_download; snapshot_download('google/embeddinggemma-2', revision='f9972ac22e696a105c482202646979e33e4b5a1e', local_dir='$HOME/models/embeddinggemma2')"
```

| Check | Result | Mark |
|---|---|---|
| transformers 5.20.1 knows `embedding_gemma2` | `AutoConfig` loads it | VERIFIED |
| Text-only load, `config_kwargs={"vision_config": None, "audio_config": None}`, `local_files_only=True`, `HF_HUB_OFFLINE=1` | loads; **271M** parameters in memory (the whole 1.49 GB file is still on disk) | VERIFIED |
| Text-only load without torchvision | **fails**: `ImportError: EmbeddingGemma2VideoProcessor requires the Torchvision library` | VERIFIED |
| Default `max_seq_length` in sentence-transformers 6.1.0 | the tokenizer sentinel (about 1e30), so callers must set it (8192 per the card) | VERIFIED |
| `encode_query` / `encode_document` prompts | `task: search result \| query: ` / `title: none \| text: ` | VERIFIED |
| `truncate_dim=256` | returns 256-dim vectors | VERIFIED |
| CPU and CUDA give the same cosines on a smoke pair | 0.7269 / 0.6239 on both | VERIFIED |

Consequences for any product use (E-C):
- The product venv (`~/venvs/asclexis-311`, the requirements set) has CPU torch and no torchvision. EmbeddingGemma 2 would add torchvision as a dependency even for text, and needs `sentence-transformers>=6.1.0` (the repo floor is `>=2.2.0`).
- The download is 1.49 GB against MiniLM's 88 MB bundle, because the text, vision and audio weights ship in one file.
- An irrelevant pair already scored 0.62 in the smoke test; the MiniLM-era 0.7 figure does not transfer (see the benchmark's score distributions). The 0.7 in tests is unchanged.

## Sources

All fetched 2026-12-06 UTC.

1. https://huggingface.co/api/models/google/embeddinggemma-2 (07:08Z)
2. https://huggingface.co/api/models/google/embeddinggemma-2?blobs=true (07:09Z)
3. https://huggingface.co/api/models/google/embeddinggemma-2/revision/main (07:09Z)
4. https://huggingface.co/api/models/google/embeddinggemma-300m (07:08Z)
5. https://huggingface.co/api/models/google/embeddinggemma-300m?blobs=true (07:09Z)
6. https://huggingface.co/api/models/google/embeddinggemma-300m/revision/main (07:09Z)
7. https://huggingface.co/api/models?search=embeddinggemma&limit=100 (07:08Z)
8. https://huggingface.co/api/models?author=google&search=embedding&limit=100 (07:09Z)
9. https://huggingface.co/google/embeddinggemma-2/raw/main/README.md and config_sentence_transformers.json, sentence_bert_config.json, modules.json, 1_Pooling/config.json, 2_Normalize/config.json, config.json, tokenizer_config.json, preprocessor_config.json (07:09Z)
10. https://huggingface.co/google/embeddinggemma-300m/raw/main/{README.md,config_sentence_transformers.json,...} (401, 07:09Z)
11. https://huggingface.co/google/embeddinggemma-2 (HTML, 07:09Z)
12. https://huggingface.co/google/embeddinggemma-300m (HTML, rendered README, 07:09Z)
13. https://ai.google.dev/gemma/docs/embeddinggemma/model_card_2 (07:09Z)
14. https://ai.google.dev/gemma/docs/embeddinggemma (overview, 07:09Z)
15. https://ai.google.dev/gemma/docs/embeddinggemma/model_card (07:09Z)
16. https://ai.google.dev/gemma/docs/gemma_4_license (Apache License 2.0 page, 07:09Z)
17. https://ai.google.dev/gemma/terms (Gemma Terms of Use, 07:09Z)
18. https://huggingface.co/blog/embeddinggemma (EG1 HF blog, 07:09Z)
19. https://blog.google/innovation-and-ai/technology/developers-tools/embeddinggemma-2 (launch blog, 07:09Z)
20. https://arxiv.org/abs/2610.37364 (07:09Z)
21. https://arxiv.org/abs/2509.20354 (07:09Z)
22. https://ai.google.dev/gemma/docs/embeddinggemma/fine-tuning-embeddinggemma-with-sentence-transformers (07:09Z; no version info found)
23. https://www.kaggle.com/models/google/embeddinggemma-2 and https://www.kaggle.com/models/google/embeddinggemma (static shell, 07:10Z)
24. https://github.com/huggingface/sentence-transformers/releases/tag/v6.1.0 (WebFetch, 07:10Z)
25. https://huggingface.co/docs/transformers/model_doc/embedding_gemma2 (WebFetch, 07:10Z; served from v5.25.0 docs path)
26. https://pypi.org/pypi/sentence-transformers/json and https://pypi.org/pypi/transformers/json (07:10Z)
27. https://api.github.com/repos/huggingface/transformers/contents/src/transformers/models/embedding_gemma2?ref=v5.18.0 (404), ?ref=v5.19.0 (200), ?ref=v5.20.0 (200); https://api.github.com/repos/huggingface/transformers/git/ref/tags/v5.18.0 (200); models/gemma4 at v5.18.0 and v5.19.0 (200) (07:11Z to 07:13Z)
28. https://raw.githubusercontent.com/huggingface/sentence-transformers/v6.1.0/sentence_transformers/base/modules/transformer.py (07:11Z)
29. Repo: `src/backend/requirements.txt` line 84 (grep).
