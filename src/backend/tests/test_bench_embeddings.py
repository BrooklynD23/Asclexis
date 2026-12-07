"""HC-EMB-BENCH-001..016: offline embedding benchmark (scripts/bench_embeddings.py).

HC-EMB-BENCH-001  recall@k on a hand-computed example (multiple relevant, none in top-k)
HC-EMB-BENCH-002  MRR@10: first hit wins, a hit beyond rank 10 scores 0
HC-EMB-BENCH-003  nDCG@10: binary gains, log2 discount, ideal over min(|rel|, 10)
HC-EMB-BENCH-004  rank_ids breaks score ties by chunk id
HC-EMB-BENCH-005  summarize / score_distributions: percentiles and the 0.7 share
HC-EMB-BENCH-006  evaluate_quality: overall and per-style means
HC-EMB-BENCH-007  fixture shape: unique ids, query and style counts, pinned sha256
HC-EMB-BENCH-008  product chunker: 180-220 chunks, every doc chunked, some multi-chunk
HC-EMB-BENCH-009  every relevant chunk id exists; check_relevant fails loudly otherwise
HC-EMB-BENCH-010  fixture_sha256 is CRLF-insensitive
HC-EMB-BENCH-011  importing the script does not import torch or sentence_transformers
HC-EMB-BENCH-012  main refuses under pytest (exit 3)
HC-EMB-BENCH-013  a missing model directory fails (exit 2) before any model loads
HC-EMB-BENCH-014  models_missing_quality: a model without an ok fp32 run with scores on the quality device
HC-EMB-BENCH-015  render_markdown: renamed VRAM columns, an unavailable row keeps its reason and the column count
HC-EMB-BENCH-016  q59 (fatty liver ultrasound) also lists the clinic-note chunk that restates the finding

No test loads a real model or touches the network. The fixture is synthetic.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from argparse import Namespace
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from scripts import bench_embeddings as bench

BACKEND_DIR = Path(__file__).resolve().parents[1]
FIXTURE = bench.DEFAULT_FIXTURE
# A fixture edit must change this line in the same diff (benchmark results cite the hash).
FIXTURE_SHA256 = "4e8ed13b45fe55e009acd9f7446c2af131671ffe42256142943570308264689a"


@pytest.fixture(scope="module")
def fixture_doc() -> dict:
    return bench.load_fixture(FIXTURE)


@pytest.fixture(scope="module")
def chunks(fixture_doc) -> list[tuple[str, str]]:
    return bench.build_chunks(fixture_doc)


def test_hc_emb_bench_001_recall_at_k():
    ranked = ["a", "b", "c", "d", "e", "f"]
    relevant = {"c", "e", "z"}  # z is never retrieved
    assert bench.recall_at_k(ranked, relevant, 1) == 0.0
    assert bench.recall_at_k(ranked, relevant, 3) == pytest.approx(1 / 3)
    assert bench.recall_at_k(ranked, relevant, 5) == pytest.approx(2 / 3)
    assert bench.recall_at_k(ranked, {"a"}, 1) == 1.0
    assert bench.recall_at_k(["x"] * 3 + ranked, {"f"}, 5) == 0.0  # outside the top 5


def test_hc_emb_bench_002_mrr_at_10():
    ranked = [f"c{i}" for i in range(12)]
    assert bench.mrr_at_k(ranked, {"c0", "c5"}) == 1.0
    assert bench.mrr_at_k(ranked, {"c3", "c5"}) == pytest.approx(1 / 4)
    assert bench.mrr_at_k(ranked, {"c9"}) == pytest.approx(1 / 10)
    assert bench.mrr_at_k(ranked, {"c10"}) == 0.0  # rank 11 is beyond MRR@10
    assert bench.mrr_at_k(ranked, {"missing"}) == 0.0


def test_hc_emb_bench_003_ndcg_at_10():
    ranked = ["a", "b", "c", "d", "e"]
    assert bench.ndcg_at_k(ranked, {"a", "b"}) == pytest.approx(1.0)  # ideal order
    # relevant {c, e, z}: DCG = 1/log2(4) + 1/log2(6); ideal = 1 + 1/log2(3) + 1/log2(4)
    expected = (1 / math.log2(4) + 1 / math.log2(6)) / (1 + 1 / math.log2(3) + 1 / math.log2(4))
    assert bench.ndcg_at_k(ranked, {"c", "e", "z"}) == pytest.approx(expected)
    assert expected == pytest.approx(0.41618, abs=1e-4)
    ranked12 = [f"c{i}" for i in range(12)]
    assert bench.ndcg_at_k(ranked12, {"c10", "c11"}) == 0.0  # no hit in the top 10
    # one relevant chunk at rank 2: 1/log2(3) against an ideal of 1
    assert bench.ndcg_at_k(["x", "r"], {"r"}) == pytest.approx(1 / math.log2(3))


def test_hc_emb_bench_004_rank_ties_break_by_chunk_id():
    ids = ["d:0", "b:0", "a:0", "c:0"]
    assert bench.rank_ids([0.5, 0.9, 0.9, 0.1], ids) == ["a:0", "b:0", "d:0", "c:0"]
    # identical scores everywhere: pure id order, whatever the input order
    assert bench.rank_ids([0.3, 0.3, 0.3, 0.3], ids) == ["a:0", "b:0", "c:0", "d:0"]


def test_hc_emb_bench_005_summarize_and_score_distributions():
    summary = bench.summarize([0.7, 0.8, 0.9])
    assert (summary["n"], summary["min"], summary["max"]) == (3, 0.7, 0.9)
    assert summary["median"] == pytest.approx(0.8)
    assert summary["p25"] == pytest.approx(0.75) and summary["p75"] == pytest.approx(0.85)
    assert summary["p5"] == pytest.approx(0.71) and summary["p95"] == pytest.approx(0.89)
    assert summary["mean"] == pytest.approx(0.8)
    assert summary["frac_ge_0.7"] == 1.0  # the threshold itself counts

    scores = np.array([[0.9, 0.1, 0.5], [0.2, 0.8, 0.7]])
    queries = [{"relevant": ["a"]}, {"relevant": ["b", "c"]}]
    dist = bench.score_distributions(scores, ["a", "b", "c"], queries)
    assert dist["relevant"]["n"] == 3 and dist["irrelevant"]["n"] == 3
    assert dist["relevant"]["min"] == 0.7 and dist["irrelevant"]["max"] == 0.5
    assert dist["relevant"]["frac_ge_0.7"] == 1.0 and dist["irrelevant"]["frac_ge_0.7"] == 0.0


def test_hc_emb_bench_006_evaluate_quality_overall_and_by_style():
    ids = ["a:0", "b:0", "c:0"]
    scores = np.array([[0.9, 0.5, 0.1],    # exact: a ranked first
                       [0.9, 0.5, 0.1]])   # lay: relevant c ranked third
    queries = [{"style": "exact", "relevant": ["a:0"]}, {"style": "lay", "relevant": ["c:0"]}]
    q = bench.evaluate_quality(scores, ids, queries)
    assert q["by_style"]["exact"]["recall@1"] == 1.0 and q["by_style"]["lay"]["recall@1"] == 0.0
    assert q["by_style"]["lay"]["recall@5"] == 1.0 and q["by_style"]["lay"]["mrr@10"] == pytest.approx(1 / 3)
    assert q["overall"]["recall@1"] == 0.5 and q["overall"]["n"] == 2
    assert q["overall"]["mrr@10"] == pytest.approx((1 + 1 / 3) / 2)
    assert "paraphrase" not in q["by_style"]


def test_hc_emb_bench_007_fixture_shape(fixture_doc):
    docs, queries = fixture_doc["documents"], fixture_doc["queries"]
    assert fixture_doc["schema_version"] == 1
    assert len({d["doc_id"] for d in docs}) == len(docs)
    assert len({q["query_id"] for q in queries}) == len(queries)
    assert {d["kind"] for d in docs} == {"lab_panel", "imaging", "visit_note", "discharge", "med_list", "pathology"}
    assert 55 <= len(queries) <= 65
    styles = Counter(q["style"] for q in queries)
    assert set(styles) == {"exact", "paraphrase", "lay"}
    assert styles["lay"] >= 20 and styles["paraphrase"] >= 15
    assert all(1 <= len(q["relevant"]) <= 4 and len(set(q["relevant"])) == len(q["relevant"]) for q in queries)
    assert bench.fixture_sha256(FIXTURE) == FIXTURE_SHA256
    raw = FIXTURE.read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")


def test_hc_emb_bench_008_product_chunker_counts(fixture_doc, chunks):
    assert 180 <= len(chunks) <= 220
    ids = [c for c, _ in chunks]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    per_doc = Counter(c.split(":")[0] for c in ids)
    assert set(per_doc) == {d["doc_id"] for d in fixture_doc["documents"]}  # every document yields a chunk
    assert 10 <= sum(1 for n in per_doc.values() if n > 1) <= 15  # the multi-chunk path is exercised
    assert max(per_doc.values()) <= 3


def test_hc_emb_bench_009_relevant_ids_exist(fixture_doc, chunks):
    ids = [c for c, _ in chunks]
    bench.check_relevant(ids, fixture_doc["queries"])
    broken = [{"query_id": "q99", "relevant": [ids[0], "d999:0"]}]
    with pytest.raises(ValueError, match="q99.*d999:0"):
        bench.check_relevant(ids, broken)


def test_hc_emb_bench_010_sha256_ignores_crlf(tmp_path):
    lf, crlf = tmp_path / "lf.json", tmp_path / "crlf.json"
    lf.write_bytes(b'{\n  "a": 1\n}\n')
    crlf.write_bytes(b'{\r\n  "a": 1\r\n}\r\n')
    assert bench.fixture_sha256(lf) == bench.fixture_sha256(crlf)
    lf.write_bytes(b'{\n  "a": 2\n}\n')
    assert bench.fixture_sha256(lf) != bench.fixture_sha256(crlf)


def test_hc_emb_bench_011_import_does_not_load_torch():
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from scripts import bench_embeddings\n"
        "heavy = ('torch', 'sentence_transformers', 'transformers', 'psutil')\n"
        "print(json.dumps([m for m in heavy if m in sys.modules]))\n"
    ) % str(BACKEND_DIR)
    out = subprocess.run([sys.executable, "-c", "import json\n" + code], capture_output=True, text=True,
                         cwd=str(BACKEND_DIR), check=True)
    assert json.loads(out.stdout.strip().splitlines()[-1]) == []


def test_hc_emb_bench_012_main_refuses_under_pytest(capsys):
    assert bench.main([]) == 3  # PYTEST_CURRENT_TEST is set; no argument parsing, no model work
    assert bench.REFUSE_MSG in capsys.readouterr().err


def test_hc_emb_bench_013_missing_model_dir_fails_before_loading(tmp_path, capsys):
    args = Namespace(minilm_dir=tmp_path / "nope", gemma_dir=tmp_path, out_dir=tmp_path / "out", fixture=FIXTURE,
                     devices="cpu", repeats=1, batch_size=8, seed=1)
    assert bench._parent(args) == 2
    assert "--minilm-dir" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def _ok(model, device="cpu", dtype="float32", scores=True):
    run = {"model": model, "device": device, "dtype": dtype, "status": "ok"}
    return {**run, "scores": {"384": [[0.1]]}} if scores else run


def test_hc_emb_bench_014_models_missing_quality():
    both = [_ok("minilm"), _ok("embeddinggemma2")]
    assert bench.models_missing_quality(both, "cpu") == []
    assert bench.models_missing_quality([], "cuda") == ["minilm", "embeddinggemma2"]  # e.g. --devices cuda, no GPU
    unavailable = [{"model": "minilm", "device": "cuda", "dtype": "float32", "status": "unavailable"},
                   {"model": "embeddinggemma2", "device": "cuda", "dtype": "float32", "status": "unavailable"}]
    assert bench.models_missing_quality(unavailable, "cuda") == ["minilm", "embeddinggemma2"]
    assert bench.models_missing_quality(both[:1], "cpu") == ["embeddinggemma2"]
    assert bench.models_missing_quality(both + [_ok("embeddinggemma2", "cuda", "bfloat16", False)], "cuda") == \
        ["minilm", "embeddinggemma2"]  # a bf16 or other-device run is not a quality run
    assert bench.models_missing_quality([_ok("minilm"), _ok("embeddinggemma2", scores=False)], "cpu") == ["embeddinggemma2"]
    # unavailable rows on a non-quality device do not matter
    assert bench.models_missing_quality(both + unavailable, "cpu") == []


def test_hc_emb_bench_015_render_markdown_perf_columns():
    perf_ok = {"status": "ok", "model": "embeddinggemma2", "device": "cuda", "dtype": "float32", "cold_load_s": 2.0,
               "embed_ms_per_chunk": 3.0, "query_ms_p50": 4.0, "query_ms_p95": 5.0, "peak_rss_mb": 1500.0,
               "peak_torch_alloc_mb": 2000.0, "peak_torch_reserved_mb": 2500.0, "params": 3e8, "disk_mb": 600.0,
               "bytes_per_chunk": {"768": 3072}}
    perf_na = {"status": "unavailable", "reason": "bf16 unsupported", "model": "embeddinggemma2", "device": "cuda",
               "dtype": "bfloat16"}
    report = {"fixture": {"name": "v1.json", "sha256": "0" * 64, "chunks": 1, "queries": 1}, "quality_device": "cpu",
              "seed": 1, "models": {}, "performance": [perf_ok, perf_na],
              "environment": {"git_sha": None, "python": "3", "torch": None, "transformers": None,
                              "sentence_transformers": None, "cpu_count": 1, "torch_threads": 1, "device_names": {}}}
    md = bench.render_markdown(report)
    assert "peak torch alloc MB" in md and "peak torch reserved MB" in md and "peak VRAM" not in md
    rows = [ln for ln in md.splitlines() if ln.startswith("| embeddinggemma2 | cuda")]
    assert len(rows) == 2 and "unavailable (bf16 unsupported)" in rows[1]
    assert rows[0].count("|") == rows[1].count("|")  # same column count as the header
    assert " 2000 " in rows[0] and " 2500 " in rows[0]


def test_hc_emb_bench_016_q59_lists_the_clinic_note_chunk(fixture_doc, chunks):
    q59 = next(q for q in fixture_doc["queries"] if q["query_id"] == "q59")
    assert set(q59["relevant"]) == {"d083:1", "d088:0"}
    assert "showed fatty liver" in dict(chunks)["d083:1"]
