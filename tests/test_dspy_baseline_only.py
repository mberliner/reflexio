"""Tests de `dspy_gepa_poc.scripts.baseline_only` y del set ciego de triage de factibilidad."""

import csv
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import dspy
import pytest

from dspy_gepa_poc import CSVDataLoader, DynamicModuleFactory
from dspy_gepa_poc.scripts import baseline_only
from shared.llm import LLMConfig
from shared.llm.usage import get_tracker

REPO = Path(__file__).resolve().parent.parent
CONFIG = REPO / "dspy_gepa_poc" / "configs" / "flujo_intents_triage_factibilidad.yaml"
DATASETS = REPO / "dspy_gepa_poc" / "datasets"
BLIND_CSV = "flujo_intents_triage_factibilidad_blind_v1.csv"
ORIG_CSV = "flujo_intents_triage_factibilidad.csv"


def _stub_setup_models(monkeypatch, model: str = "azure/gpt-4.1-mini"):
    """Evita llamadas de red en `setup_models` manteniendo `task_config` real."""

    def fake_setup(self, roles=("task",)):
        assert roles == ("task",)
        self.configure_failure_tracker()
        get_tracker().reset()
        self.task_config = LLMConfig(model=model, api_key="test-key", api_base="https://x.test")
        self.reflection_config = None
        self.reflection_lm = None

    monkeypatch.setattr(baseline_only.ReflexioDeclarativa, "setup_models", fake_setup)


def _stub_evaluate(monkeypatch, captured: dict):
    """Reemplaza `dspy.evaluate.Evaluate` capturando el student y las instrucciones cargadas."""

    class FakeEvaluate:
        def __init__(self, devset, metric, num_threads=1, display_progress=True):
            self.devset = devset
            self.metric = metric

        def __call__(self, student):
            captured["instructions"] = {
                name: pred.signature.instructions for name, pred in student.named_predictors()
            }
            captured["devset_len"] = len(self.devset)
            rows = []
            for ex in self.devset:
                pred = dspy.Prediction(
                    factibilidad=ex.factibilidad,
                    razonamiento="ok",
                )
                score = float(bool(self.metric(ex, pred)))
                rows.append((ex, pred, score))
            return SimpleNamespace(results=rows)

    monkeypatch.setattr(baseline_only, "Evaluate", FakeEvaluate)


def test_run_baseline_loads_saved_program_and_custom_dataset(monkeypatch, tmp_path):
    """`--program` carga las instrucciones guardadas y `--dataset` evalua el CSV ciego."""
    _stub_setup_models(monkeypatch)
    captured: dict = {}
    _stub_evaluate(monkeypatch, captured)

    # Construir y guardar un programa DSPy real con instrucciones modificadas.
    orch_cfg = baseline_only.ReflexioDeclarativa(str(CONFIG)).config.raw_config
    module = DynamicModuleFactory.create_module(orch_cfg["signature"], predictor_type="cot")
    custom_instruction = "INSTRUCCION_OPTIMIZADA_DE_PRUEBA"
    for _, pred in module.named_predictors():
        pred.signature = pred.signature.with_instructions(custom_instruction)
    prog_path = tmp_path / "optimized_program.json"
    module.save(str(prog_path))

    out_path = tmp_path / "out.json"
    code = baseline_only.run_baseline(
        CONFIG,
        splits=("test",),
        output=out_path,
        program_path=prog_path,
        dataset=BLIND_CSV,
    )
    assert code == 0
    assert captured["devset_len"] == 37
    assert any(inst == custom_instruction for inst in captured["instructions"].values())

    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["dataset"] == BLIND_CSV
    assert payload["program"] == str(prog_path)
    assert "telemetry" in payload
    assert set(payload["telemetry"]["task"]) >= {
        "calls",
        "reasoning_tokens",
        "reasoning_zero_calls",
        "retries",
        "latencies_s",
        "latency_mean_s",
        "latency_p50_s",
        "latency_p95_s",
    }
    assert payload["splits"]["test"]["ratio"] == "37/37"
    cases = payload["splits"]["test"]["cases"]
    assert len(cases) == 37
    assert all("grupo" in c and "humano" in c for c in cases)
    assert sum(1 for c in cases if c["grupo"] == "ambiguo") == 1


def test_run_baseline_invalid_program_and_dataset_fail_before_llm(monkeypatch, tmp_path):
    """Un programa invalido o dataset inexistente falla antes de tocar `setup_models`."""
    called = False

    def boom(*_args, **_kwargs):
        nonlocal called
        called = True
        raise AssertionError("setup_models no debe ejecutarse con entradas invalidas")

    monkeypatch.setattr(baseline_only.ReflexioDeclarativa, "setup_models", boom)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{roto", encoding="utf-8")
    with pytest.raises(baseline_only.InputError):
        baseline_only.run_baseline(CONFIG, program_path=bad_json)
    assert not called

    with pytest.raises(baseline_only.InputError):
        baseline_only.run_baseline(CONFIG, dataset="no_existe_blind.csv")
    assert not called


def test_main_rejects_missing_program_with_exit_1(monkeypatch, tmp_path):
    missing = tmp_path / "no_existe.json"
    monkeypatch.setattr(
        "sys.argv",
        ["baseline_only", "--config", str(CONFIG), "--program", str(missing)],
    )
    with pytest.raises(SystemExit) as exc:
        baseline_only.main()
    assert exc.value.code == 1


def test_blind_v1_dataset_contract_and_isolation():
    """El set ciego tiene 36+1 casos validos, inputs aislados y sin solapamiento con v1."""
    loader = CSVDataLoader()
    train, val, test = loader.load_dataset(BLIND_CSV, input_keys=["ficha"])
    assert len(train) == 0
    assert len(val) == 0
    assert len(test) == 37
    for ex in test:
        # El modelo solo debe ver `ficha`, nunca `grupo`, `humano`, `par_id` ni `factibilidad`.
        assert set(ex.inputs().keys()) == {"ficha"}
        assert ex.gold_verificado == "si"
        assert ex.case_id not in ex.ficha

    with (DATASETS / ORIG_CSV).open(encoding="utf-8") as f:
        orig_decs = {
            line
            for row in csv.DictReader(f)
            for line in row["ficha"].splitlines()
            if line.startswith("Declaracion del intent:")
        }
    with (DATASETS / BLIND_CSV).open(encoding="utf-8") as f:
        blind_rows = list(csv.DictReader(f))
        blind_decs = {
            line
            for row in blind_rows
            for line in row["ficha"].splitlines()
            if line.startswith("Declaracion del intent:")
        }
    assert orig_decs.isdisjoint(blind_decs)
    main_rows = [r for r in blind_rows if r["grupo"] != "ambiguo"]
    assert len(main_rows) == 36
    assert sum(r["factibilidad"] == "avanza_fast_gate" for r in main_rows) == 12
    assert sum(r["factibilidad"] == "avanza_con_redisenio" for r in main_rows) == 12
    assert sum(r["factibilidad"] == "no_avanza" for r in main_rows) == 12


def test_building_the_orchestrator_does_not_open_the_metrics_csv(monkeypatch):
    """SPEC-120: abrir el CSV puede reescribirlo; `baseline_only` no registra corridas."""
    opened = MagicMock()
    monkeypatch.setattr("dspy_gepa_poc.reflexio_declarativa.ResultsLogger", opened)

    orchestrator = baseline_only.ReflexioDeclarativa(str(CONFIG))

    assert orchestrator.logger is None
    opened.assert_not_called()
