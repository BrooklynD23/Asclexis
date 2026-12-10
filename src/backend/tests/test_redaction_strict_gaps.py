"""REDACT-STRICT-GAPS: the four strict-redaction leaks found by AGU-PROP-REDACT
(#706) and their neighbours (HC-RSG-001..008).

Written first, against main: every leak case here fails on main. Owner
decision 2026-12-09 "Plan a fix, I sign the diff (Recommended)".
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from modules.redaction import RedactionEngine

RSQ = "\N{RIGHT SINGLE QUOTATION MARK}"


def _strict(text: str) -> str:
    return RedactionEngine(policy_level="strict").redact(text).text


def _standard(text: str) -> str:
    return RedactionEngine(policy_level="standard").redact(text).text


# ---------------------------------------------------------------------------
# HC-RSG-001: the four reproduced cases, exact strict output
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "want"),
    [
        pytest.param("lives at 4521 Oak Drexel Ave", "lives at [ADDRESS-REDACTED]", id="address_dr_word"),
        pytest.param("Patient: Kate O'Brien", "[NAME-REDACTED]", id="apostrophe_name"),
        pytest.param("SSN 123456789", "[SSN-REDACTED]", id="undashed_ssn"),
        pytest.param("Drowsy today\nGlucose 99 mg/dL", "Drowsy today\nGlucose 99 mg/dL", id="symptom_then_lab"),
    ],
)
def test_hc_rsg_001_reproduced_cases(text, want):
    assert _strict(text) == want


# ---------------------------------------------------------------------------
# HC-RSG-002: street-suffix neighbours lose house number and street words
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "1000 Mraa St",
        "4521 Oak Street",
        "88 Pine Road",
        "7 Lake Drive",
        "12 Elm Lane",
        "3 Kings Court",
        "9 Main Blvd.",
        "40 Ocean Avenue",
        "15 Sunset Boulevard",
        "2 Harbor Place",
        "6 Ridge Terrace",
        "11 Maple Circle",
        "500 Garden Parkway",
        "21 Drexel Way",
        "77 Msgr Ave",
    ],
)
def test_hc_rsg_002_street_suffixes(text):
    out = _strict(text)
    assert out.startswith("[ADDRESS-REDACTED]"), out
    assert out[len("[ADDRESS-REDACTED]"):] in ("", "."), out  # "Blvd." keeps its dot, as on main


# ---------------------------------------------------------------------------
# HC-RSG-003: apostrophe and hyphen names after a label or title
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Patient: Kate O'Brien", "Kate O'Brien"),
        (f"Name: Ana D{RSQ}Souza", f"Ana D{RSQ}Souza"),
        ("Patient: Mary-Kate O'Neil-Smith", "Mary-Kate O'Neil-Smith"),
        ("Dr. O'Brien", "O'Brien"),
        ("Mrs Patel", "Patel"),
        ("Name: Sean D'Arcy Lee", "Sean D'Arcy Lee"),
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_003_apostrophe_and_hyphen_names(engine, text, secret):
    out = engine(text)
    for word in secret.replace("'", " ").replace(RSQ, " ").replace("-", " ").split():
        if len(word) > 1:
            assert word not in out, (text, out)
    assert "[NAME-REDACTED]" in out


# ---------------------------------------------------------------------------
# HC-RSG-004: labelled undashed SSNs are redacted; bare 9-digit runs are not
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    ["SSN 123456789", "SSN: 123 45 6789", "ssn#123456789", "social security number 123456789",
     "Social Security No. 123.45.6789", "SSN:\n123456789"],
)
@pytest.mark.parametrize("level", ["strict", "standard", "minimal"])
def test_hc_rsg_004_labelled_undashed_ssn(level, text):
    out = RedactionEngine(policy_level=level).redact(text).text
    assert out == "[SSN-REDACTED]", out


@pytest.mark.parametrize(
    "text",
    [
        "Accession 123456789",
        "Specimen ID 987654321 received",
        "Lab ref 555443333",
        "Glucose 99 mg/dL accession 100200300",
        "Order 123456789 collected 2025-05-01",
    ],
)
def test_hc_rsg_004_unlabelled_nine_digit_runs_kept(text):
    assert _strict(text) == text


# ---------------------------------------------------------------------------
# HC-RSG-005: a symptom first line never costs the lab line below it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "Drowsy today\nGlucose 99 mg/dL",
        "Dry cough\nHemoglobin 13.5 g/dL (12.0-16.0)",
        "Drinking more water\nSodium 140 mmol/L (135-145)",
        "Mild nausea\nTSH 2.1 mIU/L",
        "Msk pain since Monday\nPotassium 4.1 mmol/L",
        "Drink water daily",
        "MS Contin 30 mg",
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_005_symptom_lines_unchanged(engine, text):
    assert engine(text) == text


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Name: Jane Doe\nHemoglobin 13.5 g/dL (12.0-16.0)", "[NAME-REDACTED]\nHemoglobin 13.5 g/dL (12.0-16.0)"),
        ("Patient: Jane Doe\nGlucose 99 mg/dL", "[NAME-REDACTED]\nGlucose 99 mg/dL"),
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_006_name_line_then_lab_line(engine, text, want):
    """A complete (two-word) name is hidden and the next line's analyte survives."""
    assert engine(text) == want


@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Mrs Patel\nGlucose 99 mg/dL", "Patel"),
        ("Dr Smith\nGlucose 99 mg/dL", "Smith"),
        ("Patient Name: Jane\n\nGlucose 96 mg/dL", "Jane"),
        ("Patient: Jane\nDoe DOB 01/02/1980", "Doe"),
        ("Patient: Jane\nDoe presented to clinic today with nausea", "Doe"),
        ("Name:\n\nCruz\nHbA1c 6.1", "Cruz"),
        ("Patient:\n\nKate\n\nSmith", "Kate Smith"),
        ("Name: Kate\n\nSmith\n\nGlucose 99", "Kate Smith"),
        ("Name\nDoe\nGlucose 99", "Doe"),
        ("Mr\nKate\nGlucose 99 mg/dL", "Kate"),
        ("Mr: Kate\nGlucose 99 mg/dL", "Kate"),
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_006b_single_word_name_then_next_line(engine, text, secret):
    """A one-word name keeps main's behaviour: the name is hidden, and the next
    line's first word may be hidden with it (accepted over-redaction; a regex
    cannot tell "Jane\nDoe" from "Jane\nGlucose"). Opus review round 2."""
    out = engine(text)
    for word in secret.split():
        assert word not in out, (text, out)


# ---------------------------------------------------------------------------
# HC-RSG-007: an empty label never swallows the next label's word
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Patient ID:\nName (legal): Ana Maria", "Ana Maria"),
        ("Patient ID: Patient ID:Ana-Lucia Reyes, A12345", "Ana-Lucia Reyes"),
        ("Name (legal): Maria de la Cruz Patient ID: 98765", "98765"),
        ("MRN\tName: Jane", "Jane"),
        ("Patient ID: Ilker Sahin\tA12345. Mr. Doe", "Doe"),
    ],
)
def test_hc_rsg_007_next_label_not_swallowed(text, secret):
    out = _strict(text)
    for word in secret.replace("-", " ").replace(",", " ").split():
        assert word not in out, (text, out)


# ---------------------------------------------------------------------------
# HC-RSG-008: the new shapes stay linear on long runs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "SSN" + " " * 50000 + "!",
        "patient name" + " " * 50000,
        "Mrs" + " " * 50000 + "x",
        "Name:" + " " * 50000 + "x",
        "1 " + "Oak " * 20000 + "x",
    ],
)
def test_hc_rsg_008_new_shapes_linear_time(text):
    import time

    start = time.perf_counter()
    _strict(text)
    _standard(text)
    assert time.perf_counter() - start < 2.0


# ---------------------------------------------------------------------------
# HC-RSG-009: a name wrapped onto the next line stays hidden (Opus review r1)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Patient:\nJohn\nSmith", "John Smith"),
        ("Name:\nSmith\nGlucose 99 mg/dL", "Smith"),
        ("Patient Name\nKate", "Kate"),
        ("Patient Name\nSMITH, KATE", "SMITH"),
        ("Name: Ana\nMaria Lopez", "Ana Maria Lopez"),
        ("Patient: John\nSmith", "John Smith"),
        ("Mrs Jane\nSmith", "Jane Smith"),
        ("Dr.\nKate\nSmith", "Kate Smith"),
        ("Patient: John\r\nSmith", "John Smith"),
        ("NameJane Doe", "Jane Doe"),
        ("PatientJane Doe", "Jane Doe"),
        ("DrSmith Jones", "Smith Jones"),
        ("patient nameDoe\nGlucose 99 mg/dL", "nameDoe"),
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_009_wrapped_and_glued_names_hidden(engine, text, secret):
    out = engine(text)
    for word in secret.replace(",", " ").split():
        assert word not in out, (text, out)


@pytest.mark.parametrize(
    "text",
    ["Test name: Glucose", "Medication name: Metformin", "Brand name: Tylenol",
     "Specimen name: Serum", "Analyte name: Sodium"],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_010_thing_name_fields_kept(engine, text):
    assert engine(text) == text


# ---------------------------------------------------------------------------
# HC-RSG-011: header rows with a bare label, one name, then the next field
# (Opus review round 4)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "secret"),
    [
        ("Patient Smith DOB 01/02/1980", "Smith"),
        ("Name Smith MRN A12345", "Smith"),
        ("Patient Smith\tID 4471", "Smith"),
        ("Name Doe\tPhone 555-123-4567", "Doe"),
        ("Patient Smith Address 12 Oak St", "Smith"),
        ("Patient Smith Date 2025-05-01", "Smith"),
        ("Patient Smith\nDOB 01/02/1980", "Smith"),
        ("Patient Jane Name Doe", "Jane Doe"),
        ("NameDoe\tDOB 01/02/1980", "NameDoe"),
        ("patientJane\t\tname", "patientJane"),
    ],
)
@pytest.mark.parametrize("engine", [_strict, _standard], ids=["strict", "standard"])
def test_hc_rsg_011_bare_label_header_rows(engine, text, secret):
    out = engine(text)
    for word in secret.split():
        assert word not in out, (text, out)


def test_hc_rsg_011_bare_label_keeps_lab_text():
    assert _strict("Name Glucose 99") == "Name Glucose 99"
