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
    root.mkdir(parents=True)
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


def _noqa_tree(tmp_path: Path, except_line: str, header: str = "") -> Path:
    body = f"{header}def f():\n    try:\n        return 1\n    {except_line}\n        return 2\n"
    return _tree(tmp_path, {"modules/planted.py": body})


def test_hc_agl_014_blanket_noqa_does_not_hide_a_new_site(tmp_path):
    root = _noqa_tree(tmp_path, "except Exception:  # noqa")
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:4:" in result.stdout and "BLE001" in result.stdout


def test_hc_agl_015_noqa_without_reason_does_not_hide_a_new_site(tmp_path):
    lines = ("except Exception:  # noqa: BLE001", "except Exception:  # noqa: BLE001 -")
    for index, line in enumerate(lines):
        root = _noqa_tree(tmp_path / f"case{index}", line)
        result = _run(root, _empty_baseline(tmp_path))
        assert result.returncode == 1, line + result.stdout + result.stderr
        assert "BLE001" in result.stdout


def test_hc_agl_016_file_level_ruff_noqa_does_not_hide_a_new_site(tmp_path):
    root = _noqa_tree(tmp_path, "except Exception:", header="# ruff: noqa: BLE001\n")
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:5:" in result.stdout and "BLE001" in result.stdout


def test_hc_agl_017_reasoned_noqa_passes_and_wrong_code_does_not(tmp_path):
    ok = _noqa_tree(tmp_path / "ok", "except Exception:  # noqa: BLE001 - degrade is intended")
    assert _run(ok, _empty_baseline(tmp_path)).returncode == 0
    multi = _noqa_tree(tmp_path / "multi", "except Exception:  # noqa: S110, BLE001 - intended")
    assert _run(multi, _empty_baseline(tmp_path)).returncode == 0
    wrong = _noqa_tree(tmp_path / "wrong", "except Exception:  # noqa: S110 - intended")
    result = _run(wrong, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "BLE001" in result.stdout


def test_hc_agl_018_syntax_error_is_not_reported_twice(tmp_path):
    root = _tree(tmp_path, {"modules/bad.py": "def (:\n"})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    findings = [ln for ln in result.stdout.splitlines() if ln.startswith("modules/bad.py:")]
    assert findings, result.stdout
    assert len(findings) == len(set(findings)), result.stdout  # no pass reports a site twice


def test_hc_agl_019_annotation_escapes_property_and_message(tmp_path):
    root = _tree(tmp_path, {"modules/a,b:c.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path), env={"GITHUB_ACTIONS": "true"})
    assert result.returncode == 1
    annotations = [ln for ln in result.stdout.splitlines() if ln.startswith("::error ")]
    assert annotations
    for ln in annotations:
        assert "a%2Cb%3Ac.py" in ln
        head = ln.split("::", 2)[1]
        assert head.count(",") == 2  # only the property separators survive


def test_hc_agl_020_ruff_exiting_2_makes_the_wrapper_exit_2(tmp_path):
    fake = tmp_path / "fake_ruff.py"
    fake.write_text(
        f"#!{sys.executable}\nimport sys\nprint('[]')\nsys.stderr.write('boom')\nsys.exit(2)\n",
        encoding="utf-8",
    )
    fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
    root = _tree(tmp_path, {"modules/ok.py": "X = 1\n"})
    result = _run(root, _empty_baseline(tmp_path), ruff=str(fake))
    assert result.returncode == 2, result.stdout + result.stderr


def test_hc_agl_021_new_top_level_package_and_scripts_dir_are_in_scope(tmp_path):
    root = _tree(tmp_path, {"newpkg/x.py": BROAD, "scripts/backup.py": SILENT})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "newpkg/x.py:4:" in result.stdout
    assert "scripts/backup.py:4:" in result.stdout


def test_hc_agl_022_tests_and_migrations_are_out_of_scope(tmp_path):
    root = _tree(tmp_path, {"tests/test_x.py": BROAD, "migrations/env.py": SILENT})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_023_stale_baseline_entry_fails_until_lowered(tmp_path):
    root = _tree(tmp_path, {"modules/site.py": BROAD})
    baseline = _write_baseline(root, tmp_path)
    (root / "modules" / "site.py").write_text("X = 1\n", encoding="utf-8")
    result = _run(root, baseline)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Baseline entry no longer matches: modules/site.py BLE001" in result.stdout
    assert "count 1, found 0" in result.stdout
    assert "scripts/baselines/ruff.json" in result.stdout
    assert _run(root, _empty_baseline(tmp_path)).returncode == 0


def test_hc_agl_024_baseline_count_above_found_is_stale(tmp_path):
    root = _tree(tmp_path, {"modules/site.py": BROAD})
    baseline = _write_baseline(root, tmp_path)
    text = baseline.read_text(encoding="utf-8")
    assert '"count": 1' in text
    baseline.write_text(text.replace('"count": 1', '"count": 2'), encoding="utf-8")
    result = _run(root, baseline)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "count 2, found 1" in result.stdout
    baseline.write_text(text, encoding="utf-8")
    assert _run(root, baseline).returncode == 0


def test_hc_agl_025_noqa_code_must_be_in_the_code_list(tmp_path):
    other = _noqa_tree(tmp_path / "other", "except Exception:  # noqa: S110 - not BLE001 - x")
    result = _run(other, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "BLE001" in result.stdout
    both = _tree(
        tmp_path / "both",
        {"modules/p.py": SILENT.replace("except Exception:", "except Exception:  # noqa: BLE001, S110 - x")},
    )
    result = _run(both, _empty_baseline(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr


def test_hc_agl_026_nested_tests_dir_inside_a_product_package_is_in_scope(tmp_path):
    root = _tree(tmp_path, {"modules/tests/x.py": BROAD})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/tests/x.py:4:" in result.stdout


BARE = "def f():\n    try:\n        return 1\n    except:\n        return 2\n"


def test_hc_agl_027_planted_bare_except_fails_with_agent_text(tmp_path):
    root = _tree(tmp_path, {"modules/planted.py": BARE})
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:4:" in result.stdout
    assert "E722" in result.stdout
    assert "Why banned" in result.stdout
    assert "Do not add the file to per-file-ignores" in result.stdout


def test_hc_agl_028_noqa_and_per_file_ignore_do_not_hide_e722(tmp_path):
    root = _noqa_tree(tmp_path / "noqa", "except:  # noqa: E722")
    result = _run(root, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "E722" in result.stdout
    ignored = _tree(tmp_path / "ignore", {"modules/planted.py": BARE})
    text = (ignored / "pyproject.toml").read_text(encoding="utf-8")
    header = "[tool.ruff.lint.per-file-ignores]\n"
    assert header in text
    text = text.replace(header, header + '"modules/planted.py" = ["E722"]\n')
    (ignored / "pyproject.toml").write_text(text, encoding="utf-8")
    result = _run(ignored, _empty_baseline(tmp_path))
    assert result.returncode == 1, result.stdout + result.stderr
    assert "E722" in result.stdout


E712_LINE = "    return query.filter(model.flag == True)"
E712_BODY = "def f(query, model):\n{line}\n"


def _e712_tree(tmp_path: Path, suffix: str = "") -> Path:
    body = E712_BODY.format(line=E712_LINE + suffix)
    return _tree(tmp_path, {"modules/planted.py": body})


def _assert_e712_fails_with_agent_text(result) -> None:
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:2:" in result.stdout
    assert "E712" in result.stdout
    assert "column.is_(True)" in result.stdout
    assert 'Do not add "# noqa: E712"' in result.stdout


def test_hc_agl_029_planted_e712_fails_with_agent_text(tmp_path):
    result = _run(_e712_tree(tmp_path), _empty_baseline(tmp_path))
    _assert_e712_fails_with_agent_text(result)
    assert "modules/planted.py:2:25 E712" in result.stdout


def test_hc_agl_030_bare_noqa_e712_does_not_hide_the_site(tmp_path):
    result = _run(_e712_tree(tmp_path, "  # noqa: E712"), _empty_baseline(tmp_path))
    _assert_e712_fails_with_agent_text(result)


def test_hc_agl_031_reasoned_noqa_e712_does_not_hide_the_site(tmp_path):
    result = _run(_e712_tree(tmp_path, "  # noqa: E712 - some reason"), _empty_baseline(tmp_path))
    _assert_e712_fails_with_agent_text(result)


def test_hc_agl_032_pyproject_ignores_do_not_hide_e712(tmp_path):
    per_file = _e712_tree(tmp_path / "per_file")
    text = (per_file / "pyproject.toml").read_text(encoding="utf-8")
    header = "[tool.ruff.lint.per-file-ignores]\n"
    assert header in text
    text = text.replace(header, header + '"modules/planted.py" = ["E712"]\n')
    (per_file / "pyproject.toml").write_text(text, encoding="utf-8")
    _assert_e712_fails_with_agent_text(_run(per_file, _empty_baseline(tmp_path)))
    global_ignore = _e712_tree(tmp_path / "global")
    path = global_ignore / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    header = "[tool.ruff.lint]\n"
    assert header in text
    path.write_text(text.replace(header, header + 'extend-ignore = ["E712"]\n', 1), encoding="utf-8")
    _assert_e712_fails_with_agent_text(_run(global_ignore, _empty_baseline(tmp_path)))


def test_hc_agl_033_baselined_e712_passes_and_a_second_copy_fails(tmp_path):
    root = _e712_tree(tmp_path)
    baseline = _write_baseline(root, tmp_path)
    assert '"code": "E712"' in baseline.read_text(encoding="utf-8")
    assert _run(root, baseline).returncode == 0
    body = E712_BODY.format(line=E712_LINE) + "\n\n" + E712_BODY.format(line=E712_LINE).replace(
        "def f(", "def f2("
    )
    (root / "modules" / "planted.py").write_text(body, encoding="utf-8")
    result = _run(root, baseline)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "modules/planted.py:6:" in result.stdout
    assert "E712" in result.stdout


# AGU-LINT-TID251: banned-api, with the allow-list enforced per module (not per code).
LLAMA_TEXT = "llama_cpp is banned outside core/llm."
NET_TEXT = "httpx, requests, aiohttp and urllib.request are banned in product code."
NETWORK_FORMS = (
    "import httpx\n",
    "import requests.adapters\n",
    "import aiohttp\n",
    "import urllib.request\n",
    "from urllib import request\n",
    "from urllib.request import urlopen\n",
)


def _tid251(tmp_path: Path, files: dict[str, str]):
    return _run(_tree(tmp_path, files), _empty_baseline(tmp_path))


def _assert_tid251_fails(result, path: str, text: str) -> None:
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"{path}:1:" in result.stdout
    assert "TID251" in result.stdout
    assert text in result.stdout
    assert "Why:" in result.stdout and "Fix:" in result.stdout


def test_hc_agl_034_planted_llama_cpp_outside_core_llm_fails_with_agent_text(tmp_path):
    for i, line in enumerate(("import llama_cpp\n", "from llama_cpp import Llama\n")):
        result = _tid251(tmp_path / str(i), {"modules/planted.py": line})
        _assert_tid251_fails(result, "modules/planted.py", LLAMA_TEXT)
        assert "core.model_runner.get_model_runner()" in result.stdout
        assert "core/llm/factory.py" in result.stdout


def test_hc_agl_035_planted_network_import_outside_the_two_files_fails_in_every_form(tmp_path):
    for i, line in enumerate(NETWORK_FORMS):
        result = _tid251(tmp_path / str(i), {"modules/planted.py": line})
        _assert_tid251_fails(result, "modules/planted.py", NET_TEXT)
        assert "core.llm.ollama_provider" in result.stdout, line
        assert "core.external_runner" in result.stdout, line


def test_hc_agl_036_allow_list_is_per_module_not_per_directory(tmp_path):
    # httpx is legal in core/llm/ollama_provider.py only, not in the rest of core/llm.
    result = _tid251(tmp_path / "a", {"core/llm/other.py": "import httpx\n"})
    _assert_tid251_fails(result, "core/llm/other.py", NET_TEXT)
    result = _tid251(tmp_path / "b", {"core/llm/sub/deep.py": "import requests\n"})
    _assert_tid251_fails(result, "core/llm/sub/deep.py", NET_TEXT)
    # llama_cpp is legal under core/llm only, not in external_runner.py or ollama_provider.py.
    result = _tid251(tmp_path / "c", {"core/external_runner.py": "import llama_cpp\n"})
    _assert_tid251_fails(result, "core/external_runner.py", LLAMA_TEXT)
    result = _tid251(tmp_path / "d", {"core/llm/ollama_provider.py": "import llama_cpp\n"})
    _assert_tid251_fails(result, "core/llm/ollama_provider.py", LLAMA_TEXT)
    # A same-named file elsewhere is not the allowed file.
    result = _tid251(tmp_path / "e", {"modules/ollama_provider.py": "import httpx\n"})
    _assert_tid251_fails(result, "modules/ollama_provider.py", NET_TEXT)


def test_hc_agl_037_the_allowed_places_pass(tmp_path):
    files = {
        "core/llm/llama_cpp_provider.py": "import llama_cpp\nfrom llama_cpp import Llama\n\nUSED = (llama_cpp, Llama)\n",
        "core/llm/sub/more.py": "import llama_cpp\n\nUSED = llama_cpp\n",
        "core/llm/ollama_provider.py": (
            "import urllib.request\nfrom urllib import request\n\nimport httpx\n\nUSED = (httpx, urllib, request)\n"
        ),
        "core/external_runner.py": "import aiohttp\nimport httpx\nimport requests\n\nUSED = (aiohttp, httpx, requests)\n",
    }
    result = _tid251(tmp_path, files)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "TID251" not in result.stdout


def test_hc_agl_038_noqa_and_pyproject_ignores_do_not_hide_tid251(tmp_path):
    for i, suffix in enumerate(("  # noqa: TID251", "  # noqa: TID251 - some reason", "  # noqa")):
        result = _tid251(tmp_path / str(i), {"modules/planted.py": "import httpx" + suffix + "\n"})
        _assert_tid251_fails(result, "modules/planted.py", NET_TEXT)
    ignored = _tree(tmp_path / "ignore", {"modules/planted.py": "import llama_cpp\n"})
    path = ignored / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    header = "[tool.ruff.lint.per-file-ignores]\n"
    assert header in text
    path.write_text(text.replace(header, header + '"modules/planted.py" = ["TID251"]\n'), encoding="utf-8")
    _assert_tid251_fails(_run(ignored, _empty_baseline(tmp_path)), "modules/planted.py", LLAMA_TEXT)
    file_level = _tid251(tmp_path / "file", {"modules/planted.py": "# ruff: noqa\nimport httpx\n"})
    assert file_level.returncode == 1, file_level.stdout + file_level.stderr
    assert "TID251" in file_level.stdout


def test_hc_agl_039_ruffs_own_selection_stays_fiw_and_the_real_tree_has_no_tid251_baseline():
    import tomllib

    config = tomllib.loads((BACKEND / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["ruff"]
    assert config["lint"]["select"] == ["F", "I", "W"]  # Q-RUFF-SET: TID251 is the wrapper's, not ruff's
    banned = config["lint"]["flake8-tidy-imports"]["banned-api"]
    assert set(banned) == {"llama_cpp", "httpx", "requests", "aiohttp", "urllib.request"}
    assert '"code": "TID251"' not in BASELINE.read_text(encoding="utf-8")
    result = _run(BACKEND, BASELINE)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "TID251" not in result.stdout


def _edit_pyproject(root: Path, old: str, new: str) -> None:
    path = root / "pyproject.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_hc_agl_040_pyproject_and_wrapper_allow_lists_must_agree_or_the_wrapper_exits_2(tmp_path):
    ok = {"modules/ok.py": "X = 1\n"}
    header = "[tool.ruff.lint.flake8-tidy-imports.banned-api]\n"
    missing = _tree(tmp_path / "missing", ok)
    _edit_pyproject(missing, header, "[tool.ruff.lint.flake8-tidy-imports.renamed]\n")
    result = _run(missing, _empty_baseline(tmp_path))
    assert result.returncode == 2, result.stdout + result.stderr
    assert "banned-api" in result.stderr
    extra = _tree(tmp_path / "extra", ok)
    _edit_pyproject(extra, header, header + '"socket".msg = "x"\n')
    result = _run(extra, _empty_baseline(tmp_path))
    assert result.returncode == 2, result.stdout + result.stderr
    assert "socket" in result.stderr
    narrowed = _tree(tmp_path / "narrowed", ok)
    _edit_pyproject(narrowed, '"core/external_runner.py" = ["I001", "TID251"]', '"core/external_runner.py" = ["I001"]')
    result = _run(narrowed, _empty_baseline(tmp_path))
    assert result.returncode == 2, result.stdout + result.stderr
    assert "per-file-ignores" in result.stderr
