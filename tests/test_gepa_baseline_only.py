"""`gepa_standalone.scripts.baseline_only` con configs y datasets reales, sin red."""

import json
import logging
from pathlib import Path

import litellm
import pytest
import yaml

from gepa_standalone.data.data_loader import load_gepa_data
from gepa_standalone.scripts import baseline_only
from gepa_standalone.universal_optimizer import UniversalOptimizer
from shared.llm import FailureClass, LLMConnectionError, LLMFailure, get_failure_tracker
from shared.llm.rate_limit import RATE_LIMIT_LOGGER
from tests.conftest import make_completion_response, patch_litellm_completion

CONFIGS = Path("gepa_standalone/experiments/configs").resolve()
CONFIG = CONFIGS / "rag_optimization_v2.yaml"
CONFIG_V3 = CONFIGS / "rag_optimization_v3.yaml"
CONFIG_V4 = CONFIGS / "rag_optimization_v4.yaml"
CONFIG_V5 = CONFIGS / "rag_optimization_v5.yaml"
CONFIG_V5_RAG = CONFIGS / "rag_optimization_v5_rag.yaml"
OPTIMIZATION_SETS = (
    "rag_qa.csv",
    "rag_qa_v2.csv",
    "rag_qa_v3.csv",
    "rag_qa_v4.csv",
    "rag_qa_v5.csv",
)
NON_RAG_CONFIG = CONFIGS / "email_urgency.yaml"
BLIND_SETS = ("rag_qa_blind_v1.csv", "rag_qa_blind_v2.csv")
BAD_KEY = "bad-key-VALUE"

# Los `main()` llaman a `enable_rate_limit_console()`, que toca un logger global.
pytestmark = pytest.mark.usefixtures("restore_rate_limit_logger")


@pytest.fixture(autouse=True)
def _clean_tracker():
    yield
    get_failure_tracker().reset()


@pytest.fixture
def judge_scores(mock_env, monkeypatch):
    """Sin sonda ni red; el juez responde los puntajes de la lista, en ciclo."""
    monkeypatch.setattr(UniversalOptimizer, "validate_llm_connections", lambda self, names: None)
    scores = [1.0]
    count = {"judge": 0}

    def fake_completion(*args, **kwargs):
        if "evaluador" not in kwargs["messages"][0]["content"]:
            return make_completion_response("GEN")
        score = scores[count["judge"] % len(scores)]
        count["judge"] += 1
        return make_completion_response(json.dumps({"puntaje": score, "razon": "r"}))

    monkeypatch.setattr("litellm.completion", fake_completion)
    return scores


def test_both_splits_with_repeats_and_output(judge_scores, tmp_path):
    path = tmp_path / "sub" / "out.json"

    assert baseline_only.run_baseline(CONFIG, output=path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["case"] == "rag_optimization_v2"
    assert len(data["splits"]["val"]["cases"]) == 10 * 3
    assert len(data["splits"]["test"]["cases"]) == 20 * 3
    assert data["usage"]["judge"]["calls"] == 90
    assert "telemetry" in data
    assert "reflection" not in data["telemetry"]
    assert data["telemetry"]["task"]["calls"] == 90
    assert data["telemetry"]["judge"]["calls"] == 90
    assert len(data["telemetry"]["task"]["latencies_s"]) == 90
    assert data["telemetry"]["task"]["latency_p95_s"] is not None
    assert data["cost_usd"] > 0
    assert set(data["models"]) == {"task", "judge"}
    assert "reflection" not in data["usage"]
    row = data["splits"]["test"]["cases"][0]
    assert row["output"]["generated_answer"] == "GEN" and row["output"]["judge_feedback"] == "r"


def test_single_split_reports_spread_between_repeats(judge_scores, tmp_path):
    judge_scores[:] = [1.0] * 10 + [0.5] * 10 + [0.75] * 10
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(CONFIG, ("val",), path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert list(data["splits"]) == ["val"]
    assert data["splits"]["val"]["spread_pts"] == pytest.approx(50.0)


def test_connection_error_returns_exit_code(judge_scores, monkeypatch, capsys):
    def fail(self, names):
        raise LLMConnectionError(message="sin conexion", provider="azure", model="m")

    monkeypatch.setattr(UniversalOptimizer, "validate_llm_connections", fail)

    assert baseline_only.run_baseline(CONFIG) == 1
    assert "sin conexion" in capsys.readouterr().err


def test_main_rejects_missing_config(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.argv", ["baseline_only", "--config", str(tmp_path / "no.yaml")])

    with pytest.raises(SystemExit) as exc:
        baseline_only.main()
    assert exc.value.code == 1


def test_v2_contexts_do_not_leak_from_train_to_new_cases():
    train, val, test = load_gepa_data("rag_qa_v2.csv", "question", ["context", "answer"])
    contexts = [{c["extracted"]["context"] for c in split} for split in (train, val[4:], test[2:])]

    assert (len(train), len(val), len(test)) == (9, 10, 20)
    assert not contexts[0] & contexts[1]
    assert not contexts[0] & contexts[2]
    assert not contexts[1] & contexts[2]


def test_v3_changes_only_train_and_the_case_blocked_by_azure():
    v2 = load_gepa_data("rag_qa_v2.csv", "question", ["context", "answer"])
    v3 = load_gepa_data("rag_qa_v3.csv", "question", ["context", "answer"])
    added = v3[0][9:]
    held_out = {c["extracted"]["context"] for split in v3[1:] for c in split}

    assert v3[0][:9] == v2[0] and v3[2] == v2[2]
    assert v2[1][0]["case_id"] == "val-01" and v3[1][:-1] == v2[1][1:]
    assert v3[1][-1]["case_id"] == "val-11"
    assert len(added) == 14
    assert not {c["extracted"]["context"] for c in added} & held_out


# ==================== Roles usados (SPEC-106 FR-005) ====================


@pytest.fixture
def provider(clear_env, mock_env, monkeypatch):
    """Proveedor simulado con la sonda activa: 401 si la credencial es `BAD_KEY`."""
    calls = []

    def fake(request, num_retries):
        calls.append(request)
        if request.get("api_key") == BAD_KEY:
            raise litellm.AuthenticationError(
                message="invalid credentials",
                llm_provider=request["model"].split("/")[0],
                model=request["model"],
            )
        is_judge = "evaluador" in request["messages"][0]["content"]
        reply = json.dumps({"puntaje": 1.0, "razon": "r"}) if is_judge else "normal"
        return make_completion_response(reply, model=request["model"])

    patch_litellm_completion(monkeypatch, fake)
    return calls


def _break_reflection(monkeypatch, how: str) -> None:
    if how == "ausente":
        monkeypatch.delenv("LLM_MODEL_REFLECTION")
    else:
        monkeypatch.setenv("LLM_MODEL_REFLECTION", "anthropic/claude-sonnet-5-5")
        monkeypatch.setenv("LLM_API_KEY_REFLECTION", BAD_KEY)


@pytest.mark.parametrize("how", ["ausente", "credencial_invalida"])
def test_non_rag_ignores_a_broken_reflection(provider, monkeypatch, tmp_path, how):
    _break_reflection(monkeypatch, how)
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(NON_RAG_CONFIG, ("val",), path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert set(data["models"]) == {"task"}
    assert data["cost_usd"] > 0
    assert {c["model"] for c in provider} == {"azure/gpt-4.1-mini"}


@pytest.mark.parametrize("how", ["ausente", "credencial_invalida"])
def test_rag_with_own_judge_ignores_a_broken_reflection(provider, monkeypatch, tmp_path, how):
    _break_reflection(monkeypatch, how)
    monkeypatch.setenv("LLM_MODEL_JUDGE", "azure/gpt-4.1")
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(CONFIG, ("val",), path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["models"]["judge"]["model"] == "azure/gpt-4.1"
    assert {c["model"] for c in provider} == {"azure/gpt-4.1-mini", "azure/gpt-4.1"}


def test_inherited_judge_is_probed_before_evaluating(provider, monkeypatch, capsys):
    """Sin sonda del profesor, la del juez heredado no puede omitirse (D13)."""
    _break_reflection(monkeypatch, "credencial_invalida")

    assert baseline_only.run_baseline(CONFIG) == 1

    assert len(provider) == 2  # solo las sondas de tarea y juez
    assert "LLM_API_KEY_REFLECTION" in capsys.readouterr().err


# ==================== Limite de tasa y aborto ====================


def _rate_limited(request):
    raise litellm.RateLimitError(
        message="rate limited", llm_provider="azure", model=request["model"]
    )


def test_rate_limited_probe_returns_75(provider, monkeypatch):
    patch_litellm_completion(monkeypatch, lambda request, num_retries: _rate_limited(request))

    assert baseline_only.run_baseline(CONFIG) == 75


def test_rate_limit_during_the_run_returns_75(judge_scores, monkeypatch, tmp_path):
    patch_litellm_completion(monkeypatch, lambda request, num_retries: _rate_limited(request))
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(CONFIG, output=path) == 75
    # El umbral salta despues de la primera repeticion: queda marcada como no evaluada.
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["completed"] is False and list(data["splits"]) == ["val"]
    assert not any(c["output"]["evaluated"] for c in data["splits"]["val"]["cases"])


def test_abort_flushes_the_pending_error(judge_scores, monkeypatch):
    failure = LLMFailure(FailureClass.configuracion, "task", "AuthenticationError")
    flushed = []

    def abort(*args):
        get_failure_tracker().abort(failure, "motivo")
        get_failure_tracker().check_abort()

    monkeypatch.setattr(baseline_only, "_run_splits", abort)
    monkeypatch.setattr(get_failure_tracker(), "flush_abort", lambda: flushed.append(True))

    assert baseline_only.run_baseline(CONFIG) == 1
    assert flushed == [True]


def test_main_enables_rate_limit_console(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr("sys.argv", ["baseline_only", "--config", str(tmp_path / "no.yaml")])
    with pytest.raises(SystemExit):
        baseline_only.main()
    capsys.readouterr()

    logging.getLogger(RATE_LIMIT_LOGGER).info("linea de prueba")

    assert "linea de prueba" in capsys.readouterr().out


# ==================== Datos: v3 y set ciego ====================


@pytest.mark.parametrize(
    ("config", "case", "prompt", "n_val"),
    [
        (CONFIG_V3, "rag_optimization_v3", "rag.json", 10),
        (CONFIG_V4, "rag_optimization_v4", "rag_v4_contexto.json", 16),
        (CONFIG_V5, "rag_optimization_v5", "rag_v4_contexto.json", 16),
        (CONFIG_V5_RAG, "rag_optimization_v5_rag", "rag.json", 16),
    ],
)
def test_later_rag_configs_run(judge_scores, tmp_path, config, case, prompt, n_val):
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(config, ("val",), path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["case"] == case and data["prompt"]["source"] == prompt
    assert len(data["splits"]["val"]["cases"]) == n_val * 3


@pytest.mark.parametrize(
    ("previous", "current", "sizes"),
    [
        ("rag_qa_v3.csv", "rag_qa_v4.csv", [31, 16, 20]),
        ("rag_qa_v4.csv", "rag_qa_v5.csv", [37, 16, 20]),
    ],
)
def test_new_version_only_adds_cases_with_new_policies(previous, current, sizes):
    columns = ["context", "answer"]
    old_splits = load_gepa_data(previous, "question", columns)
    new_splits = load_gepa_data(current, "question", columns)
    known = {c["extracted"]["context"] for split in old_splits for c in split}
    added = [
        {c["extracted"]["context"] for c in new[len(old) :]}
        for old, new in zip(old_splits, new_splits, strict=True)
    ]

    assert [len(split) for split in new_splits] == sizes
    assert all(new[: len(old)] == old for old, new in zip(old_splits, new_splits, strict=True))
    assert not (added[0] | added[1]) & known
    assert not added[0] & added[1]


def test_empty_split_is_skipped(judge_scores, tmp_path):
    """El set ciego solo tiene test: val vacio se saltea sin fallar."""
    config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    blind = {**config, "data": {**config["data"], "csv_filename": "rag_qa_blind_v1.csv"}}
    config_path = tmp_path / "blind.yaml"
    config_path.write_text(yaml.safe_dump(blind), encoding="utf-8")
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(config_path, output=path) == 0

    data = json.loads(path.read_text(encoding="utf-8"))
    assert list(data["splits"]) == ["test"]
    assert len(data["splits"]["test"]["cases"]) == 20 * 3


@pytest.mark.parametrize(
    ("blind_csv", "other"),
    [
        *((b, o) for b in BLIND_SETS for o in OPTIMIZATION_SETS),
        BLIND_SETS,
    ],
)
def test_blind_set_shares_nothing_with_the_other_datasets(blind_csv, other):
    columns = ["context", "answer"]
    train, val, blind = load_gepa_data(blind_csv, "question", columns)
    known = [c for split in load_gepa_data(other, "question", columns) for c in split]

    assert (len(train), len(val), len(blind)) == (0, 0, 20)
    assert len({c["case_id"] for c in blind}) == 20
    assert not {c["question"] for c in blind} & {c["question"] for c in known}
    assert not {c["extracted"]["context"] for c in blind} & {
        c["extracted"]["context"] for c in known
    }


# ==================== Prompt, dataset, train y guardado parcial ====================


def _system_prompts(monkeypatch, judge_reply: float = 1.0) -> list[str]:
    """Registra el prompt de sistema de cada llamada de tarea."""
    seen = []

    def fake(request, num_retries):
        system = request["messages"][0]["content"]
        if "evaluador" in system:
            return make_completion_response(json.dumps({"puntaje": judge_reply, "razon": "r"}))
        seen.append(system)
        return make_completion_response("GEN")

    patch_litellm_completion(monkeypatch, fake)
    return seen


@pytest.mark.parametrize("suffix", [".txt", ".json"])
def test_saved_prompt_on_another_dataset(judge_scores, monkeypatch, tmp_path, suffix):
    """Reevaluar el prompt de un run sobre el set ciego, sin YAML propio."""
    seen = _system_prompts(monkeypatch)
    text = "Prompt optimizado.\nCon dos lineas."
    prompt = tmp_path / f"final_prompt{suffix}"
    content = json.dumps({"system_prompt": text}) if suffix == ".json" else text
    prompt.write_text(content, encoding="utf-8")
    path = tmp_path / "out.json"

    code = baseline_only.run_baseline(
        CONFIG, ("test",), path, prompt_path=prompt, dataset="rag_qa_blind_v1.csv"
    )

    assert code == 0
    assert set(seen) == {text} and len(seen) == 20 * 3
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["dataset"] == "rag_qa_blind_v1.csv"
    assert data["prompt"] == {"source": str(prompt), "system_prompt": text}
    assert data["splits"]["test"]["cases"][0]["example"]["case_id"].startswith("blind-")


def test_output_records_the_config_prompt_and_dataset_by_default(judge_scores, tmp_path):
    path = tmp_path / "out.json"

    baseline_only.run_baseline(CONFIG, ("val",), path)

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["dataset"] == "rag_qa_v2.csv"
    assert data["prompt"]["source"] == "rag.json" and data["prompt"]["system_prompt"]


@pytest.mark.parametrize(
    ("name", "content"),
    [("p.txt", "  \n"), ("p.json", "{}"), ("p.json", "[]"), ("p.json", "no es json")],
)
def test_unusable_prompt_fails_before_any_call(judge_scores, monkeypatch, tmp_path, name, content):
    seen = _system_prompts(monkeypatch)
    prompt = tmp_path / name
    prompt.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError):
        baseline_only.run_baseline(CONFIG, prompt_path=prompt)
    assert seen == []


def test_unknown_dataset_fails_before_any_call(judge_scores, monkeypatch):
    seen = _system_prompts(monkeypatch)

    with pytest.raises(ValueError):
        baseline_only.run_baseline(CONFIG, dataset="no_existe.csv")
    assert seen == []


def test_main_passes_the_new_flags(judge_scores, monkeypatch, tmp_path):
    prompt, path = tmp_path / "p.txt", tmp_path / "out.json"
    prompt.write_text("P", encoding="utf-8")
    argv = ["baseline_only", "--config", str(CONFIG), "--split", "train"]
    argv += ["--prompt", str(prompt), "--dataset", "rag_qa_v3.csv", "--output", str(path)]
    monkeypatch.setattr("sys.argv", argv)

    with pytest.raises(SystemExit) as exc:
        baseline_only.main()

    assert exc.value.code == 0
    data = json.loads(path.read_text(encoding="utf-8"))
    assert list(data["splits"]) == ["train"]
    assert len(data["splits"]["train"]["cases"]) == 23 * 3
    assert data["prompt"]["system_prompt"] == "P" and data["completed"] is True


def test_main_rejects_missing_prompt(monkeypatch, tmp_path):
    argv = ["baseline_only", "--config", str(CONFIG), "--prompt", str(tmp_path / "no.txt")]
    monkeypatch.setattr("sys.argv", argv)

    with pytest.raises(SystemExit) as exc:
        baseline_only.main()
    assert exc.value.code == 1


@pytest.mark.parametrize(
    ("flag", "value", "message"),
    [("--prompt", "roto.json", "roto.json"), ("--dataset", "no_existe.csv", "validation failed")],
)
def test_main_reports_bad_input_without_traceback(
    judge_scores, monkeypatch, tmp_path, capsys, flag, value, message
):
    (tmp_path / "roto.json").write_text("no es json", encoding="utf-8")
    value = str(tmp_path / value) if flag == "--prompt" else value
    monkeypatch.setattr("sys.argv", ["baseline_only", "--config", str(CONFIG), flag, value])

    with pytest.raises(SystemExit) as exc:
        baseline_only.main()

    assert exc.value.code == 1
    captured = capsys.readouterr()
    assert message in captured.out + captured.err


def test_main_does_not_hide_internal_errors(judge_scores, monkeypatch):
    """Un `ValueError` durante la corrida no es un error de entrada: conserva su traceback."""

    def boom(*args):
        raise ValueError("bug")

    monkeypatch.setattr(baseline_only, "_run_splits", boom)
    monkeypatch.setattr("sys.argv", ["baseline_only", "--config", str(CONFIG)])

    with pytest.raises(ValueError, match="bug"):
        baseline_only.main()


def test_abort_keeps_the_finished_repeats(judge_scores, monkeypatch, tmp_path):
    """Val completo y 1 de 3 repeticiones de test: lo pagado queda en el JSON."""
    calls = {"task": 0}

    def fake(request, num_retries):
        if "evaluador" in request["messages"][0]["content"]:
            return make_completion_response(json.dumps({"puntaje": 1.0, "razon": "r"}))
        calls["task"] += 1
        if calls["task"] > 10 * 3 + 20:
            raise litellm.AuthenticationError(
                message="invalid", llm_provider="azure", model=request["model"]
            )
        return make_completion_response("GEN")

    patch_litellm_completion(monkeypatch, fake)
    path = tmp_path / "out.json"

    assert baseline_only.run_baseline(CONFIG, output=path) == 1

    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["completed"] is False
    assert data["splits"]["val"]["repeats_done"] == 3
    assert data["splits"]["test"]["repeats_done"] == 1
    assert len(data["splits"]["test"]["cases"]) == 20
    assert data["cost_usd"] > 0
