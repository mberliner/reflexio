"""Tests de SPEC-111 FR-009 a FR-012: overrides de `models:`, verificacion contra run.json.

Sin red: configuraciones sinteticas y mocks que fallan si se llama a DSPy/LLM.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from shared.llm import LLMConfig, LLMConnectionError
from shared.logging.metadata import collect_model_info


def _cfg(**kw) -> LLMConfig:
    base = {
        "model": "azure/gpt-4.1-mini",
        "role": "task",
        "api_key": "secret-key-123",
        "api_base": "https://x.openai.azure.com",
    }
    base.update(kw)
    return LLMConfig(**base)


def _write_run(run_dir: Path, task_cfg: LLMConfig) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    models = collect_model_info(task_cfg, _cfg(role="reflection"))
    (run_dir / "run.json").write_text(json.dumps({"models": models}), encoding="utf-8")


def _boom(*_a, **_k):
    raise AssertionError("no debe llamarse a configure_dspy")


class _StopError(Exception):
    """Corta el flujo justo despues de `configure_dspy` en los tests."""


class TestModelsOverrides:
    def test_solo_presentes(self):
        from dspy_gepa_poc.config import models_overrides

        raw = {"models": {"temperature": 0.1, "otra": 1, "cache": False}}
        assert models_overrides(raw) == {"temperature": 0.1, "cache": False}

    def test_sin_models_o_nulo(self):
        from dspy_gepa_poc.config import models_overrides

        assert models_overrides({}) == {}
        assert models_overrides({"models": None}) == {}

    def test_dict_nuevo(self):
        from dspy_gepa_poc.config import models_overrides

        models = {"max_tokens": 4000}
        out = models_overrides({"models": models})
        assert out == models and out is not models

    def test_effort_y_thinking_no_se_admiten(self):
        from dspy_gepa_poc.config import models_overrides

        assert models_overrides({"models": {"effort": "high", "thinking": "off"}}) == {}

    def test_setup_models_conserva_su_efecto(self, monkeypatch):
        from dspy_gepa_poc.reflexio_declarativa import ReflexioDeclarativa

        monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_API_KEY", "k")
        monkeypatch.setenv("LLM_API_BASE", "https://x.openai.azure.com")
        orch = ReflexioDeclarativa.__new__(ReflexioDeclarativa)
        raw = {"models": {"temperature": 0.1, "max_tokens": 4000}}
        orch.config = type("C", (), {"raw_config": raw})()
        orch.configure_failure_tracker = lambda: None
        monkeypatch.setattr(LLMConfig, "validate", lambda self: None)
        monkeypatch.setattr(LLMConfig, "validate_connection", lambda self: True)
        monkeypatch.setattr("dspy_gepa_poc.reflexio_declarativa.configure_dspy", lambda lm: None)
        orch.setup_models(roles=("task",))
        assert orch.task_config.temperature == 0.1
        assert orch.task_config.max_tokens == 4000


class TestVerifyTaskConfig:
    def test_sin_diferencias_no_imprime_warn_ni_credencial(self, tmp_path, capsys):
        from dspy_gepa_poc.config import verify_task_config

        cfg = _cfg(temperature=0.1, max_tokens=4000)
        _write_run(tmp_path / "run", cfg)
        assert verify_task_config(cfg, tmp_path / "run", strict=True) is True
        out = capsys.readouterr().out
        assert "[WARN]" not in out
        assert "Conexion: task | azure | azure/gpt-4.1-mini | x.openai.azure.com" in out
        assert "secret-key-123" not in out

    def test_diferencia_sin_strict_avisa_y_sigue(self, tmp_path, capsys):
        from dspy_gepa_poc.config import verify_task_config

        _write_run(tmp_path / "run", _cfg())
        assert verify_task_config(_cfg(model="azure/gpt-4.1"), tmp_path / "run", False) is True
        out = capsys.readouterr().out
        assert "[WARN] task.model:" in out
        assert "[ERROR]" not in out

    def test_strict_diferencia_aborta(self, tmp_path, capsys):
        from dspy_gepa_poc.config import verify_task_config

        _write_run(tmp_path / "run", _cfg())
        assert verify_task_config(_cfg(model="azure/gpt-4.1"), tmp_path / "run", True) is False
        out = capsys.readouterr().out
        assert "[ERROR] --strict" in out and "run.json" in out

    def test_strict_no_verificable_aborta(self, tmp_path, capsys):
        from dspy_gepa_poc.config import verify_task_config

        cfg = _cfg()
        run = tmp_path / "run"
        run.mkdir()
        keep = ("model", "temperature", "max_tokens")
        old = {k: v for k, v in cfg.effective_params().items() if k in keep}
        (run / "run.json").write_text(json.dumps({"models": {"task": old}}), encoding="utf-8")
        assert verify_task_config(cfg, run, strict=True) is False
        assert "no verificables" in capsys.readouterr().out
        assert verify_task_config(cfg, run, strict=False) is True

    def test_strict_run_json_faltante_aborta(self, tmp_path, capsys):
        from dspy_gepa_poc.config import verify_task_config

        run = tmp_path / "run"
        run.mkdir()
        assert verify_task_config(_cfg(), run, strict=True) is False
        assert f"run.json ausente en {run}" in capsys.readouterr().out
        assert verify_task_config(_cfg(), run, strict=False) is True

    @pytest.mark.parametrize("models", ["x", ["task"], {"task": "x"}, {"task": ["x"]}])
    def test_models_o_task_que_no_es_objeto_es_no_verificable(self, tmp_path, capsys, models):
        """R3 (FR-011): un `run.json` con forma inesperada no lanza; es no verificable."""
        from dspy_gepa_poc.config import verify_task_config

        run = tmp_path / "run"
        run.mkdir()
        (run / "run.json").write_text(json.dumps({"models": models}), encoding="utf-8")
        assert verify_task_config(_cfg(), run, strict=False) is True
        assert "[WARN] task: run.json sin models.task" in capsys.readouterr().out
        assert verify_task_config(_cfg(), run, strict=True) is False

    def test_r1_run_json_anterior_a_spec_103_solo_avisa_no_verificables(self, tmp_path, capsys):
        """R1: copia del `run.json` de Fast_Gate_v1_20260523 (azure/gpt-5-mini, 0.1, 4000)."""
        from dspy_gepa_poc.config import verify_task_config

        cfg = _cfg(model="azure/gpt-5-mini", temperature=0.1, max_tokens=4000)
        old = {"model": "azure/gpt-5-mini", "temperature": 0.1, "max_tokens": 4000}
        run = tmp_path / "run"
        run.mkdir()
        (run / "run.json").write_text(json.dumps({"models": {"task": old}}), encoding="utf-8")
        assert verify_task_config(cfg, run, strict=False) is True
        out = capsys.readouterr().out
        warns = [ln for ln in out.splitlines() if ln.startswith("[WARN]")]
        assert len(warns) == 1 and "campos no verificables" in warns[0]
        assert "temperature" not in warns[0] and "max_tokens" not in warns[0]

    def test_valida_antes_de_comparar(self, tmp_path):
        from dspy_gepa_poc.config import verify_task_config

        with pytest.raises(LLMConnectionError):
            verify_task_config(_cfg(api_key=None), tmp_path, strict=False)


class TestRunInferenceStrict:
    def _prepare(self, tmp_path, monkeypatch, current: LLMConfig, recorded: LLMConfig):
        import dspy_gepa_poc.run_inference as ri

        run = tmp_path / "run"
        _write_run(run, recorded)
        snapshot = {"models": {"temperature": 0.1}, "signature": {"inputs": [], "outputs": []}}
        (run / "config_snapshot.yaml").write_text(yaml.safe_dump(snapshot), encoding="utf-8")
        seen: dict = {}

        def fake_from_env(role, **overrides):
            seen["overrides"] = overrides
            return current

        monkeypatch.setattr(ri.LLMConfig, "from_env", staticmethod(fake_from_env))
        monkeypatch.setattr(ri, "configure_dspy", _boom)
        monkeypatch.setattr(ri, "load_dotenv", lambda *a, **k: None)
        return ri, run, seen

    def test_strict_modelo_distinto_devuelve_2_sin_configure(self, tmp_path, monkeypatch, capsys):
        current = _cfg(model="azure/gpt-4.1", temperature=0.1)
        ri, run, seen = self._prepare(tmp_path, monkeypatch, current, _cfg(temperature=0.1))
        assert ri.run_production_inference(str(run), strict=True) == 2
        assert "task.model" in capsys.readouterr().out
        assert seen["overrides"] == {"temperature": 0.1}

    def test_caso_limpio_sin_warn_y_lm_con_los_models_del_snapshot(
        self, tmp_path, monkeypatch, capsys
    ):
        import dspy_gepa_poc.run_inference as ri

        run = tmp_path / "run"
        _write_run(run, _cfg(temperature=0.1, max_tokens=4000))
        snapshot = {"models": {"temperature": 0.1, "max_tokens": 4000}}
        (run / "config_snapshot.yaml").write_text(yaml.safe_dump(snapshot), encoding="utf-8")
        monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_API_KEY", "secret-key-123")
        monkeypatch.setenv("LLM_API_BASE", "https://x.openai.azure.com")
        monkeypatch.setattr(ri, "load_dotenv", lambda *a, **k: None)
        received: list = []

        def fake_configure(lm):
            received.append(lm)
            raise _StopError

        monkeypatch.setattr(ri, "configure_dspy", fake_configure)
        with pytest.raises(_StopError):
            ri.run_production_inference(str(run), strict=True)
        out = capsys.readouterr().out
        assert "[WARN]" not in out and "[ERROR]" not in out
        assert len(received) == 1
        params = received[0].engine.params
        assert params["temperature"] == 0.1
        assert 4000 in (params.get("max_tokens"), params.get("max_completion_tokens"))

    def test_run_inference_respeta_llm_max_tokens_task_sobre_snapshot(
        self, tmp_path, monkeypatch, capsys
    ):
        import dspy_gepa_poc.run_inference as ri

        run = tmp_path / "run"
        _write_run(run, _cfg(temperature=0.1, max_tokens=8000))
        snapshot = {"models": {"temperature": 0.1, "max_tokens": 4000}}
        (run / "config_snapshot.yaml").write_text(yaml.safe_dump(snapshot), encoding="utf-8")
        monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_API_KEY", "secret-key-123")
        monkeypatch.setenv("LLM_API_BASE", "https://x.openai.azure.com")
        monkeypatch.setenv("LLM_MAX_TOKENS_TASK", "8000")
        monkeypatch.setattr(ri, "load_dotenv", lambda *a, **k: None)
        received: list = []

        def fake_configure(lm):
            received.append(lm)
            raise _StopError

        monkeypatch.setattr(ri, "configure_dspy", fake_configure)
        with pytest.raises(_StopError):
            ri.run_production_inference(str(run), strict=True)
        out = capsys.readouterr().out
        assert "[WARN]" not in out and "[ERROR]" not in out
        assert received[0].engine.params["max_tokens"] == 8000

    def test_config_invalida_devuelve_1(self, tmp_path, monkeypatch):
        ri, run, _ = self._prepare(tmp_path, monkeypatch, _cfg(api_key=None), _cfg())
        assert ri.run_production_inference(str(run)) == 1

    def test_directorio_inexistente_devuelve_1(self, tmp_path):
        import dspy_gepa_poc.run_inference as ri

        assert ri.run_production_inference(str(tmp_path / "no")) == 1


class TestScripts:
    def test_fast_gate_strict_sin_run_dir_es_error_de_argumentos(self, monkeypatch):
        from dspy_gepa_poc.scripts import diagnose_fast_gate_rule as m

        monkeypatch.setattr("sys.argv", ["x", "--strict"])
        with pytest.raises(SystemExit) as exc:
            m.main()
        assert exc.value.code == 2

    def test_per_field_accuracy_verifica_antes_de_configure(self, tmp_path, monkeypatch):
        from dspy_gepa_poc.scripts import per_field_accuracy as m

        run = tmp_path / "run"
        run.mkdir()
        (run / "config_snapshot.yaml").write_text("models: {max_tokens: 777}\n", encoding="utf-8")
        (run / "optimized_program.json").write_text("{}", encoding="utf-8")
        order: list = []
        seen: dict = {}

        def fake_from_env(role, **overrides):
            seen.update(overrides)
            return _cfg()

        def fake_verify(cfg, run_dir, strict):
            order.append(("verify", strict))
            return False

        monkeypatch.setattr(m.LLMConfig, "from_env", staticmethod(fake_from_env))
        monkeypatch.setattr(m, "load_dotenv", lambda *a, **k: None)
        monkeypatch.setattr(m, "verify_task_config", fake_verify)
        monkeypatch.setattr(m, "configure_dspy", _boom)
        assert m.evaluate(run, strict=True) == 2
        assert order == [("verify", True)]
        assert seen == {"max_tokens": 777}

    def test_fast_gate_sin_run_dir_no_verifica_y_aplica_overrides(self, tmp_path, monkeypatch):
        """Sin `--run-dir`: no llama a `verify_task_config` y usa `models_overrides`."""
        from dspy_gepa_poc.scripts import diagnose_fast_gate_rule as m

        cfg_file = tmp_path / "fg.yaml"
        cfg_file.write_text("models: {temperature: 0.2, max_tokens: 999}\n", encoding="utf-8")
        seen: dict = {}

        def fake_from_env(role, **overrides):
            seen.update(overrides)
            return _cfg()

        def fake_configure(lm):
            raise _StopError

        def fail_verify(*_a, **_k):
            raise AssertionError("no debe verificar sin --run-dir")

        monkeypatch.setattr(m, "_CONFIG", cfg_file)
        monkeypatch.setattr(m.LLMConfig, "from_env", staticmethod(fake_from_env))
        monkeypatch.setattr(m, "load_dotenv", lambda *a, **k: None)
        monkeypatch.setattr(m, "verify_task_config", fail_verify)
        monkeypatch.setattr(m, "configure_dspy", fake_configure)
        with pytest.raises(_StopError):
            m.run(run_dir=None)
        assert seen == {"temperature": 0.2, "max_tokens": 999}

    def test_fast_gate_verifica_solo_con_run_dir(self, tmp_path, monkeypatch):
        from dspy_gepa_poc.scripts import diagnose_fast_gate_rule as m

        calls: list = []

        def fake_verify(cfg, run_dir, strict):
            calls.append(run_dir)
            return False

        monkeypatch.setattr(m.LLMConfig, "from_env", staticmethod(lambda r, **o: _cfg()))
        monkeypatch.setattr(m, "load_dotenv", lambda *a, **k: None)
        monkeypatch.setattr(m, "verify_task_config", fake_verify)
        monkeypatch.setattr(m, "configure_dspy", _boom)
        assert m.run(run_dir=str(tmp_path), strict=True) == 2
        assert calls == [tmp_path]

    def test_diagnose_rule_baseline_pilot_respeta_llm_max_tokens_task(self, tmp_path, monkeypatch):
        from dspy_gepa_poc.scripts import diagnose_rule_baseline as m

        cfg_file = tmp_path / "pilot.yaml"
        cfg_file.write_text(
            yaml.safe_dump(
                {
                    "case": {"name": "pilot"},
                    "models": {"temperature": 0.1, "max_tokens": 4000},
                    "signature": {"instruction": "x", "inputs": [], "outputs": []},
                    "data": {"csv_filename": "x.csv"},
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setenv("LLM_MODEL_TASK", "azure/gpt-4.1-mini")
        monkeypatch.setenv("LLM_API_KEY", "secret-key-123")
        monkeypatch.setenv("LLM_API_BASE", "https://x.openai.azure.com")
        monkeypatch.setenv("LLM_MAX_TOKENS_TASK", "8000")
        monkeypatch.setattr(m, "load_dotenv", lambda *a, **k: None)
        received: list = []

        def fake_configure(lm):
            received.append(lm)
            raise _StopError

        monkeypatch.setattr("shared.llm.dspy_lm.configure_dspy", fake_configure)
        with pytest.raises(_StopError):
            m._run_pilot(cfg_file, splits=["test"], repeats=1)
        assert received[0].engine.params["max_tokens"] == 8000
