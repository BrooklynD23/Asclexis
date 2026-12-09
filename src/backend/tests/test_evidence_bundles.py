"""HC-EVB-001..013: the evidence-bundle guard (AGU-VERIFY-BUNDLE, owner AGENTIC-UP-Q8).

A bundle is a folder under docs/evidence/ that holds a manifest.json. Bundles are committed proof that a verify
run happened, and they may come from synthetic profiles only. The guard below is a set of functions that take a
root, so the same code scans the real folder (HC-EVB-001) and the fixtures under tests/fixtures/evidence/.

What the guard can see: the manifest, the file list, hashes, sizes, types, the patient-data gate result, the
profile names, and any person-shaped value in a text file (manifest, summary, log), found by strict redaction
(RedactionEngine from modules/redaction.py, its public class, read-only) after the synthetic allowlist is masked out.
What it cannot see: the pixels of a screenshot, and a bare name with no label ("Patient:", "Name:", ...) in a log,
because strict redaction only finds labelled names. For screenshots the guarantee is the patient-data gate in the
manifest plus the profile-name check; the fixtures only prove those fields are checked, not that they are true.
The scanner never prints the value it found, only the file, the line and the rule, so a failing run cannot copy a
real patient value into a CI log.
"""

from __future__ import annotations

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
ALLOWED_SUFFIXES = {".log", ".png"}
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MASK = "SYNTHETICVALUE"
MANIFEST_KEYS = {"row_id", "git_sha", "mode", "phi_gate", "synthetic_profiles", "files"}

LOG_NAME = "backend.log"  # the one log name a bundle may hold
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
PNG_CHUNKS = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS"}  # every other chunk can hold text or metadata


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


def person_shaped_findings(text: str, allowed_values: list[str]) -> list[str]:
    """Rule names (with line number) strict redaction finds after allowlisted values are masked out.

    Each line is scanned alone so a match cannot run across lines. The value itself is never returned.
    """
    ordered = sorted(allowed_values, key=len, reverse=True)
    findings: list[str] = []
    for number, line in enumerate(text.splitlines(), start=1):
        masked = line
        for value in ordered:
            masked = masked.replace(value, MASK)
        result = _engine().redact(masked)
        if result.redacted_count:
            rules = sorted({entry.rule_name for entry in result.metadata})
            findings.append(f"line {number}: {', '.join(rules)}")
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


def _png_problem(data: bytes) -> str | None:
    if not data.startswith(PNG_SIGNATURE):
        return "not a PNG (signature missing)"
    pos = len(PNG_SIGNATURE)
    while pos + 8 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos : pos + 8])
        if kind not in PNG_CHUNKS:
            return (
                f"PNG carries a {kind.decode('latin1')} chunk (only IHDR, PLTE, IDAT, IEND and tRNS are allowed: "
                "other chunks can hold text or metadata)"
            )
        pos += 12 + length
        if kind == b"IEND":
            return None if pos == len(data) else "bytes after the PNG end"
    return "PNG is truncated (no IEND chunk)"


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
        if not LOG_PREFIX.match(line) or JSON_PAIR.search(line):
            problems.append(
                f"{label}: line {number} is not a backend log line (it must start with a level word such as INFO, "
                'optionally after an ISO timestamp, and hold no JSON). Blank lines, JSON, tracebacks and free '
                "text are refused because they can carry values the scan cannot name. Keep backend log lines only."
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
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9-]{0,63}", str(doc.get("row_id", ""))):
        problems.append(f"{label}: row_id must be a row id such as AGU-VERIFY-BUNDLE.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,31}", str(doc.get("mode", ""))):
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
    gate = manifest.get("phi_gate")
    if not isinstance(gate, dict) or "pass" not in gate:
        problems.append(
            f"{rel}: manifest.json has no phi_gate result. Every bundle records the patient-data gate that "
            "ran before the run; without it nothing shows the run started from a clean worktree."
        )
    elif gate.get("pass") is not True or gate.get("hits"):
        problems.append(
            f"{rel}: phi_gate.pass is not true (or hits is not empty). The run happened in a worktree that held "
            "patient data or a database file. Delete this bundle, run the verify CLI from a fresh source-only "
            "worktree, and do not edit the gate result by hand."
        )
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
                "manifest.json, summary.json, *.log and *.png. HAR files and traces carry full response bodies "
                "and stay CI artifacts."
            )
            continue
        if size > FILE_CAP:
            problems.append(
                f"{label}: {size} bytes is over the {FILE_CAP}-byte per-file cap. Downscale or trim at capture "
                "time; do not raise the cap."
            )
        if path.suffix == ".png":
            png = _png_problem(path.read_bytes())
            if png:
                problems.append(f"{label}: {png}.")
        elif path.suffix == ".log" and rel != LOG_NAME:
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
            f"{rel_bundle}: bundle is {total} bytes, over the {BUNDLE_CAP}-byte bundle cap. Keep fewer or "
            "smaller screenshots; do not raise the cap."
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


def _png(size_hint: int = 0) -> bytes:
    """A valid PNG; size_hint > 0 pads the image data with random bytes so it cannot compress."""
    width = 63 if size_hint else 2
    row = 1 + width * 4
    height = size_hint // row + 1 if size_hint else 2
    if size_hint:
        raw = b"".join(b"\x00" + os.urandom(width * 4) for _ in range(height))
    else:
        raw = (b"\x00" + b"\xff\x00\x00\xff" * width) * height

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return PNG_SIGNATURE + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 0)) + chunk(b"IEND", b"")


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
    assert {p.suffix for p in bundle.rglob("*") if p.is_file()} == {".json", ".log", ".png"}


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


def test_hc_evb_008_oversize_png_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    big = _png(FILE_CAP + 50_000)
    assert len(big) > FILE_CAP
    (bundle / "screenshots" / "big.png").write_bytes(big)
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "screenshots/big.png" in text and "per-file cap" in text


def test_hc_evb_009_bundle_cap_fails_when_each_file_is_under_the_file_cap(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    for i in range(8):
        (bundle / "screenshots" / f"s{i}.png").write_bytes(_png(FILE_CAP - 20_000))
    _rewrite_manifest(bundle)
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


def test_hc_evb_012_png_that_is_not_a_clean_png_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    png = bundle / "screenshots" / "inbox.png"
    original = png.read_bytes()

    png.write_bytes(b"not a png at all")
    _rewrite_manifest(bundle)
    assert "not a PNG" in _joined(check_root(good_copy))

    # a tEXt chunk spliced in before IEND
    kind, data = b"tEXt", b"Comment\x00Patient: somebody"
    text_chunk = struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    png.write_bytes(original[:-12] + text_chunk + original[-12:])
    _rewrite_manifest(bundle)
    assert "PNG carries a tEXt chunk (only IHDR, PLTE, IDAT, IEND and tRNS are allowed" in _joined(check_root(good_copy))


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


def test_hc_evb_017_png_with_any_chunk_outside_the_allowlist_fails(tmp_path: Path) -> None:
    good_copy = _good_copy(tmp_path)
    bundle = _only_bundle(good_copy)
    png = bundle / "screenshots" / "inbox.png"
    original = png.read_bytes()
    for kind in (b"pHYs", b"gAMA", b"sRGB", b"iCCP", b"tIME", b"prVt"):
        data = b"\x00" * 9
        extra = struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        png.write_bytes(original[:-12] + extra + original[-12:])
        _rewrite_manifest(bundle)
        assert f"PNG carries a {kind.decode()} chunk" in _joined(check_root(good_copy)), kind
    # the chunks Playwright-style screenshots need still pass
    png.write_bytes(original)
    _rewrite_manifest(bundle)
    assert check_root(good_copy) == []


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

    (good_copy / "loose.png").symlink_to(bundle / "screenshots" / "inbox.png")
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


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
