"""HC-EVB-001..013: the evidence-bundle guard (AGU-VERIFY-BUNDLE, owner AGENTIC-UP-Q8).

A bundle is a folder under docs/evidence/ that holds a manifest.json. Bundles are committed proof that a verify
run happened, and they may come from synthetic profiles only. The guard below is a set of functions that take a
root, so the same code scans the real folder (HC-EVB-001) and the fixtures under tests/fixtures/evidence/.

What the guard can see: the manifest, the file list, hashes, sizes, types, the patient-data gate result, the
profile names, and any person-shaped value in a text file (manifest, summary, log), found by strict redaction
(modules.redaction.RedactionEngine, public API, read-only) after the synthetic allowlist is masked out.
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
import zlib
from pathlib import Path

import pytest

from modules.redaction import RedactionEngine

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
PNG_TEXT_CHUNKS = {b"tEXt", b"zTXt", b"iTXt", b"eXIf"}  # free text and camera metadata: not for evidence
MASK = "SYNTHETICVALUE"
MANIFEST_KEYS = {"row_id", "git_sha", "mode", "phi_gate", "synthetic_profiles", "files"}

_ENGINE = RedactionEngine(policy_level="strict")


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
        result = _ENGINE.redact(masked)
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
        if kind in PNG_TEXT_CHUNKS:
            return f"PNG carries a {kind.decode()} metadata chunk"
        pos += 12 + length
        if kind == b"IEND":
            return None if pos == len(data) else "bytes after the PNG end"
    return "PNG is truncated (no IEND chunk)"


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
    except (ValueError, UnicodeDecodeError):
        return [f"{rel_bundle}/manifest.json: not valid JSON."]
    problems = _check_manifest_shape(manifest, rel_bundle, allowlist)

    on_disk: dict[str, Path] = {}
    for dirpath, _dirs, filenames in os.walk(bundle, followlinks=False):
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
            problems.append(f"{label}: symlinks are not allowed in a bundle.")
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
        elif rel in TEXT_NAMES or path.suffix == ".log":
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
    for dirpath, _dirs, filenames in os.walk(root, followlinks=False):
        for name in filenames:
            path = Path(dirpath) / name
            if path.parent == root and name == "README.md":
                continue
            if _owner(path, bundles) is None:
                problems.append(
                    f"{path.relative_to(root).as_posix()}: file is outside any bundle (no manifest.json in its "
                    "folder or a parent). Evidence files live only inside a bundle written by writeBundle."
                )
    for bundle in bundles:
        problems.extend(check_bundle(bundle, root, allowlist))
    return problems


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


@pytest.fixture
def good_copy(tmp_path: Path) -> Path:
    """A throwaway copy of the good fixture bundle; returns the evidence root holding it."""
    root = tmp_path / "evidence"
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


def test_hc_evb_008_oversize_png_fails(good_copy: Path) -> None:
    bundle = _only_bundle(good_copy)
    big = _png(FILE_CAP + 50_000)
    assert len(big) > FILE_CAP
    (bundle / "screenshots" / "big.png").write_bytes(big)
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "screenshots/big.png" in text and "per-file cap" in text


def test_hc_evb_009_bundle_cap_fails_when_each_file_is_under_the_file_cap(good_copy: Path) -> None:
    bundle = _only_bundle(good_copy)
    for i in range(8):
        (bundle / "screenshots" / f"s{i}.png").write_bytes(_png(FILE_CAP - 20_000))
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "bundle cap" in text
    assert "per-file cap" not in text


def test_hc_evb_010_gate_not_passed_fails(good_copy: Path) -> None:
    bundle = _only_bundle(good_copy)

    def fail_gate(manifest: dict) -> None:
        manifest["phi_gate"] = {"pass": False, "hits": ["src/backend/data"]}

    _rewrite_manifest(bundle, fail_gate)
    assert "phi_gate.pass is not true" in _joined(check_root(good_copy))

    def pass_with_hits(manifest: dict) -> None:
        manifest["phi_gate"] = {"pass": True, "hits": ["src/backend/data"]}

    _rewrite_manifest(bundle, pass_with_hits)
    assert "phi_gate.pass is not true" in _joined(check_root(good_copy))


def test_hc_evb_011_unlisted_file_missing_manifest_and_unlisted_profile_fail(good_copy: Path, tmp_path: Path) -> None:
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


def test_hc_evb_012_png_that_is_not_a_clean_png_fails(good_copy: Path) -> None:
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
    assert "tEXt metadata chunk" in _joined(check_root(good_copy))


def test_hc_evb_013_unsafe_manifest_path_and_symlink_fail(good_copy: Path) -> None:
    bundle = _only_bundle(good_copy)

    def traverse(manifest: dict) -> None:
        manifest["files"].append({"path": "../secret.log", "size": 1, "sha256": "0" * 64})

    _rewrite_manifest(bundle, traverse)
    assert "unsafe or malformed path" in _joined(check_root(good_copy))

    _rewrite_manifest(bundle)
    (bundle / "link.log").symlink_to(bundle / "backend.log")
    assert "symlinks are not allowed" in _joined(check_root(good_copy))


def test_hc_evb_014_person_shaped_value_in_a_log_fails(good_copy: Path) -> None:
    bundle = _only_bundle(good_copy)
    with (bundle / "backend.log").open("a", encoding="utf-8") as log:
        log.write("INFO Patient: Zebediah Quockerwodger\n")
    _rewrite_manifest(bundle)
    text = _joined(check_root(good_copy))
    assert "backend.log: person-shaped value outside the synthetic allowlist (line 5: name_context)" in text
