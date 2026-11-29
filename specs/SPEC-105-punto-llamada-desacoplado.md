# SPEC-105-punto-llamada-desacoplado — Punto de llamada propio, desacoplado de los internos de DSPy y GEPA

Estado: active
Iteracion: 7 (rev. 2026-11-29)
Enmendada por: [[SPEC-115-limite-de-tasa-proveedor]] (FR-002 y FR-011; iteracion 7,
`historial/sdd.md` 2026-11-29)
Origen: D-018 de `historial/sdd.md` (upgrade DSPy 3.2.1 -> 3.5.0 y GEPA 0.0.27 -> 0.1.4)
Plan: `docs/plans/PLAN_SPEC-105_revision_conformidad.md` (revision de conformidad, iter 6)
Depende de: [[SPEC-104-fallas-tecnicas-justas]] (sus requisitos no cambian; cambia donde se implementan)
Relacionada con: [[SPEC-100-veredicto-senal-ruido]] (regresion con N seeds y FR-009 de versiones),
[[SPEC-106-roles-intercambiables]] (las credenciales por rol se resuelven en `LLMConfig` y llegan a
este punto de llamada en los kwargs de cada llamada), [[SPEC-115-limite-de-tasa-proveedor]]
(reintentos de 429 en el punto de llamada, `draft`), [[SPEC-103-proveedor-anthropic]],
`docs/ARCHITECTURE.md`, `docs/LLM_CONFIG.md`

## User Story (prioridad)

Como persona que mantiene el laboratorio, quiero que toda llamada al LLM de los
dos subproyectos pase por un punto de llamada propio que dependa solo de la API
publica de DSPy y GEPA, para poder actualizar esas librerias sin reimplementar la
deteccion de fallas, el conteo de tokens ni la medicion, y para que un upgrade
incompatible falle en CI y no en una corrida paga.
Prioridad: P1

## Hechos de las librerias en que se apoyan los FR

Verificados en dspy 3.5.0 y gepa 0.1.4 (relevamiento y codigo previo: D-018).

- `dspy.LM(engine=...)` acepta un engine propio con `complete(Request) -> Response`
  (API publica); `num_retries=0` anula los reintentos de dspy. `execute` corre el
  engine dentro de `error_boundary(unexpected=True)`: lo que no es `dspy.LMError`
  sale como `LMUnexpectedError` (la original en `__cause__`); una `dspy.LMError`
  pasa por identidad (FR-002). `execute` consulta la cache antes del engine
  (FR-009).
- lm15 no expone un conversor publico de `Request` a Chat Completions; si expone
  los tipos `dspy.lm15.Request`, `Message`, `TextPart`, `Config`, `Response` y
  `Usage` (FR-002). Guarda `Config.response_format` en forma canonica
  (`{"type": "json_schema", "schema", ...}`), no en la de Chat Completions
  (`{"type": "json_schema", "json_schema": {...}}`) (SC-008).
- El adapter por defecto es `XMLAdapter(use_native_function_calling=True)`,
  tambien al formatear el dataset reflexivo de `dspy.GEPA` (FR-012).
  `ChatAdapter` cae a `JSONAdapter` solo ante `AdapterParseError`.
- `ChainOfThought` tipa `reasoning` como `dspy.Reasoning`; con un LM que declara
  `supports_reasoning` el adapter quita el campo del prompt y pide razonamiento
  nativo (FR-013).
- El proposer por defecto de `dspy.GEPA` es `InstructionProposer` (JSON);
  `instruction_proposer` (`dspy.GEPA`) y `custom_candidate_proposer`
  (`gepa.optimize`) aceptan un `ProposalFn` publico de GEPA (FR-010).
- GEPA 0.1.4 reintenta una vez, por tarea, la reflexion fallida de una
  iteracion, en los dos subproyectos (FR-011).

## Requisitos funcionales

- FR-001 Toda llamada al LLM de `dspy_gepa_poc` y de `gepa_standalone`, en todos
  los roles (tarea, reflexion, juez), MUST pasar por un unico punto de llamada
  propio (`shared/llm/`), que es el que invoca a LiteLLM. La herramienta de
  diagnostico `shared/utils/check_deployments.py` MAY llamar a LiteLLM directo:
  no corre experimentos ni escribe `run.json`. Toda otra excepcion MUST
  declararse aca y en `tests/test_single_call_point.py::ALLOWED_CALL_SITES`.
- FR-002 En `dspy_gepa_poc`, el punto de llamada MUST conectarse a DSPy mediante
  un engine propio pasado a `dspy.LM(engine=...)` (contrato publico
  `complete(Request) -> Response`), con los reintentos de DSPy desactivados
  (`num_retries=0`): los unicos reintentos son los del punto de llamada:
  SPEC-104 FR-011 y, para el 429, SPEC-115 FR-004.
  El engine MUST ser dueno de la conexion y de los parametros de generacion de
  la config (ya restringidos por `LLMConfig.apply_constraints`); `dspy.LM` MUST
  NOT recibirlos. La traduccion `Request` -> Chat Completions MUST ser del repo,
  sobre los tipos publicos de `dspy.lm15`, y MUST rechazar
  (`dspy.lm15.UnsupportedFeatureError`, antes de llamar) lo que no sabe enviar
  (herramientas, partes no textuales, `continuation`, campos de `Config` no
  traducidos, incluidos los que agregue una version nueva; alcance actual y
  ampliacion en D-027). Las `LLMCallFailure` y `RunAborted` que lanza el punto
  de llamada MUST llegar al codigo del repo con su clase, sus atributos y su
  causa: el engine MUST relanzarlas como subclase de su clase y de
  `dspy.LMError` (publica), que dspy deja pasar por identidad.
- FR-003 La deteccion y clasificacion de fallas de SPEC-104 (capa 1,
  `finish_reason`, respuesta sin texto, mapeo de excepciones de LiteLLM) MUST
  hacerse en el punto de llamada sobre la respuesta y las excepciones crudas de
  LiteLLM, igual en los dos subproyectos. MUST NOT depender de como DSPy
  convierta o registre esas respuestas.
- FR-004 El uso de tokens y el `finish_reason` que necesita la atribucion contra
  el baseline (SPEC-104 FR-004) MUST registrarse en el punto de llamada. MUST NOT
  leerse de `dspy.LM.history`.
- FR-005 El codigo del repo MUST NOT sobrescribir metodos ni importar simbolos
  privados (prefijo `_`) o no documentados de `dspy`, `gepa` ni `litellm`.
- FR-006 Los requisitos de SPEC-104 MUST seguir cumpliendose sin cambio de
  comportamiento observable: misma clasificacion, mismos conteos, mismos abortos,
  mismo `run.json` y mismo CSV.
- FR-007 Cada superficie publica de `dspy`, `gepa` y `litellm` que usa el repo
  MUST tener un test de contrato que falle en CI si un upgrade la cambia de forma
  incompatible (firma, tipo devuelto o comportamiento del que dependemos).
- FR-008 `requirements.txt` MUST fijar `dspy`, `gepa`, `litellm` y `openai` con
  version exacta (`==`).
- FR-009 `cache: true` MUST fallar al armar el LM (`LLMConfigError`), no
  apagarse en silencio, porque una respuesta cacheada no pasa por el punto de
  llamada: sin uso de tokens del rol ni `finish_reason` para la atribucion
  contra el baseline (FR-004). Habilitarla MUST exigir registrar esos datos
  tambien en el acierto de cache.
- FR-010 El paso de reflexion de GEPA MUST ser del repo y unico para los dos
  subproyectos (`shared/llm/reflection.py::ReflectionProposer`): plantilla del
  prompt, renderizado de los ejemplos con feedback, extraccion de la instruccion
  y deteccion de `formato` (SPEC-104 FR-005). MUST conectarse solo por los
  parametros publicos `instruction_proposer` (`dspy.GEPA`) y
  `custom_candidate_proposer` (`gepa.optimize`), y ser tambien el callback
  `on_proposal_start`. MUST NOT depender de los prompts, extractores ni
  proposers por defecto de `dspy` o `gepa`. La plantilla vigente
  (`REFLECTION_PROMPT_ID = "gepa-0.0.27-default"`) MUST producir byte a byte el
  prompt historico (GEPA 0.0.27 / dspy 3.2.1); cambiarla es un cambio de
  optimizacion: id nuevo y medicion con N seeds (SPEC-100), no un ajuste.
- FR-011 El reintento de la reflexion fallida que agrega GEPA 0.1.4 MUST NOT
  llamar de nuevo al LLM ni registrar otra falla: con la iteracion conocida,
  el guard relanza la falla ya registrada (SPEC-104: una propuesta, un intento,
  una falla; los unicos reintentos son los del punto de llamada: SPEC-104
  FR-011 y, para el 429, SPEC-115 FR-004).
- FR-012 El adapter de la tarea en `dspy_gepa_poc` MUST ser del repo: los entry
  points MUST configurar dspy solo con `shared/llm/dspy_lm.py::configure_dspy`,
  que fija `dspy.ChatAdapter()`. MUST NOT depender del adapter por defecto de
  `dspy`. Cambiar de adapter es un cambio de optimizacion (medicion con N seeds,
  como FR-010), no un ajuste.
- FR-013 El codigo de produccion MUST crear `ChainOfThought` solo con
  `shared/llm/dspy_lm.py::chain_of_thought`, que fija el campo `reasoning` como
  texto (`str`). MUST NOT depender del tipo por defecto de `dspy` para ese
  campo. Cambiarlo es un cambio de optimizacion, como FR-012.
- FR-014 El punto de llamada MUST pasar `drop_params=True` como argumento de
  cada llamada a LiteLLM, igual en todos los caminos y roles (con y sin sonda
  previa). El codigo de produccion MUST NOT asignar el global
  `litellm.drop_params`: su valor dependeria de que funcion corrio antes en el
  proceso. Con `True` LiteLLM descarta un parametro que el proveedor no soporta
  en lugar de fallar; `LLMConfig.apply_constraints` ya filtra los parametros
  conocidos por modelo.

## Criterios de exito (medibles, agnosticos a tecnologia)

- SC-001 Un upgrade de `dspy` o `gepa` que no cambia ninguna superficie de
  `tests/test_lib_contracts.py::SURFACES` no requiere cambios de codigo fuera de
  `shared/llm/` y de los tests de contrato.
- SC-002 Todo upgrade de `dspy` o `gepa` que se fija en `requirements.txt` MUST
  tener una regresion con N=5 seeds (SPEC-100, `--cross-versions`) con primario
  `RUIDO` o `MEJORA` (no `REGRESION`) en los casos de referencia, registrada en
  `historial/sdd.md`.
- SC-003 Un cambio del punto de llamada no cambia los scores: SC-006 de SPEC-104
  sigue verde y la corrida simulada de cada orquestador da los mismos scores,
  `run.json` y CSV que antes del cambio.
- SC-004 SC-009 de SPEC-104 (mapeo de fallas de LiteLLM) sigue verde en los dos
  subproyectos.
- SC-005 Cero imports de simbolos privados de `dspy`/`gepa`/`litellm` en el
  codigo del repo, verificado por un test que recorre los imports.
- SC-006 Ante un cambio incompatible simulado de una superficie publica usada, al
  menos un test de contrato falla.
- SC-007 El prompt de reflexion que llega al LLM en los dos subproyectos es
  identico byte a byte al historico (GEPA 0.0.27 / dspy 3.2.1) para el mismo
  dataset reflexivo, verificado contra un golden generado con el codigo real de
  GEPA 0.0.27.
- SC-008 Los mensajes de la tarea que llegan a LiteLLM con `ChatAdapter` y con
  `JSONAdapter` (incluido el `response_format` de `JSONAdapter`), y los de
  `ChainOfThought` con `ChatAdapter` (con un modelo con y sin reasoning, sin
  `reasoning_effort` en la llamada), son identicos byte a byte a los de dspy
  3.4.1 para la misma firma, demos e input, verificado contra un golden generado
  con el codigo real de dspy 3.4.1.

## Escenarios (Given/When/Then)

- Given una corrida de `dspy_gepa_poc` con dspy 3.5.0, When el proveedor
  devuelve `finish_reason="length"`, Then la falla se clasifica `presupuesto`
  igual que con dspy 3.2.1 y queda en `run.json` con el mismo conteo.
- Given LiteLLM lanza un `RateLimitError`, When ocurre dentro de una llamada de
  DSPy, Then el punto de llamada lo clasifica antes de que DSPy lo vea y DSPy no
  lo reintenta.
- Given una evaluacion del baseline, When se necesita su `finish_reason` para
  atribuir una falla, Then sale del punto de llamada y no del historial de DSPy.
- Given un upgrade de `dspy` que cambia la firma de `dspy.GEPA` o el contrato de
  engine, When corre el CI, Then falla un test de contrato antes de cualquier
  corrida paga.
- Given el codigo del repo, When se agrega un import de un simbolo privado de
  `dspy`, Then falla el test de SC-005.
- Given un upgrade de `dspy` o `gepa` que cambia su prompt de reflexion por
  defecto, When corre una optimizacion, Then el prompt enviado no cambia (es el
  del repo).
- Given una reflexion con falla de `formato` en la iteracion 3, When GEPA 0.1.4
  la reintenta, Then no hay segunda llamada al LLM y la falla cuenta una vez.
- Given dspy 3.5.0 y un engine propio, When el punto de llamada lanza
  `LLMCallFailure` o `RunAborted`, Then el codigo del repo la atrapa con su
  clase y su causa (no un `LMUnexpectedError`).
- Given un upgrade de `dspy` que cambia el adapter por defecto, When corre una
  optimizacion, Then el prompt de la tarea no cambia (es el de `configure_dspy`).
- Given `run_inference` sin sonda previa y una optimizacion que si la corre,
  When cada una llama al LLM, Then las dos llamadas llevan `drop_params=True`
  como argumento y el global `litellm.drop_params` no cambia.

## Coverage mapping (requisito -> derivado)

Completo: implementado sobre dspy 3.5.0 +
gepa 0.1.4 (D-018 b1 sobre 3.2.1, b2 sobre 3.4.1, b3 sobre 3.5.0), regresion
paga (SC-002) en D-018 c2 y contratos con mutacion simulada por superficie
(SC-006, 2026-11-26).

| Requisito | Derivado (codigo/test/config) |
|---|---|
| FR-001 | hecho: `shared/llm/call.py::checked_response` (unica llamada a `litellm.completion`), usado por `checked_completion*` y por `CheckedEngine.complete`; `tests/test_single_call_point.py` (excepcion declarada `shared/utils/check_deployments.py` en `ALLOWED_CALL_SITES`) |
| FR-002 | hecho (D-018 b3): `shared/llm/dspy_lm.py` (`CheckedEngine`, `request_to_chat`, `chat_response`, `dspy_visible`, `checked_lm`); `LLMConfig.get_dspy_lm()` devuelve `dspy.LM(engine=CheckedEngine(...), num_retries=0, cache=False)`; `tests/test_dspy_engine.py` |
| FR-003 | hecho: `raise_for_response` / `call_with_infra_retry` dentro de `checked_response`; el engine propaga la `LLMCallFailure` sin disfraz (`dspy_visible`, `tests/test_dspy_engine.py::TestFailuresThroughDspy`); `tests/test_litellm_failure_mapping.py` (`TestCheckedLMRaiseForResponse`, `test_retry_counts_checked_lm`), `tests/test_failures.py::test_checked_lm_context_window_is_entrada_with_litellm_cause` |
| FR-004 | hecho: `record_usage` y `capture_finish_reason` en `checked_response`; `baseline_caller` usa `capture_finish_reason`; el orquestador reinicia el tracker en `setup_models`; eliminados `record_dspy_history` y `_HistoryRecorder` |
| FR-005 | hecho: sin overrides ni imports privados de dspy; eliminados `_SafeJSONAdapter`/`_SafeChatAdapter` (`dspy_gepa_poc/call_failures.py`), `_HistoryRecorder`, el corte con `ContextWindowExceededError` de `CheckedLM` (b2) y despues `CheckedLM` (b3); `tests/test_lib_contracts.py::TestNoPrivateLibrarySymbols` |
| FR-006 | `tests/test_sc006_no_failure_regression.py`, tests de SPEC-104 |
| FR-007 | hecho: inventario `tests/test_lib_contracts.py::SURFACES` (superficies de `dspy`, `gepa` y `litellm`), verificado completo por `TestSurfaceInventoryIsComplete` (todo nombre usado por produccion mapea a una superficie); contratos en `tests/test_lib_contracts.py` (`TestOptimizerConstructionContracts`, `TestDspyContracts`: tipos y `Config` de `dspy.lm15`, excepciones, `compile`/`DspyGEPAResult`, `Evaluate`, `named_predictors`, `LabeledFewShot`; `TestGepaContracts`: `EvaluationBatch`, `GEPAAdapter`, `GEPAResult`, `ProposalStartEvent`; `TestLitellmContracts`: firma de `completion`, pistas de capacidad, `drop_params`), `tests/test_dspy_engine.py` (`TestDspyEngineContract`, `TestTaskPromptUnchanged`), `tests/test_single_call_point.py` (fallback de adapters, una llamada por falla), e2e de `tests/test_reflection_guard.py` (proposer y callbacks en `dspy.GEPA` y `gepa.optimize`), `tests/test_litellm_failure_mapping.py` (excepciones y respuesta 200) |
| FR-008 | hecho: `requirements.txt` (`dspy==3.5.0`, `gepa==0.1.4`, `litellm`, `openai`); `tests/litellm_failure_payloads.py::EXPECTED_VERSIONS` |
| FR-009 | `LLMConfig.get_dspy_lm()`; `tests/test_shared_llm.py::TestLLMConfigGetDspyLM::test_cache_is_rejected` (revisado con el engine en D-018 b3) |
| FR-010 | hecho: `shared/llm/reflection.py` (`REFLECTION_PROMPT_TEMPLATE`, `render_reflection_prompt`, `extract_instruction`, `ReflectionProposer`); conectores `shared/llm/dspy_lm.py::dspy_reflection_proposer` -> `GEPAOptimizer` y `gepa_standalone/core/llm_factory.py::create_reflection_proposer` -> `universal_optimizer`; `tests/test_reflection_guard.py`, `tests/test_reflection_prompt.py` |
| FR-011 | hecho: `ReflectionGuard.run` (falla por iteracion); `tests/test_reflection_guard.py::TestReflectionProposer::test_retry_of_failed_iteration_does_not_call_again` y los e2e de umbral (3 llamadas, 4 intentos) |
| FR-012 | hecho (D-018 b3): `shared/llm/dspy_lm.py::configure_dspy` en los entry points de `dspy_gepa_poc` (orquestadores, `run_inference`, scripts); `tests/test_dspy_engine.py::TestEntryPointsUseConfigureDspy`, `TestTaskPromptUnchanged`; `tests/conftest.py::repo_dspy_adapter` |
| FR-013 | hecho (D-018 c2, iter 5): `shared/llm/dspy_lm.py::chain_of_thought` en `dspy_gepa_poc/dynamic_factory.py`; `tests/test_dspy_engine.py::TestEntryPointsUseConfigureDspy::test_no_bare_chain_of_thought_in_production`, `TestTaskPromptUnchanged::test_chain_of_thought_messages_match_dspy_3_4_1` |
| FR-014 | hecho (subfase 2c del plan): `shared/llm/call.py::_raw_completion` pasa `drop_params=True` por llamada; eliminadas las cuatro asignaciones globales (`shared/llm/config.py` `get_lm_function` y `validate_connection`, `gepa_standalone/core/llm_factory.py::call_llm`, `gepa_standalone/adapters/simple_rag_adapter.py`), que dejaban al camino DSPy sin sonda (`run_inference`, `flujo_intents`, scripts) con `False`; `tests/test_single_call_point.py::TestDropParamsPerCall` (AST sin asignacion global y un test por camino: DSPy sin sonda, `get_lm_function`, `call_llm`, RAG tarea y juez, sonda); contrato `TestLitellmContracts::test_drop_params_kwarg` con su mutacion. Efecto: el 422 de OpenAI en `gepa_standalone` pasa de 2 llamadas HTTP a 1, misma clase y conteo |
| SC-001 | `tests/test_lib_contracts.py` (`SURFACES` y contratos). Evidencia del paso 3.4.1 -> 3.5.0 (D-018 b3): fuera de `shared/llm/` y sus tests solo cambio la version fijada y la llamada a `dspy.configure` de los entry points (FR-012, hallazgo del upgrade) |
| SC-002 | `seed_protocol.report(..., cross_versions=True)`; registro por upgrade en `historial/sdd.md`. Evidencia: D-018 c1 (gepa 0.0.27 -> 0.1.4, dspy 3.2.1 -> 3.4.1, RUIDO en los dos subproyectos) y c2 (dspy 3.4.1 -> 3.5.0, `CV Extraction v3` de `dspy_gepa_poc`, N=5: RUIDO, delta Rob -0,33) |
| SC-003 | `tests/test_sc006_no_failure_regression.py` + `tests/orchestrator_e2e.py` (verde sobre 3.4.1 y 3.5.0); la regresion real es D-018 (c1) y (c2) |
| SC-004 | `tests/test_litellm_failure_mapping.py` (re-verificado sobre 3.5.0) |
| SC-005 | hecho: `tests/test_lib_contracts.py::TestNoPrivateLibrarySymbols` (AST de `shared`, `dspy_gepa_poc`, `gepa_standalone`) |
| SC-006 | hecho (2026-11-26): `tests/test_lib_contracts.py::TestContractsDetectIncompatibleChanges`: `MUTATIONS` simula con `monkeypatch` cambios incompatibles (al menos uno por cada superficie de `SURFACES`, verificado por `test_every_surface_has_a_mutation`) y `test_contract_turns_red` exige que el contrato de esa superficie falle con la excepcion esperada; verificado que cada uno falla por el motivo simulado y no por un efecto colateral |
| SC-007 | hecho: `tests/test_reflection_prompt.py` + `tests/fixtures/reflection_prompt_gepa_0_0_27.json` |
| SC-008 | hecho: `tests/test_dspy_engine.py::TestTaskPromptUnchanged` (incluye `test_chain_of_thought_messages_match_dspy_3_4_1` y `test_json_adapter_messages_match_dspy_3_4_1` con `openai/gpt-4o-mini` y `azure/gpt-5.4-mini`), `TestChatResponseFormat` + `tests/fixtures/task_prompt_dspy_3_4_1.json` |
