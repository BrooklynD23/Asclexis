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
    "stale_range_flag_basis",
    "status_is_abnormal",
    "value_side",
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


# HC-RDM-020..024 --------------------------------------------------------------------------------
# RANGE-DOMAIN-READERS: the side a value sits on (below, above, inside) is read in one place,
# modules/reference_range.py, and the severity check, the condition class and the assistant's
# own-result label ask it. 021 and 023 characterize today's behaviour (green before the edit);
# 020, 022 and 024 are the new guards (red before it). The side function is public (`value_side`)
# because test_layer_boundaries bans cross-module underscore imports; HC-RDM-001 lists it.

SIDE_CASES = [
    # (value, ref_low, ref_high, side)
    (60.0, 70.0, 100.0, "below"),
    (70.0, 70.0, 100.0, "inside"),  # equal to a bound is inside
    (85.0, 70.0, 100.0, "inside"),
    (100.0, 70.0, 100.0, "inside"),
    (120.0, 70.0, 100.0, "above"),
    (-1.0, 0.0, 10.0, "below"),  # 0.0 is a real bound, not a missing one
    (0.0, 0.0, 10.0, "inside"),
    (0.0, None, 0.0, "inside"),
    (0.1, None, 0.0, "above"),
    (-5.0, None, 0.0, "inside"),
    (1.0, 0.0, 0.0, "above"),
    (60.0, 70.0, None, "below"),  # one-sided low
    (70.0, 70.0, None, "inside"),
    (120.0, 70.0, None, "inside"),
    (120.0, None, 100.0, "above"),  # one-sided high
    (100.0, None, 100.0, "inside"),
    (60.0, None, 100.0, "inside"),
    (85.0, None, None, None),  # no pair
    (None, 70.0, 100.0, None),  # no value
    (None, None, None, None),
    (None, 70.0, None, None),
    (60.0, 100.0, 70.0, "below"),  # inverted pair (100, 70): read low-to-high
    (70.0, 100.0, 70.0, "inside"),
    (85.0, 100.0, 70.0, "inside"),
    (100.0, 100.0, 70.0, "inside"),
    (120.0, 100.0, 70.0, "above"),
]


# HC-RDM-020 -------------------------------------------------------------------------------------


@pytest.mark.parametrize("value, low, high, want", SIDE_CASES)
def test_hc_rdm_020_side_truth_table(value, low, high, want):
    import modules.reference_range as rr

    assert rr.value_side(value, low, high) == want


def test_hc_rdm_020_the_status_helper_reads_its_side_from_the_side_function(monkeypatch):
    import modules.reference_range as rr

    assert rr.observation_range_status(None, 85.0, 70.0, 100.0) == "within"
    monkeypatch.setattr(rr, "value_side", lambda *_a: "above")
    assert rr.observation_range_status(None, 85.0, 70.0, 100.0) == "above"
    monkeypatch.setattr(rr, "value_side", lambda *_a: "below")
    assert rr.observation_range_status(None, 85.0, 70.0, 100.0) == "below"


# HC-RDM-021 -------------------------------------------------------------------------------------
# Characterization over GRID_VALUES x GRID_BOUNDS, generated ONCE by running main's unmodified
# code and pasted in as literals. One string per grid value, in GRID_VALUES order
# (60, 70, 85, 100, 120, None). An "!" entry is the exception class the code raised on main:
# a value of None never reaches these readers (interpret returns early, both recommend callers
# skip it, the assistant query filters it out), so it is pinned, not endorsed.
SEVERITY_TABLE = {
    "both": ["borderline_low", "normal", "normal", "normal", "borderline_high", "normal"],
    "low": ["borderline_low", "normal", "normal", "normal", "normal", "normal"],
    "high": ["normal", "normal", "normal", "normal", "borderline_high", "normal"],
    "none": ["normal", "normal", "normal", "normal", "normal", "normal"],
    "inverted": ["borderline_low", "normal", "normal", "normal", "borderline_high", "normal"],
}
CONDITION_TABLE = {
    "both": ["borderline_low", "borderline_low", "normal", "borderline_high", "borderline_high", "!TypeError"],
    "low": ["borderline_low", "normal", "normal", "normal", "normal", "!TypeError"],
    "high": ["normal", "normal", "normal", "normal", "borderline_high", "!TypeError"],
    "none": ["normal", "normal", "normal", "normal", "normal", "normal"],
    "inverted": ["borderline_low", "borderline_low", "normal", "borderline_high", "borderline_high", "!TypeError"],
}
# The label is read from a stored row, and the assistant query keeps only rows with a value, so
# the grid has five values. "H" and "L" are the marks; "-" is a result line with no mark.
LABEL_TABLE = {
    "both": "L---H",
    "low": "L----",
    "high": "----H",
    "none": "-----",
    "inverted": "L---H",
}


def _outcome(call) -> str:
    try:
        return call()
    except Exception as exc:  # the class is the characterized outcome
        return "!" + type(exc).__name__


@pytest.mark.parametrize("bname", list(GRID_BOUNDS))
def test_hc_rdm_021_severity_matches_the_characterized_grid(bname):
    from modules.interpret import InterpretModule

    module, (low, high) = InterpretModule(), GRID_BOUNDS[bname]
    got = [_outcome(lambda v=v: module._classify_severity(v, low, high, None)) for v in GRID_VALUES]
    assert got == SEVERITY_TABLE[bname]


@pytest.mark.parametrize("bname", list(GRID_BOUNDS))
def test_hc_rdm_021_condition_class_matches_the_characterized_grid(bname):
    from modules.recommend import RecommendationEngine

    engine, (low, high) = RecommendationEngine(), GRID_BOUNDS[bname]
    got = [_outcome(lambda v=v: engine._classify_condition(v, low, high)) for v in GRID_VALUES]
    assert got == CONDITION_TABLE[bname]


async def _label_letters(request, db, profile_db, obs, values, low, high) -> str:
    """The mark the real _build_knowledge_fallback prints for each value: H, L, "-" or "x"."""
    from api.assistant import _build_knowledge_fallback

    letters = ""
    for v in values:
        obs.value, obs.ref_low, obs.ref_high = v, low, high
        await profile_db.commit()
        profile_db.expire_all()
        response = await _build_knowledge_fallback(request, PROFILE, db, profile_db)
        line = next((ln for ln in response.full_response.splitlines() if "**Your result**" in ln), None)
        letters += (
            "x" if line is None else "H" if "**[HIGH]**" in line else "L" if "**[LOW]**" in line else "-"
        )
    return letters


@pytest.mark.asyncio
async def test_hc_rdm_021_assistant_label_matches_the_characterized_grid(profile_db):
    from sqlalchemy.pool import StaticPool

    from api.assistant import ChatRequest
    from core.database import Base
    from models.knowledge_base import BiomarkerKnowledge
    from modules.knowledge_loader import get_knowledge_loader
    from scripts.seed_knowledge_base import BIOMARKER_DATA

    engine = create_async_engine("sqlite+aiosqlite://", connect_args={"check_same_thread": False},
                                 poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    master_db = AsyncSession(engine, expire_on_commit=False)
    get_knowledge_loader().clear_cache()  # the process-wide cache would hide the master DB row
    try:
        data = next(d for d in BIOMARKER_DATA if d["analyte_canonical"] == "ldl_cholesterol")
        master_db.add(BiomarkerKnowledge(id=str(uuid.uuid4()), **data))
        await master_db.commit()
        doc_id = await _seed_doc(profile_db)
        # One verified, abnormal, unflagged row: the only kind that reaches the label branch.
        obs = Observation(id=str(uuid.uuid4()), profile_id=PROFILE, doc_id=doc_id,
                          analyte_canonical="ldl_cholesterol", analyte_raw="LDL", value=85.0,
                          unit="mg/dL", ref_low=70.0, ref_high=100.0, flag=None, is_abnormal=True,
                          user_verified=True, version=1, collected_at=EARLIER)
        profile_db.add(obs)
        await profile_db.commit()
        request = ChatRequest(question="What is my LDL?")
        got = {
            bname: await _label_letters(request, master_db, profile_db, obs, GRID_VALUES[:5], low, high)
            for bname, (low, high) in GRID_BOUNDS.items()
        }
    finally:
        get_knowledge_loader().clear_cache()
        await master_db.close()
        await engine.dispose()
    assert got == LABEL_TABLE


# HC-RDM-022 -------------------------------------------------------------------------------------
# No function under api/ or modules/ (the range module apart) compares a value against a reference
# bound. A compare is flagged when one operand names a value and another names a bound: a stored
# bound name, or any local that `ordered_range(...)` was unpacked into (the assistant's label_low,
# label_high, the card's range_low, range_high, prompt_low, prompt_high). An operand's names are
# every name inside it, so `value < ref_low + range_size * 0.1` is flagged; a call's arguments are
# not looked into, except a plain `float(...)`-style cast.
#
# NOT a side check, allowed by construction: a bound against a constant (`ref_low > 0`, the
# percent-band divide guard) or a bound against a bound (`ref_low > ref_high`); neither names a value.
# Allowlisted by exact source text: the 10% borderline band of recommend._classify_condition, the
# one policy that is not "which side" (a value inside the range, near an edge).

SIDE_BOUND_NAMES = {"ref_low", "ref_high", "range_low", "range_high"}
CAST_CALLS = {"float", "int", "abs", "round"}
BAND_ALLOWLIST = {
    ("modules/recommend.py", "_classify_condition", "value < ref_low + range_size * 0.1"),
    ("modules/recommend.py", "_classify_condition", "value > ref_high - range_size * 0.1"),
}


def _operand_names(node: ast.AST) -> set[str]:
    names: set[str] = set()
    stack = [node]
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Name):
            names.add(n.id)
        elif isinstance(n, ast.Attribute):
            names.add(n.attr)
        elif isinstance(n, ast.Call):
            if isinstance(n.func, ast.Name) and n.func.id in CAST_CALLS:
                stack.extend(n.args)
            continue
        stack.extend(ast.iter_child_nodes(n) if not isinstance(n, ast.Attribute) else [])
    return names


def _side_compares(tree: ast.AST) -> list[tuple[str, int, str]]:
    """(enclosing function, line, source) of every value-against-bound compare."""
    found: list[tuple[str, int, str]] = []

    def walk(node: ast.AST, scope: str, aliases: set[str]) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            scope, aliases = node.name, set(aliases)
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            func = node.value.func
            if getattr(func, "id", getattr(func, "attr", None)) == "ordered_range":
                for target in node.targets:
                    elts = target.elts if isinstance(target, ast.Tuple) else [target]
                    aliases.update(e.id for e in elts if isinstance(e, ast.Name))
        if isinstance(node, ast.Compare):
            operands = [_operand_names(n) for n in [node.left, *node.comparators]]
            bounds = SIDE_BOUND_NAMES | aliases
            if any("value" in o for o in operands) and any(o & bounds for o in operands):
                found.append((scope, node.lineno, ast.unparse(node)))
        for child in ast.iter_child_nodes(node):
            walk(child, scope, aliases)

    walk(tree, "<module>", set())
    return found


def test_hc_rdm_022_the_detector_flags_a_side_check_and_allows_the_rest():
    flagged = (
        "def f(obs, value):\n"
        "    label_low, label_high = ordered_range(obs.ref_low, obs.ref_high)\n"
        "    if obs.value > label_high:\n        pass\n"
        "    if value < ref_low + range_size * 0.1:\n        pass\n"
        "    if float(value) <= obs.ref_low:\n        pass\n"
    )
    assert [(s, ln) for s, ln, _ in _side_compares(ast.parse(flagged))] == [("f", 3), ("f", 5), ("f", 7)]
    allowed = (
        "def f(ref_low, ref_high, value, pct):\n"
        "    if ref_low > 0 and ref_high > ref_low:\n        pass\n"
        "    if pct > 20 or range_size > 0:\n        pass\n"
        "    if obs(value) < 3 or in_kb_unit < critical_low:\n        pass\n"
        "    if label(value, ref_low) == 'x':\n        pass\n"
    )
    assert _side_compares(ast.parse(allowed)) == []


def test_hc_rdm_022_no_reader_compares_a_value_against_a_reference_bound():
    leaks = []
    for root in ("api", "modules"):
        for path in sorted((BACKEND_DIR / root).rglob("*.py")):
            if path == MODULE_PATH or "__pycache__" in path.parts:
                continue
            for scope, line, src in _side_compares(ast.parse(path.read_text(encoding="utf-8"))):
                if (_rel(path), scope, src) not in BAND_ALLOWLIST:
                    leaks.append(f"{_rel(path)}:{line} in {scope}: {src}")
    assert not leaks, (
        "these compare a value against a reference bound; the side is read in "
        "modules/reference_range.py:\n" + "\n".join(leaks)
    )


def test_hc_rdm_022_the_band_allowlist_still_matches_real_code():
    path = BACKEND_DIR / "modules" / "recommend.py"
    got = {(_rel(path), scope, src) for scope, _ln, src in _side_compares(ast.parse(path.read_text(encoding="utf-8")))}
    assert BAND_ALLOWLIST <= got, "the allowlisted band compares moved or changed: re-read them"


# HC-RDM-023 -------------------------------------------------------------------------------------


def test_hc_rdm_023_status_truth_table_holds_after_delegation():
    # The HC-VRC-001 table (tests/test_value_range_compare.py, unedited), run against the module's
    # own helper: the side now comes from the side function, the words and the mapping do not.
    import modules.reference_range as rr
    from tests.test_value_range_compare import ARGS, TABLE

    assert len(TABLE) > 100
    bad = [(f, p, want, rr.observation_range_status(f, *ARGS[p]))
           for f, p, want in TABLE if rr.observation_range_status(f, *ARGS[p]) != want]
    assert bad == []


@pytest.mark.parametrize(
    "value, low, high, want",
    [(70.0, 70.0, 100.0, "within"), (100.0, 70.0, 100.0, "within"), (-1.0, 0.0, None, "below"),
     (0.0, None, 0.0, "within"), (0.1, None, 0.0, "above"), (85.0, 100.0, 70.0, "within"),
     (60.0, 100.0, 70.0, "below"), (120.0, 100.0, 70.0, "above")],
)
def test_hc_rdm_023_bounds_zero_and_inverted_pair_keep_their_status(value, low, high, want):
    import modules.reference_range as rr

    assert rr.observation_range_status(None, value, low, high) == want


# HC-RDM-024 -------------------------------------------------------------------------------------
# The reader list (RANGE-ORDER-BACKEND Task 0, docs/plans/2026-12-18-build-later-rows-plan.md
# C1/C3/C5), re-run on the working tree: every line under api/ and modules/ that names ref_low or
# ref_high, counted per (file, innermost def or class). modules/reference_range.py is the range
# module. A new hit, or a changed count, fails: a reader that names the pair is either one of the
# kinds below, or it reads the side from the range module.
READER_KINDS = {
    "field": "a field or parameter that carries the stored pair; no side is stated",
    "payload": "passes the stored pair through to a response, export or tool row; no side is stated",
    "print": "prints the pair; no side is stated (export._ref_text, row RANGE-EXPORT-PRINT-ORDER; the interpret.py prompt template, filled ordered)",
    "store": "writes the pair at store time, ordered by ordered_range; or hands it to the row constructor",
    "parse": "reads a printed range out of text; no side is stated",
    "delegate": "hands the pair to the range module (observation_range_status, ordered_range, recalc_verified_flag)",
    "edit": "the Verify edit: bound-against-bound or writes the sent bound; recalculation is the range module's",
    "chart": "the chart's one band, picked from several rows (two reports, not one misprinted range)",
    "policy": "a policy that needs the ordered pair for its own bands; the side comes from the range module",
}
READERS = {
    ("api/assistant.py", "_build_knowledge_fallback"): (3, "delegate", "ordered_range for the printed pair; the label asks the side function"),
    ("api/documents.py", "_run_extraction_pipeline"): (3, "store", "row constructor and observation_range_status"),
    ("api/documents.py", "_run_structured_import_pipeline"): (3, "store", "row constructor and observation_range_status"),
    ("api/documents.py", "verify_document"): (3, "delegate", "original_value_json snapshot and recalc_verified_flag"),
    ("api/export.py", "_fetch_observations"): (2, "payload", "full-fidelity export (owner D3)"),
    ("api/medications.py", "CorrelatedObservation"): (2, "field", "response model"),
    ("api/medications.py", "get_medication_correlations"): (2, "payload", "response payload"),
    ("api/observations.py", "ObservationResponse"): (2, "field", "response model"),
    ("api/observations.py", "ObservationVerify"): (2, "field", "request model"),
    ("api/observations.py", "TrendPoint"): (3, "field", "response model"),
    ("api/observations.py", "TrendResponse"): (2, "field", "response model"),
    ("api/observations.py", "from_model"): (2, "payload", "ObservationResponse copy"),
    ("api/observations.py", "get_analyte_trend"): (24, "chart", "chart band and per-point pass-through; flag_range_disagree goes through observation_range_status"),
    ("api/observations.py", "list_observations"): (1, "delegate", "observation_range_status for abnormal_only"),
    ("api/observations.py", "repair_range_flags"): (4, "delegate", "SQL prefilter on the inverted pair, then stale_range_flag_basis decides"),
    ("api/observations.py", "verify_observation"): (22, "edit", "bound-against-bound guard, bound writes, recalc_verified_flag"),
    ("api/pinboards.py", "_observation_dict"): (2, "payload", "pinboard payload"),
    ("modules/agent/nodes/draft.py", "_range_sentences"): (1, "delegate", "reads the row's pair, then ordered_range and the status helper"),
    ("modules/agent/tools/query_observations.py", "ObservationRow"): (2, "field", "tool row model"),
    ("modules/agent/tools/query_observations.py", "run"): (2, "payload", "tool row"),
    ("modules/analytics.py", "TrendDataPoint"): (2, "field", "chart point model"),
    ("modules/analytics.py", "prepare_chart_data"): (5, "chart", "the latest point's band"),
    ("modules/export.py", "_ref_text"): (1, "print", "prints the stored range"),
    ("modules/export.py", "export_csv"): (2, "payload", "full-fidelity CSV (owner D3)"),
    ("modules/extract.py", "ExtractModule"): (2, "parse", "regex group names, not compares"),
    ("modules/extract.py", "ExtractedObservation"): (2, "field", "extracted row model"),
    ("modules/extract.py", "__post_init__"): (1, "store", "orders the pair at store time"),
    ("modules/extract.py", "_parse_table_row"): (6, "parse", "printed range from a table row"),
    ("modules/extract.py", "_parse_text_line"): (15, "parse", "printed range from a text line"),
    ("modules/fhir_export.py", "build_observation"): (4, "payload", "FHIR export prints what is stored"),
    ("modules/import_structured.py", "<module>"): (2, "parse", "CSV header aliases"),
    ("modules/import_structured.py", "_map_fhir_observation"): (8, "store", "FHIR range, ordered at store time"),
    ("modules/import_structured.py", "parse_lab_csv"): (5, "store", "CSV range, ordered at store time"),
    ("modules/interpret.py", "<module>"): (1, "print", "prompt template line"),
    ("modules/interpret.py", "_assemble_context"): (2, "payload", "context copy"),
    ("modules/interpret.py", "_build_llm_prompt"): (4, "delegate", "ordered prompt bounds and observation_range_status"),
    ("modules/interpret.py", "_classify_severity"): (6, "policy", "ordered_range for the 20% bands; the side from the range module"),
    ("modules/interpret.py", "_generate_interpretation"): (4, "delegate", "ordered_range, observation_range_status, no-range check"),
    ("modules/interpret.py", "_generate_panel_advice"): (2, "payload", "panel payload"),
    ("modules/interpret.py", "_saved_card_is_stale"): (3, "delegate", "observation_range_status"),
    ("modules/interpret.py", "_saved_panel_is_stale"): (1, "delegate", "observation_range_status"),
    ("modules/interpret.py", "interpret_observation"): (2, "payload", "context copy"),
    ("modules/interpret.py", "interpret_panel"): (1, "delegate", "observation_range_status"),
    ("modules/interpret.py", "interpret_with_model"): (2, "payload", "context copy"),
    ("modules/rag.py", "_get_observation_chunks"): (3, "delegate", "ordered_range for the printed pair; observation_range_status for the flag"),
    ("modules/recommend.py", "_classify_condition"): (13, "policy", "ordered_range for the percent bands and the 10% band; the side from the range module"),
    ("modules/recommend.py", "generate_panel_recommendations"): (3, "payload", "pass-through to the engine"),
    ("modules/recommend.py", "generate_recommendations"): (5, "payload", "parameters and the call to the condition class"),
    ("modules/verify.py", "<module>"): (2, "field", "editable field names"),
    ("modules/verify.py", "VerificationPayload"): (2, "field", "payload model"),
    ("modules/verify.py", "validate_edit_value"): (1, "field", "editable field names"),
}
NAMES_PAIR = re.compile(r"ref_low|ref_high")


def _pair_hits() -> dict[tuple[str, str], int]:
    hits: dict[tuple[str, str], int] = {}
    for root in ("api", "modules"):
        for path in sorted((BACKEND_DIR / root).rglob("*.py")):
            if path == MODULE_PATH or "__pycache__" in path.parts:
                continue
            source = path.read_text(encoding="utf-8")
            spans = [
                (n.lineno, n.end_lineno, n.name)
                for n in ast.walk(ast.parse(source))
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            ]
            for number, text in enumerate(source.splitlines(), 1):
                if NAMES_PAIR.search(text):
                    inside = [s for s in spans if s[0] <= number <= s[1]]
                    scope = min(inside, key=lambda s: s[1] - s[0])[2] if inside else "<module>"
                    hits[(_rel(path), scope)] = hits.get((_rel(path), scope), 0) + 1
    return hits


def test_hc_rdm_024_every_reader_that_names_the_pair_is_listed():
    assert {kind for _n, kind, _r in READERS.values()} <= set(READER_KINDS)
    assert all(reason for _n, _k, reason in READERS.values())
    got = _pair_hits()
    unlisted = sorted(set(got) - set(READERS))
    stale = sorted(set(READERS) - set(got))
    changed = sorted(k for k in set(got) & set(READERS) if got[k] != READERS[k][0])
    assert not (unlisted or stale or changed), (
        f"unlisted readers: {unlisted}; listed but gone: {stale}; "
        f"changed counts: {[(k, got[k], READERS[k][0]) for k in changed]}"
    )
