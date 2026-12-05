"""Tests del triaje de casos (shared.utils.seed_triage).

Cubre la funcion pura ``diagnose`` (clasificacion RESUELTO/DUDOSO/SIN DATOS segun
resultados previos y prerequisitos) y los helpers ``_matches`` y
``gold_is_unverified``. Sin LLM ni subprocess.
"""

from shared.utils import seed_triage as st

TARGET = ("azure/gpt-5-mini", "azure/gpt-5", "")


def _row(task, prof, judge, base, opt, rob):
    return {
        "Modelo Tarea": task,
        "Modelo Profesor": prof,
        "Modelo Juez": judge,
        "Baseline Score": str(base),
        "Optimizado Score": str(opt),
        "Robustez Score": str(rob),
    }


def _diag(rows, dataset_exists=True, gold_unverified=False, target=TARGET):
    return st.diagnose(
        name="caso",
        framework="gepa",
        config_path="x.yaml",
        rows=rows,
        target=target,
        dataset_exists=dataset_exists,
        gold_unverified=gold_unverified,
    )


class TestMatches:
    def test_par_exacto(self):
        assert st._matches(("azure/gpt-5-mini", "azure/gpt-5", ""), TARGET)

    def test_task_distinto_no_matchea(self):
        assert not st._matches(("azure/gpt-4.1-mini", "azure/gpt-5", ""), TARGET)

    def test_componente_objetivo_vacio_es_comodin(self):
        # target sin reflection -> no filtra por reflection.
        assert st._matches(("azure/gpt-5-mini", "lo-que-sea", "x"), ("azure/gpt-5-mini", "", ""))


class TestStatus:
    def test_sin_datos_cuando_no_hay_filas(self):
        d = _diag([])
        assert d.status == "SIN DATOS" and d.n_comparable == 0

    def test_sin_referencia_comparable_es_dudoso(self):
        rows = [_row("azure/gpt-4.1-mini", "azure/gpt-5", "", 50, 80, 80)] * 3
        d = _diag(rows)
        assert d.status == "DUDOSO" and d.n_comparable == 0
        assert any("sin referencia comparable" in r for r in d.reasons)

    def test_resuelto_en_techo_y_estable(self):
        rows = [_row(*TARGET, 88, 88, 90) for _ in range(3)]
        d = _diag(rows)
        assert d.status == "RESUELTO"
        assert any("techo" in r for r in d.reasons)

    def test_dudoso_mejora_sin_confirmar(self):
        rows = [_row(*TARGET, 50, 80, 80) for _ in range(3)]  # Rob 80 < techo, delta +30
        d = _diag(rows)
        assert d.status == "DUDOSO"
        assert any("mejora sin confirmar" in r for r in d.reasons)

    def test_dudoso_alta_varianza(self):
        rows = [
            _row(*TARGET, 88, 88, 80),
            _row(*TARGET, 88, 88, 85),
            _row(*TARGET, 88, 88, 90),  # rango Rob = 10 > 5
        ]
        d = _diag(rows)
        assert d.status == "DUDOSO"
        assert any("alta varianza" in r for r in d.reasons)

    def test_dudoso_poca_evidencia(self):
        rows = [_row(*TARGET, 88, 88, 90)]  # n=1 < 3, aunque este en techo
        d = _diag(rows)
        assert d.status == "DUDOSO"
        assert any("poca evidencia" in r for r in d.reasons)


class TestPrerequisitos:
    def test_dataset_ausente_bloquea_seleccion(self):
        rows = [_row(*TARGET, 50, 80, 80) for _ in range(3)]
        d = _diag(rows, dataset_exists=False)
        assert d.blockers and not d.selectable

    def test_gold_no_verificado_advierte_pero_no_bloquea(self):
        rows = [_row(*TARGET, 50, 80, 80) for _ in range(3)]
        d = _diag(rows, gold_unverified=True)
        assert d.warnings and d.selectable
        assert any("gold_verificado" in w for w in d.warnings)


class TestGoldDetection:
    def test_detecta_gold_no(self, tmp_path):
        f = tmp_path / "ds.csv"
        f.write_text("text,split,gold_verificado\nhola,test,no\n", encoding="utf-8")
        assert st.gold_is_unverified(f) is True

    def test_sin_columna_gold_es_falso(self, tmp_path):
        f = tmp_path / "ds.csv"
        f.write_text("text,split\nhola,test\n", encoding="utf-8")
        assert st.gold_is_unverified(f) is False

    def test_gold_si_es_falso(self, tmp_path):
        f = tmp_path / "ds.csv"
        f.write_text("text,split,gold_verificado\nhola,test,si\n", encoding="utf-8")
        assert st.gold_is_unverified(f) is False

    def test_ruta_inexistente_es_falso(self, tmp_path):
        assert st.gold_is_unverified(tmp_path / "no_existe.csv") is False


RAG_TARGET = ("azure/gpt-4.1-mini", "anthropic/claude-sonnet-5-5", "azure/gpt-4o")


class TestTernaComparabilidad:
    """SPEC-106 FR-006 / D11: la clave es (tarea, profesor, juez), cadena cruda."""

    def test_azure_y_openai_del_mismo_modelo_no_son_comparables(self):
        assert not st._matches(("azure/gpt-4o", "p", ""), ("openai/gpt-4o", "p", ""))

    def test_cambiar_solo_el_juez_separa_las_filas(self):
        rows = [_row(RAG_TARGET[0], RAG_TARGET[1], "azure/gpt-4.1", 50, 80, 80)] * 3
        d = _diag(rows, target=RAG_TARGET)
        assert d.status == "DUDOSO" and d.n_comparable == 0
        assert any("sin referencia comparable" in r for r in d.reasons)

    def test_mismo_juez_es_comparable(self):
        rows = [_row(*RAG_TARGET, 88, 88, 90) for _ in range(3)]
        assert _diag(rows, target=RAG_TARGET).n_comparable == 3

    def test_fila_rag_sin_migrar_no_es_comparable_y_sugiere_migrar(self):
        rows = [_row(RAG_TARGET[0], RAG_TARGET[1], "", 88, 88, 90)] * 3
        d = _diag(rows, target=RAG_TARGET)
        assert d.n_comparable == 0
        assert any("migrate_metrics_csv" in r for r in d.reasons)

    def test_otro_modelo_no_sugiere_migrar(self):
        rows = [_row("azure/otro", "p", "j", 50, 80, 80)] * 3
        d = _diag(rows, target=RAG_TARGET)
        assert not any("migrate" in r for r in d.reasons)


class TestTargetModelsTerna:
    @staticmethod
    def _env(monkeypatch, tmp_path, **env):
        monkeypatch.setattr(st, "REPO_ROOT", tmp_path)
        for k in ("LLM_MODEL_TASK", "LLM_MODEL_REFLECTION", "LLM_MODEL_JUDGE"):
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)

    def test_rag_incluye_juez_explicito(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_TASK="azure/t",
            LLM_MODEL_REFLECTION="anthropic/p",
            LLM_MODEL_JUDGE="azure/j",
        )
        assert st.target_models("gepa", "rag") == ("azure/t", "anthropic/p", "azure/j")

    def test_rag_sin_juez_usa_el_profesor(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_TASK="azure/t", LLM_MODEL_REFLECTION="azure/p")
        assert st.target_models("gepa", "rag") == ("azure/t", "azure/p", "azure/p")

    def test_no_rag_deja_juez_vacio(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_TASK="azure/t",
            LLM_MODEL_REFLECTION="azure/p",
            LLM_MODEL_JUDGE="azure/j",
        )
        assert st.target_models("dspy", "classification") == ("azure/t", "azure/p", "")

    def test_juez_desde_env_del_subproyecto(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path)
        sub = tmp_path / "gepa_standalone"
        sub.mkdir()
        (sub / ".env").write_text("LLM_MODEL_TASK=azure/t\nLLM_MODEL_JUDGE=azure/j\n")
        assert st.target_models("gepa", "rag") == ("azure/t", "", "azure/j")


# --- SPEC-111 1b: effort/thinking en el objetivo y en el diagnostico -----------

CL_TARGET = ("azure/gpt-4.1-mini", "anthropic/claude-sonnet-5-5", "")
M_PAIR = ("medium", "adaptive")
H_PAIR = ("high", "adaptive")
CL = "anthropic/claude-sonnet-5-5"


def _crow(pair, base=88, opt=88, rob=90):
    row = _row(*CL_TARGET, base, opt, rob)
    row["k"] = pair
    return row


def _row_key(row):
    k = row.get("k")
    if k is None:
        return None
    return (("reflection", *k),)


def _pdiag(rows, key, warnings=None):
    pt = st.ParamTarget(key=key, warnings=warnings or [])
    return st.diagnose(
        name="caso",
        framework="dspy",
        config_path="x.yaml",
        rows=rows,
        target=CL_TARGET,
        dataset_exists=True,
        gold_unverified=False,
        target_params=pt,
        row_key=_row_key,
    )


_LLM_VARS = (
    "LLM_MODEL_TASK",
    "LLM_MODEL_REFLECTION",
    "LLM_MODEL_JUDGE",
    "LLM_EFFORT_TASK",
    "LLM_EFFORT_REFLECTION",
    "LLM_EFFORT_JUDGE",
    "LLM_THINKING_TASK",
    "LLM_THINKING_REFLECTION",
    "LLM_THINKING_JUDGE",
)


class TestTargetParams:
    @staticmethod
    def _env(monkeypatch, tmp_path, **env):
        monkeypatch.setattr(st, "REPO_ROOT", tmp_path)
        for k in _LLM_VARS:
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)

    def test_sin_variables_usa_el_defecto_de_la_matriz(self, monkeypatch, tmp_path):
        from shared.llm import effective_reasoning

        self._env(monkeypatch, tmp_path, LLM_MODEL_TASK="azure/t", LLM_MODEL_REFLECTION=CL)
        pt = st.target_params("dspy")
        assert pt.key == {"reflection": effective_reasoning(CL, None, None, "reflection")}
        assert pt.warnings == []

    def test_con_variables_explicitas(self, monkeypatch, tmp_path):
        from shared.llm import effective_reasoning

        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_REFLECTION=CL,
            LLM_EFFORT_REFLECTION="low",
            LLM_THINKING_REFLECTION="off",
        )
        pt = st.target_params("dspy")
        assert pt.key == {"reflection": effective_reasoning(CL, "low", "off", "reflection")}
        assert pt.key["reflection"][0] == "low"

    def test_sin_roles_anthropic_clave_vacia(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_TASK="azure/t", LLM_MODEL_REFLECTION="azure/p")
        assert st.target_params("dspy").key == {}

    def test_env_del_subproyecto(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path)
        sub = tmp_path / "dspy_gepa_poc"
        sub.mkdir()
        (sub / ".env").write_text(f"LLM_MODEL_REFLECTION={CL}\nLLM_EFFORT_REFLECTION=low\n")
        assert st.target_params("dspy").key["reflection"][0] == "low"

    def test_juez_rag_heredado_del_profesor(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_REFLECTION=CL,
            LLM_EFFORT_REFLECTION="low",
            LLM_EFFORT_JUDGE="high",
        )
        pt = st.target_params("dspy", "rag")
        assert pt.key["judge"] == pt.key["reflection"]
        assert pt.key["judge"][0] == "low"

    def test_juez_rag_propio_usa_sus_variables(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_REFLECTION=CL,
            LLM_MODEL_JUDGE=CL,
            LLM_EFFORT_REFLECTION="low",
            LLM_EFFORT_JUDGE="high",
        )
        pt = st.target_params("dspy", "rag")
        assert pt.key["reflection"][0] == "low"
        assert pt.key["judge"][0] == "high"

    def test_juez_no_rag_no_aparece(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION=CL)
        assert "judge" not in st.target_params("dspy", "classification").key

    def test_valor_invalido_queda_desconocido_con_warning(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION=CL, LLM_EFFORT_REFLECTION="turbo")
        pt = st.target_params("dspy")
        assert pt.key == {"reflection": None}
        assert len(pt.warnings) == 1
        assert pt.warnings[0].startswith("objetivo reflection: ")
        assert "effort/thinking no se filtra para ese rol" in pt.warnings[0]


class TestTargetParamsRolDelNombre:
    """R2 (FR-005, SPEC-106 FR-004): el error nombra la variable que el usuario edita."""

    @staticmethod
    def _env(monkeypatch, tmp_path, **env):
        TestTargetParams._env(monkeypatch, tmp_path, **env)

    def test_juez_heredado_nombra_la_variable_del_profesor(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION=CL, LLM_EFFORT_REFLECTION="turbo")
        pt = st.target_params("dspy", "rag")
        judge = next(w for w in pt.warnings if w.startswith("objetivo judge: "))
        assert "LLM_EFFORT_REFLECTION" in judge
        assert "LLM_EFFORT_JUDGE" not in judge
        assert pt.key["judge"] is None

    def test_juez_propio_nombra_su_variable(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_REFLECTION=CL,
            LLM_MODEL_JUDGE=CL,
            LLM_EFFORT_JUDGE="turbo",
        )
        pt = st.target_params("dspy", "rag")
        assert len(pt.warnings) == 1
        assert pt.warnings[0].startswith("objetivo judge: ")
        assert "LLM_EFFORT_JUDGE" in pt.warnings[0]

    def test_valor_invalido_nombra_la_variable_del_rol(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION=CL, LLM_EFFORT_REFLECTION="turbo")
        pt = st.target_params("dspy")
        assert "LLM_EFFORT_REFLECTION" in pt.warnings[0]


class TestCollectDiagnosesResolvedor:
    def test_un_resolvedor_por_results_dir(self, monkeypatch, tmp_path):
        """R7: dos YAML con el mismo `results_dir` comparten resolvedor (y su cache)."""
        cfg_dir = tmp_path / "cfg"
        cfg_dir.mkdir()
        for n in ("a", "b", "c"):
            (cfg_dir / f"{n}.yaml").write_text("x: 1\n", encoding="utf-8")

        class FakeInfo:
            framework = "dspy"
            adapter_type = ""
            summary_csv = tmp_path / "s.csv"
            case_names: list = []
            dataset_path = None

            def __init__(self, path):
                self.results_dir = tmp_path / ("r2" if path.endswith("c.yaml") else "r1")

        made = []

        def fake_make(results_dir):
            made.append(results_dir)
            return lambda row: ()

        monkeypatch.setattr(st, "CONFIG_DIRS", {"dspy": cfg_dir})
        monkeypatch.setattr(st, "ConfigInfo", FakeInfo)
        monkeypatch.setattr(st, "read_rows", lambda *a, **k: [])
        monkeypatch.setattr(st, "target_models", lambda *a, **k: ("", "", ""))
        monkeypatch.setattr(st, "target_params", lambda *a, **k: st.ParamTarget({}, []))
        monkeypatch.setattr(st, "make_param_resolver", fake_make)
        assert len(st.collect_diagnoses()) == 3
        assert sorted(made) == [tmp_path / "r1", tmp_path / "r2"]


class TestDiagnoseParams:
    def test_misma_terna_otro_par_es_dudoso_con_texto_nuevo(self):
        rows = [_crow(H_PAIR) for _ in range(3)]
        d = _pdiag(rows, {"reflection": M_PAIR})
        assert d.status == "DUDOSO" and d.n_comparable == 0
        assert any(
            "sin referencia comparable: 0 fila(s) con otro modelo y 3 con el mismo modelo "
            "pero otro effort/thinking" in r
            for r in d.reasons
        )

    def test_otro_modelo_sin_otro_par_conserva_texto_vigente(self):
        rows = [_row("azure/otro", "p", "", 50, 80, 80)] * 3
        d = _pdiag(rows, {"reflection": M_PAIR})
        assert any("usan otro modelo" in r for r in d.reasons)

    def test_par_igual_es_comparable_y_otro_par_se_ignora(self):
        rows = [_crow(M_PAIR) for _ in range(3)] + [_crow(H_PAIR)]
        d = _pdiag(rows, {"reflection": M_PAIR})
        assert d.n_comparable == 3
        assert "1 fila(s) previa(s) con otro effort/thinking se ignoran" in d.warnings

    def test_desconocidas_cuentan_como_comparables_con_advertencia(self):
        rows = [_crow(None) for _ in range(3)]
        d = _pdiag(rows, {"reflection": M_PAIR})
        assert d.n_comparable == 3
        assert "3 fila(s) sin effort/thinking verificable se cuentan como comparables" in d.warnings

    def test_clave_objetivo_vacia_no_advierte_por_filas_desconocidas(self):
        """R4 (FR-006): sin roles anthropic/ en el objetivo no hay nada que verificar."""
        rows = [_crow(None) for _ in range(3)]
        d = _pdiag(rows, {})
        assert d.n_comparable == 3
        assert not any("verificable" in w for w in d.warnings)

    def test_sc002_solo_azure_igual_con_y_sin_resolvedor(self, tmp_path):
        """SC-002: filas solo Azure, con y sin `run.json`, dan el mismo diagnostico."""
        target = ("azure/a", "azure/p", "")
        con_json = tmp_path / "runs" / "r1"
        con_json.mkdir(parents=True)
        (con_json / "run.json").write_text("{}", encoding="utf-8")
        rows = []
        for run_dir in ("runs/r1", "runs/no_existe", ""):
            row = _row(*target, 60, 80, 90)
            row["Run Directory"] = run_dir
            rows.append(row)

        def go(**extra):
            return st.diagnose(
                name="c",
                framework="dspy",
                config_path="x.yaml",
                rows=rows,
                target=target,
                dataset_exists=True,
                gold_unverified=False,
                **extra,
            )

        from shared.utils.seed_protocol import make_param_resolver

        sin = go()
        con = go(
            target_params=st.ParamTarget(key={}, warnings=[]),
            row_key=make_param_resolver(tmp_path),
        )
        assert (sin.status, sin.n_comparable, sin.reasons, sin.warnings, sin.blockers) == (
            con.status,
            con.n_comparable,
            con.reasons,
            con.warnings,
            con.blockers,
        )
        assert not any("effort" in t for t in [*con.reasons, *con.warnings])

    def test_objetivo_desconocido_no_filtra(self):
        rows = [_crow(H_PAIR) for _ in range(3)]
        d = _pdiag(rows, {"reflection": None}, warnings=["objetivo reflection: x"])
        assert d.n_comparable == 3
        assert "objetivo reflection: x" in d.warnings

    def test_otro_modelo_y_otro_par_se_cuentan_aparte(self):
        rows = [_crow(M_PAIR)] * 3 + [_crow(H_PAIR)] * 2
        rows += [_row("azure/otro", "p", "", 50, 80, 80)] * 4
        d = _pdiag(rows, {"reflection": M_PAIR})
        assert "4 fila(s) previa(s) de otro modelo se ignoran" in d.warnings
        assert "2 fila(s) previa(s) con otro effort/thinking se ignoran" in d.warnings

    def test_sin_target_params_igual_que_hoy(self):
        rows = [_crow(H_PAIR) for _ in range(3)]
        d = _diag(rows, target=CL_TARGET)
        assert d.n_comparable == 3
        assert not any("effort" in w for w in d.warnings)


GM = "gemini/gemini-3.8-flash"
GM_LITE = "gemini/gemini-2.5-flash-lite"


class TestTargetParamsGemini:
    """SPEC-125 FR-013: el objetivo por effort/thinking cubre roles Gemini y mixtos."""

    _env = staticmethod(TestTargetParams._env)

    def test_gemini_usa_el_defecto_del_perfil(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_TASK=GM, LLM_MODEL_REFLECTION="azure/p")
        assert st.target_params("dspy").key == {"task": ("medium", "adaptive")}

    def test_gemini_con_effort_explicito(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION=GM, LLM_EFFORT_REFLECTION="high")
        assert st.target_params("dspy").key == {"reflection": ("high", "adaptive")}

    def test_gemini_lite_apagado_por_defecto(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_TASK=GM_LITE)
        assert st.target_params("dspy").key == {"task": (None, "off")}

    def test_roles_mixtos_aportan_cada_uno(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch,
            tmp_path,
            LLM_MODEL_TASK=GM,
            LLM_MODEL_REFLECTION=CL,
            LLM_EFFORT_TASK="low",
            LLM_EFFORT_REFLECTION="high",
        )
        key = st.target_params("dspy").key
        assert key["task"] == ("low", "adaptive")
        assert key["reflection"][0] == "high"

    def test_gemini_fuera_de_las_reglas_registra_none(self, monkeypatch, tmp_path):
        self._env(monkeypatch, tmp_path, LLM_MODEL_REFLECTION="gemini/gemini-2.0-flash")
        assert st.target_params("dspy").key == {"reflection": (None, None)}

    def test_valor_invalido_gemini_deja_rol_desconocido(self, monkeypatch, tmp_path):
        self._env(
            monkeypatch, tmp_path, LLM_MODEL_REFLECTION=GM_LITE, LLM_EFFORT_REFLECTION="xhigh"
        )
        pt = st.target_params("dspy")
        assert pt.key == {"reflection": None}
        assert "LLM_EFFORT_REFLECTION" in pt.warnings[0]
        assert "Claude" not in pt.warnings[0]


class TestDiagnoseParamsGemini:
    @staticmethod
    def _diag(rows):
        target = ("azure/t", GM, "")
        return st.diagnose(
            name="caso",
            framework="dspy",
            config_path="x.yaml",
            rows=[_row(*target, 88, 88, 90) | r for r in rows],
            target=target,
            dataset_exists=True,
            gold_unverified=False,
            target_params=st.ParamTarget(key={"reflection": M_PAIR}, warnings=[]),
            row_key=_row_key,
        )

    def test_gemini_otro_par_no_cuenta_como_referencia(self):
        d = self._diag([{"k": H_PAIR}] * 3)
        assert d.status == "DUDOSO" and d.n_comparable == 0
        assert any("con el mismo modelo pero otro effort/thinking" in r for r in d.reasons)

    def test_desconocidas_cuentan_y_la_advertencia_no_nombra_proveedor(self):
        d = self._diag([{}] * 3)
        assert d.n_comparable == 3
        assert any("3 fila(s) sin effort/thinking verificable" in w for w in d.warnings)
        assert not any("Claude" in w for w in d.warnings)


class TestPrintLegend:
    def test_leyenda_no_nombra_proveedor(self, capsys):
        st.print_legend()
        assert "Claude" not in capsys.readouterr().out

    def test_columna_n_menciona_effort_thinking(self, capsys):
        """R9: N cuenta filas con la misma terna y, en roles con effort/thinking, el mismo."""
        st.print_legend()
        out = " ".join(capsys.readouterr().out.split())
        assert "misma terna" in out
        assert "effort/thinking" in out.split("Columna N")[1]


class TestPrintTargets:
    @staticmethod
    def _d(framework, target, key):
        return st.Diagnosis("c", framework, "x.yaml", "DUDOSO", 0, target=target, target_params=key)

    def test_una_linea_por_objetivo_distinto_en_el_mismo_engine(self, capsys):
        diags = [
            self._d("gepa", ("azure/a", "azure/p", ""), {}),
            self._d("gepa", ("azure/b", "azure/p", ""), {}),
            self._d("gepa", ("azure/a", "azure/p", ""), {}),
        ]
        st.print_targets(diags)
        lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("  gepa")]
        assert len(lines) == 2
        assert "azure/a" in lines[0] and "azure/b" in lines[1]

    def test_roles_claude_muestran_effort_y_thinking(self, capsys):
        diags = [
            self._d("dspy", CL_TARGET, {"reflection": M_PAIR}),
            self._d("gepa", CL_TARGET, {"reflection": None}),
        ]
        st.print_targets(diags)
        out = capsys.readouterr().out
        assert " | reflection: effort=medium thinking=adaptive" in out
        assert " | reflection: (desconocido)" in out

    def test_sin_roles_anthropic_la_linea_no_cambia(self, capsys):
        st.print_targets([self._d("dspy", ("azure/t", "azure/p", ""), {})])
        out = capsys.readouterr().out
        assert "|" in out and "effort" not in out
