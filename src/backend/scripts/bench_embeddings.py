"""Offline retrieval benchmark: all-MiniLM-L6-v2 (the bundled model) vs EmbeddingGemma 2.

Measurement only: no product code changes, no threshold is proposed or changed.
Embeds the synthetic fixture tests/fixtures/retrieval_eval/v1.json (documents chunked
by the product chunker, default settings) with each model and scores retrieval of
every query's labelled chunks. Run from src/backend on the model machine, with no
pytest running, using a venv that has torch, torchvision and sentence-transformers:

    python scripts/bench_embeddings.py --minilm-dir models/embeddings/all-MiniLM-L6-v2 \\
        --gemma-dir ~/models/embeddinggemma2 --out-dir ~/asclexis-evals/embed-bench \\
        [--fixture PATH] [--devices cpu,cuda] [--repeats 3] [--batch-size 32] [--seed 1234]

Offline only: HF_HUB_OFFLINE / TRANSFORMERS_OFFLINE are forced and models load from the
local directories with local_files_only=True; a repo id is never used. Quality metrics
(recall@1/5/10, MRR@10, nDCG@10, score distributions) come from the CPU fp32 run; other
devices record the max abs score difference against it. Each (model, device) runs in a
fresh subprocess (this script with a hidden --_worker flag) so cold-load time and peak
RSS (Linux ru_maxrss) are clean. On CUDA the context is initialised before the load is
timed. Peak RSS and the two peak VRAM figures (torch max allocated and max reserved, weights
included; not nvidia-smi totals) are read at the end of the worker, so they cover the whole
run including the fp32 quality encodes. EmbeddingGemma 2 must not run in float16; on CUDA a
bfloat16 latency row is added when the GPU supports bf16 (else it is recorded "unavailable")
and quality always comes from float32. The run exits 1 when any model has no fp32 quality
run on the quality device. Writes <out-dir>/bench_embeddings.json and .md.
Refuses to run inside pytest (exit 3).
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # before any import that could write __pycache__

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import random
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

BACKEND = Path(__file__).resolve().parent.parent
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

SCHEMA_VERSION = 1
DEFAULT_FIXTURE = BACKEND / "tests" / "fixtures" / "retrieval_eval" / "v1.json"
REFUSE_MSG = "refusing to run a real-model benchmark inside pytest"
STYLES = ("exact", "paraphrase", "lay")
SCORE_THRESHOLD = 0.7  # information only: the fraction of pairs at or above it is reported
WORKER_PREFIX = "BENCH_JSON="
OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"}


@dataclass(frozen=True)
class ModelConfig:
    name: str
    dims: tuple[int, ...]  # first entry is the full dimension


MODELS = (ModelConfig("minilm", (384,)), ModelConfig("embeddinggemma2", (768, 256)))


# --------------------------------------------------------------------------- fixture

def fixture_sha256(path: Path) -> str:
    """sha256 of the file with CRLF normalised to LF (a Windows checkout must match)."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_fixture(path: Path) -> dict:
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get("schema_version") != 1 or not isinstance(doc.get("documents"), list) \
            or not isinstance(doc.get("queries"), list):
        raise ValueError(f"{path}: needs schema_version 1 and 'documents' and 'queries' lists")
    return doc


def _product_chunker():
    """modules.chunking.ChunkingModule with default settings, loaded from its file: importing
    the `modules` package pulls in sqlalchemy and the rest of the app, which the bench venv lacks."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("_bench_chunking", BACKEND / "modules" / "chunking.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # @dataclass resolves its module through sys.modules
    spec.loader.exec_module(module)
    return module.ChunkingModule()


def build_chunks(fixture: dict) -> list[tuple[str, str]]:
    """(chunk_id, text) for every chunk, sorted by id. The id is '<doc_id>:<chunk_index>'
    from the product chunker's chunk_index (its own chunk_id is a random uuid)."""
    chunker = _product_chunker()
    chunks = {}
    for doc in fixture["documents"]:
        for c in chunker.chunk_document(doc["doc_id"], doc["text"]):
            chunks[f"{doc['doc_id']}:{c['chunk_index']}"] = c["text"]
    return sorted(chunks.items())


def check_relevant(chunk_ids: list[str], queries: list[dict]) -> None:
    known = set(chunk_ids)
    missing = {q["query_id"]: [r for r in q["relevant"] if r not in known] for q in queries}
    missing = {k: v for k, v in missing.items() if v}
    if missing:
        raise ValueError(f"relevant chunk ids not produced by the chunker: {missing}")


# --------------------------------------------------------------------------- metrics

def rank_ids(scores, chunk_ids: list[str]) -> list[str]:
    """Chunk ids best first; ties broken by chunk id so the order is deterministic."""
    order = sorted(range(len(chunk_ids)), key=lambda i: (-float(scores[i]), chunk_ids[i]))
    return [chunk_ids[i] for i in order]


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant)


def mrr_at_k(ranked: list[str], relevant: set[str], k: int = 10) -> float:
    for i, cid in enumerate(ranked[:k], start=1):
        if cid in relevant:
            return 1.0 / i
    return 0.0


def ndcg_at_k(ranked: list[str], relevant: set[str], k: int = 10) -> float:
    """Binary gains, log2 discount, ideal DCG over min(|relevant|, k) hits."""
    dcg = sum(1.0 / math.log2(i + 1) for i, cid in enumerate(ranked[:k], start=1) if cid in relevant)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(relevant), k) + 1))
    return dcg / ideal


def evaluate_quality(scores: np.ndarray, chunk_ids: list[str], queries: list[dict]) -> dict:
    """scores[q, c] is the cosine of query q and chunk c; returns overall and per-style means."""
    rows = []
    for qi, q in enumerate(queries):
        ranked, rel = rank_ids(scores[qi], chunk_ids), set(q["relevant"])
        rows.append((q["style"], {
            "recall@1": recall_at_k(ranked, rel, 1), "recall@5": recall_at_k(ranked, rel, 5),
            "recall@10": recall_at_k(ranked, rel, 10), "mrr@10": mrr_at_k(ranked, rel),
            "ndcg@10": ndcg_at_k(ranked, rel)}))

    def mean(selected: list[dict]) -> dict:
        return {"n": len(selected), **{m: sum(r[m] for r in selected) / len(selected) for m in selected[0]}}

    return {"overall": mean([m for _, m in rows]),
            "by_style": {s: mean([m for st, m in rows if st == s]) for s in STYLES if any(st == s for st, _ in rows)}}


def summarize(values) -> dict:
    arr = np.asarray(values, dtype=float)
    p5, p25, p50, p75, p95 = np.percentile(arr, [5, 25, 50, 75, 95])
    return {"n": int(arr.size), "min": float(arr.min()), "p5": float(p5), "p25": float(p25), "median": float(p50),
            "p75": float(p75), "p95": float(p95), "max": float(arr.max()), "mean": float(arr.mean()),
            f"frac_ge_{SCORE_THRESHOLD}": float((arr >= SCORE_THRESHOLD).mean())}


def score_distributions(scores: np.ndarray, chunk_ids: list[str], queries: list[dict]) -> dict:
    """Summaries of the relevant and the irrelevant query x chunk cosine scores."""
    index = {c: i for i, c in enumerate(chunk_ids)}
    is_rel = np.zeros(scores.shape, dtype=bool)
    for qi, q in enumerate(queries):
        for cid in q["relevant"]:
            is_rel[qi, index[cid]] = True
    return {"relevant": summarize(scores[is_rel]), "irrelevant": summarize(scores[~is_rel])}


# --------------------------------------------------------------------------- worker (one model, one device)

def _load_model(cfg: ModelConfig, model_dir: Path, device: str, dtype: str):
    import torch
    from sentence_transformers import SentenceTransformer

    if cfg.name == "minilm":
        return SentenceTransformer(str(model_dir), device=device, local_files_only=True)
    model = SentenceTransformer(
        str(model_dir), device=device, local_files_only=True,
        config_kwargs={"vision_config": None, "audio_config": None},  # text-only use
        model_kwargs={"dtype": getattr(torch, dtype)})
    model.max_seq_length = 8192  # the model card's context; the config leaves it unbounded
    return model


def _encode(model, cfg: ModelConfig, texts: list[str], kind: str, dim: int, batch_size: int) -> np.ndarray:
    kw = {"batch_size": batch_size, "normalize_embeddings": True, "convert_to_numpy": True, "show_progress_bar": False}
    if cfg.name == "minilm":
        out = model.encode(texts, **kw)
    else:  # encode_query / encode_document apply the model card's prompts
        out = (model.encode_query if kind == "query" else model.encode_document)(texts, truncate_dim=dim, **kw)
    out = np.asarray(out, dtype=np.float32)
    return out / np.linalg.norm(out, axis=1, keepdims=True)  # truncated vectors must be re-normalised


def _dir_size_mb(path: Path) -> float:
    total = sum(f.stat().st_size for f in path.rglob("*")
                if f.is_file() and ".cache" not in f.relative_to(path).parts)
    return total / 1024 ** 2


def _worker(args: argparse.Namespace) -> int:
    os.environ.update(OFFLINE_ENV)  # before sentence_transformers / transformers are imported
    import resource

    import torch

    cfg = next(m for m in MODELS if m.name == args.model)
    cuda = args.device == "cuda"
    if cuda and not torch.cuda.is_available():
        print(WORKER_PREFIX + json.dumps({"status": "unavailable", "reason": "cuda unavailable"}))
        return 0
    if cuda and args.dtype == "bfloat16" and not torch.cuda.is_bf16_supported():
        print(WORKER_PREFIX + json.dumps({"status": "unavailable", "reason": "bf16 unsupported"}))
        return 0
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    fixture = load_fixture(args.fixture)
    chunks = build_chunks(fixture)
    queries = fixture["queries"]
    corpus, query_texts = [t for _, t in chunks], [q["text"] for q in queries]

    def sync() -> None:
        if cuda:
            torch.cuda.synchronize()

    if cuda:
        torch.zeros(1, device="cuda")  # CUDA context init is not part of the model load time
        torch.cuda.synchronize()
    start = time.perf_counter()
    model = _load_model(cfg, args.model_dir, args.device, args.dtype)
    sync()
    cold_load_s = time.perf_counter() - start

    full = cfg.dims[0]
    _encode(model, cfg, corpus, "document", full, args.batch_size)  # warm-up pass
    _encode(model, cfg, query_texts[:1], "query", full, 1)
    per_chunk_ms = []
    for _ in range(args.repeats):
        start = time.perf_counter()
        _encode(model, cfg, corpus, "document", full, args.batch_size)
        sync()
        per_chunk_ms.append((time.perf_counter() - start) * 1000.0 / len(corpus))
    query_ms = []
    for text in query_texts:
        start = time.perf_counter()
        _encode(model, cfg, [text], "query", full, 1)
        sync()
        query_ms.append((time.perf_counter() - start) * 1000.0)

    result = {
        "status": "ok", "model": cfg.name, "device": args.device, "dtype": args.dtype,
        "device_name": torch.cuda.get_device_name(0) if cuda else platform.processor() or platform.machine(),
        "torch_threads": torch.get_num_threads(), "cold_load_s": cold_load_s,
        "embed_ms_per_chunk": float(np.median(per_chunk_ms)),
        "query_ms_p50": float(np.percentile(query_ms, 50)), "query_ms_p95": float(np.percentile(query_ms, 95)),
        "max_seq_length": model.max_seq_length,
        "params": sum(p.numel() for p in model.parameters()), "disk_mb": _dir_size_mb(args.model_dir),
        "bytes_per_chunk": {str(d): d * 4 for d in cfg.dims},
        "prompts": {k: model.prompts.get(k) for k in ("query", "document")} if cfg.name != "minilm" else None,
    }
    if args.dtype == "float32":  # quality is computed from fp32 only
        result["scores"] = {}
        for dim in cfg.dims:
            docs = _encode(model, cfg, corpus, "document", dim, args.batch_size)
            qs = _encode(model, cfg, query_texts, "query", dim, args.batch_size)
            result["scores"][str(dim)] = (qs @ docs.T).tolist()
    sync()
    # peaks are read last so they cover the whole worker, quality encodes included
    result["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    result["peak_torch_alloc_mb"] = torch.cuda.max_memory_allocated() / 1024 ** 2 if cuda else None
    result["peak_torch_reserved_mb"] = torch.cuda.max_memory_reserved() / 1024 ** 2 if cuda else None
    print(WORKER_PREFIX + json.dumps(result))
    return 0


# --------------------------------------------------------------------------- parent

def _run_worker(args: argparse.Namespace, cfg: ModelConfig, model_dir: Path, device: str, dtype: str) -> dict:
    cmd = [sys.executable, str(Path(__file__).resolve()), "--_worker", "--model", cfg.name, "--model-dir",
           str(model_dir), "--device", device, "--dtype", dtype, "--fixture", str(args.fixture),
           "--repeats", str(args.repeats), "--batch-size", str(args.batch_size), "--seed", str(args.seed)]
    print(f"== {cfg.name} {device} {dtype}", flush=True)
    proc = subprocess.run(cmd, cwd=str(BACKEND), env=dict(os.environ, **OFFLINE_ENV),
                          capture_output=True, text=True, check=False)
    lines = [ln for ln in proc.stdout.splitlines() if ln.startswith(WORKER_PREFIX)]
    if proc.returncode != 0 or not lines:
        print(proc.stderr[-2000:], file=sys.stderr)
        return {"status": "error", "returncode": proc.returncode, "stderr_tail": proc.stderr[-500:]}
    return json.loads(lines[-1][len(WORKER_PREFIX):])


def _version(dist: str) -> str | None:
    try:
        return importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError:
        return None


def _git_sha() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(BACKEND), capture_output=True, text=True, check=False)
        return out.stdout.strip() or None
    except OSError:
        return None


def quality_device(devices: list[str]) -> str:
    return "cpu" if "cpu" in devices else devices[0]


def models_missing_quality(runs: list[dict], source: str) -> list[str]:
    """Models with no successful fp32 run carrying scores on the quality device (the report would lack them)."""
    have = {r["model"] for r in runs if r.get("device") == source and r.get("dtype") == "float32"
            and r.get("status") == "ok" and r.get("scores")}
    return [cfg.name for cfg in MODELS if cfg.name not in have]


def build_report(args: argparse.Namespace, chunk_ids: list[str], queries: list[dict], runs: list[dict]) -> dict:
    source = quality_device(args.devices)
    scores = {(r["model"], r["device"]): {int(d): np.asarray(m) for d, m in r["scores"].items()}
              for r in runs if r.get("status") == "ok" and "scores" in r}
    models = {}
    for cfg in MODELS:
        dims = {}
        base = scores.get((cfg.name, source))
        for dim in cfg.dims:
            if base is None:
                continue
            entry = {"bytes_per_chunk": dim * 4, "quality": evaluate_quality(base[dim], chunk_ids, queries),
                     "score_distribution": score_distributions(base[dim], chunk_ids, queries)}
            for (name, device), other in scores.items():
                if name == cfg.name and device != source:
                    entry.setdefault(f"max_abs_score_diff_{device}_vs_{source}", float(np.abs(other[dim] - base[dim]).max()))
            dims[str(dim)] = entry
        prompts = next((r["prompts"] for r in runs if r.get("model") == cfg.name and r.get("prompts")), None)
        models[cfg.name] = {"prompts": prompts, "dims": dims}
    performance = [{k: v for k, v in r.items() if k != "scores"} for r in runs]
    names = {r["device"]: r["device_name"] for r in runs if r.get("status") == "ok"}
    return {
        "schema_version": SCHEMA_VERSION, "seed": args.seed, "repeats": args.repeats, "batch_size": args.batch_size,
        "quality_device": source,
        "fixture": {"name": Path(args.fixture).name, "sha256": fixture_sha256(args.fixture),
                    "chunks": len(chunk_ids), "queries": len(queries)},
        "environment": {"python": platform.python_version(), "torch": _version("torch"),
                        "transformers": _version("transformers"), "sentence_transformers": _version("sentence-transformers"),
                        "numpy": _version("numpy"), "cpu_count": os.cpu_count(), "device_names": names,
                        "torch_threads": next((r["torch_threads"] for r in runs if r.get("device") == "cpu" and "torch_threads" in r), None),
                        "git_sha": _git_sha()},
        "models": models, "performance": performance,
    }


def _table(header: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]


def _f(x, nd: int = 3) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def render_markdown(report: dict) -> str:
    fx, env = report["fixture"], report["environment"]
    out = ["# Embedding benchmark: all-MiniLM-L6-v2 vs EmbeddingGemma 2", "",
           f"Fixture `{fx['name']}` sha256 `{fx['sha256'][:16]}`, {fx['chunks']} chunks, {fx['queries']} queries. "
           f"Quality from the {report['quality_device']} fp32 run. Seed {report['seed']}, git {env['git_sha']}.", ""]
    metrics = ("recall@1", "recall@5", "recall@10", "mrr@10", "ndcg@10")
    overall, styles, dists = [], [], []
    for name, model in report["models"].items():
        for dim, e in model["dims"].items():
            q = e["quality"]
            overall.append([name, dim] + [_f(q["overall"][m]) for m in metrics])
            styles += [[name, dim, s, q["by_style"][s]["n"]] + [_f(q["by_style"][s][m]) for m in metrics] for s in q["by_style"]]
            for group, d in e["score_distribution"].items():
                dists.append([name, dim, group, d["n"]] + [_f(d[k]) for k in ("min", "p5", "p25", "median", "p75", "p95", "max", "mean")]
                             + [_f(d[f"frac_ge_{SCORE_THRESHOLD}"])])
    out += ["## Quality, overall", ""] + _table(["model", "dim", "R@1", "R@5", "R@10", "MRR@10", "nDCG@10"], overall)
    out += ["", "## Quality by query style", ""] + _table(["model", "dim", "style", "n", "R@1", "R@5", "R@10", "MRR@10", "nDCG@10"], styles)
    out += ["", f"## Cosine score distributions (information only; share is at or above {SCORE_THRESHOLD})", ""]
    out += _table(["model", "dim", "pairs", "n", "min", "p5", "p25", "median", "p75", "p95", "max", "mean", f">={SCORE_THRESHOLD}"], dists)
    diffs = [f"{n} {d}: {k} = {v:.2e}" for n, m in report["models"].items() for d, e in m["dims"].items()
             for k, v in e.items() if k.startswith("max_abs_score_diff")]
    if diffs:
        out += ["", "Max abs score difference against the quality device: " + "; ".join(diffs) + "."]
    perf = []
    for r in report["performance"]:
        if r.get("status") != "ok":
            status = r.get("status", "?") + (f" ({r['reason']})" if r.get("reason") else "")
            perf.append([r.get("model", "?"), r.get("device", "?"), r.get("dtype", "?"), status] + [""] * 10)
            continue
        perf.append([r["model"], r["device"], r["dtype"], r["status"], _f(r["cold_load_s"], 2), _f(r["embed_ms_per_chunk"], 2),
                     _f(r["query_ms_p50"], 1), _f(r["query_ms_p95"], 1), _f(r["peak_rss_mb"], 0), _f(r["peak_torch_alloc_mb"], 0),
                     _f(r["peak_torch_reserved_mb"], 0),
                     f"{r['params'] / 1e6:.1f}", _f(r["disk_mb"], 0), " / ".join(f"{d}:{b}" for d, b in r["bytes_per_chunk"].items())])
    out += ["", "## Performance (one fresh process per row)", ""]
    out += _table(["model", "device", "dtype", "status", "cold load s", "embed ms/chunk", "query p50 ms", "query p95 ms",
                   "peak RSS MB", "peak torch alloc MB", "peak torch reserved MB", "params M", "disk MB", "bytes/chunk by dim"], perf)
    prompts = {n: m["prompts"] for n, m in report["models"].items() if m["prompts"]}
    if prompts:
        out += ["", "Prompts used: " + json.dumps(prompts)]
    out += ["", f"Environment: python {env['python']}, torch {env['torch']}, transformers {env['transformers']}, "
            f"sentence-transformers {env['sentence_transformers']}, cpu count {env['cpu_count']}, "
            f"torch threads {env['torch_threads']}, devices {json.dumps(env['device_names'])}."]
    return "\n".join(out) + "\n"


def _parent(args: argparse.Namespace) -> int:
    dirs = {"minilm": args.minilm_dir.expanduser().resolve(), "embeddinggemma2": args.gemma_dir.expanduser().resolve()}
    for label, d in zip(("--minilm-dir", "--gemma-dir"), dirs.values()):
        if not d.is_dir():
            print(f"{label}: model directory not found: {d} (local directories only, no downloads)", file=sys.stderr)
            return 2
    args.fixture = args.fixture.expanduser().resolve()
    args.devices = [d.strip() for d in args.devices.split(",") if d.strip()]
    if not args.devices or any(d not in ("cpu", "cuda") for d in args.devices):
        print("--devices must be a comma-separated subset of cpu,cuda", file=sys.stderr)
        return 2
    random.seed(args.seed)
    np.random.seed(args.seed)
    fixture = load_fixture(args.fixture)
    chunk_ids = [c for c, _ in build_chunks(fixture)]
    check_relevant(chunk_ids, fixture["queries"])
    runs = []
    for cfg in MODELS:
        for device in args.devices:
            dtypes = ["float32"] + (["bfloat16"] if cfg.name == "embeddinggemma2" and device == "cuda" else [])
            for dtype in dtypes:
                run = _run_worker(args, cfg, dirs[cfg.name], device, dtype)
                runs.append({"model": cfg.name, "device": device, "dtype": dtype, **run})
    report = build_report(args, chunk_ids, fixture["queries"], runs)
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "bench_embeddings.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    markdown = render_markdown(report)
    (out_dir / "bench_embeddings.md").write_text(markdown, encoding="utf-8")
    print(markdown)
    print(f"wrote {out_dir / 'bench_embeddings.json'} and {out_dir / 'bench_embeddings.md'}")
    missing = models_missing_quality(runs, quality_device(args.devices))
    if missing:
        print(f"no successful fp32 quality run on {quality_device(args.devices)} for: {', '.join(missing)}", file=sys.stderr)
    return 1 if missing or any(r["status"] == "error" for r in runs) else 0


# --------------------------------------------------------------------------- CLI

def _parse(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Offline embedding retrieval benchmark (model machine only)")
    p.add_argument("--minilm-dir", type=Path, help="local all-MiniLM-L6-v2 directory")
    p.add_argument("--gemma-dir", type=Path, help="local EmbeddingGemma 2 directory")
    p.add_argument("--out-dir", type=Path, help="result directory (keep it outside the repo)")
    p.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE)
    p.add_argument("--devices", default="cpu,cuda")
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--seed", type=int, default=1234)
    p.add_argument("--_worker", dest="worker", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--model", help=argparse.SUPPRESS)
    p.add_argument("--model-dir", type=Path, help=argparse.SUPPRESS)
    p.add_argument("--device", help=argparse.SUPPRESS)
    p.add_argument("--dtype", default="float32", help=argparse.SUPPRESS)
    args = p.parse_args(argv)
    if args.repeats < 1 or args.batch_size < 1:
        p.error("--repeats and --batch-size must be >= 1")
    if not args.worker and not (args.minilm_dir and args.gemma_dir and args.out_dir):
        p.error("--minilm-dir, --gemma-dir and --out-dir are required")
    return args


def main(argv: list[str] | None = None) -> int:
    if os.environ.get("PYTEST_CURRENT_TEST"):
        print(REFUSE_MSG, file=sys.stderr)
        return 3
    args = _parse(argv)
    return _worker(args) if args.worker else _parent(args)


if __name__ == "__main__":
    sys.exit(main())
