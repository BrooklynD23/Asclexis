"""HC-EVB-001..028: the evidence-bundle guard (AGU-VERIFY-BUNDLE, owner AGENTIC-UP-Q8).

A bundle is a folder under docs/evidence/ that holds a manifest.json. Bundles are committed proof that a verify
run happened, and they may come from synthetic profiles only. The guard below is a set of functions that take a
root, so the same code scans the real folder (HC-EVB-001) and the fixtures under tests/fixtures/evidence/.

Owner EVIDENCE-TEXT-ONLY (2026-12-09): a committed bundle holds text the guard scans (manifest.json, summary.json,
backend.log) and nothing else. Screenshots and recordings stay CI artifacts; any other file type is refused.

What the guard can see: the manifest, the file list, hashes, sizes, types, the patient-data gate result, the
profile names, and any person-shaped value in a text file (manifest, summary, log), found by strict redaction
(RedactionEngine from modules/redaction.py, its public class, read-only). Each line is scanned three times and a
finding from any scan counts: with every allowlisted value masked out, with only whole allowlisted values masked
out, and as written. On the line as written a finding is dropped only when nothing is left of it after the whole
allowlisted values and the label words (LABEL_WORD) are taken out: no letter and no digit. The third scan is there
because the allowlisted "Test Patient" holds the label word "Patient": masked, "Test Patient: <name>" loses its
label and looks clean. The cost: a capitalised word that is not a label word right after "Test Patient" ("Test
Patient Imported") is read as a name and refused, although every value on the line is synthetic. The guard cannot
tell it from a real name.
Strict redaction has no dash rule (owner REDACT-NG-DIFF-B-Q, "Guard only"), so the guard has its own,
dash_label_name: a capitalised name after "Patient" / "Name" / "Patient Name" / "Test Patient" and a spaced dash,
en dash or em dash ("Patient - <Name>"). It reads the masked lines (the masks right after the dash dropped), the line
as written, and a copy of the line as written with the whole allowlisted values right after the dash dropped, so a name
after an allowlisted value is found when only spaces separate them, after "Patient -" and after "Test Patient -". The
two line-as-written reads use the same filter as the third scan. It over-refuses on purpose ("Patient - Fasting" is
refused); the logs are synthetic.
What it cannot see: a bare name with no label ("Patient:", "Name:", ...) in a log, because strict redaction only
finds labelled names; a lowercase name after a dash ("Patient - zebediah"), which the guard cannot tell from
prose ("Patient - denies chest pain"); a dash form the rule does not take, each pinned in HC-EVB-028: no space
before or after the dash ("Patient -<Name>", "Patient- <Name>", "Patient—<Name>"), two hyphens, any dash
character other than "-", U+2013 and U+2014 (for example U+2010, U+2011, U+2012, U+2212), a colon before the
dash ("Patient: - <Name>"), an initial instead of a name ("Patient - J. Smith"), a quote before the name, a name
after an allowlisted value and a punctuation mark or another dash ("Patient - Test Profile, <Name>"); a name
that is itself a label word ("Dr. No", "Name: Date") when the label
it follows comes from an allowlisted value; and whether the gate result in the manifest is true; the fixtures
only prove those fields are checked.
The scanner never prints the value it found, only the file, the line and the rule, so a failing run cannot copy a
real patient value into a CI log.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import zlib
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVIDENCE_ROOT = REPO_ROOT / "docs" / "evidence"
FIX = Path(__file__).parent / "fixtures" / "evidence"
ALLOWLIST_FILE = FIX / "synthetic_allowlist.json"

FILE_CAP = 300 * 1024  # bytes, one file
BUNDLE_CAP = 2 * 1024 * 1024  # bytes, one bundle including its manifest
TEXT_NAMES = {"manifest.json", "summary.json"}
FIXED_NAMES = {"manifest.json", "summary.json"}
ALLOWED_SUFFIXES = {".log"}
# Lowercase on purpose: strict redaction reads a capitalised word after "Patient:" / "Name:" / "Dr." as a name
# (single_name_after_label, REDACT-STRICT-GAPS), so a capitalised mask would flag every allowlisted value there.
MASK = "syntheticvalue"
MANIFEST_KEYS = {"row_id", "git_sha", "mode", "phi_gate", "synthetic_profiles", "files"}
GATE_KEYS = {"pass", "hits"}
FILE_ENTRY_KEYS = {"path", "size", "sha256"}
ROW_ID = re.compile(r"[A-Z0-9][A-Z0-9-]{0,63}")
MODE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")

LOG_NAME = "backend.log"  # the one log name a bundle may hold
LOG_LINE_MAX = 1000
BASE64_RUN = re.compile(r"[A-Za-z0-9+/=_-]{200,}")
# A HAR (or any request/response capture) pasted into a log carries bodies; these keys give it away.
HAR_KEYS = re.compile(r'"(?:entries|response|content)"\s*:')
TRIM_MARKER = "[trimmed to the last 64 KB]"  # what the writer puts first when it cut the log
# A backend log line starts with an optional ISO timestamp, then a level word (uvicorn "INFO:     ", alembic
# "INFO  [name] ", logging.basicConfig "INFO:name:"; alembic cuts WARNING to WARNI). No other shape is accepted.
LOG_PREFIX = re.compile(
    r"^(?:\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d{1,6})?(?:Z|[+-]\d{2}:?\d{2})?[ \t]+)?"
    r"(?:DEBUG|INFO|WARN(?:ING|I)?|ERROR|CRIT(?:ICAL|I)?)(?::|[ \t])"
)
JSON_PAIR = re.compile(r'"\s*:')
SUMMARY_CAP = 16 * 1024
SUMMARY_KEYS = ("row_id", "mode", "git_sha", "results", "counts")
RESULT_KEYS = ("name", "status", "duration_ms")
COUNT_KEYS = ("passed", "failed", "skipped", "total")
RESULT_STATUS = {"pass", "fail", "skipped"}
LONG_DIGITS = re.compile(r"\d{6,}")
RESULT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.:/()\-]{0,119}")


@lru_cache(maxsize=1)
def _engine():
    """Strict redaction through RedactionEngine, the module's public class, read-only.

    The module is loaded from its file, not as `modules.redaction`: the `modules` package imports the whole
    backend (fastapi and more), and the writer must run this guard with a bare python3. redaction.py itself
    imports only the standard library, so this works anywhere and never touches the engine's rules.
    """
    import importlib.util

    name = "_evidence_guard_redaction"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / "modules" / "redaction.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module  # dataclasses look their module up here
        spec.loader.exec_module(module)
    return sys.modules[name].RedactionEngine(policy_level="strict")


# --------------------------------------------------------------------------------------
# The guard
# --------------------------------------------------------------------------------------


def load_allowlist(path: Path = ALLOWLIST_FILE) -> dict[str, list[str]]:
    entries = json.loads(path.read_text(encoding="utf-8"))["values"]
    return {
        "values": [e["value"] for e in entries],
        "profile_names": [e["value"] for e in entries if e["kind"] == "profile_name"],
    }


# The words strict redaction's labels are made of. On the line as written a finding may hold these, allowlisted
# values and punctuation, and nothing else. "_" separates words here, as in "patient_name:".
LABEL_WORD = re.compile(
    r"(?i)(?<![^\W_])(?:patient|name|id|dr|mrs?|ms|dob|date|of|birth|birthdate|mrn|medical|record|number|no|ssn"
    r"|social|security)(?![^\W_])"
)
LETTER_OR_DIGIT = re.compile(r"[^\W_]")

# Guard-local dash rule (REDACT-DASH-GUARD, owner REDACT-NG-DIFF-B-Q "Guard only": strict redaction gets no dash
# rule, so the guard has one). Ported from the NG-1 pattern in docs/plans/2026-12-11-redact-name-gaps-plan.md
# section 7: a "Patient" / "Name" / "Patient Name" label ("name" not after a thing word: "Test Name -" is a
# column), a spaced "-", en dash or em dash, then 1 to 4 capitalised words; a label word stops the match.
# Lowercase after the dash ("Patient - denies chest pain") is not caught, on purpose. The thing words are
# word-bounded here, unlike the plan's pattern: "Profile Name -" ends in "file" but is not "File Name -".
# Every part is bounded or flat, so the scan is linear in the line.
DASH_RULE = "dash_label_name"
_DASH_STOP = (
    r"(?!(?i:mrn|medical|patient|name|id|dob|date|ssn|address|phone|dr|mr|mrs|ms)(?![\w\u0300-\u036f-]))"
)
_DASH_CAP_WORD = (
    r"(?:[^\W\d_]['\u2019])?[^\W\d_a-z\u00df-\u00f6\u00f8-\u00ff](?:[^\W\d_]|[\u0300-\u036f])+"
    r"(?:-(?:[^\W\d_]['\u2019])?[^\W\d_](?:[^\W\d_]|[\u0300-\u036f])+)?"
)
_DASH_THING_WORDS = (
    "test", "analyte", "medication", "drug", "brand", "generic", "specimen", "sample", "product", "panel",
    "procedure", "study", "file", "lab", "facility", "company", "device",
)
DASH_LABEL_NAME = re.compile(
    r"(?i:\b(?:patient(?:[^\S\n]+name)?|" + "".join(rf"(?<!\b{word}[ \t])" for word in _DASH_THING_WORDS) + "name))"
    r"[^\S\n]+[-\u2013\u2014][^\S\n]+" + _DASH_STOP + _DASH_CAP_WORD
    + r"(?:[^\S\n]+" + _DASH_STOP + _DASH_CAP_WORD + r"){0,3}"
)
_MASKS_AFTER_DASH = re.compile(r"([-\u2013\u2014][^\S\n]+)(?:" + re.escape(MASK) + r"[^\S\n]*)+")


def _strict_finding_spans(line: str) -> list[tuple[str, int, int]]:
    """(rule name, start, end) for each strict finding in `line`; start and end are positions in `line`.

    The engine applies its rules one after another, each to the text the earlier rules already rewrote, so a
    later rule's positions are not positions in `line`. `starts` and `ends` carry them back: one entry per
    character of the current text, and every character of a replacement tag gets the span of the text it replaced.
    """
    starts = list(range(len(line)))
    ends = list(range(1, len(line) + 1))
    found: list[tuple[str, int, int]] = []
    rule, pending = None, []
    for entry in _engine().redact(line).metadata:
        if entry.rule_name != rule:  # a new rule reads the text with the last rule's replacements made
            for at, stop, size, start, end in reversed(pending):
                starts[at:stop] = [start] * size
                ends[at:stop] = [end] * size
            rule, pending = entry.rule_name, []
        start, end = starts[entry.start], ends[entry.end - 1]
        found.append((rule, start, end))
        pending.append((entry.start, entry.end, entry.replacement_length, start, end))
    return found


def person_shaped_findings(text: str, allowed_values: list[str]) -> list[str]:
    """Rule names (with line number) strict redaction finds that the synthetic allowlist does not account for.

    Each line is scanned alone so a match cannot run across lines. The value itself is never returned.
    """
    ordered = sorted(allowed_values, key=len, reverse=True)
    whole_value = [re.compile(rf"(?<![\w-]){re.escape(value)}(?![\w-])") for value in ordered]
    # A dash and the whole allowlisted values right after it, repeated; each repeat takes one whole value, so the
    # scan stays linear in the line.
    dash_values = (
        re.compile(
            r"([-\u2013\u2014][^\S\n]+)(?:(?<![\w-])(?:" + "|".join(re.escape(v) for v in ordered if v)
            + r")(?![\w-])[^\S\n]*)+"
        )
        if any(ordered)
        else None
    )
    findings: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        # Two maskings, findings from both: every occurrence, and whole occurrences only (a value glued or
        # hyphenated onto another word then stays in place, so the name it is joined to is scanned with it).
        plain = whole = line
        for value, pattern in zip(ordered, whole_value):
            plain = plain.replace(value, MASK)
            whole = pattern.sub(MASK, whole)
        rules = {entry.rule_name for masked in {plain, whole} for entry in _engine().redact(masked).metadata}
        # The masks right after the dash are dropped first: a lowercase mask there would stop the capitalised-word
        # rule before it reaches a name that follows an allowlisted value ("Patient - Test Profile <name>"). Masks
        # before the dash stay, so "Patient Test Profile - Saved" does not put the label next to the dash.
        rules.update(
            DASH_RULE
            for masked in {plain, whole}
            if DASH_LABEL_NAME.search(_MASKS_AFTER_DASH.sub(r"\1", masked))
        )
        # Third scan, the line as written: masking "Test Patient" also removes the label word "Patient", so
        # "Test Patient: <name>" is clean once masked. A finding here is dropped only when nothing is left of it
        # after the whole allowlisted values and the label words are taken out: no letter and no digit.
        allowed_at = {i for pattern in whole_value for match in pattern.finditer(line) for i in range(*match.span())}
        for rule, start, end in _strict_finding_spans(line):
            rest = "".join(" " if i in allowed_at else line[i] for i in range(start, end))
            if LETTER_OR_DIGIT.search(LABEL_WORD.sub(" ", rest)):
                rules.add(rule)
        # The dash rule reads the line as written too ("Test Patient - <name>" loses its label once masked), with
        # the same filter: a match that holds nothing but whole allowlisted values and label words is dropped.
        # The second copy of the line has the whole allowlisted values right after a dash dropped, so a name after
        # them is next to the label ("Test Patient - Playwright E2E Profile <name>"): on the line as written the
        # 4-word cap or the digit in "E2E" stops the scan inside the allowlisted words. Values and masks before
        # the dash stay.
        copies = [line]
        if dash_values:
            copies.append(dash_values.sub(r"\1", line))
        for text_copy in copies:
            copy_allowed_at = (
                allowed_at
                if text_copy is line
                else {i for pattern in whole_value for match in pattern.finditer(text_copy) for i in range(*match.span())}
            )
            for match in DASH_LABEL_NAME.finditer(text_copy):
                rest = "".join(" " if i in copy_allowed_at else text_copy[i] for i in range(*match.span()))
                if LETTER_OR_DIGIT.search(LABEL_WORD.sub(" ", rest)):
                    rules.add(DASH_RULE)
        if rules:
            findings.append(f"line {number}: {', '.join(sorted(rules))}")
    return findings


def _json_strings(node: object) -> list[str]:
    if isinstance(node, str):
        return [node]
    if isinstance(node, list):
        return [s for item in node for s in _json_strings(item)]
    if isinstance(node, dict):
        return [s for k, v in node.items() for s in [str(k), *_json_strings(v)]]
    return []


def _scan_text_file(path: Path, rel: str, allowed_values: list[str]) -> list[str]:
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return [f"{rel}: text file is not valid UTF-8; evidence text must be plain UTF-8 (binary can hide data)."]
    texts = [text]
    if path.suffix == ".json":
        try:
            texts.extend(_json_strings(json.loads(text)))
        except ValueError:
            return [f"{rel}: not valid JSON."]
    problems: list[str] = []
    seen: set[str] = set()
    for chunk in texts:
        for finding in person_shaped_findings(chunk, allowed_values):
            if finding in seen:
                continue
            seen.add(finding)
            problems.append(
                f"{rel}: person-shaped value outside the synthetic allowlist ({finding}). Evidence may hold "
                "synthetic fixture values only. Regenerate the bundle from a synthetic profile; do not add the "
                "value to synthetic_allowlist.json unless an e2e seed file creates it."
            )
    return problems


def _symlink_problem(label: str) -> str:
    return (
        f"{label}: symlinks are not allowed under the evidence folder (a link can point at a file outside the "
        "bundle and carry it in). Copy the file into the bundle instead."
    )


def _log_line_problems(label: str, text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    problems = []
    for number, line in enumerate(lines, start=1):
        if number == 1 and line == TRIM_MARKER:
            continue
        if not LOG_PREFIX.match(line) or JSON_PAIR.search(line) or len(line) > LOG_LINE_MAX or BASE64_RUN.search(line):
            problems.append(
                f"{label}: line {number} is not a backend log line (it must start with a level word such as INFO, "
                f"optionally after an ISO timestamp, hold no JSON, be at most {LOG_LINE_MAX} characters and hold no "
                "run of 200 or more base64-like characters). Blank lines, JSON, tracebacks, free text and encoded "
                "blobs (an image or a file) are refused because they can carry values the scan cannot name. Keep "
                "backend log lines only."
            )
            break  # one is enough; the line number says where to look
    return problems


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _summary_problems(label: str, data: bytes) -> list[str]:
    problems = []
    if len(data) > SUMMARY_CAP:
        problems.append(f"{label}: {len(data)} bytes is over the {SUMMARY_CAP}-byte summary cap. Keep results and counts only.")
    text = data.decode("utf-8", errors="replace")
    if HAR_KEYS.search(text):
        problems.append(
            f"{label}: looks like a request/response capture (it has an \"entries\", \"response\" or \"content\" "
            "key). A HAR carries full response bodies and stays a CI artifact."
        )
    try:
        doc = json.loads(text)
    except ValueError:
        return problems + [f"{label}: not valid JSON."]
    if not isinstance(doc, dict):
        return problems + [f"{label}: summary.json must be a JSON object."]
    schema = "Fixed schema: row_id, mode, git_sha, results[{name,status,duration_ms}], counts."
    for key in doc:
        if key not in SUMMARY_KEYS:
            problems.append(f"{label}: unknown top-level key '{key}'. {schema} Do not add free-form fields.")
    for key in SUMMARY_KEYS:
        if key not in doc:
            problems.append(f"{label}: missing top-level key '{key}'. {schema}")
    if not ROW_ID.fullmatch(str(doc.get("row_id", ""))):
        problems.append(f"{label}: row_id must be a row id such as AGU-VERIFY-BUNDLE.")
    if not MODE.fullmatch(str(doc.get("mode", ""))):
        problems.append(f"{label}: mode must be a short lowercase word.")
    if not re.fullmatch(r"[0-9a-f]{7,40}", str(doc.get("git_sha", ""))):
        problems.append(f"{label}: git_sha must be 7 to 40 lowercase hex characters.")
    results = doc.get("results")
    if "results" in doc and not isinstance(results, list):
        problems.append(f"{label}: results must be a list.")
    for i, row in enumerate(results if isinstance(results, list) else []):
        if not isinstance(row, dict):
            problems.append(f"{label}: results[{i}] must be an object.")
            continue
        for key in row:
            if key not in RESULT_KEYS:
                problems.append(f"{label}: results[{i}] has unknown key '{key}'. Allowed: name, status, duration_ms.")
        name = row.get("name")
        if not isinstance(name, str) or not RESULT_NAME.fullmatch(name) or LONG_DIGITS.search(name):
            problems.append(
                f"{label}: results[{i}].name must be 1 to 120 plain characters (letters, digits, space and _ . : / ( ) -) "
                "with no run of 6 or more digits (an id, SSN or phone number)."
            )
        if row.get("status") not in RESULT_STATUS:
            problems.append(f"{label}: results[{i}].status must be one of {sorted(RESULT_STATUS)}.")
        duration = row.get("duration_ms")
        if not (_is_int(duration) or isinstance(duration, float)) or isinstance(duration, bool) or duration < 0:
            problems.append(f"{label}: results[{i}].duration_ms must be a non-negative number.")
    counts = doc.get("counts")
    if "counts" in doc and not isinstance(counts, dict):
        problems.append(f"{label}: counts must be an object.")
    for key, value in (counts if isinstance(counts, dict) else {}).items():
        if key not in COUNT_KEYS:
            problems.append(f"{label}: counts has unknown key '{key}'. Allowed: {', '.join(COUNT_KEYS)}.")
        elif not _is_int(value) or value < 0:
            problems.append(f"{label}: counts.{key} must be a non-negative integer.")
    return problems


def _har_problem(label: str, text: str) -> str | None:
    looks_like_json = False
    try:
        json.loads(text)
        looks_like_json = True
    except ValueError:
        pass
    if looks_like_json or HAR_KEYS.search(text):
        return (
            f"{label}: looks like a request/response capture (it parses as JSON, or has an \"entries\", "
            "\"response\" or \"content\" key). A HAR carries full response bodies and stays a CI artifact; "
            "keep backend log lines only."
        )
    return None


def _bundle_dirs(root: Path) -> list[Path]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        if "manifest.json" in filenames:
            found.append(Path(dirpath))
    return found


def _owner(path: Path, bundles: list[Path]) -> Path | None:
    owners = [b for b in bundles if b in path.parents]
    return max(owners, key=lambda b: len(b.parts)) if owners else None


def _check_manifest_shape(manifest: object, rel: str, allowlist: dict[str, list[str]]) -> list[str]:
    if not isinstance(manifest, dict):
        return [f"{rel}: manifest.json must be a JSON object."]
    problems = []
    missing = sorted(MANIFEST_KEYS - manifest.keys())
    if missing:
        problems.append(f"{rel}: manifest.json is missing {missing}.")
    for key in manifest:
        if key not in MANIFEST_KEYS:
            problems.append(
                f"{rel}: manifest.json has unknown top-level key '{key}'. Fixed schema: "
                f"{', '.join(sorted(MANIFEST_KEYS))}. Do not add free-form fields."
            )
    if "row_id" in manifest and not ROW_ID.fullmatch(str(manifest["row_id"])):
        problems.append(f"{rel}: manifest.json row_id must be a row id such as AGU-VERIFY-BUNDLE.")
    if "mode" in manifest and not MODE.fullmatch(str(manifest["mode"])):
        problems.append(f"{rel}: manifest.json mode must be a short lowercase word.")
    gate = manifest.get("phi_gate")
    if not isinstance(gate, dict) or "pass" not in gate:
        problems.append(
            f"{rel}: manifest.json has no phi_gate result. Every bundle records the patient-data gate that "
            "ran before the run; without it nothing shows the run started from a clean worktree."
        )
    elif not isinstance(gate.get("hits"), list):
        problems.append(f"{rel}: phi_gate.hits must be a list.")
    elif gate.get("pass") is not True or gate.get("hits"):
        problems.append(
            f"{rel}: phi_gate.pass is not true (or hits is not empty). The run happened in a worktree that held "
            "patient data or a database file. Delete this bundle, run the verify CLI from a fresh source-only "
            "worktree, and do not edit the gate result by hand."
        )
    if isinstance(gate, dict):
        for key in gate:
            if key not in GATE_KEYS:
                problems.append(f"{rel}: phi_gate has unknown key '{key}'. Allowed: pass, hits.")
    profiles = manifest.get("synthetic_profiles")
    if not isinstance(profiles, list) or not profiles:
        problems.append(f"{rel}: synthetic_profiles must be a non-empty list of profile names.")
    else:
        for name in profiles:
            if name not in allowlist["profile_names"]:
                problems.append(
                    f"{rel}: profile '{name}' is not a synthetic profile (not a profile_name entry in "
                    "synthetic_allowlist.json). Evidence may come from synthetic profiles only."
                )
    if not isinstance(manifest.get("files"), list):
        problems.append(f"{rel}: manifest.json 'files' must be a list of {{path, size, sha256}}.")
    for i, entry in enumerate(manifest["files"] if isinstance(manifest.get("files"), list) else []):
        if not isinstance(entry, dict):
            problems.append(f"{rel}: files[{i}] must be an object.")
            continue
        for key in entry:
            if key not in FILE_ENTRY_KEYS:
                problems.append(f"{rel}: files[{i}] has unknown key '{key}'. Allowed: path, size, sha256.")
        if not _is_int(entry.get("size")) or entry["size"] < 0:
            problems.append(f"{rel}: files[{i}].size must be an integer.")
        if not (isinstance(entry.get("sha256"), str) and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            problems.append(f"{rel}: files[{i}].sha256 must be 64 lowercase hex characters.")
    sha = manifest.get("git_sha")
    if "git_sha" in manifest and not (isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{7,40}", sha)):
        problems.append(f"{rel}: git_sha must be 7 to 40 lowercase hex characters.")
    return problems


def check_bundle(bundle: Path, root: Path, allowlist: dict[str, list[str]]) -> list[str]:
    rel_bundle = bundle.relative_to(root).as_posix() or "."
    manifest_path = bundle / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [f"{rel_bundle}: no manifest.json, so this is not a bundle. Evidence is written only by writeBundle."]
    except (ValueError, UnicodeDecodeError):
        return [f"{rel_bundle}/manifest.json: not valid JSON."]
    problems = _check_manifest_shape(manifest, rel_bundle, allowlist)

    on_disk: dict[str, Path] = {}
    for dirpath, dirnames, filenames in os.walk(bundle, followlinks=False):
        for name in dirnames:
            if (Path(dirpath) / name).is_symlink():
                problems.append(_symlink_problem(f"{rel_bundle}/{(Path(dirpath) / name).relative_to(bundle).as_posix()}"))
        for name in filenames:
            path = Path(dirpath) / name
            on_disk[path.relative_to(bundle).as_posix()] = path

    listed: dict[str, dict] = {}
    for entry in manifest.get("files", []) if isinstance(manifest.get("files"), list) else []:
        path = entry.get("path") if isinstance(entry, dict) else None
        if not isinstance(path, str) or path.startswith("/") or ".." in Path(path).parts or "\\" in path:
            problems.append(f"{rel_bundle}: manifest lists an unsafe or malformed path {path!r}.")
            continue
        listed[path] = entry

    total = 0
    for rel, path in sorted(on_disk.items()):
        label = f"{rel_bundle}/{rel}"
        if path.is_symlink():
            problems.append(_symlink_problem(label))
            continue
        size = path.stat().st_size
        total += size
        if rel != "manifest.json":
            if rel not in listed:
                problems.append(
                    f"{label}: file is not listed in manifest.json. Regenerate the bundle with writeBundle; "
                    "do not add files by hand."
                )
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if listed[rel].get("sha256") != digest or listed[rel].get("size") != size:
                    problems.append(
                        f"{label}: size or sha256 differs from manifest.json (the file changed after the "
                        "manifest was written). Regenerate the bundle; do not edit the manifest to match."
                    )
        is_fixed = rel in FIXED_NAMES
        if not is_fixed and path.suffix not in ALLOWED_SUFFIXES:
            problems.append(
                f"{label}: file type '{path.suffix or '(none)'}' is not allowed in a committed bundle. Allowed: "
                "manifest.json, summary.json and backend.log (text the guard scans). Screenshots and recordings "
                "stay CI artifacts (owner EVIDENCE-TEXT-ONLY, 2026-12-09), and so do HAR files and traces, which "
                "carry full response bodies."
            )
            continue
        if size > FILE_CAP:
            problems.append(
                f"{label}: {size} bytes is over the {FILE_CAP}-byte per-file cap. Downscale or trim at capture "
                "time; do not raise the cap."
            )
        if path.suffix == ".log" and rel != LOG_NAME:
            problems.append(
                f"{label}: a log must be named {LOG_NAME} at the bundle root. Other log names can hold a capture "
                "under a harmless-looking name."
            )
        elif rel in TEXT_NAMES or path.suffix == ".log":
            if path.suffix == ".log":
                log_text = path.read_bytes().decode("utf-8", errors="replace")
                har = _har_problem(label, log_text)
                if har:
                    problems.append(har)
                problems.extend(_log_line_problems(label, log_text))
            elif rel == "summary.json":
                problems.extend(_summary_problems(label, path.read_bytes()))
            problems.extend(_scan_text_file(path, label, allowlist["values"]))
    for rel in sorted(set(listed) - set(on_disk)):
        problems.append(f"{rel_bundle}/{rel}: listed in manifest.json but missing on disk.")
    if total > BUNDLE_CAP:
        problems.append(
            f"{rel_bundle}: bundle is {total} bytes, over the {BUNDLE_CAP}-byte bundle cap. Keep the "
            "log and summary smaller; do not raise the cap."
        )
    return problems


def check_root(root: Path, allowlist: dict[str, list[str]] | None = None) -> list[str]:
    """All problems under an evidence root. A missing root is no bundles, so no problems."""
    if not root.exists():
        return []
    allowlist = allowlist or load_allowlist()
    bundles = _bundle_dirs(root)
    problems: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames:
            if (Path(dirpath) / name).is_symlink():
                problems.append(_symlink_problem((Path(dirpath) / name).relative_to(root).as_posix()))
        for name in filenames:
            path = Path(dirpath) / name
            if path.is_symlink():
                problems.append(_symlink_problem(path.relative_to(root).as_posix()))
                continue
            if path.parent == root and name == "README.md":
                continue
            if _owner(path, bundles) is None:
                problems.append(
                    f"{path.relative_to(root).as_posix()}: file is outside any bundle (no manifest.json in its "
                    "folder or a parent). Evidence files live only inside a bundle written by writeBundle."
                )
    for bundle in bundles:
        problems.extend(check_bundle(bundle, root, allowlist))
    return list(dict.fromkeys(problems))  # a symlink inside a bundle is reported by both passes


def check_bundle_dir(bundle: Path) -> list[str]:
    """One bundle on its own: what writeBundle runs on a staged bundle before it lands in the evidence folder."""
    if bundle.is_symlink():
        return [_symlink_problem(bundle.name)]
    return check_bundle(bundle, bundle.parent, load_allowlist())


def main(argv: list[str]) -> int:
    """`python tests/test_evidence_bundles.py --check <bundle-dir>`: exit 0 pass, 1 problems, 2 cannot run (fail closed)."""
    if len(argv) != 2 or argv[0] != "--check":
        print("usage: test_evidence_bundles.py --check <bundle-dir>", file=sys.stderr)
        return 2
    try:
        _engine()
    except Exception as exc:  # any failure to load the detector must fail closed
        print(f"evidence guard: cannot run, strict redaction did not load ({type(exc).__name__}).", file=sys.stderr)
        return 2
    problems = check_bundle_dir(Path(argv[1]))
    for problem in problems:
        print(problem)
    if problems:
        return 1
    print("evidence guard: pass")
    return 0


# --------------------------------------------------------------------------------------
# Test helpers
# --------------------------------------------------------------------------------------


def _png() -> bytes:
    """A small valid PNG (the guard must refuse it anyway: committed bundles are text only)."""
    signature = b"\x89PNG\r\n\x1a\n"
    raw = (b"\x00" + b"\xff\x00\x00\xff" * 2) * 2

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 6, 0, 0, 0)
    return signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _rewrite_manifest(bundle: Path, mutate=None) -> None:
    """Re-list every non-manifest file with true size and hash, so only the planted fault is left."""
    manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
    manifest["files"] = [
        {
            "path": p.relative_to(bundle).as_posix(),
            "size": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
        }
        for p in sorted(bundle.rglob("*"))
        if p.is_file() and p.name != "manifest.json"
    ]
    if mutate:
        mutate(manifest)
    (bundle / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _good_copy(base: Path) -> Path:
    """A throwaway copy of the good fixture bundle; returns the evidence root holding it."""
    root = base / "evidence"
    shutil.copytree(FIX / "good", root)
    assert check_root(root) == []
    return root


def _only_bundle(root: Path) -> Path:
    (bundle,) = _bundle_dirs(root)
    return bundle


def _joined(problems: list[str]) -> str:
    return "\n".join(problems)


# --------------------------------------------------------------------------------------
# Tests
# --------------------------------------------------------------------------------------


def test_hc_evb_001_real_evidence_tree_passes() -> None:
    """Baseline: docs/evidence holds only its README today; any bundle added later must pass."""
    assert check_root(EVIDENCE_ROOT) == []


def test_hc_evb_002_good_fixture_bundle_passes() -> None:
    problems = check_root(FIX / "good")
    assert problems == []
    assert len(_bundle_dirs(FIX / "good")) == 1


def test_hc_evb_003_good_fixture_exercises_allowlist_and_every_file_type() -> None:
    """The good bundle must carry synthetic values the scanner would otherwise flag, or HC-EVB-002 proves little."""
    bundle = _only_bundle(FIX / "good")
    text = (bundle / "summary.json").read_text(encoding="utf-8") + (bundle / "backend.log").read_text(encoding="utf-8")
    assert person_shaped_findings(text, []), "fixture text is not person-shaped; the allowlist is not exercised"
    assert person_shaped_findings(text, load_allowlist()["values"]) == []
    assert {p.suffix for p in bundle.rglob("*") if p.is_file()} == {".json", ".log"}


def test_hc_evb_004_non_synthetic_name_fails() -> None:
    problems = check_root(FIX / "bad" / "non_synthetic_name")
    text = _joined(problems)
    assert "summary.json: person-shaped value outside the synthetic allowlist" in text
    assert "name_context" in text and "dob" in text
    assert "Zebediah" not in text and "Quockerwodger" not in text, "the guard must not echo the value"


def test_hc_evb_005_hash_mismatch_fails() -> None:
    text = _joined(check_root(FIX / "bad" / "hash_mismatch"))
    assert "summary.json: size or sha256 differs from manifest.json" in text


def test_hc_evb_006_missing_gate_result_fails() -> None:
    text = _joined(check_root(FIX / "bad" / "missing_gate"))
    assert "manifest.json has no phi_gate result" in text


def test_hc_evb_007_har_file_fails() -> None:
    text = _joined(check_root(FIX / "bad" / "har_file"))
    assert "file type '.har' is not allowed in a committed bundle" in text
    assert text.count("\n") == 0, "the planted HAR is listed and hashed, so the type rule is the only fault"


def test_hc_evb_008_oversize_file_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    with (bundle / LOG_NAME).open("a", encoding="utf-8") as log:
        log.write("INFO padding line to push the log over the per-file cap\n" * 6000)
    assert (bundle / LOG_NAME).stat().st_size > FILE_CAP
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "backend.log" in text and "per-file cap" in text


def test_hc_evb_009_bundle_cap_fails_when_each_file_is_under_the_file_cap(tmp_path: Path, monkeypatch) -> None:
    # Text-only bundles hold three files of at most FILE_CAP each, so the real 2 MB cap cannot be reached by
    # a bundle the type rule lets through; the check stays as a backstop and is exercised here with a lower cap.
    assert BUNDLE_CAP == 2 * 1024 * 1024
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    with (bundle / LOG_NAME).open("a", encoding="utf-8") as log:
        log.write("INFO padding line to grow the log a little\n" * 2000)
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []
    monkeypatch.setattr(sys.modules[__name__], "BUNDLE_CAP", 40 * 1024)
    text = _joined(check_root(good_copy))
    assert "bundle cap" in text
    assert "per-file cap" not in text


def test_hc_evb_010_gate_not_passed_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)

    def fail_gate(manifest: dict) -> None:
        manifest["phi_gate"] = {"pass": False, "hits": ["src/backend/data"]}

    _rewrite_manifest(bundle, fail_gate)
    assert "phi_gate.pass is not true" in _joined(check_root(good_copy))

    def pass_with_hits(manifest: dict) -> None:
        manifest["phi_gate"] = {"pass": True, "hits": ["src/backend/data"]}

    _rewrite_manifest(bundle, pass_with_hits)
    assert "phi_gate.pass is not true" in _joined(check_root(good_copy))


def test_hc_evb_011_unlisted_file_missing_manifest_and_unlisted_profile_fail(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path / "g")
    bundle = _only_bundle(good_copy)
    (bundle / "extra.log").write_text("hello\n", encoding="utf-8")
    assert "extra.log: file is not listed in manifest.json" in _joined(check_root(good_copy))
    (bundle / "extra.log").unlink()

    def rogue_profile(manifest: dict) -> None:
        manifest["synthetic_profiles"] = ["Playwright E2E Profile", "Zebediah Quockerwodger"]

    _rewrite_manifest(bundle, rogue_profile)
    assert "is not a synthetic profile" in _joined(check_root(good_copy))

    loose = tmp_path / "loose"
    loose.mkdir()
    (loose / "README.md").write_text("ok\n", encoding="utf-8")
    (loose / "orphan.png").write_bytes(_png())
    problems = _joined(check_root(loose))
    assert "orphan.png: file is outside any bundle" in problems
    assert "README.md" not in problems


def test_hc_evb_012_image_file_fails_with_the_text_only_rule() -> None:
    text = _joined(check_root(FIX / "bad" / "image_file"))
    assert "screenshots/inbox.png: file type '.png' is not allowed in a committed bundle" in text
    assert "Screenshots and recordings stay CI artifacts" in text and "EVIDENCE-TEXT-ONLY" in text
    assert text.count("\n") == 0, "the planted PNG is listed and hashed, so the type rule is the only fault"


def test_hc_evb_013_unsafe_manifest_path_and_symlink_fail(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)

    def traverse(manifest: dict) -> None:
        manifest["files"].append({"path": "../secret.log", "size": 1, "sha256": "0" * 64})

    _rewrite_manifest(bundle, traverse)
    assert "unsafe or malformed path" in _joined(check_root(good_copy))

    _rewrite_manifest(bundle)
    (bundle / "link.log").symlink_to(bundle / "backend.log")
    assert "symlinks are not allowed" in _joined(check_root(good_copy))


def test_hc_evb_014_person_shaped_value_in_a_log_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    with (bundle / "backend.log").open("a", encoding="utf-8") as log:
        log.write("INFO Patient: Zebediah Quockerwodger\n")
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "backend.log: person-shaped value outside the synthetic allowlist (line 5: name_context)" in text


def test_hc_evb_015_log_must_be_named_backend_log(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    (bundle / "capture.log").write_text("INFO fine\n", encoding="utf-8")
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "capture.log: a log must be named backend.log" in text


def test_hc_evb_016_har_hidden_in_backend_log_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    log = bundle / LOG_NAME
    for body in (
        '{"log": {"version": "1.2", "entries": []}}\n',  # a whole HAR parses as JSON
        'INFO captured {"request": {}, "response": {"status": 200}}\n',
        'INFO body {"content": "x"}\n',
        'INFO {"entries" : []}\n',
    ):
        log.write_text(body, encoding="utf-8")
        _rewrite_manifest(bundle)
        text = _joined(check_root(good_copy))
        assert "backend.log: looks like a request/response capture" in text, body


def test_hc_evb_017_no_image_recording_trace_or_capture_is_allowed_whatever_its_bytes(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    names = ["a.png", "a.jpg", "a.jpeg", "a.gif", "a.webp", "a.svg", "a.webm", "a.mp4", "a.zip", "a.har", "a.txt", "noext"]
    for name in names:
        (bundle / name).write_bytes(_png() if name.endswith((".png", ".gif", ".webp")) else b"x")
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    for name in names:
        assert f"{name}: file type" in text and "is not allowed in a committed bundle" in text, name
    assert text.count("EVIDENCE-TEXT-ONLY") == len(names)
    # a "text" file that is really a PNG under an allowed name is not valid UTF-8, so it is refused too
    for name in names:
        (bundle / name).unlink()
    (bundle / LOG_NAME).write_bytes(_png())
    _rewrite_manifest(bundle)
    assert "backend.log: text file is not valid UTF-8" in _joined(check_root(good_copy))


def test_hc_evb_018_symlinked_folder_or_file_anywhere_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x.log").write_text("x\n", encoding="utf-8")

    (bundle / "linked_dir").symlink_to(outside, target_is_directory=True)
    text = _joined(check_root(good_copy))
    assert "linked_dir: symlinks are not allowed" in text
    assert "x.log" not in text, "the guard must not follow a symlinked folder"
    (bundle / "linked_dir").unlink()

    (good_copy / "escape").symlink_to(outside, target_is_directory=True)
    assert "escape: symlinks are not allowed" in _joined(check_root(good_copy))
    (good_copy / "escape").unlink()

    (good_copy / "loose.png").symlink_to(bundle / LOG_NAME)
    assert "loose.png: symlinks are not allowed" in _joined(check_root(good_copy))


def _run_cli(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), *args], cwd=cwd, capture_output=True, text=True, timeout=120
    )


def test_hc_evb_019_cli_check_runs_the_same_guard_from_any_folder(tmp_path: Path) -> None:
    good = _run_cli("--check", str(FIX / "good" / "sample-run"), cwd=tmp_path)
    assert (good.returncode, good.stdout) == (0, "evidence guard: pass\n"), good.stderr

    bad = _run_cli("--check", str(FIX / "bad" / "non_synthetic_name" / "sample-run"), cwd=tmp_path)
    assert bad.returncode == 1
    assert "person-shaped value outside the synthetic allowlist" in bad.stdout
    assert "Zebediah" not in bad.stdout + bad.stderr

    har = _run_cli("--check", str(FIX / "bad" / "har_file" / "sample-run"), cwd=tmp_path)
    assert har.returncode == 1 and "'.har' is not allowed" in har.stdout

    image = _run_cli("--check", str(FIX / "bad" / "image_file" / "sample-run"), cwd=tmp_path)
    assert image.returncode == 1 and "EVIDENCE-TEXT-ONLY" in image.stdout

    empty = tmp_path / "empty"
    empty.mkdir()
    assert _run_cli("--check", str(empty), cwd=tmp_path).returncode == 1  # no manifest: not a pass
    assert _run_cli(cwd=tmp_path).returncode == 2  # usage error is not a pass either


def test_hc_evb_020_backend_log_lines_must_look_like_log_lines(tmp_path: Path) -> None:
    text = _joined(check_root(FIX / "bad" / "log_json_line"))
    assert "backend.log: line 2 is not a backend log line" in text

    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    log = bundle / LOG_NAME
    for body in (
        'INFO GET /api/profile 200\n{"full_name": "x"}\n',  # a JSON line
        '[{"a": 1}]\n',  # starts with [
        'INFO GET /api/profile 200\n\nINFO after a blank line\n',  # blank lines are not log lines
        "no level word at the start\n",
        'INFO name={"k": 1}\n',  # a JSON pair inside a line
        "  File \"x.py\", line 3, in f\n",  # a traceback line: refused, tracebacks carry values
    ):
        log.write_text(body, encoding="utf-8")
        _rewrite_manifest(bundle)
        assert "is not a backend log line" in _joined(check_root(good_copy)), body

    # the real shapes: uvicorn, alembic's generic formatter, logging.basicConfig, ISO timestamp, the trim marker
    log.write_text(
        "[trimmed to the last 64 KB]\n"
        'INFO:     127.0.0.1:50000 - "GET /api/v1/profiles/ HTTP/1.1" 200 OK\n'
        "INFO  [alembic.runtime.migration] Context impl SQLiteImpl.\n"
        "WARNI [alembic.runtime.migration] Will assume non-transactional DDL.\n"
        "INFO:core.auth:session started\n"
        "2026-12-08T10:00:00.123Z ERROR job failed\n"
        "2026-12-08 10:00:00,123 WARNING slow request\n",
        encoding="utf-8",
    )
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []
    # the marker is only for the first line
    log.write_text("INFO a\n[trimmed to the last 64 KB]\n", encoding="utf-8")
    _rewrite_manifest(bundle)
    assert "line 2 is not a backend log line" in _joined(check_root(good_copy))


def test_hc_evb_021_har_saved_as_summary_json_fails() -> None:
    text = _joined(check_root(FIX / "bad" / "har_as_summary"))
    assert "summary.json: unknown top-level key" in text
    assert "summary.json: looks like a request/response capture" in text


def test_hc_evb_022_summary_json_follows_the_fixed_schema(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    summary = bundle / "summary.json"
    good = json.loads(summary.read_text(encoding="utf-8"))

    def attempt(mutate) -> str:
        doc = json.loads(json.dumps(good))
        mutate(doc)
        summary.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        _rewrite_manifest(bundle)
        return _joined(check_root(good_copy))

    assert "unknown top-level key 'note'" in attempt(lambda d: d.update(note="x"))
    assert "missing top-level key 'counts'" in attempt(lambda d: d.pop("counts"))
    assert "results[0] has unknown key 'body'" in attempt(lambda d: d["results"][0].update(body="x"))
    assert "results[0].status" in attempt(lambda d: d["results"][0].update(status="Patient: x"))
    assert "results[0].duration_ms" in attempt(lambda d: d["results"][0].update(duration_ms="12"))
    assert "results[0].name" in attempt(lambda d: d["results"][0].update(name='x": {"y'))
    assert "results[0].name" in attempt(lambda d: d["results"][0].update(name="Margaret Okonkwo 123456789"))
    assert "results[0].name" in attempt(lambda d: d["results"][0].update(name="id 12345 then 678901"))
    assert "results[0].name" not in attempt(lambda d: d["results"][0].update(name="step 12345 of 99999"))
    assert "counts has unknown key 'ssn'" in attempt(lambda d: d["counts"].update(ssn=1))
    assert "counts.passed" in attempt(lambda d: d["counts"].update(passed="1"))
    assert "git_sha" in attempt(lambda d: d.update(git_sha="HEAD"))
    assert "unknown top-level key" not in attempt(lambda d: None)

    summary.write_text(json.dumps({**good, "results": [{"name": "a", "status": "pass", "duration_ms": 1}] * 400}), encoding="utf-8")
    _rewrite_manifest(bundle)
    assert "over the 16384-byte summary cap" in _joined(check_root(good_copy))


def test_hc_evb_023_image_or_blob_hidden_in_backend_log_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    log = bundle / LOG_NAME
    blob = base64.b64encode(_png() * 50).decode()
    assert len(blob) > 1000
    for body in (
        "INFO " + blob + "\n",  # a base64 image: over the line cap and a base64 run
        "INFO " + "AbCd" * 60 + "\n",  # 240 base64 characters, line well under the cap: the run rule alone
        "INFO " + "word " * 210 + "\n",  # over 1000 characters, no base64 run: the length cap alone
        "INFO data:image/png;base64," + "A" * 200 + "\n",
        "INFO " + "a" * 100 + "-" * 100 + "\n",  # url-safe base64 characters count
    ):
        log.write_text(body, encoding="utf-8")
        _rewrite_manifest(bundle)
        text = _joined(check_root(good_copy))
        assert "backend.log: line 1 is not a backend log line" in text, body[:40]

    # edges: a 1000-character line passes and 1001 fails (length cap alone); a 199-character base64 run passes
    spaced = ("INFO " + "word " * 300)
    log.write_text(spaced[:1000] + "\n", encoding="utf-8")
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []
    log.write_text(spaced[:1001] + "\n", encoding="utf-8")
    _rewrite_manifest(bundle)
    assert "is not a backend log line" in _joined(check_root(good_copy))
    log.write_text("INFO " + "a" * 199 + " tail\n", encoding="utf-8")  # a 199-character run
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []
    log.write_text("INFO " + "a" * 200 + "\n", encoding="utf-8")
    _rewrite_manifest(bundle)
    assert "is not a backend log line" in _joined(check_root(good_copy))

    # ordinary long-ish lines from uvicorn and alembic still pass
    log.write_text(
        'INFO:     127.0.0.1:50000 - "GET /api/v1/observations/?profile_id=1&analyte=Glucose&from=2026-01-01 HTTP/1.1" 200 OK\n'
        "INFO  [alembic.runtime.migration] Running upgrade 0001_initial -> 0002_add_feedback, add feedback tables\n",
        encoding="utf-8",
    )
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []


def test_hc_evb_024_manifest_follows_a_fixed_schema(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)

    original = (bundle / "manifest.json").read_text(encoding="utf-8")

    def attempt(mutate) -> str:
        (bundle / "manifest.json").write_text(original, encoding="utf-8")
        _rewrite_manifest(bundle, mutate)
        return _joined(check_root(good_copy))

    assert "unknown top-level key 'notes'" in attempt(lambda m: m.update(notes="Patient: x"))
    assert "row_id must be a row id" in attempt(lambda m: m.update(row_id="Margaret Okonkwo seen at clinic"))
    assert "mode must be a short lowercase word" in attempt(lambda m: m.update(mode="free text about a patient"))
    assert "unknown key 'comment'" in attempt(lambda m: m["files"][0].update(comment="x"))
    assert "unknown key 'note'" in attempt(lambda m: m["phi_gate"].update(note="x"))
    assert "files[0].size must be an integer" in attempt(lambda m: m["files"][0].update(size="12"))
    assert "files[0].size must be an integer" in attempt(lambda m: m["files"][0].update(size=True))
    assert "files[0].sha256 must be 64 lowercase hex" in attempt(lambda m: m["files"][0].update(sha256="abc"))
    assert "phi_gate.hits must be a list" in attempt(lambda m: m["phi_gate"].update(hits="none"))
    assert attempt(lambda m: None) == ""


def test_hc_evb_025_masking_an_allowlisted_value_neither_flags_it_nor_hides_a_neighbour() -> None:
    """The mask must not look like a name to strict redaction, and must not swallow a real name next to it."""
    allowed = load_allowlist()["values"]
    for line in ("INFO Patient: Test Patient", "Name: Test Profile", "Dr. Test Patient", "Patient Test Patient DOB 01/15/2024"):
        assert person_shaped_findings(line, []), f"not person-shaped, proves nothing: {line}"
        assert person_shaped_findings(line, allowed) == [], line
    for line in (
        "Patient: Zebediah",
        "INFO Patient: Test Patient Quockerwodger",
        "Patient: Test Patient-Quockerwodger",
        "Patient: Test PatientQuockerwodger",
        "Patient: Quockerwodger Test Patient",
        "Patient 01/15/2024Zebediah Quockerwodger",
    ):
        assert person_shaped_findings(line, allowed), line


def test_hc_evb_026_an_allowlisted_value_that_holds_a_label_word_cannot_hide_a_name() -> None:
    """"Test Patient" ends in the label word "Patient"; masking it must not take the label away from a real name."""
    allowed = load_allowlist()["values"]
    for line in (
        "INFO Test Patient: Zebediah",
        "INFO Test Patient name: zebediah",
        "INFO Test Patient: ZEBEDIAH",
        "INFO Test Patient name: Zebediah Quockerwodger",
        "INFO Dr. Test Patient Zebediah",
        "INFO Test Patient Zebediah DOB 01/15/2024",
        # The label comes from one allowlisted value and the finding ends inside another: the name sits between.
        "INFO Test Patient: Zebediah Test Profile",
        "INFO Test Patient: Mary Test Patient",
        "INFO Test Patient name: zebediah Test Profile",
        # Strict redaction has no dash rule; the guard-local dash_label_name rule reads the line as written
        # (masking "Test Patient" takes the label away). REDACT-DASH-GUARD, owner REDACT-NG-DIFF-B-Q.
        "INFO Test Patient - Zebediah",
    ):
        assert person_shaped_findings(line, allowed), line
    # The same label word inside the value, with allowlisted values only: still clean.
    for line in (
        "INFO Test Patient: Test Patient",
        "INFO Test Patient name: Test Profile",
        "INFO Dr. Test Patient",
        "INFO Test Patient DOB",  # "DOB" is a label word, not a name
    ):
        assert person_shaped_findings(line, allowed) == [], line


def test_hc_evb_027_a_name_after_a_dash_label_is_refused(tmp_path: Path) -> None:
    """REDACT-DASH-GUARD: strict redaction has no dash rule (owner REDACT-NG-DIFF-B-Q, "Guard only"), so the guard has one."""
    allowed = load_allowlist()["values"]
    for dash in ("-", "\u2013", "\u2014"):
        for line in (
            f"INFO Patient {dash} Zebediah",
            f"INFO Test Patient {dash} Zebediah",
            f"INFO Patient {dash} Zebediah Quockerwodger",
            f"INFO Test Patient {dash} Zebediah Quockerwodger",
            f"INFO Name {dash} Zebediah",
            f"INFO Name {dash} Zebediah Quockerwodger",
            f"INFO Patient Name {dash} Zebediah",
            f"INFO Patient {dash} Zebediah Quockerwodger Smith Jones",
            f"INFO Patient {dash} Zebediah Test Profile",  # a name, then an allowlisted value
            f"INFO Profile Name {dash} Zebediah",  # "Profile" ends in the thing word "file"; it is not "file"
            f"INFO Playwright E2E Profile Name {dash} Zebediah",
            f"INFO Test Profile Name {dash} Zebediah",
            f"2026-12-14T10:00:00Z INFO Patient {dash} Zebediah seen",
        ):
            for allowance in (allowed, []):
                found = person_shaped_findings(line, allowance)
                assert found, line
                assert "Zebediah" not in " ".join(found), "the scanner must never print the value"
    assert person_shaped_findings("INFO Patient - Zebediah", allowed) == ["line 1: dash_label_name"]
    # An allowlisted value before the name must not hide it: the 4-word cap and the digit in "E2E" stop the scan of
    # the line as written inside the allowlisted words, and in the masked lines the lowercase mask comes right
    # after the dash. The masked-line scan, with the masks after the dash dropped, catches the three "Patient -"
    # lines. Only the copy of the line as written, with the whole allowlisted values after the dash dropped,
    # catches the "Test Patient -" lines: masking "Test Patient" removes the label.
    for line in (
        "INFO Patient - Playwright E2E Profile Zebediah",
        "INFO Patient - Test Profile Test Profile Zebediah",
        "INFO Patient - Demo Testamine Demo Exportamine Zebediah",
        # "Test Patient" ends in the label word, so on the line as written the dash scan starts at "Patient" and
        # the 4-word cap or the digit in "E2E" stops it inside the allowlisted words. The copy, with the whole
        # allowlisted values after the dash dropped, puts the name next to the label and it is found.
        "INFO Test Patient - Playwright E2E Profile Zebediah",
        "INFO Test Patient - Test Profile Test Profile Zebediah",
        # Two lines that need the repeat in the drop (one value dropped is not enough).
        "INFO Test Patient - Playwright E2E Profile Playwright E2E Profile Zebediah",
        "INFO Test Patient - Test Profile Test Profile Test Profile Zebediah",
    ):
        assert person_shaped_findings(line, allowed) == ["line 1: dash_label_name"], line
    # The masked-line scan alone: an allowlisted value that ends in a thing word ("Lab") hides the label "Name"
    # from the lookbehind on the line as written; once masked the label stands alone and the name is found.
    assert person_shaped_findings("INFO Acme Lab Name - Zebediah", ["Acme Lab"]) == ["line 1: dash_label_name"]

    # Through the whole guard: a planted line in a real bundle copy is flagged, as HC-EVB-014 does for a colon.
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    with (bundle / "backend.log").open("a", encoding="utf-8") as log:
        log.write("INFO Test Patient - Zebediah\n")
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "backend.log: person-shaped value outside the synthetic allowlist (line 5: dash_label_name)" in text
    assert "Zebediah" not in text


def test_hc_evb_028_dash_label_rule_keeps_synthetic_and_ordinary_lines_clean() -> None:
    """What must stay clean: allowlisted values after a dash, and prose that is not a label followed by a name."""
    allowed = load_allowlist()["values"]
    for line in (
        "INFO Patient - Test Patient",
        "INFO Name - Test Profile",
        "INFO Test Patient - Test Profile",
        "INFO Patient \u2013 Playwright E2E Profile",
        "INFO Test Patient - Playwright E2E Profile",
        "INFO Test Patient - Test Profile Test Profile",
    ):
        assert person_shaped_findings(line, []), f"the allowlist is what clears it, proves nothing without: {line}"
        assert person_shaped_findings(line, allowed) == [], line
    for line in (
        "INFO Patient-reported",
        "INFO Patient - denies chest pain",  # lowercase: plan 2026-12-11 section 6, not told apart from a name
        "INFO Test Name - Lipid Panel",
        "INFO Analyte Name - Glucose",
        # An allowlisted value between the label and the dash: the masks before the dash stay, so the label is
        # not put next to the dash.
        "INFO Patient Test Profile - Saved",
        "INFO Name Test Profile - Active",
        "INFO Patient Playwright E2E Profile - Settings",
    ):
        assert person_shaped_findings(line, allowed) == [], line
    # Known blind spots, pinned so a change is seen. Each is a capitalised name after a label; the rule matches only
    # the spaced hyphen, en dash and em dash the owner gate names (REDACT-NG-DIFF-B-Q "Guard only"). Widening it
    # is a scope decision, not a test fix, and the docstring lists them under "What it cannot see".
    for line in (
        "INFO Patient -Zebediah",  # no space after the dash
        "INFO Patient- Zebediah",  # no space before it
        "INFO Patient -- Zebediah",  # two hyphens
        "INFO Patient \u2212 Zebediah",  # minus sign, not a hyphen or a dash
        "INFO Patient \u2010 Zebediah",  # U+2010 hyphen, pasted text
        "INFO Patient \u2011 Zebediah",  # non-breaking hyphen
        "INFO Patient \u2012 Zebediah",  # figure dash
        "INFO Patient\u2014Zebediah",  # the usual typographic em dash, no spaces
        "INFO Patient - Test Profile, Zebediah",  # a separator after an allowlisted value hides the name
        "INFO Patient - Test Profile - Zebediah",
        "INFO Patient: - Zebediah",  # a colon before the dash
        "INFO Patient - J. Smith",  # an initial is not a capitalised word of two letters or more
        'INFO Patient - "Zebediah"',  # a quote before the name
    ):
        assert person_shaped_findings(line, allowed) == [], line
    assert check_root(FIX / "good") == []


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
