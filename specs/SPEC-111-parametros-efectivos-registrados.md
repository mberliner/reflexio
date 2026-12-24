# SPEC-111-parametros-efectivos-registrados — Parametros efectivos del run.json en la comparabilidad y en la inferencia

Estado: active
Iteracion: 3 (rev. 2026-12-05: enmienda de SPEC-125 FR-016 en FR-002 a FR-006 y FR-008)
Enmendada por: [[SPEC-125-proveedor-gemini]] FR-016 (FR-002 a FR-006, FR-008)
Depende de: [[SPEC-103-proveedor-anthropic]] (FR-012: parametros efectivos por rol en `run.json`), [[SPEC-106-roles-intercambiables]] (FR-006: proveedor y host por rol; D13: juez heredado)
Relacionada con: [[SPEC-100-veredicto-senal-ruido]] (FR-008, FR-009), [[SPEC-101-triaje-casos-nseeds]] (FR-002, FR-005), docs/PROTOCOLO_N_SEEDS.md, docs/analisis/METADATA_REPRODUCIBILIDAD.md, docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md
Cierra: D-028, D-029 y D-030 de `historial/sdd.md`
Plan de implementacion: specs/plans/PLAN_SPEC-111_parametros_efectivos.md

## User Story (prioridad)

Como persona que mide intervenciones con el protocolo de N seeds y que despues
audita o usa un programa optimizado, quiero que (1) la referencia previa y el
triaje solo comparen corridas con el mismo effort y el mismo modo de
razonamiento por rol, y (2) la inferencia sobre un run me avise (o se niegue a
correr) si la configuracion vigente no es la que uso la corrida, para que ni un
veredicto ni una auditoria mezclen configuraciones sin que yo lo sepa.
Prioridad: P1 (D-028 MUST cerrarse antes del primer lote de referencia con
Claude que varie effort o thinking).

## Contexto (estado al 2026-11-29)

- `run.json` guarda por rol `LLMConfig.effective_params()` (SPEC-103 FR-012):
  `model`, `temperature`, `effort`, `thinking`, `max_tokens`, `provider`,
  `endpoint_host` y otros. Conviven tres generaciones: anteriores a SPEC-103
  (solo `model`, `temperature`, `max_tokens`), anteriores a SPEC-106 (sin
  `provider` ni `endpoint_host`) y vigentes.
- Fuera de `anthropic/`, effort y thinking no se envian: `effort` es siempre
  `null` y `thinking` lo fija el modelo (`"always"` en reasoning models, `null`
  en el resto). Solo en `anthropic/` dependen de `LLM_EFFORT_<ROL>` y
  `LLM_THINKING_<ROL>` (`shared/llm/config.py::apply_constraints`).
- `seed_protocol` (`filter_reference_by_models`) y `seed_triage` (`_matches`,
  `target_models`) comparan solo la terna de modelos (D-028).
- `dspy_gepa_poc/run_inference.py` arma la configuracion con
  `LLMConfig.from_env("task")` y no aplica `models:` de `config_snapshot.yaml`:
  corre con los defaults del dataclass (`temperature=0.7`, `max_tokens=1000`)
  aunque la corrida haya usado otros, y no llama a `validate()` (D-029 (a)).
  `per_field_accuracy.py` y `diagnose_fast_gate_rule.py` tienen el mismo hueco.
- La columna `Run Directory` del CSV permite llegar al `run.json` de cada fila
  (relativa al directorio `results`, a veces con separador `\`).
  `migrate_metrics_csv._run_json` ya la resuelve, como helper privado.

## Alcance

Incluye: lectura compartida de `run.json`; comparabilidad por effort y thinking
en `seed_protocol` y `seed_triage` (solo roles `anthropic/`); resolucion pura de
los parametros objetivo del triaje; aplicacion de `models:` del YAML, validacion
local y comparacion contra el `run.json` en `run_inference.py`,
`per_field_accuracy.py` y `diagnose_fast_gate_rule.py` (con `--run-dir`);
`--strict` en esos tres; impresion de la terna objetivo por caso distinto en
`print_targets` (D-030); docs operativos y enmiendas a SPEC-100, SPEC-101 y
SPEC-103.

Excluye: `--cross-params` (effort y thinking son configuracion del modelo, como
la terna, que tampoco tiene `--cross-models`); `temperature` y `max_tokens` en
la comparabilidad del protocolo (viven en el YAML y son intervenciones
medibles); filtro por `Versiones Librerias` en `seed_triage` (limitacion
documentada en `docs/PROTOCOLO_N_SEEDS.md`); reconstruir la configuracion desde
`run.json` (SPEC-106 D14: la conexion solo sale de variables de entorno);
`witness_eval.py`, `diagnose_rule_baseline.py` y `flujo_intents/orchestrator.py`
(no cargan un run; `diagnose_rule_baseline` solo adopta el helper de FR-009);
inferencia de `gepa_standalone` (no tiene un entry point equivalente); columnas
nuevas en el CSV (SPEC-100 FR-007).

## Requisitos funcionales

### Lectura de run.json

- FR-001 `shared/logging/metadata.py` MUST exponer dos helpers publicos:
  `resolve_run_dir(results_dir: Path, run_dir_value: str | None) -> Path | None`
  (None si el valor es vacio, solo espacios o `N/A`; normaliza `\` a `/`, ver
  `docs/analisis/METADATA_REPRODUCIBILIDAD.md`) y `load_run_json(run_dir: Path | None) ->
  dict | None` (None si el directorio es None, si falta `run.json`, si no se
  puede leer o parsear, o si no es un objeto JSON). Ninguno lanza excepcion por
  un archivo ausente o corrupto. `migrate_metrics_csv` MUST usarlos y MUST NOT
  conservar su `_run_json` privado.

### Comparabilidad por effort y thinking (D-028)

- FR-002 Clave de parametros de una fila. Para cada rol de la terna (`task`,
  `reflection` y `judge`; el juez solo si su columna `Modelo Juez` no esta
  vacia) cuyo modelo en la fila tenga proveedor `anthropic`
  (`shared.llm.config.provider_of`), la clave MUST incluir el par
  (`effort`, `thinking`) leido de `run.json["models"][<rol>]`. Los roles de otro
  proveedor MUST NOT aportar a la clave (su effort y thinking los fija el
  modelo, ya cubierto por la terna). Una fila sin roles `anthropic/` tiene clave
  vacia y es comparable con cualquier otra de su terna.
  La clave de una fila MUST ser "desconocida" cuando algun rol `anthropic/` no
  la permita leer: falta `run.json`, falta `models.<rol>`, o falta la clave
  `effort` o la clave `thinking`. Clave presente con valor `null` es un valor
  conocido. MUST NOT inferirse un valor ausente.
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): donde esta FR y las
  siguientes dicen rol `anthropic/` (o proveedor `anthropic`), MUST leerse "rol
  cuyo proveedor registra effort/thinking": el perfil del proveedor lo declara
  (`profile_for(model).tracks_reasoning`, hoy `anthropic` y `gemini`). Los roles
  de un proveedor que no los registra siguen sin aportar a la clave.
- FR-003 `seed_protocol` MUST filtrar la referencia previa por la clave de
  FR-002 despues de igualar la terna (FR-008 de SPEC-100) y antes de igualar
  versiones (FR-009 de SPEC-100), con estas reglas:
  - sin claves conocidas en el lote nuevo: no filtra;
  - fila previa con una clave igual a alguna del lote nuevo: se conserva;
  - fila previa con clave desconocida: se conserva y se cuenta como no
    verificable;
  - fila previa con otra clave conocida: se excluye.
  `report()` MUST emitir un `[WARN]` por cada conteo no nulo (excluidas, no
  verificables) con la cantidad de filas, y el de exclusion MUST nombrar los
  valores del lote nuevo por rol (p. ej. `reflection effort=medium
  thinking=adaptive`) y decir que la terna es la misma, para no confundirse con
  la exclusion por modelo. Si no queda referencia, aplica `SIN REFERENCIA` de
  SPEC-100 FR-008.
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): los `[WARN]` MUST NOT
  nombrar a un proveedor ("Claude"); hablan de effort/thinking del rol.
- FR-004 Sin lote nuevo (`--report-only` o `[SKIP]` por dataset), si la
  referencia previa tiene filas de una misma terna con dos o mas claves
  conocidas distintas, `report()` MUST emitir un `[WARN]` equivalente al de
  "la referencia previa mezcla modelos distintos", sin filtrar.
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): el `[WARN]` MUST NOT
  nombrar a un proveedor.
- FR-005 Parametros objetivo del triaje. `shared/llm/config.py` MUST exponer una
  funcion pura `effective_reasoning(model: str, effort: str | None, thinking:
  str | None, role: str) -> tuple[str | None, str | None]` que devuelva el par
  (`effort`, `thinking`) que registraria `effective_params()` para esa
  configuracion, reusando la matriz (`resolve_anthropic_family`,
  `apply_constraints`) y MUST NOT reimplementar defaults (SPEC-103 FR-002). MUST
  NOT leer variables de entorno ni `.env`. Un valor invalido para el modelo
  propaga `LLMConfigError`.
  `seed_triage` MUST armar el objetivo por rol `anthropic/` con los valores
  crudos de `LLM_EFFORT_<ROL>` y `LLM_THINKING_<ROL>` con la misma precedencia
  que `target_models` (entorno > `.env` del subproyecto, via `dotenv_values`,
  sin `load_dotenv`). En RAG, un juez sin `LLM_MODEL_JUDGE` hereda modelo,
  effort y thinking del profesor (SPEC-106 D13); con `LLM_MODEL_JUDGE` usa
  `LLM_EFFORT_JUDGE` y `LLM_THINKING_JUDGE`. Si `effective_reasoning` lanza
  `LLMConfigError` para un rol, el objetivo de ese rol MUST quedar desconocido
  (comodin) y el diagnostico MUST agregar una advertencia con la variable
  invalida, sin cortar el tablero. Para el juez heredado, la variable nombrada
  MUST ser la del profesor (`LLM_EFFORT_REFLECTION` / `LLM_THINKING_REFLECTION`),
  nunca `LLM_*_JUDGE` (SPEC-106 FR-004).
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): `effective_reasoning`
  reusa el perfil del proveedor del modelo (`profile_for(model)`, via
  `effective_params()`) en lugar de `resolve_anthropic_family`, y el objetivo se
  arma por cada rol cuyo proveedor registra effort/thinking (FR-002 enmendada).
- FR-006 `seed_triage.diagnose` MUST contar como comparable una fila con la
  terna objetivo (comodines vigentes) y con clave igual al objetivo, o con clave
  desconocida, o con objetivo desconocido. Las filas con la misma terna y otra
  clave conocida MUST contarse aparte, y los textos MUST distinguir "otro
  modelo" de "mismo modelo, otro effort/thinking" (en la razon de
  `sin referencia comparable` y en la advertencia de filas ignoradas). Las filas
  con clave desconocida que se conservan MUST generar una advertencia con su
  cantidad. Si el objetivo no tiene ningun rol `anthropic/` (clave objetivo
  vacia), no hay filtro por effort/thinking: MUST NOT contarse filas
  desconocidas ni emitirse esa advertencia. `DUDOSO` por sin referencia comparable (SPEC-101 FR-003) aplica
  tambien cuando todas las filas de la terna difieren en effort o thinking.
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): "ningun rol `anthropic/`"
  se lee "ningun rol cuyo proveedor registra effort/thinking" (FR-002
  enmendada), y los textos MUST NOT nombrar a un proveedor.
- FR-007 Pureza (SPEC-100 FR-005, SPEC-101 FR-005). El filtro de FR-003 y
  `diagnose` MUST seguir sin I/O: reciben la clave de cada fila mediante un
  resolvedor inyectado (`Callable[[dict[str, str]], ParamKey | None]`, None =
  desconocida) o ya resuelta. El I/O (lectura de `run.json`) MUST vivir en
  `report()`/`main()` de `seed_protocol` y en `collect_diagnoses()` de
  `seed_triage`. `ConfigInfo` MUST exponer `results_dir` (directorio `results`
  del subproyecto, via `BasePaths`). Los llamadores existentes que no pasen
  resolvedor MUST conservar el comportamiento previo (sin filtro por clave).
- FR-008 `print_targets` MUST mostrar una linea por cada objetivo distinto de
  cada engine (no solo el del primer diagnostico: cierra D-030), y por cada rol
  `anthropic/` el effort y thinking objetivo, o `(desconocido)` si FR-005 lo dejo
  sin resolver.
  Enmendado por [[SPEC-125-proveedor-gemini]] FR-016 (2026-12-05): la linea se muestra por
  cada rol cuyo proveedor registra effort/thinking (FR-002 enmendada).

### Configuracion de la inferencia (D-029 (a))

- FR-009 `dspy_gepa_poc` MUST exponer una funcion
  `models_overrides(raw_config: dict) -> dict` que devuelva los overrides de
  `models:` admitidos (`temperature`, `max_tokens`, `cache`, solo los
  presentes). `ReflexioDeclarativa.setup_models`,
  `diagnose_rule_baseline._run_pilot` y los tres entry points de FR-011 MUST
  aplicarlos con ella, sin repetir la logica.
- FR-010 `shared/logging/metadata.py` MUST exponer una funcion pura
  `compare_role_params(current: dict, recorded: dict | None) -> ParamDiff` que
  compare `current` (salida de `effective_params()`) contra `recorded`
  (`run.json["models"][<rol>]`) en los campos `model`, `provider`,
  `endpoint_host`, `temperature`, `effort`, `thinking` y `max_tokens`.
  `ParamDiff` MUST distinguir: `missing` (sin `recorded`), `differences` (campo
  presente en ambos con valor distinto, con ambos valores) y `unverifiable`
  (campo ausente en `recorded`). Misma regla que FR-002: clave ausente no es
  `null`. Esquema anterior a SPEC-103 (`recorded` sin la clave
  `temperature_requested`): ese `run.json` guardaba los valores pedidos, no los
  enviados, asi que `temperature` y `max_tokens` MUST compararse contra
  `temperature_requested` y `max_tokens_requested` de `current` (si no, un
  reasoning model daria diferencias falsas: 0.1 contra 1.0 enviado). MUST NOT
  importar `dspy`.
- FR-011 `dspy_gepa_poc/run_inference.py`, `dspy_gepa_poc/scripts/per_field_accuracy.py`
  y `dspy_gepa_poc/scripts/diagnose_fast_gate_rule.py` (este ultimo solo con
  `--run-dir`) MUST, antes de cualquier llamada al LLM y en este orden:
  1. construir la configuracion de `task` con `from_env` y `models_overrides`
     del YAML que usan (`config_snapshot.yaml` del run en los dos primeros);
  2. llamar a `validate()` (error local con rol y variable, SPEC-106 FR-005);
  3. imprimir `connection_summary()` (nunca la credencial);
  4. comparar con `compare_role_params` contra `models.task` del `run.json` del
     run e imprimir un `[WARN]` por cada diferencia (campo, valor del run,
     valor vigente), uno que liste los campos no verificables y uno si falta el
     `run.json` o su `models.task`. Un `run.json` cuyo `models` o `models.task`
     no sea un objeto MUST tratarse como `models.task` faltante, sin excepcion.
  Sin diferencias, no verificables ni faltantes, MUST NOT imprimir `[WARN]`.
- FR-012 Los tres entry points de FR-011 MUST aceptar `--strict`. Con
  `--strict`, cualquier diferencia, campo no verificable o `run.json` faltante
  MUST terminar con codigo de salida distinto de 0 antes de configurar DSPy o
  llamar al LLM, con un mensaje que nombre la causa. Sin `--strict`, el
  comportamiento es el de FR-011 (avisa y sigue). `--strict` sin `--run-dir` en
  `diagnose_fast_gate_rule` MUST rechazarse como error de argumentos.

### Documentacion y specs relacionadas

- FR-013 MUST actualizarse: `docs/PROTOCOLO_N_SEEDS.md` (quitar la limitacion de
  D-028 y describir el filtro y sus `[WARN]`), `docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md`
  seccion 8 (`models:`, validacion, `[WARN]`, `--strict`),
  `docs/analisis/METADATA_REPRODUCIBILIDAD.md` (consumidores de `run.json` y helpers de
  FR-001) y `docs/configuracion/LLM_CONFIG.md` (enlace a la comparabilidad de effort y
  thinking, sin copiarla). Al cierre MUST enmendarse SPEC-100 FR-008, SPEC-101
  FR-002 y SPEC-103 FR-012 y Decisiones con una referencia a esta spec, sin
  copiar sus requisitos.

## Decisiones

- D-029 (b) se cierra como decision tomada: effort y thinking solo se
  configuran en `.env`; `models:` del YAML MUST NOT sobreescribirlos. Motivo
  (SPEC-103 Decisiones): su validez depende del modelo y del rol, que viven en
  `.env`, y un YAML con effort quedaria atado a un modelo. Se reabre solo ante un
  caso de uso concreto. Precedente: D-020.
- La comparabilidad del protocolo mira solo effort y thinking; la inferencia
  compara tambien `temperature` y `max_tokens`. En el protocolo, cambiar la
  temperatura del YAML es una intervencion a medir contra la misma referencia;
  en la inferencia se busca fidelidad a un run puntual.
- La inferencia avisa y no reconstruye: el `run.json` no guarda credenciales, y
  tomar el modelo del `run.json` con la credencial del `.env` mezclaria fuentes
  (SPEC-106 D14).
- `--strict` exige verificacion completa: un `run.json` anterior a SPEC-103 o
  SPEC-106 no permite verificar todos los campos y aborta. Sin `--strict`, se
  usa igual con `[WARN]`.

## Criterios de exito (medibles, agnosticos a tecnologia)

- SC-001 Con una referencia de la misma terna Claude y effort `medium` y `high`,
  un lote nuevo en `medium` compara solo contra las filas `medium`; el `[WARN]`
  de exclusion cuenta las filas `high` y dice que la terna es la misma.
- SC-002 Con referencias solo de roles no `anthropic/` (incluidas filas sin
  `run.json` o con `run.json` anteriores a SPEC-103), el veredicto, las filas de
  referencia y los `[WARN]` de `seed_protocol` y el estado de `seed_triage`
  son identicos a los previos a esta spec.
- SC-003 Para cada modelo `anthropic/` de la matriz con effort y thinking sin
  definir, y con un valor definido de cada uno, `effective_reasoning` devuelve el
  mismo par que `effective_params()` de una `LLMConfig` equivalente (test de
  ida y vuelta sin entorno).
- SC-004 Un `run.json` generado con `collect_model_info` a partir de una
  configuracion con `models:` aplicado produce 0 `[WARN]` al comparar contra la
  misma configuracion reconstruida por el entry point; cambiar un solo campo
  (modelo, host, temperatura, effort, thinking o `max_tokens`) produce
  exactamente un `[WARN]` que lo nombra.
- SC-005 Con `--strict`, una diferencia, un campo no verificable o un
  `run.json` faltante terminan con codigo distinto de 0 y 0 llamadas al LLM.
- SC-006 `./shared/utils/ci_local.sh` en verde (cobertura >= 85%), sin tests
  con red.

## Escenarios (Given/When/Then)

- Given filas previas de `cv_triage_v3` con `azure/gpt-4.1-mini` /
  `anthropic/claude-sonnet-5-5`, tres con `run.json` en effort `medium` y dos en
  `high`, When `seed_protocol` agrega un lote nuevo en `medium`, Then la
  referencia queda en 3 filas y aparece un `[WARN]` de 2 filas excluidas "con la
  misma terna".
- Given una fila previa Claude cuyo `Run Directory` no existe en disco, When se
  filtra, Then la fila se conserva y aparece un `[WARN]` de 1 fila no
  verificable.
- Given `.env` con `LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5` y sin
  `LLM_EFFORT_REFLECTION`, When `seed_triage` arma el objetivo, Then el profesor
  queda en el effort y thinking por defecto de la matriz, y `print_targets` los
  muestra.
- Given `LLM_EFFORT_REFLECTION=turbo`, When corre el triaje, Then el tablero se
  imprime, el objetivo del profesor queda `(desconocido)` y el diagnostico
  advierte la variable invalida.
- Given un run DSPy con `models: {temperature: 0.1, max_tokens: 4000}` y el
  `.env` sin cambios, When se corre `run_inference`, Then el LM se configura con
  esos valores y no aparece ningun `[WARN]`.
- Given el mismo run y el `.env` con otro `LLM_MODEL_TASK`, When se corre
  `run_inference --strict`, Then termina con codigo distinto de 0, nombra el
  campo `model` y no llama al LLM.
- Given `diagnose_fast_gate_rule --strict` sin `--run-dir`, Then es un error de
  argumentos.

## Coverage mapping (requisito -> derivado)

| Requisito | Derivado (codigo/test/config) |
|---|---|
| FR-001 | `shared/logging/metadata.py` (`resolve_run_dir`, `load_run_json`); `shared/utils/migrate_metrics_csv.py` sin `_run_json`; tests en `tests/test_shared_metadata.py` (`test_resolve_run_dir_aplica_strip_al_valor`) y `tests/test_migrate_metrics_csv.py` (`test_is_rag_run_usa_resolve_run_dir_con_strip`) |
| FR-002 | `shared/logging/metadata.py` (`param_key`, `make_param_resolver`, `ROLE_COLUMNS`), reexportadas en `shared/utils/seed_protocol.py`; tests en `tests/test_seed_protocol.py` (`TestParamKey`, `TestMakeParamResolver`, incluido `test_fila_azure_no_lee_disco`); roles Gemini (SPEC-125 FR-013): `TestComparabilidadGemini` |
| FR-003 | `shared/utils/seed_protocol.py` (`filter_reference_by_params`, `report`); tests en `tests/test_seed_protocol.py` (`TestFilterByParams`, `TestReportParams`, incluido `test_referencia_vacia_por_effort_da_sin_referencia`) |
| FR-004 | `shared/utils/seed_protocol.py` (`mixed_param_keys`, `report`); tests en `tests/test_seed_protocol.py` (`TestReportParams`) |
| FR-005 | `shared/llm/config.py` (`effective_reasoning`, exportada en `shared/llm/__init__.py`); `shared/utils/seed_triage.py` (`target_params`, `ParamTarget`); tests en `tests/test_shared_llm.py` (`test_sc003_*`) y `tests/test_seed_triage.py` (`TestTargetParams`, `TestTargetParamsRolDelNombre`, `TestTargetParamsGemini`, SPEC-125) |
| FR-006 | `shared/utils/seed_triage.py` (`diagnose`, `_params_match`); tests en `tests/test_seed_triage.py` (`TestDiagnoseParams`, incluida la clave objetivo vacia; `TestDiagnoseParamsGemini`, SPEC-125) |
| FR-007 | `shared/utils/seed_protocol.py` (`ConfigInfo.results_dir`, resolvedor inyectado); `shared/utils/seed_triage.py` (`collect_diagnoses`, un resolvedor por `results_dir`); tests de compatibilidad sin resolvedor en `tests/test_seed_protocol.py` y `tests/test_seed_triage.py` (`TestCollectDiagnosesResolvedor`, `test_sc002_solo_azure_igual_con_y_sin_resolvedor`) |
| FR-008 | `shared/utils/seed_triage.py` (`print_targets`); tests en `tests/test_seed_triage.py` (`TestPrintTargets`, `TestPrintLegend`) |
| FR-009 | `dspy_gepa_poc/config.py` (`models_overrides`, `MODEL_OVERRIDE_KEYS`); usada en `reflexio_declarativa.py` (`setup_models`), `scripts/diagnose_rule_baseline.py` y los tres entry points; tests en `tests/test_inference_run_check.py` (`TestModelsOverrides`) |
| FR-010 | `shared/logging/metadata.py` (`compare_role_params`, `ParamDiff`, `COMPARED_PARAM_FIELDS`); tests en `tests/test_shared_metadata.py` (`TestCompareRoleParams`, `TestCompareRoleParamsLegacyRequested`) |
| FR-011 | `dspy_gepa_poc/config.py` (`verify_task_config`), `format_param_diff` en `shared/logging/metadata.py`; `run_inference.py`, `scripts/per_field_accuracy.py`, `scripts/diagnose_fast_gate_rule.py`; tests en `tests/test_inference_run_check.py` (`TestVerifyTaskConfig`, `TestRunInferenceStrict`, `TestScripts`) y `tests/test_shared_metadata.py` (`TestFormatParamDiff`) |
| FR-012 | `--strict` en los tres entry points y `verify_task_config(strict=...)`; tests en `tests/test_inference_run_check.py` (`TestVerifyTaskConfig`, `TestRunInferenceStrict`, `TestScripts`) |
| FR-013 | `docs/PROTOCOLO_N_SEEDS.md`, `docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md` (seccion 8), `docs/analisis/METADATA_REPRODUCIBILIDAD.md`, `docs/configuracion/LLM_CONFIG.md` (fase 3); enmiendas en SPEC-100 FR-008, SPEC-101 FR-002 y SPEC-103 FR-012 y Decisiones (fase 4) |
| SC-001..SC-006 | SC-001 y SC-002 en `tests/test_seed_protocol.py` (`test_sc001_*`, `test_sc002_*`) y paridad de SC-002 en `tests/test_seed_triage.py`; SC-003 en `tests/test_shared_llm.py` (`TestEffectiveReasoning`, `test_sc003_todos_los_alias_y_snapshots`); SC-004 en `tests/test_shared_metadata.py` (`test_sc004_*`); SC-005 en `tests/test_inference_run_check.py` (`test_strict_*`); SC-006: `./shared/utils/ci_local.sh` en verde al cierre (2918 tests, cobertura 98,5%) |
