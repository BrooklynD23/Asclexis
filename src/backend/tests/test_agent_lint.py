"""AGU-LINT-PY: tests for scripts/agent_lint.py (the ruff wrapper with agent rules).

The wrapper is run as a subprocess so the exit code and the printed text are
what CI and an agent actually see.
"""

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND = REPO_ROOT / "src" / "backend"
SCRIPT = REPO_ROOT / "scripts" / "agent_lint.py"
BASELINE = REPO_ROOT / "scripts" / "baselines" / "ruff.json"

BROAD = "def f():\n    try:\n        return 1\n    except Exception:\n        return 2\n"
SILENT = "def g():\n    try:\n        return 1\n    except Exception:\n        pass\n"


def _ruff() -> str:
    env = os.environ.get("AGENT_LINT_RUFF")
    if env:
        return env
    beside = Path(sys.executable).parent / "ruff"
    if beside.exists():
        return str(beside)
    found = shutil.which("ruff")
    assert found, "ruff is required to test agent_lint (pip install ruff==0.17.1)"
    return found


def _run(root: Path, baseline: Path, *extra: str, ruff: str | None = None, env: dict | None = None):
    cmd = [sys.executable, str(SCRIPT), "--root", str(root), "--baseline", str(baseline),
           "--ruff", ruff or _ruff(), *extra]
    full_env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
    full_env.update(env or {})
    return subprocess.run(cmd, capture_output=True, text=True, env=full_env, timeout=300)


def _tree(tmp_path: Path, files: dict[str, str]) -> Path:
    """A product-shaped backend tree with the real pyproject.toml."""
    root = tmp_path / "backend"
    root.mkdir()
    shutil.copy(BACKEND / "pyproject.toml", root / "pyproject.toml")
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def _empty_baseline(tmp_path: Path) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text('{"version": 1, "entries": [\n]}\n', encoding="utf-8")
    return path


def _write_baseline(root: Path, tmp_path: Path) -> Path:
    path = tmp_path / "written.json"
    result = _run(root, path, "--write-baseline")
    assert result.returncode == 0, result.stderr
    return path


def test_hc_agl_001_planted_ble001_fails_with_agent_text(tmp_path):
    root = _tree(tmp_path, {"modules/planted.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:4:" in result.stdout
    assert "BLE001" in result.stdout
    assert "Why banned" in result.stdout
    assert "Do not add the file to per-file-ignores" in result.stdout


def test_hc_agl_002_planted_s110_fails_with_agent_text(tmp_path):
    root = _tree(tmp_path, {"core/planted.py": SILENT})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "core/planted.py:4:" in result.stdout
    assert "S110" in result.stdout
    assert "try-except-pass" in result.stdout
    assert "Do not add the file to per-file-ignores" in result.stdout


def test_hc_agl_003_real_tree_with_committed_baseline_passes():
    result = _run(BACKEND, BASELINE)
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_004_baselined_line_moved_down_still_passes(tmp_path):
    root = _tree(tmp_path, {"modules/site.py": BROAD})
    baseline = _write_baseline(root, tmp_path)
    assert _run(root, baseline).returncode == 0
    (root / "modules" / "site.py").write_text('"""a"""\n\n\n' + BROAD, encoding="utf-8")
    result = _run(root, baseline)
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_005_second_copy_of_baselined_line_fails(tmp_path):
    root = _tree(tmp_path, {"modules/site.py": BROAD})
    baseline = _write_baseline(root, tmp_path)
    second = BROAD.replace("def f", "def f2")
    (root / "modules" / "site.py").write_text(BROAD + "\n\n" + second, encoding="utf-8")
    result = _run(root, baseline)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.count("BLE001 ") >= 1
    assert "modules/site.py:" in result.stdout


def test_hc_agl_006_per_file_ignores_do_not_hide_agent_codes(tmp_path):
    root = _tree(tmp_path, {"core/profile_database.py": BROAD, "api/profiles.py": SILENT})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "core/profile_database.py:4:" in result.stdout
    assert "api/profiles.py:4:" in result.stdout


def test_hc_agl_007_per_file_ignore_of_agent_codes_in_pyproject_is_still_caught(tmp_path):
    root = _tree(tmp_path, {"modules/planted.py": BROAD})
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    header = "[tool.ruff.lint.per-file-ignores]\n"
    assert header in text
    text = text.replace(header, header + '"modules/planted.py" = ["BLE001", "S110"]\n')
    (root / "pyproject.toml").write_text(text, encoding="utf-8")
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "BLE001" in result.stdout


def test_hc_agl_008_good_noqa_form_is_respected(tmp_path):
    good = BROAD.replace(
        "except Exception:", "except Exception:  # noqa: BLE001 - degrade is the product decision"
    )
    root = _tree(tmp_path, {"modules/ok.py": good})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_009_fiw_findings_still_fail_and_tests_dir_is_not_agent_scoped(tmp_path):
    unused_import = "import os\n"
    root = _tree(tmp_path, {"modules/unused.py": unused_import, "tests/test_x.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/unused.py:1:" in result.stdout
    assert "F401" in result.stdout
    assert "tests/test_x.py" not in result.stdout


def test_hc_agl_009b_tests_dir_alone_is_clean(tmp_path):
    root = _tree(tmp_path, {"tests/test_x.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_010_github_annotation_when_github_actions_set(tmp_path):
    root = _tree(tmp_path, {"modules/planted.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path), env={"GITHUB_ACTIONS": "true"})
    assert result.returncode == 1
    assert "::error file=" in result.stdout
    assert "planted.py,line=4" in result.stdout


def test_hc_agl_011_malformed_ruff_output_exits_2(tmp_path):
    fake = tmp_path / "fake_ruff.py"
    fake.write_text(f"#!{sys.executable}\nprint('this is not json')\n", encoding="utf-8")
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    root = _tree(tmp_path, {"modules/ok.py": "X = 1\n"})
    result = _run(root, _empty_baseline(tmp_path), ruff=str(fake))
    assert result.returncode == 2, result.stdout + result.stderr


def test_hc_agl_012_missing_ruff_exits_2(tmp_path):
    root = _tree(tmp_path, {"modules/ok.py": "X = 1\n"})
    result = _run(root, _empty_baseline(tmp_path), ruff=str(tmp_path / "no-such-ruff"))
    assert result.returncode == 2, result.stdout + result.stderr


def test_hc_agl_013_committed_baseline_is_sorted_one_entry_per_line():
    lines = BASELINE.read_text(encoding="utf-8").splitlines()
    data = json.loads("\n".join(lines))
    entries = data["entries"]
    assert entries, "baseline must hold today's product sites"
    keys = [(e["path"], e["code"], e["line"]) for e in entries]
    assert keys == sorted(keys)
    assert all("count" in e and e["count"] >= 1 for e in entries)
    assert len(lines) == len(entries) + 2
