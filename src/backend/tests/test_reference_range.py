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
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
MODULE_PATH = BACKEND_DIR / "modules" / "reference_range.py"
SCAN_ROOTS = ("api", "modules", "core", "models", "monitoring", "security")

PUBLIC_NAMES = {"NORMAL_FLAGS", "observation_range_status", "ordered_range", "status_is_abnormal"}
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
