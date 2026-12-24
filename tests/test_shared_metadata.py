"""
Unit tests for shared/logging/metadata.py.

Tests MetadataManager (3 levels), generate_seed, and collect_model_info.
"""

import json

import pytest

from shared.llm import LLMConfig
from shared.logging.metadata import (
    _MAX_SEED,
    FRAMEWORK_PACKAGES,
    MetadataManager,
    collect_framework_versions,
    collect_model_info,
    format_framework_versions,
    generate_seed,
    load_run_json,
    metrics_coverage,
    resolve_run_dir,
)


@pytest.fixture
def results_dir(tmp_path):
    """Provide a temporary results directory."""
    return tmp_path / "results"


@pytest.fixture
def manager(results_dir):
    return MetadataManager(results_dir)


@pytest.fixture
def sample_dataset(tmp_path):
    """Create a sample CSV file for hashing."""
    csv = tmp_path / "data.csv"
    csv.write_text("split,text,label\ntrain,hello,1\ndev,world,0\n", encoding="utf-8")
    return csv


# ==================== generate_seed ====================


class TestGenerateSeed:
    def test_returns_int(self):
        seed = generate_seed()
        assert isinstance(seed, int)

    def test_in_range(self):
        seed = generate_seed()
        assert 0 <= seed <= _MAX_SEED


# ==================== collect_model_info ====================


def _cfg(model, role="task", **kwargs):
    params = {
        "model": model,
        "api_key": "x",
        "temperature": 0.0,
        "max_tokens": 1000,
        "role": role,
    }
    params.update(kwargs)
    return LLMConfig(**params)


class TestCollectModelInfo:
    def test_returns_task_and_reflection_effective_params(self):
        task = _cfg("azure/gpt-4o")
        reflection = _cfg("azure/gpt-4o-mini", "reflection", temperature=0.7, max_tokens=2000)

        info = collect_model_info(task, reflection)

        assert info["task"] == task.effective_params()
        assert info["reflection"] == reflection.effective_params()
        assert info["task"]["model"] == "azure/gpt-4o"
        assert info["reflection"]["temperature"] == 0.7
        assert info["reflection"]["max_tokens"] == 2000
        assert "judge" not in info

    def test_without_reflection_role_the_key_is_omitted(self):
        """D-032: un entry point que solo usa `task` no tiene profesor."""
        task = _cfg("azure/gpt-4o")

        assert collect_model_info(task, None) == {"task": task.effective_params()}

    def test_anthropic_reports_what_is_sent(self):
        task = _cfg("anthropic/claude-opus-4-7", temperature=0.3, max_tokens=500)
        reflection = _cfg("anthropic/claude-opus-5-5", "reflection", effort="high")

        info = collect_model_info(task, reflection)

        assert info["task"]["temperature"] is None
        assert info["task"]["temperature_omitted"] is True
        assert info["task"]["temperature_requested"] == 0.3
        assert info["reflection"]["effort"] == "high"
        assert info["reflection"]["thinking"] == "adaptive"
        assert info["reflection"]["max_tokens"] >= 16000
        assert info["reflection"]["max_tokens_requested"] == 1000

    def test_per_call_max_tokens_and_judge(self):
        task = _cfg("anthropic/claude-haiku-4-5", max_tokens=2000)
        reflection = _cfg("anthropic/claude-haiku-4-5", "reflection")
        judge = _cfg("anthropic/claude-haiku-4-5", "reflection", max_tokens=2000)

        info = collect_model_info(
            task, reflection, judge_config=judge, task_max_tokens=400, judge_max_tokens=200
        )

        assert info["task"]["max_tokens"] == 400
        assert info["judge"]["max_tokens"] == 200
        assert info["reflection"]["max_tokens"] == 1000

    def test_is_json_serializable_and_has_no_secrets(self):
        task = _cfg("anthropic/claude-opus-5-5", api_key="sk-secret")

        info = collect_model_info(task, _cfg("azure/gpt-4o"))

        assert "sk-secret" not in json.dumps(info)


# ==================== Framework versions (SPEC-100 FR-009) ====================


class TestFrameworkVersions:
    def test_collects_every_package(self):
        versions = collect_framework_versions()
        assert set(versions) == set(FRAMEWORK_PACKAGES)
        assert versions["dspy"]  # instalado en el entorno de tests

    def test_missing_package_is_none(self, monkeypatch):
        monkeypatch.setattr(
            "shared.logging.metadata.FRAMEWORK_PACKAGES", ("paquete-que-no-existe-xyz",)
        )
        assert collect_framework_versions() == {"paquete-que-no-existe-xyz": None}

    def test_format_is_sorted_and_stable(self):
        a = format_framework_versions({"gepa": "0.1.4", "dspy": "3.5.0", "openai": None})
        b = format_framework_versions({"openai": None, "dspy": "3.5.0", "gepa": "0.1.4"})
        assert a == b == "dspy=3.5.0 gepa=0.1.4 openai=-"
        assert ";" not in a  # no rompe el delimitador del CSV


# ==================== Level 1: Environment ====================


class TestEnsureEnvironment:
    def test_creates_environment_json(self, manager, results_dir):
        path = manager.ensure_environment()

        assert path.exists()
        assert path == results_dir / ".metadata" / "environment.json"

        data = json.loads(path.read_text(encoding="utf-8"))
        assert "frameworks" in data
        assert "updated_at" in data

    def test_idempotent_no_rewrite(self, manager):
        path = manager.ensure_environment()
        mtime1 = path.stat().st_mtime_ns

        # Second call should not rewrite (same versions)
        path2 = manager.ensure_environment()
        mtime2 = path2.stat().st_mtime_ns

        assert mtime1 == mtime2

    def test_updates_on_version_change(self, manager, results_dir):
        path = manager.ensure_environment()

        # Tamper with versions to simulate a change
        data = json.loads(path.read_text(encoding="utf-8"))
        data["frameworks"]["dspy"] = "0.0.0-fake"
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        tampered = path.read_text(encoding="utf-8")

        # Should detect mismatch and rewrite with real versions
        manager.ensure_environment()
        updated = path.read_text(encoding="utf-8")

        assert updated != tampered
        reloaded = json.loads(updated)
        assert reloaded["frameworks"]["dspy"] != "0.0.0-fake"


# ==================== Level 2: Experiment ====================


class TestEnsureExperiment:
    def test_creates_experiment_meta(self, manager, results_dir, sample_dataset):
        path = manager.ensure_experiment(
            experiment_name="email_urgency",
            dataset_path=sample_dataset,
            base_config={"case": "email_urgency"},
        )

        assert path.exists()
        assert path == results_dir / "experiments" / "email_urgency.meta.json"

        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["total_runs"] == 1
        assert data["dataset_hash"] != ""
        assert data["experiment_name"] == "email_urgency"

    def test_increments_total_runs(self, manager, sample_dataset):
        cfg = {"case": "test"}
        manager.ensure_experiment("test_exp", sample_dataset, cfg)
        path = manager.ensure_experiment("test_exp", sample_dataset, cfg)

        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["total_runs"] == 2

    def test_detects_dataset_hash_change(self, manager, sample_dataset):
        cfg = {"case": "test"}
        manager.ensure_experiment("hash_exp", sample_dataset, cfg)

        # Modify dataset content
        sample_dataset.write_text("split,text,label\ntrain,changed,9\n", encoding="utf-8")
        path = manager.ensure_experiment("hash_exp", sample_dataset, cfg)

        data = json.loads(path.read_text(encoding="utf-8"))
        assert data.get("dataset_hash_changed") is True
        assert "previous_dataset_hash" in data

    def test_refreshes_dataset_path_preserving_created_at_and_total_runs(
        self, manager, results_dir, sample_dataset
    ):
        """D-034c: re-ejecutar actualiza dataset_path y preserva created_at/total_runs."""
        meta_path = manager.ensure_experiment("portable_exp", sample_dataset, {"case": "portable"})
        initial = json.loads(meta_path.read_text(encoding="utf-8"))
        initial["dataset_path"] = "/old/linux/path/portable.csv"
        meta_path.write_text(json.dumps(initial, indent=2), encoding="utf-8")

        updated_path = manager.ensure_experiment(
            "portable_exp", sample_dataset, {"case": "portable"}
        )

        data = json.loads(updated_path.read_text(encoding="utf-8"))
        assert data["dataset_path"] == str(sample_dataset)
        assert data["created_at"] == initial["created_at"]
        assert data["total_runs"] == 2


# ==================== Level 3: Run ====================


class TestCreateRun:
    def test_creates_run_json(self, manager, tmp_path):
        run_dir = tmp_path / "runs" / "email_urgency" / "run_001"
        models = {
            "task": {"model": "azure/gpt-4o", "temperature": 0.0, "max_tokens": 1000},
            "reflection": {"model": "azure/gpt-4o-mini", "temperature": 0.7, "max_tokens": 2000},
        }

        path = manager.create_run(
            run_dir=run_dir,
            experiment_name="email_urgency",
            seed=42,
            models=models,
        )

        assert path.exists()
        assert path == run_dir / "run.json"

        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["seed"] == 42
        assert data["experiment_name"] == "email_urgency"
        assert data["models"]["task"]["model"] == "azure/gpt-4o"
        assert "created_at" in data
        # SPEC-100 FR-009: las versiones de librerias quedan en cada corrida
        assert data["frameworks"] == collect_framework_versions()
        # usage omitted when not provided
        assert "usage" not in data

    def test_creates_run_json_with_usage(self, manager, tmp_path):
        run_dir = tmp_path / "runs" / "demo" / "run_001"
        usage = {
            "task": {"calls": 10, "prompt_tokens": 1000, "completion_tokens": 200},
            "reflection": {"calls": 3, "prompt_tokens": 900, "completion_tokens": 150},
            "total_tokens": 2250,
            "cost_usd": 0.01234,
        }
        path = manager.create_run(
            run_dir=run_dir,
            experiment_name="demo",
            seed=1,
            models={"task": {}, "reflection": {}},
            usage=usage,
        )
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["usage"]["total_tokens"] == 2250
        assert data["usage"]["cost_usd"] == 0.01234
        assert data["usage"]["task"]["prompt_tokens"] == 1000

    def test_does_not_create_empty_dir_if_serialization_fails(self, manager, tmp_path):
        run_dir = tmp_path / "runs" / "broken_run"
        with pytest.raises(TypeError):
            manager.create_run(
                run_dir=run_dir,
                experiment_name="demo",
                seed=1,
                models={"task": object()},
            )
        assert not run_dir.exists()


class TestCreateRunFailures:
    """SPEC-104 FR-008 / D8: estado, conteos, casos entrada_dato y n_evaluados / n_total."""

    SNAPSHOT_ABORTED = {
        "counts": {"presupuesto": {"task": 3}},
        "attempts": {"task": 20},
        "unique_cases": {"task": 20},
        "entrada_dato": ["val:4", "val:7"],
        "aborted": True,
        "abort": {
            "clase": "presupuesto",
            "rol": "task",
            "conteo": 3,
            "intentos": 20,
            "causa": "length",
            "motivo": "Tasa 3/20 supera el umbral 0.05",
        },
    }

    def _create(self, manager, tmp_path, **kwargs):
        path = manager.create_run(
            run_dir=tmp_path / "run",
            experiment_name="demo",
            seed=1,
            models={"task": {}, "reflection": {}},
            **kwargs,
        )
        return json.loads(path.read_text(encoding="utf-8"))

    def test_status_defaults_to_completed(self, manager, tmp_path):
        data = self._create(manager, tmp_path)
        assert data["status"] == "completed"
        assert "abort" not in data and "failures" not in data

    def test_aborted_run_records_class_role_count_and_cause(self, manager, tmp_path):
        data = self._create(manager, tmp_path, status="aborted", failures=self.SNAPSHOT_ABORTED)
        assert data["status"] == "aborted"
        assert data["abort"] == {
            "clase": "presupuesto",
            "rol": "task",
            "conteo": 3,
            "causa": "length",
        }
        assert data["failures"]["counts"] == {"presupuesto": {"task": 3}}
        assert data["failures"]["entrada_dato"] == ["val:4", "val:7"]

    def test_completed_run_has_null_abort_and_the_counts(self, manager, tmp_path):
        snapshot = {**self.SNAPSHOT_ABORTED, "aborted": False, "abort": None}
        data = self._create(manager, tmp_path, status="completed", failures=snapshot)
        assert data["status"] == "completed"
        assert data["abort"] is None
        assert data["failures"]["attempts"] == {"task": 20}

    def test_metrics_coverage_is_n_evaluados_over_n_total(self, manager, tmp_path):
        from shared.scoring import summarize

        summaries = {
            "baseline": summarize([[("a", 1.0, True), ("b", 0.0, False), ("c", 0.0, True)]]),
            "test": summarize([]),
        }
        data = self._create(manager, tmp_path, metrics=metrics_coverage(summaries))
        assert data["metrics"]["baseline"] == {"n_evaluados": 2, "n_total": 3}
        assert data["metrics"]["test"] == {"n_evaluados": 0, "n_total": 0}

    def test_invalid_status_is_rejected(self, manager, tmp_path):
        with pytest.raises(ValueError, match="status"):
            self._create(manager, tmp_path, status="done")

    def test_paired_delta_is_saved_and_omitted_when_none(self, manager, tmp_path):
        """H-08 (FR-008): `paired_delta` se guarda en `run.json` cuando se pasa y se
        omite en corridas sin delta (p. ej. abortadas)."""
        from shared.scoring import paired_delta, summarize

        base = summarize([[("a", 0.0, True), ("b", 1.0, True), ("c", 0.0, False)]])
        opt = summarize([[("a", 1.0, True), ("b", 1.0, True), ("c", 1.0, True)]])
        delta = paired_delta(base, opt)

        data = self._create(manager, tmp_path, paired_delta=delta.to_dict())
        assert data["paired_delta"] == {
            "delta": pytest.approx(0.5),
            "baseline_score": pytest.approx(0.5),
            "optimized_score": pytest.approx(1.0),
            "n_pareados": 2,
            "sin_casos_evaluados": False,
        }

        aborted = self._create(
            manager,
            tmp_path / "aborted",
            status="aborted",
            failures=self.SNAPSHOT_ABORTED,
        )
        assert "paired_delta" not in aborted


# ==================== SPEC-111 FR-001: resolve_run_dir / load_run_json ====================


class TestResolveRunDir:
    @pytest.mark.parametrize("value", [None, "", "   ", "N/A", " N/A "])
    def test_empty_like_values_give_none(self, tmp_path, value):
        assert resolve_run_dir(tmp_path, value) is None

    def test_relative_value_is_joined_to_results_dir(self, tmp_path):
        assert resolve_run_dir(tmp_path, "runs/demo/r1") == tmp_path / "runs" / "demo" / "r1"

    def test_backslashes_are_normalized(self, tmp_path):
        value = "runs" + chr(92) + "demo" + chr(92) + "r1"
        assert resolve_run_dir(tmp_path, value) == tmp_path / "runs" / "demo" / "r1"


class TestLoadRunJson:
    def test_none_dir_gives_none(self):
        assert load_run_json(None) is None

    def test_missing_file_gives_none(self, tmp_path):
        assert load_run_json(tmp_path) is None

    def test_broken_json_gives_none(self, tmp_path):
        (tmp_path / "run.json").write_text("{not json", encoding="utf-8")
        assert load_run_json(tmp_path) is None

    def test_non_object_json_gives_none(self, tmp_path):
        (tmp_path / "run.json").write_text("[1, 2]", encoding="utf-8")
        assert load_run_json(tmp_path) is None

    def test_valid_object_is_returned(self, tmp_path):
        (tmp_path / "run.json").write_text('{"models": {"task": {}}}', encoding="utf-8")
        assert load_run_json(tmp_path) == {"models": {"task": {}}}


# --- SPEC-111 FR-010: compare_role_params / format_param_diff ---------------


def _pcfg(**kw):
    base = {
        "model": "azure/gpt-4.1-mini",
        "role": "task",
        "api_key": "k",
        "api_base": "https://x.openai.azure.com",
    }
    base.update(kw)
    return LLMConfig(**base)


class TestCompareRoleParams:
    def test_clean_cuando_coincide(self):
        from shared.logging.metadata import compare_role_params

        cur = _pcfg().effective_params()
        diff = compare_role_params(cur, dict(cur))
        assert diff.clean
        assert not diff.missing and not diff.differences and not diff.unverifiable

    @pytest.mark.parametrize(
        "field,value",
        [
            ("model", "azure/otro"),
            ("provider", "openai"),
            ("endpoint_host", "otro.host"),
            ("temperature", 0.123),
            ("effort", "high"),
            ("thinking", "adaptive"),
            ("max_tokens", 4321),
        ],
    )
    def test_cada_campo_por_separado(self, field, value):
        from shared.logging.metadata import compare_role_params

        cur = _pcfg().effective_params()
        rec = dict(cur)
        rec[field] = value
        diff = compare_role_params(cur, rec)
        assert not diff.clean
        assert diff.differences == ((field, value, cur[field]),)
        assert diff.unverifiable == ()

    def test_clave_ausente_es_no_verificable(self):
        from shared.logging.metadata import compare_role_params

        cur = _pcfg().effective_params()
        rec = {k: v for k, v in cur.items() if k not in ("effort", "provider")}
        diff = compare_role_params(cur, rec)
        assert set(diff.unverifiable) == {"effort", "provider"}
        assert diff.differences == ()
        assert not diff.clean

    def test_null_igual_a_null(self):
        from shared.logging.metadata import compare_role_params

        cur = _pcfg().effective_params()
        assert cur["effort"] is None
        rec = dict(cur)
        rec["effort"] = None
        assert compare_role_params(cur, rec).clean

    @pytest.mark.parametrize("recorded", [None, "x", ["a"]])
    def test_recorded_ausente_es_missing(self, recorded):
        from shared.logging.metadata import compare_role_params

        diff = compare_role_params(_pcfg().effective_params(), recorded)
        assert diff.missing and not diff.clean
        assert diff.differences == () and diff.unverifiable == ()


class TestFormatParamDiff:
    def test_limpio_no_imprime(self):
        from shared.logging.metadata import compare_role_params, format_param_diff

        cur = _pcfg().effective_params()
        assert format_param_diff(compare_role_params(cur, dict(cur))) == []

    def test_diferencia_y_no_verificable(self):
        from shared.logging.metadata import compare_role_params, format_param_diff

        cur = _pcfg().effective_params()
        rec = {k: v for k, v in cur.items() if k != "provider"}
        rec["model"] = "azure/otro"
        lines = format_param_diff(compare_role_params(cur, rec))
        assert lines[0] == "[WARN] task.model: run='azure/otro' vigente='azure/gpt-4.1-mini'"
        assert lines[1].startswith("[WARN] task: campos no verificables en run.json")
        assert "provider" in lines[1]
        assert len(lines) == 2

    def test_missing(self):
        from shared.logging.metadata import compare_role_params, format_param_diff

        lines = format_param_diff(compare_role_params(_pcfg().effective_params(), None))
        assert lines == ["[WARN] task: run.json sin models.task; configuracion no verificable"]

    def test_sc004_ida_y_vuelta_y_un_solo_warn_por_campo(self):
        from shared.logging.metadata import compare_role_params, format_param_diff

        base = {"temperature": 0.1, "max_tokens": 4000}
        recorded = collect_model_info(_pcfg(**base), _pcfg(role="reflection"))["task"]
        same = _pcfg(**base).effective_params()
        assert format_param_diff(compare_role_params(same, recorded)) == []
        for kw in (
            {"model": "azure/gpt-4.1"},
            {"api_base": "https://otro.openai.azure.com"},
            {"temperature": 0.2},
            {"max_tokens": 5000},
        ):
            changed = _pcfg(**{**base, **kw})
            lines = format_param_diff(compare_role_params(changed.effective_params(), recorded))
            assert len(lines) == 1, (kw, lines)
            assert next(iter(kw)).replace("api_base", "endpoint_host") in lines[0]

    @pytest.mark.parametrize(
        "kw,field", [({"effort": "high"}, "effort"), ({"thinking": "off"}, "thinking")]
    )
    def test_sc004_effort_y_thinking_claude(self, kw, field):
        from shared.logging.metadata import compare_role_params, format_param_diff

        model = "anthropic/claude-sonnet-5-5"
        # max_tokens fijo: el piso de thinking adaptativo no debe mover otro campo.
        base = {"model": model, "api_base": None, "max_tokens": 16000}
        recorded = collect_model_info(_pcfg(**base), _pcfg(role="reflection"))["task"]
        changed = _pcfg(**base, **kw)
        lines = format_param_diff(compare_role_params(changed.effective_params(), recorded))
        assert len(lines) == 1 and f"task.{field}" in lines[0]


# --- SPEC-111 4-fix-1: R1 (run.json anterior a SPEC-103) y R6 (strip) --------


class TestCompareRoleParamsLegacyRequested:
    """FR-010: sin `temperature_requested`, el run guardo los valores pedidos."""

    @staticmethod
    def _current():
        return _pcfg(model="azure/gpt-5-mini", temperature=0.1, max_tokens=4000).effective_params()

    def _legacy(self, **over):
        cur = self._current()
        rec = {
            "model": "azure/gpt-5-mini",
            "provider": cur["provider"],
            "endpoint_host": cur["endpoint_host"],
            "temperature": 0.1,
            "max_tokens": 4000,
            "effort": cur["effort"],
            "thinking": cur["thinking"],
        }
        rec.update(over)
        return rec

    def test_reasoning_azure_no_da_falsa_diferencia(self):
        from shared.logging.metadata import compare_role_params

        cur = self._current()
        assert cur["temperature"] == 1.0 and cur["max_tokens"] == 16000  # lo enviado
        assert compare_role_params(cur, self._legacy()).differences == ()

    def test_pedido_distinto_difiere_y_muestra_el_pedido(self):
        from shared.logging.metadata import compare_role_params

        cur = self._current()
        diff = compare_role_params(cur, self._legacy(temperature=0.5, max_tokens=2000))
        assert diff.differences == (("temperature", 0.5, 0.1), ("max_tokens", 2000, 4000))

    def test_formato_nuevo_sigue_comparando_lo_enviado(self):
        from shared.logging.metadata import compare_role_params

        cur = self._current()
        recorded = {**cur, "temperature": 0.1}  # trae temperature_requested
        assert compare_role_params(cur, recorded).differences == (("temperature", 0.1, 1.0),)


def test_resolve_run_dir_aplica_strip_al_valor(tmp_path):
    assert resolve_run_dir(tmp_path, "  runs/demo/r1  ") == tmp_path / "runs" / "demo" / "r1"
