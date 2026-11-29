"""
SPEC-115 SC-008 y SC-009: codigo de salida 75 de los entry points ante el limite
del proveedor, orden de `configure_failure_tracker` respecto de la sonda (FR-011)
y mensaje del aborto (FR-010). Sin red y sin dormir (reloj simulado, D15).
"""

import inspect
import logging
import sys
from collections.abc import Iterator
from dataclasses import replace

import pytest

from shared.display.formatting import format_abort_error
from shared.llm import (
    EXIT_RATE_LIMIT,
    FailureClass,
    LLMCallFailure,
    LLMConnectionError,
    LLMFailure,
    RunAborted,
    exit_code_for,
    get_failure_tracker,
)

ROLE = "task"
RATE_LIMIT_LOGGER = "shared.llm.rate_limit"


@pytest.fixture(autouse=True)
def _restore_rate_limit_logger() -> Iterator[logging.Logger]:
    """
    Cada test parte del logger de limite de tasa sin handlers ni nivel propios y lo
    deja como estaba: los `main()` llaman a `enable_rate_limit_console()` (F2).
    """
    rl_logger = logging.getLogger(RATE_LIMIT_LOGGER)
    handlers, level, propagate = list(rl_logger.handlers), rl_logger.level, rl_logger.propagate
    rl_logger.handlers = []
    rl_logger.setLevel(logging.NOTSET)
    try:
        yield rl_logger
    finally:
        rl_logger.handlers = handlers
        rl_logger.setLevel(level)
        rl_logger.propagate = propagate


def _rate_limit_failure(rol: str = ROLE) -> LLMFailure:
    return LLMFailure(FailureClass.infraestructura, rol, "RateLimitError", es_limite_tasa=True)


def _plain_failure(rol: str = ROLE) -> LLMFailure:
    return LLMFailure(FailureClass.infraestructura, rol, "APIConnectionError")


def _format_failure(rol: str) -> LLMFailure:
    return LLMFailure(FailureClass.formato, rol, "sin bloque")


def _abort_after(failures: list[LLMFailure], clave: str = "infraestructura") -> RunAborted:
    """
    Cuenta `failures` (un intento cada una) con umbral 0.5 sobre `clave` y devuelve el
    `RunAborted` que fija el propio contador al superarlo.
    """
    tracker = get_failure_tracker()
    rol = failures[-1].rol
    tracker.configure(
        thresholds={clave: {rol: 0.5}},
        min_attempts={rol: len(failures)},
    )
    for i, failure in enumerate(failures):
        tracker.record_attempt(rol, f"c{i}")
        tracker.record(replace(failure, case_id=f"c{i}"))
    with pytest.raises(RunAborted) as info:
        tracker.check_abort()
    return info.value


def _reflection_total_abort() -> RunAborted:
    """Reflexion: 3 de 4 fallas por limite de tasa; aborto por `total`."""
    failures = [_rate_limit_failure("reflection")] * 3 + [_format_failure("reflection")]
    return _abort_after(failures, clave="total")


def _connection_error(rate_limited: bool) -> LLMConnectionError:
    return LLMConnectionError(
        "sonda fallida",
        provider="azure",
        model="azure/gpt-4.1-mini",
        rate_limited=rate_limited,
    )


class TestExitCodeFor:
    def test_constant_is_75(self):
        assert EXIT_RATE_LIMIT == 75

    def test_abort_with_majority_of_rate_limit_failures_is_75(self):
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        assert exit_code_for(exc) == 75

    def test_abort_with_minority_of_rate_limit_failures_is_1(self):
        exc = _abort_after([_rate_limit_failure(), _plain_failure(), _plain_failure()])
        assert exit_code_for(exc) == 1

    def test_total_abort_counts_every_class_of_the_role(self):
        assert exit_code_for(_reflection_total_abort()) == 75

    def test_abort_without_tracker_state_is_1(self):
        exc = RunAborted(_plain_failure(), "umbral", conteo=1, intentos=1)
        assert exit_code_for(exc) == 1

    def test_probe_failure_rate_limited_is_75(self):
        assert exit_code_for(_connection_error(True)) == 75

    def test_probe_failure_not_rate_limited_is_1(self):
        assert exit_code_for(_connection_error(False)) == 1

    def test_other_exceptions_are_1(self):
        assert exit_code_for(RuntimeError("x")) == 1
        assert exit_code_for(LLMCallFailure(_plain_failure(), "x")) == 1


class TestAbortMessage:
    @staticmethod
    def _exc() -> RunAborted:
        return RunAborted(_rate_limit_failure(), "umbral", conteo=3, intentos=4)

    def test_rate_limited_adds_the_cause_and_the_code(self):
        message = format_abort_error(self._exc(), rate_limited=True)
        assert str(self._exc()) in message
        assert "limite de tasa del proveedor" in message
        assert "codigo 75" in message

    def test_default_message_is_unchanged(self):
        assert format_abort_error(self._exc()) == str(self._exc())
        assert "75" not in format_abort_error(self._exc(), rate_limited=False)


# ==================== entry points ====================


def _gepa_main(monkeypatch, raised: BaseException) -> int:
    from gepa_standalone import universal_optimizer as module

    def run(self, verbose=False):
        raise raised

    monkeypatch.setattr(module.UniversalOptimizer, "run", run)
    monkeypatch.setattr(sys, "argv", ["universal_optimizer"])
    with pytest.raises(SystemExit) as exc_info:
        module.main()
    return exc_info.value.code


def _dspy_main(monkeypatch, raised: BaseException) -> int:
    from dspy_gepa_poc import reflexio_declarativa as module

    def run(self):
        raise raised

    def init(self, config_path):
        pass

    def abort_message(self, exc):
        # El mensaje real lo arma el orquestador; aqui se usa su misma decision.
        return format_abort_error(exc, rate_limited=get_failure_tracker().is_rate_limit_abort())

    monkeypatch.setattr(module.ReflexioDeclarativa, "__init__", init)
    monkeypatch.setattr(module.ReflexioDeclarativa, "run", run)
    monkeypatch.setattr(module.ReflexioDeclarativa, "abort_message", abort_message)
    monkeypatch.setattr(sys, "argv", ["reflexio_declarativa", "--config", "x.yaml"])
    with pytest.raises(SystemExit) as exc_info:
        module.main()
    return exc_info.value.code


@pytest.fixture(params=["gepa", "dspy"])
def run_main(request, monkeypatch):
    """`main()` de cada entry point con `run` simulado que lanza la excepcion dada."""
    if request.param == "gepa":
        return lambda exc: _gepa_main(monkeypatch, exc)
    return lambda exc: _dspy_main(monkeypatch, exc)


class TestEntryPointsExitCode:
    def test_abort_two_of_three_rate_limit_exits_75(self, run_main):
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        assert run_main(exc) == 75

    def test_abort_one_of_three_rate_limit_exits_1(self, run_main):
        exc = _abort_after([_rate_limit_failure(), _plain_failure(), _plain_failure()])
        assert run_main(exc) == 1

    def test_reflection_total_three_of_four_exits_75(self, run_main):
        assert run_main(_reflection_total_abort()) == 75

    def test_probe_rate_limited_exits_75(self, run_main):
        assert run_main(_connection_error(True)) == 75

    def test_probe_not_rate_limited_exits_1(self, run_main):
        assert run_main(_connection_error(False)) == 1

    def test_abort_message_names_the_rate_limit_cause(self, run_main, capsys):
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        run_main(exc)
        out = capsys.readouterr()
        assert "codigo 75" in out.out + out.err


class TestOrchestratorAbortMessage:
    def test_gepa_orchestrator_flags_the_rate_limit(self):
        from gepa_standalone import universal_optimizer as module

        opt = module.UniversalOptimizer(config_path=None)
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        assert "codigo 75" in opt.abort_message(exc)

    def test_gepa_orchestrator_has_no_flag_without_rate_limit(self):
        from gepa_standalone import universal_optimizer as module

        opt = module.UniversalOptimizer(config_path=None)
        exc = _abort_after([_plain_failure(), _plain_failure(), _plain_failure()])
        assert "codigo 75" not in opt.abort_message(exc)

    def test_dspy_orchestrator_flags_the_rate_limit(self):
        from dspy_gepa_poc import reflexio_declarativa as module

        opt = object.__new__(module.ReflexioDeclarativa)
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        assert "codigo 75" in opt.abort_message(exc)


def _baseline_main(monkeypatch, tmp_path) -> int:
    """`main()` de `baseline_only` con una config inexistente: sale con 1 tras el arranque."""
    from dspy_gepa_poc.scripts import baseline_only

    missing = tmp_path / "no_existe.yaml"
    monkeypatch.setattr(sys, "argv", ["baseline_only", "--config", str(missing)])
    with pytest.raises(SystemExit) as exc_info:
        baseline_only.main()
    return exc_info.value.code


class TestMainsEnableRateLimitConsole:
    """FR-005 y SC-006 (F2): cada `main()` deja visible en consola la linea `INFO`."""

    @staticmethod
    def _printed(capsys) -> str:
        logging.getLogger(RATE_LIMIT_LOGGER).info("Limite de tasa: linea de prueba")
        return capsys.readouterr().out

    def test_logger_starts_without_console(self, capsys):
        assert "Limite de tasa: linea de prueba" not in self._printed(capsys)

    def test_gepa_main(self, monkeypatch, capsys):
        _gepa_main(monkeypatch, _connection_error(False))
        capsys.readouterr()
        assert "[INFO]  Limite de tasa: linea de prueba" in self._printed(capsys)

    def test_dspy_main(self, monkeypatch, capsys):
        _dspy_main(monkeypatch, _connection_error(False))
        capsys.readouterr()
        assert "[INFO]  Limite de tasa: linea de prueba" in self._printed(capsys)

    def test_baseline_only_main(self, monkeypatch, tmp_path, capsys):
        assert _baseline_main(monkeypatch, tmp_path) == 1
        capsys.readouterr()
        assert "[INFO]  Limite de tasa: linea de prueba" in self._printed(capsys)

    def test_console_is_scoped_to_its_logger(self, monkeypatch):
        root, parent = logging.getLogger(), logging.getLogger("shared.llm")
        before = (list(root.handlers), root.level, list(parent.handlers), parent.level)
        _gepa_main(monkeypatch, _connection_error(False))
        assert (list(root.handlers), root.level, list(parent.handlers), parent.level) == before


class TestBaselineOnlyExitCode:
    @staticmethod
    def _run(monkeypatch, tmp_path, exc: BaseException) -> int:
        from dspy_gepa_poc.scripts import baseline_only

        class _Fake:
            def __init__(self, path):
                pass

            def abort_message(self, e):
                return str(e)

        def boom(orchestrator):
            raise exc

        monkeypatch.setattr(baseline_only, "ReflexioDeclarativa", _Fake)
        monkeypatch.setattr(baseline_only, "_run_baseline", boom)
        return baseline_only.run_baseline(tmp_path / "x.yaml")

    def test_returns_75_on_rate_limit_abort(self, monkeypatch, tmp_path):
        exc = _abort_after([_rate_limit_failure(), _rate_limit_failure(), _plain_failure()])
        assert self._run(monkeypatch, tmp_path, exc) == 75

    def test_returns_1_without_rate_limit(self, monkeypatch, tmp_path):
        exc = _abort_after([_plain_failure(), _plain_failure(), _plain_failure()])
        assert self._run(monkeypatch, tmp_path, exc) == 1

    def test_probe_rate_limited_returns_75(self, monkeypatch, tmp_path, capsys):
        # F1 (FR-010, FR-011): un 429 persistente en la sonda de `setup_models`.
        assert self._run(monkeypatch, tmp_path, _connection_error(True)) == 75
        assert "sonda fallida" in capsys.readouterr().err

    def test_probe_not_rate_limited_returns_1(self, monkeypatch, tmp_path):
        assert self._run(monkeypatch, tmp_path, _connection_error(False)) == 1


# ==================== FR-011: orden y configuracion ====================


class TestGepaConfiguresTrackerBeforeProbe:
    class _StopError(Exception):
        pass

    def _run_with_calls(self, monkeypatch, tmp_path) -> list[str]:
        from gepa_standalone import universal_optimizer as module

        cfg = tmp_path / "c.yaml"
        cfg.write_text("case: {name: x}\n", encoding="utf-8")
        opt = module.UniversalOptimizer(config_path=str(cfg))
        calls: list[str] = []

        def record(name):
            return lambda *args, **kwargs: calls.append(name)

        def probe():
            calls.append("validate_llm_connections")
            raise self._StopError

        monkeypatch.setattr(opt, "load_config", lambda: {"failures": {}})
        monkeypatch.setattr(opt, "validate_config", record("validate_config"))
        monkeypatch.setattr(opt, "build_llm_configs", record("build_llm_configs"))
        monkeypatch.setattr(opt, "configure_failure_tracker", record("configure_failure_tracker"))
        monkeypatch.setattr(opt, "validate_llm_connections", probe)
        monkeypatch.setattr(module.Config, "apply_yaml_config", staticmethod(lambda c: None))
        with pytest.raises(self._StopError):
            opt.run()
        return calls

    def test_tracker_is_configured_once_and_before_the_probe(self, monkeypatch, tmp_path):
        calls = self._run_with_calls(monkeypatch, tmp_path)
        assert calls.count("configure_failure_tracker") == 1
        assert calls.index("build_llm_configs") < calls.index("configure_failure_tracker")
        assert calls.index("configure_failure_tracker") < calls.index("validate_llm_connections")

    def test_run_does_not_configure_the_tracker_a_second_time(self):
        from gepa_standalone import universal_optimizer as module

        source = inspect.getsource(module.UniversalOptimizer.run)
        assert source.count("self.configure_failure_tracker()") == 1


class TestConfigureFailureTrackerReadsRateLimitKeys:
    SECTION = {"rate_limit_retries": 2, "rate_limit_max_wait": 30}

    def test_gepa(self):
        from gepa_standalone import universal_optimizer as module

        opt = module.UniversalOptimizer(config_path=None)
        opt.config = {"failures": dict(self.SECTION)}
        opt.configure_failure_tracker()
        tracker = get_failure_tracker()
        assert (tracker.rate_limit_retries, tracker.rate_limit_max_wait) == (2, 30)

    def test_dspy(self):
        from dspy_gepa_poc import reflexio_declarativa as module

        class _Config:
            raw_config = {"failures": dict(self.SECTION)}

        opt = object.__new__(module.ReflexioDeclarativa)
        opt.config = _Config()
        opt.configure_failure_tracker()
        tracker = get_failure_tracker()
        assert (tracker.rate_limit_retries, tracker.rate_limit_max_wait) == (2, 30)
