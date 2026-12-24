"""Reference-range helpers (RANGE-DOMAIN-MOVE).

The one place that reads a value against its stored reference range: which side it sits on
(`observation_range_status`), what that means for is_abnormal (`status_is_abnormal`), the words
a printed flag may carry (`NORMAL_FLAGS`), and the low-to-high pair every reader and the
store-time swap use (`ordered_range`). Moved verbatim from api/observations.py and
modules/recommend.py; api and modules both import it, so no layer edge is needed. This module
imports nothing from api.
"""

import json as _json


def ordered_range(ref_low, ref_high):
    """Return a stored reference pair low-to-high (RANGE-ORDER-BACKEND).

    Rows stored before #558 can hold a pair upside down (99/70 for a printed 99-70). Every reader
    that states a side or writes a flag reads the pair through this, so 99/70 reads as 70/99.
    Pure: nothing stored is rewritten. A pair with a missing bound, or already in order, is
    returned unchanged. Lives in modules/ so api and modules both import it without a layer edge.
    """
    if ref_low is not None and ref_high is not None and ref_low > ref_high:
        return ref_high, ref_low
    return ref_low, ref_high


def value_side(value, ref_low, ref_high):
    """Which side of a stored range a value sits on (RANGE-DOMAIN-READERS).

    Returns "below", "above" or "inside", or None when there is nothing to compare: no value,
    or neither bound. The pair is read low-to-high (ordered_range). A value equal to a bound is
    inside, a bound of 0.0 is a real bound, and low is checked first. The one place a value is
    compared against a stored bound; readers that need the ordered pair for a percent band still
    take it from ordered_range and ask this only for the side. Public by name: other modules
    import it, and test_layer_boundaries bans cross-module underscore imports.
    """
    ref_low, ref_high = ordered_range(ref_low, ref_high)
    if value is None or (ref_low is None and ref_high is None):
        return None
    if ref_low is not None and value < ref_low:
        return "below"
    if ref_high is not None and value > ref_high:
        return "above"
    return "inside"


# Words (after strip().upper()) that mean "within range". A plain Verify
# recalculates a row with a value whose stored flag is one of these, or that
# has no flag; any other stored flag is kept, even one that disagrees with
# the number. NO, FALSE and 0 are the plain negative of an `abnormal` column
# (modules/import_structured.py:115, the `abnormal` alias).
NORMAL_FLAGS = frozenset({"NORMAL", "N", "WNL", "NO", "FALSE", "0"})
_HIGH_FLAGS = frozenset({"H", "HH", "HIGH"})
_LOW_FLAGS = frozenset({"L", "LL", "LOW"})


def observation_range_status(flag, value, ref_low, ref_high, has_range_text=False) -> str:
    """Read a result from its printed flag and its numeric range (VALUE-RANGE-COMPARE).

    Returns one of: "above", "below", "within", "normal_uncompared", "disagrees", "keep".
    "disagrees" is a printed normal word against a value outside the range, or a printed
    H/L word against a value on the other side or inside: no wording is decided for it,
    so callers fall back to the stored is_abnormal. "keep" is any case this helper does
    not decide (another flag, or no flag and nothing to compare).

    A value equal to a bound is inside, a bound of 0.0 is a real bound, and low is checked
    first, as Verify and InterpretModule._classify_severity do. A stored pair whose low is above
    its high is read low-to-high (ordered_range). ref_range_text is never parsed;
    callers pass only whether it is non-blank. A printed normal word on a numeric value whose
    range exists only as text cannot be compared, and nothing says it is normal, so that
    case is "keep" (today's sentence by the stored is_abnormal), not "normal_uncompared".
    """
    place = value_side(value, ref_low, ref_high)

    if flag is None:
        return {"above": "above", "below": "below", "inside": "within"}.get(place, "keep")
    word = flag.strip().upper()
    if word in NORMAL_FLAGS:
        if place is None and value is not None and has_range_text:
            return "keep"
        return {"inside": "within", None: "normal_uncompared"}.get(place, "disagrees")
    if word in _HIGH_FLAGS:
        return "above" if place in (None, "above") else "disagrees"
    if word in _LOW_FLAGS:
        return "below" if place in (None, "below") else "disagrees"
    return "keep"


def recalc_verified_flag(flag, value, ref_low, ref_high, *, edited_with_range=False):
    """The flag and is_abnormal a Verify writes, or None to keep the row as it is.

    One recalculation for a plain Verify (Verify all, and a single Verify with no number edit) and
    for a single Verify that really changed value, ref_low or ref_high (`edited_with_range`, set
    by the route when a range exists after the edit). A plain Verify recalculates only a row with
    no flag or a normal word (NORMAL_FLAGS); any other stored flag is kept, even one that
    disagrees with the number. An edit with a range recalculates whatever the flag. A row with no
    value is always kept. Returns (flag, is_abnormal): ("L", True) below the low bound, ("H", True)
    above the high bound (the low bound is checked first; a value equal to a bound is inside),
    else (None, False). The stored pair is read low-to-high and never written back.
    """
    keeps_flag = flag is not None and flag.strip().upper() not in NORMAL_FLAGS
    if value is None or not (edited_with_range or not keeps_flag):
        return None
    low, high = ordered_range(ref_low, ref_high)
    if low is not None and value < low:
        return "L", True
    if high is not None and value > high:
        return "H", True
    return None, False


def stale_range_flag_basis(snapshot, flag, is_abnormal, value, ref_low, ref_high):
    """Was this row's flag written by the old raw recalculation? (RANGE-STALE-FLAG-REPAIR).

    Before #804 a Verify compared the value with the stored bounds raw, so a pair stored upside
    down (99/70) flagged an inside value 85 as "L" (and a value equal to the stored low as "H").
    Returns "proven", "formula_match" or None; pure, nothing is read or written. Every one of
    these must hold, and the third (the raw formula) is never skipped:
    1. value is set, ref_low and ref_high are both set and ref_low > ref_high;
    2. flag is exactly "L" or "H" and is_abnormal is True;
    3. flag is what the old raw recalculation gives: "L" below ref_low, else "H" above ref_high;
    4. the value is inside the pair read low-to-high (value_side);
    5. snapshot (original_value_json) is a JSON object.
    "proven": the snapshot has a "flag" key that is null or a NORMAL_FLAGS word, so the lab
    printed none. "formula_match": the snapshot has no "flag" key (a first Verify on older
    code), so nothing says what was printed (owner RSF-UNPROVEN-Q). A snapshot whose flag is
    any other word is a lab-printed flag and gives None, as does anything unparseable.
    """
    if value is None or ref_low is None or ref_high is None or not ref_low > ref_high:
        return None
    if flag not in ("L", "H") or is_abnormal is not True:
        return None
    if flag != ("L" if value < ref_low else "H" if value > ref_high else None):
        return None
    if value_side(value, ref_low, ref_high) != "inside":
        return None
    try:
        parsed = _json.loads(snapshot) if isinstance(snapshot, (str, bytes)) else None
    except ValueError:
        return None
    if not isinstance(parsed, dict):
        return None
    if "flag" not in parsed:
        return "formula_match"
    printed = parsed["flag"]
    if printed is None or (isinstance(printed, str) and printed.strip().upper() in NORMAL_FLAGS):
        return "proven"
    return None


def status_is_abnormal(status: str, fallback) -> bool:
    """is_abnormal for a status; "disagrees" and "keep" return the fallback (the stored value)."""
    if status in ("above", "below"):
        return True
    if status in ("within", "normal_uncompared"):
        return False
    return bool(fallback)
