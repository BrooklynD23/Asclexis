#!/usr/bin/env python3
"""Real-lab evaluation: extraction (app vs. regex baseline), RAG retrieval/citations, judge agreement.

Local only (owner's machine, no network). Output is AGGREGATES ONLY: counts, rates and 95% intervals.
No analyte names, values, dates, file names or identifiers are printed or written to the summary.
Python 3.11. Scoring is stdlib; backend modules are used for normalization, the app's parser and RAG.

Sections (each runs only when its inputs are given; full protocol in real_lab_eval.md):

  1. Extraction. Ground truth CSV: document,analyte,value,unit,ref_low,ref_high,date
     App arm, one of:  --vault (observations stored in a COPY of the app data dir, like
                       src/backend/scripts/fk_orphan_audit.py), --export (GET /export/json|csv),
                       --reparse (re-run the repo's rule-based parser, ExtractModule, on --docs-dir).
     Baseline arm:     --docs-dir with the original files (named as in the CSV `document` column).
  2. RAG: --vault --questions q.csv   (id,question,gold_document,gold_analyte)
     recall@1/3/5 from RAGModule.retrieve_context; citation faithfulness from RAGModule.query.
     Writes the answers to --answers (for labelling) and the judge's verdicts to a hidden sidecar.
  3. Judge agreement: --labels labels.csv (answer_id,owner_label) vs the verdicts the repo's verifier gave
     (or --judge-labels judge.csv with answer_id,judge_label from another judge).

  --dry-run    everything above on the repo's synthetic fixtures (stub LLM, test-only hash embeddings)
  --selftest   unit checks of the scorers on synthetic rows

  python real_lab_eval.py --truth truth.csv --vault --source /copy/of/data --profile ID --docs-dir pdfs
  python real_lab_eval.py --labels labels.csv          (second pass, after labelling --answers)
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import getpass
import importlib.util
import io
import json
import math
import os
import random
import re
import shutil
import sys
import tempfile
import uuid
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Optional

DEFAULT_BACKEND = Path(__file__).resolve().parents[2] / "src" / "backend"
VALUE_REL_TOL = 1e-9  # "exact" value match: identical up to float noise
FIELDS = ("value", "unit", "range", "date")
LABELS = ("supported", "unsupported")
CITE = re.compile(r"\[cite:(\d+)\]")


# --------------------------------------------------------------------------- #
# Statistics
# --------------------------------------------------------------------------- #
def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """95% Wilson score interval for k successes in n trials."""
    p, d = k / n, 1 + z * z / n
    centre, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def cell(k: int, n: int) -> str:
    if n == 0:
        return "n/a (0)"
    lo, hi = wilson(k, n)
    return f"{100 * k / n:.1f}% [{100 * lo:.1f}, {100 * hi:.1f}] ({k}/{n})"


def kappa(pairs: list[tuple[str, str]]) -> Optional[float]:
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in LABELS)
    return None if pe == 1 else (po - pe) / (1 - pe)


def kappa_interval(pairs, resamples: int = 2000, seed: int = 0):
    """Percentile bootstrap over answers (seeded). None when too many resamples have undefined kappa."""
    rnd = random.Random(seed)
    ks = sorted(k for k in (kappa(rnd.choices(pairs, k=len(pairs))) for _ in range(resamples)) if k is not None)
    if len(ks) < 0.9 * resamples:
        return None
    return ks[int(0.025 * len(ks))], ks[min(len(ks) - 1, int(0.975 * len(ks)))]


# --------------------------------------------------------------------------- #
# Backend normalization (loaded by file path: modules/normalize.py is stdlib-only)
# --------------------------------------------------------------------------- #
def load_normalize(backend_dir: Path):
    path = backend_dir / "modules" / "normalize.py"
    if not path.is_file():
        sys.exit(f"cannot find {path}; pass --backend-dir")
    spec = importlib.util.spec_from_file_location("asclexis_normalize", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["asclexis_normalize"] = mod
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------- #
# Records
# --------------------------------------------------------------------------- #
@dataclass
class Truth:
    row: int
    document: str
    analyte: str  # canonical
    value: Optional[float]
    value_text: str
    unit: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    date: str = ""
    key: Optional[str] = None  # resolved document key; None = document not found


@dataclass
class Extracted:
    key: str
    analyte: str  # canonical
    value: Optional[float]
    value_text: str
    unit: str
    ref_low: Optional[float] = None
    ref_high: Optional[float] = None
    date: str = ""


@dataclass
class Result:
    per: dict = field(default_factory=lambda: defaultdict(Counter))  # canonical analyte -> counters
    unresolved: set = field(default_factory=set)
    out_of_scope: int = 0


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def parse_number(s) -> Optional[float]:
    try:
        v = float(str(s).strip())
    except ValueError:
        return None
    return v if math.isfinite(v) else None


def load_truth(path: Path, nm, need_date: bool) -> list[Truth]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {c.strip().lower(): c for c in (reader.fieldnames or [])}
        need = {"analyte", "value", "unit"} | ({"date"} if need_date else {"document"})
        if need - cols.keys():
            sys.exit(f"ground truth is missing column(s): {', '.join(sorted(need - cols.keys()))}")
        out = []
        for i, raw in enumerate(reader, start=2):
            g = lambda k: (raw.get(cols[k]) or "").strip() if k in cols else ""  # noqa: E731
            if not any(g(k) for k in cols):
                continue
            if not g("analyte"):
                sys.exit(f"{path}:{i}: empty analyte")
            for k in ("value", "ref_low", "ref_high"):
                if "," in g(k):  # "1,2" is 1.2 or 1200 depending on locale: never guess
                    sys.exit(f"{path}:{i}: {k} contains a comma; write numbers with '.' and no thousands separator")
            if g("date"):
                try:
                    date.fromisoformat(g("date")[:10])
                except ValueError:
                    sys.exit(f"{path}:{i}: date must be YYYY-MM-DD")
            num = parse_number(g("value"))
            out.append(Truth(i, g("document"), nm.normalize_analyte(g("analyte")).canonical_name, num,
                             "" if num is not None else g("value"), g("unit"),
                             parse_number(g("ref_low")), parse_number(g("ref_high")), g("date")[:10]))
    if not out:
        sys.exit("ground truth has no rows")
    return out


def _extracted(key: str, o: dict, nm) -> Extracted:
    return Extracted(
        key, nm.normalize_analyte(str(o.get("analyte_canonical") or o.get("analyte_raw") or "")).canonical_name,
        o.get("value"), str(o.get("value_text") or ""), str(o.get("unit") or ""),
        o.get("ref_low"), o.get("ref_high"), str(o.get("date") or "")[:10],
    )


def load_export(path: Path, nm) -> list[Extracted]:
    """GET /export/json (list of dicts) or GET /export/csv (Date,Analyte,Value,Unit,Reference Low,...)."""
    if path.suffix.lower() == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as fh:
            rows = [{"date": r.get("Date", ""), "analyte_canonical": r.get("Analyte", ""), "value": parse_number(r.get("Value", "")),
                     "unit": r.get("Unit", ""), "ref_low": parse_number(r.get("Reference Low", "")),
                     "ref_high": parse_number(r.get("Reference High", ""))} for r in csv.DictReader(fh)]
    else:
        rows = json.loads(path.read_text(encoding="utf-8"))
        for r in rows:
            r["date"] = r.get("collected_at")
    return [_extracted(str(r.get("date") or "")[:10], r, nm) for r in rows]


# --------------------------------------------------------------------------- #
# App arm: stored observations (vault), or the repo's parser re-run on the files (reparse)
# --------------------------------------------------------------------------- #
@asynccontextmanager
async def _vault_session(profile_id: str, password: str):
    from core.profile_database import get_profile_db_manager

    manager = get_profile_db_manager()
    try:
        connection = await manager.open_profile_database(profile_id, password)
        async with connection.get_session() as session:
            yield session
    finally:
        await manager.close_all()


async def _docs(session, profile_id: str):
    """alias (id, 8-char id, source filename; lowercase) -> {doc ids}, and doc id -> status."""
    from sqlalchemy import select

    from models.document import Document

    docs = (await session.execute(select(Document).where(Document.profile_id == profile_id))).scalars().all()
    aliases: dict[str, set[str]] = defaultdict(set)
    for d in docs:
        for a in (d.id, d.id[:8], d.source or "", os.path.basename(d.source or "")):
            if a:
                aliases[a.lower()].add(d.id)
    return aliases, {d.id: d.status for d in docs}


async def _obs(session, profile_id: str, nm) -> list[Extracted]:
    from sqlalchemy import select

    from models.observation import Observation

    rows = (await session.execute(select(Observation).where(Observation.profile_id == profile_id))).scalars().all()
    return [_extracted(o.doc_id, {"analyte_canonical": o.analyte_canonical, "analyte_raw": o.analyte_raw, "value": o.value,
                                  "value_text": o.value_text, "unit": o.unit, "ref_low": o.ref_low, "ref_high": o.ref_high,
                                  "date": o.collected_at.date().isoformat() if o.collected_at else ""}, nm) for o in rows]


def run_vault(backend_dir: Path, source: Path, profile_id: str, password: str, work):
    """Open a COPY of the data dir (opening a vault runs migrations) and run `async work(session)`."""
    sys.path.insert(0, str(backend_dir))
    from core.config import settings  # real settings, before any override

    src = source.resolve()
    if src == settings.app_data_path.resolve():
        sys.exit(f"refusing: --source is the live data dir ({src}); copy it elsewhere first")
    if not (src / "vaults" / profile_id).is_dir():
        sys.exit("no vault for that profile id under --source")

    async def go():
        async with _vault_session(profile_id, password) as session:
            return await work(session)

    with tempfile.TemporaryDirectory(prefix="real-lab-eval-") as tmp:
        shutil.copytree(src, tmp, dirs_exist_ok=True)
        settings.app_mode = "server"
        settings.sqlite_database_path = str(Path(tmp) / "asclexis.db")
        if Path(settings.app_data_path).resolve() != Path(tmp).resolve():
            sys.exit("refusing: the data-dir override did not point at the temp copy")
        return asyncio.run(go())


def files_in(docs_dir: Path) -> dict[str, Path]:
    return {p.name: p for p in sorted(docs_dir.iterdir()) if p.is_file()}


def reparse(docs_dir: Path, nm) -> list[Extracted]:
    """The repo's deterministic path: pdfplumber tables/text + regex parser, OCR for pages without a text layer.
    Mirrors api/documents.py (text PDF -> extract_from_pdf with OCR pages, image-only PDF -> extract_from_scanned_pdf)."""
    from modules.extract import ExtractModule

    ex, out = ExtractModule(), []
    for name, path in files_in(docs_dir).items():
        if path.suffix.lower() != ".pdf":
            continue
        data = path.read_bytes()
        fn = ex.extract_from_pdf if ex.has_extractable_text(io.BytesIO(data)) else ex.extract_from_scanned_pdf
        kw = {"ocr_pages": True} if fn == ex.extract_from_pdf else {}
        res = asyncio.run(fn(io.BytesIO(data), name, **kw))
        out += [_extracted(name, {"analyte_raw": o.analyte_raw, "value": o.value, "value_text": o.value_text, "unit": o.unit,
                                  "ref_low": o.ref_low, "ref_high": o.ref_high, "date": o.collected_at}, nm)
                for o in res.observations]
    return out


# --------------------------------------------------------------------------- #
# Baseline arm: document text + regexes, no repo parser. Analyte names come from the app's synonym table;
# value = first number after the name, unit = first unit-shaped token after it, range = first a-b / <b / >a after
# that, date = first ISO or MM/DD/YYYY date (preferring lines that say collected/drawn/specimen).
# --------------------------------------------------------------------------- #
_NUM = r"[-+]?\d+(?:\.\d+)?"
_UNIT = r"(?:%|[A-Za-zµμ][A-Za-z0-9µμ^*.]*(?:/[A-Za-z0-9µμ.^*]+)+|fL|pg|U|IU)"
_RANGE = re.compile(rf"({_NUM})\s*[-–]\s*({_NUM})")
_CMP = re.compile(rf"([<>])=?\s*({_NUM})")
_DATES = [(re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), (0, 1, 2)), (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), (2, 0, 1))]


def document_text(path: Path) -> tuple[str, bool]:
    """(text, ocr_unavailable_for_a_page). Text layer first; OCR only for pages with under 20 non-space chars."""
    if path.suffix.lower() != ".pdf":
        return "", False
    import pdfplumber

    from modules.extract import _ocr_backend_ready, _ocr_pdf_pages

    data, texts, blind = path.read_bytes(), [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for n, page in enumerate(pdf.pages, start=1):
            t = page.extract_text() or ""
            texts.append(t)
            if len("".join(t.split())) < 20:
                blind.append(n)
    if blind and _ocr_backend_ready(pdf=True):
        for n, t in _ocr_pdf_pages(data, blind).items():
            texts[n - 1] = t
        blind = []
    return "\n".join(texts), bool(blind)


def baseline_one(text: str, key: str, rx, canon: dict) -> list[Extracted]:
    iso = ""
    for pat, (y, m, d) in _DATES:  # prefer a labelled collection date, else the first date anywhere
        for line in sorted(text.splitlines(), key=lambda s: not re.search(r"collect|drawn|specimen", s, re.I)):
            hit = pat.search(line)
            if hit:
                try:
                    iso = date(int(hit.group(y + 1)), int(hit.group(m + 1)), int(hit.group(d + 1))).isoformat()
                except ValueError:
                    continue
                break
        if iso:
            break
    out = []
    for line in text.splitlines():
        a = rx.search(line)
        v = a and re.search(_NUM, line[a.end():])
        if not v:
            continue
        rest = line[a.end():][v.end():]
        u = re.match(rf"\s*({_UNIT})", rest)
        tail = rest[u.end():] if u else rest
        lo = hi = None
        if (r := _RANGE.search(tail)):
            lo, hi = float(r.group(1)), float(r.group(2))
        elif (c := _CMP.search(tail)):
            lo, hi = (None, float(c.group(2))) if c.group(1) == "<" else (float(c.group(2)), None)
        out.append(Extracted(key, canon[a.group(1).lower()], float(v.group()), "", u.group(1) if u else "", lo, hi, iso))
    return out


def baseline(truth: list[Truth], docs_dir: Path, norm) -> tuple[list[Extracted], int]:
    syn = norm.NormalizeModule.ANALYTE_SYNONYMS
    canon = {}
    for c, names in syn.items():
        for n in (c.replace("_", " "), *names):
            canon.setdefault(n.lower(), c)
    rx = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(map(re.escape, sorted(canon, key=len, reverse=True))) + r")(?![A-Za-z0-9])", re.I)
    files, out, blind = files_in(docs_dir), [], 0
    for name in sorted({t.document for t in truth if t.key is not None}):
        key = next(t.key for t in truth if t.document == name)
        text, no_ocr = document_text(files[name]) if name in files else ("", False)
        blind += no_ocr
        out += baseline_one(text, key, rx, canon)
    return out, blind


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _close(a, b) -> bool:
    return (a is None and b is None) or (a is not None and b is not None and math.isclose(a, b, rel_tol=VALUE_REL_TOL, abs_tol=1e-12))


def values_equal(t: Truth, e: Extracted) -> bool:
    if t.value is not None:
        return e.value is not None and _close(t.value, e.value)
    return e.value is None and t.value_text.strip().lower() == e.value_text.strip().lower()


def present(x, f: str) -> bool:
    return {"value": x.value is not None or bool(x.value_text), "unit": bool(x.unit),
            "range": x.ref_low is not None or x.ref_high is not None, "date": bool(x.date)}[f]


def same(t: Truth, e: Extracted, f: str, norm) -> bool:
    if f == "value":
        return values_equal(t, e)
    if f == "unit":
        return norm.normalize_unit(t.unit) == norm.normalize_unit(e.unit)
    if f == "range":
        return _close(t.ref_low, e.ref_low) and _close(t.ref_high, e.ref_high)
    return t.date[:10] == e.date[:10]


def resolve_docs(truth: list[Truth], aliases: dict[str, set[str]]) -> None:
    for t in truth:
        ids = aliases.get(t.document.lower(), set())
        if len(ids) > 1:
            sys.exit(f"a ground-truth document (row {t.row}) is ambiguous: matches {len(ids)} documents; use the document id")
        t.key = next(iter(ids)) if ids else None


def score(truth: list[Truth], extracted: list[Extracted], norm, canon_rel_tol: float, det: Optional[list] = None) -> Result:
    res = Result()
    show = lambda x: f"{x.analyte} {x.value if x.value is not None else x.value_text} {x.unit}"  # noqa: E731
    by_t: dict[tuple, list[Truth]] = defaultdict(list)
    by_e: dict[tuple, list[Extracted]] = defaultdict(list)
    scoped = {t.key for t in truth if t.key is not None}
    for t in truth:
        c = res.per[t.analyte]
        c["truth"] += 1
        for f in FIELDS:
            c[f + "_t"] += present(t, f)
        if t.key is None:
            res.unresolved.add(t.document or t.date)
            det is not None and det.append(f"FN (document not in app) row {t.row}: {show(t)}")
        else:
            by_t[(t.key, t.analyte)].append(t)
    for e in extracted:
        if e.key not in scoped:
            res.out_of_scope += 1
            continue
        c = res.per[e.analyte]
        c["ext"] += 1
        for f in FIELDS:
            c[f + "_e"] += present(e, f)
        by_e[(e.key, e.analyte)].append(e)
    for key in sorted(set(by_t) | set(by_e)):
        ts, es = list(by_t.get(key, [])), list(by_e.get(key, []))
        c = res.per[key[1]]
        pairs = []
        for t in list(ts):  # exact-value pairs first, then pair whatever is left in order
            hit = next((e for e in es if values_equal(t, e)), None)
            if hit:
                pairs.append((t, hit))
                ts.remove(t)
                es.remove(hit)
        while ts and es:
            pairs.append((ts.pop(0), es.pop(0)))
        c["tp"] += len(pairs)
        for t, e in pairs:
            ok = {f: present(t, f) and present(e, f) and same(t, e, f, norm) for f in FIELDS}
            for f in FIELDS:
                c[f + "_ok"] += ok[f]
                if det is not None and present(t, f) and not ok[f]:
                    det.append(f"{f.upper()} row {t.row}: {t.analyte} truth={show(t)} app={show(e)}")
            c["all_ok"] += all(ok[f] for f in FIELDS if present(t, f))
            if t.unit:
                c["unit_m"] += 1
                tc = norm.convert_to_canonical(t.analyte, t.value, t.unit) if t.value is not None else None
                if tc is not None:  # only where the app's own table can express the truth
                    c["canon_n"] += 1
                    ec = norm.convert_to_canonical(e.analyte, e.value, e.unit) if e.value is not None else None
                    c["canon_ok"] += bool(ec and ec.canonical_unit == tc.canonical_unit
                                          and math.isclose(ec.canonical_value, tc.canonical_value, rel_tol=canon_rel_tol))
        if det is not None:
            det += [f"FP row-less: {show(e)}" for e in es] + [f"FN row {t.row}: {show(t)}" for t in ts]
    return res


def totals(res: Result) -> Counter:
    tot = Counter()
    for c in res.per.values():
        tot.update(c)
    return tot


# --------------------------------------------------------------------------- #
# RAG and judge
# --------------------------------------------------------------------------- #
def read_csv(path: Path, need: set[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as fh:
        rd = csv.DictReader(fh)
        cols = {c.strip().lower(): c for c in (rd.fieldnames or [])}
        if need - cols.keys():
            sys.exit(f"{path.name} is missing column(s): {', '.join(sorted(need - cols.keys()))}")
        return [{k: (r.get(v) or "").strip() for k, v in cols.items()} for r in rd if any((v or "").strip() for v in r.values())]


def read_labels(path: Path, col: str) -> dict[str, str]:
    out = {}
    for i, r in enumerate(read_csv(path, {"answer_id", col}), start=2):
        lab = r[col].lower()
        if lab not in LABELS:
            sys.exit(f"{path.name} row {i}: {col} must be 'supported' or 'unsupported'")
        out[r["answer_id"]] = lab
    return out


async def rag_eval(session, profile_id: str, questions: list[dict], aliases, status, rag, runner, nm, answers_path: Path) -> dict:
    """Per question: retrieval from the document-chunk retriever, then the full answer path (RAGModule.query)."""
    cap: list = []
    orig = rag.retrieve_context

    async def spy(*a, **k):  # record the chunks query() retrieved, so [cite:N] can be resolved to them
        cap[:] = await orig(*a, **k)
        return cap

    n, errs, rows, verdicts, faithful = Counter(), Counter(), [], {}, {}
    for q in questions:
        ids = aliases.get(q["gold_document"].lower(), set())
        if len(ids) != 1:
            n["gold_missing"] += 1
            continue
        gold = next(iter(ids))
        canon = nm.normalize_analyte(q["gold_analyte"]).canonical_name
        terms = {canon.replace("_", " "), nm.DISPLAY_NAMES.get(canon, ""), *nm.ANALYTE_SYNONYMS.get(canon, [])} - {""}
        rx = re.compile(r"(?<![A-Za-z0-9])(" + "|".join(map(re.escape, terms)) + r")(?![A-Za-z0-9])", re.I)
        n["n"] += 1
        n["gold_unverified"] += status.get(gold) != "verified"
        try:
            top = await orig(q["question"], profile_id, profile_db=session, include_references=False, include_observations=False, top_k=5)
            docs = [c.doc_id for c in top]
            for k in (1, 3, 5):
                n[f"hit{k}"] += gold in docs[:k]
            rag.retrieve_context = spy
            try:
                r = await rag.query(question=q["question"], profile_id=profile_id, profile_db=session, master_db=None,
                                    include_references=False, model_runner=runner)
            finally:
                del rag.retrieve_context
        except Exception as exc:  # class name only: a message can quote the question or a chunk
            errs[type(exc).__name__] += 1
            continue
        text = "\n".join(s.content for s in r.segments)
        cites = [int(m) for m in CITE.findall(text)]
        v = r.verification
        faithful[q["id"]] = bool(cites) and all(1 <= c <= len(cap) and rx.search(cap[c - 1].text) for c in cites)
        verdicts[q["id"]] = "supported" if (not r.insufficient_context and v.verified_claims > 0 and v.failed_claims == 0) else "unsupported"
        n["answers"] += 1
        n["cited"] += bool(cites)
        n["faithful"] += faithful[q["id"]]
        n["withheld"] += not r.is_valid
        rows.append({"answer_id": q["id"], "question": q["question"], "answer": text})
    if rows:
        with answers_path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["answer_id", "question", "answer"])
            w.writeheader()
            w.writerows(rows)
        sidecar(answers_path).write_text(json.dumps(verdicts), encoding="utf-8")
    return {"n": n, "errors": sum(errs.values()), "faithful_by_id": faithful}


def sidecar(answers_path: Path) -> Path:
    return answers_path.with_name(answers_path.name + ".judge.json")


def judge_section(owner: dict[str, str], judge: dict[str, str], source: str) -> list[str]:
    ids = sorted(owner.keys() & judge.keys())
    out = ["## Judge agreement", "", f"- Judge: {source}. Owner labels: {len(owner)}; answers with a judge verdict and an owner label: {len(ids)}"]
    if not ids:
        return out + ["- Nothing to compare (answer ids do not match)."]
    pairs = [(owner[i], judge[i]) for i in ids]
    k = kappa(pairs)
    ci = kappa_interval(pairs)
    out.append(f"- Raw agreement: {cell(sum(a == b for a, b in pairs), len(pairs))}")
    out.append("- Cohen's kappa: " + ("undefined (one label only, on both sides)" if k is None else f"{k:.2f}")
               + ("" if ci is None else f", 95% bootstrap interval [{ci[0]:.2f}, {ci[1]:.2f}] (2000 resamples over answers, seed 0)"))
    cm = Counter(pairs)
    out.append(f"- Judge supported, owner unsupported: {cm[('unsupported', 'supported')]}; "
               f"judge unsupported, owner supported: {cm[('supported', 'unsupported')]}; both supported: {cm[('supported', 'supported')]}; "
               f"both unsupported: {cm[('unsupported', 'unsupported')]}")
    if len(pairs) < 30:
        out.append(f"- n={len(pairs)} is small: read the intervals, not the point estimates.")
    return out + [""]


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def extraction_section(arms: dict[str, Result], date_scored: bool, canon_rel_tol: float, notes: list[str]) -> list[str]:
    tots = {a: totals(r) for a, r in arms.items()}
    t0 = next(iter(tots.values()))
    rows = [("Analyte identified (document + canonical name): precision", "tp", "ext"), ("Analyte identified: recall", "tp", "truth")]
    for f in FIELDS:
        if f == "date" and not date_scored:
            continue
        rows += [(f"{f.capitalize()} correct: precision", f + "_ok", f + "_e"), (f"{f.capitalize()} correct: recall", f + "_ok", f + "_t")]
    rows += [("All labelled fields correct: precision", "all_ok", "ext"), ("All labelled fields correct: recall", "all_ok", "truth"),
             ("Unit accuracy (matched rows with a labelled unit, after normalize_unit)", "unit_ok", "unit_m"),
             (f"Unit-normalization agreement (canonical unit and value within {canon_rel_tol:g}; tabled analytes only)", "canon_ok", "canon_n")]
    lines = ["## Extraction", "", f"- Ground-truth rows: {t0['truth']}; documents not found for the app arm: {len(next(iter(arms.values())).unresolved)}"]
    lines += [f"- {a}: extracted rows in scope {t['ext']}; extracted rows from unlabelled documents (excluded) {arms[a].out_of_scope}" for a, t in tots.items()]
    lines += [f"- {n}" for n in notes] + ["", "| Metric (95% Wilson interval) | " + " | ".join(arms) + " |", "|---|" + "---|" * len(arms)]
    lines += [f"| {name} | " + " | ".join(cell(t[k], t[d]) for t in tots.values()) + " |" for name, k, d in rows]
    if not date_scored:
        lines.append("\nDate is not scored in export mode: rows are keyed on the date, so it would be correct by construction.")
    return lines + [""]


def rag_section(r: dict, ans_path: Path) -> list[str]:
    n = r["n"]
    lines = ["## RAG", "", f"- Questions scored: {n['n']} (gold document not found in the app: {n['gold_missing']}; gold document not verified, so unretrievable by design: {n['gold_unverified']}; errors: {r['errors']})"]
    lines += [f"- Retrieval recall@{k} (gold document among the top-{k} chunks): {cell(n[f'hit{k}'], n['n'])}" for k in (1, 3, 5)]
    lines += [f"- Answers generated: {n['answers']}; with at least one [cite:N]: {n['cited']}; the app would have withheld (is_valid false): {n['withheld']}",
              f"- Citation faithfulness (answers with a [cite:N] where every marker points to a retrieved chunk containing the gold analyte): {cell(n['faithful'], n['cited'])}"]
    if n["answers"]:
        lines.append("- Answers written for labelling to the --answers file; judge verdicts kept in a hidden sidecar next to it.")
    return lines + [""]


# --------------------------------------------------------------------------- #
# Dry run: the repo's synthetic extraction fixtures, a stub LLM, test-only hash embeddings
# --------------------------------------------------------------------------- #
class _StubRunner:
    """Stands in for ModelRunner: cites the first context block that contains the analyte named in the question."""

    def is_available(self) -> bool:
        return True

    async def generate_async(self, prompt, config):
        from core.model_runner import InferenceResult

        question = prompt.rsplit("USER QUESTION:", 1)[1].strip()
        name = re.search(r"my (.+?) result", question).group(1)
        blocks = re.split(r"(?m)^\[[A-Z_]+:(\d+)\][^\n]*\n", prompt.split("CONTEXT:", 1)[1].rsplit("USER QUESTION:", 1)[0])
        ctx = {int(blocks[i]): blocks[i + 1] for i in range(1, len(blocks) - 1, 2)}
        idx = next((i for i, t in ctx.items() if re.search(re.escape(name), t, re.I)), 1)
        m = re.search(rf"{re.escape(name)}\D{{0,20}}?(\d+(?:\.\d+)?)\s*(\S+)", ctx.get(idx, ""), re.I)
        fact = f"Your {name} result is {m.group(1)} {m.group(2)}." if m else f"Your {name} result is on the report."
        text = json.dumps({"report_facts": [{"text": fact, "cites": [idx]}], "general_info": [], "uncertainties": []})
        return InferenceResult(text=text, tokens_generated=len(text.split()), finish_reason="stop", model_name="stub")


def build_fixtures(backend: Path, tmp: Path):
    """Render tests/fixtures/extraction_golden to PDFs; derive truth (value and range read from the fixture line)."""
    sys.path.insert(0, str(backend))
    from tests.support.minimal_pdf import minimal_pdf

    manifest = json.loads((backend / "tests" / "fixtures" / "extraction_golden" / "manifest.json").read_text(encoding="utf-8"))
    docs = tmp / "docs"
    docs.mkdir()
    truth, pages_by_name = [["document", "analyte", "value", "unit", "ref_low", "ref_high", "date"]], {}
    for d in manifest["documents"]:
        name = f"{d['id']}.pdf"
        (docs / name).write_bytes(minimal_pdf(d["pages"]))
        lines = [ln for page in d["pages"] for ln in page]
        pages_by_name[name] = ["\n".join(p) for p in d["pages"]]
        pos = 0
        for e in d["expected"]:
            i = next(j for j in range(pos, len(lines)) if lines[j].lower().startswith(e["analyte"].lower()))
            pos = i + 1
            val = re.search(rf"^{re.escape(e['analyte'])}\W+(-?\d+(?:\.\d+)?)", lines[i], re.I).group(1)
            rng = re.search(r"\((\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\)", lines[i])
            lt = re.search(r"\(<(\d+(?:\.\d+)?)\)", lines[i])
            truth.append([name, e["analyte"], val, e["unit"], rng.group(1) if rng else "", rng.group(2) if rng else (lt.group(1) if lt else ""), e["date"] or ""])
    q = [["id", "question", "gold_document", "gold_analyte"]]
    for k, d in enumerate(manifest["documents"][:6], start=1):
        a = d["expected"][0]["analyte"]
        q.append([f"q{k}", f"What was my {a} result?", f"{d['id']}.pdf", a])
    q.append(["q7", "What was my zinc result?", "lab_06.pdf", "zinc"])  # not on any report: the stub cannot cite it faithfully
    for fname, rows in (("truth.csv", truth), ("questions.csv", q)):
        with (tmp / fname).open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
    return docs, pages_by_name


async def dry_work(tmp: Path, pages_by_name: dict, app_obs: list[Extracted], nm, questions, answers_path: Path):
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    import models  # noqa: F401  (registers every table)
    from api.assistant import get_rag_module
    from core.profile_database import ProfileDatabaseBase
    from core.time import utcnow
    from models import Chunk, Document, Embedding, Observation
    from modules.embeddings import EmbeddingsModule

    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    emb, pid, ids = EmbeddingsModule(use_fallback=True), "dry-profile", {}
    async with async_sessionmaker(engine, expire_on_commit=False)() as s:
        for name, pages in pages_by_name.items():
            ids[name] = str(uuid.uuid4())
            s.add(Document(id=ids[name], profile_id=pid, path_hash=name, content_hash=name, doc_type="lab_pdf", source=name,
                           status="verified", imported_at=utcnow()))
            await s.flush()
            for n, text in enumerate(pages, start=1):
                vec = emb.embed_text(text)
                cid = str(uuid.uuid4())
                s.add(Chunk(id=cid, doc_id=ids[name], chunk_index=n, text=text, page_number=n))
                await s.flush()
                s.add(Embedding(chunk_id=cid, model_name=emb.config.model_name, vector_blob=emb.vector_to_blob(vec), dimensions=len(vec)))
        for e in app_obs:
            s.add(Observation(id=str(uuid.uuid4()), profile_id=pid, doc_id=ids[e.key], analyte_canonical=e.analyte, analyte_raw=e.analyte,
                              value=e.value, unit=e.unit, ref_low=e.ref_low, ref_high=e.ref_high, user_verified=True,
                              collected_at=datetime.fromisoformat(e.date) if e.date else None))
        await s.commit()
        aliases, status = await _docs(s, pid)
        stored = await _obs(s, pid, nm)  # the vault read path, checked against what was written
        assert len(stored) == len(app_obs) and {e.date for e in stored} == {e.date for e in app_obs}, "vault read path mismatch"
        rag = get_rag_module()
        rag._embedder = emb
        return await rag_eval(s, pid, questions, aliases, status, rag, _StubRunner(), nm, answers_path)


# --------------------------------------------------------------------------- #
# Self-test on synthetic rows only
# --------------------------------------------------------------------------- #
def selftest(backend_dir: Path) -> int:
    norm = load_normalize(backend_dir)
    nm = norm.NormalizeModule()
    canon = lambda n: nm.normalize_analyte(n).canonical_name  # noqa: E731
    T = lambda r, d, a, v, u, lo=None, hi=None, dt="": Truth(r, d, canon(a), v, "", u, lo, hi, dt, key=None if d == "missing.pdf" else d)  # noqa: E731
    E = lambda d, a, v, u, lo=None, hi=None, dt="": Extracted(d, canon(a), v, "", u, lo, hi, dt)  # noqa: E731
    truth = [T(2, "a.pdf", "Glucose", 94.0, "mg/dL", 70, 99, "2026-01-05"), T(3, "a.pdf", "Hemoglobin", 14.1, "g/dL", 12, 16, "2026-01-05"),
             T(4, "a.pdf", "Ferritin", 55.0, "ng/mL"), T(5, "a.pdf", "Creatinine", 0.9, "mg/dL"), T(6, "missing.pdf", "Glucose", 90.0, "mg/dL")]
    ext = [E("a.pdf", "glucose", 5.22, "mmol/L", 70, 99, "2026-01-05"), E("a.pdf", "hemoglobin", 14.1, "g/dl", 12, 16, "2026-01-05"),
           E("a.pdf", "ferritin", 5.5, "ng/mL"), E("a.pdf", "zinc", 80.0, "ug/dL"), E("unlabeled.pdf", "glucose", 99.0, "mg/dL")]
    r = score(truth, ext, norm, 0.01)
    g, h, f, c, z = (r.per[k] for k in ("glucose", "hemoglobin", "ferritin", "creatinine", "zinc"))
    lo, hi = wilson(8, 10)
    lo0, hi0 = wilson(0, 10)
    kp = [("supported", "supported")] * 4 + [("unsupported", "unsupported")] * 4 + [("supported", "unsupported")] * 2
    checks = {
        "glucose: 1 TP, 1 FN (doc missing)": (g["tp"], g["truth"] - g["tp"]) == (1, 1),
        "glucose: value not exact, range and date right": (g["value_ok"], g["range_ok"], g["date_ok"]) == (0, 1, 1),
        "glucose: unit strings differ, units agree after conversion": (g["unit_ok"], g["unit_m"], g["canon_ok"], g["canon_n"]) == (0, 1, 1, 1),
        "hemoglobin: all fields correct": (h["tp"], h["all_ok"]) == (1, 1),
        "ferritin: TP, value wrong, no range or date labelled": (f["tp"], f["value_ok"], f["range_t"], f["date_e"]) == (1, 0, 0, 0),
        "creatinine: FN": (c["tp"], c["truth"]) == (0, 1),
        "zinc: FP": (z["ext"], z["tp"]) == (1, 0),
        "unlabeled document excluded; missing document counted once": (r.out_of_scope, r.unresolved) == (1, {"missing.pdf"}),
        "wilson(8,10) = [0.490, 0.943]": (round(lo, 3), round(hi, 3)) == (0.490, 0.943),
        "wilson(0,10) lower bound 0, upper 0.278": (lo0, round(hi0, 3)) == (0.0, 0.278),
        "kappa on 4/4/2 split = 0.62 (po 0.8, pe 0.48)": round(kappa(kp), 2) == 0.62,
        "kappa undefined when both always say the same label": kappa([("supported", "supported")] * 3) is None,
        "baseline reads value, unit, range from a line": _baseline_selftest(norm),
    }
    for name, ok in checks.items():
        print(("PASS " if ok else "FAIL ") + name)
    return 0 if all(checks.values()) else 1


def _baseline_selftest(norm) -> bool:
    canon = {"glucose": "glucose"}
    rx = re.compile(r"(?<![A-Za-z0-9])(glucose)(?![A-Za-z0-9])", re.I)
    o = baseline_one("Collected: 2026-01-05\nGlucose: 94 mg/dL (70-99) H\nGlucose 5.2 mmol/L <6.1", "k", rx, canon)
    return [(x.value, x.unit, x.ref_low, x.ref_high, x.date) for x in o] == [(94.0, "mg/dL", 70.0, 99.0, "2026-01-05"), (5.2, "mmol/L", None, 6.1, "2026-01-05")]


# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--truth", type=Path, help="ground-truth CSV")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--vault", action="store_true", help="app arm: observations from a copy of the app data dir")
    mode.add_argument("--export", type=Path, help="app arm: file saved from GET /export/json or /export/csv")
    mode.add_argument("--reparse", action="store_true", help="app arm: re-run the repo's rule-based parser on --docs-dir")
    ap.add_argument("--docs-dir", type=Path, help="original report files, named as in the CSV `document` column (baseline arm, --reparse)")
    ap.add_argument("--source", type=Path, help="--vault: COPY of the data dir (contains vaults/<profile-id>)")
    ap.add_argument("--profile", help="--vault: profile id")
    ap.add_argument("--questions", type=Path, help="RAG question CSV: id,question,gold_document,gold_analyte (needs --vault)")
    ap.add_argument("--answers", type=Path, default=Path("real_lab_eval_answers.csv"), help="answers file for labelling (written with --questions)")
    ap.add_argument("--labels", type=Path, help="owner labels CSV: answer_id,owner_label (supported|unsupported)")
    ap.add_argument("--judge-labels", type=Path, help="verdicts of another judge: answer_id,judge_label (default: the repo's verifier)")
    ap.add_argument("--out", type=Path, help="summary file (default real_lab_eval_summary.md)")
    ap.add_argument("--details", type=Path, help="write every mismatch, FP and FN to this file (CONTAINS VALUES; never printed)")
    ap.add_argument("--canon-rel-tol", type=float, default=0.01)
    ap.add_argument("--backend-dir", type=Path, default=DEFAULT_BACKEND)
    ap.add_argument("--dry-run", action="store_true", help="run every section on the repo's synthetic fixtures (no real data)")
    ap.add_argument("--selftest", action="store_true", help="unit checks on synthetic rows and exit")
    a = ap.parse_args()

    backend = a.backend_dir.resolve()
    if a.selftest:
        return selftest(backend)
    sys.path.insert(0, str(backend))
    norm = load_normalize(backend)
    nm = norm.NormalizeModule()
    tmpdir = tempfile.TemporaryDirectory(prefix="real-lab-eval-dry-") if a.dry_run else None
    try:
        report = run(a, norm, nm, tmpdir)
    finally:
        if tmpdir:
            tmpdir.cleanup()
    out = a.out or (None if a.dry_run else Path("real_lab_eval_summary.md"))
    if out:
        out.write_text(report, encoding="utf-8")
    print(report)
    if out:
        print(f"\nwritten to {out.resolve()}")
    return 0


def run(a, norm, nm, tmpdir) -> str:
    app = rag_res = base = None
    blind, sections, aliases = 0, [], {}
    if a.dry_run:
        tmp = Path(tmpdir.name)
        a.docs_dir, pages = build_fixtures(a.backend_dir.resolve(), tmp)
        a.truth, a.reparse, a.answers = tmp / "truth.csv", True, tmp / "answers.csv"
        a.questions, a.labels = tmp / "questions.csv", tmp / "labels.csv"
    if not (a.truth or a.questions or a.labels):
        sys.exit("give --truth, --questions or --labels (or --dry-run / --selftest); see --help")
    if a.truth and not (a.vault or a.export or a.reparse):
        sys.exit("--truth needs --vault, --export or --reparse")
    if a.reparse and not a.docs_dir:
        sys.exit("--reparse needs --docs-dir")
    if a.vault and not (a.source and a.profile):
        sys.exit("--vault needs --source and --profile")
    if a.questions and not (a.vault or a.dry_run):
        sys.exit("--questions needs --vault")
    truth = load_truth(a.truth, nm, need_date=bool(a.export)) if a.truth else []
    if a.export and (bad := next((t.row for t in truth if not t.date), None)):
        sys.exit(f"--export mode: row {bad} needs a date (YYYY-MM-DD)")
    questions = read_csv(a.questions, {"id", "question", "gold_document", "gold_analyte"}) if a.questions else []

    async def work(session):  # the vault is opened once, for the app arm and the RAG section
        from api.assistant import get_rag_module

        als, status = await _docs(session, a.profile)
        obs = await _obs(session, a.profile, nm) if truth else None
        rag = await rag_eval(session, a.profile, questions, als, status, get_rag_module(), None, nm, a.answers) if questions else None
        return als, obs, rag

    if a.dry_run:
        app = reparse(a.docs_dir, nm)
        rag_res = asyncio.run(dry_work(tmp, pages, app, nm, questions, a.answers))
    elif a.vault:
        pw = os.environ.get("ASCLEXIS_VAULT_PASSWORD") or getpass.getpass("vault password: ")
        aliases, app, rag_res = run_vault(a.backend_dir.resolve(), a.source, a.profile, pw, work)
    elif a.reparse:
        app = reparse(a.docs_dir, nm)
    elif a.export:
        app = load_export(a.export, nm)
    if a.reparse or a.dry_run:
        aliases = {n.lower(): {n} for n in files_in(a.docs_dir)}
    if truth:
        for t in truth:
            if a.export:
                t.key = t.date
        if not a.export:
            resolve_docs(truth, aliases)
        if a.docs_dir and any(t.document for t in truth):
            base, blind = baseline(truth, a.docs_dir, norm)
        det = [] if a.details else None
        arms = {"Repo parser (ExtractModule)" if a.reparse else "App (as stored)": score(truth, app, norm, a.canon_rel_tol, det)}
        notes = []
        if base is not None:
            arms["Baseline (text + regex)"] = score(truth, base, norm, a.canon_rel_tol)
            notes.append(f"Baseline: documents with a page it could not read (no text layer, OCR unavailable): {blind}")
        sections += extraction_section(arms, date_scored=not a.export, canon_rel_tol=a.canon_rel_tol, notes=notes)
        if a.details:
            a.details.write_text("\n".join(det) + "\n", encoding="utf-8")
    if rag_res:
        sections += rag_section(rag_res, a.answers)
    if a.dry_run:  # synthetic owner labels: the faithfulness verdict, one label flipped so the two sides disagree once
        with a.labels.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["answer_id", "owner_label"])
            for i, (k, ok) in enumerate(sorted(rag_res["faithful_by_id"].items())):
                w.writerow([k, "supported" if ok != (i == 0) else "unsupported"])
    if a.labels:
        if a.judge_labels:
            judge, src = read_labels(a.judge_labels, "judge_label"), "external verdicts from --judge-labels"
        elif sidecar(a.answers).is_file():
            judge = json.loads(sidecar(a.answers).read_text(encoding="utf-8"))
            src = "the repo's verifier (VerifierAgent via RAGModule.query; supported = at least one verifiable claim and none failed). Laya is not wired in this repo"
        else:
            sys.exit(f"no judge verdicts: {sidecar(a.answers).name} not found next to --answers (run --questions first) and no --judge-labels")
        sections += judge_section(read_labels(a.labels, "owner_label"), judge, src)
    head = ["# Real-lab evaluation", "",
            f"Generated {datetime.now().isoformat(timespec='seconds')} (local time)."
            + (" DRY RUN on synthetic fixtures, stub LLM and test-only hash embeddings: the numbers say nothing about the app." if a.dry_run else ""),
            "", "> Aggregates only. Derived from real health data when not a dry run: keep local, do not commit or share.", ""]
    return "\n".join(head + sections)


if __name__ == "__main__":
    raise SystemExit(main())
