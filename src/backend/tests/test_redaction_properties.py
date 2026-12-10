"""Property tests for the redaction engine (HC-RPP-001..006, AGU-PROP-REDACT).

Hypothesis tests that call ``RedactionEngine(...).redact`` at the ``strict``
policy level. They also import the private ``_RULES`` tuple (for the longest
replacement tag and the set of known rule names), so this is not public-API
only. Identifier classes asserted here are the ones
the strict rule list claims in modules/redaction.py: SSN, email, phone, DOB
(label + numeric date), numeric dates, street address (St/Ave/Blvd/Dr/Rd/Ln/
Ct/Way suffix), labelled MRN, and labelled names ("Name:", "Patient:", "Mr.",
"Dr." ... followed by at least two words). Bare, unlabelled names are NOT
claimed by the module, so no property asserts them.

Lab lines ("Hemoglobin 13.5 g/dL (12.0-16.0)") must pass through unchanged.
ISO-8601 dates (2025-05-01) are deliberately not matched by the module
(RL-REDACT-001 comment), so lab lines may carry them.

HC-RPP-006 proves each property can fail: it runs the same assertions against
deliberately broken engines (a no-op, a non-idempotent one, a lab-eater, an
unbounded-growth one).
"""

import re
import string
import sys
import time
from pathlib import Path

import pytest
from hypothesis import example, find, given, settings
from hypothesis import strategies as st
from hypothesis.errors import NoSuchExample

sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.redaction import _RULES, RedactionEngine, RedactionResult

PROP_SETTINGS = dict(derandomize=True, database=None, max_examples=200, deadline=None)

_TAG = re.compile(r"\[[A-Z-]+\]")
# Longest replacement string in the rule list: bounds how much one match can add.
_MAX_REPLACEMENT = max(len(r.replacement) for r in _RULES)
# Generous guard for the repetitive-input cases. Existing tests use < 1.0 s
# (test_redaction.py HC-REDACT-008); this is looser on purpose so a loaded
# /mnt/e box does not false-fail a linear-time rule.
_ADVERSARIAL_SECONDS = 5.0


def _strict() -> RedactionEngine:
    return RedactionEngine(policy_level="strict")


# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

_WORDS = [
    "glucose", "sample", "reviewed", "fasting", "normal", "range", "specimen",
    "report", "follow", "up", "cholesterol", "panel", "collected", "morning",
    "within", "limits", "repeat", "testing", "recommended", "results",
]
_prose = st.lists(st.sampled_from(_WORDS), min_size=0, max_size=8).map(" ".join)

_ANALYTES = [
    "Hemoglobin", "Glucose", "Sodium", "Potassium", "Creatinine", "TSH",
    "LDL Cholesterol", "ALT", "Platelets", "HbA1c", "Ferritin", "Calcium",
]
_UNITS = ["g/dL", "mg/dL", "mmol/L", "%", "U/L", "mIU/L", "ng/mL", "x10^3/uL"]
_decimal = st.builds(
    lambda a, b: f"{a}.{b}", st.integers(0, 999), st.integers(0, 9)
)
_num = st.one_of(st.integers(1, 999).map(str), _decimal)
_lab_line = st.builds(
    lambda name, val, unit, lo, hi, flag: f"{name} {val} {unit} ({lo}-{hi}){flag}",
    st.sampled_from(_ANALYTES),
    _num,
    st.sampled_from(_UNITS),
    _num,
    _num,
    st.sampled_from(["", " H", " L"]),
)
# Optionally with an ISO collection date: the module deliberately keeps these.
_lab_report = st.lists(_lab_line, min_size=1, max_size=5).map("\n".join)
_lab_report_dated = st.builds(
    lambda body, y, m, d: f"{body}\nCollected {y:04d}-{m:02d}-{d:02d}",
    _lab_report,
    st.integers(2000, 2026),
    st.integers(1, 12),
    st.integers(1, 28),
)

_digits = string.digits
_ssn = st.builds(
    lambda a, b, c: f"{a}-{b}-{c}",
    st.text(_digits, min_size=3, max_size=3),
    st.text(_digits, min_size=2, max_size=2),
    st.text(_digits, min_size=4, max_size=4),
)
_email = st.builds(
    lambda local, domain, tld: f"{local}@{domain}.{tld}",
    st.text(string.ascii_lowercase + _digits + "._%+-", min_size=3, max_size=12).filter(
        lambda s: s[0].isalnum() and s[-1].isalnum()
    ),
    st.text(string.ascii_lowercase, min_size=3, max_size=10),
    st.sampled_from(["com", "org", "net", "edu", "health"]),
)
_phone_parts = st.tuples(
    st.text(_digits, min_size=3, max_size=3),
    st.text(_digits, min_size=3, max_size=3),
    st.text(_digits, min_size=4, max_size=4),
    st.sampled_from(["-", ".", " ", ""]),
)
_phone = _phone_parts.map(lambda t: f"{t[0]}{t[3]}{t[1]}{t[3]}{t[2]}")
_dob_value = st.builds(
    lambda m, d, y, sep: f"{m}{sep}{d}{sep}{y}",
    st.integers(1, 12).map(str),
    st.integers(1, 28).map(str),
    st.integers(1930, 2024).map(str),
    st.sampled_from(["/", "-"]),
)
_mrn_value = st.text(string.ascii_uppercase + _digits, min_size=4, max_size=10)
_cap_word = st.text(string.ascii_lowercase, min_size=3, max_size=10).map(str.capitalize)
_street = st.builds(
    lambda num, words, suffix: f"{num} {' '.join(words)} {suffix}",
    st.integers(1, 99999),
    st.lists(_cap_word, min_size=1, max_size=3),
    st.sampled_from(["St", "Ave", "Blvd", "Rd", "Ln", "Ct", "Way"]),
)


# A seed is (class name, full text to embed, tokens that must be absent after).
@st.composite
def _seed(draw):
    kind = draw(st.sampled_from(["ssn", "email", "phone", "dob", "numeric_date", "mrn", "address", "name"]))
    if kind == "ssn":
        v = draw(_ssn)
        label = draw(st.sampled_from(["", "SSN ", "SSN: "]))
        return kind, f"{label}{v}", (v,)
    if kind == "email":
        v = draw(_email)
        label = draw(st.sampled_from(["", "contact ", "Email: "]))
        local, domain = v.split("@")
        return kind, f"{label}{v}", (v, local, domain, domain.split(".")[0])
    if kind == "phone":
        v = draw(_phone)
        label = draw(st.sampled_from(["", "call ", "Phone: "]))
        return kind, f"{label}{v}", (v,)
    if kind == "dob":
        v = draw(_dob_value)
        label = draw(st.sampled_from(["DOB", "DOB:", "Date of Birth:", "Birth Date", "dob"]))
        return kind, f"{label} {v}", (v,)
    if kind == "numeric_date":
        v = draw(_dob_value)
        label = draw(st.sampled_from(["", "admitted ", "seen "]))
        return kind, f"{label}{v}", (v,)
    if kind == "mrn":
        v = draw(_mrn_value)
        label = draw(st.sampled_from(["MRN", "MRN:", "MRN #", "Medical Record Number:", "mrn:", "MRN no."]))
        return kind, f"{label} {v}", (v,)
    if kind == "address":
        v = draw(_street)
        label = draw(st.sampled_from(["", "lives at ", "Address: "]))
        return kind, f"{label}{v}", (v, v.split(" ")[0] + " " + v.split(" ")[1])
    first, last = draw(_cap_word), draw(_cap_word)
    label = draw(st.sampled_from(["Name:", "Name", "Patient:", "Patient Name:", "Mr.", "Ms.", "Dr."]))
    return kind, f"{label} {first} {last}", (first, last)


_SEP = st.sampled_from([" ", "\n", ", ", "; "])


@st.composite
def _phi_document(draw):
    """Lab-report-like prose with one seeded identifier. Returns (text, kind, secrets, rest)."""
    kind, seed_text, secrets = draw(_seed())
    pre = draw(st.one_of(_prose, _lab_report))
    post = draw(st.one_of(_prose, _lab_report))
    s1, s2 = draw(_SEP), draw(st.sampled_from(["\n", ". ", "\n\n"]))
    text = f"{pre}{s1}{seed_text}{s2}{post}" if pre else f"{seed_text}{s2}{post}"
    # Text that legitimately stays: the prose around the seed plus the seed's
    # own label ("SSN:", "lives at", "Name:" ...), i.e. the seed minus its secrets.
    label = seed_text
    for secret in sorted(secrets, key=len, reverse=True):
        label = label.replace(secret, " ")
    rest = f"{pre}\n{post}\n{label}"
    return text, kind, secrets, rest


def _strip_tags(s: str) -> str:
    return _TAG.sub("", s)


# ---------------------------------------------------------------------------
# HC-RPP-001: no seeded identifier survives strict
# ---------------------------------------------------------------------------

def _check_no_seed_survives(redact, doc) -> None:
    text, kind, secrets, rest = doc
    out = _strip_tags(redact(text))
    for secret in secrets:
        # The whole token, then every alphanumeric chunk of 4+ characters in
        # it, so a partly redacted address ("4521 Oak" left behind) is a leak.
        for piece in (secret, *re.findall(r"[A-Za-z0-9]{4,}", secret)):
            if piece in rest:  # the piece also occurs in innocent text
                continue
            assert piece not in out, (kind, piece, text, out)


def _pinned(text, kind, secrets):
    """A _phi_document-shaped tuple for a fixed input (rest = text minus secrets)."""
    rest = text
    for secret in sorted(secrets, key=len, reverse=True):
        rest = rest.replace(secret, " ")
    return text, kind, secrets, rest


# The four strict-redaction gaps closed by REDACT-STRICT-GAPS (#709), pinned so
# the derandomized seed can never mask them again. Gap 2 (apostrophe name) and
# gap 3 (undashed SSN) are outside the generators, so only these examples cover
# them. Gap 1 is inside the _street/_cap_word domain. Gap 4 is HC-RPP-003c.
@settings(**PROP_SETTINGS)
@example(doc=_pinned("lives at 4521 Oak Drexel Ave", "address", ("4521 Oak Drexel Ave", "4521 Oak")))
@example(doc=_pinned("1000 Mraa St\n", "address", ("1000 Mraa St", "1000 Mraa")))
@example(doc=_pinned("Patient: Kate O'Brien", "name", ("Kate", "O'Brien")))
@example(doc=_pinned("SSN 123456789", "ssn", ("123456789",)))
@given(doc=_phi_document())
def test_hc_rpp_001_seeded_identifier_absent_after_strict(doc):
    _check_no_seed_survives(lambda t: _strict().redact(t).text, doc)


# HC-RPP-001b: the seed generator reaches every identifier class
# ---------------------------------------------------------------------------

_SEED_KINDS = ["ssn", "email", "phone", "dob", "numeric_date", "mrn", "address", "name"]


@pytest.mark.parametrize("kind", _SEED_KINDS)
def test_hc_rpp_001b_seed_generator_reaches_kind(kind):
    found = find(
        _seed(),
        lambda seed: seed[0] == kind,
        settings=settings(derandomize=True, database=None, max_examples=500, deadline=None),
    )
    assert found[0] == kind
    # the seed text really carries its secrets
    assert all(secret in found[1] for secret in found[2])


def test_hc_rpp_001c_find_raises_for_an_unreachable_kind():
    with pytest.raises(NoSuchExample):
        find(
            _seed(),
            lambda seed: seed[0] == "passport",
            settings=settings(derandomize=True, database=None, max_examples=50, deadline=None),
        )


# ---------------------------------------------------------------------------
# HC-RPP-002: idempotence at strict
# ---------------------------------------------------------------------------

_arbitrary = st.one_of(
    st.text(max_size=200),
    st.text(alphabet=string.printable, max_size=200),
    st.text(alphabet="NamePtient:#.,;()_-= \n0123456789MRNdobDOB/@aAxX[]", max_size=120),
)


def _check_idempotent(redact, text) -> None:
    once = redact(text)
    twice = redact(once)
    assert twice == once, (text, once, twice)


@settings(**PROP_SETTINGS)
@given(doc=_phi_document())
def test_hc_rpp_002a_idempotent_on_phi_text(doc):
    _check_idempotent(lambda t: _strict().redact(t).text, doc[0])


@settings(**PROP_SETTINGS)
@given(text=_arbitrary)
def test_hc_rpp_002b_idempotent_on_arbitrary_text(text):
    _check_idempotent(lambda t: _strict().redact(t).text, text)


# ---------------------------------------------------------------------------
# HC-RPP-003: lab values and units survive
# ---------------------------------------------------------------------------

def _check_labs_unchanged(redact, text) -> None:
    assert redact(text) == text, text


@settings(**PROP_SETTINGS)
@given(text=st.one_of(_lab_report, _lab_report_dated))
def test_hc_rpp_003a_phi_free_lab_report_unchanged(text):
    result = _strict().redact(text)
    assert result.text == text
    assert result.redacted_count == 0


@settings(**PROP_SETTINGS)
@given(line=_lab_line)
def test_hc_rpp_003b_single_lab_line_value_and_unit_tokens_kept(line):
    """The value+unit tokens of one line survive (checked token by token)."""
    out = _strict().redact(line).text
    for tok in re.findall(r"\d+(?:\.\d+)?|[A-Za-z%/^0-9]+/[A-Za-z0-9]+|%", line):
        assert tok in out, (line, out)


_NAME_LABELS = ["Name:", "Name", "Patient:", "Patient Name:", "Mr.", "Ms.", "Dr."]


def _check_name_does_not_eat_next_line(redact, label, first, last, line) -> None:
    out = redact(f"{label} {first} {last}\n{line}")
    assert line in out, (label, first, last, line, out)
    name_out = out.replace(line, "", 1)  # an analyte can share letters with a name
    assert first not in name_out and last not in name_out, (label, first, last, out)


@settings(**PROP_SETTINGS)
@example(label="Name:", first="Jane", last="Doe", line="Hemoglobin 13.5 g/dL (12.0-16.0)")
@example(label="Patient:", first="Jane", last="Doe", line="Hemoglobin 13.5 g/dL (12.0-16.0)")
@given(
    label=st.sampled_from(_NAME_LABELS),
    first=_cap_word,
    last=_cap_word,
    line=_lab_line,
)
def test_hc_rpp_003c_labelled_name_does_not_eat_following_lab_line(label, first, last, line):
    """A redacted name label+name must not swallow the lab line on the next line."""
    _check_name_does_not_eat_next_line(lambda t: _strict().redact(t).text, label, first, last, line)


# ---------------------------------------------------------------------------
# HC-RPP-004: bounded output size
# ---------------------------------------------------------------------------

def _check_size_bound(result: RedactionResult, text: str) -> None:
    # Per-module semantics: every match is replaced by one fixed tag of at
    # most _MAX_REPLACEMENT characters, so output <= input + tag * matches.
    assert len(result.text) <= len(text) + _MAX_REPLACEMENT * result.redacted_count, text
    assert len(result.metadata) == result.redacted_count
    if not text:
        assert result.text == "" and result.redacted_count == 0


@settings(**PROP_SETTINGS)
@given(text=st.one_of(_arbitrary, _phi_document().map(lambda d: d[0])))
def test_hc_rpp_004a_output_size_bounded(text):
    _check_size_bound(_strict().redact(text), text)


_UNITS_REPEAT = [
    "a@", "a@b.", "@", ".", "1", "12", "-", "_", " ", "(", "\n", "A.", "Name: ",
    "Patient ", "Dr. ", "MRN ", "mrn_", "dob", "dob_", "name:_", "#_", ",_",
    "12/", "1-", "1234 A ", "Mr. A ", "[NAME-REDACTED] ", "x@y.zz ",
]


@settings(**{**PROP_SETTINGS, "max_examples": 60})
@given(unit=st.sampled_from(_UNITS_REPEAT), reps=st.integers(1, 5000))
def test_hc_rpp_004b_repetitive_input_completes_and_is_bounded(unit, reps):
    """No clock here: finishing is the check (a stuck regex hangs the run);
    the fixed cases in 004c carry the one wall-clock guard."""
    text = unit * reps
    _check_size_bound(_strict().redact(text), text)


@pytest.mark.parametrize(
    "text",
    [
        "a@" * 5000,
        "1" * 20000,
        "1-" * 10000,
        "1 " * 10000,
        "a." * 10000 + "@",
        "@" + "a" * 20000,
        "Name: " * 3000,
        "mrn_" * 5000,
    ],
    ids=["a_at", "digit_run", "digit_dash", "digit_space", "dotted_local", "at_then_a", "name_label", "mrn_underscore"],
)
def test_hc_rpp_004c_fixed_adversarial_inputs_complete(text):
    start = time.perf_counter()
    result = _strict().redact(text)
    elapsed = time.perf_counter() - start
    _check_size_bound(result, text)
    assert elapsed < _ADVERSARIAL_SECONDS, elapsed


# ---------------------------------------------------------------------------
# HC-RPP-005: deterministic, metadata names only known rules
# ---------------------------------------------------------------------------

@settings(**PROP_SETTINGS)
@given(doc=_phi_document())
def test_hc_rpp_005_deterministic_and_metadata_names_known_rules(doc):
    text = doc[0]
    a, b = _strict().redact(text), _strict().redact(text)
    assert a == b
    known = {r.name for r in _RULES}
    for entry in a.metadata:
        assert entry.rule_name in known
        assert 0 <= entry.start <= entry.end


# ---------------------------------------------------------------------------
# HC-RPP-006: each property can fail (test of the tests)
# ---------------------------------------------------------------------------

def _noop(t: str) -> str:
    return t


def _non_idempotent(t: str) -> str:
    # Real redaction, then appends a marker each call: twice != once.
    return _strict().redact(t).text + "!"


def _lab_eater(t: str) -> str:
    # Real redaction, plus wrongly strips unit tokens.
    return re.sub(r"g/dL|mg/dL|mmol/L", "", _strict().redact(t).text)


def test_hc_rpp_006a_leak_property_fails_on_noop_engine():
    doc = ("SSN: 123-45-6789 glucose", "ssn", ("123-45-6789",), "glucose")
    _check_no_seed_survives(lambda t: _strict().redact(t).text, doc)  # real engine passes
    with pytest.raises(AssertionError):
        _check_no_seed_survives(_noop, doc)


def test_hc_rpp_006e_partial_address_leak_is_caught_by_chunk_check():
    text = "lives at 4521 Oak Maple Ave"
    doc = (text, "address", ("4521 Oak Maple Ave", "4521 Oak"), "lives at")
    _check_no_seed_survives(lambda t: _strict().redact(t).text, doc)  # real engine passes
    # Leaks the house number only: whole-token checks pass, the 4+ char chunk catches it.
    with pytest.raises(AssertionError):
        _check_no_seed_survives(lambda t: "lives at 4521 [ADDRESS-REDACTED]", doc)


def test_hc_rpp_006b_idempotence_property_fails_on_non_idempotent_engine():
    _check_idempotent(lambda t: _strict().redact(t).text, "SSN: 123-45-6789")
    with pytest.raises(AssertionError):
        _check_idempotent(_non_idempotent, "SSN: 123-45-6789")


def test_hc_rpp_006c_lab_property_fails_on_lab_eating_engine():
    line = "Hemoglobin 13.5 g/dL (12.0-16.0)"
    _check_labs_unchanged(lambda t: _strict().redact(t).text, line)
    with pytest.raises(AssertionError):
        _check_labs_unchanged(_lab_eater, line)


def test_hc_rpp_006d_size_property_fails_on_unbounded_growth():
    text = "SSN: 123-45-6789"
    _check_size_bound(_strict().redact(text), text)
    real = _strict().redact(text)
    grown = RedactionResult(text=real.text + "X" * 10000, redacted_count=real.redacted_count, metadata=real.metadata)
    with pytest.raises(AssertionError):
        _check_size_bound(grown, text)
