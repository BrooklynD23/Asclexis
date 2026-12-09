"""Wearable summary contract (WEAR-02): the shape a parser must produce.

``validate_summary`` runs before any write. It checks shape, not truth. Errors
are static codes with a row index, so a 422 body or a log line never carries a
name, number or date from the patient's file. Standard library only.
"""

import math
import re
from datetime import date

SCHEMA = "hc.wearable-summary"
VERSION = "1.0"
VENDORS = ("apple", "garmin")
METRICS = ("resting_heart_rate", "sleep_asleep_minutes", "step_count")
DEVICE_CLASSES = ("apple_watch", "iphone", "garmin_device", "other")
UNIT_FOR_METRIC = {
    "resting_heart_rate": "bpm",
    "sleep_asleep_minutes": "min",
    "step_count": "count",
}
# 3 metrics x about 33 years of days; a placeholder until the owner sizes it.
MAX_ROWS = 100_000
MAX_SOURCE_NAME = 255
MAX_SKIPPED_KEY = 64

_ISO_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _row_errors(row) -> list[str]:
    if not isinstance(row, dict):
        return ["row_invalid"]
    errors = []
    if row.get("source_vendor") not in VENDORS:
        errors.append("source_vendor_invalid")
    metric = row.get("metric")
    if metric not in METRICS:
        errors.append("metric_invalid")
    if metric in UNIT_FOR_METRIC and row.get("unit") != UNIT_FOR_METRIC[metric]:
        errors.append("unit_invalid")
    if row.get("device_class") not in DEVICE_CLASSES:
        errors.append("device_class_invalid")
    if not _valid_day(row.get("local_date")):
        errors.append("local_date_invalid")
    if not _valid_value(row.get("value")):
        errors.append("value_invalid")
    offset = row.get("utc_offset_minutes")
    if not (_is_int(offset) and -720 <= offset <= 840):
        errors.append("utc_offset_minutes_invalid")
    if not isinstance(row.get("tz_changed"), bool):
        errors.append("tz_changed_invalid")
    n_records = row.get("n_records")
    if not (_is_int(n_records) and n_records >= 1):
        errors.append("n_records_invalid")
    dup = row.get("duplicate_sources")
    if not (_is_int(dup) and dup >= 0):
        errors.append("duplicate_sources_invalid")
    name = row.get("source_name")
    if not (isinstance(name, str) and len(name) <= MAX_SOURCE_NAME):
        errors.append("source_name_invalid")
    return errors


def _valid_day(v) -> bool:
    if not (isinstance(v, str) and _ISO_DAY.fullmatch(v)):
        return False
    try:
        date.fromisoformat(v)
    except ValueError:
        return False
    return True


def _valid_value(v) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    try:
        finite = math.isfinite(v)
    except OverflowError:  # an int too large for a float
        return False
    return finite and v >= 0


def validate_summary(summary) -> list[str]:
    """Return static error codes for ``summary``; an empty list means valid."""
    if not isinstance(summary, dict):
        return ["summary_invalid"]
    errors = []
    if summary.get("schema") != SCHEMA:
        errors.append("schema_invalid")
    if summary.get("version") != VERSION:
        errors.append("version_invalid")
    read = summary.get("records_read")
    if not (_is_int(read) and read >= 0):
        errors.append("records_read_invalid")
    skipped = summary.get("skipped")
    if not (
        isinstance(skipped, dict)
        and all(
            isinstance(k, str) and len(k) <= MAX_SKIPPED_KEY and _is_int(n) and n >= 0
            for k, n in skipped.items()
        )
    ):
        errors.append("skipped_invalid")

    rows = summary.get("rows")
    if not isinstance(rows, list):
        return errors + ["rows_invalid"]
    if len(rows) > MAX_ROWS:
        return ["too_many_rows"]

    seen = set()
    for i, row in enumerate(rows):
        errors += [f"row {i}: {code}" for code in _row_errors(row)]
        if isinstance(row, dict):
            try:
                key = (row.get("source_vendor"), row.get("metric"), row.get("local_date"))
                if key in seen:
                    errors.append(f"row {i}: duplicate_key")
                seen.add(key)
            except TypeError:  # an unhashable value is already reported above
                pass
    return errors
