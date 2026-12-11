# REDACT-NAME-GAPS: plan for three strict name-redaction gaps

Row REDACT-NAME-GAPS. Owner answer REDACT-NAME-GAPS-Q (2026-12-10, "Plan a row, ask again (Recommended)", recorded in BATCH-1210E PR #738). `src/backend/modules/redaction.py` is ask-first (CLAUDE.md §1). This plan changes no code. Measured on `origin/main` 2193442a in a scratch worktree, which was reverted afterwards.

## 1. Problem

The Opus review of PR #707 (evidence-bundle guard) found that strict redaction leaves names visible in three shapes:

1. **A dash after the label:** `Patient - Zebediah` and `Test Patient - Zebediah`. Only `Patient Name -` is caught, at strict only, by `spaced_labelled_id`.
2. **A snake_case label with a space-led value:** `patient_name: Mary Test Patient`. `underscore_labelled_id` only matches `patient_name:_value`.
3. **A label word inside the name.** On its own, `Dr. No` and `Name: Date` are already redacted on main (`single_name_after_label`). The leak happens when the label word is the **last** word: `Patient: Jane Date` becomes `[NAME-REDACTED] Date`. `Date` is a real Marathi surname. The PR #707 guard losses such as `Test Patient: No` come from the guard's own allowlist masking, not from the engine. They belong to #707 and are out of scope here.

Callers affected, all at `strict`:
- the doctor summary (`ExportModule.redact_summary_data`, `compose_visit_prep_packet`; D3)
- the opt-in external runner (`core/external_runner.py:279`; D12, which is strict unless break-glass is on)
- `fhir_export`, `rl_dataset`, the agent `redaction_gate` and the eval scorer
- the PR #707 evidence guard, which loads `redaction.py` read-only

## 2. Per-gap rule diff

Three new rules and no changes to existing rules. The full diff is in §7.

| id | rule | where in order | levels | what it matches |
|---|---|---|---|---|
| NG-1 | `name_dash_label` | after `single_name_bare_label` | strict, standard | a bare `Patient` / `Name` / `Patient Name` label, then a dash (`-`, en dash or em dash) with a space on each side, then 1–4 **capitalised** words. Label words stop the match. `name` after a thing word (`Test Name -`) is not a label. |
| NG-2 | `name_snake_label` | after NG-1 | strict, standard | `(patient\|first\|last\|full\|given\|family\|middle\|legal\|preferred)_name`, optionally in quotes, then `:`, `=` or a spaced dash, then 1–4 words in **any** case. Label words stop the match. |
| NG-3 | `name_label_word_surname` | just before `name_guard_tail` | strict, standard | `[NAME-REDACTED]` or `[ID-REDACTED]`, then one label word that ends the field: a comma, a semicolon, a full stop, a line end or the end of the text. A label word followed by a value is still handled by `name_guard_tail`. |

The three rules share three helper strings: `_NG_STOP`, `_NG_CAP_WORD` and `_NG_ANY_WORD`. They reuse the word shape of `single_name_after_label`.

## 3. Measurements

**Recall grid.** Each case is label × name × tail.
- Names: Latin, accented (José Núñez, Zoë Brontë-Smith), Turkish, Vietnamese, Cyrillic, hyphenated, O'-prefixed, lowercase, all caps.
- Tails: none, `, seen 2024-03-01`, `.`, a next-line lab row, ` DOB 01/02/1980`.
- A case **leaks** if any name token is still visible after redaction.

Script: `/tmp/claude-1000/s/434302722758/scratchpad/ng/recall.py`.

| level | family | cases | recall on main | Diff A (NG-2+NG-3) | Diff A+B (adds NG-1) |
|---|---|---|---|---|---|
| strict | 1 dash label | 630 | 9.5% | 10.2% | **84.4%** |
| strict | 2 snake label | 630 | 0.0% | **97.9%** | 97.9% |
| strict | 3 label word in name | 480 | 31.7% | **68.5%** | 75.4% |
| standard | 1 dash label | 630 | 0.0% | 0.0% | 83.7% |
| standard | 2 snake label | 630 | 0.0% | 97.9% | 97.9% |
| standard | 3 label word in name | 480 | 26.2% | 68.3% | 75.4% |

Regressions (a case main redacts that the patch leaves visible): **0** for both diffs.

What is still visible:
- **NG-1:** lowercase names after a dash (`Patient - zebediah`). This is on purpose, see §6.
- **Family 2:** only the literal word `Patient` in the synthetic name `Mary Test Patient` when a DOB follows.
- **Family 3:** a lowercase single value (`Patient: date`), and a label-word surname followed by another label (`Jane Date DOB …`).

**False positives** on realistic text with no PHI. Script: `/tmp/claude-1000/s/434302722758/scratchpad/ng/fp.py`. The doctor summary and packet text comes from the **real builders** (`generate_doctor_summary`, `generate_questions`, `compose_visit_prep_packet`) run on synthetic fixtures. Those fixtures include tricky analytes (`Dr. Reddy Lab Control`, `No Growth`, `Name Brand Assay Index`), medicines (`MS Contin`, `Dr. Reddy's Atorvastatin`) and dash-style free text.

| corpus (strict) | size | redactions on main | Diff A | Diff A+B | lines Diff B changes |
|---|---|---|---|---|---|
| doctor summary + questions | 32 units | 2 | 2 | 3 | 1 |
| visit-prep packet | 7 sections | 4 | 4 | 10 | 6 |
| synthetic lab-report and header lines | 61 lines | 5 | 5 | 16 | 11 |
| `visit_notes_golden` (12 notes) | 152 lines | 46 | 46 | 46 | 0 |

**Diff A changes 0 lines.**

All 18 lines Diff B changes are false positives. Examples:
- `Patient - Fasting` → `[NAME-REDACTED]`
- `Name — Thyroid Stimulating Hormone` → `[NAME-REDACTED]`
- in a medication instruction, `(Patient – Titrate Per Sliding Scale)` → `([NAME-REDACTED])`
- `Name - Value` → `[NAME-REDACTED]`

Main already redacts all 18 of these lines in the same way when the dash is written as a colon (`colon.py`: 18/18). So NG-1 brings no new kind of false positive: it applies the colon rule's existing trade-off to dash text.

**Linear time.** On 20k–80k-character adversarial runs, each new rule takes ≤ 0.007 s and the full strict engine ≤ 0.041 s (`redos.py`).

**Existing suites.** The redaction, strict-gaps, property, export-redaction, questions-parity and S4 PHI-gate suites:
- main: 475 passed
- each diff applied: 474 passed, 1 failed

The one failure is HC-REDACT-021, whose pinned exemption count `C_label_word_in_name` drops from 6 to 5. NG-3 now redacts the trailing `mr` in `mr.Patient#NameJane mr.`. The rules redact more, not less, so the pin must be updated to 5. That is a tightening, not a weakened threshold.

## 4. Risks to the doctor summary and the external runner

- **Diff A (NG-2, NG-3):**
  - No measured change to any doctor-summary, packet or clinical-note text.
  - NG-2 fires only on snake_case person-name keys, so it does not touch `test_name`, `drug_name`, `analyte_name`, `display_name` or `file_name`.
  - NG-3 fires only right after an existing name tag. Its worst case is hiding one extra label word (`… Mr.`).
- **Diff B (NG-1):** this is the over-redaction the owner cares about.
  - Free text the patient types into the packet, such as reason for visit, medication instructions and quotes in care tasks, often uses `Patient - <Capitalised phrase>`.
  - NG-1 would hide that phrase from the doctor, and from the external model's prompt: fasting status, titration instructions, assessment words.
  - Real names written after a dash are probably rarer than these phrases in patient-entered text, but this was not measured on real data.
- **Both diffs** turn on at `standard` too, like every other name rule. `standard` is reached only through break-glass `non_strict` (D12).

## 5. Tests to add (`tests/test_redaction_name_gaps.py`)

| id | asserts |
|---|---|
| HC-REDACT-NG-001 | Family 2 is redacted at strict and standard: `patient_name:`, `Patient_Name:`, `first_name =`, JSON `"patient_name": "…"`, lowercase, Cyrillic, hyphenated, O'-prefixed |
| HC-REDACT-NG-002 | NG-2 near-misses stay: `test_name: Lipid Panel`, `drug_name: Metformin`, `analyte_name`, `display_name`, `file_name`; `patient_name:_doe` is still a single `[ID-REDACTED]` |
| HC-REDACT-NG-003 | Family 3 is redacted: `Patient: Jane Date`, `Dr. Anil Date.`, `Name: José Date, seen 2024-03-01` |
| HC-REDACT-NG-004 | A label-word surname followed by a value keeps the `name_guard_tail` output exactly as on main (pinned strings) |
| HC-REDACT-NG-005 | **Over-redaction guard:** the real `compose_visit_prep_packet` and `redact_summary_data` output on the §3 synthetic fixture equals main's output byte for byte (Diff A) |
| HC-REDACT-NG-006 | Linear time: 20k-run inputs for each new rule stay within the HC-REDACT-017 budget |
| HC-REDACT-NG-007 | Monotonic: over the HC-REDACT-021 corpus plus the §3 grid, nothing main redacts becomes visible |
| HC-REDACT-NG-008 | Only if Diff B is signed: Family 1 is redacted, including en/em dash, `Test Patient -`, Unicode and hyphenated names; near-misses stay (`Patient-reported`, `Patient - denies chest pain`, `Test Name - Lipid Panel`, `Analyte Name - Glucose`); NG-005's fixture is re-pinned with the reviewed dash false positives listed |
| update | `HC021_SKIPPED["C_label_word_in_name"]` changes from 6 to 5 |

## 6. Not covered, on purpose

- **Lowercase name after a dash or after a `Patient:` / `Name:` colon** (`Patient - zebediah`, `Patient: date`). Regex cannot tell these apart from prose such as `Patient - denies chest pain`.
- **A label-word surname followed by another label** (`Jane Date DOB …`). It reads the same as an empty `Date` field.
- **`Dr. - Zebediah` and other titles followed by a dash.**
- **The literal word `Patient` as part of a name** (`Patient Name: Patient Smith`).
- **The PR #707 guard's own allowlist-masking losses** (`Test Patient: No`). That fix goes in #707, not in the engine.
- **Names with no label** at all.

## 7. Diff for the owner to sign

**Recommended: Diff A only** (NG-2 and NG-3, plus the `HC021_SKIPPED` 6→5 update): 0 measured false positives and 0 regressions.

**Diff B (NG-1) needs its own owner answer.** It raises dash recall from 9.5% to 84.4% at the cost of the §4 over-redaction. Options:
- (a) Sign Diff B: the dash form matches what main already does with a colon.
- (b) Leave it out and close the dash gap only in the PR #707 guard (synthetic logs, where over-redaction costs nothing). **This is the conservative option.**

The full diff is below. Diff A is this diff without the `name_dash_label` block (the NG-1 hunk).

```diff
--- a/src/backend/modules/redaction.py
+++ b/src/backend/modules/redaction.py
@@ -58,6 +58,22 @@
 # Built-in rule definitions (consistent with extract.py regex style)
 # ---------------------------------------------------------------------------
 
+# REDACT-NAME-GAPS: pieces shared by the NG rules below. A word is a letter
+# run with optional combining marks, an optional O'/D' prefix and one hyphen
+# part, as in single_name_after_label; _NG_CAP_WORD must start with a capital.
+_NG_STOP = (
+    r"(?!(?i:mrn|medical|patient|name|id|dob|date|ssn|address|phone|dr|mr|mrs|ms)"
+    r"(?![\w\u0300-\u036f-]))"
+)
+_NG_CAP_WORD = (
+    r"(?:[^\W\d_]['\u2019])?[^\W\d_a-z\u00df-\u00f6\u00f8-\u00ff](?:[^\W\d_]|[\u0300-\u036f])+"
+    r"(?:-(?:[^\W\d_]['\u2019])?[^\W\d_](?:[^\W\d_]|[\u0300-\u036f])+)?"
+)
+_NG_ANY_WORD = (
+    r"(?:[^\W\d_]['\u2019])?[^\W\d_](?:[^\W\d_]|[\u0300-\u036f])+"
+    r"(?:-(?:[^\W\d_]['\u2019])?[^\W\d_](?:[^\W\d_]|[\u0300-\u036f])+)?"
+)
+
 _RULES: tuple[RedactionRule, ...] = (
     RedactionRule(
         name="ssn",
@@ -232,6 +248,38 @@
         replacement="[NAME-REDACTED]",
         policy_levels=frozenset({"strict", "standard"}),
     ),
+    # REDACT-NAME-GAPS NG-1 (owner REDACT-NAME-GAPS-Q, 2026-12-10): a bare
+    # "Patient" / "Name" / "Patient Name" label, then a dash with a space on
+    # each side ("-", en dash, em dash), then up to four capitalised words
+    # ("Patient - Zebediah Quockerwodger"). The spaces keep "Patient-reported"
+    # out; the capital keeps "Patient - denies chest pain" out; "name" after
+    # a thing word ("Test Name - Lipid Panel") is not a person label.
+    RedactionRule(
+        name="name_dash_label",
+        pattern=re.compile(
+            r"(?i:\b(?:patient(?:[^\S\n]+name)?|(?<!test[ \t])(?<!analyte[ \t])(?<!medication[ \t])(?<!drug[ \t])(?<!brand[ \t])(?<!generic[ \t])(?<!specimen[ \t])(?<!sample[ \t])(?<!product[ \t])(?<!panel[ \t])(?<!procedure[ \t])(?<!study[ \t])(?<!file[ \t])(?<!lab[ \t])(?<!facility[ \t])(?<!company[ \t])(?<!device[ \t])name))"
+            r"[^\S\n]+[-\u2013\u2014][^\S\n]+" + _NG_STOP + _NG_CAP_WORD
+            + r"(?:[^\S\n]+" + _NG_STOP + _NG_CAP_WORD + r"){0,3}"
+        ),
+        replacement="[NAME-REDACTED]",
+        policy_levels=frozenset({"strict", "standard"}),
+    ),
+    # REDACT-NAME-GAPS NG-2: a snake_case person-name label (patient_name,
+    # first_name, last_name, full_name, given_name, family_name, middle_name,
+    # legal_name, preferred_name), optionally quoted as in JSON, then ":", "="
+    # or a spaced dash, then up to four words in any case. The label is
+    # unambiguous, so a lowercase value is taken too. "patient_name:_doe" stays
+    # with underscore_labelled_id (the value may not start with "_").
+    RedactionRule(
+        name="name_snake_label",
+        pattern=re.compile(
+            r"(?i:(?<![^\W_])(?:patient|first|last|full|given|family|middle|legal|preferred)_name)"
+            r"[\"']?(?:[^\S\n]*[:=]|[^\S\n]+[-\u2013\u2014])[^\S\n]*[\"']?" + _NG_STOP + _NG_ANY_WORD
+            + r"(?:[^\S\n]+" + _NG_STOP + _NG_ANY_WORD + r"){0,3}"
+        ),
+        replacement="[NAME-REDACTED]",
+        policy_levels=frozenset({"strict", "standard"}),
+    ),
     RedactionRule(
         name="numeric_date",
         pattern=re.compile(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b"),
@@ -282,6 +330,21 @@
         replacement="[DATE-REDACTED]",
         policy_levels=frozenset({"strict"}),
     ),
+    # REDACT-NAME-GAPS NG-3: a label word that is the last word of a name
+    # ("Patient: Jane Date", "Dr. Anil Date"). Earlier name rules stop before a
+    # label word so they do not eat the next field; when that word ends the
+    # field (comma, semicolon, full stop, line end or text end) no field
+    # follows, so it is the surname. A label word followed by a value is left
+    # to name_guard_tail below.
+    RedactionRule(
+        name="name_label_word_surname",
+        pattern=re.compile(
+            r"\[(?:NAME|ID)-REDACTED\][^\S\n]+(?i:mrn|medical|patient|name|id|dob|date|ssn|address|phone|dr|mr|mrs|ms)"
+            r"(?![\w\u0300-\u036f-])(?=[^\S\n]*(?:[,;]|\.(?!\w)|\n|\Z))"
+        ),
+        replacement="[NAME-REDACTED]",
+        policy_levels=frozenset({"strict", "standard"}),
+    ),
     # Last on purpose: (?!\[) then defers to every other rule that hid the value.
     RedactionRule(
         name="name_guard_tail",
```

Test-file change, applies to both options:

```diff
-HC021_SKIPPED = {"A_glued_label": 24, "C_label_word_in_name": 6}
+HC021_SKIPPED = {"A_glued_label": 24, "C_label_word_in_name": 5}
```
