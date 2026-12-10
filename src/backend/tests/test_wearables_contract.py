"""WEAR-02 data contract: validate_summary (HC-WRB-201..206).

The validator proves shape, not truth, and its error strings are static codes
with a row index so a 422 body or log line never echoes a value from the file.
"""

from __future__ import annotations

import ast
import copy
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.wearables import contract  # noqa: E402
from modules.wearables.contract import MAX_ROWS, validate_summary  # noqa: E402

_ERROR_SHAPE = re.compile(r"row \d+: [a-z_]+|[a-z_]+")


def _row(**over) -> dict:
    row = {
        "source_vendor": "apple",
        "metric": "step_count",
        "local_date": "2026-07-01",
        "value": 8421,
        "unit": "count",
        "utc_offset_minutes": -420,
        "tz_changed": False,
        "n_records": 12,
        "device_class": "iphone",
        "source_name": "Phone",
        "duplicate_sources": 0,
    }
    row.update(over)
    return row


def _summary(rows=None, **over) -> dict:
    summary = {
        "schema": "hc.wearable-summary",
        "version": "1.0",
        "rows": [_row()] if rows is None else rows,
        "records_read": 12,
        "skipped": {},
    }
    summary.update(over)
    return summary


def test_hc_wrb_201_valid_one_row_per_metric_summaries_return_no_errors():
    apple = _summary(
        rows=[
            _row(metric="step_count", unit="count", value=9000),
            _row(metric="resting_heart_rate", unit="bpm", value=58.5, device_class="apple_watch"),
            _row(metric="sleep_asleep_minutes", unit="min", value=412),
        ],
        skipped={"unsupported_type": 4},
    )
    garmin = _summary(
        rows=[_row(source_vendor="garmin", device_class="garmin_device", metric="step_count")],
    )

    assert validate_summary(apple) == []
    assert validate_summary(garmin) == []


@pytest.mark.parametrize(
    ("summary", "needle"),
    [
        (_summary(rows=[_row(metric="blood_glucose")]), "metric_invalid"),
        (_summary(rows=[_row(source_vendor="fitbit")]), "source_vendor_invalid"),
        (_summary(rows=[_row(device_class="toaster")]), "device_class_invalid"),
        (_summary(rows=[_row(metric="step_count", unit="bpm")]), "unit_invalid"),
        (_summary(schema="hc.other"), "schema_invalid"),
        (_summary(version="2.0"), "version_invalid"),
    ],
)
def test_hc_wrb_202_enum_unit_and_envelope_mismatches_are_rejected(summary, needle):
    errors = validate_summary(summary)

    assert errors, "a bad summary must produce at least one error"
    assert any(needle in e for e in errors), errors


@pytest.mark.parametrize(
    "bad_date", ["2026-02-30", "2026-07-01T10:00:00", "07/01/2026", "20260701", "2026-W27-3"]
)
def test_hc_wrb_203_dates_must_be_real_plain_iso_days(bad_date):
    assert validate_summary(_summary(rows=[_row(local_date=bad_date)])) == ["row 0: local_date_invalid"]


@pytest.mark.parametrize(
    "bad_value", [float("nan"), float("inf"), float("-inf"), -1, True, False, "5", None, 10**400]
)
def test_hc_wrb_203_values_must_be_finite_non_negative_numbers(bad_value):
    assert validate_summary(_summary(rows=[_row(value=bad_value)])) == ["row 0: value_invalid"]


@pytest.mark.parametrize("ok_value", [0, 0.0, 1, 0.5, 123456789])
def test_hc_wrb_203_zero_and_large_values_are_accepted(ok_value):
    assert validate_summary(_summary(rows=[_row(value=ok_value)])) == []


@pytest.mark.parametrize(
    ("rows", "needle"),
    [
        ([_row(source_name="x" * 256)], "source_name_invalid"),
        ([_row(utc_offset_minutes=841)], "utc_offset_minutes_invalid"),
        ([_row(utc_offset_minutes=-721)], "utc_offset_minutes_invalid"),
        ([_row(n_records=0)], "n_records_invalid"),
        ([_row(tz_changed=1)], "tz_changed_invalid"),
        ([_row(duplicate_sources=-1)], "duplicate_sources_invalid"),
        ([_row(), _row(value=1)], "duplicate_key"),
    ],
)
def test_hc_wrb_204_field_bounds_and_duplicate_keys_are_rejected(rows, needle):
    errors = validate_summary(_summary(rows=rows))

    assert any(needle in e for e in errors), errors


def test_hc_wrb_204_boundary_values_are_accepted():
    row = _row(source_name="x" * 255, utc_offset_minutes=840, n_records=1)
    low = _row(metric="resting_heart_rate", unit="bpm", utc_offset_minutes=-720)

    assert validate_summary(_summary(rows=[row, low])) == []


def test_hc_wrb_204_more_than_max_rows_is_rejected_without_scanning_them():
    rows = [_row() for _ in range(MAX_ROWS + 1)]

    assert validate_summary(_summary(rows=rows)) == ["too_many_rows"]
    assert MAX_ROWS == 100_000


def test_hc_wrb_204_skipped_and_records_read_shape():
    assert validate_summary(_summary(skipped={"a": -1}))
    assert validate_summary(_summary(skipped={"a" * 65: 1}))
    assert validate_summary(_summary(skipped={"a": True}))
    assert validate_summary(_summary(skipped=[1]))
    assert validate_summary(_summary(records_read=-1))
    assert validate_summary(_summary(records_read=True))
    assert validate_summary(_summary(skipped={"a" * 64: 0})) == []


@pytest.mark.parametrize("not_a_summary", [None, [], "x", 5, {}, {"rows": "x"}, _summary(rows="x")])
def test_hc_wrb_204_non_dict_and_malformed_input_never_raises(not_a_summary):
    errors = validate_summary(not_a_summary)

    assert errors and all(_ERROR_SHAPE.fullmatch(e) for e in errors)


@pytest.mark.parametrize("bad", [["x"], {"a": 1}])
@pytest.mark.parametrize(
    "field", ["metric", "source_vendor", "device_class", "unit", "local_date"]
)
def test_hc_wrb_204_unhashable_row_values_are_errors_not_exceptions(field, bad):
    errors = validate_summary(_summary(rows=[_row(**{field: bad}), _row(**{field: bad})]))

    assert errors and all(_ERROR_SHAPE.fullmatch(e) for e in errors), errors


@pytest.mark.parametrize("bad_key", [1, None, ("a",), 1.5])
def test_hc_wrb_204_a_non_str_skipped_key_is_an_error_not_an_exception(bad_key):
    errors = validate_summary(_summary(skipped={bad_key: 1}))

    assert errors == ["skipped_invalid"]


def test_hc_wrb_204_a_non_dict_row_is_an_error_not_an_exception():
    assert validate_summary(_summary(rows=["x", None, 3])) == [
        "row 0: row_invalid",
        "row 1: row_invalid",
        "row 2: row_invalid",
    ]


def test_hc_wrb_205_errors_are_static_codes_that_never_echo_input():
    summary = _summary(
        rows=[
            _row(source_name="Jane's Apple Watch", value=-5),
            _row(source_name="Jane's Apple Watch", metric="Jane's heartbeat", local_date="Jane-05"),
        ],
        skipped={"Jane's reason": -5},
    )
    before = copy.deepcopy(summary)

    errors = validate_summary(summary)

    assert errors
    assert all(_ERROR_SHAPE.fullmatch(e) for e in errors), errors
    assert not any(s in " ".join(errors) for s in ("Jane", "Apple", "heartbeat", "-5"))
    assert summary == before, "the validator must not mutate its input"


def test_hc_wrb_206_contract_imports_only_the_standard_library():
    tree = ast.parse(Path(contract.__file__).read_text(encoding="utf-8"))
    roots = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
    }

    assert roots, "the checker found no imports, so it proves nothing"
    assert not [r for r in roots if r not in sys.stdlib_module_names], roots
    assert not any(
        isinstance(n, ast.ImportFrom) and n.level for n in ast.walk(tree)
    ), "relative imports could reach core.* or models.*"
