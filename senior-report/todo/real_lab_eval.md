# Real-lab evaluation run (owner action)

Script: `senior-report/todo/real_lab_eval.py`. It scores the app against ground truth you write by hand from your own lab reports. It runs on your machine only and makes no network calls. Your reports, the data copy, the labels and the answers file never leave it.

**Output is aggregates only**: counts, rates and 95% intervals. No analyte names, values, dates, file names or ids are printed or written to the summary. (`--details FILE` is the one exception: it writes mismatches, with values, to a file you name, never to the screen.)

## What it measures

1. **Extraction**, two arms side by side, each with 95% Wilson intervals: the app (observations stored in the vault, an export file, or the repo's parser re-run on your files) and a **non-LLM baseline** (document text + regexes, implemented in the script).
2. **RAG**: retrieval recall@1/3/5 and citation-faithfulness rate on a question set you write.
3. **Judge agreement**: raw agreement and Cohen's kappa, each with an interval, between your labels and the judge's verdicts on the answers from step 2.

Each section runs only when its inputs are given.

### Facts about the repo these choices rest on

- **Extraction is already fully deterministic.** Labs go through `modules/extract.py::ExtractModule` (`extract_from_pdf`: pdfplumber tables and text lines, then regexes; pages with no text layer are read by RapidOCR, Tesseract as fallback; `extract_from_scanned_pdf` for image-only PDFs). No LLM is involved. The only LLM extraction is the opt-in visit-note assist (`llm_assist`, default off), which is not scored here. So there is no separate "rule-based path" to use as a baseline: the script's baseline is *document text + regex value/unit match*, written independently of the repo parser (see below). `--reparse` gives you the repo parser's own output without a vault.
- **Laya is not wired in this repo.** There is no Laya or advice-judge code on this branch (the B-3 advice judge is a parked branch and decides ALLOW/BLOCK on advice, not "supported"; Laya was only measured in scratch venvs, `docs/research/2026-11-06-judge-laya-ft/`). The judge that is wired is the dual-agent verifier inside `RAGModule.validate_response` (`VerifierAgent` with the NLI veto off unless `use_llm_entailment` is set). The script uses that, built the way `api/assistant.py::get_rag_module` builds it. To compare another judge (for example your own Laya fine-tune), give its verdicts with `--judge-labels` (`answer_id,judge_label`).
- RAG entry points used: `RAGModule.retrieve_context` (retrieval, document chunks only) and `RAGModule.query` (the full answer path the chat falls back to), same as `api/assistant.py`.

## Labelling protocol

**Extraction ground truth**

- Label **whole documents**, never a cherry-picked subset: precision only means something if every result on a labelled report has a row. Recommended **20 to 40 reports** (a few hundred rows). Mix layouts and labs, include a couple of scans and at least one multi-page report. Intervals narrow with rows, but rows from one report are correlated, so more *reports* matter more than more rows.
- **Label before you look at what the app extracted for those reports.** Work from the original PDF, not from the app's display and not from its verified flag.
- One row per result printed on the report. Repeats of an analyte in one document need one row each. Fill `ref_low`/`ref_high` and `date` whenever the report prints them; leave them blank only when it does not. The app having a field you did not label counts against precision on that field, so be complete.
- Conventions: numbers with `.` and no thousands separator (a comma is rejected, never guessed). One-sided ranges: `<100` is `ref_high=100`, `>40` is `ref_low=40`. `date` is the collection date printed on the report, `YYYY-MM-DD`. Non-numeric results ("Negative") go in `value` as text. `unit` as printed, blank if none.
- Stored observations can contain your own corrections (verification edits). For an honest read of automatic extraction, use reports you have not corrected, or use `--reparse`.
- If you can, have someone re-read a sample of rows.

**RAG questions** (`questions.csv`): 20 to 40 questions you would really ask about your reports ("What was my LDL on the March report?"). Each needs the report that answers it and the analyte. Include a few the reports cannot answer. Gold documents must be **verified** in the app, because retrieval and answers only use verified documents (decision D4); the run reports how many gold documents are not.

**Judge labels** (`labels.csv`): run pass 1 (below), then read each answer in the answers file against your report. `supported` = every statement in the answer is stated by the report. `unsupported` = anything is wrong, invented or not in the report. Do this **before** looking at any judge verdict (the verdicts are in a hidden sidecar file next to the answers file; do not open it). You need both labels present, or kappa is undefined; aim for 30 or more answers.

### CSV templates

`truth.csv` (`document` is required except in `--export` mode, `date` is required in `--export` mode):

```csv
document,analyte,value,unit,ref_low,ref_high,date
quest_2026-01-05.pdf,Glucose,94,mg/dL,70,99,2026-01-05
quest_2026-01-05.pdf,LDL Cholesterol,162,mg/dL,,100,2026-01-05
quest_2026-01-05.pdf,Glucose Urine,Negative,,,,2026-01-05
```

`document` is the original filename (what the app stores in `Document.source`), also the file name inside `--docs-dir`. In `--vault` mode a document id or its first 8 characters also works for the app arm, but the baseline needs the filename.

`questions.csv`:

```csv
id,question,gold_document,gold_analyte
q1,What was my LDL cholesterol on the January report?,quest_2026-01-05.pdf,LDL Cholesterol
```

`labels.csv` (`answer_id` = the `id` of the question):

```csv
answer_id,owner_label
q1,supported
q2,unsupported
```

## Run

Backend virtualenv active, Python 3.11+. For RAG and answers, the app's LLM and the embedding model bundle must be set up exactly as for the app (`python scripts/download_models.py embedding`; the model per your `.env`). Work on a COPY of the app data dir.

```bash
# 0. Checks that need no data
python senior-report/todo/real_lab_eval.py --selftest      # 13 PASS lines, exit 0
python senior-report/todo/real_lab_eval.py --dry-run       # whole pipeline on synthetic fixtures, stub LLM

# 1. Extraction: stored observations + baseline (put the original files in one folder)
cp -r <app data dir> /somewhere/outside/the/repo/data-copy
python senior-report/todo/real_lab_eval.py --truth truth.csv --vault \
    --source /somewhere/outside/the/repo/data-copy --profile <profile-id> --docs-dir /path/to/pdfs
#   vault password: environment variable ASCLEXIS_VAULT_PASSWORD if set, else prompted
#   no vault: --reparse --docs-dir /path/to/pdfs   (repo parser on the files)  or  --export health_data.json
#   drop --docs-dir to skip the baseline arm

# 2. RAG, pass 1 (can share the run in step 1: add --questions q.csv). Writes the answers file.
python senior-report/todo/real_lab_eval.py --vault --source ... --profile ... --questions questions.csv \
    --answers real_lab_eval_answers.csv

# 3. Label real_lab_eval_answers.csv into labels.csv, then pass 2 (no vault needed)
python senior-report/todo/real_lab_eval.py --labels labels.csv --answers real_lab_eval_answers.csv
#   another judge: add --judge-labels judge.csv   (answer_id,judge_label)
```

`--out` sets the summary file (default `real_lab_eval_summary.md`). `--backend-dir` overrides the default `src/backend`.

Vault mode follows `src/backend/scripts/fk_orphan_audit.py`: it refuses the live data dir, copies the data dir to a temp dir, overrides the DB path, opens the profile through `PerProfileDatabaseManager.open_profile_database`, and reads through `connection.get_session()` (the session `ProfileDbSession` yields); the master `get_db()` is never used. Opening a vault runs profile migrations, hence only the copy. The temp copy is deleted on exit.

## What each number means

All rates are shown as `rate [95% Wilson low, high] (k/n)`. Wilson intervals treat rows (or answers) as independent. Rows from one report are not, so the intervals are somewhat too narrow; treat them as a floor on the uncertainty.

| Number | Definition |
|---|---|
| Analyte identified: precision / recall | A truth row matches an app row with the same document and canonical analyte (names pass through `NormalizeModule.normalize_analyte` on both sides; repeats are paired, exact-value pairs first). Precision = matched / app rows in labelled documents. Recall = matched / truth rows. Documents you did not label are excluded, not counted as false positives. |
| Value / Unit / Range / Date correct: precision / recall | The row is matched **and** the field equals your label. Precision = correct / app rows that have the field. Recall = correct / truth rows that have the field. A wrong or missing row therefore lowers every field. Value: equal up to float noise, no tolerance for OCR slips (text results compare case-insensitively). Unit: equal after the app's `normalize_unit`. Range: both bounds equal. Date: same `YYYY-MM-DD`. Date is not scored in `--export` mode (rows are keyed on date). |
| All labelled fields correct | Matched, and every field you labelled for that row is right. The strictest overall figure. |
| Unit accuracy | Among matched rows with a labelled unit, share whose unit string agrees. |
| Unit-normalization agreement | Both units converted to the analyte's canonical unit by `modules/normalize.py::convert_to_canonical`; agree if canonical units match and values are within 1% (`--canon-rel-tol`). Only where the app's table can convert your unit, so it is accuracy on tabled analytes. |
| Baseline arm | Per document: text layer via pdfplumber (OCR only for pages with under 20 characters, using the repo's OCR if available), then per line: analyte = longest name or synonym from the app's synonym table, value = first number after it, unit = first unit-shaped token (`%`, anything with a `/`, `fL`, `pg`, `U`, `IU`), range = first `a-b`, `<b` or `>a` after that, date = first ISO or `MM/DD/YYYY` date (preferring lines saying collected, drawn or specimen) applied to every row of the document. It cannot read analytes outside the synonym table, text results, written-out months, or per-page dates; that is the point of a naive baseline. PDFs only. |
| Retrieval recall@k | Share of questions whose gold document is among the top-k chunks from `retrieve_context` (document chunks only, no observation summaries, no knowledge base). Chunk-level ranks, document-level hit. |
| Citation faithfulness | Among answers from `RAGModule.query` containing at least one `[cite:N]`: share where **every** marker N points to a chunk the same call retrieved (`N` in range) **and** that chunk's text contains the gold analyte (name or synonym, whole word). Answers with no `[cite:N]` are not in the denominator; their count is printed. "App would have withheld" counts `is_valid` false answers (the chat abstains on those). |
| Judge agreement | Share of answers where the judge and you give the same label, Wilson interval. |
| Cohen's kappa | Agreement beyond chance, from both label distributions. The interval is a seeded percentile bootstrap over answers (2000 resamples); it is not printed if too many resamples have undefined kappa. With n under 30 it is wide: read it, not the point estimate. The line "judge supported, owner unsupported" is the safety-relevant cell. |
| Judge verdict (repo) | `supported` = the answer was not an abstention, had at least one verifiable claim, and none failed `VerifierAgent` (`verification.verified_claims > 0` and `failed_claims == 0`). It is a rule-based lexical/entailment check against the cited chunks, not an LLM, and not Laya. |

## Limits to keep in mind

- RAG here uses document chunks and your verified observations only. The app also adds knowledge-base reference chunks (it passes a master DB session); the script does not, so answers cannot cite them and faithfulness is measured on your own data.
- Answers are generated by the local LLM and change between runs, which is why pass 1 saves them and pass 2 reads the saved file. Judge verdicts are computed at generation time, on the saved answers.
- Retrieval recall is only defined for verified documents; unverified gold documents are counted and reported, and score as misses.
- The faithfulness check is lexical (does the cited chunk name the analyte), not semantic. It does not check the value in the answer.

## Status of this version

Tested here on synthetic data only: `--selftest` (13 checks), `--dry-run` (extraction, both arms; RAG with a stub LLM and test-only hash embeddings; judge agreement with synthetic labels), `--reparse`, `--export`, `--judge-labels`, and the error paths. **Not run here**: `--vault` against a real SQLCipher vault, the real LLM and the bundled embedding model, OCR of scanned files (no OCR engine installed). The vault read path (`_docs`, `_obs`) is exercised in the dry run against an in-memory profile DB. Run `--dry-run` first on your machine, then one small `--vault` run. Dry-run numbers say nothing about the app.

Changes from the earlier version of this script: the per-analyte table, document names in the output and the mismatch listing in the summary are gone (aggregates only; `--details FILE` keeps the listing local); `date`, `ref_low`, `ref_high` are new truth columns.

## Reporting

Report figures only with the run date, the app commit, the number of documents and rows labelled, and the command used. They go into the report, not inline.

## Privacy

- The summary has no names or values, but it is still derived from your real labs: keep it, the CSVs, the answers file, its `.judge.json` sidecar and the data copy out of the repo and out of any cloud session. Delete the data copy when done.
- The answers file contains your questions and the model's answers about your results. `--details` output contains values.
