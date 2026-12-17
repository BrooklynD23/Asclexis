"""REDACT-NAME-GAPS Diff A: snake_case name labels (NG-2) and a label word
that is the last word of a name (NG-3) (HC-REDACT-NG-001..007).

Written first, against main: HC-REDACT-NG-001 and HC-REDACT-NG-003 fail on
main because the names stay visible; 005, 006 and 007 fail on main because the
two rules they compare against do not exist yet. 002 and 004 pin text that
must not change, so they pass before and after. Owner signature
REDACT-NG-DIFF-A-Q (2026-12-11, "Sign Diff A (Recommended)"). The dash rule
NG-1 (Diff B) is not signed and is not tested here.
"""

import asyncio
import dataclasses
import datetime as dt
import itertools
import random
import re
import time

import pytest

import modules.redaction as redaction
from modules.export import ExportModule
from modules.redaction import _RULES, RedactionEngine
from tests.test_redaction import SPACED_NEAR_SHAPES, SPACED_PHI, SPACED_PHI_VARIANTS

NG_RULES = ("name_snake_label", "name_label_word_surname")
LEVELS = ("strict", "standard")


def _redact(text: str, level: str) -> str:
    return RedactionEngine(policy_level=level).redact(text).text


def _main_rules() -> tuple:
    """The rule set of main: today's rules without the two Diff A rules.
    Fails when a Diff A rule is missing, so a comparison against this set can
    never be a comparison of main with itself."""
    names = [r.name for r in _RULES]
    assert all(n in names for n in NG_RULES), names
    return tuple(r for r in _RULES if r.name not in NG_RULES)


# ---------------------------------------------------------------------------
# HC-REDACT-NG-001: snake_case person-name labels
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "tokens", "expected"),
    [
        pytest.param("patient_name: Mary Quockerwodger", ["Mary", "Quockerwodger"], "[NAME-REDACTED]", id="patient_name"),
        pytest.param("Patient_Name: Zebediah Quockerwodger", ["Zebediah", "Quockerwodger"], "[NAME-REDACTED]", id="mixed_case_label"),
        pytest.param("first_name = Zebediah", ["Zebediah"], "[NAME-REDACTED]", id="first_name_equals"),
        pytest.param(
            '{"patient_name": "Zebediah Quockerwodger", "test_name": "Lipid Panel"}',
            ["Zebediah", "Quockerwodger"],
            '{"[NAME-REDACTED]", "test_name": "Lipid Panel"}',
            id="json",
        ),
        pytest.param("patient_name: zebediah quockerwodger", ["zebediah", "quockerwodger"], "[NAME-REDACTED]", id="lowercase"),
        pytest.param("patient_name: Иван Петров", ["Иван", "Петров"], "[NAME-REDACTED]", id="cyrillic"),
        pytest.param("full_name: Anne-Marie Lee", ["Anne", "Marie", "Lee"], "[NAME-REDACTED]", id="hyphenated"),
        pytest.param("patient_name: O'Brien Kaur", ["Brien", "Kaur"], "[NAME-REDACTED]", id="o_prefix"),
    ],
)
@pytest.mark.parametrize("level", LEVELS)
def test_hc_redact_ng_001_snake_label_names_redacted(text, tokens, expected, level):
    """HC-REDACT-NG-001: a name after a snake_case person-name label is hidden
    at strict and standard."""
    out = _redact(text, level)
    assert all(t not in out for t in tokens), out
    assert out == expected


# ---------------------------------------------------------------------------
# HC-REDACT-NG-002: NG-2 near-misses stay
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "test_name: Lipid Panel",
        "drug_name: Metformin",
        "analyte_name: Glucose",
        "display_name: Lipid Panel",
        "file_name: Lab Report",
        "mypatient_name: Lipid Panel",
    ],
)
@pytest.mark.parametrize("level", LEVELS)
def test_hc_redact_ng_002_thing_name_labels_unchanged(text, level):
    """HC-REDACT-NG-002: a snake_case label that names a thing is left alone."""
    assert _redact(text, level) == text


def test_hc_redact_ng_002_underscore_value_stays_single_id():
    """HC-REDACT-NG-002: "patient_name:_doe" stays with underscore_labelled_id
    (one [ID-REDACTED] at strict, untouched at standard)."""
    assert _redact("patient_name:_doe", "strict") == "[ID-REDACTED]"
    assert _redact("patient_name:_doe", "standard") == "patient_name:_doe"


# ---------------------------------------------------------------------------
# HC-REDACT-NG-003: a label word as the last word of a name
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param("Patient: Jane Date", "[NAME-REDACTED]", id="text_end"),
        pytest.param("Dr. Anil Date.", "[NAME-REDACTED].", id="full_stop"),
        pytest.param("Name: José Date, seen 2024-03-01", "[NAME-REDACTED], seen 2024-03-01", id="comma"),
        pytest.param("Patient: Jane Date\nGlucose 5.4 mmol/L", "[NAME-REDACTED]\nGlucose 5.4 mmol/L", id="line_end"),
        pytest.param("Mrs. Jane Id", "[NAME-REDACTED]", id="id_surname"),
    ],
)
@pytest.mark.parametrize("level", LEVELS)
def test_hc_redact_ng_003_label_word_surname_redacted(text, expected, level):
    """HC-REDACT-NG-003: "Date" / "Id" as a surname that ends the field is
    hidden at strict and standard."""
    assert _redact(text, level) == expected


# ---------------------------------------------------------------------------
# HC-REDACT-NG-004: a label word followed by a value keeps main's output
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("text", "strict", "standard"),
    [
        ("Patient: Jane Date 2024-03-01", "[NAME-REDACTED] [ID-REDACTED]", "[NAME-REDACTED] Date 2024-03-01"),
        ("Patient: Jane Date of visit", "[NAME-REDACTED] [ID-REDACTED] visit", "[NAME-REDACTED] Date of visit"),
        ("Dr. Anil Date A12345", "[NAME-REDACTED] [ID-REDACTED]", "[NAME-REDACTED] Date A12345"),
        ("Patient: Jane Id 12345", "[NAME-REDACTED] [ID-REDACTED]", "[NAME-REDACTED] Id 12345"),
        ("Patient: Jane Mrn A12345", "[NAME-REDACTED] [MRN-REDACTED]", "[NAME-REDACTED] Mrn A12345"),
        (
            "Patient: Jane Phone 555-123-4567",
            "[NAME-REDACTED] Phone [PHONE-REDACTED]",
            "[NAME-REDACTED] Phone [PHONE-REDACTED]",
        ),
        # Known gap, plan section 6: a label-word surname followed by another label.
        (
            "Patient: Jane Date DOB 01/02/1980",
            "[NAME-REDACTED] Date [DOB-REDACTED]",
            "[NAME-REDACTED] Date DOB 01/02/1980",
        ),
        ("Patient: Jane Date.5", "[NAME-REDACTED] Date.5", "[NAME-REDACTED] Date.5"),
    ],
)
def test_hc_redact_ng_004_label_word_then_value_pinned(text, strict, standard):
    """HC-REDACT-NG-004: NG-3 does not take a label word that has a value
    after it; the strings are main's output, measured before the diff."""
    assert _redact(text, "strict") == strict
    assert _redact(text, "standard") == standard


# ---------------------------------------------------------------------------
# HC-REDACT-NG-005: over-redaction guard on the real builders
# ---------------------------------------------------------------------------

_T0 = dt.datetime(2026, 3, 1, 8, 30)
_TODAY = dt.date(2026, 3, 1)
_ANALYTES = [
    ("Glucose", "5.9", "mmol/L", "H"),
    ("Hemoglobin A1c", "6.8", "%", "H"),
    ("Vitamin D, 25-Hydroxy", "18", "ng/mL", "L"),
    ("Potassium", "6.6", "mmol/L", "HH"),
    ("LDL Cholesterol", "4.2", "mmol/L", "H"),
    ("Name Brand Assay Index", "1.2", "", None),
    ("Drug Screen, Urine", "Positive", "", "A"),
    ("Dr. Reddy Lab Control", "1.0", "", None),
    ("Ms-specific Antigen", "0.3", "", None),
    ("Date of Last Dose Interval", "12", "h", None),
    ("TSH", "5.9", "mIU/L", "H"),
    ("No Growth", "0", "CFU/mL", None),
    ("Patient Temperature Corrected pH", "7.31", "", "L"),
    ("Free T4", "9", "pmol/L", "L"),
    ("eGFR", "52", "mL/min/1.73m2", "L"),
    ("Albumin/Creatinine Ratio", "45", "mg/g", "H"),
]
_MEDS = [
    ("Metformin", 500.0, "mg", "twice daily", "with meals"),
    ("MS Contin", 15, "mg", "every 12 hours", "Patient - do not crush"),
    ("Dr. Reddy's Atorvastatin", 20, "mg", "nightly", None),
    ("Lisinopril", 10, "mg", "once daily", "Name - Zestril"),
    ("Vitamin D3", 1000, "IU", "daily", None),
    ("Levothyroxine", 50, "mcg", "daily", "No food for 30 min"),
    ("Insulin Glargine", 10, "units", "bedtime", "Patient – Titrate Per Sliding Scale"),
]
_MENTIONS = [
    ("diagnosis", "Type 2 Diabetes Mellitus", "Patient - Type 2 Diabetes Mellitus, uncontrolled"),
    ("diagnosis", "Community-Acquired Pneumonia", None),
    ("medication_change", "Start Amoxicillin-Clavulanate", "Start amoxicillin-clavulanate 875 mg"),
    ("test_ordered", "Chest X-Ray", "Repeat chest x-ray in 6 weeks"),
    ("referral", "Endocrinology", "Name – Endocrinology Clinic"),
    ("diagnosis", "No Acute Distress", None),
    ("diagnosis", "Dehydration", None),
]
_TASKS = [
    ("Repeat chest x-ray", "open", "Repeat chest x-ray in 6 weeks"),
    ("Fasting lipid panel", "open", "Patient - Fasting Lipid Panel In 3 Months"),
    ("Review Medication Name - Metformin Dose", "needs_review", None),
    ("Schedule Endocrinology Consult", "open", "Name - Endocrinology"),
]


def _builder_outputs() -> dict:
    """Strict-redacted doctor summary and visit-prep packet from the real
    builders, on the synthetic fixture of plan section 3 (tricky analytes,
    medicines and dash-style free text; no PHI)."""
    export = ExportModule()
    obs = [
        dict(
            analyte_canonical=a, value=v, unit=u, flag=f, is_abnormal=bool(f),
            collected_at=_T0 - dt.timedelta(days=30 * i), ref_low=1, ref_high=5,
            user_verified=True, id=str(i),
        )
        for i, (a, v, u, f) in enumerate(_ANALYTES)
    ]
    trends = [
        dict(analyte=a, trend_direction=d, delta_percent=p)
        for a, d, p in [
            ("Glucose", "increasing", 12.5),
            ("eGFR", "decreasing", -8.0),
            ("Hemoglobin A1c", "increasing", 4.0),
            ("Name Brand Assay Index", "stable", 0),
        ]
    ]
    meds = [
        dict(name=n, dosage_amount=a, dosage_unit=u, frequency=f, instructions=i)
        for n, a, u, f, i in _MEDS
    ]
    mentions = [
        dict(entity_type=t, entity_value=v, doc_date="2026-02-14", verified_by_user=True, id=str(i), quote=q)
        for i, (t, v, q) in enumerate(_MENTIONS)
    ]
    tasks = [
        dict(id=str(i), title=t, status=s, due_date=dt.date(2026, 3, 20), source_quote=q, source_entity_id=None)
        for i, (t, s, q) in enumerate(_TASKS)
    ]
    summary = asyncio.run(
        export.generate_doctor_summary(
            "p1", obs, trends, from_date=_T0 - dt.timedelta(days=400), to_date=_T0
        )
    )
    questions = export.generate_questions(obs, trends, care_tasks=tasks, entities=mentions, today=_TODAY)
    redacted_summary = export.redact_summary_data(
        {
            "key_findings": list(summary.key_findings),
            "sections": [{"title": s.title, "content": s.content} for s in summary.sections],
            "questions": [dataclasses.asdict(q) for q in questions],
        }
    )
    packet = export.compose_visit_prep_packet(
        "p1",
        reason_for_visit=(
            "Patient - Fasting Labs Review. No significant findings on last visit.\n"
            "Name - Value table attached."
        ),
        medications=meds,
        observations=obs,
        visit_mentions=mentions,
        care_tasks=tasks,
        questions=questions,
        selected_documents=[dict(source="C:/x/Lab Report - Quest Diagnostics.pdf", collection_date=_T0)],
        include_normal_observations=True,
        today=_TODAY,
    )
    return {
        "summary": redacted_summary,
        "packet_sections": [(s.get("title"), s["content"]) for s in packet["sections"]],
    }


def test_hc_redact_ng_005_builders_output_same_as_main(monkeypatch):
    """HC-REDACT-NG-005: Diff A hides nothing new in the doctor summary or the
    visit-prep packet. The real builders give the same output with today's
    rules as with main's rule set."""
    main_rules = _main_rules()
    new = _builder_outputs()
    monkeypatch.setattr(redaction, "_RULES", main_rules)
    old = _builder_outputs()
    assert new == old
    # The fixture is not inert: strict redaction does fire on it, and the
    # builders did produce text to compare.
    assert new["summary"]["redaction_count"] > 0
    assert new["summary"]["key_findings"] and new["summary"]["questions"]
    assert len(new["packet_sections"]) >= 5
    assert any("REDACTED]" in content for _, content in new["packet_sections"])


# ---------------------------------------------------------------------------
# HC-REDACT-NG-006: the new rules are linear
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        pytest.param("patient_name:" + " " * 20000 + "!", id="snake_space_run"),
        pytest.param("patient_name" + " " * 20000 + "!", id="snake_space_run_no_colon"),
        pytest.param("patient_name: " + "ab " * 20000, id="snake_word_run"),
        pytest.param("patient_name: Jane" + "-Doe" * 20000, id="snake_hyphen_run"),
        pytest.param("patient_name: Jos" + "\u0301" * 20000, id="snake_mark_run"),
        pytest.param("patient_name " * 5000, id="snake_label_run"),
        pytest.param('"patient_name"' + '"' * 20000, id="snake_quote_run"),
        pytest.param("Patient: Jane Date" + " " * 20000 + "x", id="surname_space_run"),
        pytest.param("Patient: Jane Doe " + "date " * 20000, id="surname_label_run"),
        pytest.param("Patient: Jane Date" + "\u0301" * 20000, id="surname_mark_run"),
        pytest.param("Dr. Anil Date " * 5000, id="surname_repeat"),
    ],
)
def test_hc_redact_ng_006_new_rules_linear_time(text):
    """HC-REDACT-NG-006: 20k-run inputs for name_snake_label and
    name_label_word_surname stay within the HC-REDACT-017 budget (1 s), for
    each rule alone and for the full engine."""
    _main_rules()  # the two rules exist
    for rule in _RULES:
        if rule.name in NG_RULES:
            start = time.perf_counter()
            rule.pattern.sub("", text)
            assert time.perf_counter() - start < 1.0, rule.name
    # NG-3 reads the tags that earlier rules wrote
    tagged = text.replace("Patient: Jane", "[NAME-REDACTED]").replace("Dr. Anil", "[NAME-REDACTED]")
    ng3 = next(r for r in _RULES if r.name == "name_label_word_surname")
    start = time.perf_counter()
    ng3.pattern.sub("", tagged)
    assert time.perf_counter() - start < 1.0
    for level in LEVELS:
        start = time.perf_counter()
        _redact(text, level)
        assert time.perf_counter() - start < 1.0, level


# ---------------------------------------------------------------------------
# HC-REDACT-NG-007: monotonic against main, and the plan's recall figures
# ---------------------------------------------------------------------------

_GRID_NAMES = [
    "Zebediah", "Zebediah Quockerwodger", "Anne-Marie Lee", "José Núñez",
    "Zoë Brontë-Smith", "O'Brien Kaur", "Ölçer Yılmaz", "Nguyễn Văn An",
    "Иван Петров", "zebediah quockerwodger", "zebediah",
    "ZEBEDIAH QUOCKERWODGER", "ZEBEDIAH", "Mary Test Patient",
]
_GRID_TAILS = ["", ", seen 2024-03-01", ".", "\nGlucose 5.4 mmol/L", " DOB 01/02/1980"]
_GRID = {
    "dash_label": (
        ["Patient -", "Patient –", "Patient —", "Name -", "Patient Name -",
         "Test Patient -", "PATIENT -", "patient -", "Name –"],
        _GRID_NAMES,
    ),
    "snake_label": (
        ["patient_name:", "Patient_Name:", "PATIENT_NAME:", "first_name:",
         "last_name =", '"patient_name": "', "patient_name -", "full_name:",
         "patient_name:"],
        _GRID_NAMES,
    ),
    "label_word_name": (
        ["Patient:", "Name:", "Dr.", "Mrs.", "Patient Name:", "Patient -",
         "patient_name:", "Patient"],
        ["Jane Date", "Anil Date", "Mary Phone", "Jane Id", "Lee Ms", "No",
         "Date", "Ms", "date", "DATE", "Ana-Lu Date", "José Date"],
    ),
}
# Cases where a name token is still visible, measured with Diff A applied
# (plan section 3: recall = 1 - leaks / cases). Diff A does not close the dash
# family; that is Diff B, not signed.
_GRID_CASES = {"dash_label": 630, "snake_label": 630, "label_word_name": 480}
_GRID_LEAKS = {
    ("strict", "snake_label"): 13,
    ("strict", "label_word_name"): 151,
    ("standard", "snake_label"): 13,
    ("standard", "label_word_name"): 152,
}
_WORD = re.compile(r"\w+")


def _grid_cases(family: str) -> list[tuple[str, str]]:
    labels, names = _GRID[family]
    return [
        (f'{label}{name}"{tail}' if label.endswith('"') else f"{label} {name}{tail}", name)
        for label, name, tail in itertools.product(labels, names, _GRID_TAILS)
    ]


def _leaks(out: str, name: str) -> bool:
    visible = re.sub(r"\[[A-Z]+-REDACTED\]", " ", out)
    return any(
        re.search(r"(?<![\w-])" + re.escape(token) + r"(?![\w-])", visible)
        for token in name.split()
    )


def _hc021_corpus() -> list[str]:
    """The corpus of HC-REDACT-021 (tests/test_redaction.py), rebuilt here
    because that test builds it inline."""
    corpus = [t for t, _ in SPACED_PHI] + [v for v, _ in SPACED_PHI_VARIANTS]
    corpus += list(SPACED_NEAR_SHAPES)
    corpus += [
        "Patient Name: Jane Doe. Follow Up With Cardiology Team",
        "Patient Name: Doe. Glucose High Today Noted",
        "Patient ID:\nGlucose 96 mg/dL",
        "Name (legal): Jane Doe\nGlucose 96 mg/dL",
        "Glucose 96 mg/dL (70-99)",
        "Name (brand): Lipitor 20 mg",
        "Name (legal): Jane Doe de facto",
    ]
    rng = random.Random(20261021)
    tokens = [
        "patient", "name", "Name", "Patient", "(legal)", ":", " ", " ", "\n",
        "Jane", "Doe", "Maria", "de", "la", "van", "von", "bin", "al", "-",
        "José", "José", "́", "Núñez", ".", ",", "#", "mr.",
    ]
    corpus += [
        "".join(rng.choice(tokens) for _ in range(rng.randint(0, 14)))
        for _ in range(2000)
    ]
    return corpus


def test_hc_redact_ng_007_nothing_main_redacts_becomes_visible():
    """HC-REDACT-NG-007: over the HC-REDACT-021 corpus and the plan's recall
    grid, no word main hides is visible after Diff A, at strict and standard;
    the grid leak counts are the plan's recall figures."""
    main_rules = _main_rules()
    grid = {family: _grid_cases(family) for family in _GRID}
    assert {family: len(cases) for family, cases in grid.items()} == _GRID_CASES
    corpus = _hc021_corpus() + [text for cases in grid.values() for text, _ in cases]
    changed = 0
    for level in LEVELS:
        old_engine = RedactionEngine(policy_level=level, rules=main_rules)
        new_engine = RedactionEngine(policy_level=level)
        for text in corpus:
            old = old_engine.redact(text).text
            new = new_engine.redact(text).text
            changed += new != old
            gone = set(_WORD.findall(text)) - set(_WORD.findall(old))
            assert not gone & set(_WORD.findall(new)), (level, text, old, new)
        for family, cases in grid.items():
            for text, name in cases:
                # a name main hides stays hidden
                if not _leaks(old_engine.redact(text).text, name):
                    assert not _leaks(new_engine.redact(text).text, name), (level, text)
    assert changed > 0  # the comparison saw the new rules fire
    leaks = {
        (level, family): sum(_leaks(_redact(text, level), name) for text, name in grid[family])
        for level, family in _GRID_LEAKS
    }
    assert leaks == _GRID_LEAKS
