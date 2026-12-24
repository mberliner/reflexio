# SPEC-130-max-tokens-por-rol — Tope de salida por rol (`LLM_MAX_TOKENS_<ROL>`)

Estado: active
Iteracion: 4 (rev. 2026-12-24: `adapter.task_max_tokens` tambien en SQL, FR-008)
Origen: D-043 de `historial/sdd.md` (programa experimental Gemini `G3d`)
Relacionada con: [[SPEC-103-proveedor-anthropic]], [[SPEC-105-punto-llamada-desacoplado]] (FR-011), [[SPEC-106-roles-intercambiables]], [[SPEC-111-parametros-efectivos-registrados]], [[SPEC-125-proveedor-gemini]], docs/configuracion/LLM_CONFIG.md

## User Story (prioridad)

Como persona que ejecuta experimentos de optimizacion con DSPy y GEPA usando
profesores con alto volumen de razonamiento (por ejemplo `gemini-4-carbon` o
`gemini-4-neon`), quiero configurar el tope `max_tokens` de cada rol de forma
independiente mediante `LLM_MAX_TOKENS_<ROL>` en el entorno/`.env` sin modificar
los archivos YAML de los casos ni propagar ese tope al modelo estudiante, para
evitar cortes `presupuesto.reflection` o rechazos HTTP 400 en el estudiante.
Prioridad: P1

## Contexto (estado al 2026-12-07)

- Hoy `models.max_tokens` del YAML se aplica por igual a `task` y `reflection`
  tanto en `gepa_standalone/universal_optimizer.py::build_llm_configs` (y en
  `SimpleExtractorAdapter` via `max_response_tokens`) como en
  `dspy_gepa_poc/reflexio_declarativa.py::setup_models`.
- Subir `models.max_tokens` en un YAML para dar margen al profesor (p. ej.
  `65536` en `gemini-4-carbon`) propaga el mismo valor al estudiante (p. ej.
  `azure/gpt-4.1-mini` rechaza valores mayores a `32768`) y obliga a editar o
  duplicar YAMLs entre brazos experimentales.
- Ademas, en `D-043 (b)` se sospecho un doble gasto HTTP ante
  `finish_reason="length"` en `gepa==0.1.4` (`_propose_texts_batch_safe`). La
  verificacion contra `gepa==0.1.4`, `shared/llm/reflection.py` y los `run.json`
  reales de `G3b.1`/`G3c.1` confirmo que `SPEC-105 FR-011` (`ReflectionGuard`)
  ya corta el reintento sin hacer una segunda llamada HTTP; la confusion vino
  del mensaje generico que GEPA imprime en consola al relanzarse la falla.

## Alcance

Incluye: lectura y validacion de `LLM_MAX_TOKENS_<ROL>` en
`shared/llm/config.py::LLMConfig.from_env`; registro de origen en `env_sources`;
precedencia `LLM_MAX_TOKENS_<ROL> > YAML > default` en `LLMConfig.from_env`,
`dspy_gepa_poc/reflexio_declarativa.py::setup_models`,
`dspy_gepa_poc/scripts/diagnose_rule_baseline.py`,
`gepa_standalone/universal_optimizer.py` (`build_llm_configs` y paso al
`SimpleExtractorAdapter`) y `gepa_standalone/adapters/simple_extractor_adapter.py`;
aviso `[WARN]` si se define `LLM_MAX_TOKENS_JUDGE` sin `LLM_MODEL_JUDGE`
(`_JUDGE_ROLE_VARS`); mensaje explicito al omitir el reintento de GEPA en
`shared/llm/reflection.py::ReflectionGuard.run`; tests y documentacion SSOT.

Excluye: campos nuevos en YAML (`models.reflection_max_tokens`, para mantener
una sola via y no atar YAMLs a modelos); modificar los topes fijos por llamada
de los adapters `classifier` (`50`), `sql` (`200`) y `rag` (`400` tarea; en ambos,
salvo `adapter.task_max_tokens` en el YAML, FR-007 y FR-008;
`adapter.judge_max_tokens` / `RAG_JUDGE_MAX_TOKENS` default `600` juez) en
`gepa_standalone`, por lo que `LLM_MAX_TOKENS_TASK` solo afecta al adapter
`extractor` y `LLM_MAX_TOKENS_JUDGE` no cambia la llamada real del juez RAG;
cambios dedicados en `baseline_only`, `run_inference`, `per_field_accuracy` o
`diagnose_fast_gate_rule` (que heredan automaticamente el comportamiento de
`from_env` / `setup_models`); nuevas columnas en el CSV o cambios en el esquema
de `run.json` (`effective_params()` ya registra `max_tokens` y
`max_tokens_requested` por rol).

## Requisitos funcionales

- FR-001 `LLMConfig.from_env(role)` MUST leer `LLM_MAX_TOKENS_<ROL>` (con
  `<ROL> = role.upper()`, ej. `LLM_MAX_TOKENS_TASK`,
  `LLM_MAX_TOKENS_REFLECTION`). Una variable ausente o vacia (o solo espacios)
  MUST tratarse como no definida (mismo criterio que `SPEC-106 FR-001`).
- FR-002 Un valor no vacio de `LLM_MAX_TOKENS_<ROL>` MUST ser un entero positivo
  (`>= 1`, sin separadores `_`). Cualquier otro valor (`0`, negativos, texto,
  flotantes, booleanos) MUST lanzar `LLMConfigError` al resolver la config,
  nombrando el modelo (o rol), el rol y la variable `LLM_MAX_TOKENS_<ROL>`.
- FR-003 Cuando `LLM_MAX_TOKENS_<ROL>` esta definida, `LLMConfig.from_env` MUST
  registrar `env_sources["max_tokens"] = "LLM_MAX_TOKENS_<ROL>"` y MUST NOT
  permitir que `overrides["max_tokens"]` de `from_env` la sobrescriba. Cuando no
  esta definida, `env_sources` MUST NOT agregar la clave `"max_tokens"` (sin
  romper los contratos vigentes de `env_sources`) y `overrides["max_tokens"]`
  MUST conservar el comportamiento previo.
- FR-004 Precedencia en orquestadores y extractor: cuando `"max_tokens"` figura
  en `cfg.env_sources`, los overrides de `models.max_tokens` del YAML y los
  defaults internos (`_REFLECTION_DEFAULT_MAX_TOKENS` en `universal_optimizer.py`,
  `4000` en `SimpleExtractorAdapter`) MUST NOT pisar `cfg.max_tokens`:
  - `dspy_gepa_poc/reflexio_declarativa.py::setup_models` y
    `dspy_gepa_poc/scripts/diagnose_rule_baseline.py::_run_pilot` MUST respetar
    `LLM_MAX_TOKENS_<ROL>` sobre `models.max_tokens` del YAML.
  - `gepa_standalone/universal_optimizer.py::build_llm_configs` MUST saltear
    `models.max_tokens` y `_REFLECTION_DEFAULT_MAX_TOKENS` en los roles que
    traen `LLM_MAX_TOKENS_<ROL>`.
  - `gepa_standalone/universal_optimizer.py::initialize_adapter` (rama
    `extractor`) y `SimpleExtractorAdapter.__init__` MUST usar el `max_tokens`
    del rol `task` cuando `LLM_MAX_TOKENS_TASK` esta definida, de modo que tanto
    la llamada efectiva como `task_max_tokens`, `describe()` y `run.json`
    reflejen ese valor. Los adapters `classifier` (`50`), `sql` (`200`) y `rag`
    (`400`) conservan su tope fijo por llamada y no leen `LLM_MAX_TOKENS_TASK`.
  - Las restricciones del perfil (`apply_constraints`, p. ej. piso de `16000`
    con razonamiento activo) MUST seguir aplicandose sobre el valor resuelto.
- FR-005 `LLM_MAX_TOKENS_JUDGE` MUST incluirse en `_JUDGE_ROLE_VARS` para que
  `resolve_judge_config` emita `[WARN]` y la ignore si no hay `LLM_MODEL_JUDGE`
  (mismo contrato que el resto de `LLM_*_JUDGE`, `SPEC-106 FR-004`). En RAG el
  tope por llamada del juez sigue gobernado exclusivamente por
  `adapter.judge_max_tokens` / `RAG_JUDGE_MAX_TOKENS` (default `600`):
  `LLM_MAX_TOKENS_JUDGE` MUST NOT presentarse como efectiva sobre las llamadas
  del juez RAG.
- FR-006 Cuando `ReflectionGuard.run` (`shared/llm/reflection.py`) corta el
  reintento de una iteracion ya fallida (`SPEC-105 FR-011`), la `LLMCallFailure`
  relanzada MUST incluir un mensaje explicito indicando que el reintento de GEPA
  se omitio sin realizar una nueva llamada al LLM.
- FR-007 (iteracion 3) En RAG, `adapter.task_max_tokens` del YAML (entero `>= 1`)
  MUST fijar el tope por llamada de la tarea, igual que `adapter.judge_max_tokens`
  para el juez. Sin el campo, el tope MUST seguir en `400`. Un valor invalido MUST
  rechazarse al validar la config. `LLM_MAX_TOKENS_TASK` sigue sin efecto en RAG.
  Motivo: `400` corto una respuesta con pasos explicitos (D-039 (a)).
- FR-008 (iteracion 4) En SQL, `adapter.task_max_tokens` del YAML MUST seguir la
  misma regla que FR-007, con default `200`. `LLM_MAX_TOKENS_TASK` sigue sin
  efecto en SQL.

## Criterios de exito (medibles, agnosticos a tecnologia)

- SC-001 Con `LLM_MAX_TOKENS_REFLECTION=65536` y un YAML con
  `models.max_tokens: 4000`, `reflection_config.max_tokens` queda en `65536` y
  `task_config.max_tokens` permanece en `4000` en ambos subproyectos (y con
  `LLM_MAX_TOKENS_TASK=8000`, `SimpleExtractorAdapter.task_max_tokens` y
  `run.json["models"]["task"]["max_tokens_requested"]` reflejan `8000`).
- SC-002 Sin `LLM_MAX_TOKENS_<ROL>` definida, todos los valores resueltos,
  `env_sources` y el comportamiento de ambos orquestadores y scripts son
  identicos a los previos a esta spec.
- SC-003 Un valor invalido en `LLM_MAX_TOKENS_<ROL>` (`"0"`, `"-5"`, `"abc"`,
  `"16.5"`, `"16_000"`) lanza `LLMConfigError` nombrando la variable antes de
  cualquier llamada de red.
- SC-004 Ante `finish_reason="length"` (`EmptyResponseError`, clase
  `presupuesto`) en reflexion, el reintento de GEPA en la misma iteracion no
  hace una segunda llamada HTTP, `usage["reflection"]["calls"]` suma `1` y el
  mensaje de la excepcion relanzada indica que el reintento fue omitido sin
  nueva llamada.
- SC-005 `./shared/utils/ci_local.sh` en verde (lint, security y tests con
  cobertura >= 85%).

## Escenarios (Given/When/Then)

- Given un YAML de `gepa_standalone` (`fast_gate_v1.yaml`) con
  `models.max_tokens: 4000`, `LLM_MODEL_TASK=azure/gpt-4.1-mini`,
  `LLM_MODEL_REFLECTION=gemini/gemini-4-carbon` y
  `LLM_MAX_TOKENS_REFLECTION=65536`, When corre `build_llm_configs` +
  `initialize_adapter`, Then `task` usa `4000` (sin error 400 en Azure) y
  `reflection` envia `65536` (registrado en `run.json`).
- Given un YAML de `dspy_gepa_poc` con `models.max_tokens: 4000` y
  `LLM_MAX_TOKENS_REFLECTION=65536`, When corre `setup_models`, Then
  `task_config.max_tokens == 4000` y `reflection_config.max_tokens == 65536`.
- Given `LLM_MAX_TOKENS_TASK=8000` y `config_snapshot.yaml` con
  `models.max_tokens: 4000`, When `run_inference` arma `task_config` via
  `LLMConfig.from_env("task", **models_overrides(...))`, Then
  `task_config.max_tokens == 8000`.
- Given `LLM_MAX_TOKENS_REFLECTION=0`, When se llama a `LLMConfig.from_env`,
  Then lanza `LLMConfigError` nombrando `LLM_MAX_TOKENS_REFLECTION`.
- Given una reflexion que trunca con `finish_reason="length"` en la iteracion 3,
  When GEPA 0.1.4 reintenta esa iteracion, Then `ReflectionGuard` relanza con
  mensaje de reintento omitido sin nueva llamada y `usage["reflection"]["calls"]`
  permanece en `1`.

## Coverage mapping (requisito -> derivado)

| Requisito | Derivado (codigo/test/config) |
|---|---|
| FR-001 | `shared/llm/config.py` (`LLMConfig.from_env`); `tests/test_shared_llm.py::TestLLMConfigFromEnv::test_reads_max_tokens_per_role_and_records_env_source`, `test_max_tokens_env_empty_is_unset` |
| FR-002 | `shared/llm/config.py` (`_parse_max_tokens`); `tests/test_shared_llm.py::TestLLMConfigFromEnv::test_max_tokens_env_invalid_raises_config_error` |
| FR-003 | `shared/llm/config.py` (`LLMConfig.from_env`, `env_sources["max_tokens"]` y filtro en `overrides`); `tests/test_shared_llm.py::TestLLMConfigFromEnv::test_max_tokens_env_wins_over_from_env_override`, `tests/test_role_connection.py` (sin clave cuando no se define), `tests/test_inference_run_check.py::TestRunInferenceStrict::test_run_inference_respeta_llm_max_tokens_task_sobre_snapshot` |
| FR-004 | `dspy_gepa_poc/reflexio_declarativa.py::setup_models`, `dspy_gepa_poc/scripts/diagnose_rule_baseline.py::_run_pilot`, `gepa_standalone/universal_optimizer.py` (`build_llm_configs`, `initialize_adapter` rama `extractor`), `gepa_standalone/adapters/simple_extractor_adapter.py`; `tests/test_universal_optimizer_configs.py::TestMaxTokensPerRolePrecedence`, `tests/test_inference_run_check.py::TestScripts::test_diagnose_rule_baseline_pilot_respeta_llm_max_tokens_task`, `tests/test_shared_llm.py::TestLLMConfigFromEnv::test_max_tokens_env_preserves_reasoning_floor_and_higher_values` |
| FR-005 | `shared/llm/config.py` (`_JUDGE_ROLE_VARS`, `resolve_judge_config`); `tests/test_judge_role.py::TestYamlOverridesAndInjection::test_judge_max_tokens_env_warns_without_judge_model_and_rag_keeps_adapter_cap` |
| FR-006 | `shared/llm/reflection.py` (`ReflectionGuard.run`); `tests/test_reflection_guard.py::TestReflectionProposer::test_retry_of_failed_iteration_does_not_call_again` (parametrizado con `formato` y `presupuesto` + conteo en `usage`) |
| FR-007 | `gepa_standalone/adapters/simple_rag_adapter.py`, `gepa_standalone/config_schema.py`, `gepa_standalone/universal_optimizer.py::initialize_adapter`; `tests/test_universal_optimizer_configs.py` (`test_rag_task_max_tokens_from_yaml_or_default`), `tests/test_rag_judge_json.py` (validacion y llamada) |
| FR-008 | `gepa_standalone/adapters/simple_sql_adapter.py`, `gepa_standalone/config_schema.py`, `gepa_standalone/universal_optimizer.py::initialize_adapter`; `tests/test_universal_optimizer_configs.py` (`test_sql_task_max_tokens_from_yaml_or_default`), `tests/test_rag_judge_json.py` (`test_sql_rejects_invalid_task_max_tokens`) |
| SC-001..SC-005 | Tests citados arriba + `./shared/utils/ci_local.sh` en verde |
