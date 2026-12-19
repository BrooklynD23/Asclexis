"""HC-RDM-001..004 -- RANGE-DOMAIN-MOVE: modules/reference_range.py owns the reference-range helpers.

One module in modules/ holds the range-status helper, its abnormal mapping, the normal-word set
and the low-to-high pair helper. Callers import from it; the api router keeps no copy and no
re-export shim of its own (it imports the names it uses, so the router attribute is the module's
object). The store-time swap in extraction and structured import is the module's `ordered_range`.
No behaviour changes: the characterization tests (test_range_order_backend.py,
test_value_range_compare.py, test_kept_flag_disagrees.py and others) are not edited beyond the
three references to the normal-word set that became public.
"""

from __future__ import annotations

import ast
import re
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

import api.documents as docs_api
import api.observations as obs_api
from core.auth import get_profile_db_session
from core.profile_database import ProfileDatabaseBase
from models import Document, Observation
from tests.support.master_db import audit_rows, make_master_db, seed_profile, use_master
from tests.support.routes import route_client

BACKEND_DIR = Path(__file__).resolve().parents[1]
MODULE_PATH = BACKEND_DIR / "modules" / "reference_range.py"
SCAN_ROOTS = ("api", "modules", "core", "models", "monitoring", "security")

PUBLIC_NAMES = {
    "NORMAL_FLAGS",
    "observation_range_status",
    "ordered_range",
    "recalc_verified_flag",
    "status_is_abnormal",
}
# Every function name the range logic has ever had outside the module (the swap had two copies).
MOVED_FUNCTIONS = {"observation_range_status", "status_is_abnormal", "ordered_range", "_ordered_bounds"}
MOVED_SETS = {"_NORMAL_FLAGS", "_HIGH_FLAGS", "_LOW_FLAGS"}
LAZY_MARKER = re.compile(r"lazy[^\n]*api imports modules", re.IGNORECASE)


def _product_files() -> list[Path]:
    files = [BACKEND_DIR / "main.py"]
    for pkg in SCAN_ROOTS:
        files.extend(p for p in sorted((BACKEND_DIR / pkg).rglob("*.py")) if "__pycache__" not in p.parts)
    return files


def _rel(path: Path) -> str:
    return path.relative_to(BACKEND_DIR).as_posix()


def _imported_modules(tree: ast.AST) -> list[str]:
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.append(("." * node.level) + (node.module or ""))
    return found


def _top_level_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            names.add(node.target.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names.update((a.asname or a.name).split(".")[0] for a in node.names)
    return names


# HC-RDM-001 -------------------------------------------------------------------------------------


def test_hc_rdm_001_module_public_names_are_exactly_the_listed_ones_and_it_imports_no_api():
    assert MODULE_PATH.is_file(), "modules/reference_range.py does not exist"
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    public = {n for n in _top_level_names(tree) if not n.startswith("_")}
    assert public == PUBLIC_NAMES
    for name in _imported_modules(tree):
        root = name.lstrip(".").split(".")[0]
        assert root != "api", f"modules/reference_range.py imports {name}: the module must not depend on api"


# HC-RDM-002 -------------------------------------------------------------------------------------


def test_hc_rdm_002_no_other_product_module_defines_a_moved_name():
    offenders: list[str] = []
    for path in _product_files():
        if path == MODULE_PATH:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in MOVED_FUNCTIONS:
                offenders.append(f"{_rel(path)}:{node.lineno} def {node.name}")
        for node in tree.body:
            targets = node.targets if isinstance(node, ast.Assign) else []
            for t in targets:
                if isinstance(t, ast.Name) and t.id in MOVED_SETS:
                    offenders.append(f"{_rel(path)}:{node.lineno} {t.id} =")
    assert not offenders, offenders


def test_hc_rdm_002_no_product_import_takes_a_moved_name_from_api_observations_or_recommend():
    stale: list[str] = []
    for path in _product_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.level:
                continue
            taken = {a.name for a in node.names}
            if node.module == "api.observations" and taken & (MOVED_FUNCTIONS | {"_NORMAL_FLAGS", "NORMAL_FLAGS"}):
                stale.append(f"{_rel(path)}:{node.lineno} from api.observations import {sorted(taken)}")
            if node.module == "modules.recommend" and "ordered_range" in taken:
                stale.append(f"{_rel(path)}:{node.lineno} from modules.recommend import ordered_range")
    # api/observations.py itself imports the names from the module, not from itself.
    assert not stale, stale


def test_hc_rdm_002_lazy_api_imports_modules_marker_is_gone_beside_a_range_import():
    names = MOVED_FUNCTIONS | MOVED_SETS | {"NORMAL_FLAGS", "reference_range"}
    beside: list[str] = []
    for path in _product_files():
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines):
            if not LAZY_MARKER.search(line):
                continue
            window = "\n".join(lines[max(0, i - 3): i + 4])
            if any(re.search(rf"\b{re.escape(n)}\b", window) for n in names):
                beside.append(f"{_rel(path)}:{i + 1}")
    assert not beside, beside


# HC-RDM-003 -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pair, want",
    [
        ((70.0, 99.0), (70.0, 99.0)),  # ordered: unchanged
        ((99.0, 70.0), (70.0, 99.0)),  # inverted: swapped
        ((70.0, None), (70.0, None)),  # one-sided (low only)
        ((None, 99.0), (None, 99.0)),  # one-sided (high only)
        ((85.0, 85.0), (85.0, 85.0)),  # equal
        ((None, None), (None, None)),  # both missing
        ((0.0, -1.0), (-1.0, 0.0)),  # a bound of 0.0 is a real bound
    ],
)
def test_hc_rdm_003_ordered_range_truth_table(pair, want):
    from modules.reference_range import ordered_range

    assert ordered_range(*pair) == want


def test_hc_rdm_003_extraction_row_with_an_inverted_pair_stores_it_ordered():
    from modules.extract import ExtractedObservation

    row = ExtractedObservation(analyte_raw="Glucose", value=105.0, ref_low=99.0, ref_high=70.0,
                               ref_range_text="99-70")
    assert (row.ref_low, row.ref_high) == (70.0, 99.0)
    assert row.ref_range_text == "99-70"  # the printed text keeps the printed order


def test_hc_rdm_003_structured_import_rows_with_an_inverted_pair_store_it_ordered():
    from modules.import_structured import parse_fhir_bundle, parse_lab_csv

    csv_text = (
        "Date,Analyte,Value,Unit,Reference Low,Reference High,Flag\n"
        "2026-06-01,Glucose,105,mg/dL,99,70,H\n"
    )
    [csv_row] = parse_lab_csv(csv_text).observations
    assert (csv_row["ref_low"], csv_row["ref_high"]) == (70.0, 99.0)

    bundle = {
        "resourceType": "Bundle",
        "type": "collection",
        "entry": [{
            "resource": {
                "resourceType": "Observation",
                "id": "obs-1",
                "code": {"text": "Glucose"},
                "valueQuantity": {"value": 105, "unit": "mg/dL"},
                "referenceRange": [{"low": {"value": 99}, "high": {"value": 70}}],
            }
        }],
    }
    import json

    [fhir_row] = parse_fhir_bundle(json.dumps(bundle)).observations
    assert (fhir_row["ref_low"], fhir_row["ref_high"]) == (70.0, 99.0)
    # the two former copies agree with each other and with the module's helper
    assert (csv_row["ref_low"], csv_row["ref_high"]) == (fhir_row["ref_low"], fhir_row["ref_high"])


# HC-RDM-004 -------------------------------------------------------------------------------------


def test_hc_rdm_004_router_attributes_are_the_modules_objects():
    import modules.reference_range as rr
    from api import observations as obs_api

    assert obs_api.observation_range_status is rr.observation_range_status
    assert obs_api.status_is_abnormal is rr.status_is_abnormal
    assert obs_api.ordered_range is rr.ordered_range
    assert obs_api.NORMAL_FLAGS is rr.NORMAL_FLAGS


def test_hc_rdm_004_recommend_and_interpret_read_the_modules_ordered_range():
    import modules.interpret as interpret
    import modules.recommend as recommend
    import modules.reference_range as rr

    assert recommend.ordered_range is rr.ordered_range
    assert interpret.ordered_range is rr.ordered_range


# HC-RDM-010..013 --------------------------------------------------------------------------------
# RANGE-DOMAIN-VERIFY: a Verify recalculates a row's flag in one place. These characterize today's
# behaviour through HTTP and read the STORED columns back. Every row is seeded unverified with
# is_abnormal=None; a recalculation never writes None, so "kept" is always told apart from a result.
# Expected tables were generated once by running the grid on the code before the refactor.

PROFILE = "profile-a"
EARLIER = datetime(2026, 3, 1, 19, 45)
GRID_FLAGS = [None, "NORMAL", "N", "WNL", "NO", "FALSE", "0", "H", "L", "A", " n "]
GRID_VALUES = [60.0, 70.0, 85.0, 100.0, 120.0, None]  # below, at low, inside, at high, above, none
GRID_BOUNDS = {
    "both": (70.0, 100.0),
    "low": (70.0, None),
    "high": (None, 100.0),
    "none": (None, None),
    "inverted": (100.0, 70.0),  # a legacy row stored upside down
}
EDIT_VALUES = GRID_VALUES[:5]  # a value edit needs a number; None means "not sent"
# Outcome letters, one per GRID_VALUES entry: K kept (flag and is_abnormal untouched),
# L recalculated to ("L", True), H to ("H", True), W to (None, False).
EXPECTED_PLAIN: dict = {
    None: {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "NORMAL": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "N": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "WNL": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "NO": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "FALSE": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "0": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
    "H": {
        "both": "KKKKKK", "low": "KKKKKK", "high": "KKKKKK", "none": "KKKKKK", "inverted": "KKKKKK",
    },
    "L": {
        "both": "KKKKKK", "low": "KKKKKK", "high": "KKKKKK", "none": "KKKKKK", "inverted": "KKKKKK",
    },
    "A": {
        "both": "KKKKKK", "low": "KKKKKK", "high": "KKKKKK", "none": "KKKKKK", "inverted": "KKKKKK",
    },
    " n ": {
        "both": "LWWWHK", "low": "LWWWWK", "high": "WWWWHK", "none": "WWWWWK", "inverted": "LWWWHK",
    },
}
EXPECTED_EDIT: dict = {
    None: {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "NORMAL": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "N": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "WNL": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "NO": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "FALSE": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "0": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
    "H": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "KKKKK", "inverted": "LWWWH",
    },
    "L": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "KKKKK", "inverted": "LWWWH",
    },
    "A": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "KKKKK", "inverted": "LWWWH",
    },
    " n ": {
        "both": "LWWWH", "low": "LWWWW", "high": "WWWWH", "none": "WWWWW", "inverted": "LWWWH",
    },
}


@pytest.fixture
def master(tmp_path):
    db = make_master_db(tmp_path)
    seed_profile(db, PROFILE, "Own")
    return db


@pytest_asyncio.fixture
async def profile_db():
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(ProfileDatabaseBase.metadata.create_all)
    session = AsyncSession(engine, expire_on_commit=False)
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


async def _seed_doc(db) -> str:
    doc_id = str(uuid.uuid4())
    db.add(Document(id=doc_id, profile_id=PROFILE, path_hash="p" * 64, content_hash="c" * 64,
                    doc_type="lab_report", status="parsed", imported_at=EARLIER))
    await db.commit()
    return doc_id


async def _seed_obs(db, doc_id, flag, value, low, high, is_abnormal=None) -> str:
    obs_id = str(uuid.uuid4())
    db.add(Observation(id=obs_id, profile_id=PROFILE, doc_id=doc_id, analyte_canonical="glucose",
                       analyte_raw="Glucose", value=value, unit="mg/dL", ref_low=low,
                       ref_high=high, flag=flag, is_abnormal=is_abnormal, user_verified=False,
                       version=1, collected_at=EARLIER))
    await db.commit()
    return obs_id


async def _seed_grid(db, doc_id, flags, values, *, seeded_value=lambda v: v):
    """Seed one unverified row per (flag, bounds, value). Returns (flag, bounds, i, v, id)."""
    rows = []
    for flag in flags:
        for bname, (low, high) in GRID_BOUNDS.items():
            for i, v in enumerate(values):
                obs_id = await _seed_obs(db, doc_id, flag, seeded_value(v), low, high)
                rows.append((flag, bname, i, v, obs_id))
    return rows


def _encode(seed_flag, obs) -> str:
    got = (obs.flag, obs.is_abnormal)
    if got == (seed_flag, None):
        return "K"
    return {("L", True): "L", ("H", True): "H", (None, False): "W"}.get(got, "?")


async def _outcomes(db, rows) -> dict:
    """{(flag, bounds): letters}, read from the STORED columns."""
    out: dict = {}
    db.expire_all()
    for flag, bname, _i, v, obs_id in rows:
        obs = (await db.execute(select(Observation).where(Observation.id == obs_id))).scalar_one()
        assert obs.value == v and obs.user_verified is True
        out[(flag, bname)] = out.get((flag, bname), "") + _encode(flag, obs)
    return out


@contextmanager
def _client(router, prefix, profile_db, master):
    with route_client(router, prefix, profile_id=PROFILE) as client:
        async def _p():
            return profile_db

        client.app.dependency_overrides[get_profile_db_session] = _p
        use_master(client, master)
        yield client


async def _single_verify_grid(profile_db, master, flags, *, edit=False) -> dict:
    values = EDIT_VALUES if edit else GRID_VALUES
    doc_id = await _seed_doc(profile_db)
    # An edit row is seeded with a different value, so the edit is a real number change.
    rows = await _seed_grid(profile_db, doc_id, flags, values,
                            seeded_value=(lambda v: v + 1000.0) if edit else (lambda v: v))
    with _client(obs_api.router, "/observations", profile_db, master) as client:
        for *_head, v, obs_id in rows:
            resp = client.post(f"/observations/{obs_id}/verify", json={"value": v} if edit else {})
            assert resp.status_code == 200, resp.text
    return await _outcomes(profile_db, rows)


async def _verify_all_grid(profile_db, master, flags) -> dict:
    doc_id = await _seed_doc(profile_db)
    rows = await _seed_grid(profile_db, doc_id, flags, GRID_VALUES)
    with _client(docs_api.router, "/documents", profile_db, master) as client:
        resp = client.post(f"/documents/{doc_id}/verify")
        assert resp.status_code == 200, resp.text
    return await _outcomes(profile_db, rows)


def _want(table: dict, flag) -> dict:
    return {(flag, bname): letters for bname, letters in table[flag].items()}


# HC-RDM-010 -------------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("flag", GRID_FLAGS)
async def test_hc_rdm_010_plain_verify_matches_the_characterized_grid(profile_db, master, flag):
    got = await _single_verify_grid(profile_db, master, [flag])
    assert got == _want(EXPECTED_PLAIN, flag)


@pytest.mark.asyncio
@pytest.mark.parametrize("flag", GRID_FLAGS)
async def test_hc_rdm_010_value_edit_matches_the_characterized_grid(profile_db, master, flag):
    got = await _single_verify_grid(profile_db, master, [flag], edit=True)
    assert got == _want(EXPECTED_EDIT, flag)


# HC-RDM-011 -------------------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hc_rdm_011_verify_all_gives_the_plain_verify_grid_row_for_row(profile_db, master):
    got = await _verify_all_grid(profile_db, master, GRID_FLAGS)
    want = {(f, b): letters for f in GRID_FLAGS for b, letters in EXPECTED_PLAIN[f].items()}
    assert got == want


# HC-RDM-012 -------------------------------------------------------------------------------------

VALUE_OPERANDS = {"value"}
BOUND_OPERANDS = {"ref_low", "ref_high", "range_low", "range_high", "low", "high"}


def _operand_name(node: ast.AST):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _value_vs_bound_compares(tree: ast.AST) -> list[int]:
    """Line numbers of a comparison with a value-like operand beside a bound-like operand."""
    lines: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        names = [_operand_name(n) for n in [node.left, *node.comparators]]
        if any(n in VALUE_OPERANDS for n in names) and any(n in BOUND_OPERANDS for n in names):
            lines.append(node.lineno)
    return lines


def test_hc_rdm_012_the_detector_flags_value_against_bound_and_allows_bound_against_bound():
    flagged = "if observation.value < range_low:\n    pass\nelif obs.value > ref_high:\n    pass\n"
    assert _value_vs_bound_compares(ast.parse(flagged)) == [1, 3]
    allowed = "if verify_data.ref_low > verify_data.ref_high:\n    pass\n"
    assert _value_vs_bound_compares(ast.parse(allowed)) == []


@pytest.mark.parametrize("router_file", ["api/observations.py", "api/documents.py"])
def test_hc_rdm_012_no_route_compares_a_value_against_a_bound(router_file):
    path = BACKEND_DIR / router_file
    found = _value_vs_bound_compares(ast.parse(path.read_text(encoding="utf-8")))
    assert not found, (
        f"{router_file} lines {found} compare a value against a bound: "
        "the flag recalculation lives in modules/reference_range.py (recalc_verified_flag)"
    )


# HC-RDM-013 -------------------------------------------------------------------------------------

# (name, seeded flag, seeded is_abnormal, value, low, high, changed_fields the audit row names)
AUDIT_ROWS = [
    ("recalculated_to_h", "N", False, 120.0, 70.0, 100.0, ["flag", "is_abnormal"]),
    ("kept_flag", "A", True, 60.0, 70.0, 100.0, None),
    ("within_none_to_false", None, None, 85.0, 70.0, 100.0, ["is_abnormal"]),
]


@pytest.mark.asyncio
@pytest.mark.parametrize("name, flag, was, value, low, high, want_fields", AUDIT_ROWS)
async def test_hc_rdm_013_plain_verify_audit_row_names_the_changed_fields(
    profile_db, master, name, flag, was, value, low, high, want_fields
):
    import json

    doc_id = await _seed_doc(profile_db)
    obs_id = await _seed_obs(profile_db, doc_id, flag, value, low, high, is_abnormal=was)
    with _client(obs_api.router, "/observations", profile_db, master) as client:
        assert client.post(f"/observations/{obs_id}/verify", json={}).status_code == 200
    [row] = audit_rows(master)
    details = json.loads(row.details_json) if row.details_json else None
    assert (details or {}).get("changed_fields") == want_fields
