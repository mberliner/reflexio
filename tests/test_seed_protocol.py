"""Tests del veredicto senal-vs-ruido de shared.utils.seed_protocol.

Cubre la funcion pura ``verdict`` (sin LLM ni subprocess): codifica el criterio
de exito de docs/PROTOCOLO_N_SEEDS.md. Cada test construye agregados sinteticos
en escala 0-100 (scale=1.0) y verifica el primario y los flags resultantes.
"""

import json

from shared.utils import seed_protocol as sp


def _agg(baseline, optimizado, robustez):
    """Arma el dict de agregados que consume ``verdict`` desde listas de scores."""
    return {
        "baseline": sp.summarize(baseline),
        "optimizado": sp.summarize(optimizado),
        "robustez": sp.summarize(robustez),
    }


class TestPrimario:
    def test_mejora_rangos_disjuntos_por_encima(self):
        new = _agg(baseline=[60, 62], optimizado=[88, 90], robustez=[88, 90])
        ref = _agg(baseline=[60, 62], optimizado=[80, 82], robustez=[80, 82])
        v = sp.verdict(new, ref, scale=1.0)
        assert v.primary == "MEJORA"
        assert "SOBREAJUSTE" not in v.flags
        assert "TECHO" not in v.flags

    def test_regresion_rangos_disjuntos_por_debajo(self):
        new = _agg(baseline=[60, 62], optimizado=[70, 72], robustez=[70, 72])
        ref = _agg(baseline=[60, 62], optimizado=[80, 82], robustez=[80, 82])
        v = sp.verdict(new, ref, scale=1.0)
        assert v.primary == "REGRESION"

    def test_ruido_rangos_solapados(self):
        new = _agg(baseline=[60, 62], optimizado=[79, 82], robustez=[79, 82])
        ref = _agg(baseline=[60, 62], optimizado=[80, 83], robustez=[80, 83])
        v = sp.verdict(new, ref, scale=1.0)
        assert v.primary == "RUIDO"

    def test_sin_referencia_cuando_before_vacio(self):
        new = _agg(baseline=[60, 62], optimizado=[70, 72], robustez=[70, 72])
        v = sp.verdict(new, {}, scale=1.0)
        assert v.primary == "SIN REFERENCIA"


class TestFlags:
    def test_techo_baseline_saturado_y_delta_plano(self):
        # baseline media 91 >= 85, Opt-Base ~ +0.5 <= 0.5 -> TECHO.
        new = _agg(baseline=[90, 92], optimizado=[91, 92], robustez=[90, 91])
        ref = _agg(baseline=[90, 92], optimizado=[90, 92], robustez=[90, 92])
        v = sp.verdict(new, ref, scale=1.0)
        assert "TECHO" in v.flags
        assert v.primary == "RUIDO"

    def test_no_techo_si_hay_gradiente(self):
        # baseline alto pero Opt-Base = +5 -> NO es techo (la optimizacion mueve).
        new = _agg(baseline=[86, 86], optimizado=[91, 91], robustez=[90, 91])
        ref = _agg(baseline=[86, 86], optimizado=[80, 82], robustez=[80, 82])
        v = sp.verdict(new, ref, scale=1.0)
        assert "TECHO" not in v.flags

    def test_sobreajuste_gap_val_test(self):
        # gap Opt(95.5) - Rob(80.5) = 15 > 3 -> SOBREAJUSTE.
        new = _agg(baseline=[60, 60], optimizado=[95, 96], robustez=[80, 81])
        ref = _agg(baseline=[60, 60], optimizado=[79, 82], robustez=[79, 82])
        v = sp.verdict(new, ref, scale=1.0)
        assert "SOBREAJUSTE" in v.flags

    def test_estabiliza_cuando_cae_el_rango(self):
        # rango nuevo (1) < rango referencia (4), disjunto y por encima -> MEJORA [ESTABILIZA].
        new = _agg(baseline=[60, 62], optimizado=[89, 90], robustez=[89, 90])
        ref = _agg(baseline=[60, 62], optimizado=[80, 84], robustez=[80, 84])
        v = sp.verdict(new, ref, scale=1.0)
        assert v.primary == "MEJORA"
        assert "ESTABILIZA" in v.flags


class TestComparabilidadModelos:
    """FR-008: la referencia previa debe igualar los modelos del lote nuevo."""

    @staticmethod
    def _row(task, prof):
        return {"Modelo Tarea": task, "Modelo Profesor": prof}

    def test_modelos_devuelve_la_terna_cruda(self):
        row = {
            "Modelo Tarea": " azure/gpt-4o ",
            "Modelo Profesor": "openai/gpt-4o",
            "Modelo Juez": "azure/gpt-4o",
        }
        assert sp._models(row) == ("azure/gpt-4o", "openai/gpt-4o", "azure/gpt-4o")
        assert sp._models({}) == ("", "", "")

    def test_azure_y_openai_del_mismo_modelo_son_distintos(self):
        before = [self._row("azure/gpt-4o", "p")]
        filtered, excluded = sp.filter_reference_by_models(
            before, [self._row("openai/gpt-4o", "p")]
        )
        assert filtered == [] and excluded == 1

    def test_cambiar_solo_el_juez_excluye_la_referencia(self):
        before = [{**self._row("t", "p"), "Modelo Juez": "azure/j1"}]
        new = [{**self._row("t", "p"), "Modelo Juez": "azure/j2"}]
        filtered, excluded = sp.filter_reference_by_models(before, new)
        assert filtered == [] and excluded == 1

    def test_fila_rag_sin_migrar_no_es_comparable_con_fila_nueva(self):
        before = [self._row("t", "p")]  # sin Modelo Juez
        new = [{**self._row("t", "p"), "Modelo Juez": "p"}]
        assert sp.filter_reference_by_models(before, new) == ([], 1)

    def test_no_filtra_sin_lote_nuevo(self):
        before = [self._row("azure/gpt-5-mini", "azure/gpt-5")]
        filtered, excluded = sp.filter_reference_by_models(before, [])
        assert filtered == before and excluded == 0

    def test_conserva_solo_filas_con_mismos_modelos(self):
        before = [
            self._row("azure/gpt-5-mini", "azure/gpt-5"),
            self._row("azure/gpt-5-mini", "azure/gpt-5"),
            self._row("azure/gpt-4.1-mini", "azure/gpt-5"),  # task distinto
        ]
        new_rows = [self._row("azure/gpt-5-mini", "azure/gpt-5")]
        filtered, excluded = sp.filter_reference_by_models(before, new_rows)
        assert len(filtered) == 2 and excluded == 1

    def test_excluye_todo_si_ningun_modelo_coincide(self):
        before = [self._row("azure/gpt-4.1-mini", "azure/gpt-5")]
        new_rows = [self._row("azure/gpt-5-mini", "azure/gpt-5")]
        filtered, excluded = sp.filter_reference_by_models(before, new_rows)
        assert filtered == [] and excluded == 1


class TestComparabilidadVersiones:
    """FR-009: la referencia previa debe igualar las versiones de librerias."""

    V_OLD = "dspy=3.2.1 gepa=0.0.27 litellm=1.108.5 openai=3.57.0"
    V_NEW = "dspy=3.5.0 gepa=0.1.4 litellm=1.108.5 openai=3.57.0"

    @staticmethod
    def _row(versions):
        return {"Versiones Librerias": versions}

    def test_excluye_filas_con_otras_versiones(self):
        before = [self._row(self.V_OLD), self._row(self.V_NEW), self._row(self.V_NEW)]
        vf = sp.filter_reference_by_versions(before, [self._row(self.V_NEW)])
        assert len(vf.rows) == 2 and vf.excluded == 1 and vf.cross == 0

    def test_cross_versions_conserva_y_cuenta(self):
        before = [self._row(self.V_OLD), self._row(self.V_NEW)]
        vf = sp.filter_reference_by_versions(before, [self._row(self.V_NEW)], cross_versions=True)
        assert len(vf.rows) == 2 and vf.excluded == 0 and vf.cross == 1

    def test_filas_legacy_sin_versiones_se_conservan_como_desconocidas(self):
        before = [self._row(""), {}]  # columna vacia o ausente (CSV previo a FR-009)
        vf = sp.filter_reference_by_versions(before, [self._row(self.V_NEW)])
        assert len(vf.rows) == 2 and vf.unknown == 2 and vf.excluded == 0

    def test_no_filtra_si_el_lote_nuevo_no_tiene_versiones(self):
        before = [self._row(self.V_OLD)]
        vf = sp.filter_reference_by_versions(before, [self._row("")])
        assert vf.rows == before and vf.excluded == vf.unknown == vf.cross == 0

    def test_report_advierte_exclusion_y_cross_versions(self, capsys):
        class _Info:
            framework = "dspy"
            eval_repeats = 1

            def label(self):
                return "demo"

        def row(run_id, versions, rob):
            return {
                "Run ID": run_id,
                "Modelo Tarea": "m",
                "Modelo Profesor": "p",
                "Baseline Score": "60",
                "Optimizado Score": "80",
                "Robustez Score": rob,
                "Versiones Librerias": versions,
            }

        before = [row("a", self.V_OLD, "80")]
        after = before + [row("b", self.V_NEW, "80")]
        sp.report(_Info(), before, after)
        out = capsys.readouterr().out
        assert "1 fila(s) excluidas por usar versiones" in out
        assert "SIN REFERENCIA" in out

        sp.report(_Info(), before, after, cross_versions=True)
        out = capsys.readouterr().out
        assert "--cross-versions: 1 fila(s)" in out
        assert "Veredicto: RUIDO" in out


class TestEscalaYRender:
    def test_scale_lleva_gepa_0_1_a_0_100(self):
        # Mismos numeros que TECHO pero en escala 0-1; scale=100 los normaliza.
        new = _agg(baseline=[0.90, 0.92], optimizado=[0.91, 0.92], robustez=[0.90, 0.91])
        ref = _agg(baseline=[0.90, 0.92], optimizado=[0.90, 0.92], robustez=[0.90, 0.92])
        v = sp.verdict(new, ref, scale=100.0)
        assert "TECHO" in v.flags

    def test_tag_concatena_primario_y_flags(self):
        verd = sp.Verdict(primary="RUIDO", flags=["TECHO", "ESTABILIZA"], reasons=[])
        assert verd.tag() == "RUIDO [TECHO] [ESTABILIZA]"

    def test_reasons_no_vacio(self):
        new = _agg(baseline=[60, 62], optimizado=[88, 90], robustez=[88, 90])
        ref = _agg(baseline=[60, 62], optimizado=[80, 82], robustez=[80, 82])
        v = sp.verdict(new, ref, scale=1.0)
        assert v.reasons and all(isinstance(r, str) for r in v.reasons)


# --- SPEC-111 1b: comparabilidad por effort/thinking ---------------------------

AZ = "azure/gpt-4.1-mini"
CL = "anthropic/claude-sonnet-5-5"
M_KEY = (("reflection", "medium", "adaptive"),)
H_KEY = (("reflection", "high", "adaptive"),)


def _prow(run_id, task=AZ, prof=CL, judge="", run_dir="", rob="80"):
    return {
        "Run ID": run_id,
        "Modelo Tarea": task,
        "Modelo Profesor": prof,
        "Modelo Juez": judge,
        "Baseline Score": "60",
        "Optimizado Score": "80",
        "Robustez Score": rob,
        "Run Directory": run_dir,
    }


def _rj(**roles):
    return {"models": {k: {"effort": e, "thinking": t} for k, (e, t) in roles.items()}}


class TestParamKey:
    def test_sin_roles_anthropic_es_clave_vacia(self):
        assert sp.param_key(_prow("a", prof="azure/gpt-5"), None) == ()

    def test_run_json_none_es_desconocida(self):
        assert sp.param_key(_prow("a"), None) is None

    def test_models_no_dict_es_desconocida(self):
        assert sp.param_key(_prow("a"), {"models": []}) is None

    def test_falta_rol_es_desconocida(self):
        assert sp.param_key(_prow("a"), {"models": {"task": {}}}) is None

    def test_clave_ausente_no_es_null(self):
        rj = {"models": {"reflection": {"effort": "high"}}}
        assert sp.param_key(_prow("a"), rj) is None
        rj = {"models": {"reflection": {"effort": None, "thinking": None}}}
        assert sp.param_key(_prow("a"), rj) == (("reflection", None, None),)

    def test_conocida(self):
        rj = _rj(reflection=("medium", "adaptive"))
        assert sp.param_key(_prow("a"), rj) == M_KEY

    def test_juez_vacio_se_ignora(self):
        rj = _rj(reflection=("low", None))
        assert sp.param_key(_prow("a", judge=""), rj) == (("reflection", "low", None),)

    def test_juez_anthropic_aporta(self):
        rj = _rj(reflection=("low", None), judge=("high", "adaptive"))
        key = sp.param_key(_prow("a", judge=CL), rj)
        assert key == (("reflection", "low", None), ("judge", "high", "adaptive"))


class TestMakeParamResolver:
    def test_lee_run_directory_con_backslash_y_cachea(self, tmp_path):
        d = tmp_path / "runs" / "r1"
        d.mkdir(parents=True)
        (d / "run.json").write_text(json.dumps(_rj(reflection=("medium", "adaptive"))))
        resolver = sp.make_param_resolver(tmp_path)
        row = _prow("a", run_dir="runs\\r1")
        assert resolver(row) == M_KEY
        (d / "run.json").unlink()
        assert resolver(row) == M_KEY  # cacheado

    def test_sin_run_dir_es_desconocida(self, tmp_path):
        assert sp.make_param_resolver(tmp_path)(_prow("a", run_dir="")) is None

    def test_fila_azure_no_lee_disco(self, tmp_path, monkeypatch):
        """R7: sin roles anthropic/ devuelve () sin tocar `run.json`."""
        calls = []
        monkeypatch.setattr(sp, "load_run_json", lambda d: calls.append(d))
        resolver = sp.make_param_resolver(tmp_path / "no_existe")
        row = _prow("a", prof="azure/gpt-5", run_dir="runs/r1")
        assert resolver(row) == ()
        assert calls == []


def _by_id(mapping):
    return lambda r: mapping[r["Run ID"]]


class TestFilterByParams:
    def test_sc001_solo_conserva_el_mismo_effort(self):
        before = [_prow("m1"), _prow("m2"), _prow("m3"), _prow("h1"), _prow("h2")]
        res = _by_id({"m1": M_KEY, "m2": M_KEY, "m3": M_KEY, "h1": H_KEY, "h2": H_KEY, "n1": M_KEY})
        pf = sp.filter_reference_by_params(before, [_prow("n1")], res)
        assert [r["Run ID"] for r in pf.rows] == ["m1", "m2", "m3"]
        assert pf.excluded == 2 and pf.unknown == 0

    def test_sin_resolvedor_no_filtra(self):
        before = [_prow("a"), _prow("b")]
        pf = sp.filter_reference_by_params(before, [_prow("n")], None)
        assert pf.rows == before and pf.excluded == pf.unknown == 0

    def test_desconocida_se_conserva_y_cuenta(self):
        before = [_prow("a"), _prow("b")]
        res = _by_id({"a": None, "b": H_KEY, "n": M_KEY})
        pf = sp.filter_reference_by_params(before, [_prow("n")], res)
        assert [r["Run ID"] for r in pf.rows] == ["a"]
        assert pf.unknown == 1 and pf.excluded == 1

    def test_lote_sin_claves_conocidas_no_filtra(self):
        before = [_prow("a"), _prow("b")]
        res = _by_id({"a": M_KEY, "b": H_KEY, "n": None})
        pf = sp.filter_reference_by_params(before, [_prow("n")], res)
        assert pf.rows == before and pf.excluded == 0

    def test_mixed_param_keys(self):
        res = _by_id({"a": M_KEY, "b": H_KEY, "c": None})
        assert sp.mixed_param_keys([_prow("a"), _prow("b")], res) is True
        assert sp.mixed_param_keys([_prow("a"), _prow("c")], res) is False
        other = _prow("b", task="azure/otro")
        assert sp.mixed_param_keys([_prow("a"), other], res) is False


class _PInfo:
    framework = "dspy"
    eval_repeats = 1

    def label(self):
        return "demo"


class TestReportParams:
    def test_warn_exclusion_y_no_verificables(self, capsys):
        before = [_prow("m1"), _prow("h1"), _prow("h2"), _prow("u1")]
        after = [*before, _prow("n1")]
        keys = {"m1": M_KEY, "h1": H_KEY, "h2": H_KEY, "u1": None, "n1": M_KEY}
        sp.report(_PInfo(), before, after, resolver=_by_id(keys))
        out = capsys.readouterr().out
        assert (
            "[WARN] referencia previa: 2 fila(s) excluidas: misma terna de modelos pero "
            "otro effort/thinking (lote nuevo: reflection effort=medium thinking=adaptive); "
            "no son comparables." in out
        )
        assert (
            "[WARN] referencia previa: 1 fila(s) Claude sin effort/thinking verificable "
            "(sin run.json o anterior a SPEC-103); se conservan." in out
        )
        assert "Referencia previa (N=2)" in out

    def test_sin_lote_nuevo_advierte_mezcla(self, capsys):
        before = [_prow("m1"), _prow("h1")]
        sp.report(_PInfo(), before, before, resolver=_by_id({"m1": M_KEY, "h1": H_KEY}))
        out = capsys.readouterr().out
        assert (
            "[WARN] la referencia previa mezcla effort/thinking distintos con la misma "
            "terna; sin lote nuevo no se filtra." in out
        )
        assert "Referencia previa (N=2)" in out

    def test_referencia_vacia_por_effort_da_sin_referencia(self, capsys):
        """FR-003: si el filtro por effort vacia la referencia, el veredicto es SIN REFERENCIA."""
        before = [_prow("h1"), _prow("h2")]
        after = [*before, _prow("n1")]
        keys = {"h1": H_KEY, "h2": H_KEY, "n1": M_KEY}
        sp.report(_PInfo(), before, after, resolver=_by_id(keys))
        out = capsys.readouterr().out
        assert "2 fila(s) excluidas: misma terna de modelos pero otro effort/thinking" in out
        assert "Referencia previa" not in out
        assert "SIN REFERENCIA" in out

    def test_sc002_solo_azure_identico_con_y_sin_resolvedor(self, tmp_path, capsys):
        before = [
            _prow("a", prof="azure/gpt-5", run_dir="runs/no_existe"),
            _prow("b", prof="azure/gpt-5", run_dir=""),
        ]
        after = [*before, _prow("n", prof="azure/gpt-5", rob="81")]
        sp.report(_PInfo(), before, after)
        sin = capsys.readouterr().out
        sp.report(_PInfo(), before, after, resolver=sp.make_param_resolver(tmp_path))
        con = capsys.readouterr().out
        assert sin == con
        assert "effort/thinking" not in con
