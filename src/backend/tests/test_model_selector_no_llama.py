"""MODEL-SELECTOR-DORMANT-LLAMA: modules/model_selector.py must not load llama_cpp.

The dormant local loader (``load_model`` / ``load_model_async``) was removed
(owner TID251-PREREQ-Q). Until B-5 routes tiered interpretation through
ModelRunner (D7), ``get_model_for_inference`` returns the template fallback.
"""
import ast
import sys
import types
from pathlib import Path

import pytest

from modules import model_selector
from modules.model_selector import TIER_MODEL_CONFIG, ModelSelector


def _llama_cpp_hits(tree: ast.AST) -> list[str]:
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            hits += [f"import {a.name}" for a in node.names if a.name.split(".")[0] == "llama_cpp"]
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] == "llama_cpp":
                hits.append(f"from {node.module} import ...")
        elif isinstance(node, ast.Call):
            fn = node.func
            name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
            if name in {"import_module", "__import__"}:
                for arg in node.args:
                    if isinstance(arg, ast.Constant) and "llama_cpp" in str(arg.value):
                        hits.append(f"{name}({arg.value!r})")
    return hits


def test_hc_msdl_001_model_selector_has_no_llama_cpp_import():
    tree = ast.parse(Path(model_selector.__file__).read_text(encoding="utf-8"))
    assert _llama_cpp_hits(tree) == []


def test_hc_msdl_001_walker_sees_nested_and_dynamic_imports():
    # Non-vacuity: the walker must catch every form it claims to forbid.
    src = (
        "import llama_cpp\n"
        "def a():\n    from llama_cpp import Llama\n"
        "def b():\n    importlib.import_module('llama_cpp')\n"
        "def c():\n    __import__('llama_cpp')\n"
    )
    assert len(_llama_cpp_hits(ast.parse(src))) == 4


def test_hc_msdl_002_loader_methods_and_state_are_gone(tmp_path):
    assert not hasattr(ModelSelector, "load_model")
    assert not hasattr(ModelSelector, "load_model_async")
    selector = ModelSelector(models_path=str(tmp_path))
    for attr in ("_loaded_model", "_current_tier", "_load_lock"):
        assert not hasattr(selector, attr), attr


@pytest.mark.asyncio
async def test_hc_msdl_003_get_model_for_inference_never_constructs_llama(
    monkeypatch, tmp_path
):
    tier = next(t for t in TIER_MODEL_CONFIG if t != "template")
    models = tmp_path / "jane-doe-home" / "models"
    models.mkdir(parents=True)
    pattern = TIER_MODEL_CONFIG[tier].get("filename_pattern") or tier
    (models / f"x-{pattern}.gguf").write_bytes(b"GGUF")

    constructed = []
    fake_llama_cpp = types.ModuleType("llama_cpp")
    fake_llama_cpp.Llama = lambda **kw: constructed.append(kw) or object()
    monkeypatch.setitem(sys.modules, "llama_cpp", fake_llama_cpp)

    selector = ModelSelector(models_path=str(models))

    async def active_tier(self, profile_id, db):
        return tier

    monkeypatch.setattr(ModelSelector, "get_active_tier", active_tier)
    assert selector.is_model_available(tier)  # non-vacuous: a model IS on disk

    assert await selector.get_model_for_inference("p", db=None) == (None, "template")
    assert constructed == []
