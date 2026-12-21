"""
SPEC-125 FR-001 / SC-007 (plan D3): lo que depende del proveedor vive en
`shared/llm/providers/`.

- `TestNoProviderLogicOutsideProfiles` recorre con `ast` los modulos de
  `shared/` fuera de `shared/llm/providers/` y falla ante comparaciones con
  nombres de proveedor o ante claves que solo existen en el pedido de un
  proveedor. Lista blanca: `shared/utils/check_deployments.py` (solo Azure). Los
  nombres de paquete de `shared/llm/failures.py` (`__module__`) se excluyen por
  forma; `"thinking"` no se busca (clave del esquema comun de `run.json`).
- `TestRegistry` fija el registro: perfiles propios de `azure`, `openai`,
  `anthropic` y `gemini`, y `DEFAULT` sin host ni restricciones para un proveedor no
  registrado.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from shared.llm.providers import normalize_model_id, profile_for, provider_of

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "shared"
PROVIDERS_DIR = SHARED / "llm" / "providers"
ALLOWED_FILES = frozenset({"shared/utils/check_deployments.py"})
PROVIDER_NAMES = frozenset({"anthropic", "gemini", "azure", "openai"})
REQUEST_ONLY_KEYS = frozenset({"output_config", "thinkingConfig", "reasoning_effort"})
_STR_METHODS = frozenset({"startswith", "endswith"})


def _is_provider_literal(node: ast.AST) -> bool:
    """Literal de proveedor (`"azure"`, `"azure/"`), o tupla/lista/set que lo contiene."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.lower().rstrip("/") in PROVIDER_NAMES
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return any(_is_provider_literal(elt) for elt in node.elts)
    return False


def _reads_module_name(node: ast.AST) -> bool:
    """True si la expresion lee `__module__` (nombre de paquete, no de proveedor)."""
    return any(isinstance(n, ast.Attribute) and n.attr == "__module__" for n in ast.walk(node))


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = node.body
            if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                ids.add(id(body[0].value))
    return ids


def provider_logic(source: str) -> list[str]:
    """Hallazgos de FR-001 en un modulo: `linea: descripcion`."""
    tree = ast.parse(source)
    docstrings = _docstring_nodes(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            if any(_is_provider_literal(o) for o in operands) and not any(
                _reads_module_name(o) for o in operands
            ):
                found.append(f"{node.lineno}: comparacion con nombre de proveedor")
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _STR_METHODS
            and any(_is_provider_literal(a) for a in node.args)
        ):
            found.append(f"{node.lineno}: {node.func.attr} con nombre de proveedor")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and node.value in REQUEST_ONLY_KEYS
            and id(node) not in docstrings
        ):
            found.append(f"{node.lineno}: clave de pedido {node.value!r}")
    return found


def _shared_modules() -> list[Path]:
    return sorted(
        path
        for path in SHARED.rglob("*.py")
        if "__pycache__" not in path.parts
        and PROVIDERS_DIR not in path.parents
        and path.relative_to(REPO).as_posix() not in ALLOWED_FILES
    )


class TestNoProviderLogicOutsideProfiles:
    def test_shared_has_no_provider_logic_outside_profiles(self) -> None:
        findings = {
            path.relative_to(REPO).as_posix(): hits
            for path in _shared_modules()
            if (hits := provider_logic(path.read_text(encoding="utf-8")))
        }
        assert findings == {}

    def test_scan_covers_shared_but_not_profiles(self) -> None:
        scanned = {p.relative_to(REPO).as_posix() for p in _shared_modules()}
        assert "shared/llm/config.py" in scanned
        assert "shared/utils/seed_protocol.py" in scanned
        assert not any(p.startswith("shared/llm/providers/") for p in scanned)
        assert "shared/utils/check_deployments.py" not in scanned

    @pytest.mark.parametrize(
        "source",
        [
            "if provider_of(m) != 'anthropic': pass",
            "if provider_of(m) == 'GEMINI': pass",
            "ok = p in ('azure', 'openai')",
            "ok = model.startswith('anthropic/')",
            "ok = model.endswith(('x', 'gemini/'))",
            "effort = sent.get('output_config')",
            "kwargs['thinkingConfig'] = {}",
            "kwargs = {'reasoning_effort': 'low'}",
        ],
    )
    def test_detector_flags_provider_logic(self, source: str) -> None:
        assert provider_logic(source)

    @pytest.mark.parametrize(
        "source",
        [
            # Clave del esquema comun de effective_params()/run.json.
            "mode = data['thinking']",
            # Nombre de paquete Python, excluido por forma (failures.py).
            "ok = c.__module__.split('.')[0] in ('openai', 'litellm')",
            # Tupla de datos, no comparacion (metadata.FRAMEWORK_PACKAGES).
            "FRAMEWORK_PACKAGES = ('dspy', 'gepa', 'litellm', 'openai')",
            # Docstring que nombra una clave de pedido.
            "def f():\n    '''Envia output_config.'''\n",
        ],
    )
    def test_detector_ignores_legitimate_code(self, source: str) -> None:
        assert provider_logic(source) == []

    def test_detector_flags_request_key_outside_docstring(self) -> None:
        source = "def f():\n    '''Envia output_config.'''\n    return 'output_config'\n"
        assert provider_logic(source) == ["3: clave de pedido 'output_config'"]


class TestRegistry:
    @pytest.mark.parametrize(
        ("model", "name", "host", "requires_base", "own_endpoint", "tracks"),
        [
            ("azure/gpt-4.1-mini", "azure", None, True, False, False),
            ("openai/gpt-4o-mini", "openai", "api.openai.com", False, False, False),
            ("gpt-4o-mini", "openai", "api.openai.com", False, False, False),
            ("anthropic/claude-sonnet-5-5", "anthropic", "api.anthropic.com", False, True, True),
            (
                "gemini/gemini-3.8-flash",
                "gemini",
                "generativelanguage.googleapis.com",
                False,
                True,
                True,
            ),
            ("bedrock/anthropic.claude-v2", "default", None, False, False, False),
        ],
    )
    def test_profile_data(self, model, name, host, requires_base, own_endpoint, tracks) -> None:
        profile = profile_for(model)
        assert profile.name == name
        assert profile.default_host == host
        assert profile.requires_api_base is requires_base
        assert profile.own_endpoint is own_endpoint
        assert profile.tracks_reasoning is tracks

    def test_unregistered_provider_has_no_restrictions(self) -> None:
        profile = profile_for("bedrock/gpt-5")
        kwargs = {"model": "bedrock/gpt-5", "temperature": 0.2, "max_tokens": 10}
        constrained = profile.constrain(kwargs, "bedrock/gpt-5", None, "default")

        assert constrained.kwargs == kwargs
        assert constrained.kwargs is not kwargs
        assert (constrained.effort, constrained.thinking, constrained.thinking_param) == (
            None,
            None,
            None,
        )
        assert profile.is_reasoning("bedrock/gpt-5") is False
        assert provider_of("bedrock/gpt-5") == "bedrock"

    @pytest.mark.parametrize(
        ("model", "expected"),
        [
            ("Azure/Gpt-4o", "gpt-4o"),
            ("anthropic/claude-opus-5-5-20260514", "claude-opus-5-5"),
            ("claude-haiku-5-5-20260101", "claude-haiku-5-5"),
            ("claude-opus-5-5-preview", "claude-opus-5-5-preview"),
            ("bedrock/x", "bedrock/x"),
            ("", ""),
        ],
    )
    def test_normalize_model_id(self, model, expected) -> None:
        assert normalize_model_id(model) == expected

    @pytest.mark.parametrize(
        "model",
        [
            "azure/gpt-4.1-mini",
            "openai/gpt-5-mini",
            "gpt-4o-mini",
            "anthropic/claude-sonnet-5-5",
            "bedrock/x",
        ],
    )
    def test_only_gemini_defines_engine_capabilities(self, model) -> None:
        # FR-019: anthropic/azure/openai/default MUST NOT definirlas (solo Gemini).
        assert profile_for(model).engine_capabilities(model) is None
