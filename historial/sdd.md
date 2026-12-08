# Historial SDD — log evolutivo y deuda arrastrada

Registro vivo de la adopcion de SDD en el proyecto. Dos partes:

1. **Deuda arrastrada**: pendientes que se re-explicitan en cada entrada hasta
   resolverse. Es el mecanismo anti "cascada encubierta": un pendiente no
   desaparece por olvido, sigue listado hasta que alguien lo cierra o lo descarta
   con justificacion. SSOT del protocolo: `../docs/SDD_PROTOCOLO.md`.
2. **Log de fases**: entradas datadas (YYYY-MM-DD) con que cambio y por que.

Regla: cuando una entrega produce un bloque `[SDD-Check]` con "Deuda arrastrada"
distinta de "ninguna", ese item MUST aparecer en la tabla de abajo. Al
resolverse, se mueve a "Deuda resuelta" con la fecha y el cierre.

---

## Deuda arrastrada (abierta)

| ID | Descripcion | Origen | Estado |
|---|---|---|---|
| D-001 | Datasets CV `_v2` con `gold_verificado=no` pendientes de revision humana | Protocolo N seeds (`docs/PROTOCOLO_N_SEEDS.md`) | Abierta — bloquea conclusiones definitivas sobre v2 |
| D-005 | Naming definitivo de `dspy_gepa_poc`: el sufijo "POC" ya no refleja el estado. Opciones evaluadas: `dspy_gepa`, `reflexio_dspy`. Impacto: renombrar modulo + imports en todo el repo. Esfuerzo medio | `docs/MEJORAS_PENDIENTES_DSPY_GEPA_POC.md` (T2-2, eliminado) | Abierta |
| D-006 | Reducir duplicacion restante: ~70 lineas de data loading (60% similitud) y ~200 de orquestacion (50%) entre subproyectos. Riesgo bajo. Esfuerzo medio | `docs/MEJORAS_PENDIENTES_DSPY_GEPA_POC.md` (T3-4, eliminado) | Abierta |
| D-014 | Etapas nuevas diferidas de flujo-intents (decision del usuario, 2026-06-16): (a) **admisibilidad** que absorba §9.2 (atributos protegidos en decisiones de acceso) y §7.4 (duplicado), hoy sin etapa tras sacarlas de factibilidad — reasignar TC-REJ-09/TC-REJ-10; (b) etapa para **valor real** ("resuelve un dolor de negocio") hoy no cubierta por solidez; (c) reubicar **`devolucion_no_ia`** ("no requiere IA") fuera de solidez a esa etapa nueva. Hasta entonces `no_ia` se deja en solidez para no romper el holdout (TC-REJ-06) | Alineacion al Marco de Gobierno (Solidez/Factibilidad), 2026-06-16 | Abierta |
| D-015 | Residuales del fast_gate determinista (post D-013): (a) **alto_impacto es el cuello** (~80% sobre el test, varianza alta 56-80% entre corridas; sobre-escala a Negro en casos acotados/reversibles) -> medir con N seeds y/o curar demos few-shot de casos limite; (b) **`run_inference.py` usa `create_module` generico**, no `rule_derived` -> en produccion no derivaria el color; (c) el **gold de `alto_impacto` del test es aproximado** (=Negro) para casos P5=No (no afecta el color, si la metrica del campo); (d) GEPA con VAL chico no aporta -> evaluar VAL mayor si se busca exprimir GEPA (**actualizado 2026-06-18**: val ampliado a 22 sigue en techo 86-91%; GEPA+gpt-5 N=3 elige baseline 3/3 con budget completo -> el cuello es senal en val, no budget; pendiente val ~40-50 con casos borde donde el baseline falle) | Cierre de D-013 (2026-06-16) | **Abierta solo por (c).** **(a) cerrada 2026-06-20** (descomposicion `rule_derived_alto`: el LLM responde 8 sub-hechos objetivos y `derive_alto_impacto` aplica la precedencia; baseline color TEST 83,3% = no-inferior al ~81-82% y AUDITABLE; el techo ~80% es estructural de la tarea, no atacable por esta via); **(b) cerrada 2026-06-20** (`run_inference.py` ramifica por `module.type`: `rule_derived`/`rule_derived_alto` derivan en produccion); **(c) avanza 2026-06-20** (alto_impacto medido sobre P5=Si con gold fiable; train+val anotados al 100% en `_FG_SUBHECHOS` -- invariante 0 mismatches; el few-shot libre que esto habilita se midio y quedo REFUTADO como mejora (= techo en color, peor en alto_impacto, GEPA delta negativo en 3+3 runs); resta solo curar el gold aproximado P5=No del TEST + hallazgo de gold inconsistente R02 vs R15/R19); **(d) cerrada 2026-06-18** — VAL ampliado a 46 casos borde, refutado a N=3 con gpt-5-mini Y gpt-4.1-mini (ambos RUIDO[SOBREAJUSTE]): el VAL sigue en techo 89-93% con los dos modelos y GEPA no generaliza (gap val-test +10/+14). El cuello es la REPRESENTATIVIDAD val-vs-test (los casos borde sinteticos no capturan la dificultad del TEST), no el tamaño/budget/modelo. Dataset ampliado conservado como banco de medicion |
| D-023 | Limites de deteccion de LiteLLM 1.108.5 + openai 3.57.0 que SPEC-104 no puede cubrir sin parchear LiteLLM: (a) Anthropic `stop_reason="model_context_window_exceeded"` llega como `finish_reason="stop"` sin rastro (texto parcial evaluado como completo); (b) 400 de politica de Anthropic con texto no reconocido llega como `BadRequestError` sin `body` y aborta como `configuracion`; (c) bug de 422 con `openai/` + el global `litellm.drop_params=True` que repite la llamada y devuelve `None` (desde SPEC-105 FR-014, 2026-11-29, el repo no fija el global y pasa `drop_params=True` por llamada, que no lo dispara: el 422 sale como `BadRequestError` en 1 llamada; sigue verificado en `tests/test_litellm_failure_mapping.py` por si vuelve); (d) HTTP 413 generico mapeado distinto por proveedor (`RateLimitError` en OpenAI, `APIError(413)` en Azure, `BadRequestError(400)` en Anthropic). Evidencia y regresion: `tests/test_litellm_failure_mapping.py` (320 tests, fallan si una actualizacion cambia el mapeo). Re-verificar con SC-009 de SPEC-104 en cada actualizacion de LiteLLM o del SDK de openai (relacionada con D-018) y reportar upstream si sigue | Verificacion de LiteLLM para SPEC-104 (2026-11-23) | Abierta |
| D-026 | Prompt de reflexion como variable de experimento (SPEC-105 FR-010): hoy hay una sola plantilla (`gepa-0.0.27-default`). Antes de introducir otra (p. ej. adaptar el `ProposeInstruction` de dspy 3.4.1, o sus `skills` / `max_chars`) MUST registrarse `REFLECTION_PROMPT_ID` en `run.json` y en el CSV y entrar en la comparabilidad de SPEC-100 (como las versiones de librerias, FR-009), y la plantilla nueva se mide con N seeds contra la vigente | D-018 (b2), 2026-11-25 | Abierta. No bloquea (c1): con un unico prompt, el id es constante en todas las corridas |
| D-027 | Alcance de la traduccion `Request` -> Chat Completions del engine propio (`shared/llm/dspy_lm.py::request_to_chat`, SPEC-105 FR-002): solo cubre texto (mensajes `user`/`assistant`, `system` de texto y los campos de `Config` de `_CONFIG_PARAMS`). Herramientas (`Request.tools`, `ToolCallPart`/`ToolResultPart`, function calling nativo de `JSONAdapter`/`XMLAdapter`/`ReAct`), partes no textuales (`dspy.Image`, audio, documentos), `continuation` (firmas de thinking), `Config.reasoning`, `tool_choice`, `logprobs`, `top_k`, cache de prompt y todo campo nuevo de `Config` lanzan `dspy.lm15.UnsupportedFeatureError` antes de llamar. Ademas la `Response` que ve dspy lleva siempre `finish_reason="stop"` y solo texto (sin `reasoning_content`; el `finish_reason` crudo queda en el punto de llamada). Hoy el repo no usa nada de eso (verificado: sin `ReAct`, `dspy.Tool`, `dspy.Image` ni `reasoning_effort` en `dspy_gepa_poc`/`shared`), asi que no hay perdida silenciosa: falla fuerte. Si un caso nuevo los necesita, ampliar la traduccion con su test y revisar el `allow_tool_calls` de `checked_response` (hoy sin uso desde DSPy) | D-018 (b3), 2026-11-25 | Abierta. No bloquea SPEC-106. Revision 2026-11-25 (D-018 c2): `Config.reasoning` si llegaba desde dspy (CoT por defecto de 3.5.0 con gpt-5.x) y fallo fuerte como estaba previsto; ya no llega (`chain_of_thought`). `response_format` ahora se traduce a la forma de Chat Completions (`chat_response_format`) |
| D-031 | `gepa_standalone/adapters/base_adapter.py::BaseAdapter.__init__` reconstruye la config de tarea desde el entorno (`get_task_config()`) en lugar de recibir la que se valido en el Step 2: el mismo patron que SPEC-106 FR-004 prohibio para el juez. Hoy la conexion resultante es la misma (mismo `from_env`), asi que no incumple FR-005; un cambio del entorno entre el Step 2 y el Step 4 (o un override futuro) haria que la tarea corra con una config no validada. Correccion natural: inyectar la config de tarea como se inyecta el juez | SPEC-106 revision (R6, 2026-11-27) | Abierta. Observacion fuera de alcance de SPEC-106 |
| D-032 | `save_aborted_run` (ambos orquestadores) y `shared/logging/metadata.py::collect_model_info` no toleran `reflection_config is None`. Hoy no es alcanzable: `baseline_only.py` (unico entry point sin profesor) no los llama y el optimizador siempre usa los dos roles. Se vuelve alcanzable si un entry point que solo usa `task` (SPEC-106 FR-005) registra una corrida o un aborto | SPEC-106 supervision (R7, 2026-11-27) | Abierta. Severidad baja |
| D-033 | En la sonda de conexion (`shared/llm/config.py::validate_connection`, SPEC-106 FR-005), el campo `variable` de `LLMConnectionError` es siempre la de la credencial del rol, tambien cuando la clase es `infraestructura` (429, timeout), donde la credencial no es la causa y nombrarla orienta mal el diagnostico. Aceptado para SPEC-106 en la revision de la sonda (2a) | SPEC-106 revision de la sonda (2a, 2026-11-27) | Abierta para timeout y 5xx. Cerrada para el 429 por SPEC-115 FR-011 (subfase 2a, `9e11929`): con `rate_limited`, el mensaje sale de la causa y la espera y no nombra la credencial. Mejora posterior, sin impacto en la clasificacion |
| D-035 | Corte (SPEC-115 FR-013) y cooldown (FR-007) son por rol y no por deployment: si dos roles comparten deployment y cuota (SPEC-106 lo permite, p. ej. tarea y juez sobre el mismo modelo), el 429 de uno no difiere ni corta las llamadas del otro, y cada rol paga su propio tope | SPEC-115 cierre (D5, D23 y F6 del plan) | Abierta. Limitacion aceptada por la letra de FR-007 ("por rol") |
| D-036 | `run.json` registra cuanto se espero por limite de tasa (`failures.rate_limit_waits`) pero no con que presupuesto (`failures.rate_limit_retries`, `rate_limit_max_wait`; tampoco `infra_retries`): dos corridas con distinto presupuesto pueden diferir en casos NE sin que se vea en la comparabilidad | SPEC-115 cierre (R9 de la revision de conformidad) | Abierta. Espiritu de SPEC-111 (parametros efectivos), fuera de alcance de SPEC-115 |
| D-037 | Tamano por encima de las guias de estilo, sin defecto funcional: `shared/llm/call.py::call_with_infra_retry` (~75 lineas) y `_handle_rate_limit` (~57), `tests/test_rate_limit_wait.py` (1292 lineas), `dspy_gepa_poc/reflexio_declarativa.py` (977) y `gepa_standalone/universal_optimizer.py` (803). Extraer del punto de llamada exige Opus y la regresion de SPEC-105 | SPEC-115 cierre (R3 de la revision integral, R7 y C12 del plan) | Abierta |
| D-038 | La salida 75 de los runners bajo Git Bash y winpty (SPEC-115 FR-010) no tiene test: la cubren los tests de runners con python simulado en Linux, y la verificacion de la fase 6 corrio en Linux | SPEC-115 cierre (fase 6 del plan) | Abierta. Verificar en el equipo Windows con una corrida corta de un runner |
| D-039 | Observaciones preventivas del fix RAG `judge_max_tokens` (E4.2, 2026-12-02): (a) los topes fijos `SimpleRAGAdapter.task_max_tokens=400` y `SimpleSQLAdapter.task_max_tokens=200` no presentan cortes en los datasets actuales (`rag_qa.csv`, `text_to_sql.csv`), pero quedan expuestos si se corren datasets de respuestas largas o queries multi-CTE con `thinking=off` (donde SPEC-103 FR-006 no eleva a `16000`); (b) la verificacion empirica en API real de `claude-sonnet-5-5` con `LLM_THINKING_JUDGE=off` (`between_tools`) y `judge_max_tokens=600` queda opcional si se re-corre el brazo `E4.2` | Fix RAG `judge_max_tokens` / E4.2 (`docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`) | **Abierta solo por (a) (baja / preventiva).** **(b) cerrada 2026-12-03:** piloto `E4.2` post-fix (`N=1`, run `99d3bd28`, `$0.4600`) verificado en API real con `thinking_param={"type": "between_tools"}` y `max_tokens=600` (`70/70` llamadas del juez con `0` cortes `presupuesto`, `0` fallas, `4/4` val y `2/2` test evaluados) |
| D-040 | El 429 de Gemini informa la espera en el cuerpo (`RetryInfo.retryDelay`) y no en un header; LiteLLM 1.108.5 no lo interpreta, asi que SPEC-115 usa el backoff sin header y puede esperar de mas o de menos. Leerlo exigiria interpretar el cuerpo del error en el punto de llamada | SPEC-125 (Contexto, 2026-12-04) | Abierta. Excluida de SPEC-125; revisar si los 429 de Gemini cortan corridas |
| D-041 | Un 400 de seguridad de Gemini (`INVALID_ARGUMENT`, "blocked due to safety reasons") sale de LiteLLM 1.108.5 como `BadRequestError` y SPEC-104 lo clasifica `configuracion`, que aborta la corrida; la causa real es de entrada. Payload armado con el formato de error de Google, no capturado de la API real | SPEC-125 fase 1 (verificacion sin red, 2026-12-05) | Abierta. Confirmar con un payload real si aparece en SC-003 |
| D-042 | Un 200 de Gemini con `promptFeedback.blockReason` y sin `usageMetadata` hace fallar el parser de LiteLLM 1.108.5 (`KeyError`) y sale como `APIConnectionError`: SPEC-104 lo clasifica `infraestructura`, reintenta 3 veces y registra la causa equivocada. Con `usageMetadata` el mismo bloqueo sale bien (`filtro_salida`) | SPEC-125 fase 1 (verificacion sin red, 2026-12-05) | Abierta. No se parchea LiteLLM (Alcance de SPEC-125) |

## Deuda resuelta

| ID | Descripcion | Resuelta | Cierre |
|---|---|---|---|
| D-043 | Control de `max_tokens` en `reflection` y doble gasto ante truncamiento en `gepa==0.1.4`: (a) `models.max_tokens` acoplaba `task` y `reflection` sin control independiente; (b) sospecha de doble llamada HTTP de `_propose_texts_batch_safe` ante `finish_reason=length` (`presupuesto.reflection`) en `G3d` Paso 1 B | 2026-12-07 (SPEC-130) | (a) Implementado `LLM_MAX_TOKENS_<ROL>` en `shared/llm/config.py::LLMConfig.from_env` (entero `>= 1`, `LLMConfigError` si invalido, registra `env_sources["max_tokens"]` solo cuando esta definida y gana sobre `overrides["max_tokens"]`) + respeto de precedencia en `dspy_gepa_poc/reflexio_declarativa.py::setup_models`, `gepa_standalone/universal_optimizer.py` (`build_llm_configs`, `initialize_adapter` rama `extractor`) y `gepa_standalone/adapters/simple_extractor_adapter.py`; `LLM_MAX_TOKENS_JUDGE` agregado a `_JUDGE_ROLE_VARS`. (b) Verificado contra `gepa==0.1.4`, `shared/llm/reflection.py` y los `run.json` de `G3b.1`/`G3c.1` (`calls == attempts`) que `SPEC-105 FR-011` (`ReflectionGuard`) ya impedia la segunda llamada HTTP ante `EmptyResponseError` (`presupuesto`); se explicito el mensaje relanzado (`SPEC-130 FR-006`) y se extendio `test_retry_of_failed_iteration_does_not_call_again` con `finish_reason="length"` y conteo en `usage`. Docs y `SPEC-130` (`active`) actualizados; CI local verde |
| D-028 | La comparabilidad de SPEC-100 (FR-008 modelos, FR-009 versiones de librerias) y el triaje de SPEC-101 no distinguen `LLM_EFFORT_<ROL>` ni `LLM_THINKING_<ROL>` (SPEC-103 FR-012): una referencia puede mezclar corridas Claude con distinto effort o razonamiento sin `[WARN]`. Los valores efectivos ya estan en el `run.json` de cada corrida; falta que `seed_protocol.py` / `seed_triage.py` los lean (o una columna en el CSV, que toca SPEC-100 FR-007). Mitigacion vigente: advertencia en `docs/PROTOCOLO_N_SEEDS.md` (Limitaciones conocidas) | 2026-11-29 (SPEC-111) | `seed_protocol` y `seed_triage` igualan effort y thinking por rol `anthropic/` leidos del `run.json` (SPEC-111 FR-002 a FR-008); limitacion quitada de `docs/PROTOCOLO_N_SEEDS.md`; enmiendas en SPEC-100 FR-008, SPEC-101 FR-002 y SPEC-103 FR-012 |
| D-029 | Configuracion de la inferencia y de effort/thinking: (a) hueco real: `dspy_gepa_poc/run_inference.py` arma la configuracion con `LLMConfig.from_env("task")`, del `.env` vigente y no de lo que registro la corrida en `run.json` (SPEC-103 FR-012): si el `.env` cambio entre la optimizacion y la inferencia (modelo, effort, razonamiento, `max_tokens`; con SPEC-106 tambien conexion por rol), la inferencia corre con otra configuracion sin aviso. Opciones: reconstruir desde `run.json` o, como minimo, comparar y emitir `[WARN]` ante diferencias. (b) decision de diseno pendiente: si `models:` del YAML puede sobreescribir `LLM_EFFORT_<ROL>` / `LLM_THINKING_<ROL>` (hoy solo `.env`, Decisiones de SPEC-103); seria una iteracion de SPEC-103, no de SPEC-106 (su Alcance excluye parametros de un proveedor concreto) | 2026-11-29 (SPEC-111) | (a) `run_inference.py`, `per_field_accuracy.py` y `diagnose_fast_gate_rule.py` aplican `models:`, validan y comparan contra `run.json` con `[WARN]` y `--strict` (SPEC-111 FR-009 a FR-012); (b) decision tomada: effort/thinking solo en `.env` (SPEC-111 Decisiones; SPEC-103 Decisiones enmendada) |
| D-030 | `shared/utils/seed_triage.py::print_targets` muestra una terna por framework tomada del primer diagnostico; en `gepa` conviven casos RAG y no RAG, asi que la linea "Juez (RAG)" depende del orden de los casos y puede decir "(no aplica)" aunque haya casos RAG. Solo afecta la impresion: la terna de cada diagnostico (`Diagnosis.target`) es correcta | 2026-11-29 (SPEC-111) | `print_targets` imprime una linea por objetivo distinto de cada engine (SPEC-111 FR-008) |
| D-034 | Hallazgos de auditoria de artefactos (`docs/LECCIONES_APRENDIDAS.md` seccion 12, 2026-11-28): (a) `tests/test_shared_analysis.py` llama a `leaderboard.run(...)` sin aislar la salida y sobrescribe `shared/analysis/output/leaderboard.{md,csv}` en cada corrida de `pytest`/`ci_local.sh`; (b) `dspy_gepa_poc` deja carpetas vacias en `results/runs/` si falla antes de escribir `run.json`; (c) `MetadataManager.ensure_experiment()` no refresca `dataset_path` al re-ejecutar un experimento (`.meta.json` de `gepa_standalone` conservan rutas Linux antiguas) | 2026-11-28 | Cerrados (a), (b) y (c): (a) `shared/analysis/leaderboard.py::run` acepta `output_dir` opcional y `tests/test_shared_analysis.py` aisla todas sus corridas en `tmp_path` (con test de regresion); (b) `BasePaths.run_dir` (`DSPyPaths`/`GEPAPaths`) incorpora `create: bool = True`, `ReflexioDeclarativa.__init__` usa `create=False`, crea `results_dir` de forma perezosa al persistir (`save_results`, `_save_candidates`, `_save_predictions`, `MetadataManager.create_run` tras serializar `run.json`) y elimina `results_dir` si quedara vacio ante una excepcion en `run()`; (c) `MetadataManager.ensure_experiment()` refresca `dataset_path` en cada re-ejecucion preservando `created_at` y `total_runs`. Tests en `test_shared_analysis.py`, `test_shared_paths.py`, `test_shared_metadata.py` y `test_dspy_orchestrator_failures.py`; CI local completo verde |
| D-018 | Actualizar DSPy 3.2.1 -> 3.5.0 y GEPA 0.0.27 -> 0.1.4 (dspy 3.2.1 fija `gepa[dspy]==0.0.27`; dspy 3.4.x fija `gepa[dspy]==0.1.4`; dspy 3.5.0 exige `gepa>=0.1.4,<0.2`). Va separado de LiteLLM y de SPEC-103 porque cambia el optimizador y la evaluacion: mezclarlo impide atribuir cambios de score. Riesgo de API: `gepa_standalone` usa `EvaluationBatch` y el contrato de adapter de GEPA; `dspy_gepa_poc` depende de la firma de `dspy.GEPA` (`optimizer.py`), `detailed_results`, `EvaluationResult.results` (fix de D-016) y de internos de dspy en la capa de SPEC-104. Requiere regresion de resultados, no solo tests: N seeds en casos de referencia contra historico con el veredicto de SPEC-100. Prerequisito cumplido: LiteLLM fijado en version exacta | Analisis de dependencias para SPEC-103 (2026-11-22) | Cerrada 2026-11-25: todos los pasos hechos, (c2) RUIDO. **Replanteada 2026-11-25** tras leer el codigo de los wheels de dspy 3.2.1, 3.4.1 y 3.5.0: dspy 3.5.0 reescribe la capa de LM (elimina `forward()`, `_process_lm_response`, `_check_truncation` y `messages=`; el LM habla `lm15.Request`/`Response` aun con `engine="litellm"`; reintentos e historial pasan a `clients/execution.py` con otro formato de `history`; las excepciones de LiteLLM llegan como `dspy.utils.exceptions.LM*Error`; el fallback a `JSONAdapter` solo se dispara con `AdapterParseError`). Forzar el motor LiteLLM no alcanza: SPEC-104 del lado DSPy (`CheckedLM`, `call_failures.py`, `record_dspy_history`) habria que reimplementarlo. GEPA 0.1.4 conserva la API publica que usa `gepa_standalone`. dspy 3.4.1 trae `gepa==0.1.4` y conserva la API vieja del LM como capa legacy deprecada. Decision del usuario: desacoplar en vez de parchear (SPEC-105) y separar el cambio de optimizador del de transporte. **Re-replanteada 2026-11-25 (cont.)** al instalar 3.4.1: la premisa "3.4.1 conserva la API vieja" es falsa para lo que usaba `CheckedLM` (`_process_lm_response` ya no se llama; `LM.forward` corre dentro de `error_boundary` y las excepciones de LiteLLM llegan como `LM*Error`; `_json_adapter_call_common` no existe): 192 tests rojos que no son ajustes minimos. A cambio, en 3.4.1 `ChatAdapter` cae a `JSONAdapter` solo con `AdapterParseError` y `JSONAdapter` no traga excepciones. Decision del usuario: hacer primero el punto de llamada (SPEC-105) sobre 3.2.1 y despues subir. **Orden:** (a) versiones de librerias en la comparabilidad de SPEC-100 -- **hecho 2026-11-25** (SPEC-100 iter 3, FR-009, `--cross-versions`; las 1279 filas historicas quedan con versiones desconocidas); (b1) punto de llamada propio sobre 3.2.1 -- **hecho 2026-11-25**: `CheckedLM` pasa a `dspy.BaseLM` con `forward` sobre `shared.llm.call.checked_response` (interfaz de LM propio de 3.2.1, plugin legacy en 3.4.x, sin `error_boundary` ni reintentos de DSPy); uso de tokens y `finish_reason` del baseline salen del punto de llamada (adios `record_dspy_history` y `_HistoryRecorder`); `cache: true` se rechaza (vuelve con el engine de 3.5). CI verde en 3.2.1; probado contra 3.4.1: transporte verde; (b2) dspy 3.4.1 + gepa 0.1.4 (`gepa==` exacto) en `.venv` + CI -- **hecho 2026-11-25** (SPEC-105 iter 3): fuera `_SafeJSONAdapter`/`_SafeChatAdapter` y el corte con `ContextWindowExceededError` de `CheckedLM`; tests de comportamiento de dspy re-anclados; hallazgos al subir: dspy 3.4.1 cambia el prompt de reflexion por defecto de `dspy.GEPA` (`InstructionProposer` JSON, experimental) y GEPA 0.1.4 reintenta la reflexion fallida. Decision del usuario: reflexion propia (`ReflectionProposer`, FR-010) comun a los dos subproyectos, con la plantilla historica byte a byte (golden de GEPA 0.0.27), conectada por `instruction_proposer` / `custom_candidate_proposer`; el reintento de GEPA no llama ni cuenta de nuevo (FR-011). Asi (c1) mide solo el motor de GEPA 0.0.27 -> 0.1.4 y el resto de dspy 3.4.1; (c1) regresion del optimizador -- **hecho 2026-11-25** (OK del usuario, Azure `gpt-5.4-mini` / `gpt-5.4`): A/B el mismo dia, referencia nueva b1 (`06dc7e6`, dspy 3.2.1 + gepa 0.0.27, worktree con su `.venv`) vs b2 (`b3da61c`, dspy 3.4.1 + gepa 0.1.4), N=5 por brazo en `CV Extraction v3` de los dos subproyectos; veredicto SPEC-100 con `--cross-versions`: **RUIDO en ambos** (DSPy Rob 95,17 [93,3..97,5] vs 96,33 [95,0..98,3], delta -1,17; standalone Rob 97,83 [95,0..99,2] vs 97,83 [95,8..98,3], delta 0,00), gap val-test <= 1,1 pts, baseline igual (54,9 vs 55,7; 67,7 vs 67,5), 0 fallas tecnicas, costo y tokens algo menores con 3.4.1 (DSPy 0,83 vs 0,89 USD; standalone 0,79 vs 0,85 USD por lote). Total 3,36 USD. La referencia historica (sin versiones, antes de D-024) no se uso; (b3) engine propio `complete(Request) -> Response` (FR-002 de SPEC-105) + dspy 3.5.0 -- **hecho 2026-11-25** (SPEC-105 iter 4): `CheckedEngine` con traduccion `Request` -> Chat Completions propia y estricta, dueno de conexion y parametros; `dspy.LM(engine=..., num_retries=0, cache=False)`; fuera `CheckedLM`. Hallazgos al instalar 3.5.0: (1) la premisa "las excepciones de un engine propio se propagan sin convertir" era falsa: dspy corre el engine en `error_boundary(unexpected=True)` y lo que no es `dspy.LMError` sale como `LMUnexpectedError`; el engine relanza `LLMCallFailure`/`RunAborted` como subclase de su clase y de `dspy.LMError` (pasan por identidad); (2) dspy 3.5.0 cambia el adapter por defecto de `ChatAdapter` a `XMLAdapter` (otro prompt de tarea, sin aviso): los entry points fijan `ChatAdapter` con `configure_dspy` (FR-012), golden de los mensajes de tarea contra dspy 3.4.1 (SC-008); (3) la cache sigue rechazada (FR-009 revisado: un acierto no pasa por el punto de llamada). NEEDS CLARIFICATION de 3.5 resuelto. SC-001 cumplido; (c2) regresion del transporte (SC-002 de SPEC-105) -- **hecho 2026-11-25** (OK del usuario, Azure `gpt-5.4-mini` / `gpt-5.4`, solo `dspy_gepa_poc`: entre b2 y b3 `gepa_standalone` no cambio y no importa dspy): referencia = el lote b2 de (c1) (dspy 3.4.1, mismo dia y modelos) vs b3 (dspy 3.5.0 + engine propio), N=5, `CV Extraction v3`; veredicto SPEC-100 con `--cross-versions`: **RUIDO** (Rob 94,83 [93,3..97,5] vs 95,17 [93,3..97,5], delta -0,33; Opt 96,53 vs 96,27; gap val-test +1,7 pts; baseline 53,1 vs 54,9), 0 fallas tecnicas, costo 0,84 vs 0,83 USD por lote. Los dos primeros intentos destaparon dos huecos de b3 que el golden SC-008 no cubria (ver SPEC-105 iter 5): `ChainOfThought` de dspy 3.5.0 tipa `reasoning` como `dspy.Reasoning` y con gpt-5.x pide razonamiento nativo (el engine lo rechazo antes de llamar; arreglo: `chain_of_thought` con `str`), y el `response_format` canonico de lm15 llegaba a Azure sin `json_schema` (400 abortado como `configuracion`; arreglo: `chat_response_format`). Costo de los intentos abortados: < 0,05 USD. Sigue SPEC-106 (roles) |
| D-011 | Modo `pipeline` sin tests ni caso activo: `create_pipeline_module` (`dynamic_factory.py`) y `create_pipeline_metric_with_feedback` (`metrics.py`) no tienen tests dedicados y ningun config vigente usa `module.type: pipeline` (el unico, `intake_pipeline.yaml`, se elimino al segmentar; ver `docs/FAST_GATE_SEGMENTACION.md`). Agregar tests unitarios y decidir si se formaliza como spec retrospectiva (rango reservado `SPEC-001..099`) | 2026-11-25 | Tests dedicados en `tests/test_dspy_pipeline.py` (18): `create_pipeline_module` (minimo de etapas, gate inexistente, un predictor nombrado por etapa con su tipo, gate abierto con inputs filtrados por etapa, gate cerrado sin llamar a las etapas posteriores y con valores fijos), `create_pipeline_metric_with_feedback` (peso por etapa, caso que no avanza solo puntua triage, modos invalidos) y `_validate_pipeline` (9 errores estructurales). Sumados a los de D-024 (contrato `Prediction` y GEPA real). Spec retrospectiva: no se formaliza mientras no haya caso activo; si vuelve a usarse `module.type: pipeline`, abrir una en el rango `SPEC-001..099` |
| D-025 | Restos de codigo detectados al cerrar D-008: (a) `config_schema.py` de DSPy acepta los tipos `sentiment`/`extractor`/`qa` que `reflexio_declarativa.py` rechaza en runtime (el error llega tarde, despues de validar); (b) `adapter.max_text_length`/`max_positive_examples`/`extractor_max_positive_examples` de DSPy se leen en `config.py` pero `dspy.GEPA` 3.2.1 no los acepta y se descartan; (c) `UniversalOptimizer._has_positive_reflection` (`gepa_standalone`) no tiene llamadores y lee `max_positive_examples` en vez de `extractor_max_positive_examples` para extractor. Decidir: quitar del schema/codigo o hacerlos efectivos (revisar (b) con D-018) | 2026-11-25 | Decision del usuario: quitar. (a) `TYPE_SCHEMAS` de DSPy sin `sentiment`/`extractor`/`qa`: fallan al validar, antes de gastar tokens; (b) `GEPAConfig` sin los tres campos `adapter.*`, `optimizer.py` deja de pasarlos, el validador de DSPy rechaza la seccion `adapter` y se quito de los 31 configs que la tenian (sin cambio de comportamiento: nunca llegaban a `dspy.GEPA`); (c) `_has_positive_reflection` eliminado. Tests en `tests/test_dspy_config_schema.py` (incluye validar todos los configs de `dspy_gepa_poc/configs/`) |
| D-020 | Respuesta sin texto en inferencia directa de `dspy_gepa_poc` (`run_inference.py` y scripts que llaman al programa sin `Evaluate`): el `EmptyResponseError` de tarea (SPEC-103 FR-009, opcion 2 de B-2c-1) sale sin atrapar y corta el script. Fuera del alcance de SPEC-103 (decision del usuario): una corrida unica de inferencia puede fallar en forma visible. Si se quiere tolerancia, reutilizar el envoltorio de 2c | 2026-11-25 | Cerrada como aceptada (decision del usuario): en una corrida unica de inferencia, fallar a la vista ante una respuesta sin texto es el comportamiento correcto; no se agrega tolerancia |
| D-010 | Datasets espejo entre subproyectos sin convencion registrada: 5 CSV son copias byte-identicas deliberadas (`cv_extraction_v3`, `cv_profile_v3`, `email_urgency`, `fast_gate_v1`, `triage_v1`) pero nada documenta ni protege la sincronizacion (riesgo de divergencia silenciosa); ademas `cv_triage_v3.csv` tiene mismo nombre y esquema distinto en cada engine (intencional pero indistinguible de un drift). Registrar la convencion en el SSOT que corresponda o validar en CI | 2026-11-25 | Convencion registrada como invariante en `docs/ARCHITECTURE.md` (espejo o divergencia intencional declarada) y verificada en CI por `tests/test_dataset_mirrors.py`: los 5 espejos deben ser identicos (normalizando fin de linea), `cv_triage_v3.csv` queda declarado divergente con su motivo (GEPA admite un solo input y la JD va en el prompt) y todo par nuevo con el mismo nombre sin clasificar hace fallar el test |
| D-022 | Acceso a simbolos privados entre modulos (severidad baja): `universal_optimizer.py` lee `adapter._judge_config` (se resuelve con el juez como rol de SPEC-106 FR-004) y `shared/analysis/roi_calculator.py` importa `_SNAPSHOT_SUFFIX` de `shared/llm/config.py` (exponer un helper publico) | 2026-11-25 | `shared/llm/config.py` expone `strip_snapshot_suffix` (lo usan `resolve_anthropic_family` y `roi_calculator.normalize_model`); `SimpleRAGAdapter` expone la propiedad de solo lectura `judge_config` y `universal_optimizer.py` la usa en lugar de `_judge_config`. Compatible con SPEC-106 FR-004 (el juez como rol cambia de donde sale la config, no como se lee). Tests en `test_anthropic_matrix.py` y `test_gepa_adapters.py` |
| D-008 | Inconsistencias de criterio entre docs: regla de baseline (>80% en `LECCIONES_APRENDIDAS.md` seccion 8 vs >90% en `CUANDO_APLICAR_Y_CASOS_DE_USO.md`); donde viven los limites de longitud de texto (env-only segun `YAML_CONFIG_REFERENCE.md` vs YAML segun `UNIVERSAL_OPTIMIZER.md` y `LECCIONES_APRENDIDAS.md` seccion 4); campos soportados en codigo sin documentar (`models.max_tokens` GEPA, `skip_perfect_score` DSPy); `YAML_CONFIG_REFERENCE.md` lista module types `sentiment`/`extractor`/`qa` que `reflexio_declarativa.py` rechaza en runtime (solo `dynamic`/`pipeline`) | 2026-11-25 | Docs alineados al codigo. Limites de longitud: en `gepa_standalone` se fijan en la seccion `adapter` del YAML (nunca se leyeron de `.env`; corregidos `LLM_CONFIG.md`, `GEPA_DOCUMENTACION.md`, `UNIVERSAL_OPTIMIZER.md`) y solo truncan el dataset de reflexion; en DSPy son inertes. `YAML_CONFIG_REFERENCE.md`: tipos de modulo reales (+`rule_derived_alto`, heredados marcados), defaults GEPA no configurables (`skip_perfect_score` incluido), `models.max_tokens`/`cache` y campos de matching de `gepa_standalone`, `display_progress_bar` default `true`. Regla del baseline: no era contradiccion sino un hueco 80-90%; `CUANDO_APLICAR_Y_CASOS_DE_USO.md` lo cubre por tipo de tarea y enlaza con `LECCIONES_APRENDIDAS.md` seccion 8. Restos de codigo -> D-025 |
| D-009 | Redundancia documental: `DSPY_DOCUMENTACION.md` y `GEPA_DOCUMENTACION.md` contienen material del framework upstream (instalacion, testing, citacion) que duplica SSOTs propios y una nota de cache contraria al default del proyecto; tabla de precios duplicada (`ANALISIS_UTILIDADES.md` vs `ROI_ANALYSIS.md` vs `DEFAULT_PRICING` en codigo); links relativos rotos en `gepa_standalone/README.md` y referencia `docs/GEPA_DOCUMENTACION.md` con base ambigua en el listado final de `gepa_standalone/docs/demo.sh`; referencia muerta `run_email_urgency_comparison.sh` en `LECCIONES_APRENDIDAS.md` seccion 7; intro duplicada ES/EN en `README.md` raiz; parrafo obsoleto "cuando crear la primera spec" en `docs/SDD_PROTOCOLO.md` Tramo 2 (SPEC-100/101 ya existen) | 2026-11-25 | Instalacion/dev/testing/citacion upstream reemplazados por enlaces a `DEVELOPMENT.md`/`LLM_CONFIG.md`; nota de cache aclarada (default del proyecto `false`); tabla de precios de `ANALISIS_UTILIDADES.md` reemplazada por puntero a `DEFAULT_PRICING` y `./analyze roi`, `ROI_ANALYSIS.md` marcada como foto fechada; links de `gepa_standalone/README.md` y listado de `demo.sh` con base explicita; referencia muerta eliminada; intro EN del `README.md` eliminada; parrafo obsoleto de `SDD_PROTOCOLO.md` reemplazado |
| D-017 | Linea de investigacion (fast_gate): curar un VAL **representativo del TEST** para que GEPA tenga gradiente real. Hipotesis: un VAL sembrado con casos donde el modelo realmente falla (de la dificultad del TEST) daria gradiente (origen: Cierre de D-015d (2026-06-18)) | 2026-06-19 | **Refutada 2026-06-19** — se ejecuto el ciclo completo: diagnostico por-caso (`diagnose_rule_baseline.py`), 14 casos `VAR-FG-T01..T14` calibrados a las 5 confusiones del TEST con textura rica y fichas NEUTRALES (se corrigio una fuga de juicio en `supuesto_riesgo`). Gate: el gap de color bajo +22,6 -> +14,1 pp (no cerro <5; residuo = confusion Rojo->Negro). GEPA N=3 con DOS modelos (gpt-5* retirado; nuevos gpt-5.4*): gpt-4.1-mini RUIDO[SOBREAJUSTE][TECHO][ESTABILIZA] (Opt-Base -1,4; Rob TEST 80,0), gpt-5.4-mini SIN REF[SOBREAJUSTE][TECHO] (Opt-Base -2,5; Rob TEST 77,8). Causa raiz nueva: el VAL es representativo en COLOR pero GEPA optimiza la metrica COMBINADA (alto_impacto+color), saturada en techo (87-89%) porque alto_impacto se acierta ~90% y diluye el cuello. El modelo mas nuevo (gpt-5.4-mini) NO mejora -> techo del enfoque, no del modelo. Mejor sistema sigue siendo baseline sin GEPA. Dataset (val 60) y script de diagnostico conservados. Sub-linea abierta: probar metrica solo-color (la sub-linea "metrica solo-color" queda como nota, no bloqueante) |
| D-016 | Cuelgue al final de la corrida con reasoning models (gpt-5-mini/gpt-5): `_save_predictions` RE-EJECUTABA el modelo sobre test+val (52 llamadas reasoning extra), lo que ademas era INFIEL (LLM no determinista -> el dump != predicciones que dieron el score) y bloqueaba el registro (corria antes de run.json+CSV) (origen: Cuelgue corrida fast_gate rule_derived + gpt-5 (2026-06-17)) | 2026-06-18 | Resuelta 2026-06-18 — causa raiz: el dump re-ejecutaba. Fix: `_eval_repeated` captura `EvaluationResult.results` (dspy 3.x) y `_save_predictions` vuelca las predicciones REALES del eval (sin re-llamar) -> fiel al score y sin llamadas extra. Defensas adicionales: `timeout` configurable (`LLMConfig`, default 600s/`LLM_TIMEOUT`) y dump movido al final de `run()` best-effort. Tests en `test_shared_llm.py`; CI PASO (503). NOTA: los colores por-ficha de corridas previas venian del dump re-ejecutado (no del eval real); desde ahora son fieles |
| D-013 | Implementar la regla explicita del Marco en fast_gate (Fast Gate de 5 preguntas Si/No; contar sies: 0-1 Verde / 2-3 Amarillo / 4-5 Rojo; Negro = P5=Si + alto impacto), hoy ausente del prompt. Causa raiz del error Rojo->Amarillo (corregida 2026-06-16; el diagnostico inicial "gap de dataset por dominio regulado" queda DESCARTADO): el prompt pide deducir el color en vez de contar, y la P3 ("fuera del catalogo aprobado") tiene el default invertido (sin dato de homologacion el modelo asume P3=No y pierde un si: 4->3 -> Rojo->Amarillo). Rumbo: arquitectura deterministica A (el LLM responde P1..P5 + alto impacto; una funcion pura cuenta y deriva el color). Requiere: default de P3 (intent nuevo=No / sistema ya implementado=Si), definicion de alto impacto (doc del otro proyecto), y anotar P1..P5 como gold en el dataset (hoy 0/76) (origen: Validacion externa + regla canonica del Marco (2026-06-16)) | 2026-06-16 | Resuelta 2026-06-16 (rama feat/fast-gate-deterministico) — `module.type: rule_derived`: el LLM responde P1..P5+alto_impacto y `derive_color` deriva el color. Color TEST 80% (supera el end-to-end 76,7%) y AUDITABLE; Rojo->Amarillo cerrado (P3 96,7%, P5 100%). GEPA no aporta (confirmado en 2 tandas): la 1a parecia techo de metrica (7 salidas, VAL 93-96%); corregida a color+alto_impacto, la 2a tanda (N=3) da prompt_changed=no y color 73-83% (media 80 = base+few-shot) -> la varianza del LLM domina, GEPA no separa del baseline. La palanca real fue afilar descripciones + few-shot k=8. Residuales en D-015 |
| D-012 | Optimizar cada etapa de flujo-intents con GEPA y medir accuracy en el holdout (42 originales); ampliar variaciones a mano si una etapa queda starved (train actual 4-8 casos/etapa) (origen: `SPEC-102-flujo-intents`) | 2026-06-16 | Cerrada 2026-06-16 — GEPA corrido por etapa sobre los datasets alineados (gpt-4.1-mini tarea / gpt-4o profesor). Factibilidad generaliza (TEST 79->87,5-91,7); solidez en techo (TEST 95). Fast_gate sigue overfiteando -> frente abierto en D-013 |
| D-024 | Metricas con feedback de `dspy_gepa_poc/metrics.py` devuelven un dict plano `{"score", "feedback"}`; `dspy.GEPA` 3.2.1 detecta el feedback con `hasattr(o, "feedback")` (`dspy/teleprompt/gepa/gepa.py:537`), un dict no lo tiene, y el Profesor recibe "This trajectory got a score of {...}" con el feedback embebido en el repr. Matiza el hallazgo del caso CV Profile (feedback por campo). Fix: devolver `dspy.Prediction(score=..., feedback=...)` con test contra `dspy.GEPA` real del texto que llega a la reflexion. Se corrige despues del Cierre de SPEC-104 (decision del usuario): cambia la optimizacion y mezclarlo romperia la lectura de SC-006 | 2026-11-24 | Las cinco metricas con feedback de `dspy_gepa_poc/metrics.py` (`create_dynamic_metric_with_feedback`, `create_rule_derived_metric_with_feedback`, `create_pipeline_metric_with_feedback`, `sentiment_with_feedback_metric`, `extraction_with_feedback_metric`) devuelven `dspy.Prediction(score=..., feedback=...)` cuando `pred_name`/`pred_trace` estan presentes y mantienen `float` en la ruta de `Evaluate`. Verificado con `dspy.GEPA` real y LM simulado en `tests/test_dspy_metric_feedback.py` (`e886b7a`) y con `N=5` seeds reales sobre `dynamic_cv_extraction_v3.yaml` vs `N=8` previas (`azure/gpt-5.4-mini` / `azure/gpt-5.4`): `5/5` sin fallas ni warnings de `score mismatch`, veredicto `RUIDO` (`delta -0,54 pp`: Rob `95,50% [90,83..99,17]` vs `96,04% [89,17..99,17]`; `ESTABILIZA` no concluyente por `N=5` vs `N=8`; no extrapolable a `CV Profile` / `fast_gate` sin medicion propia). SC-006 intacto; detalle en `docs/LECCIONES_APRENDIDAS.md` (seccion 1) |
| D-019 | `SimpleClassifierAdapter` y `SimpleSQLAdapter` descartan el ejemplo ante un error tecnico (`except Exception` -> solo `print`, sin agregar a `outputs`/`scores`). Rompe el contrato de GEPA (`gepa/core/adapter.py`: `len(outputs) == len(scores) == len(batch)`) e infla el promedio del minibatch porque el ejemplo fallido no cuenta como 0.0. `simple_extractor_adapter.py` y `simple_rag_adapter.py` ya puntuan 0.0. SPEC-103 (2b-fix) solo corrige la respuesta sin texto (FR-009); el error tecnico queda fuera de su alcance. Cambiar a 0.0 altera los scores de corridas con errores tecnicos: requiere decidir si va como fix o spec y comparar contra historico | 2026-11-24 | Cerrada por SPEC-104: los adapters ya no descartan el caso ante una falla tecnica; cada falla se clasifica, se cuenta una vez por caso y el caso queda no evaluado (NE, fuera de la metrica con `n_evaluados / n_total`) o puntua 0 si es del candidato (FR-002, FR-012, SC-001) |
| D-021 | Corte por `max_tokens` con texto parcial (`finish_reason=length`): ningun camino lo detecta ni lo registra; el texto truncado se puntua como completo y una reflexion truncada podria adoptarse como candidato. SC-004 de SPEC-103 quedo verificado solo para respuestas sin texto | 2026-11-24 | Cerrada por SPEC-104: `finish_reason=length` (con o sin texto) se clasifica `presupuesto`, se atribuye contra el baseline en tarea, descarta la propuesta en reflexion y aborta por umbral (FR-001, FR-004, FR-005, FR-006). Verificado con API real en la fase 6 (Anthropic y Azure con modelo de razonamiento) |
| D-002 | Primera spec de capacidad con formato hibrido | 2026-06-03 | `SPEC-100-veredicto-senal-ruido` estrena el formato (registrada en `specs/SPECS_REGISTRY.md`); Tramo 2 pasa a activo |
| D-003 | Soporte para flujos multietapa (multi-stage) en DSPy | 2026-06-10 | Ya estaba implementada en `73bdd1d` (2026-05-21): `DynamicModuleFactory.create_pipeline_module` compone N etapas en serie con signatures YAML (`stages`), validadas por `config_schema.py` y documentadas en `docs/YAML_CONFIG_REFERENCE.md`. La deuda se habia migrado el 2026-06-03 desde un checklist desactualizado. Resto pendiente (tests, caso activo) -> D-011 |
| D-004 | Logica condicional en modulos (etapa segun resultado de la anterior) | 2026-06-10 | Ya estaba implementada en `73bdd1d` (2026-05-21): seccion `routing` con gate (`gate_stage`/`gate_field`/`gate_value`); las etapas no abiertas por el gate no llaman al LLM e inyectan `skip_outputs_when_gated` (ahorro de tokens). Mismo origen del desfase que D-003. Resto pendiente -> D-011 |
| D-007 | Verificar si D-003/D-004 estaban cubiertas por el modo `pipeline` y cerrarlas o re-acotarlas | 2026-06-10 | Verificado contra codigo e historia de git: ambas cubiertas literalmente por `create_pipeline_module` (D-003 y D-004 cerradas); lo no cubierto (tests dedicados, ausencia de caso activo) quedo re-acotado en D-011 |

---

## Log de fases

### 2026-12-08 — Extension `E5.4` Anthropic en Etapa 4 Fast Gate (`sonnet-5-5 xhigh` + `rule_zs_predict_v1` = nuevo techo multi-proveedor `95.00% SD=0.00`, `$12.21/1k`)

- **Ejecucion limpia (`8` evaluaciones `baseline` `A1..A3` + `S1` x3 + `S2` + `S3`, `$3.1823 USD`, `LLM_MAX_TOKENS_TASK=32000`, `0` fallbacks DSPy, `0` `429`, `0` `filtro_salida`, `0` carpetas huerfanas):**
  - **`claude-sonnet-5-5 (xhigh)` + `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`S1`, `N=3`):** **`95.00% [95.00..95.00]` (`SD 0.00`)**, `Color 93.33% (28/30 en 3/3)`, `AI(P5=Si) 100.00% (39/39)`, `0/3` `Negro->Rojo`, `in/out = 2,389 / 743`, **`Prod $12.21/1k`** (`89s`) — supera en `+5.00 pp` y `-53.6%` de costo al mismo `sonnet-5-5 xhigh` sobre `rule_v1` (`S2`: `90.00%`, `1 N->R`, `$26.34/1k`) y desplaza a `gemini-4-neon low` (`$15.82/1k`, `133s`) como nuevo campeon multi-proveedor en el techo `95.00% SD=0.00`.
  - **Umbral de thinking y contraste por proveedor:** `sonnet-5-5 (high)` apenas activa thinking adaptativo (`326-574` out/c -> `88.33%`/`86.67%`, `2-3 N->R`) y satura `Val` en `97.50%` (`S3`, `AI P5=Si 28/28 = 100%`), cerrando `GEPA T=sonnet-5-5 high + R=gemini-4-neon high` como **NO-GO**. Por su parte, `haiku-5-5 (high)` cae a `85.00%` en `zs_predict_v1` (`A3`, `2 R->N`), confirmando que solo el modelo liviano necesita `rule_v1` (`93.33%`, `$1.21/1k`), mientras que los modelos de frontera razonadores (Gemini Gen 4 y Sonnet 5.5 `xhigh`) maximizan calidad y costo en `rule_zs_predict_v1`.
  - **Docs actualizados (doc-only):** `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md` y `historial/sdd.md`.

```
[SDD-Check]
- Entregable: registro de Extension E5.4 (8 evaluaciones baseline Anthropic en Fast Gate, incl. sonnet-5-5 xhigh N=3 en rule_zs_predict_v1)
- Invariantes: stack congelado, LLM_MAX_TOKENS_TASK=32000, sonda preventiva 4 min activa, .env y codigo intactos, 0 fallbacks / 0 429 / 0 filtro_salida / 0 carpetas huerfanas (doc-only: sin cambios de codigo)
- Specs / SSOTs: SPEC-102, SPEC-103, docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md, docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md
- Deuda arrastrada: sin cambios (permanecen abiertas las listadas en la tabla superior, incl. D-015c)
```

### 2026-12-08 — Cierre Fase 3 Flujo de Intents 100% Gemini (ablacion YAML + `N=3`, `$5.41 USD`, promocion `flujo_intents_fast_gate_rule_zs_predict_v1.yaml`)

- **Ejecucion limpia (`16` corridas `C1..C8` + seeds `N=3`, `$5.4052 USD`, `0` fallbacks DSPy, `0` `429`, `0` truncamientos, `0` `filtro_salida`, `0` carpetas huerfanas; acumulado programa completo `$30.9216 USD` 2027 / `$30.0848 USD` dic-2026):**
  - **`flujo_intents_fast_gate_rule_fixfs_v1.yaml` descartada (`C1`, `C2`):** empeora calidad y sube costo tanto en `3.5-flash-lite med` (`83.33%`, `$4.69/1k` vs `88.00%`, `$3.86/1k`) como en `4-hydrogen med` (`90.00%`, `$16.96/1k` vs `91.67%`, `$14.92/1k`). Confirma interferencia de demos few-shot sobre las reglas explicitas de `rule_derived`.
  - **Descomposicion factorial `zero-shot` + `predict` (`C3..C5`):** quitar los 8 few-shots (`C3`: `-61%` tokens de entrada, `-27.3%` costo) y cambiar `predictor_type: "cot" -> "predict"` (`C4`: quita campo `reasoning` redundante con thinking adaptativo nativo + `razonamiento`, ahorro adicional `-12.7%` costo y `2.2x` menos latencia `281s -> 126s`) preserva `95.00%` y elimina la interferencia en `TC-N-06`.
  - **Estabilidad `N=3` en los 4 niveles sobre `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (sin GEPA):**
    - **`gemini-4-neon (low)` (`N=3`):** **`95.00% [95.00..95.00]` (`SD 0.00`)**, `Color 93.33%`, `AI(P5=Si) 100.00% (39/39)`, `0` `N->R`, **`Prod $15.82/1k`** (`-34.8%` vs `4-neon low rule_v1`, **`-54.7%`** vs `4-neon med rule_v1`, estabiliza `SD 1.57 -> 0.00` y domina a `4-neon med`/`xhigh` y `4-carbon high`).
    - **`gemini-4-hydrogen (medium)` (`N=3`):** **`94.44% [93.33..95.00]` (`SD 0.79`)**, `Color 92.22%`, `AI(P5=Si) 100.00% (39/39)`, `0` `N->R`, **`Prod $11.89/1k`** (`MEJORA` disjunta `+2.77 pp` y `-20.3%` $ vs `rule_v1`).
    - **`gemini-4-hydrogen (low)` (`N=3`):** **`93.89% [93.33..95.00]` (`SD 0.79`)**, `Color 91.11%`, `AI(P5=Si) 100.00% (39/39)`, `0` `N->R`, **`Prod $7.52/1k`** (`+2.22 pp`, `-22.9%` $, supera la media de `haiku-5-5 high` `93.33%` con `0` fuga `Negro`).
    - **`gemini-3.5-flash-lite (medium)` (`N=3`):** **`92.22% [91.67..93.33]` (`SD 0.78`)**, `Color 88.89%`, `AI(P5=Si) 92.31% (36/39)`, `1.0` `N->R`, **`Prod $3.15/1k`** (`MEJORA` disjunta `+4.22 pp` y `-18.3%` $ frente a `G1.1b` con GEPA `88.00%`, `$3.86/1k`).
  - **Artefactos y docs actualizados:** creada `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (conservando `flujo_intents_fast_gate_rule_v1.yaml` sin cambios), actualizados `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` y `00-INDEX.md`. Validado con `./shared/utils/ci_local.sh`.

```
[SDD-Check]
- Entregable: cierre de Fase 3 Flujo de Intents 100% Gemini (16 corridas, ablacion YAML + N=3) y promocion de `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml`
- Invariantes: stack congelado, `LLM_MAX_TOKENS_TASK=65536` (SPEC-130), sonda preventiva 4 min activa, `flujo_intents_fast_gate_rule_v1.yaml` y `.env` sin modificar, `0` fallbacks / `0` 429 / `0` carpetas huerfanas, `./shared/utils/ci_local.sh` verde
- Specs / SSOTs: `SPEC-102`, `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `00-INDEX.md`
- Deuda arrastrada: sin cambios (permanecen abiertas las listadas en la tabla superior, incl. `D-015c`)
```

### 2026-12-08 — Cierre Fase 2 Flujo de Intents 100% Gemini (`10` corridas + auditoria, `$6.29 USD`, blueprint 4 etapas)

- **Ejecucion limpia (`10` corridas `S1_intake`, `S2_solidez`, `P2.1`, `P2.2`, `P2.3` x2, `P2.4` x2, `P2.5` x2, `$6.2938 USD`, `0` `429`, `0` truncamientos, `0` `filtro_salida`, `0` carpetas huerfanas; total programa `$25.5164 USD` / `$24.6796 USD` dic-2026):**
  - **Auditoria de fichas limite (`$0`):** `TC-R-01` confirmado como artefacto `D-015c` (`Color=Rojo` correcto; gold `ai=No` aproximado en `P5=No`); `TC-A-04` (conflicto regla `P5` vs "resolucion automatizada >= 55%") y `TC-EXT-03` (ambiguedad `P1`/`P2`) fallan `12/12` en Gen 4; `TC-N-06` es el diferencial real de razonamiento (override de denegacion de acceso en Paso 1).
  - **Certificacion Etapas 1 y 2 (`$0.0424 USD`, `3.5-flash-lite low` sin GEPA):** `intake` `Val 100%` / `Test 96.67% (29/30)` (`$0.531/1k`), `triage_solidez` `Val 95%` / `Test 95.00% (19/20, 10/10 rechazos)` (`$0.462/1k`). Con `A0.3` (`factibilidad` `100%`), las 3 primeras etapas quedan certificadas 100% Gemini por `~$1.44/1k` combinadas.
  - **Curva `4-neon` y estabilidad `N=3` en Etapa 4 (`test=30`, `temperature=1.0`, `SPEC-125`):**
    - **`gemini-4-neon (low)` (`N=3`):** **`95.56%` `[93.33..96.67]`**, `SD 1.57`, `Color 92.22%`, `AI(P5=Si) 97.44%` (`38/39`), **`Prod $24.25/1k`** (`7.2x` mas barato que `xhigh`, rango disjunto arriba de `4-hyd med` por `+3.89 pp`).
    - **`gemini-4-neon (medium)` (`N=3`):** **`95.00%` `[95.00..95.00]`**, **`SD 0.00`**, `Color 93.33%` (`28/30` en `3/3`), **`AI(P5=Si) 100.00%` (`39/39`, `0` `Negro<->Rojo`)**, **`Prod $34.94/1k`** (domina estrictamente a `4-neon xhigh` `$175.22/1k` y `4-carbon high` `$251.23/1k`; se omitio `4-neon high` ahorrando `~$3.50`).
    - **`gemini-4-hydrogen (medium)` (`N=3`):** **`91.67%` `[91.67..91.67]`**, **`SD 0.00`**, `Color 90.00%`, `AI(P5=Si) 92.31%`, **`Prod $14.92/1k`** (tier equilibrado).
- **Documentacion SSOT:** creado `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`; actualizados `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` y `00-INDEX.md`.
- **[SDD-Check]:**
  - **Specs / docs tocados:** `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `00-INDEX.md`, `historial/sdd.md` (sin cambios de codigo, configs YAML ni `.env`).
  - **Verificacion:** `0` carpetas huerfanas en `dspy_gepa_poc/results/runs/`, `0` `429`, `0` truncamientos `presupuesto.task`, estabilidad `N=3` verificada bajo `temperature=1.0`, gasto Fase 2 `$6.2938 USD` (total programa `$25.5164 USD`).
  - **Deuda arrastrada:** confirma impacto concreto de `D-015c` (`TC-R-01`) y documenta ambiguedad en `TC-A-04` y `TC-EXT-03` para eventual curacion del gold de `SPEC-102`.

### 2026-12-08 — Fase 1 Flujo de Intents 100% Gemini (`flujo_intents_fast_gate_rule_v1`, sin profesor, `$19.22 USD`)

- **Ejecucion limpia (`6` brazos `P1.1..P1.6` con `LLM_MAX_TOKENS_TASK=65536`, `LLM_TIMEOUT=900`, sonda preventiva cada 4 min, `$19.2226 USD` 2027 / `$18.3858 USD` dic-2026 <= `$20.00 USD`, `0` `429`, `0` `presupuesto.task`, `0` `filtro_salida`, `0` carpetas huerfanas):**
  - `P1.5` (`gemini-4-neon xhigh`, `test=30`, `$5.2567`) y `P1.6` (`gemini-4-carbon high`, `test=30`, `$7.5368`) empatan bit a bit en **`95.00%` Test (`Color 93.33% [28/30]`, `AI P5=Si 100.00% [13/13]`, `0` `Negro<->Rojo`)**, superando la media de `haiku-5-5 high` (`93.33%`) sin profesor. `4-neon xhigh` domina a `4-carbon high` (`-30%` costo `$175.22` vs `$251.23/1k`, `2.5x` mas rapido; `4-carbon` tokeniza `1.57x` mas denso el espanol: `6,780` vs `4,311` in/call).
  - `P1.2`/`P1.3` (`gemini-4-hydrogen low/medium`, `val+test`, `$0.88`/`$1.25`, `0` fallbacks DSPy) fijan el nuevo punto operativo 100% Gemini en **`91.67%` Test** (`Color 90.00%` en `medium` a `$13.94/1k`; `+3.67 pp` sobre `3.5-flash-lite med` `88.00%` y `+3.34 pp` sobre `sonnet-5-5 med` `88.33%`). `P1.4` (`4-hydrogen xhigh`, `$2.63`) empata exactamente a `medium` (`91.67%`) con `10.7x` output (`10,843` out/call, `$87.79/1k`) -> descartado.
  - `P1.1` (`gemini-3.8-flash low`, `Val 96.67%`, `Test 86.67%`, **`28/30` fallbacks DSPy**, `$18.45/1k` 2027 / `$9.23` dic-26) confirma descarte de `3.8-flash` en Etapa 4 junto a `G5.1a`.
  - **Auditoria de errores:** `6/6` modelos fallan identicamente `TC-A-04` y `TC-EXT-03`; `TC-R-01` acierta el color y solo pierde `0.5` por el gold aproximado de `D-015c` (`P5=No`); `TC-N-06` es el diferencial que resuelven `4-neon xhigh` y `4-carbon high`.
  - **Gate Fase 1 -> Fase 2:** `NO-GO` para GEPA sobre `3.8-flash` o `4-hydrogen` en `fast_gate_rule_v1` porque saturan `Val` en baseline (`96.67%-98.33%`); siguientes pasos recomendados: `4-neon medium/high`, estabilidad `N=3` y auditoria de las 3 fichas limite.
- **Documentacion SSOT:** creado `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` e indexado en `00-INDEX.md`.
- **[SDD-Check]:**
  - **Specs / docs tocados:** `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`, `00-INDEX.md`, `historial/sdd.md` (sin cambios de codigo, configs YAML ni `.env`).
  - **Verificacion:** `0` carpetas huerfanas en `dspy_gepa_poc/results/runs/`, `0` `429`, `0` truncamientos `presupuesto.task`, gasto total `$19.2226 USD <= $20.00 USD` (`SPEC-125`, `SPEC-130`).
  - **Deuda arrastrada:** refuerza evidencia sobre `D-015c` (`TC-R-01` gold aproximado `P5=No`) y senala revisar `TC-A-04` / `TC-EXT-03`.

### 2026-12-08 — Cierre definitivo `45/45` del programa `A0..A1` / `B0..B1` (`B1.3b` completado a `N=5`)

- **Ejecucion de cierre (`+2` seeds de `B1.3b`, `$1.3943 USD`, `0` fallas, `0` `429`, `0` truncamientos `presupuesto.reflection`, `0` `filtro_salida`):**
  - Nuevas corridas en `rag_optimization.yaml` (`T=anthropic/claude-haiku-5-5 low`, `R=gemini/gemini-4-carbon med 65536`, `J=anthropic/claude-sonnet-5-5 med`, `LLM_TIMEOUT=900`): `31c3acdc` (`08:03:27`, `Base 75.00%`, `Opt 62.50%`, `Rob 75.00%`, `chg=No`, `$0.5968`) y `a34467ba` (`08:23:00`, `Base 75.00%`, `Opt 78.75%`, `Rob 75.00%`, `chg=Si`, `$0.7975`).
  - Consolidado `B1.3b` (`N=5`): `Base 72.00%`, `Opt 76.50%`, `Rob 70.00% [62.50..75.00]`, `SD 6.12`, `gap +6.50`, `2Y/3N`, `$0.675/run` (`$3.3753`), `Prod $0.215/1k`. Confirma que sobre `haiku-5-5 low` ningun profesor Gemini 4 supera a `E4.3` (`sonnet-5-5 med`: `82.50%`).
  - Totales definitivos del programa: **`45/45` corridas + `A0`** (`15/15` Bloque A `$2.5246 USD`, `30/30` Bloque B `$21.4009 USD`, total **`$23.9256 USD`** + `~$0.03` `A0` = **`~$23.96 USD <= $25.00 USD`**), **`40/40`** corridas con profesores Gemini 4 sin truncamientos (`SPEC-130`), **`0`** carpetas huerfanas.
- **Documentacion SSOT actualizada:**
  - `docs/plans/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md` y `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md` pasados a estado **100% completado (`45/45`)**.
- **[SDD-Check]:**
  - **Specs / docs tocados:** solo documentacion de experimentos, indice y log SDD (`docs/plans/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`, `00-INDEX.md`, `historial/sdd.md`); sin cambios de codigo, configs YAML ni `.env`.
  - **Verificacion:** `15/15` DSPy y `30/30` GEPA alineados entre disco y CSV (`0` carpetas huerfanas), `0` `429`, `0` `presupuesto.reflection`, `0` `filtro_salida`, gasto final `$23.9256 USD <= $25.00 USD`.
  - **Deuda arrastrada:** ninguna nueva; cierre operativo `45/45` completado.

### 2026-12-07 — Cierre de jornada del programa `A0..A1` / `B0..B1` (profesores Gemini 4 en `Triage de Factibilidad` y `RAG Optimization`)

- **Ejecucion limpia (`43/45` corridas + `3` `baseline_only`, `$22.53 USD` / `$25.00 USD` tope, `0` `429`, `0` truncamientos `presupuesto.reflection`, `0` carpetas huerfanas):**
  - **Bloque A (`flujo_intents_triage_factibilidad.yaml`, 100% completado):**
    - `A0`: `gemini-3.5-flash-lite (low)` alcanza `Test 100.00% (24/24)` / `Val 95.83%` sin GEPA; `claude-haiku-5-5 (low)` aborta en baseline por `filtro_salida` (`7/20 = 35%`, mismo patron `E6.1`); `azure/gpt-4.1-mini` (`Val 79.17% / Test 75.00%`) seleccionado para `A1`.
    - `A1` (`15/15`, `$2.52 USD`): progresion estrictamente monotona `4-carbon med` (`Rob 94.16%`, `SD 3.33`, `5Y/0N`, `gap +0.83`, `$0.206/run`) > `4-neon med` (`Rob 92.50%`, `SD 4.86`, `Prod $0.699/1k`, `$0.159/run`) > `sonnet-5-5 med` (`Rob 90.00%`, `SD 9.72`, `$0.141/run`).
  - **Bloque B (`rag_optimization.yaml`, `J=sonnet-5-5 med` fijo, `28/30`, `$20.01 USD`):**
    - `B1.1` (`gpt-4.1-mini`, `N=5` x 2): `4-neon med` (`Rob 70.00%`, `SD 6.12`, `Prod $0.299/1k`) y `4-carbon med` (`Rob 69.00%`, `SD 9.70`) superan a Ref `sonnet med` (`62.86%`) y `E3a.4` `sonnet high` (`67.50%`), subiendo el piso en `+12.50 pp`.
    - `B1.2` (`3.5-flash-lite low`, `N=5` x 2): orden invertido — `G4.1` `4-hydrogen med` (`77.50%`, `SD 5.00`, `$0.389/run`) > `4-neon med` (`72.50%`, `SD 9.35`) > `4-carbon med` (`65.00%`, `SD 16.58`, `$0.935/run`).
    - `B1.3` (`haiku-5-5 low`, `0` `filtro_salida`): `B1.3a` `4-neon med` (`N=5`: `Rob 72.50%`, `gap +7.50`, `Prod $0.171/1k`) y `B1.3b` `4-carbon med` (`N=3/5` parcial: `Rob 66.67%`, `1Y/2N`, `gap +13.75`) quedan por debajo de `E4.3` `sonnet-5-5 med` (`82.50%`, `SD 6.89`).
  - **Continuacion manana:** restan unicamente `+2` seeds de `B1.3b` (`~$1.40 USD`, ~15 min) con comandos listos en `docs/plans/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md` (seccion 5).
- **Documentacion SSOT y trazabilidad:**
  - Plan + trazabilidad de los 43 `Run IDs` + runbook de continuacion: `docs/plans/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`.
  - Analisis consolidado y matriz de decision: `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`.
  - Indice actualizado en `00-INDEX.md`.
- **[SDD-Check]:**
  - **Specs / docs tocados:** solo documentacion de experimentos (`docs/plans/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`, `00-INDEX.md`, `historial/sdd.md`); sin cambios de codigo, configs YAML ni `.env`.
  - **Verificacion:** `0` carpetas huerfanas (`15/15` DSPy, `28/28` GEPA en disco y CSV), `0` `429`, `0` truncamientos `presupuesto.reflection` (`SPEC-130` validado en 38 corridas Gemini 4), gasto acumulado `$22.53 USD <= $25.00 USD`.
  - **Deuda arrastrada:** ninguna nueva de codigo; pendiente operativo de cierre `45/45` (`+2` seeds de `B1.3b` registrados en seccion 5 del plan).

### 2026-12-07 — Cierre del programa experimental `F0`..`F3` (profesores gama alta x estudiantes simples multi-marca en Fast Gate `rule_v1`)

- **Ejecucion completa (`47/47` corridas, `$37.66 USD` en `DEFAULT_PRICING` 2027, dentro del techo `$26–$46 USD`, `0` `429`, `0` `presupuesto`, `0` `NE` test):**
  - `F0` (`F0.0` probe Azure: `gpt-4.1-mini`, `gpt-4.1-nano`, `gpt-4.1`, `gpt-4o`, `gpt-5.4`, `gpt-5.4-mini` activos; `gpt-5.5` ausente; `F0.1a/b` pilotos `SPEC-130` con `LLM_MAX_TOKENS_REFLECTION=65536`: `0` truncamientos).
  - `F1` (`9` corridas `N=3` sobre `azure/gpt-4.1-mini` en `budget=90`): `#1 gemini-4-carbon med` (`81.67%`, `$0.880/run`), `#2 azure/gpt-5.4` (`79.44%`, `$0.632/run`), `#3 gemini-4-neon med` (`77.78%`, descartado en `F2`).
  - `F2` (`24` corridas nuevas, cierre `N=5` en los 3 estudiantes simples con top-2 multi-marca): mejor combinacion `gemini-3.5-flash-lite (low)` + `azure/gpt-5.4` (`89.00%`, `SD 3.09`, `gap +3.83`, `$0.701/run`); `haiku-5-5 low` + `4-carbon` (`85.33%`) / `gpt-5.4` (`84.67%`); `4.1-mini` + `4-carbon` (`82.33%`) / `gpt-5.4` (`78.67%`, `gap +12.17`).
  - `F3` (`14` corridas en nueva config `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_b180_v1.yaml`, `max_metric_calls: 180`, `Rc=2.00–2.33`): destrabo mas mutaciones y 2da generacion, pero no mejoro `Rob` en ningun brazo (`+37%` a `+87%` costo, mayor `gap` en `3/4` brazos).
- **Hallazgos clave consolidados en `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`:**
  - `SPEC-130` validado en vivo (`26/26` corridas Gen 4 sin truncar, picos `>31k` tok/call).
  - En `fast_gate_rule_v1` (prompt inicial curado + 8 few-shots), la palanca dominante sigue siendo `modelo + effort` del estudiante (`claude-haiku-5-5 high/adaptive` `E1.1c`: `93.33%`, `$1.208/1k` mantiene la corona absoluta); mutaciones extensas de profesores gama alta sobreajustan al `valset`.
  - Hallazgo inedito de seguridad cross-brand: `gemini-4-carbon` indujo `filtro_salida.task` en `7/10` corridas sobre `haiku-5-5` (`38` rechazos totales, `0` `NE` en test) al expandir las instrucciones (`10.8k–12.7k` chars) con lenguaje sensible, frente a `0/28` con `sonnet-5-5` y `0/8` con `gpt-5.4`.

```
[SDD-Check]
- Spec/doc leido: docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md, specs/SPEC-130-max-tokens-por-rol.md, specs/SPEC-102-flujo-intents.md, docs/PROTOCOLO_N_SEEDS.md, 00-INDEX.md
- Incluye/Excluye verificado: si (incluye F0..F3 completos en flujo_intents_fast_gate_rule_v1, config dedicada b180 validada por CI, matriz 3 estudiantes x profesores gama alta sin opus/sonnet nuevo, analisis consolidado y trazabilidad de 47 Run IDs; excluye etapas intake/triage/gepa_standalone)
- Validaciones aplicadas: ./shared/utils/ci_local.sh en verde tras agregar flujo_intents_fast_gate_rule_b180_v1.yaml (3737 passed, cobertura 98.63%); 47/47 corridas exit code 0; sin emoticones
- SSOT afectado: docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md, docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md, 00-INDEX.md, historial/sdd.md
- Derivados a revisar: dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_b180_v1.yaml (conservado como referencia metodologica de F3; budget=90 sigue siendo el default recomendado)
- Deuda arrastrada: ninguna nueva (observacion operativa: reflexiones 2da gen de 4-carbon pueden rozar LLM_TIMEOUT=600s, recuperadas por call_with_infra_retry; MAY elevarse a 900s en usos futuros)
- Riesgos/reservas: el desvio de Base en 3.5-flash-lite low respecto de G1.1a (93.5% vs 91.8%) refleja variabilidad de temperatura fija 1.0 y/o snapshot del proveedor; todas las comparativas dentro del mismo lote mantienen una sola variable
```

### 2026-12-07 — SPEC-130 (`LLM_MAX_TOKENS_<ROL>`) y cierre de `D-043`

- **Causa raiz verificada en `D-043 (b)`:** la auditoria de `gepa==0.1.4` (`ReflectiveMutationProposer._propose_texts_batch_safe`), `shared/llm/reflection.py` y los `run.json` con `presupuesto.reflection=1` (`2026-12-05_165905_2d712811`, `2026-12-05_170901_aca18635`, `2026-12-05_174659_d1bb5355`, todos con `usage.reflection.calls == failures.attempts.reflection`) confirmo que `SPEC-105 FR-011` (`ReflectionGuard`) ya cortaba la segunda llamada HTTP ante `EmptyResponseError` (`finish_reason="length"`). Lo que indujo a pensar en doble gasto en `G3d` Paso 1 B fue el mensaje generico impreso por GEPA en el fallback per-task. Se explicito el mensaje relanzado en `ReflectionGuard.run` (`FR-006`) y se parametrizo `test_retry_of_failed_iteration_does_not_call_again` con `finish_reason="length"` verificando `usage["reflection"]["calls"]`.
- **Desacople de `max_tokens` por rol (`D-043 (a)`, `SPEC-130` iter 2):**
  - `shared/llm/config.py`: `LLMConfig.from_env` lee y valida `LLM_MAX_TOKENS_<ROL>` (entero `>= 1`, `LLMConfigError` si invalido, vacia = no definida), registra `env_sources["max_tokens"]` solo cuando esta presente y evita que `overrides["max_tokens"]` la pise (`FR-001`..`FR-003`). `LLM_MAX_TOKENS_JUDGE` agregado a `_JUDGE_ROLE_VARS` para emitir `[WARN]` si se define sin `LLM_MODEL_JUDGE` (`FR-005`).
  - Precedencia `env > YAML > default` aplicada en `dspy_gepa_poc/reflexio_declarativa.py::setup_models`, `dspy_gepa_poc/scripts/diagnose_rule_baseline.py::_run_pilot`, `gepa_standalone/universal_optimizer.py` (`build_llm_configs` y paso al `SimpleExtractorAdapter`) y `gepa_standalone/adapters/simple_extractor_adapter.py` (`FR-004`). Sin nuevos campos YAML; `baseline_only`, `run_inference`, `per_field_accuracy` y `diagnose_fast_gate_rule` heredan automaticamente de `from_env` / `setup_models`.
  - **Precision de alcance en `gepa_standalone` (opcion b):** para el juez RAG, `SimpleRAGAdapter` fija el tope por llamada desde `adapter.judge_max_tokens` / `RAG_JUDGE_MAX_TOKENS` (default `600`) y no lee `LLM_MAX_TOKENS_JUDGE`; para `task`, solo `SimpleExtractorAdapter` consume `LLM_MAX_TOKENS_TASK` (`classifier=50`, `sql=200`, `rag=400` mantienen su tope fijo). Documentado en `docs/LLM_CONFIG.md` y `SPEC-130` iter 2, y verificado en `test_judge_role.py` sobre la llamada efectiva al proveedor.
- **SSOTs y tests:** registrada `specs/SPEC-130-max-tokens-por-rol.md` (`active`, iter 2) en `specs/SPECS_REGISTRY.md`; actualizados `docs/LLM_CONFIG.md`, `dspy_gepa_poc/.env.example`, `gepa_standalone/.env.example` y notas correctivas de `G3d` en `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md` y `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`; tests en `test_shared_llm.py`, `test_reflection_guard.py`, `test_universal_optimizer_configs.py`, `test_inference_run_check.py` y `test_judge_role.py`.

```
[SDD-Check]
- Spec/doc leido: docs/SDD_PROTOCOLO.md, docs/ARCHITECTURE.md, docs/LLM_CONFIG.md, docs/YAML_CONFIG_REFERENCE.md, specs/SPECS_REGISTRY.md, specs/SPEC-103-proveedor-anthropic.md, specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-106-roles-intercambiables.md, specs/SPEC-111-parametros-efectivos-registrados.md, historial/sdd.md (D-043)
- Incluye/Excluye verificado: si (incluye LLM_MAX_TOKENS_<ROL> en from_env, precedencia env > YAML > default en ambos orquestadores, SimpleExtractorAdapter y diagnose_rule_baseline, aviso LLM_MAX_TOKENS_JUDGE en _JUDGE_ROLE_VARS, mensaje explicito en ReflectionGuard.run, aclaracion explicita de adapters fijos y juez RAG en docs/spec y tests; excluye campos YAML nuevos y cambios en los topes por llamada de classifier/sql/rag)
- Validaciones aplicadas: ./shared/utils/ci_local.sh completo en verde (check_env_deps, ruff check, ruff format, bandit, pip-audit, 3735 tests, cobertura 98.63%); sin emoticones
- SSOT afectado: specs/SPEC-130-max-tokens-por-rol.md (active, iter 2), specs/SPECS_REGISTRY.md, docs/LLM_CONFIG.md, historial/sdd.md (cierre D-043), docs/plans/PLAN_EXPERIMENTOS_GEMINI.md, docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md
- Derivados a revisar: dspy_gepa_poc/.env.example y gepa_standalone/.env.example actualizados; run_inference, baseline_only, diagnose_rule_baseline y juez RAG cubiertos por tests
- Deuda arrastrada: ninguna nueva (D-043 cerrada; D-040/D-041/D-042 siguen abiertas como preventivas)
- Riesgos/reservas: `gepa_standalone/adapters/simple_rag_adapter.py`, `simple_classifier_adapter.py` y `simple_sql_adapter.py` mantienen sus topes fijos por llamada (`400`/`600` juez, `50`, `200`) documentados en `docs/LLM_CONFIG.md` y `SPEC-130`
```

### 2026-12-06 — Cierre del programa experimental Gemini (`G1`..`G6` + `G3d` + `G4.4`/`G4.5`) y deuda `D-043`

- **Ejecucion de `G3d` (escalera determinista `B -> A -> C` sobre `fast_gate_v1` GEPA, `T=azure/gpt-4.1-mini`):**
  - **Paso 1 (Alternativa B, YAML temporal `models.max_tokens: 32000`):** ambos
    modelos (`4-carbon med` y `4-neon high`) aceptaron `32000` junto con
    `azure/gpt-4.1-mini` sin errores de `task`, pero volvieron a truncar por
    `finish_reason=length` aun en `32k` (`4-carbon med` `2/2` en iter 1;
    `4-neon high` `2/2` en iter 2), evidenciando ademas que
    `_propose_texts_batch_safe` de `gepa==0.1.4` reintenta en modo per-task y
    duplica el gasto de cada iteracion truncada (`~$1.28` / `~$0.96`). Ambos
    pilotos dispararon el gate `B -> A` y se cancelaron limpiamente (`0` filas
    CSV, `0` directorios huerfanos; `~$3.50` est. descartados).
  - **Paso 2 (Fallback Alternativa A, `LLM_EFFORT_REFLECTION=low`, YAML oficial
    intacto, `N=3` x 2, `$2.4616` logueados):** `0` fallas, `0` `429`, `0` `NE`
    en ambos brazos (`4-carbon low`: `Rob 80.55%`, `SD 3.93`, `gap +5.30`,
    `R_out=2,153`, `$0.423/run`; `4-neon low`: `Rob 81.95%`, `SD 3.93`,
    `gap +1.89`, `R_out=3,545`, `$0.397/run`). Ninguno supera a
    `4-hydrogen med` (`85.00%`, `$0.331`) ni a `claude-sonnet-5-5 high`
    (`88.33%`, `$0.330`).
  - **Paso 3 (Alternativa C):** no activada (`effort=low` corrio limpio y `B`
    fallo por thinking `>32k`, no por acoplamiento sobre `task`). Se registra
    la deuda estructural como **`D-043`**.
- **Extension `G4.4` y `G4.5` (cierre del factorial `2x2` de jueces Gemini en
  RAG `{4-hydrogen, 3.5-flash-lite} x {low, medium}`, `10` corridas + `2`
  auditorias cruzadas `J=sonnet-5-5 med`, `$2.6174`):**
  - `G4.4` (`J=4-hydrogen med`, `N=5`, `$1.689` + `$0.094` audit): saturo `val`
    en `100%` tras `1.0` sola reflexion (`5Y/0N`, `$0.338/run`); bajo auditoria
    ciega `J=sonnet-5-5 med` cayo a **`57.50% [25.0..75.0]` (`SD 18.71`)**,
    `-20.00 pp` debajo de `G4.1` (`77.50%`, `$0.389/run`).
  - `G4.5` (`J=3.5-flash-lite med`, `N=5`, `$0.708` + `$0.126` audit): elevo
    `Base` a `81.25%` (`3Y/2N`, `R_calls=1.6`, `$0.142/run`); bajo
    `J=sonnet-5-5 med` cayo a **`42.50% [25.0..50.0]` (`SD 10.00`)**, `-35.00
    pp` debajo de `G4.1` y peor que `G4.3` (`low`, `50.00%`) a `2.9x` costo.
  - Cierra empiricamente la reserva sobre `effort=medium`: la saturacion
    prematura en RAG es sistemica de los jueces Gemini en la rubrica actual y
    MUST mantenerse juez Anthropic (`haiku-5-5` + `sonnet-5-5`).
- **Cierre documental del programa Gemini (`116` corridas CSV + `4` pilotos
  `baseline_only` + `4` auditorias cruzadas `G4`; `0` `429`; `$40.73 USD`
  logueados / `$44.87` incl. abortos en `DEFAULT_PRICING` 2027; `$37.53` /
  `$41.67` factura dic-2026):**
  - Creado SSOT ejecutivo `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`
    con matriz maestra tri-proveedor (Gemini vs Anthropic vs OpenAI), matriz de
    decision prescriptiva (Gemini puro vs multi-proveedor) y analisis por
    palanca (`effort`/tokenizacion, contraste generacional `3.5-lite`/`3.6`/
    `3.8-flash`, profesores Gen 4, refutacion `2x2` de jueces Gemini en RAG y
    seguridad `G6`).
  - Actualizado `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md` (resultados `G3d` y
    `G4.4`/`G4.5`, correccion redaccion "reprobacion" -> "re-evaluacion", typo
    `G2.1` Base `57.60` en tabla `G5`, retiro de referencia temporal de handoff
    y estado 100% cerrado).
  - Indexado `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` en `00-INDEX.md`.

[SDD-Check]
- Spec/doc leido: `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`, `00-INDEX.md`, `historial/sdd.md`, `docs/SDD_PROTOCOLO.md`, `docs/DEVELOPMENT.md`
- Incluye/Excluye verificado: si (ejecucion de `G3d` bajo escalera `B -> A -> C` y extension `G4.4`/`G4.5` sin tocar codigo ni YAMLs del repo; sintesis ejecutiva sin duplicar diseno ni `Run IDs` del plan; registro de `D-043` e indexado en `00-INDEX.md`)
- Validaciones aplicadas: auditoria directa de las `116` corridas CSV + `run.json` y JSONs de pilotos/auditorias contra todas las cifras del analisis y del plan, verificacion de referencias internas y ausencia de emoticones (sin cambios de codigo Python, `ci_local.sh` no aplica)
- SSOT afectado: `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` (nuevo), `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md`, `00-INDEX.md`, `historial/sdd.md`
- Derivados a revisar: `specs/SPEC-120-costo-real-por-resolucion.md` (ya cuenta con base empirica completa de 3 proveedores sobre el mismo stack)
- Deuda arrastrada: `D-043` abierta en tabla superior (`D-040`, `D-041`, `D-042` siguen abiertas como preventivas tras `0` incidentes en `124` ejecuciones)
- Riesgos/reservas: ningun brazo pendiente en el programa Gemini; un juez Gemini viable en RAG requeriria endurecer la rubrica de `SimpleRAGAdapter` (cambio de adaptador, no de `effort`)

### 2026-12-06 — Auditoria de precios oficiales, fix `gpt-4.1-mini` (`$0.40/$1.60`) y recalculo historico

- **Auditoria contra paginas oficiales (30 modelos de `DEFAULT_PRICING`):**
  verificados OpenAI, Azure OpenAI Global Standard, Anthropic y Google Gemini API
  (tarifa estandar sin batch ni cache). `27` coinciden exactamente; `2` mantienen
  diferencia temporal deliberada ya documentada en `SPEC-125` (`gemini-3.6-flash`
  y `gemini-3.8-flash` usan la tarifa `2027-01-01` `$1.50/$7.50` frente a la
  promocional `$0.75/$3.75` vigente hasta `2026-12-31`); **`1` error real**:
  `gpt-4.1-mini` estaba cargado con `$0.15/$0.60` (copia de `gpt-4o-mini`) en
  lugar de su tarifa oficial **`$0.40/$1.60`** (`2.67x`).
- **Fix de codigo y tests (`b493649`):** corregido `gpt-4.1-mini` en
  `shared/analysis/roi_calculator.py` (`DEFAULT_PRICING`), eliminada la tabla
  parcial duplicada del docstring de cabecera, corregido el mensaje de fallback
  de `gpt-4o-mini` (ya no afirma que es "el mas barato": `gpt-4.1-nano` y
  `gemini-2.5-flash-lite` cuestan `$0.10/$0.40`), y actualizado el pie de
  `shared/analysis/budget_breakdown.py` a multi-proveedor. Tests ajustados:
  `tests/test_sc006_no_failure_regression.py` (`TASK_PRICE = (0.40, 1.60)`) y
  nuevo `test_get_model_pricing_gpt_4_1_mini` en `tests/test_shared_analysis.py`.
- **Recalculo de artefactos locales (`*/results/`, gitignored, backups
  `*.csv.bak.20261206`):** solo afecta al rol `task` (las `33` filas de dic-2025
  en GEPA con `gpt-4.1-mini` como profesor no tienen costo cargado; se saltearon
  las `84` corridas antiguas feb-may sin `usage`/`cost_usd`). Con `0` discrepancias
  previas entre `usage.cost_usd` y el recalculo desde tokens:
  - **`425` `run.json` con `cost_usd`:** `$59.80 -> $92.05` (**`+$32.25 USD`**;
    `2026-06`: `$23.20 -> $40.38`, `2026-11`: `$22.64 -> $36.04` incl. `3`
    abortados fuera de CSV, `2026-12`: `$13.96 -> $15.63`).
  - **`422` filas CSV con `Costo Real USD`** (`157` DSPy + `265` GEPA):
    `$59.51 -> $91.34` (**`+$31.83 USD`**; `0` diferencias en otras columnas;
    segunda pasada idempotente con delta `$0.00`).
  - **Conciliacion con factura:** Azure siempre facturo `$0.40/$1.60`; la
    subestimacion era exclusivamente del registro local. No existian topes de
    presupuesto en USD que abortaran corridas, por lo que no se relajo ningun gate.
- **Impacto en docs y comparativas multi-proveedor:**
  - `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md` y
    `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`: gasto total de campana `E1..E6.1`
    sube `+$0.84` por los brazos hibridos `E3a`/`E4.1`/`E4.2` (`$26.07 -> $26.91`).
    El factor `2.67x` aplica solo al bucket `task`/produccion; en optimizacion
    el multiplicador real es acotado por el peso de profesor/juez (`1.04x` RAG,
    `1.16x` SQL, `1.23x-1.28x` `fast_gate` GEPA, `1.62x-1.77x` CV GEPA,
    `1.99x-2.67x` DSPy). `claude-haiku-5-5` resulta mas barato que `gpt-4.1-mini`
    en produccion en `8/8` casos (`-23%` a `-51%`) y en optimizacion en `7/8`
    (excepcion `text_to_sql`: `$0.105` vs `$0.094`), mientras `gpt-4.1-mini`
    conserva mayor score en `cv_triage_v3` DSPy (`100%` vs `98.33%`, pagando
    `+69%` en prod) y `text_to_sql` (`83.34%` vs `76.67%` con `n=2`, muestra
    insuficiente segun `docs/PROTOCOLO_N_SEEDS.md`).
  - `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md`: campana `G1..G6` sube `+$0.83` por
    los `18` runs hibridos de `G3` (`$34.82 -> $35.65` logueados, `$35.46 -> $36.29`
    incl. `G3c.2`, `$32.26 -> $33.09` factura dic-2026). Comparativa
    `gemini-3.5-flash-lite` vs `gpt-4.1-mini` caso por caso: Gemini gana en
    calidad y costo en `cv_extraction_v3` GEPA y `rag_optimization` (`G4.1`), es
    mas barato pero inferior en calidad en `text_to_sql` (`66.67%` vs `83.34%`),
    gana en calidad (`97.50%` vs `87.50%`) pero cuesta mas en `cv_triage_v3` GEPA
    (`$0.700` vs `$0.523/1k`) y queda casi empatado en produccion en CV DSPy.
  - `docs/LLM_CONFIG.md` (ejemplos multi-proveedor en tabla de roles) y notas
    fechadas sin reescritura en `docs/LECCIONES_APRENDIDAS.md` y
    `gepa_standalone/docs/ROI_ANALYSIS.md` (ahorro por llamada de `gpt-4.1-mini`
    vs `gpt-4o` pasa de ~`94%` a ~`84%`, `6.25x` en vez de `16.7x`).

[SDD-Check]
- Spec/doc leido: docs/ANALISIS_UTILIDADES.md, docs/DEVELOPMENT.md, docs/SDD_PROTOCOLO.md, docs/LLM_CONFIG.md, docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md, docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md, docs/plans/PLAN_EXPERIMENTOS_GEMINI.md, docs/LECCIONES_APRENDIDAS.md, gepa_standalone/docs/ROI_ANALYSIS.md
- Incluye/Excluye verificado: si (fix `gpt-4.1-mini` en commit separado `b493649`; recalculo local `results/` con backups `.bak.20261206`; sincronizacion de analisis, planes, guias y notas historicas en commit de docs; tarifas `2027` de `gemini-3.6/3.8-flash` intactas segun decision SPEC-125)
- Validaciones aplicadas: `./shared/utils/ci_local.sh` completo (0 errores, 3715 passed, cobertura 98.62%), verificacion de 0 diffs fuera de `Costo Real USD` e idempotencia en CSV/`run.json`, sin emoticones
- SSOT afectado: `DEFAULT_PRICING` (`shared/analysis/roi_calculator.py`), `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`, `docs/LLM_CONFIG.md`, `historial/sdd.md`
- Derivados a revisar: `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` (pendiente de redactar tras `G3d`, ya partira de `PLAN_EXPERIMENTOS_GEMINI.md` y `results/` corregidos)
- Deuda arrastrada: ninguna nueva (D-040, D-041, D-042 abiertas sin cambios)
- Riesgos/reservas: los archivos `*/results/experiments/metricas_optimizacion.csv.bak.20261206` quedan localmente como respaldo gitignored; `leaderboard.{csv,md}` locales en `*/results/` son regenerables con `./analyze leaderboard`

### 2026-12-05 (cont.) — SPEC-125 fase 7: revision y cierre (active)

- Diff `ba4e515..HEAD` contrastado con la spec: el perfil Gemini (`gemini.py`), el
  pedido final del engine (`request_params`, D5), las capacidades de FR-019, la
  conexion de FR-009 (`_global_base_ignored` exige `provider == anchor`) y el
  camino del juez RAG (`SimpleRAGAdapter._complete` via `apply_constraints`)
  cumplen FR-001 a FR-013, FR-018 y FR-019. Sin hallazgos de codigo. Limpieza
  menor en `tests/test_provider_profiles.py`: el docstring nombra a `gemini` y
  el test de capacidades pasa a `test_only_gemini_defines_engine_capabilities`
  (el nombre anterior terminaba en "yet").
- Enmiendas, como nota "Enmendado por" en cada FR, con el Coverage mapping al
  dia: SPEC-103 iteracion 6 (FR-002 perfil y `_complete`, FR-007 aviso solo con
  ancla del mismo proveedor, FR-011 `normalize_model_id`), SPEC-106 iteracion 4
  (FR-003: `gemini` como proveedor distinto, regla de no herencia y aviso para
  todo perfil con conexion propia) y SPEC-111 iteracion 3 (FR-002 a FR-006 y
  FR-008: roles cuyo proveedor registra effort/thinking, mensajes sin nombre de
  proveedor, `effective_reasoning` sobre el perfil).
- SPEC-125 iteracion 5, `active`: el Contexto (describia codigo que la fase 2
  elimino) se reemplaza por "Hechos de las librerias en que se apoyan los FR"
  (LiteLLM 1.108.5 y dspy 3.5.0, sin red y con API real). FR-009 ya no remite
  al Contexto. La deuda de FR-010 ya estaba registrada (D-041, D-042) y no cambia.

[SDD-Check]
- Spec/doc leido: specs/SPEC-125 (todos los FR/SC), SPEC-103 FR-002/FR-007/FR-011, SPEC-106 FR-003, SPEC-111 FR-002 a FR-008, docs/plans/PLAN_SPEC-125 (fase 7)
- Incluye/Excluye verificado: Gemini solo por AI Studio (`gemini/`), Vertex y SDK nativo fuera; refactor sin cambio de conducta salvo FR-009 y FR-013
- Validaciones aplicadas: revision del diff contra los FR; ci_local.sh
- SSOT afectado: specs/SPEC-125, SPEC-103, SPEC-106, SPEC-111, specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-125, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-040, D-041, D-042 abiertas, sin cambios

### 2026-12-05 (cont.) — SPEC-125 fases 2 a 6: perfiles, Gemini y corridas reales

Fase 2 (`c59f149`, interactiva): `shared/llm/providers/` con Anthropic, Azure,
OpenAI y un perfil por defecto; FR-018 (mapa de modelos fijo) y el gancho de
FR-019. Decision del usuario: un proveedor no registrado (p. ej. `bedrock/gpt-5`)
ya no recibe la regla de reasoning models de OpenAI. Fases 3 a 5 por `-p` con
Sonnet 5.5 (`1ebb908`, `35ff0d8`, `387f2ea`), control de salida OK en las tres.

Fase 6 (SC-003, API real, Paid Tier, Email Urgency). `gemini-2.5-flash-lite`
responde 404 a la clave del usuario ("no longer available to new users"): la
sonda del arranque lo detiene como `configuracion` sin gastar. Decision del
usuario: la generacion 2.5 queda cubierta solo sin red (spec iteracion 4,
`24ff0e1`) y la corrida A usa `gemini-3.6-flash`.

| Corrida | Subproyecto | Estudiante / profesor | Baseline / optimizado / test | Llamadas tarea | Costo USD | `run.json` |
|---|---|---|---|---|---|---|
| A | GEPA | 3.6-flash / 3.8-flash | 80 / 80 / 100 | 82 | 0.281 | `2026-12-05_134202_eb60c0fa` |
| B | GEPA | 3.5-flash-lite / 4-hydrogen | 60 / 70 / 80 | 82 | 0.091 | `2026-12-05_133648_632fe2f0` |
| C | GEPA | 3.8-flash / claude-sonnet-5-5 | 80 / 70 / 100 | 82 | 0.257 | `2026-12-05_134850_6810b301` |
| A | DSPy | 3.6-flash / 3.8-flash | 80 / 80 / 100 | 76 | 0.220 | `email_urgency_20261205_134852` |
| B | DSPy | 3.5-flash-lite / 4-hydrogen | 70 / 70 / 80 | 75 | 0.063 | `email_urgency_20261205_135059` |
| C | DSPy | 3.8-flash / claude-sonnet-5-5 | 90 / 90 / 100 | 76 | 0.183 | `email_urgency_20261205_135215` |

- SC-003: seis corridas completas, 0 errores 4xx, modelos estables de la lista
  aprobada; gasto total USD 1.09 (mas centavos de sondas y un baseline de
  prueba), contra una estimacion previa de USD 4.06 y un tope de USD 5. El uso
  real de salida con razonamiento `medium` fue de ~200 a ~400 tokens por llamada
  de tarea (la estimacion suponia 1000).
- SC-004: 0 fallas en todas las corridas (0 NE, 0 cortadas, 0 sin texto), 0
  esperas por limite de tasa. D-041 y D-042 no aparecieron: siguen abiertas.
- SC-005: `run.json` registra por rol `provider`, effort `medium`,
  `thinking=adaptive`, `thinking_param` igual al `thinkingConfig` enviado,
  `temperature` omitida y tope 16000; costo desde el uso medido, sin aviso de
  modelo sin precio.
- Los puntajes no son una comparacion de modelos (k=1, 10 casos de val, GEPA no
  cambio el prompt en la mayoria): medir con N seeds si se quiere comparar.

[SDD-Check]
- Spec/doc leido: specs/SPEC-125 (SC-003 a SC-005), docs/plans/PLAN_SPEC-125 (Lista de modelos, fase 6)
- Incluye/Excluye verificado: solo modelos estables de la lista aprobada; Vertex fuera
- Validaciones aplicadas: logs y `run.json` de las seis corridas; ci_local.sh
- SSOT afectado: historial/sdd.md, specs/SPEC-125 (Coverage mapping), docs/plans/PLAN_SPEC-125 (estado)
- Derivados a revisar: ninguno
- Deuda arrastrada: D-040, D-041, D-042 sin cambios

### 2026-12-05 (cont.) — SPEC-125 fase 1: verificacion sin red de Gemini

- Reglas contrastadas con la documentacion de Google AI Studio (thinking, pricing,
  models, deprecations, guias de 3.6, 3.8 y 4): la generacion 4 entra en "3+"
  (`thinkingLevel` low/medium/high, sin apagado); `temperature` ignorada desde 3.6
  (400 fuera de rango en neon e hydrogen); `thinkingLevel` en 2.5 es error; el unico
  Pro que rechazaba `medium` fue retirado (cierra el NEEDS CLARIFICATION).
  Decisiones del usuario: `xhigh` como excepcion en neon e hydrogen; `medium` como
  default para todos. La regla de generacion excluye variantes `-live`, `-image`,
  `-tts` y `-audio`.
- LiteLLM 1.108.5 sin red: `thinkingConfig` intacto en los 8 IDs con `drop_params`
  en True y False; `temperature` se envia tal cual (el perfil debe quitarla);
  `max_output_tokens`; clave en `x-goog-api-key`; `api_version` descartado;
  `response_format` traducido a `response_json_schema`.
- Hallazgo transversal: LiteLLM descarga su mapa de modelos al importar. Con el
  mapa incluido, `gemini-4-*` son desconocidos y `JSONAdapter` manda JSON sin
  esquema; con el remoto, con esquema. Para Anthropic, Azure y OpenAI en uso, ambos
  mapas dan lo mismo. Decision del usuario: FR-018 (mapa fijo) y FR-019
  (capacidades desde el perfil), al refactor (fase 2) y al perfil Gemini (fase 3).
- Payloads Gemini en `tests/litellm_failure_payloads.py` (formato de Google,
  armados, no capturados): 237 tests nuevos en todos los caminos de llamada. Deuda
  D-041 (400 de seguridad -> configuracion, aborta) y D-042 (200 bloqueado sin
  `usageMetadata` -> infraestructura con reintentos).
- Fuera de alcance, preexistente: `test_dspy_call_failures.py::...[openai_retry_422_unprocessable]`
  falla solo al correr junto a un subconjunto de archivos (dependencia de orden);
  la suite completa pasa. No se toca.
- Lista de modelos aprobada por el usuario: lite y flash estudiantes, generacion 4
  profesores, un flash MAY ser profesor de un lite. SC-003: A 2.5-flash-lite /
  3.8-flash, B 3.5-flash-lite / 4-hydrogen, C 3.8-flash / claude-sonnet-5-5 en
  ambos subproyectos (USD 2.60 estimado contra 5). Neon y carbon solo con precio.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-125, docs/plans/PLAN_SPEC-125, docs/CONTRIBUTING.md (dobles), shared/llm/dspy_lm.py, shared/llm/call.py, tests/litellm_failure_payloads.py y consumidores, documentacion de Google AI Studio (2026-12-05), LiteLLM 1.108.5 (paquete y mapa incluido)
- Incluye/Excluye verificado: incluye tests de cuerpo HTTP, payloads Gemini, mapa de modelos y camino JSONAdapter, FR-018/FR-019, deuda D-041/D-042, propuesta de modelos; excluye codigo de produccion (fases 2 y 3)
- Validaciones aplicadas: ci_local verde (3526 tests, cobertura 98.54%); sin red en tests (fixture sobre httpx.Client.send); dobles con respuestas reales de httpx; sin emoticones
- SSOT afectado: specs/SPEC-125-proveedor-gemini.md, docs/plans/PLAN_SPEC-125_proveedor_gemini.md, historial/sdd.md, tests/conftest.py, tests/litellm_failure_payloads.py, tests/test_litellm_regression.py
- Derivados a revisar: precios en DEFAULT_PRICING (fase 4) segun la lista aprobada
- Deuda arrastrada: D-040 abierta; nuevas D-041 y D-042
- Riesgos/reservas: payloads Gemini no capturados de la API real; presupuestos de 2.5-flash-lite sin verificar (fase 6); margen de costo de SC-003 ~27%
```

### 2026-12-05 (cont.) — SPEC-125: corridas reales solo con modelos estables

- Decision del usuario: las corridas de SC-003 usan solo modelos Gemini estables (ni
  `preview`, ni `experimental`, ni alias movil), tomados de un listado que aporta el
  usuario. SC-003 y Decisiones de la spec lo fijan; las reglas siguen admitiendo
  `preview` para quien lo configure.
- Plan: la fase 1 produce la lista de modelos (ID, generacion, estado, excepciones,
  precio, rol, costo estimado de SC-003) y para hasta que el usuario la apruebe; la
  fase 4 (precios) no empieza sin ella.
- Listado del usuario registrado en el plan (8 modelos, generaciones 2.5, 3.x y 4).
  Decisiones del usuario: `gemini-2.5-flash-lite` solo como estudiante (SC-003 pide
  profesor solo de 3+); precio de 2027 para `3.6-flash` y `3.8-flash`; Paid Tier.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-125 (SC-003, Decisiones, Riesgos), docs/plans/PLAN_SPEC-125
- Incluye/Excluye verificado: incluye spec, plan e historial; excluye la lista concreta (pendiente del usuario)
- Validaciones aplicadas: la restriccion aplica a corridas, no a las reglas ni a tests sin red; sin emoticones
- SSOT afectado: specs/SPEC-125-proveedor-gemini.md, docs/plans/PLAN_SPEC-125_proveedor_gemini.md, historial/sdd.md
- Derivados a revisar: precios de la fase 4 sobre la lista aprobada
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: un modelo del listado puede no tener precio publicado o pasar a deprecado; se resuelve en la fase 1
```

### 2026-12-05 — SPEC-125 iteracion 3: consistencia con el codigo (draft)

- Revision externa de la iteracion 2 contra el codigo y las suites vigentes. Hallazgos
  verificados archivo por archivo; se incorporan todos, dos con variante:
  - Suites vigentes: `ANTHROPIC_FAMILIES`, `strip_snapshot_suffix` e
    `is_reasoning_model` no estaban cubiertos por D2. FR-001 aclara que "sin exponer
    tablas" es la interfaz del perfil; `config.py` reexporta los cuatro nombres y el
    perfil expone `is_reasoning(model)`.
  - SC-007/D3: la clave `thinking` es tambien del esquema comun (`effective_params`,
    `run.json`); el test busca solo claves exclusivas de pedido (`output_config`,
    `thinkingConfig`, `reasoning_effort`) y no falla con lecturas legitimas.
  - D2: tres perfiles en `default.py` (`AZURE`, `OPENAI`, `DEFAULT` para proveedores
    no registrados, host None); subclases congeladas; FR-001 precisa que la no
    herencia es de base y version, no de la clave.
  - Variante: los mensajes que nombran al proveedor viven en su perfil (sin campo
    `display_name`); las secciones operativas del plan se exigen antes de la fase 3
    (primera en `-p`), no ahora.
  - Fase 1 incorpora la verificacion sin red de `CheckedEngine` y `JSONAdapter` con
    `gemini/` (IDs sinteticos fuera del model map de LiteLLM).
  - Enmiendas completas: SPEC-103 FR-007, SPEC-111 FR-006 y FR-008. FR-012: `thinking`
    None fuera de las reglas. FR-017: ambos `.env.example`. NEEDS CLARIFICATION en la
    excepcion de Pro de 3+. Lenguaje normativo en FR-006 y FR-009. Plan: Sonnet en
    fases 3 a 5; Contexto de la spec a reescribir al Cierre.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-125, docs/plans/PLAN_SPEC-125 y PLAN_SPEC-115 (estructura), SPEC-103 FR-007, SPEC-111 FR-002 a FR-008, docs/CONTRIBUTING.md (dobles de prueba), shared/llm/config.py, shared/llm/failures.py, shared/logging/metadata.py, shared/utils/seed_protocol.py, tests/test_shared_llm.py, tests/test_anthropic_matrix.py, tests/test_role_connection.py, tests/test_single_call_point.py, ambos .env.example
- Incluye/Excluye verificado: incluye spec iter 3, plan, registro e historial; excluye codigo y edicion de SPEC-103/106/111 (Cierre)
- Validaciones aplicadas: cada hallazgo contrastado con el archivo y linea citados; SC-006 sin cambio de rutas de importacion; sin emoticones
- SSOT afectado: specs/SPEC-125-proveedor-gemini.md, specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-125_proveedor_gemini.md, historial/sdd.md
- Derivados a revisar: secciones operativas del plan antes de la fase 3
- Deuda arrastrada: D-040 abierta; sin deuda nueva
- Riesgos/reservas: conducta de `CheckedEngine` con IDs Gemini fuera del model map de LiteLLM (fase 1)
```

### 2026-12-04 (cont.) — SPEC-125 iteracion 2: revision por ejes (draft)

- Revision externa de la iteracion 1 por ejes (arquitectura, encapsulamiento,
  agnosticismo, simplicidad, contradicciones, redundancias). Hallazgos verificados contra
  el codigo y las specs; se incorporan todos:
  - Criticos: FR-011 y un escenario reintroducian el "score 0.0" de SPEC-103 FR-009, que
    SPEC-104 reemplazo (ahora remite a la taxonomia de SPEC-104: `filtro_salida` NE,
    `presupuesto` atribuido); effort por defecto contradecia `thinking=off` (en Gemini
    2.5 ambos van al mismo `thinkingBudget`); `normalize_model` resuelve snapshots de
    Anthropic sin prefijo, que `provider_of` da como `openai` (ahora funcion del
    registro).
  - Brechas de alcance: `shared/display/formatting.py` (importa el privado
    `_is_anthropic`), `get_dspy_lm`, `validate` (Azure) y `check_deployments.py`
    (excepcion declarada en SC-007); contratos de libreria, fallback a `JSONAdapter` y
    payloads de error de Gemini; precios en `DEFAULT_PRICING` (SSOT por D-009), no en
    `docs/ANALISIS_UTILIDADES.md`; docs de N seeds y metadata; `SimpleRAGAdapter._complete`.
  - Spec desacoplada del plan (sin referencias a decisiones ni fases); el plan ya no
    repite valores; la fase de comparabilidad se fusiono con el refactor.
- Cambio de diseno (decision del usuario, 2026-12-04): Gemini se define por generacion
  (2.5 y 3+) con una tabla de excepciones, no por modelo. El pensamiento se envia como
  `thinkingConfig` directo con `includeThoughts: false`, verificado sin red (llega
  intacto con `drop_params` en True y False). Se cierra el NEEDS CLARIFICATION de la
  lista de modelos: la eleccion de modelos pasa a la verificacion real (SC-003).
- Discrepancia previa encontrada: `LLMConfig.from_env` marca el aviso de `LLM_API_BASE`
  ignorado en todo rol `anthropic/` sin base propia, aunque el global sea de un ancla de
  otro proveedor; contradice el Escenario 1 de SPEC-106 y no tiene test. SPEC-125 FR-009
  la corrige para todo perfil con conexion propia (cambio de conducta fuera de FR-002).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-104 (cabecera y tabla de tratamiento), SPEC-105 FR-001, SPEC-106 FR-003 y Escenario 1, SPEC-111 FR-002 a FR-005, docs/ANALISIS_UTILIDADES.md (precios), shared/display/formatting.py, shared/llm/config.py, shared/llm/dspy_lm.py, tests/test_shared_analysis.py, LiteLLM 1.108.5 (prueba sin red de thinkingConfig)
- Incluye/Excluye verificado: incluye spec iter 2, plan revisado, registro e historial; excluye codigo y edicion de SPEC-103/106/111 (Cierre)
- Validaciones aplicadas: cada hallazgo contrastado con el archivo y linea citados; FR-002 vs FR-009/FR-013 reconciliados explicitamente; sin emoticones
- SSOT afectado: specs/SPEC-125-proveedor-gemini.md, specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-125_proveedor_gemini.md, historial/sdd.md
- Derivados a revisar: docs de la fase 5 y enmiendas de la fase 7
- Deuda arrastrada: D-040 abierta; posible deuda nueva por mapeos de error de LiteLLM con Gemini (se decide en la fase 1)
- Riesgos/reservas: reglas y excepciones de Gemini pendientes de confirmar contra la documentacion de Google (fase 1)
```

### 2026-12-04 — SPEC-125 draft y plan (perfiles de proveedor y Gemini)

- Nueva `SPEC-125-proveedor-gemini` (draft, iter 1). Dos partes: (P1) refactor de lo
  especifico de Anthropic en `shared/` a perfiles de proveedor
  (`shared/llm/providers/`), sin cambio de conducta; (P2) `gemini/` (AI Studio) en los
  tres roles y ambos subproyectos. Vertex excluido.
- Decision del usuario (2026-12-04): perfiles en modulo propio (opcion B) y no dentro de
  `config.py`. Las enmiendas a SPEC-103 FR-002/FR-011, SPEC-106 FR-003 y SPEC-111
  FR-002 a FR-005 se declaran en la cabecera y se aplican al Cierre, cuando la conducta
  exista (mismo criterio que SPEC-111). SPEC-103, SPEC-106 y SPEC-111 siguen `active`.
- Verificado leyendo LiteLLM 1.108.5 instalado: `reasoning_effort` -> `thinkingBudget`
  (2.x, constantes sobreescribibles) o `thinkingLevel` (3+); `includeThoughts` por global
  `gemini_include_thoughts_default=True`; `disable`/`none` en 3+ no apagan;
  `finish_reason` de Gemini mapeados a `length`/`content_filter`; tokens de pensamiento
  sumados a `completion_tokens`; `retryDelay` del 429 no interpretado (D-040).
- Numero: SPEC-125 (siguiente multiplo de 5 libre).
- Abierto: `[NEEDS CLARIFICATION]` de la lista de modelos de la matriz y cuales se
  verifican con API real (fase 1 del plan).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-103 (completa), SPEC-106 FR-003, SPEC-111 FR-005, specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md (plantilla), docs/ARCHITECTURE.md (desacople), docs/plans/PLAN_SPEC-111 (formato), shared/llm/config.py, roi_calculator.py, seed_protocol.py, seed_triage.py, rate_limit.py, usage.py, LiteLLM 1.108.5 (transformacion Gemini, mapa de finish_reason)
- Incluye/Excluye verificado: incluye spec, plan, registro, indice y D-040; excluye codigo y la edicion de SPEC-103/106/111 (Cierre)
- Validaciones aplicadas: hechos de LiteLLM leidos del codigo instalado, no de memoria; sin emoticones
- SSOT afectado: specs/SPEC-125-proveedor-gemini.md, specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-125_proveedor_gemini.md, 00-INDEX.md, historial/sdd.md
- Derivados a revisar: docs de la fase 6 y enmiendas de la fase 8
- Deuda arrastrada: D-040 abierta
- Riesgos/reservas: matriz de modelos propuesta, pendiente de verificacion (fase 1)
```

### 2026-12-03 — Cierre completo del programa experimental Anthropic (`E5.1`, `E4.4` + calibracion cruzada, `E6.1`, piloto `E5.2`, `E5.3` y piloto `E4.2` post-fix / cierre `D-039b`)

Origen: continuacion y cierre completo del programa experimental en
`docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md` y consolidacion en el SSOT
`docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`, sin modificar codigo de
produccion ni los archivos `.env` de subproyectos.

- **`E5.1` (`dspy_gepa_poc`, `flujo_intents_fast_gate_descompuesto_v1`, `haiku-5-5 high/adaptive`, `N=5`, `$3.1346 USD`):** `Rob 82.67% [78.33..86.67]` (`SD 2.91`, `gap +7.64 pp`); `fast_gate_rule_v1` (`E1.1c`, `93.33%`) lo domina por `+10.66 pp` disjuntos y `-39%` costo en produccion.
- **`E4.4` (`gepa_standalone`, `rag_optimization`, `T=haiku-5-5 low`, `R=sonnet-5-5 med`, `J=haiku-5-5 med`, `N=5`, `$0.5231 USD`) + validacion cruzada bajo `J=sonnet-5-5 med` (`$0.1303 USD`):** el juez `haiku-5-5` recorta `-92.9%` el gasto del juez y `-75.2%` el costo total por corrida (`$0.105` vs `$0.422` en `E4.3`); en escala cruda es `+15.5..+20.5 pp` mas benevolo (`Rob 97.50%`), pero evaluados a ciegas bajo `J=sonnet-5-5 med` los `5` prompts alcanzan `82.00% [75.00..92.50]` (`SD 6.60`), empatando a `E4.3` (`82.50% [75.00..92.50]`, `SD 6.89`). Se adopta el patron de 2 etapas (`J=haiku-5-5` en optimizacion + auditoria final de test con `J=sonnet-5-5`).
- **`E6.1` (`dspy_gepa_poc`, `fast_gate_v1`, `haiku-5-5 med/off`, `N=3`, `$0.7413 USD`):** apagar thinking redujo `filtro_salida.task` `-59%` (`3` en `1/3` corridas, `0` `NE`, vs `22+1` en `9/9`), pero no los elimino (salto sobre `TC-AS-01`, `TC-PP-01` y `TC-V-01` tras mutaciones GEPA) y degrado `Rob` `-6.01 pp` (`77.78%`, `gap +10.61 pp`). Contrastado contra `flujo_intents_fast_gate_rule_v1` (`0` rechazos en `28/28` corridas, `93.33%`), se recomienda omitir `E6.2`/`E6.3` salvo requerimiento de firma directa legacy.
- **Piloto `baseline_only` `E5.2` (`dspy_gepa_poc`, `flujo_intents_fast_gate_rule_v1`, `T=sonnet-5-5 medium/adaptive`, `val=60+test=30`, `k=8` few-shot, `$1.6541 USD`):** `VAL 94.17%` (`60/60`, saturado sin gradiente util para GEPA), `TEST 88.33%` (`30/30`, `Color 83.33%`, `AI P5=Si 84.62%`, `2` errores `Negro->Rojo`, `463` out tok/call, `$18.38 / 1k fichas`), por debajo del piso de `haiku-5-5 high/adaptive` (`E1.1c`: `93.33% [91.67..95.00]`, `$1.21 / 1k`). Cierra `E5.2` como **NO-GO para GEPA `N=3`** (ahorro `~$16.50-$19.50 USD`) y demuestra que mayor computo de razonamiento (`effort=high`) en `haiku-5-5` supera a `sonnet-5-5 medium` a `1/15` del costo.
- **`E5.3` (`dspy_gepa_poc`, `dynamic_cv_extraction_v3`, `T=haiku-4-5 off/temp=0.1`, `R=sonnet-5-5 med`, `N=5`, `$1.5730 USD`):** `Base 47.73% -> Opt 98.67% (SD 0.00) -> Rob 99.00% [98.33..99.17]` (`SD 0.34`, `gap -0.33 pp`), empate estadistico (`RUIDO`) con `E2.1` (`haiku-5-5 low/adaptive`, `98.33%`) pero **`5.1x` mas caro optimizar** (`$0.315` vs `$0.062/run`) y **`7.24x` mas caro en produccion** (`$3.057` vs `$0.422 / 1k CVs`). Hallazgo clave para `SPEC-120`: `haiku-5-5` tokeniza el espanol **`1.43x` mas denso** que `haiku-4-5` (`2,175` vs `1,525` in/call), por lo que la brecha real de costo (`7.24x`) difiere ~`38%` del ratio de lista (`10.0x`).
- **Piloto `E4.2` post-fix (`gepa_standalone`, `rag_optimization`, `T=gpt-4.1-mini`, `R=sonnet-5-5 med/adap`, `J=sonnet-5-5 med/off`, `N=1`, run `99d3bd28`, `$0.4600 USD`):** cierra empiricamente **`D-039b`** en API real (`thinking_param={"type": "between_tools"}`, `max_tokens=600`, `70/70` llamadas del juez con **`0` cortes `presupuesto`**, `0` fallas, `Base 31.25% -> Opt 56.25% -> Rob 50.00%`). Ademas confirma que `between_tools` no ahorra dinero (`258` out/call, `$0.282` juez vs `$0.264` en `Ref`), sellando `E4.4` (`J=haiku-5-5`) como unica palanca de ahorro en juez.
- Integridad verificada: `109` corridas de optimizacion (`$24.28 USD`) + `2` evaluaciones diagnosticas (`$0.13` + `$1.65`) = **`$26.07 USD` total**, `0` esperas `429`, `0` carpetas huerfanas, ambos `.env` sin modificar (SHA-256 verificado).

[SDD-Check]
- Spec/doc leido: `AGENTS.md`, `00-INDEX.md`, `docs/DEVELOPMENT.md`, `docs/LLM_CONFIG.md`, `docs/PROTOCOLO_N_SEEDS.md`, `docs/SDD_PROTOCOLO.md`, `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`, `historial/sdd.md`.
- Incluye/Excluye verificado: incluye ejecucion y auditoria de `E6.1`, `E4.4` (+ validacion cruzada `J=sonnet-5-5`), piloto `baseline_only` `E5.2`, `E5.3` y piloto `E4.2` post-fix (`D-039b`), mas actualizacion de los SSOT documentales; excluye cambios de codigo, YAMLs y archivos `.env`.
- Validaciones aplicadas: `dryrun_config` y `seed_triage --list` pre-vuelo; auditoria de `run.json`, CSVs y `0` carpetas huerfanas; SHA-256 de ambos `.env` sin cambios; `git diff --check` limpio; 0 emoticones.
- SSOT afectado: `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`, `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`, `00-INDEX.md`, `historial/sdd.md`.
- Derivados a revisar: ninguno (sin cambios de codigo ni config); insumo directo para `specs/SPEC-120-costo-real-por-resolucion.md`.
- Deuda arrastrada: `D-039b` cerrada (permanece abierta solo `D-039a`, preventiva); ninguna deuda nueva.
- Riesgos/reservas: programa experimental Anthropic 100% cerrado (`109` corridas + `2` auditorias = `$26.07 USD`).

### 2026-12-02 — Fix de origen RAG `judge_max_tokens` (E4.2) y programa experimental Anthropic (`E1`-`E4`)

Origen: durante el brazo `E4.2` de `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`
(`RAG Optimization` con `LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5` y
`LLM_THINKING_JUDGE=off`), el 100% de las llamadas del juez cortaron por
`finish_reason=length` (`clave=presupuesto`, `0/4` casos evaluados). La causa
raiz fue el tope hardcodeado `SimpleRAGAdapter.judge_max_tokens = 200`
(no configurable por YAML ni `Config`), que quedaba enmascarado bajo
`thinking=adaptive` por la elevacion a `16000` de `SPEC-103` FR-006 y se
exponia con `thinking=off` porque las respuestas JSON en espanol del juez
consumen `~210-218` tokens Claude.

- Solucion implementada (sin modificar `SPEC-103` FR-006 ni
  `rag_optimization.yaml`): se eleva el default a
  `DEFAULT_RAG_JUDGE_MAX_TOKENS = 600` en `gepa_standalone/config.py` y
  `gepa_standalone/adapters/simple_rag_adapter.py`, se agrega soporte
  configurable via `adapter.judge_max_tokens` (validado `int >= 1` en
  `gepa_standalone/config_schema.py` y propagado en
  `gepa_standalone/universal_optimizer.py`), se documenta en
  `docs/YAML_CONFIG_REFERENCE.md` y se cubren default, prioridad, validacion y
  wire HTTP `between_tools` vs `adaptive` en tests.
- Programa experimental Anthropic (`docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`,
  indexado en `00-INDEX.md`): `E1` (35/35), `E2` (25/25), `E3a` (20/20) y `E4`
  (`E4.1` + `E4.3`, 10/10) completados con `0` fallas / `0` 429 / `0` `NE`
  (`$17.85 USD` total, ambos `.env` sin modificar); `E4.2` detenido a 60s y
  desbloqueado tras el fix.

[SDD-Check]
- Spec/doc leido: `AGENTS.md`, `docs/DEVELOPMENT.md`, `docs/YAML_CONFIG_REFERENCE.md`, `docs/SDD_PROTOCOLO.md`, `specs/SPEC-103-proveedor-anthropic.md`, `specs/SPEC-111-parametros-efectivos-registrados.md`, `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`.
- Incluye/Excluye verificado: incluye fix de `judge_max_tokens` (codigo, schema, optimizer, tests, doc SSOT), registro SDD (`D-039`) y plan experimental `E1`-`E4`; excluye tocar `SPEC-103` FR-006, `SimpleSQLAdapter`, `rag_optimization.yaml` y archivos `.env`.
- Validaciones aplicadas: `./shared/utils/ci_local.sh` completo en verde (`check_env_deps` 107 paquetes OK, `ruff check` OK, `ruff format` OK, `bandit` 0 medium/high, `pip-audit` OK, `pytest` 3289 passed, cobertura 98.54% >= 85%); `git diff --check` limpio; 0 emoticones.
- SSOT afectado: `docs/YAML_CONFIG_REFERENCE.md`, `00-INDEX.md`, `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`, `historial/sdd.md`.
- Derivados a revisar: `gepa_standalone/config.py`, `gepa_standalone/adapters/simple_rag_adapter.py`, `gepa_standalone/config_schema.py`, `gepa_standalone/universal_optimizer.py`, `tests/test_rag_judge_json.py`, `tests/test_anthropic_matrix.py`, `tests/test_describe_effective.py`, `tests/test_universal_optimizer_configs.py`.
- Deuda arrastrada: `D-039`.
- Riesgos/reservas: `E4.2` post-fix queda validado a nivel unitario/wire HTTP y pendiente de corrida real opcional si se decide medir `between_tools` en vivo.

### 2026-11-30 — SPEC-115 FR-005: diagnostico de cuota en la linea de espera

Origen: un batch de 20 pruebas abortó con 75 (17/161 429 de `azure/gpt-4.1-mini`,
umbral 0.10). `run.json` mostro 162 esperas de ~0.7 s y 2 cortes: con
`Retry-After` < 1 s, los 6 reintentos por defecto se agotan en ~4 s y el corte
(FR-013) hace fallar en rafaga los casos siguientes. Con `rate_limit_retries: 30`
la corrida completo (4 de 31 intentos como maximo). Para distinguir saturacion de
TPM de rafagas por ventana de 1 o 10 s se agrego un sufijo opcional
` cuota[tokens=<restante>/<limite> req=<restante>/<limite>]` a la linea `INFO`
de espera y a la de activacion del corte (`quota_summary`).

- Hallazgo: limite efectivo 150 000 TPM y 150 RPM; `tokens` restante negativo
  (-65 a -3 239) con `req` holgado (135 a 148 de 150). La espera pedida coincide
  con deficit / 2 500 tokens/s: el `Retry-After` es exacto y el cuello es el TPM
  sostenido, no las rafagas. La documentacion actual de Azure OpenAI indica que el
  TPM usa tokens reales, no `max_tokens`. Con la cuota ampliada la misma corrida
  no emitio ninguna espera.
- Spec: FR-005 acepta el sufijo (solo diagnostico, sin decision ni espera, sin
  lineas ni claves nuevas); Coverage mapping de FR-005 con `quota_summary` y su
  test. Sin cambio de comportamiento ni de `run.json`.
- El `failures.rate_limit_retries: 30` de `flujo_intents_fast_gate_rule_v1.yaml`
  se commitea aparte (config de esa prueba).

[SDD-Check]
- Spec leida: SPEC-115 FR-005, FR-013.
- Includes: `quota_summary`, sufijo opcional en dos lineas `INFO`, 3 tests.
  Excludes: piso de backoff, pacing proactivo y cambio del corte (no necesarios
  con la cuota actual; opciones abiertas en la investigacion).
- Validaciones: `./shared/utils/ci_local.sh` OK (3266 tests, cobertura 98.5%);
  corrida real con 429 (sufijo visible) y sin 429 (sin sufijo).
- SSOT afectado: `specs/SPEC-115-limite-de-tasa-proveedor.md` (FR-005, Coverage).
- Derivados: `shared/llm/rate_limit.py`, `shared/llm/call.py`,
  `tests/test_rate_limit_quota_summary.py`.
- Deuda arrastrada: ninguna nueva.
- Riesgos: el formato del sufijo no esta fijado por tests de consola; si un
  proveedor cambia los nombres `x-ratelimit-*` el sufijo desaparece sin error.

### 2026-11-29 (cont. 7) — Cierre de SPEC-115 (active)

- SPEC-115 pasa a `active` (iteracion 7). Implementada en las subfases 1a a
  5-fix-1 de `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`, cada una
  con control de salida de la sesion de Seguimiento; dos revisiones externas
  (de 1c y de 2b a 4a) agregaron 1c-fix y 4a-fix. Fase 6: un caso real por
  subproyecto sin 429 (GEPA `rag_optimization`, DSPy `dynamic_sentiment_hard`):
  salida 0, `rate_limit_waits` en cero, sin lineas `INFO` de espera. El 429
  queda verificado simulado.
- Spec: el "Contexto" pasa a "Hechos de las librerias en que se apoyan los FR"
  (R5 de la revision de conformidad); Coverage mapping vigente en todas las
  filas, con `baseline_only.py` en FR-010 y filas de SC-011 y SC-012, que
  faltaban. SPEC-105: sale "`draft`" de la referencia a SPEC-115.
- Estado del codigo antes de SPEC-115 (sacado del Contexto de la spec, que lo
  describia en presente):
  - Clasificacion: `RateLimitError` y `status_code` 429 son `infraestructura`
    (SPEC-104, tabla de reglas).
  - Reintento: un unico presupuesto para toda la `infraestructura`
    (`failures.infra_retries`, default 3), con espera `1.0 * 2**n` s fija en codigo
    (`shared/llm/call.py::call_with_infra_retry`). Total acumulado: 7 s.
  - Los intentos intermedios van a `DEBUG` (SPEC-104 FR-007) y ningun entry point
    configura el logger raiz en `INFO` (la consola usa `shared.display.log_info`,
    que imprime): durante una espera la corrida no emite nada.
  - Persistido el 429: el caso queda NE y, si se supera el umbral, se aborta con
    `RunAborted`. Los umbrales por defecto de `infraestructura` existen para `task`
    y `judge` (0.10); `reflection` no tiene umbral de `infraestructura`: aborta por
    `presupuesto` (0.25) o `total` (0.50), minimo 4 intentos
    (`shared/llm/failures.py::DEFAULT_THRESHOLDS`).
  - Los entry points salen con `sys.exit(1)` ante cualquier aborto (130 ante Ctrl+C).
  - La sonda de conexion (`probe_completion`, SPEC-106 FR-005) hace una llamada sin
    reintento; un 429 en ella termina la corrida con `sys.exit(1)`. En
    `gepa_standalone/universal_optimizer.py` la sonda corre antes de
    `configure_failure_tracker()`; en `dspy_gepa_poc/reflexio_declarativa.py` despues.
  - No existe fallback de modelo ni pausa entre pruebas de los runners batch;
    `shared/utils/seed_protocol.py::run_seeds` trata cualquier `returncode != 0` igual
    y sigue lanzando las seeds restantes.
- Deuda: D-033 cerrada para el 429 (sigue abierta para timeout y 5xx); nuevas
  D-035 (corte y cooldown por rol, no por deployment), D-036 (presupuesto del
  429 no registrado en `run.json`), D-037 (tamano de funciones y archivos) y
  D-038 (salida 75 bajo winpty sin test). Limite aceptado, no deuda: en Azure
  `insufficient_quota` no se distingue de un 429 transitorio (H1, C1; lo acota
  FR-013).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-115-limite-de-tasa-proveedor.md (it. 6), docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md (Fases, Hallazgos, Cierre, D5, D23), specs/SPECS_REGISTRY.md, specs/SPEC-105-punto-llamada-desacoplado.md (cabecera), historial/sdd.md (D-033), run.json de las dos corridas de la fase 6
- Incluye/Excluye verificado: incluye estado active, Hechos de las librerias, Coverage mapping vigente, deuda nueva y D-033; excluye todo codigo y tests (sin cambios en el cierre)
- Validaciones aplicadas: archivos del Coverage mapping existentes, fase 6 con salida 0 y rate_limit_waits en cero, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-115-limite-de-tasa-proveedor.md (active, it. 7), specs/SPECS_REGISTRY.md, specs/SPEC-105-punto-llamada-desacoplado.md, docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md (cerrado), historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-033 (timeout y 5xx), D-035, D-036, D-037, D-038
- Riesgos/reservas: el 429 no se observo en una corrida real; queda cubierto por tests sin red
```

### 2026-11-29 (cont. 6) — SPEC-115 iteracion 6: hallazgos de la revision integral (draft)

- Origen: subfase 5 del plan (hallazgos R1 a R3, todos BAJA) y una revision
  externa del estado al `adb14c4` que los confirmo y agrego P1, P2.1 y P2.2,
  verificados contra el repo por la sesion de Seguimiento. Detalle en
  "Hallazgos de la revision (subfase 5)" de
  `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`.
- Iteracion 6 de SPEC-115: FR-007 fija que las esperas de cooldown no descuentan
  del tope de FR-004 de la llamada que espera (las acota el corte de FR-013);
  matriz y User Story alineadas (R1, decision del usuario, sin cambio de
  codigo). FR-010: `baseline_only.py` SHOULD aplicar `exit_code_for` a
  `RunAborted` y a `LLMConnectionError` (P2.1, decision F1 de 4a-fix). Cabecera
  `Enmienda:` con lo que enmendo la subfase 4b.
- SPEC-104 (sin cambio de iteracion, correccion de la 5): "Limites conocidos de
  la deteccion" ya no dice que el 413 generico de OpenAI se reintenta (P1).
  SPEC-104, SPEC-105 y SPEC-106: se quita la cabecera "Enmendada por" agregada
  en 4b, que no esta en la plantilla; la traza queda en el texto de cada FR, en
  la linea `Enmienda:` de SPEC-115 y en la entrada (cont. 5).
- `docs/GEPA_MANEJO_ERRORES.md`: el aborto pendiente fijado en la capa de
  llamada aplica tambien a `insufficient_quota` (P2.2).
- R2 va a la subfase `5-fix-1`; R3 y la checklist de la revision externa (R5,
  referencia `draft` en SPEC-105, D-033) quedan para el Cierre. La spec sigue
  `draft`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-115-limite-de-tasa-proveedor.md (it. 5), specs/SPEC-104-fallas-tecnicas-justas.md, specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-106-roles-intercambiables.md (cabeceras), docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, docs/GEPA_MANEJO_ERRORES.md, shared/llm/call.py (_cooldown_wait, insufficient_quota)
- Incluye/Excluye verificado: incluye texto de SPEC-115 (FR-007, FR-010, matriz, User Story, cabecera), un parrafo y la cabecera de SPEC-104, cabeceras de SPEC-105 y SPEC-106, un punto del doc de errores, registro y plan; excluye todo codigo y tests
- Validaciones aplicadas: R1 contrastado con _cooldown_wait y test_cooldown_wait_does_not_consume_the_rate_limit_budget, P1 contra SPEC-104 FR-015, P2 contra baseline_only.py y call.py; ./shared/utils/ci_local.sh verde; sin emoticones
- SSOT afectado: specs/SPEC-115-limite-de-tasa-proveedor.md (draft, it. 6), specs/SPEC-104-fallas-tecnicas-justas.md, specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-106-roles-intercambiables.md, specs/SPECS_REGISTRY.md, docs/GEPA_MANEJO_ERRORES.md, docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, historial/sdd.md
- Derivados a revisar: ninguno (R1 ya cubierto por tests/test_rate_limit_wait.py)
- Deuda arrastrada: R3 (largo de funciones y del archivo de tests) prevista para el Cierre
- Riesgos/reservas: ninguno
```

### 2026-11-29 (cont. 5) — SPEC-115 subfase 4b: enmiendas de SPEC-104, SPEC-105 y SPEC-106 (active)

- Origen: subfase 4b de `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`,
  con la conducta ya implementada (1a a 4a-fix, hasta `0d2b8b1`). Enmiendas
  aprobadas por el usuario el 2026-11-29 (parada "antes de 4b" del Seguimiento).
- SPEC-104 iteracion 5: FR-006 (C16: `insufficient_quota` en `exc.body` aborta
  la corrida en el acto con 75, unica excepcion a los umbrales; Azure sigue el
  corte de SPEC-115 FR-013), FR-007 (el aviso `INFO` de espera y del corte es la
  unica excepcion a "intentos intermedios a `DEBUG`"), FR-011 (el 429 tiene
  presupuesto y espera propios, SPEC-115 FR-002 y FR-004; el resto de
  `infraestructura` sin cambios) y FR-015 (excepcion textual "request too large"
  en el 429, justificada por el enrutado de LiteLLM; campos estructurados
  primero).
- SPEC-105 iteracion 7 (C10, dueno unico): FR-002 y FR-011 dicen "los unicos
  reintentos son los del punto de llamada: SPEC-104 FR-011 y, para el 429,
  SPEC-115 FR-004".
- SPEC-106 iteracion 3: FR-005 (la sonda espera ante 429 sin consultar aborto ni
  corte; el limite de tasa persistente o no transitorio sale con 75 y nombra la
  causa, no la credencial).
- Las tres specs siguen `active`; SPEC-115 sigue `draft` hasta su Cierre.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-115-limite-de-tasa-proveedor.md (it. 5), docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md (reglas, consumo, C10, C16, 4b), specs/SPEC-104 (FR-006, FR-007, FR-011, FR-015), specs/SPEC-105 (FR-002, FR-011), specs/SPEC-106 (FR-005), specs/SPECS_REGISTRY.md
- Incluye/Excluye verificado: incluye texto de los FR enmendados, cabecera "Enmendada por" e iteracion de cada spec y su fila en el registro; excluye codigo, tests, docs (4a y 4a-fix) y el estado de SPEC-115
- Validaciones aplicadas: texto de cada enmienda contrastado con SPEC-115 FR-003, FR-004, FR-005, FR-010, FR-011 y FR-013, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-104 (active, it. 5), specs/SPEC-105 (active, it. 7), specs/SPEC-106 (active, it. 3), specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: revision integral (fase 5 del plan de SPEC-115)
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: las specs active citan a SPEC-115 en draft hasta su Cierre
```

### 2026-11-29 (cont. 4) — SPEC-115 iteracion 5: precision del tope y del corte tras la revision de 1c (draft)

- Origen: revision externa del diff de la subfase 1c (`73f3830`), verificada
  contra el codigo por la sesion de Seguimiento. Detalle: A1, A2, M1, M2, B1 y
  B2 en "Revision de 1c" de `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`.
- Iteracion 5: FR-002 y la matriz admiten que lo dormido exceda
  `rate_limit_max_wait` en el jitter positivo (a lo sumo 0.25 s por espera con
  cabecera), porque el tope descuenta lo pedido y no el jitter (precision de C14,
  opcion a del usuario, M1). FR-013: el corte se consulta tambien al terminar
  cada tramo, asi un hilo que esperaba al activarse el corte falla sin reintentar
  aunque su espera sea de 5 s o menos (decision del usuario, M2). Coverage
  mapping con los pendientes completos (B2). Las correcciones de codigo van en
  la subfase 1c-fix y en 1d. La spec sigue `draft`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-115-limite-de-tasa-proveedor.md (it. 4), docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, shared/llm/call.py, shared/llm/rate_limit.py, shared/llm/attribution.py, dspy_gepa_poc/call_failures.py, tests/test_rate_limit_wait.py, tests/conftest.py
- Incluye/Excluye verificado: incluye texto de FR-002, FR-013, matriz y Coverage de SPEC-115 y el plan (hallazgos, 1c-fix, alcance de 1d); excluye todo codigo y las specs active
- Validaciones aplicadas: A1 reproducido sin red, hallazgos contrastados con el codigo al 11b5614, decisiones M1 y M2 confirmadas por el usuario, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-115-limite-de-tasa-proveedor.md (draft, it. 5), specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, historial/sdd.md
- Derivados a revisar: tests de tope y de corte en tests/test_rate_limit_wait.py (1c-fix), tests/test_attribution.py (1d)
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: hasta 1c-fix, una linea INFO de espera con el stdout previo cerrado rompe la llamada (latente: ningun entry point instala la consola antes de 2b)
```

### 2026-11-29 (cont. 3) — SPEC-105 iteracion 6: revision de conformidad (active)

- Origen: SPEC-105 estaba `active` (iter 5) con su implementacion hecha dentro de
  D-018 sin plan propio. Revision contra `docs/SDD_PROTOCOLO.md`,
  `docs/ARCHITECTURE.md` y `docs/CONTRIBUTING.md` al `2149318`: hallazgos R1 a R14
  y decisiones D1 a D7 en `docs/plans/PLAN_SPEC-105_revision_conformidad.md`
  (fase 0, `a17b5fd`).
- Fase 1 (`e36830a`, Opus, interactiva): D3, D4 y D5 confirmadas por el usuario
  con el valor recomendado. La spec reemplaza el Contexto por "Hechos de las
  librerias" (la historia queda en D-018), saca la historia de los FR, declara la
  excepcion `check_deployments.py` en FR-001 (D3), parte FR-012 en FR-012
  (adapter) y FR-013 (`reasoning` de CoT), agrega FR-014 y reescribe SC-001 a
  SC-003 sin version fija (D5). El texto de reintentos de FR-002/FR-011 no se toco
  (lo enmienda la 4b de SPEC-115, C10).
- Medicion de D4 (sin red): `litellm.drop_params` era global y lo fijaban
  `get_lm_function`, `validate_connection`, `call_llm` y el adapter de RAG. El
  orquestador de `dspy_gepa_poc` corria con `True` solo porque la sonda va antes;
  `run_inference`, `flujo_intents` y los scripts (sin sonda) con `False`.
  Decision del usuario: `True` por llamada en todos los caminos (FR-014).
- 2a (`24c8efc`, Sonnet `-p`): derivados al dia (golden de SC-008 en
  ARCHITECTURE, `CheckedLM` en docstrings, fila FR-004 de SPEC-104, `cache: true`
  en LECCIONES, cita FR-013 en `chain_of_thought`). 2b (`ca53af1`, Sonnet `-p`,
  TDD): `TestSurfaceInventoryIsComplete` recorre por AST el codigo de produccion
  y exige que cada nombre usado de `dspy`/`gepa`/`litellm` mapee a una superficie
  de `SURFACES` (nueva: `dspy.program`), con mutacion de la propia regla.
- 2c (`a96f9f5`, Opus, TDD): `_raw_completion` pasa `drop_params=True` y se
  eliminan las cuatro asignaciones globales; contrato `litellm.drop_params` de
  global a kwarg con su mutacion. Hallazgo: la rareza del 422 de OpenAI (D-023 c)
  es solo del global; con el kwarg el 422 sale como `BadRequestError` en 1
  llamada en los dos subproyectos (antes 2 en `gepa_standalone`), misma clase,
  conteo y aborto. Ajustados dos tests de conteo HTTP citando FR-014 y el limite
  conocido del 422 en SPEC-104 (texto descriptivo, sin FR).
- Fase 3 (Opus): cada FR y SC de la spec tiene fila en el coverage y sus
  referencias a archivos y tests existen; R1 a R14 cubiertos. Con C11 cumplido,
  SPEC-115 puede seguir con 1a.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md (it. 5 y 6), docs/plans/PLAN_SPEC-105_revision_conformidad.md, docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md (C10, C11, 4b), docs/SDD_PROTOCOLO.md, specs/SPEC-104 (coverage FR-004, limites conocidos), codigo de shared/llm (call.py, config.py, dspy_lm.py) y entry points
- Incluye/Excluye verificado: incluye enmiendas de SPEC-105, derivados R9 a R13, inventario de superficies y drop_params por llamada; excluye el texto de reintentos de SPEC-105 FR-002/FR-011 (4b de SPEC-115) y los FR de SPEC-104
- Validaciones aplicadas: TDD en 2b y 2c (RED por la razon correcta), medicion sin red de drop_params, chequeo de referencias del coverage, ./shared/utils/ci_local.sh verde en cada subfase (2932 tests), sin emoticones
- SSOT afectado: specs/SPEC-105 (active, it. 6), specs/SPECS_REGISTRY.md, specs/SPEC-104 (coverage FR-004 y limite del 422), docs/ARCHITECTURE.md, docs/LECCIONES_APRENDIDAS.md, historial/sdd.md (D-023 c)
- Derivados a revisar: ninguno pendiente de este plan; SPEC-115 1b agrega `litellm.response_headers` al inventario si el test la detecta
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: FR-014 cambia el camino DSPy sin sonda de False a True (un parametro no soportado se descarta en vez de fallar; apply_constraints ya filtra los conocidos); el inventario no detecta accesos por getattr y atribuye mal los alias de submodulos (`import dspy.x as y`)
```

### 2026-11-29 (cont. 2) — SPEC-115 iteracion 4: revision de conformidad y funcional (draft)

- Origen: antes de ejecutar el plan de SPEC-115 (aprobado el 2026-11-27, sin
  subfases hechas) se reviso la spec y el plan contra `docs/SDD_PROTOCOLO.md`,
  `docs/ARCHITECTURE.md`, las specs de las que depende y el codigo al `2149318`;
  despues, una revision externa con el criterio rector de la spec (minima espera
  y continuidad), verificada contra el codigo. Detalle: R1 a R10, N1 a N9 y F1 a
  F6 en `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`.
- Historia de iteraciones previas (sacada de la cabecera de la spec, R3): la
  iteracion 2 (2026-11-27) contrasto la spec con el entorno instalado (litellm
  1.108.5, openai 3.57.0, httpx 0.28.1, dspy 3.5.0, gepa 0.1.4), cerro las cuatro
  clarificaciones de la iteracion 1 y agrego cinco huecos; la iteracion 3
  (revision del plan, 2026-11-27) agrego FR-013 y SC-012: la matriz era
  proporcional por llamada pero no por corrida (un 429 que no se recupera
  costaba un presupuesto por caso, de 55 a 65 min en secuencial antes del aborto).
- Iteracion 4 (subfase 0 del plan): aplica las enmiendas ya aprobadas H1 a H6,
  C2, C4, C5 y C6, que el plan dejaba para 4b, despues de implementar (R1: las
  sesiones `-p` escribirian tests contra el texto viejo). Decisiones nuevas del
  usuario (2026-11-29): C14 `rate_limit_max_wait` es tambien el tope de espera
  acumulada por llamada y por sonda (revoca C3; sin cabecera, 120 s como maximo
  en lugar de 195 a 234 s; con `Retry-After: 120` repetido, 2 min en lugar de 12);
  C15 "request too large" antes de `Retry-After` > tope en FR-003; C16
  `insufficient_quota` estructurado aborta la corrida de inmediato con 75 (unica
  excepcion a los umbrales de SPEC-104 FR-006); D19 el corte limpia el cooldown
  e interrumpe las esperas en curso en a lo sumo 5 s; C10 a C13 (enmienda de
  SPEC-105 FR-002/FR-011 en 4b, orden respecto del plan de revision de SPEC-105,
  entry points con diff minimo, `RateLimitState` en `rate_limit.py`).
- Conformidad: `MUST`/`MUST NOT` al inicio de cada sentencia obligatoria (N5),
  enlace al plan y Coverage sin filas "por decidir" (R4, N6), SPEC-105 en
  `Depende de` y en las enmiendas (R2). La spec sigue `draft`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-115-limite-de-tasa-proveedor.md (it. 3), docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, docs/plans/PLAN_SPEC-105_revision_conformidad.md, docs/SDD_PROTOCOLO.md (plantilla, Tramo 2), docs/ARCHITECTURE.md, specs/SPEC-104 (FR-006, FR-007, FR-011, FR-015), specs/SPEC-105 (FR-002, FR-011), specs/SPEC-106 (FR-005), specs/SPECS_REGISTRY.md, codigo de shared/llm (failures.py, call.py, config.py), entry points, seed_protocol.py
- Incluye/Excluye verificado: incluye enmiendas de SPEC-115 (draft) y plan actualizado; excluye enmiendas de specs active (SPEC-104, SPEC-105, SPEC-106: subfase 4b) y todo codigo
- Validaciones aplicadas: hechos del Contexto contrastados con el codigo al 2149318, decisiones C10 a C16 confirmadas por el usuario, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-115-limite-de-tasa-proveedor.md (draft, it. 4), specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md, 00-INDEX.md (fila del plan de SPEC-105, pendiente del usuario), historial/sdd.md
- Derivados a revisar: SPEC-104 FR-006 (excepcion por insufficient_quota) y SPEC-105 FR-002/FR-011 en 4b; coordinacion con PLAN_SPEC-105 (D4, D6, D7)
- Deuda arrastrada: D-033 parcialmente cubierta por SPEC-115 FR-011 al implementarse; deuda prevista al Cierre: corte y cooldown por rol y no por deployment, presupuesto configurado no registrado en run.json, extraccion de reflexio_declarativa.py (>800 lineas)
- Riesgos/reservas: Azure insufficient_quota sigue sin deteccion estructurada (H1), acotado por FR-013 a un tope por rol; winpty sin verificacion en Linux
```

### 2026-11-29 (cont. 1) — Implementacion y cierre de SPEC-111 (active)

- Subfases supervisadas (Sonnet 5.5, `claude-e -p`): 1a `0bfa475` (helpers de `run.json`,
  `effective_reasoning`), 1b `7e80f36` (comparabilidad por effort/thinking en `seed_protocol` y
  `seed_triage`, D-030), 2 `144efd3` (inferencia: `models_overrides`, `compare_role_params`,
  `verify_task_config`, `--strict`), 4-fix-1 `a8ac941` (hallazgos R1 a R9 de la revision tras 2,
  spec iteracion 2 en `e88477c`), 3 `4c7898f` (docs operativos).
- Hallazgo relevante corregido: `run.json` anteriores a SPEC-103 guardan temperatura y
  `max_tokens` pedidos; comparados contra los enviados daban diferencias falsas con reasoning
  models (R1, FR-010). Otro: el juez heredado nombraba `LLM_*_JUDGE` (R2, SPEC-106 FR-004).
- Revision integral (fase 4, Opus 5.5): diff `3c55a86..HEAD` contra FR/SC sin hallazgos nuevos;
  verificado con datos reales (`seed_triage --list` y `seed_protocol --report-only`).
- Enmiendas: SPEC-100 (iter 4) FR-008, SPEC-101 (iter 2) FR-002, SPEC-103 (iter 5) FR-012 y
  Decisiones. SPEC-111 pasa a `active` (iter 2). D-028, D-029 y D-030 resueltas.
- Leccion de supervision: un commit de docs con bloques de codigo Python en `.md` tambien pasa por
  `ruff format` en `ci_local.sh` (el de la fase 0 lo rompio; lo corrigio 1a).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-111-parametros-efectivos-registrados.md, SPEC-100, SPEC-101, SPEC-103, SPEC-106 (FR-004, D13, D14), specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-111_parametros_efectivos.md, docs de la fase 3
- Incluye/Excluye verificado: incluye FR-001 a FR-013 y SC-001 a SC-006; excluye --cross-params, temperature/max_tokens en la comparabilidad, versiones en seed_triage, reconstruccion desde run.json, witness_eval/diagnose_rule_baseline/orchestrator y gepa_standalone (Alcance de la spec)
- Validaciones aplicadas: ./shared/utils/ci_local.sh en verde (2918 tests, cobertura 98,5%); diffs de 1b, 2 y 4-fix-1 revisados completos contra el texto de los FR; corrida real de seed_triage y seed_protocol --report-only; sin emoticones
- SSOT afectado: specs/SPEC-111, SPEC-100, SPEC-101, SPEC-103, specs/SPECS_REGISTRY.md, docs/PROTOCOLO_N_SEEDS.md, docs/GEPA_STANDALONE_EN_DSPY_ANALISIS.md, docs/METADATA_REPRODUCIBILIDAD.md, docs/LLM_CONFIG.md, docs/plans/PLAN_SPEC-111_parametros_efectivos.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-028, D-029 y D-030 resueltas; ninguna nueva
- Riesgos/reservas: --strict aborta con run.json anteriores a SPEC-103/106 (decision de la spec); per_field_accuracy sigue usando create_module sin respetar module.type (preexistente, fuera de alcance)
```

### 2026-11-29 — SPEC-111 draft y plan (D-028, D-029, D-030)

- Nueva `SPEC-111-parametros-efectivos-registrados` (draft, iter 1): la comparabilidad de
  `seed_protocol`/`seed_triage` iguala effort y thinking por rol `anthropic/` leidos del
  `run.json` (D-028); la inferencia aplica `models:` del snapshot, valida, compara contra
  el `run.json` con `[WARN]` y `--strict` (D-029 (a)); `print_targets` imprime cada
  objetivo distinto (D-030). D-029 (b) se resuelve como decision tomada en la spec
  (effort/thinking solo en `.env`); la deuda se marca resuelta en el Cierre.
- Numero: SPEC-111 (hueco reservado entre SPEC-110 y SPEC-115). Se descarto SPEC-107
  porque los commits `e1a97e8`, `b097f4c`, `280ea97` y `dae1b06` usan ese numero para el
  actual SPEC-115.
- Hallazgo previo: `run_inference.py` no aplicaba `models:` (corria con
  `temperature=0.7` y `max_tokens=1000` del dataclass) ni llamaba a `validate()`; queda
  como FR-009/FR-011 de SPEC-111.
- Plan `docs/plans/PLAN_SPEC-111_parametros_efectivos.md` (fases 1a, 1b, 2, 3 Sonnet 5.5
  supervisadas; 0 y 4 Opus 5.5 interactivas), indexado en `00-INDEX.md`.

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md (D-028, D-029, D-030), specs/SPEC-100, SPEC-101, SPEC-103 (FR-012, Decisiones), SPEC-106, SPEC-110 (formato), specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-106 y PLAN_SPEC-115 (formato), docs/PROTOCOLO_N_SEEDS.md, docs/METADATA_REPRODUCIBILIDAD.md
- Incluye/Excluye verificado: incluye spec, plan, registro e indice; excluye codigo y enmiendas a SPEC-100/101/103 (van en el Cierre, cuando la conducta exista)
- Validaciones aplicadas: decisiones del plan contrastadas con el codigo al 3c55a86 (effective_params, apply_constraints, from_env, target_models, report, run_inference, scripts DSPy); sin emoticones
- SSOT afectado: specs/SPEC-111-parametros-efectivos-registrados.md, specs/SPECS_REGISTRY.md, docs/plans/PLAN_SPEC-111_parametros_efectivos.md, 00-INDEX.md, historial/sdd.md
- Derivados a revisar: docs de la fase 3 y enmiendas de la fase 4
- Deuda arrastrada: D-028, D-029 y D-030 siguen abiertas hasta el Cierre de SPEC-111
- Riesgos/reservas: --strict aborta con run.json anteriores a SPEC-103/106 (decision de la spec)
```

### 2026-11-28 (cont. 7) — Implementacion y cierre de SPEC-110 (active)

- Implementada `SPEC-110-filtros-modelos-analisis` por TDD (FR-001..FR-009, SC-001..SC-007):
  - `shared/analysis/base.py::filter_metrics` (funcion pura sin I/O ni mutacion, lista nueva siempre, busqueda progresiva por subcadena case-insensitive tras `strip()`, evaluacion sobre valor crudo de `Caso`, `Modelo Tarea` y `Modelo Profesor`, combinacion `AND`), exportada en `shared/analysis/__init__.py`.
  - Los 4 modulos (`leaderboard.py`, `roi_calculator.py`, `stats_evolution.py`, `budget_breakdown.py`) delegan el filtrado en `filter_metrics`, agregan `student_filter: str | None = None`, `teacher_filter: str | None = None` y `merge: bool = True` preservando firma y defaults previos (incluido `output_dir` en `leaderboard.run`). En `leaderboard.md` se emite la linea `Filtros: ...` bajo `Generado:` solo con filtros de fila activos; sin coincidencias no crea ni sobrescribe archivos.
  - `shared/analysis/cli.py`: `--student`/`--task` (`dest="student"`) y `--teacher`/`--reflection` (`dest="teacher"`) en `add_common_args`, extraccion de `build_parser()` y `main(argv=None)`, propagacion de `student_filter`, `teacher_filter` y `merge=not args.no_merge` en los 4 `cmd_*`, ayuda CLI actualizada con busqueda progresiva y limites conocidos.
  - `docs/ANALISIS_UTILIDADES.md` actualizado con los filtros comunes, combinacion `AND`, busqueda progresiva, limite `gpt-5`/`gpt-5.4`, abreviaturas ambiguas (`--t`, `--s` en `budget`, `--c`), efecto en lotes de `stats`, linea `Filtros:` de `leaderboard.md` y ejemplos CLI/programaticos.
  - `tests/test_shared_analysis.py`: 58 tests nuevos cubriendo las 8 combinaciones en `filter_metrics` y `leaderboard.run` (aislados en `tmp_path`, D-034), valor crudo vs defaults en `roi`/`budget`, `stats` con limites automaticos y `--cuts`, `gpt-5` vs `gpt-5.4`, `roi` con `Tarea == Profesor`, resultado vacio sin escritura, alias, abreviaturas ambiguas, propagacion `cmd_*` y `--no-merge` en los 4 subcomandos.
- SPEC-110 pasa de `draft` a `active` en `specs/SPEC-110-filtros-modelos-analisis.md` y `specs/SPECS_REGISTRY.md` (Coverage mapping completo sin `pendiente` y `./shared/utils/ci_local.sh` en verde).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-110-filtros-modelos-analisis.md, specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, docs/ANALISIS_UTILIDADES.md, docs/ARCHITECTURE.md, docs/DEVELOPMENT.md, docs/CONTRIBUTING.md
- Incluye/Excluye verificado: incluye filtros --student/--task y --teacher/--reflection combinables con --case en AND en los 4 subcomandos, filter_metrics centralizado, fix de --no-merge, linea Filtros: en leaderboard.md, tests y docs; excluye Modelo Juez, OR/NOT/regex, match exacto y cambios en seed_protocol/seed_triage
- Validaciones aplicadas: ./shared/utils/ci_local.sh completo en verde (0 errores; check_env_deps, ruff check, ruff format, bandit, pip-audit, 2704 tests pasando, cobertura 98,41%); shared/analysis/output/ sin tocar; sin emoticones
- SSOT afectado: specs/SPEC-110-filtros-modelos-analisis.md, specs/SPECS_REGISTRY.md, docs/ANALISIS_UTILIDADES.md, historial/sdd.md
- Derivados a revisar: ninguno (todos los modulos de shared/analysis/, cli.py, tests y docs actualizados)
- Deuda arrastrada: ninguna
- Riesgos/reservas: limite conocido de la busqueda progresiva cuando un nombre completo es subcadena de otro (p. ej. azure/gpt-5 en azure/gpt-5.4, documentado en CLI y docs)
```

### 2026-11-28 (cont. 6) — Definicion de estados de spec

- Definidos `draft`, `active`, `superseded` y `archived` y sus transiciones en `specs/SPECS_REGISTRY.md` (Convenciones), SSOT unico; la plantilla de `docs/SDD_PROTOCOLO.md` remite alli en lugar de repetir la lista. Criterio tomado de la practica previa (SPEC-103..106 pasaron a `active` al cerrar la implementacion).
- SPEC-110 corregida a `draft` (se habia pasado a `active` sin implementacion).

```
[SDD-Check]
- Spec/doc leido: specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, historial/sdd.md (transiciones previas a active), cabeceras de specs/SPEC-100..106
- Incluye/Excluye verificado: solo definicion de estados y correccion de SPEC-110; sin cambios de estado en otras specs (todas cumplen la definicion)
- Validaciones aplicadas: lista de estados en un unico SSOT, sin emoticones
- SSOT afectado: specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: ninguna
- Riesgos/reservas: ninguno
```

### 2026-11-28 (cont. 5) — SPEC-110 ajustes finales (draft)

- FR-001: abreviaturas ambiguas documentadas en general (`--t` en los 4 subcomandos, `--s` en `budget`, `--c` preexistente).
- FR-007: `leaderboard.md` SHOULD incluir una linea `Filtros:` solo con filtros activos (sin filtros la salida no cambia, SC-005); `leaderboard.csv` sin cambios de formato.
- Escenarios: el de `gpt-5` vs `gpt-5.4` usa un CSV de prueba (no los CSV maestros); el escenario 1 exige corridas anomalas por grupo para que la verificacion de anomalias no sea vacua.
- Estado: sigue `draft` (iteracion 1); pasa a `active` al cerrar la implementacion, cuando el Coverage mapping quede sin `pendiente`. Implementacion directa por TDD, sin plan en `docs/plans/`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-110-filtros-modelos-analisis.md, specs/SPECS_REGISTRY.md, shared/analysis/cli.py
- Incluye/Excluye verificado: solo texto de la spec, registro y log; sin codigo
- Validaciones aplicadas: lenguaje normativo RFC 2119, sin NEEDS CLARIFICATION, coverage mapping de FR-007 actualizado, sin emoticones
- SSOT afectado: specs/SPEC-110-filtros-modelos-analisis.md, specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: shared/analysis/{base,__init__,cli,leaderboard,roi_calculator,stats_evolution,budget_breakdown}.py, tests/test_shared_analysis.py, docs/ANALISIS_UTILIDADES.md
- Deuda arrastrada: ninguna
- Riesgos/reservas: limite conocido gpt-5 / gpt-5.4 de la busqueda progresiva (FR-003)
```

### 2026-11-28 (cont. 4) — Renumeracion de specs pendientes y paso de 5

- Decision del usuario: la spec de filtros de analisis se resuelve antes que la de limite de tasa y la de costo real. Desde ahora cada spec nueva toma el siguiente multiplo de 5 libre, y los numeros intermedios quedan reservados para casos intermedios. Regla en `specs/SPECS_REGISTRY.md` (Convenciones); referencia en `docs/SDD_PROTOCOLO.md`.
- Tabla de equivalencias (las entradas anteriores de este log y los mensajes de commit conservan el numero viejo):

| Numero anterior | Numero nuevo | Spec |
|---|---|---|
| SPEC-109 | SPEC-110 | filtros-modelos-analisis |
| SPEC-107 | SPEC-115 | limite-de-tasa-proveedor (plan: `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md`) |
| SPEC-108 | SPEC-120 | costo-real-por-resolucion |

- `SPEC-107`..`SPEC-109` quedan libres como reserva; proxima spec nueva: `SPEC-125`.
- Se conserva el directorio externo de logs `$HOME/spec107_logs/` que cita el plan de SPEC-115 (ruta fuera del repo, puede contener logs previos).

```
[SDD-Check]
- Spec/doc leido: specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, 00-INDEX.md, specs/SPEC-106/107/108/109, docs/plans/PLAN_SPEC-106 y PLAN_SPEC-107, docs/LECCIONES_APRENDIDAS.md
- Incluye/Excluye verificado: incluye renombrar 3 specs y 1 plan, actualizar referencias en docs vivos y documentar la regla; excluye reescribir entradas previas del log y mensajes de commit
- Validaciones aplicadas: grep sin referencias SPEC-107/108/109 fuera de historial/sdd.md; registro ordenado por ID; sin emoticones
- SSOT afectado: specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, 00-INDEX.md, specs/SPEC-106, SPEC-110, SPEC-115, SPEC-120, docs/plans/PLAN_SPEC-106 y PLAN_SPEC-115, docs/LECCIONES_APRENDIDAS.md, historial/sdd.md
- Derivados a revisar: ninguno (sin codigo que cite los numeros)
- Deuda arrastrada: ninguna
- Riesgos/reservas: los commits dae1b06, 280ea97 y b097f4c dicen spec-107 y hoy corresponden a SPEC-115 (ver tabla)
```

### 2026-11-28 (cont. 3) — SPEC-109 revision de la spec (draft, iteracion 1)

- Revision contra codigo y CSV reales; correcciones acordadas con el usuario:
  - FR-003: matching renombrado a "busqueda progresiva"; limite conocido `azure/gpt-5` dentro de `azure/gpt-5.4`; filtro sobre valor crudo (no defaults de agrupacion); cambio aceptado sobre `--case` (strip, vacio = sin filtro, `None` tolerado).
  - FR-007: cerrado el `[NEEDS CLARIFICATION]`; escritura identica a `--case` vigente (CSV, MD salvo `-o`, PNG; `output_dir` o `get_output_dir(project)`).
  - FR-005/SC-002: preservar `output_dir` de `leaderboard.run` y aislar tests con `tmp_path` (D-034).
  - FR-001: propagacion obligatoria en `cmd_*`; abreviatura `--t` ambigua documentada. FR-002: calculos derivados (lotes de `stats`) sobre el subconjunto filtrado. FR-004: firma tipada, sin mutacion, lista nueva. FR-006: `roi` con todos los grupos omitidos conserva su mensaje vigente.
  - FR-009 (nuevo): `--no-merge` hoy ignorado por los 4 subcomandos; pasa a tener efecto.
  - SC-005 acotado; SC-006 (tests de filtro en `roi`/`stats`/`budget` y propagacion de `cmd_*`) y SC-007 (`--no-merge`) nuevos; escenarios con datos reales (`gpt-5` vs `gpt-5.4`, ROI con Tarea == Profesor).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-109-filtros-modelos-analisis.md, shared/analysis/{cli,base,leaderboard,roi_calculator,stats_evolution,budget_breakdown}.py, CSV maestros de ambos proyectos, docs/LECCIONES_APRENDIDAS.md (D-034)
- Incluye/Excluye verificado: solo cambios en la spec y este log; sin codigo
- Validaciones aplicadas: lenguaje normativo RFC 2119, sin NEEDS CLARIFICATION abiertos, coverage mapping actualizado (FR-009, SC-006, SC-007)
- SSOT afectado: specs/SPEC-109-filtros-modelos-analisis.md, historial/sdd.md
- Derivados a revisar: los mismos de la entrada anterior, mas `cmd_*` y `run(...)` por FR-009
- Deuda arrastrada: ninguna
- Riesgos/reservas: la busqueda progresiva no aisla modelos cuyo nombre completo es subcadena de otro (gpt-5 / gpt-5.4); documentado, sin modo exacto en esta iteracion
```

### 2026-11-28 (cont. 2) — SPEC-109 (filtros combinables por caso, estudiante y profesor en analisis, draft)

- Creada `specs/SPEC-109-filtros-modelos-analisis.md` (estado `draft`, iteracion 1) y registrada en `specs/SPECS_REGISTRY.md`: ninguna spec previa (`SPEC-100..108`) cubria filtros del CLI `./analyze`.
- Alcance acordado con el usuario: filtros independientes `--student` (alias `--task`) y `--teacher` (alias `--reflection`) combinables con `--case` mediante `AND` logico, con matching por subcadena case-insensitive, en los 4 subcomandos (`leaderboard`/`lb`, `roi`, `stats`, `budget`) y centralizados en una funcion pura `filter_metrics` en `shared/analysis/base.py`.
- Queda abierto un `[NEEDS CLARIFICATION]` en FR-007 sobre si `./analyze leaderboard` filtrado sin `-o` debe seguir sobrescribiendo `shared/analysis/output/leaderboard.{csv,md}` (como hoy hace `--case`) o omitir la escritura por defecto. Sin implementacion de codigo aun (pendiente de revision de la spec).

```
[SDD-Check]
- Spec/doc leido: specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, docs/ANALISIS_UTILIDADES.md, specs/SPEC-106-roles-intercambiables.md, specs/SPEC-108-costo-real-por-resolucion.md, shared/analysis/{cli,leaderboard,roi_calculator,stats_evolution,budget_breakdown,base}.py
- Incluye/Excluye verificado: incluye solo la spec en draft, su registro en SPECS_REGISTRY.md y la entrada en el log; excluye implementar codigo y tests
- Validaciones aplicadas: formato hibrido Tramo 2 (User Story, FR-001..008, SC-001..005, Given/When/Then, Coverage mapping), lenguaje normativo RFC 2119, sin emoticones
- SSOT afectado: specs/SPEC-109-filtros-modelos-analisis.md (nueva), specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: shared/analysis/{base,__init__,cli,leaderboard,roi_calculator,stats_evolution,budget_breakdown}.py, tests/test_shared_analysis.py, docs/ANALISIS_UTILIDADES.md (al implementar)
- Deuda arrastrada: ninguna nueva (el NEEDS CLARIFICATION vive dentro de SPEC-109 FR-007)
- Riesgos/reservas: el matching por subcadena es coherente con --case, pero valores cortos como "gpt-4o" coinciden tambien con "gpt-4o-mini" (documentado en FR-003 y FR-008)
```

### 2026-11-28 (cont.) — Cierre de D-034 (hallazgos de auditoria de artefactos)

- (a) Aislamiento de salida del leaderboard: `shared/analysis/leaderboard.py::run` acepta `output_dir: Path | None = None`; los tres tests de `tests/test_shared_analysis.py` que invocan `leaderboard.run(...)` ahora escriben en `tmp_path`, mas test de regresion que verifica que no se llama a `get_output_dir` cuando `output_dir` se provee. `shared/analysis/output/leaderboard.{csv,md}` queda intacto tras `pytest`/`ci_local.sh`.
- (b) Creacion perezosa de `run_dir` en `dspy_gepa_poc`: `BasePaths.run_dir` (`DSPyPaths`, `GEPAPaths`) suma `create: bool = True` (retrocompatible). `ReflexioDeclarativa.__init__` calcula `results_dir` con `create=False` (evita carpetas vacias en fallas tempranas y en scripts de solo lectura como `baseline_only.py` / `diagnose_rule_baseline.py`), crea `results_dir` solo al escribir artefactos (`save_results`, `_save_candidates`, `_save_predictions`, y `MetadataManager.create_run` tras serializar el payload JSON) y ejecuta `_cleanup_empty_results_dir()` si una excepcion en `run()` dejara el directorio vacio.
- (c) Refresco de `dataset_path` en `MetadataManager.ensure_experiment()`: en cada re-ejecucion actualiza `dataset_path` al path vigente (preservando `created_at` y `total_runs`), evitando arrastrar rutas de otra maquina en `<exp>.meta.json`.
- Actualizados `docs/LECCIONES_APRENDIDAS.md` (seccion 12) y `docs/METADATA_REPRODUCIBILIDAD.md` (Nivel 2).

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md (D-034), docs/LECCIONES_APRENDIDAS.md (seccion 12), docs/METADATA_REPRODUCIBILIDAD.md, docs/ANALISIS_UTILIDADES.md, docs/ARCHITECTURE.md, docs/DEVELOPMENT.md, docs/CONTRIBUTING.md
- Incluye/Excluye verificado: incluye D-034 (a), (b) y (c) con tests unitarios y cierre en docs/historial; excluye tocar artefactos historicos en results/ y la deuda de SPEC-107 (hallazgo 4)
- Validaciones aplicadas: ./shared/utils/ci_local.sh completo (dependencias, ruff check/format, bandit, pip-audit, pytest + cobertura >= 85%) y verificacion de sha256/mtime intactos de shared/analysis/output/leaderboard.{csv,md}, sin emoticones
- SSOT afectado: docs/LECCIONES_APRENDIDAS.md (seccion 12), docs/METADATA_REPRODUCIBILIDAD.md (Nivel 2), historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: ninguna (cierra D-034)
- Riesgos/reservas: los .meta.json existentes en results/ (gitignored) conservan su dataset_path previo hasta la proxima corrida de cada experimento
```

### 2026-11-28 — Auditoria de artefactos post-corridas 2026-11-27 y limpieza

- Limpieza en `results/` (gitignored): eliminados 19 directorios vacios en `dspy_gepa_poc/results/runs/`, 2 carpetas con `latest` roto (`fast_gate`, `rag_optimization_v2`) en `gepa_standalone/results/runs/`, y 7 backups `.bak` historicos de `metricas_optimizacion.csv` (conservando los de ayer `*.bak-20261127_*`).
- Documentados en `docs/LECCIONES_APRENDIDAS.md` (seccion 12) los criterios de conciliacion (que se conserva sin tocar) y los 4 hallazgos operativos; los pendientes tecnicos quedan abiertos en `D-034` (tests que pisan `shared/analysis/output/leaderboard.*`, carpetas vacias en fallas tempranas de DSPy, y `dataset_path` antiguo en `.meta.json`).

### 2026-11-27 (cont. 3) — Plan de SPEC-107 escrito con Opus 5.5 y aprobado

- `docs/plans/PLAN_SPEC-107_limite_de_tasa_proveedor.md`: 17 decisiones de diseno
  (D1 a D17), 13 subfases con modelo por subfase (Opus 5.5 en punto de llamada,
  cooldown, sonda, enmiendas y cierre; Sonnet 5.5 en el resto). Escrito con
  `claude -p --model claude-opus-5-5` (perfil por defecto): el `Agent` de la sesion
  de empresa no tiene cuota de Opus (429 con limite de 0 tokens por minuto).
- Verificacion con `httpx` interceptado (sin llamadas reales): confirma que las
  cabeceras estan en `litellm_response_headers`. Hallazgo H1: en Azure
  `insufficient_quota` llega con `exc.body = None`, asi que se trata como 429
  transitorio sin cabecera (limite aceptado, con test de contrato).
- Decisiones C1 a C8 confirmadas por el usuario (valor recomendado en todas). FR-007
  (cooldown compartido) se mantiene. Las enmiendas de redaccion H1 a H5 pasan a la
  subfase 4b.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-107-limite-de-tasa-proveedor.md, docs/plans/PLAN_SPEC-104 y PLAN_SPEC-106 (plantillas), docs/plans/PLAN_SPEC-107_limite_de_tasa_proveedor.md
- Incluye/Excluye verificado: incluye el plan, su fila en 00-INDEX.md y el registro de decisiones; excluye implementar y las enmiendas a specs (subfase 4b)
- Validaciones aplicadas: sin [NEEDS CLARIFICATION] abiertos en el plan, solo la raya larga de los titulos como caracter no ASCII, sin emoticones
- SSOT afectado: docs/plans/PLAN_SPEC-107_limite_de_tasa_proveedor.md (nuevo), 00-INDEX.md
- Derivados a revisar: SPEC-107 (enmiendas H1 a H5 en 4b), SPEC-104 FR-007/FR-011/FR-015, SPEC-106 FR-005
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: el camino winpty de los runners no se puede probar sin terminal (verificacion manual en la fase 6); el 429 de Azure con `insufficient_quota` puede esperar hasta 195 s por caso
```

### 2026-11-27 (cont. 2) — SPEC-107 iter 2: matriz de proporcionalidad y cierre de clarificaciones

- Revision externa de la spec contrastada con el entorno instalado (litellm 1.108.5,
  openai 3.57.0, httpx 0.28.1). Verificado en el repo: `litellm_response_headers`
  existe y `exc.response.headers` no sirve; la regla "Request too large" de LiteLLM
  (`exception_mapping_utils.py`); `reflection` sin umbral de `infraestructura`;
  `snapshot()` de `FailureTracker`; orden de sonda y contador en
  `universal_optimizer.py`. No verificado por mi lado: el contenido de las cabeceras
  por proveedor y el cuerpo de `insufficient_quota` (SC-002 y SC-004 los fijan con
  `httpx` interceptado).
- Cambios: matriz de proporcionalidad (0 s perdidos en fallas permanentes); espera con
  cabecera sin jitter hacia abajo y lectura por `litellm_response_headers`; 429 no
  transitorios sin espera (`Retry-After` > tope, `insufficient_quota`, "request too
  large"), que reemplazan las opciones (a), (b) y (c) de FR-011 de la iteracion 1;
  `failures.rate_limit_waits` en `run.json`; `EXIT_RATE_LIMIT = 75` con regla de
  causa dominante que cubre `reflection` (clave `total`); aviso `INFO` visible y con
  modelo; cooldown compartido por rol con `num_threads > 1`; sonda de conexion y
  `seed_protocol.py::run_seeds` dentro del alcance.
- Decision tomada por defecto, a confirmar: el cooldown compartido entre hilos
  (FR-007) se incluye, por el objetivo de minimizar tiempo; si se descarta, se
  elimina FR-007 y SC-007.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-107-limite-de-tasa-proveedor.md (iter 1), shared/llm/failures.py, shared/llm/call.py, gepa_standalone/universal_optimizer.py, dspy_gepa_poc/reflexio_declarativa.py, shared/utils/seed_protocol.py, tests/test_lib_contracts.py, litellm 1.108.5 instalado
- Incluye/Excluye verificado: incluye la spec y el registro; excluye implementar, el plan de fases y las enmiendas a SPEC-104, SPEC-106 y docs (quedan listadas en la spec)
- Validaciones aplicadas: sin `[NEEDS CLARIFICATION]` abiertos, sin emoticones, verificacion puntual de las afirmaciones empiricas contra el codigo instalado
- SSOT afectado: specs/SPEC-107-limite-de-tasa-proveedor.md (iter 2), specs/SPECS_REGISTRY.md
- Derivados a revisar: SPEC-104 (FR-007, FR-011, FR-015), SPEC-106 (FR-005), docs/GEPA_MANEJO_ERRORES.md, docs/LLM_CONFIG.md, docs/METADATA_REPRODUCIBILIDAD.md, tests listados en la spec
- Deuda arrastrada: ninguna nueva
- Riesgos/reservas: cabeceras por proveedor e `insufficient_quota` no verificados por mi; FR-007 incluido por defecto
```

### 2026-11-27 (cont.) — SPEC-107 (limite de tasa, draft) y renumeracion de la spec de costo a SPEC-108

- Origen: dos corridas de un batch abortaron por 429 de Azure (`gpt-4.1-mini`, eastus,
  limite de tokens por minuto). SPEC-104 FR-011 reintenta el 429 con la espera generica
  de 1, 2 y 4 s (7 s en total), insuficiente para un limite por minuto.
- SPEC-107-limite-de-tasa-proveedor (draft, iter 1): presupuesto propio para el 429,
  espera por `Retry-After` o backoff con tope, aviso `INFO`, sin fallback de modelo,
  codigo de salida propio y `BATCH_COOLDOWN` en los runners batch. Iteracion 1 con
  cuatro `[NEEDS CLARIFICATION]` (cabecera accesible, campo de `run.json`, codigo de
  salida y 413 generico), cerrados en la iteracion 2 (entrada siguiente).
- Renumeracion: la spec de costo real por combinacion de roles pasa de SPEC-107 a
  SPEC-108 (archivo, registro, SPEC-106, su plan y las entradas previas de este log).
  El numero 107 queda para la espera ante limite de tasa por ser el siguiente en la
  secuencia de capacidades de infraestructura de llamada (104, 105, 106).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-104-fallas-tecnicas-justas.md (FR-011, FR-007, FR-015, tabla de reglas), shared/llm/call.py, shared/llm/failures.py, docs/SDD_PROTOCOLO.md, specs/SPECS_REGISTRY.md
- Incluye/Excluye verificado: incluye la spec nueva, su registro y la renumeracion; excluye implementar (sin plan de fases ni codigo aun)
- Validaciones aplicadas: grep sin referencias restantes a SPEC-107 como spec de costo, sin emoticones
- SSOT afectado: specs/SPEC-107-limite-de-tasa-proveedor.md (nueva), specs/SPEC-108-costo-real-por-resolucion.md (renumerada), specs/SPECS_REGISTRY.md, specs/SPEC-106-roles-intercambiables.md, docs/plans/PLAN_SPEC-106_roles_intercambiables.md
- Derivados a revisar: SPEC-104 FR-007 (enmienda del aviso INFO) al aprobar SPEC-107; tres tests que esperan 1 + DEFAULT_INFRA_RETRIES para el 429
- Deuda arrastrada: ninguna nueva (los NEEDS CLARIFICATION viven en la spec)
- Riesgos/reservas: la accesibilidad de `Retry-After` en LiteLLM 1.108.5 no esta verificada
```

### 2026-11-27 — Cierre de SPEC-106 (roles intercambiables)

- Fases 1 a 6 implementadas por sesiones `-p` supervisadas y fase 7 con API real
  en sesion interactiva (plan `docs/plans/PLAN_SPEC-106_roles_intercambiables.md`,
  base `8aa6ff7`). Conexion por rol con proveedor ancla y sin fuga de credenciales
  entre proveedores (FR-001 a FR-003), modelo sin default (D12), juez como rol con
  bucket `judge` y costo por rol (FR-004), sonda por el punto de llamada comun con
  clasificacion de SPEC-104 (FR-005), proveedor y host por rol en `run.json`,
  columna `Modelo Juez` y terna de comparabilidad (FR-006), log de endpoint por rol
  (FR-007), `check_deployments` por rol (FR-008) y docs (FR-009).
- Revision integral sin red (fase 6): sin hallazgos altos. Corregidos con test RED
  previo R1 (migracion sin `run.json` consulta el snapshot), R2 (juez heredado sin
  sonda propia y con mensajes del profesor; aclaracion de FR-004), R3 y R5
  (`from_env` rechaza overrides de conexion; fuera `validate_llm_connection`).
- Fase 7 con API real (estudiante `azure/gpt-4.1-mini`, profesor
  `anthropic/claude-sonnet-5-5`, juez propio Claude en RAG): SC-001 cumplido en los
  dos subproyectos (endpoint distinto por rol en log y `run.json`, uso por bucket
  de los roles) y SC-002 cumplido sin red sobre las filas resultantes (solo se
  comparan entre si). Dos hallazgos corregidos en sesion interactiva: R8
  (`check_deployments` no veia el juez definido solo en `--env-file`) y R9 (la
  migracion contaba los snapshots DSPy como "sin saber si son RAG"). Ademas
  `tests/conftest.py` aisla los tests del `.env` real del desarrollador
  (`7b7ad1c`).
- Enmiendas anotadas en las specs que SPEC-106 modifica: SPEC-100 FR-007, FR-008 y
  FR-009 (segunda excepcion al CSV congelado y terna), SPEC-101 FR-002 (terna) y
  SPEC-103 FR-007 (`LLM_API_BASE_<ROL>` explicito en `anthropic/`). Cierra el
  derivado pendiente de la entrada 2026-11-26 (cont. 5).
- D-028 y D-029 revisadas: siguen abiertas (ver tabla). Deuda nueva sin corregir en
  SPEC-106: D-030 (R4), D-031 (R6), D-032 (R7) y D-033 (`variable` en
  `infraestructura`).
- SPEC-106 pasa a `active` (iteracion 2, spec y registro); Coverage mapping sin
  filas pendientes. Costo de la fase 7: 0,47 USD.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-106-roles-intercambiables.md, docs/plans/PLAN_SPEC-106_roles_intercambiables.md (tabla de fases, Hallazgos, Verificacion real, Proxima sesion), specs/SPECS_REGISTRY.md, specs/SPEC-100-veredicto-senal-ruido.md (FR-007 a FR-009), specs/SPEC-101-triaje-casos-nseeds.md (FR-002), specs/SPEC-103-proveedor-anthropic.md (FR-007), historial/sdd.md (D-028, D-029 y derivados de 2026-11-26 cont. 5)
- Incluye/Excluye verificado: incluye estado de la spec, Coverage mapping, enmiendas en specs relacionadas, revision de D-028/D-029 y registro de la deuda nueva; excluye corregir R4, R6, R7 y `variable` en `infraestructura` (decision del usuario, 2026-11-27) y la evaluacion economica (SPEC-108)
- Validaciones aplicadas: todas las subfases `hecho` con hash, ./shared/utils/ci_local.sh verde en el Cierre (2636 passed, cobertura 98%), SC-001 y SC-002 con API real (fase 7), sin emoticones
- SSOT afectado: specs/SPEC-106-roles-intercambiables.md (active, it. 2), specs/SPECS_REGISTRY.md, specs/SPEC-100-veredicto-senal-ruido.md, specs/SPEC-101-triaje-casos-nseeds.md, specs/SPEC-103-proveedor-anthropic.md, docs/plans/PLAN_SPEC-106_roles_intercambiables.md (cerrado), historial/sdd.md
- Derivados a revisar: SPEC-108 (costo por combinacion de roles, draft) puede apoyarse en el bucket `judge` y el costo por rol de FR-004
- Deuda arrastrada: D-028 y D-029 siguen abiertas; nuevas D-030, D-031, D-032 y D-033 (abiertas)
- Riesgos/reservas: la terna de comparabilidad usa la cadena cruda del modelo, asi que las filas con profesor Claude no tienen referencia previa (N=1 por caso tras la fase 7); el primer lote de referencia con Claude que varie effort o thinking requiere cerrar D-028
```

### 2026-11-26 (cont. 5) — SPEC-106 iter 2 y SPEC-108 (draft) separada

- Origen: revision de SPEC-106 iter 1, contrastada con el codigo. Hallazgos
  confirmados: el juez comparte bucket con el profesor (`usage.py`), el
  `LLM_API_KEY` global se hereda a cualquier rol (fuga de clave de Azure hacia
  Anthropic), `apply_constraints` quita todo `api_base` de `anthropic/`, la sonda
  de conexion clasifica por subcadenas del mensaje, y `eval_repeats` infla k
  veces un costo por resolucion sin normalizar. La premisa del NEEDS
  CLARIFICATION de FR-006 (que `normalize_model` iguala `azure/` y `openai/` en
  comparabilidad) era falsa.
- SPEC-106 iter 2: regla de proveedor ancla (FR-003) para clave, endpoint y
  version, y cierra los dos NEEDS CLARIFICATION. Juez con bucket propio y
  construido/validado en el Step 2 (FR-004). Sonda por el punto de llamada comun
  con clasificacion de SPEC-104 y sin `run.json` al arrancar (FR-005). Columna
  `Modelo Juez` y terna de comparabilidad, que enmiendan SPEC-100 FR-007/FR-008 y
  SPEC-101 FR-002 (FR-006). Log de endpoint por rol (FR-007).
  `check_deployments.py` por rol (FR-008).
- SPEC-108 (draft, nueva): FR-007/FR-008 de la iter 1 de SPEC-106 (costo por
  fase, costo por resolucion con metricas continuas y k, ROI sin mezclar medido
  con estimado). Quedan 2 NEEDS CLARIFICATION (persistencia en CSV vs `run.json`;
  ROI de produccion medido).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-106-roles-intercambiables.md (iter 1), specs/SPEC-100-veredicto-senal-ruido.md (FR-007..FR-009), specs/SPEC-101-triaje-casos-nseeds.md (FR-002), specs/SPEC-103-proveedor-anthropic.md (Decisiones), specs/SPECS_REGISTRY.md, docs/SDD_PROTOCOLO.md, shared/llm/usage.py, shared/llm/config.py, shared/utils/seed_protocol.py, gepa_standalone/universal_optimizer.py, gepa_standalone/adapters/simple_rag_adapter.py, dspy_gepa_poc/reflexio_declarativa.py
- Incluye/Excluye verificado: incluye redaccion de specs y registro; excluye implementacion
- Validaciones aplicadas: hallazgos de la revision contrastados en el codigo, referencias externas a numeros de FR de SPEC-106 preservadas (FR-003, FR-004), sin emoticones
- SSOT afectado: specs/SPEC-106-roles-intercambiables.md, specs/SPEC-108-costo-real-por-resolucion.md, specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: al implementar SPEC-106, anotar las enmiendas en SPEC-100 FR-007/FR-009 ("unica excepcion"), FR-008 y SPEC-101 FR-002, y en SPEC-103 FR-007 y docs/LLM_CONFIG.md (api_base por rol en anthropic/)
- Deuda arrastrada: D-028 (precondicion de SC-002 de SPEC-106) y D-029 siguen abiertas
- Riesgos/reservas: la regla de ancla toma el proveedor de `task`; una corrida sin rol task (no existe hoy) necesitaria otra ancla
```

### 2026-11-26 (cont. 4) — Ultimo NEEDS CLARIFICATION de SPEC-103 a deuda D-029; SPEC-106 depende de SPEC-105

- El marcador de "Decisiones" de SPEC-103 juntaba dos preguntas que no son de
  SPEC-106 (su Alcance excluye parametros de un proveedor concreto): (a)
  `run_inference.py` reconstruye la configuracion desde el `.env` vigente y no
  desde `run.json` (hueco real, cualquier proveedor); (b) si `models:` del YAML
  puede sobreescribir effort/thinking (decision de diseno, sin pedido). Pasan a
  D-029. SPEC-103 queda sin marcadores abiertos.
- Correccion del commit anterior (`025f8f2`): el bullet nuevo de `api_base` se
  inserto antes del marcador, que quedo colgado de el. Ahora el texto de D-029
  cierra el bullet de effort/razonamiento.
- SPEC-106 (draft): declara `Depende de: [[SPEC-105-punto-llamada-desacoplado]]`
  (derivado pendiente desde 2026-11-25) y enlaza D-028 y D-029 en su Alcance
  para revisarlas al implementarla.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-103-proveedor-anthropic.md (Decisiones), specs/SPEC-106-roles-intercambiables.md (Alcance), dspy_gepa_poc/run_inference.py
- Incluye/Excluye verificado: incluye mover el marcador a deuda, la dependencia de SPEC-106 y el enlace a D-028/D-029; excluye implementar D-029
- Validaciones aplicadas: grep sin `NEEDS CLARIFICATION` en SPEC-103, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-103-proveedor-anthropic.md, specs/SPEC-106-roles-intercambiables.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: nueva D-029 (abierta); D-028 sigue abierta
- Riesgos/reservas: D-029 (a) hoy puede hacer que una inferencia corra con otra configuracion sin aviso si el `.env` cambio desde la optimizacion
```

### 2026-11-26 (cont. 3) — SPEC-103 iter 4: dos NEEDS CLARIFICATION resueltos

- Origen: auditoria de estado de specs. SPEC-103 tenia 3 marcadores abiertos.
- `api_base` propio para Anthropic: no era una ambiguedad sino una decision ya
  tomada (sin override en SPEC-103; mecanismo en SPEC-106). Pasa a "Decisiones".
  La pregunta abierta real queda solo en SPEC-106 FR-003.
- Comparabilidad sin effort/thinking: hueco real, sin impacto hoy (2 corridas
  Claude en los CSV). El marcador citaba D-018 (a), que se cerro sin cubrirlo.
  Pasa a deuda D-028; la advertencia de `docs/PROTOCOLO_N_SEEDS.md` la enlaza.
- Queda abierto el marcador de "Decisiones" (`models:` del YAML y
  `run_inference.py` desde `run.json`), pendiente de decidir si va a SPEC-106 o
  a deuda.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-103-proveedor-anthropic.md, specs/SPEC-106-roles-intercambiables.md (Alcance, FR-001, FR-003), specs/SPEC-100-veredicto-senal-ruido.md (FR-008, FR-009), docs/PROTOCOLO_N_SEEDS.md, docs/SDD_PROTOCOLO.md
- Incluye/Excluye verificado: incluye FR-007 y FR-012 de SPEC-103 y la deuda D-028; excluye implementar el filtro por effort/thinking y el marcador de `models:`
- Validaciones aplicadas: corridas Claude contadas en ambos metricas_optimizacion.csv (2), ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-103-proveedor-anthropic.md, specs/SPECS_REGISTRY.md, docs/PROTOCOLO_N_SEEDS.md, historial/sdd.md
- Derivados a revisar: SPEC-106 Depende de: [[SPEC-105-punto-llamada-desacoplado]] (sigue pendiente)
- Deuda arrastrada: nueva D-028 (abierta); D-026 y D-027 siguen abiertas
- Riesgos/reservas: D-028 debe cerrarse antes del primer lote de referencia con Claude
```

### 2026-11-26 (cont. 2) — SPEC-104 iter 4: reglas de capa 1 alineadas con SPEC-105

- Origen: auditoria de estado de specs. SPEC-104 conservaba texto normativo de
  antes de SPEC-105: verificacion solo contra `dspy==3.2.1`, un MUST para el
  `ContextWindowExceededError` con que dspy 3.2.1 envolvia la excepcion de
  LiteLLM, y la deteccion ubicada en `CheckedLM._process_lm_response` (la clase
  ya no existe).
- Cambio (solo texto, sin cambio de comportamiento): la regla 1 nombra solo las
  clases de LiteLLM; la nota de dspy 3.2.1 pasa a un MUST general (clasificar la
  excepcion cruda en el punto de llamada; si llega envuelta, recorrer `__cause__`
  con `root_exception`), con el caso de 3.2.1 como antecedente; la capa 2 se
  ubica en `shared/llm/call.py::checked_response`; se agrega la re-verificacion
  sobre dspy 3.5.0 / gepa 0.1.4 (SPEC-105 SC-004). Registro: iteracion 4.
- Verificado contra el codigo: `shared/llm/failures.py::root_exception` (usado en
  `classify_exception` y `call.py`) y
  `tests/test_failures.py::test_checked_lm_context_window_is_entrada_with_litellm_cause`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-104-fallas-tecnicas-justas.md, specs/SPEC-105-punto-llamada-desacoplado.md (FR-002, FR-003, SC-004), shared/llm/failures.py, shared/llm/dspy_lm.py, shared/llm/call.py
- Incluye/Excluye verificado: incluye las reglas de deteccion de la capa 1 y la ubicacion de la capa 2; excluye la seccion "Contexto (estado al 2026-11-23)" y los escenarios, que describen el problema de origen y quedan como historia, y los planes en docs/plans
- Validaciones aplicadas: grep sin `CheckedLM` ni `_process_lm_response` normativos en SPEC-104, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-104-fallas-tecnicas-justas.md, specs/SPECS_REGISTRY.md
- Derivados a revisar: SPEC-106 deberia declarar Depende de: [[SPEC-105-punto-llamada-desacoplado]] (pendiente desde 2026-11-25)
- Deuda arrastrada: sin cambios (D-026 y D-027 siguen abiertas)
- Riesgos/reservas: ninguno; sin cambio de requisitos ni de codigo
```

### 2026-11-26 (cont.) — Chequeo de dependencias en el pipeline (check_env_deps)

- Origen: el CI de GitHub fallo con 11 errores de coleccion tras `9769795`. Causa
  real en `8d0a37c`: dspy 3.5.0 movio `tenacity` a su extra `litellm`; el `.venv`
  local la conservaba de dspy 3.2.1 y `ci_local.sh` pasaba. Fix puntual en
  `961cf40` (`tenacity==9.2.1`).
- Mecanismo para que no se repita: `shared/utils/check_env_deps.py`, primer paso
  de `ci_local.sh` y paso del job de tests del CI. Falla ante pin desalineado,
  transitiva faltante o fuera de rango, import del repo no instalado por
  `requirements.txt` (aunque llegue por una herramienta del pipeline) y paquete
  huerfano. Offline (metadatos instalados), sin dependencias nuevas (`packaging`).
- Verificado contra el caso real: con el `requirements.txt` previo a `961cf40`
  reporta el import de `tenacity` y el huerfano. Encontro ademas 3 huerfanos de
  dspy 3.2.1 en el `.venv` (`asyncer`, `typeguard`, `xxhash`), desinstalados (la
  suite completa ya pasaba sin ellos en un venv limpio).

```
[SDD-Check]
- Spec/doc leido: docs/DEVELOPMENT.md (pipeline local), shared/utils/ci_local.sh, .github/workflows/ci.yml, metadatos de dspy 3.5.0 y litellm 1.108.5
- Incluye/Excluye verificado: incluye el chequeo, su integracion en ci_local.sh y CI, tests y docs; excluye lockfile (`uv pip compile`) y cambiar como se instala el CI
- Validaciones aplicadas: tests/test_check_env_deps.py (20), chequeo contra el requirements previo al fix (rojo), venv limpio con uv (alineado, tests verdes), ./shared/utils/ci_local.sh verde (2455 tests, cov 98,35%), sin emoticones
- SSOT afectado: docs/DEVELOPMENT.md (paso de dependencias), docs/LECCIONES_APRENDIDAS.md (seccion 10), historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-026 y D-027 siguen abiertas
- Riesgos/reservas: no es una capacidad del producto sino del pipeline, por eso no tiene spec en SPECS_REGISTRY. Los pins transitivos siguen sin fijar (sin lockfile): una version nueva de una transitiva puede cambiar el CI sin cambiar requirements.txt; el chequeo detecta desalineacion local, no deriva del indice. Un import dentro de un `try/except ImportError` se trata como obligatorio
```

### 2026-11-26 — SPEC-105 cerrada: contratos con mutacion simulada (SC-006), spec active

- Inventario de las superficies publicas de `dspy`, `gepa` y `litellm` que usa el
  codigo de produccion (`tests/test_lib_contracts.py::SURFACES`, 30): `dspy.LM`
  con engine, contrato `complete(Request) -> Response`, regla de identidad de
  `dspy.LMError`, pistas de capacidad, tipos y `Config` de `dspy.lm15`,
  excepciones, `dspy.GEPA` (parametros, proposer, callbacks, resultado),
  `ChainOfThought(rationale_field_type)`, `ChatAdapter`/`JSONAdapter` y su
  fallback, `dspy.context`, `Evaluate`, `named_predictors`, `LabeledFewShot`;
  `gepa.optimize`, `ProposalFn`, `on_proposal_start`, `EvaluationBatch`,
  `GEPAAdapter`, `GEPAResult`; `litellm.completion`, sus excepciones y respuesta
  200, `supports_*` / `get_supported_openai_params`, `drop_params`.
- Contratos nuevos donde faltaban (FR-007): `TestDspyContracts`,
  `TestGepaContracts`, `TestLitellmContracts`. Incluye el pendiente de
  `Evaluate` / `EvaluationBatch`. `test_lm15_config_fields_are_known` falla en CI
  ante un campo nuevo de `Config` (antes solo fallaba en la corrida, D-027).
- SC-006: `MUTATIONS` simula con `monkeypatch` 31 cambios incompatibles (al menos
  uno por superficie) y `test_contract_turns_red` exige que el contrato falle con
  la excepcion esperada. Los contratos que ya existian en otros modulos
  (`test_dspy_engine`, `test_single_call_point`, `test_reflection_guard`,
  `test_litellm_failure_mapping`) se invocan tal cual. Se verifico el mensaje de
  cada falla: todas fallan por el cambio simulado, ninguna por un efecto colateral.
- Ajuste: `test_dspy_gepa_rejects_unknown_parameters` pasa `reflection_lm`; sin
  el, un `dspy.GEPA` que ignorara parametros desconocidos fallaba igual por su
  assert de reflection LM y el test no distinguia el cambio.
- SPEC-105 pasa a `active` (spec y registro).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md (FR-005, FR-007, SC-005, SC-006, traza), specs/SPECS_REGISTRY.md, tests/test_lib_contracts.py, tests/test_dspy_engine.py, tests/test_single_call_point.py, tests/test_reflection_guard.py, tests/test_litellm_failure_mapping.py; codigo de dspy 3.5.0 (`clients/execution.py`, `clients/errors.py`, `clients/lm.py`, `lm15`, `teleprompt/gepa/gepa.py`) y gepa 0.1.4 (`core/adapter.py`, `core/result.py`, `core/callbacks.py`, `proposer/reflective_mutation`)
- Incluye/Excluye verificado: incluye inventario, contratos faltantes, mutaciones por superficie y cierre de SPEC-105; excluye cambios de codigo de produccion y ampliar D-027
- Validaciones aplicadas: 31 mutaciones rojas con motivo verificado, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md (estado active, traza FR-007 y SC-006), specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-026 y D-027 siguen abiertas
- Riesgos/reservas: las mutaciones simulan cambios plausibles, no todos los posibles; una superficie nueva que use el repo MUST sumarse a `SURFACES` con su mutacion (no hay deteccion automatica del uso de API publica nueva, solo de la privada, SC-005)
```

### 2026-11-25 (cont.) — D-018 (c2): regresion del transporte dspy 3.4.1 -> 3.5.0 (RUIDO), D-018 cerrada

- Diseno (OK del usuario): referencia = lote b2 de (c1) (`b3da61c`, dspy 3.4.1,
  5 filas del mismo dia con Azure `gpt-5.4-mini` / `gpt-5.4`), sin worktree.
  Tratamiento: `main` (b3, dspy 3.5.0 + `CheckedEngine`), N=5 en
  `CV Extraction v3` de `dspy_gepa_poc`. `gepa_standalone` fuera: entre b2 y b3
  no cambio y no importa dspy.
- Intento 1: las 5 corridas fallaron en el baseline con `UnsupportedFeatureError`
  (`Config.reasoning`) del engine, antes de llamar. Causa: dspy 3.5.0 cambia el
  campo `reasoning` de `ChainOfThought` de `str` a `dspy.Reasoning`; con un LM con
  `supports_reasoning` (gpt-5.x) lo quita del prompt y pide `reasoning_effort="low"`.
  Arreglo: `shared/llm/dspy_lm.py::chain_of_thought` (`rationale_field_type=str`)
  en `dynamic_factory.py`, guarda AST contra `dspy.ChainOfThought` suelto y golden
  de CoT generado con dspy 3.4.1 real (venv descartable), con y sin reasoning.
- Intento 2: aborto `configuracion` (Azure 400 `Missing required parameter:
  'response_format.json_schema'`) en el fallback a `JSONAdapter`. Causa: la forma
  canonica de lm15 se copiaba sin traducir. Arreglo: `chat_response_format`
  (mismo dict y orden de claves que LiteLLM armaba en 3.4.1) y golden del
  `response_format` generado con dspy 3.4.1 + litellm 1.108.5. Smoke real contra
  Azure (CoT/ChatAdapter y JSONAdapter) antes de relanzar.
- Intento 3: 5 corridas completas, 0 fallas tecnicas. Veredicto SPEC-100
  (`--cross-versions`): RUIDO. Rob 94,83 [93,3..97,5] vs 95,17 [93,3..97,5]
  (delta -0,33), Opt 96,53 vs 96,27, gap val-test +1,7, baseline 53,1 vs 54,9,
  costo 0,84 vs 0,83 USD. SC-002 de SPEC-105 cumplido.
- Las carpetas de run de los intentos 1 y 2 quedan en `results/runs` (ignoradas
  por git; sin filas en el CSV): evidencia de las fallas fuertes.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md (FR-012, SC-002, SC-008), docs/PROTOCOLO_N_SEEDS.md, historial/sdd.md (filas D-018, D-027); codigo de dspy 3.5.0 (`predict/chain_of_thought.py`, `adapters/types/reasoning.py`, `adapters/json_adapter.py`, `clients/requests.py`, `lm15/types.py`, `lm15/providers/openai_chat.py`) y dspy 3.4.1 (mismos)
- Incluye/Excluye verificado: incluye la regresion (c2) y los dos arreglos que destapo; excluye SPEC-106 y ampliar D-027
- Validaciones aplicadas: golden SC-008 ampliado (CoT y `response_format`, generados con dspy 3.4.1 real), smoke real contra Azure, ./shared/utils/ci_local.sh verde (2389 tests, cov 98,28%), veredicto SPEC-100 RUIDO, 0 fallas tecnicas en run.json
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md (iter 5: FR-012, SC-008, contexto, traza), specs/SPECS_REGISTRY.md, historial/sdd.md (D-018 cerrada, D-027), docs/LECCIONES_APRENDIDAS.md (seccion 10)
- Derivados a revisar: ninguno
- Deuda arrastrada: D-018 cerrada; D-026 y D-027 siguen abiertas
- Riesgos/reservas: N=5 en un solo caso de extraccion en techo (~95% de robustez): detecta regresiones grandes, no diferencias de 1-2 pts; sin caso de clasificacion ni de pipeline con dspy 3.5.0. Los dos huecos muestran que el golden de b3 cubria menos de lo que el repo usa: otro default de dspy no cubierto podria aparecer en configs con otros predictores o adapters
```

### 2026-11-25 (cont.) — D-018 (b3): engine propio + dspy 3.5.0 (SPEC-105 iter 4)

- `.venv` y `requirements.txt` en `dspy==3.5.0` (gepa 0.1.4, litellm 1.108.5,
  openai 3.57.0 sin cambio).
- `shared/llm/dspy_lm.py`: `CheckedEngine` (`complete(Request) -> Response`)
  sobre `checked_response`; `request_to_chat` traduce con los tipos publicos de
  `dspy.lm15` y rechaza lo que no sabe enviar; `chat_response` arma la
  `Response` de la respuesta sana; `dspy_visible` relanza las fallas del repo
  como `dspy.LMError` sin perder clase, atributos ni causa; `configure_dspy` fija
  `ChatAdapter`. `get_dspy_lm` devuelve `dspy.LM(engine=...)`: el engine lleva
  los kwargs de la config (dspy no recibe ni `temperature` ni credenciales).
- Entry points de `dspy_gepa_poc` (orquestadores, `run_inference`, scripts):
  `dspy.configure(lm=...)` -> `configure_dspy(...)`. Quitado el filtro del aviso
  de `BaseLM.forward` en `pyproject.toml`.
- Tests: re-anclados a `lm.engine` (rol, params) los que leian `CheckedLM`;
  `conftest.py` fija `ChatAdapter` (sesion). Nuevo `tests/test_dspy_engine.py`
  (contrato de engine y de excepciones de dspy 3.5, traduccion, fallas a traves
  de dspy con 1 llamada, golden de mensajes de tarea `ChatAdapter`/`JSONAdapter`
  contra dspy 3.4.1, entry points solo con `configure_dspy`). Verificado ademas
  a mano que sin `dspy_visible` la falla llega como `LMUnexpectedError`.

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md (FR-002, FR-009, NEEDS CLARIFICATION), specs/SPEC-104-fallas-tecnicas-justas.md, historial/sdd.md (fila D-018); codigo de dspy 3.5.0 (`clients/lm.py`, `execution.py`, `errors.py`, `requests.py`, `capabilities.py`, `engines/`, `adapters/`, `teleprompt/gepa/`, `lm15`) y de dspy 3.4.1 (adapters, `predict.py`, `gepa_utils.py`)
- Incluye/Excluye verificado: incluye (b3) engine + dspy 3.5.0 y el adapter fijado (FR-012); excluye (c2) regresion paga y SPEC-106
- Validaciones aplicadas: pipeline local completo (lint + security + tests, cobertura); golden de prompt de tarea contra el codigo real de dspy 3.4.1; prueba manual de la conversion de excepciones de dspy 3.5
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md (iter 4: FR-002, FR-009, FR-012, SC-008, contexto corregido), specs/SPECS_REGISTRY.md, historial/sdd.md (D-018), docs/LECCIONES_APRENDIDAS.md (seccion 10), docs/LLM_CONFIG.md, docs/GEPA_MANEJO_ERRORES.md, specs/SPEC-104-fallas-tecnicas-justas.md (derivados), requirements.txt, pyproject.toml
- Derivados a revisar: ninguno
- Deuda arrastrada: D-018 avanza ((a), (b1), (b2), (c1), (b3) hechos; sigue (c2)); D-026 sigue abierta (el adapter de FR-012 entra en el mismo criterio si se cambia); nueva D-027 (traduccion del engine solo texto)
- Riesgos/reservas: alcance de la traduccion propia (solo texto) en D-027; `dspy_visible` depende de que dspy 3.5 siga dejando pasar `dspy.LMError` por identidad (contrato en `TestDspyEngineContract`). Sin regresion de scores todavia: es (c2)
```

### 2026-11-25 (cont.) — D-018 (c1): regresion del optimizador dspy 3.2.1 -> 3.4.1 (RUIDO)

- Diseno (OK del usuario a 20 corridas pagas con Azure `gpt-5.4-mini` / `gpt-5.4`):
  dos brazos el mismo dia y con los mismos modelos. Referencia: commit `06dc7e6`
  (b1) en un `git worktree` con `.venv` propio (dspy 3.2.1, gepa 0.0.27, mismo
  litellm/openai/httpx). Tratamiento: `b3da61c` (b2). Casos: `CV Extraction v3`
  en `dspy_gepa_poc` (`dynamic_cv_extraction_v3.yaml`) y `gepa_standalone`
  (`cv_extraction_v3.yaml`), presupuesto 40, N=5 por brazo. Modelos y clave
  inyectados por entorno solo en esos procesos (los `.env` no se tocaron).
- La historia del CSV no sirvio de referencia: sin versiones, de antes del fix de
  D-024 (cambia la metrica con feedback) y de antes de fijar litellm.
- Las filas de la referencia se anexaron a los CSV de `main` (con sus runs); el
  veredicto se calculo con `seed_protocol.report` sobre los dos lotes del dia
  (`--report-only` no separa lotes).
- Resultado: RUIDO en los dos casos; mismo baseline; 0 fallas tecnicas; costo y
  tokens algo menores con 3.4.1. La reflexion era identica por construccion
  (SPEC-105 FR-010), asi que lo medido es el motor de GEPA 0.1.4 mas el resto de
  dspy 3.4.1: no hay regresion detectable con N=5.

```
[SDD-Check]
- Spec/doc leido: docs/PROTOCOLO_N_SEEDS.md, specs/SPEC-100-veredicto-senal-ruido.md (FR-009), specs/SPEC-105-punto-llamada-desacoplado.md, historial/sdd.md (fila D-018)
- Incluye/Excluye verificado: incluye la regresion (c1) en dos casos con A/B del mismo dia; excluye (b3) engine propio + dspy 3.5 y (c2)
- Validaciones aplicadas: veredicto SPEC-100 por caso (RUIDO/RUIDO), baseline, gap val-test, fallas tecnicas en run.json, costo y tokens por brazo; sin cambios de codigo
- SSOT afectado: historial/sdd.md (D-018)
- Derivados a revisar: ninguno
- Deuda arrastrada: D-018 avanza ((a), (b1), (b2), (c1) hechos; siguen (b3) y (c2)); D-026 sigue abierta
- Riesgos/reservas: N=5 y dos casos de extraccion en techo (~96-98% de robustez) detectan regresiones grandes, no diferencias de 1-2 pts; sin caso de clasificacion ni de pipeline. La regresion del transporte (SC-002 de SPEC-105) es (c2), con dspy 3.5
```

### 2026-11-25 (cont.) — D-018 (b2): dspy 3.4.1 + gepa 0.1.4 y reflexion propia (SPEC-105 iter 3)

- `.venv` y `requirements.txt` en `dspy==3.4.1` y `gepa==0.1.4` (exacto, FR-008).
- Fuera lo que en 3.4.1 sobra y usaba privados: `_SafeJSONAdapter`,
  `_SafeChatAdapter`, `_safe_adapter` y el filtro del aviso "Failed to use
  structured output format" (`dspy_gepa_poc/call_failures.py`); y el corte del
  fallback de adapters en `CheckedLM` (`DspyLLMCallFailure`,
  `DspyEmptyResponseError`): desde 3.4 el fallback salta solo con
  `AdapterParseError`, y `dspy.ReAct` habria truncado la trayectoria ante
  cualquier falla disfrazada de ventana excedida.
- Hallazgo 1: dspy 3.4.1 reemplaza el prompt de reflexion por defecto de
  `dspy.GEPA` por `InstructionProposer` (`@experimental`, `dspy.Predict` +
  `JSONAdapter`, otro texto): todas las propuestas abortaban como
  `sin_bloque_instruccion`. Hallazgo 2: GEPA 0.1.4 reintenta una vez la reflexion
  fallida (`_propose_texts_batch_safe`): doble llamada y doble falla por
  iteracion, en los dos subproyectos.
- Decision del usuario (pedida como "la mejor arquitectura a futuro, no la ruta
  corta"): la reflexion es del repo. `shared/llm/reflection.py::ReflectionProposer`
  (plantilla, renderizado, extractor, guard de SPEC-104 FR-005) se conecta por
  `instruction_proposer` en `dspy.GEPA` y `custom_candidate_proposer` en
  `gepa.optimize`, y es el callback `on_proposal_start`. Los LM de reflexion
  quedan como transporte puro (sin guard). La plantilla es byte a byte la de
  GEPA 0.0.27 / dspy 3.2.1: golden generado con el codigo real del wheel
  0.0.27 (`tests/fixtures/reflection_prompt_gepa_0_0_27.json`). El dataset
  reflexivo que arma `DspyAdapter` para un proposer propio es el mismo que en
  3.2.1 (diff de `make_reflective_dataset` revisado; el repo no usa
  `dspy.Type`/`History`).
- El guard relanza la falla de la iteracion ya fallida sin llamar ni registrar
  (FR-011): se mantienen el costo y los conteos de SPEC-104.
- `GEPAOptimizer` construye `dspy.GEPA` sin filtro por firma ni fallback por
  `TypeError` (degradaban en silencio): un parametro que desaparece falla en CI.
- Tests: `tests/test_reflection_prompt.py` (SC-007), `tests/test_lib_contracts.py`
  (SC-005 por AST, contratos de parametros de `dspy.GEPA`/`gepa.optimize` y
  `ProposalFn`), `test_adapter_fallback_only_on_parse_error` (contrato del
  fallback); re-anclados los que documentaban dspy 3.2.1 (fuera
  `test_retry_counts_dspy_lm_default`: en 3.4.1 `dspy.LM` ni pasa por el
  transporte interceptado y entrega `LM*Error` de `lm15`; fuera
  `test_guard_plain_lm_evaluates_empty_candidate`: la evidencia pasa al test del
  extractor). Helper `repo_dspy_gepa` en `tests/conftest.py`. La
  `DeprecationWarning` de `BaseLM.forward` se filtra en `pyproject.toml`
  (esperada hasta b3).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-104-fallas-tecnicas-justas.md (FR-005, FR-007, FR-011, SC-009), historial/sdd.md (fila D-018); codigo de dspy 3.4.1 (`json_adapter`, `chat_adapter`, `gepa.py`, `gepa_utils.py`, `instruction_proposal.py`), gepa 0.1.4 (`api.py`, `reflective_mutation.py`, `reflection_lm.py`, `instruction_proposal.py`) y wheels de dspy 3.2.1 / gepa 0.0.27
- Incluye/Excluye verificado: incluye upgrade a 3.4.1/0.1.4, quitar `_Safe*` y el corte, reflexion propia (FR-010), corte del reintento (FR-011), tests de SC-005/SC-007 y contratos parciales de FR-007; excluye engine de 3.5 (b3), regresion con corridas pagas (c1) y contratos de `Evaluate`/`EvaluationBatch`
- Validaciones aplicadas: ./shared/utils/ci_local.sh completo en verde (ruff, bandit, pip-audit, 2353 tests, cobertura 98%) sobre dspy 3.4.1 + gepa 0.1.4; golden del prompt contra el codigo real de gepa 0.0.27
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md (iter 3: FR-010, FR-011, SC-007), specs/SPECS_REGISTRY.md, specs/SPEC-104-fallas-tecnicas-justas.md (derivado de FR-005), historial/sdd.md (D-018, D-026), docs/LECCIONES_APRENDIDAS.md (seccion 10), docs/GEPA_DOCUMENTACION.md, docs/YAML_CONFIG_REFERENCE.md, requirements.txt, pyproject.toml
- Derivados a revisar: corridas reales de los dos orquestadores sobre 3.4.1 (solo e2e simulados); `docs/LLM_CONFIG.md` tiene un arbol de `shared/llm/` desactualizado desde antes de este cambio
- Deuda arrastrada: D-018 avanza ((a), (b1) y (b2) hechos; siguen (c1), (b3), (c2)); nueva D-026 (prompt de reflexion como variable de experimento)
- Riesgos/reservas: la regresion (c1) mide junto el motor de GEPA 0.1.4 y el resto de dspy 3.4.1 (adapters, evaluacion), no solo GEPA; la reflexion es identica por construccion. `CheckedLM` corre como plugin legacy deprecado: dspy 3.5 lo rompe (b3)
```

### 2026-11-25 (cont.) — D-018 (b1): punto de llamada propio sobre dspy 3.2.1 (SPEC-105 iter 2)

- Intento de (b1) original (dspy 3.4.1 + gepa 0.1.4 con ajustes minimos):
  descartado. 3.4.1 ya rompe la capa de LM que usaba `CheckedLM` (ver fila
  D-018); revertido sin commit.
- `CheckedLM` reescrito como `dspy.BaseLM` cuyo `forward` llama a
  `shared.llm.call.checked_response`, el punto unico que tambien usa
  `gepa_standalone` (`checked_completion*` pasa a delegar en el). Sin overrides
  de privados de dspy; mismas propiedades `supports_*` via LiteLLM publico.
- Uso de tokens y `finish_reason` del baseline salen del punto de llamada
  (SPEC-105 FR-004): fuera `record_dspy_history`, `_HistoryRecorder` y el aviso
  por tope de `dspy.LM.history`; el orquestador reinicia el tracker en
  `setup_models`.
- `cache: true` falla al armar el LM de DSPy (FR-009 nuevo); decision del
  usuario: la cache vuelve sola con el engine de dspy 3.5. Ningun config la usaba.
- Tests: los fakes parchean `litellm.completion` (helper
  `patch_litellm_completion` en `tests/conftest.py`) en vez del interno
  `dspy.clients.lm.litellm_completion`; el fixture autouse reinicia tambien el
  tracker de uso. Los e2e de los orquestadores (SC-006 y SC-005 de SPEC-104)
  pasan sin cambios.
- Prueba contra dspy 3.4.1 (sin commit): los tests de transporte del LM nuevo
  pasan; lo que falla es propio del paso (b2) (listado en la fila D-018).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-104-fallas-tecnicas-justas.md (FR-004, FR-011, SC-009), historial/sdd.md (fila D-018), docs/LLM_CONFIG.md; codigo de dspy 3.2.1 (`BaseLM`, `LM.forward`) y 3.4.1 (`execution.py`, `LegacyEngine`, `error_boundary`, adapters)
- Incluye/Excluye verificado: incluye conector `BaseLM` sobre el punto de llamada, uso/finish_reason en el punto de llamada, rechazo de cache; excluye subir a 3.4.1, quitar `_Safe*`, tests de contrato (FR-007), test de imports privados (SC-005) y engine de 3.5 (FR-002 final)
- Validaciones aplicadas: ./shared/utils/ci_local.sh completo en verde (ruff, bandit, pip-audit, 2379 tests, cobertura 98%) sobre dspy 3.2.1; prueba informal sobre 3.4.1
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md (iter 2, FR-009), specs/SPECS_REGISTRY.md, historial/sdd.md (D-018), docs/LLM_CONFIG.md (`LLM_CACHE`), docs/YAML_CONFIG_REFERENCE.md, docs/DSPY_DOCUMENTACION.md, docs/LECCIONES_APRENDIDAS.md
- Derivados a revisar: `docs/YAML_CONFIG_REFERENCE.md` tenia `models.cache` de `gepa_standalone` descrito como cache de la reflexion; nunca tuvo efecto (corregido)
- Deuda arrastrada: D-018 avanza ((a) y (b1) hechos); sin deuda nueva
- Riesgos/reservas: SC-003 verificado solo con los e2e simulados (sin corrida real); el `User-Agent: DSPy/x` que agregaba dspy.LM ya no se envia (header, no body); un LM propio pierde `settings.usage_tracker` de DSPy (el repo no lo usa)
```

### 2026-11-25 (cont.) — D-018 replanteada: SPEC-105 (desacople) y renumeracion

- Renumeracion: la spec de roles intercambiables pasa de SPEC-105 a
  `SPEC-106-roles-intercambiables` (referencias actualizadas en specs, docs e
  historial). SPEC-105 queda para el desacople.
- Alta de `SPEC-105-punto-llamada-desacoplado` (draft): toda llamada al LLM por
  un punto propio; en DSPy via engine propio (`dspy.LM(engine=...)`), sin
  internos de dspy/gepa, con tests de contrato y versiones exactas. Su SC clave:
  el paso 3.4.1 -> 3.5.0 sin tocar codigo fuera del punto de llamada.
- Fila D-018 reescrita con el orden (a) hecho, (b1) 3.4.1, (c1) regresion del
  optimizador, (b2) SPEC-105, (b3) 3.5.0 + (c2), despues SPEC-106.
- `.venv` creado con `requirements.txt` actual (dspy 3.2.1): CI local verde.

```
[SDD-Check]
- Spec/doc leido: docs/SDD_PROTOCOLO.md (plantilla), specs/SPEC-104-fallas-tecnicas-justas.md, specs/SPECS_REGISTRY.md, historial/sdd.md (fila D-018); codigo de los wheels de dspy 3.2.1/3.4.1/3.5.0 y gepa 0.1.4
- Incluye/Excluye verificado: incluye spec draft, renumeracion y replanteo de D-018; excluye implementacion (b1 en adelante)
- Validaciones aplicadas: sin referencias a SPEC-105 viejas (grep), sin emoticones; sin cambios de codigo en este paso
- SSOT afectado: specs/SPEC-105-punto-llamada-desacoplado.md, specs/SPEC-106-roles-intercambiables.md, specs/SPECS_REGISTRY.md, historial/sdd.md, docs/LLM_CONFIG.md, docs/plans/PLAN_SPEC-103_proveedor_anthropic.md
- Derivados a revisar: SPEC-106 deberia declarar `Depende de: [[SPEC-105-...]]` al retomarla
- Deuda arrastrada: D-018 replanteada; sin deuda nueva
- Riesgos/reservas: dos [NEEDS CLARIFICATION] en SPEC-105 (except de `JSONAdapter` y camino de la reflexion en 3.5.0), a resolver en (b1)/(b2)
```

### 2026-11-25 (cont.) — D-018 (a): versiones de librerias en la comparabilidad de SPEC-100

- SPEC-100 iteracion 3, FR-009 / SC-006: `run.json` guarda `frameworks`
  (`dspy`, `gepa`, `litellm`, `openai`) y el CSV gana la columna
  `Versiones Librerias` (forma canonica `pkg=version`). `seed_protocol` excluye
  de la referencia las filas con otras versiones (`[WARN]`), conserva las legacy
  sin versiones (`[WARN]`, nunca inferidas) y `--cross-versions` las admite a
  proposito para la regresion de un upgrade.
- `migrate_metrics_csv` agrega la columna y la rellena desde `run.json`; se
  migraron los dos CSV locales (backup `.bak-20261125_*`): 599 + 680 filas, todas
  con versiones desconocidas (ningun `run.json` previo las tenia).
- D-018 (b): relevado el codigo de dspy 3.5.0 / gepa 0.1.4; en pausa por
  alcance (ver fila D-018).

```
[SDD-Check]
- Spec/doc leido: specs/SPEC-100-veredicto-senal-ruido.md, docs/PROTOCOLO_N_SEEDS.md, docs/METADATA_REPRODUCIBILIDAD.md, historial/sdd.md (fila D-018)
- Incluye/Excluye verificado: incluye registro de versiones (run.json + CSV), filtro y WARN en seed_protocol, `--cross-versions`, migracion del CSV; excluye el triaje (SPEC-101 sigue filtrando solo por modelos) y el upgrade (b)
- Validaciones aplicadas: tests nuevos (TestComparabilidadVersiones, TestFrameworkVersions, test_migrate_metrics_csv, columna en el logger) y SC-006 de SPEC-104 actualizado al campo nuevo; ./shared/utils/ci_local.sh verde; sin emoticones
- SSOT afectado: specs/SPEC-100-veredicto-senal-ruido.md, specs/SPECS_REGISTRY.md, docs/PROTOCOLO_N_SEEDS.md, docs/METADATA_REPRODUCIBILIDAD.md, docs/ANALISIS_UTILIDADES.md, historial/sdd.md
- Derivados a revisar: SPEC-101 (triaje) si se quiere que tambien iguale versiones
- Deuda arrastrada: D-018 avanza ((a) hecho, (b) en pausa); sin deuda nueva
- Riesgos/reservas: la referencia historica entera es "versiones desconocidas" y mezcla dspy 3.1.2 / 3.1.3 / 3.2.1 (pins de requirements.txt por fecha); para (c) conviene acotar a filas posteriores a 2026-05-17 o correr una referencia nueva con 3.2.1 antes del upgrade
```

### 2026-11-25 (cont.) — Cierre de D-011 (tests del modo pipeline)

- `tests/test_dspy_pipeline.py`: routing del modulo con predictores dobles (sin
  LLM), metrica condicional y validacion estructural del YAML.

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md, docs/YAML_CONFIG_REFERENCE.md (seccion Pipeline), docs/SDD_PROTOCOLO.md (rango reservado de specs)
- Incluye/Excluye verificado: incluye tests de modulo, metrica y validador; excluye spec retrospectiva (sin caso activo) y corrida real
- Validaciones aplicadas: 18 tests nuevos verdes, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-011 cerrada; sin deuda nueva
- Riesgos/reservas: ninguno (solo tests)
```

### 2026-11-25 (cont.) — Cierre de D-025 y D-020

- D-025 (quitar, decision del usuario): tipos heredados fuera del schema DSPy,
  seccion `adapter` rechazada en DSPy y removida de 31 configs, metodo sin
  llamadores eliminado en `gepa_standalone`. Docs: `YAML_CONFIG_REFERENCE.md`,
  `GUIA_CASO_USO_BASE_CONOCIMIENTO.md` (comentario de `.env` incorrecto) y plan
  `plan_implementacion_toma_requerimientos.md` (ejemplo YAML que ya no validaba).
- D-020 cerrada como aceptada.
- D-005 pospuesta por el usuario; D-006 sigue esperando el renombrado.

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md, docs/YAML_CONFIG_REFERENCE.md, specs/SPEC-103-proveedor-anthropic.md (FR-009, para D-020)
- Incluye/Excluye verificado: incluye limpieza de schema/config/codigo muerto y sus docs; excluye cambios en gepa_standalone fuera del metodo muerto y el renombrado D-005
- Validaciones aplicadas: tests nuevos (tipos heredados y `adapter` rechazados, todos los configs DSPy validan), ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: docs/YAML_CONFIG_REFERENCE.md, docs/GUIA_CASO_USO_BASE_CONOCIMIENTO.md, historial/sdd.md
- Derivados a revisar: docs/plans/plan_implementacion_toma_requerimientos.md
- Deuda arrastrada: D-025 y D-020 cerradas; sin deuda nueva
- Riesgos/reservas: un YAML DSPy externo al repo con seccion `adapter` ahora falla al validar (mensaje explicito); antes se ignoraba en silencio
```

### 2026-11-25 (cont.) — Cierre de D-010 (datasets espejo)

- Invariante nueva en `docs/ARCHITECTURE.md` y test `tests/test_dataset_mirrors.py`
  (espejos identicos, divergencia declarada, pares nuevos obligados a clasificarse).

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md, docs/ARCHITECTURE.md, 00-INDEX.md, gepa_standalone/experiments/configs/cv_triage_v3.yaml
- Incluye/Excluye verificado: incluye convencion + verificacion en CI; excluye mover datasets a una ubicacion compartida (cambiaria rutas de ambos motores)
- Validaciones aplicadas: test nuevo verde sobre los 6 pares actuales, ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: docs/ARCHITECTURE.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-010 cerrada; sin deuda nueva
- Riesgos/reservas: ninguno
```

### 2026-11-25 (cont.) — Cierre de D-022 (simbolos privados entre modulos)

- `strip_snapshot_suffix` publico en `shared/llm/config.py`; `roi_calculator.py`
  deja de importar `_SNAPSHOT_SUFFIX`.
- Propiedad `SimpleRAGAdapter.judge_config` (solo lectura); el orquestador de
  `gepa_standalone` deja de leer `_judge_config`.

```
[SDD-Check]
- Spec/doc leido: historial/sdd.md, specs/SPEC-106-roles-intercambiables.md (FR-004)
- Incluye/Excluye verificado: incluye solo la exposicion publica de los dos simbolos; excluye el juez como rol configurable (SPEC-106 FR-004, sigue en draft)
- Validaciones aplicadas: tests nuevos (strip_snapshot_suffix, judge_config de solo lectura), ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: D-022 cerrada; sin deuda nueva
- Riesgos/reservas: ninguno (refactor sin cambio de comportamiento)
```

### 2026-11-25 — Orden de la deuda y cierre de D-008 / D-009

- Tabla "Deuda arrastrada (abierta)": D-012, D-013, D-016 y D-017 (ya cerradas)
  movidas a "Deuda resuelta"; D-015 marcada como abierta solo por (c).
- D-008 y D-009 cerradas (detalle en la tabla de resueltas). Criterio: ante
  contradiccion entre docs, manda el codigo; se verifico la firma real de
  `dspy.GEPA` 3.2.1 y la lectura de YAML en ambos subproyectos.
- Nueva D-025 con los restos de codigo encontrados (sin tocar codigo en esta entrega).

```
[SDD-Check]
- Spec/doc leido: AGENTS.md, historial/sdd.md, specs/SPECS_REGISTRY.md, docs/YAML_CONFIG_REFERENCE.md, docs/LLM_CONFIG.md, docs/CUANDO_APLICAR_Y_CASOS_DE_USO.md, docs/LECCIONES_APRENDIDAS.md, docs/GEPA_DOCUMENTACION.md, docs/DSPY_DOCUMENTACION.md, docs/ANALISIS_UTILIDADES.md, docs/SDD_PROTOCOLO.md, gepa_standalone/docs/UNIVERSAL_OPTIMIZER.md
- Incluye/Excluye verificado: incluye solo documentacion y registro de deuda; excluye cambios de codigo (derivados a D-025)
- Validaciones aplicadas: contraste contra codigo (config.py y universal_optimizer.py de ambos subproyectos, firma de dspy.GEPA 3.2.1), ./shared/utils/ci_local.sh verde, sin emoticones
- SSOT afectado: docs/YAML_CONFIG_REFERENCE.md, docs/LLM_CONFIG.md, docs/CUANDO_APLICAR_Y_CASOS_DE_USO.md, docs/LECCIONES_APRENDIDAS.md, docs/GEPA_DOCUMENTACION.md, docs/DSPY_DOCUMENTACION.md, docs/ANALISIS_UTILIDADES.md, docs/SDD_PROTOCOLO.md, historial/sdd.md
- Derivados a revisar: gepa_standalone/README.md, gepa_standalone/docs/UNIVERSAL_OPTIMIZER.md, gepa_standalone/docs/ROI_ANALYSIS.md, gepa_standalone/docs/demo.sh, README.md
- Deuda arrastrada: D-008 y D-009 cerradas; nueva D-025
- Riesgos/reservas: ninguno (sin cambios de comportamiento)
```

### 2026-11-24 (cont.) — Verificacion empirica N=5 de D-024 en cv_extraction_v3

- Ejecucion de `shared.utils.seed_protocol` (`N=5` seeds) sobre
  `dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml` con el par comparable
  `azure/gpt-5.4-mini` (tarea) / `azure/gpt-5.4` (profesor) contra la referencia
  previa pre-fix (`N=8`). Run IDs: `03a1c16a`, `fe960c2b`, `b834a0d5`, `49641c31`,
  `82ed4d7a` (`5/5` `completed`, `failures={}`, `0` warnings de `score mismatch`,
  costo real total `$0,9883 USD`).
- Resultado y veredicto (`SPEC-100`): **`RUIDO [ESTABILIZA]`**.
  - Lote nuevo (`N=5`): Base `53,87 +/- 10,66`, Opt `95,20 +/- 9,34`,
    Rob `95,50 +/- 8,34 [90,83..99,17]` (desvio `2,67`), `gap val-test -0,30 pts`.
  - Referencia previa (`N=8`): Opt `96,67 +/- 6,67`,
    Rob `96,04 +/- 10,00 [89,17..99,17]` (desvio `2,97`).
  - Lectura ajustada: en `cv_extraction_v3`, con `gpt-5.4` como Profesor, corregir
    el formato del feedback confirma la sanidad tecnica del fix en corrida real
    (`prompt_changed=yes`, `0` fallas, `0` warnings de `score mismatch`) y no cambia
    la robustez de forma medible (`RUIDO`, `delta -0,54 pp`; sin ablacion con
    `metric_feedback: false` no se distingue entre lectura del `repr` y bajo peso
    del feedback en esta tarea). El flag `ESTABILIZA` (`rango 10,00 -> 8,34` en
    `test`, con `val` en `6,67 -> 9,34`) no es concluyente porque `N=5` se compara
    contra `N=8`. No se extrapola a `CV Profile` ni a `fast_gate` (`rule_derived`,
    otros modelos/metricas), ni a Profesores mas chicos, donde el efecto podria
    ser mayor.

```
[SDD-Check]
- Spec/doc leido: docs/PROTOCOLO_N_SEEDS.md, docs/LECCIONES_APRENDIDAS.md, historial/sdd.md
- Incluye/Excluye verificado: incluye registro documental y alcance exacto de la medicion N=5 post D-024 en cv_extraction_v3; excluye versionar salidas de results/ y extrapolar a otros casos no medidos
- Validaciones aplicadas: seed_protocol N=5 completado sin fallas (0 errores, 0 mismatch warnings), verificacion de referencias y ausencia de emoticones, ./shared/utils/ci_local.sh verde
- SSOT afectado: docs/LECCIONES_APRENDIDAS.md, historial/sdd.md
- Derivados a revisar: ninguno
- Deuda arrastrada: ninguna (D-024 cerrada)
- Riesgos/reservas: el resultado aplica solo a cv_extraction_v3 con gpt-5.4; no cierra el matiz sobre CV Profile, fast_gate ni Profesores mas chicos
```

### 2026-11-24 — Correccion de feedback en metricas DSPy (cierre D-024)

- Test RED previo (`tests/test_dspy_metric_feedback.py`) con `dspy.GEPA` 3.2.1
  real y LM simulado (`make_completion_response`), capturando el prompt recibido
  por `reflection_lm` en las cinco metricas con feedback (`create_dynamic_metric_with_feedback`,
  `create_rule_derived_metric_with_feedback`, `create_pipeline_metric_with_feedback`,
  `sentiment_with_feedback_metric` y las dos ramas de `extraction_with_feedback_metric`).
- Fix GREEN en `dspy_gepa_poc/metrics.py`: los cinco retornos con `pred_name` /
  `pred_trace` pasan de `{"score", "feedback"}` a `dspy.Prediction(score=..., feedback=...)`
  (el camino de `Evaluate` sin `pred_name` sigue devolviendo `float`). Verificado
  contra `dspy` 3.2.1 (`Prediction` soporta `hasattr(..., "feedback")`, `o["score"]`,
  `float()`, sumas y comparaciones; desaparece ademas el warning interno de
  `score mismatch` en `gepa_utils.py`).
- Consumidores revisados y alineados: `_to_float_score` (`reflexio_declarativa.py`),
  docstring de `GEPAOptimizer` (`optimizer.py`), `_metric` de `test_dspy_call_failures.py`
  y tests unitarios de `test_dspy_metric_feedback.py`.
- SC-006 de SPEC-104 (`tests/test_sc006_no_failure_regression.py`) verificado sin
  cambios: `orchestrator_e2e.py` evalua `sino.yaml` sin `metric_feedback`
  (`create_dynamic_metric`), por lo que el oraculo no se ve afectado.
- Docs actualizados: `docs/LECCIONES_APRENDIDAS.md` (nueva subseccion D-024 en
  seccion 1 + referencias en CV Profile y `rule_derived`), `docs/DSPY_GUIA_DISENO.md`
  y `docs/plans/plan_implementacion_toma_requerimientos.md`.

```
[SDD-Check]
- Spec/doc leido: AGENTS.md, 00-INDEX.md, docs/SDD_PROTOCOLO.md, docs/DEVELOPMENT.md, docs/CONTRIBUTING.md, docs/LECCIONES_APRENDIDAS.md, docs/PROTOCOLO_N_SEEDS.md, docs/DSPY_GUIA_DISENO.md, specs/SPEC-104-fallas-tecnicas-justas.md
- Incluye/Excluye verificado: incluye fix D-024 en las 5 metricas con feedback, consumidores, tests con dspy.GEPA real y docs; excluye ejecucion con API real (queda propuesta N seeds sin ejecutar)
- Validaciones aplicadas: test RED previo verificado, ./shared/utils/ci_local.sh verde (lint + format + security + pytest con cobertura >= 85%), SC-006 intacto, sin emoticones
- SSOT afectado: docs/LECCIONES_APRENDIDAS.md, docs/DSPY_GUIA_DISENO.md, historial/sdd.md (mas plan operativo docs/plans/plan_implementacion_toma_requerimientos.md)
- Derivados a revisar: corridas historicas DSPy con metric_feedback: true (candidatas a re-medicion N seeds si se desea aislar el efecto del feedback limpio)
- Deuda arrastrada: D-024 cerrada; sin deuda nueva (siguen abiertas D-001, D-005, D-006, D-008..D-011, D-014, D-015c, D-018, D-020, D-022, D-023)
- Riesgos/reservas: revalidar el contrato de ScoreWithFeedback / Prediction al actualizar DSPy 3.2.1 -> 3.5.0 + GEPA 0.0.27 -> 0.1.4 (D-018)
```

### 2026-11-24 — Cierre de SPEC-104 (fallas tecnicas justas)

- Fases 1 a 5 implementadas por sesiones `-p` supervisadas (plan
  `docs/plans/PLAN_SPEC-104_fallas_tecnicas_justas.md`); decisiones de fin de
  fase 5 en `a2c0ce5` (conteo del aborto por `configuracion`, NE en la tabla de
  detalle, limpieza de restos de SPEC-103).
- Code review integral (`35c5b1c..HEAD`): 9 hallazgos, todos corregidos con test
  que falla sin el fix (`0243b69`, `9fc9a0d`, `98c98db`, `d9258f8`, `ae7fec4`,
  `e174a4f`). Los criticos: `KeyError('max_tokens')` de dspy 3.2.1 con modelos de
  razonamiento en `length` (abortaba como `configuracion`) y `Evaluate` con
  `max_errors` que tragaba el aborto sin `run.json`. FR-008 suma `paired_delta`
  en `run.json` (iteracion 3 de la spec).
- Fase 6 con API real (`53c4533`): Anthropic y Azure, ambos subproyectos; SC-006
  sin fallas y SC-004 con `max_tokens` bajo cumplen. `gpt-5-mini` ya no existe en
  el endpoint: H-02 se verifico con `gpt-5.4-mini`.
- D-019 y D-021 cerradas. Spec a `active` (iteracion 3); Coverage mapping sin
  `pendiente` ni `parcial`.

```
[SDD-Check]
- Spec/doc leido: SPEC-104, PLAN_SPEC-104, docs/SDD_PROTOCOLO.md, docs/LLM_CONFIG.md (effort por proveedor)
- Incluye/Excluye verificado: correcciones del review dentro de FR-001 a FR-016; run_inference.py sigue fuera (D-020)
- Validaciones aplicadas: ci_local.sh verde tras cada commit (2294 passed, cobertura 98%), fase 6 con API real, sin emoticones
- SSOT afectado: specs/SPEC-104 (active, it. 3), specs/SPECS_REGISTRY.md, historial/sdd.md, docs de FR-016
- Derivados a revisar: SPEC-106 (roles intercambiables, depende de SPEC-104), D-024 (feedback de metricas DSPy)
- Deuda arrastrada: D-020, D-022, D-023, D-024 abiertas; D-019 y D-021 cerradas
- Riesgos/reservas: CheckedLM anula `_check_truncation` y `_process_lm_response` de dspy 3.2.1 (revalidar con D-018); umbrales por defecto sin recalibrar con corridas reales largas
```

### 2026-11-23 — SPEC-104 iteracion 2 (revision de la iteracion 1)

Revision externa de la iteracion 1 contrastada contra el codigo. Decisiones y
desvios registrados:

- Reemplazo parcial de SPEC-103 FR-009 (spec activa): en tarea y juez la
  respuesta sin texto deja de puntuar 0.0 y se clasifica por causa. Motivo:
  presupuesto, `stop` vacio o filtro de salida no prueban que el prompt sea
  peor; puntuarlos 0 mezcla infraestructura con calidad. El rol reflexion de
  FR-009 se conserva y se generaliza (SPEC-104 FR-005).
- Reintentos: la iteracion 1 asumia reintentos de red propios; no existen. La
  verificacion contra `litellm==1.108.5` + `openai==3.57.0` (transporte HTTP
  interceptado, 3 proveedores) mostro que `num_retries` de LiteLLM reintenta
  todas las clases (incluidos 401 y filtros) y se apila sobre el SDK de openai
  (7 llamadas ante un 5xx en Azure/OpenAI). Decision: `num_retries=0` en
  LiteLLM y en `dspy.LM`, y un loop propio en `shared/llm` que reintenta solo
  `infraestructura`. Desvio: cambia el comportamiento vigente de `dspy.LM`
  (reintentaba todo 3 veces) y del SDK en Azure/OpenAI (2 reintentos).
- Deteccion de la capa 1 fijada con la misma verificacion: varios filtros de
  entrada y excesos de contexto de Azure/OpenAI llegan como `BadRequestError`
  generico; se clasifican por `exc.body["code"]`. Limites no detectables
  registrados en la spec y en D-023.
- Corte por estado en el contador de fallas, consultado por envoltorios y
  orquestadores: `dspy.Evaluate` y `ReflectiveMutationProposer.propose` atrapan
  las excepciones, asi que lanzar no corta la corrida. No cambia la logica de
  GEPA ni DSPy.
- Clases como causas ortogonales al rol (`evaluador` pasa a `formato` del rol
  juez); atribucion de `entrada` contra el baseline a demanda, valida en
  cualquier split; `ContextWindowExceededError` entra en `entrada`.
- Optimizacion: un caso no evaluado vale 0.0 solo como valor tecnico para GEPA y
  se excluye del dataset reflexivo (opcion A; la opcion B impedia optimizar
  datasets con un caso problematico).
- Se mantiene `filtro_salida` como no evaluado (decision del usuario); el sesgo
  de supervivencia se mitiga con delta pareado y 0.0 en optimizacion.
- Delta pareado solo dentro de una corrida; el CSV de SPEC-100 no cambia.
- `presupuesto` en tarea se atribuye contra el baseline como `entrada`
  (decision del usuario, opcion B): afina "el presupuesto no es culpa del
  candidato" a "salvo que el baseline con el mismo `max_tokens` no se corte".
  Evita el incentivo invertido de los adapters de respuesta corta.
- Sin NEEDS CLARIFICATION abiertos en la spec.

### 2026-11-23 — Cierre de SPEC-103 (proveedor Anthropic)

- Code review integral del diff de produccion de la spec (`22156c2~1..HEAD`,
  ~1000 lineas sin tests): sin hallazgos CRITICAL ni HIGH en su alcance.
  `apply_constraints` devuelve dict nuevo, es idempotente y valida antes de
  transformar; la rama Azure/OpenAI queda intacta (SC-006).
- Puntos anotados por la supervision: `build_llm_configs` muta una instancia
  propia (`get_task_config()` crea una nueva por llamada): sin efecto externo;
  `tolerate_empty_responses` cambia `__class__` de una copia (decision
  documentada); `adapter._judge_config` privado -> D-022.
- Revision de fallas silenciosas (pedido del usuario): el descarte de casos en
  clasificador/SQL (D-019), el juez RAG que convierte sus fallas en 0.0, los
  avisos con `print` y los cortes por `max_tokens` (D-021) se derivan a la spec
  nueva SPEC-104 (fallas tecnicas justas). La spec de roles intercambiables
  pasa a SPEC-106 y depende de SPEC-104.
- `ci_local.sh` verde: 816 passed, cobertura 98%.
- Spec a `active` (iteracion 3); Coverage mapping sin `pendiente`; quedan tres
  `[NEEDS CLARIFICATION]` derivados a SPEC-106, SPEC-100 y una iteracion futura.

```
[SDD-Check]
- Spec/doc leido: SPEC-103, plan PLAN_SPEC-103, docs/SDD_PROTOCOLO.md, diff de produccion de la spec
- Incluye/Excluye verificado: el review cubre el diff de la spec; las fallas preexistentes quedan fuera (SPEC-104)
- Validaciones aplicadas: ci_local.sh (816 passed, cobertura 98%), refs internas, sin emoticones
- SSOT afectado: specs/SPEC-103 (active), specs/SPECS_REGISTRY.md, historial/sdd.md
- Derivados a revisar: SPEC-104 (FR-009 y SC-004 de SPEC-103), SPEC-106
- Deuda arrastrada: D-019 y D-021 derivadas a SPEC-104; D-020 y D-022 abiertas
- Riesgos/reservas: CheckedLM depende de un metodo interno de dspy 3.2.1 (revalidar con D-018)
```

### 2026-11-23 — SPEC-103 verificacion real (SC-003, SC-004, SC-005)

Caso Email Urgency con API real de Anthropic, `max_metric_calls: 50` (YAML del
caso, sin YAML de verificacion: la estimacion de 6a fue USD 6.3). 14 corridas:
5 modelos "real" x 2 subproyectos, mas `LLM_THINKING_TASK=off` en Haiku 5.5 y
Sonnet 5.5 x 2 subproyectos; mismo modelo como tarea y reflexion. Logs en
`~/spec103_logs/6b_*.log`, rutas de `run.json` en `6b_summary.txt` (fuera del
repo). Detalle por corrida en `docs/plans/PLAN_SPEC-103_proveedor_anthropic.md`
(6b y 6c).

- SC-003: 14/14 con exit 0, 0 errores 4xx, sin tracebacks ni rate limits.
  Gasto total USD 1.14 (tope USD 10).
- SC-004: 0 respuestas sin texto sobre 1134 llamadas de tarea y 34 de
  reflexion (0 lineas `Respuesta sin texto del LLM` en los logs). Se verifico
  sin red que ese WARNING llega al stderr volcado en el log con los imports de
  ambos entry points (no hay handler que lo silencie). Ningun `run.json`
  vuelca predicciones por ejemplo, asi que el conteo sale del log. Salida
  media por llamada de tarea de 4 a 77 tokens, lejos de `max_tokens` (50 sin
  razonamiento en standalone, 16000 con razonamiento).
- SC-005: `usage.cost_usd` de cada corrida coincide exactamente (diferencia 0)
  con tokens de `run.json` x precios de `DEFAULT_PRICING`; 0 avisos de "Modelo
  sin precio configurado" (verificado que ese aviso tambien llega al log).
- Observaciones de la supervision de 6b, explicadas por tokens y no por
  precios: Sonnet 5.5 standalone costo mas con `off` (0.149) que con
  razonamiento (0.104) porque la trayectoria de GEPA difirio (742 vs 576
  tokens de entrada por llamada, 2 vs 1 reflexiones); la salida de tarea fue
  de ~4 tokens en ambas, es decir, con `adaptive` Sonnet 5.5 no razono en esta
  tarea. Sonnet 4.6 costo 3.5 veces mas en DSPy que en standalone porque en
  standalone el prompt no cambio (107 caracteres, 119 tokens por llamada)
  mientras DSPy envia el formato de `ChatAdapter` (432 de entrada y 21 de
  salida por llamada). Haiku 5.5 si razono con `adaptive` (72 a 77 tokens de
  salida por llamada).

[SDD-Check]
- Spec leida: `specs/SPEC-103-proveedor-anthropic.md` (SC-003 a SC-005, FR-009,
  FR-011) y su plan.
- Incluye/Excluye verificado: incluye conteo de respuestas sin texto y cotejo de
  costo de las 14 corridas; excluye el Cierre (code review integral, spec a
  `active`).
- Validaciones aplicadas: grep de 4xx/traceback/rate limit/aviso de precio y de
  respuesta sin texto en los 14 logs; recalculo de costo con
  `get_model_pricing`; prueba sin red de que ambos WARNING llegan al log;
  `./shared/utils/ci_local.sh`.
- SSOT afectado: `historial/sdd.md`, plan de SPEC-103, Coverage mapping de la
  spec (SC-003 a SC-005 vigentes).
- Derivados a revisar: ninguno.
- Deuda arrastrada: ninguna nueva (siguen D-019 y D-020).
- Riesgos/reservas: una respuesta cortada por `max_tokens` con texto parcial no
  entra en FR-009 (solo contenido vacio) y no se registra en el log; aca no hay
  indicio de que haya ocurrido (salidas medias muy por debajo del limite). El
  costo con razonamiento depende de si el modelo decide razonar: no extrapolar
  estos costos a tareas mas complejas.

### 2026-11-23 — Unificacion de entry files en AGENTS.md

Se elimina la triplicacion de entry files (`AGENTS.md` / `CLAUDE.md` / `GEMINI.md`)
dejando `AGENTS.md` como entry file central y unico (SSOT):

- Eliminado `GEMINI.md`.
- `CLAUDE.md` reducido exclusivamente a la referencia `@AGENTS.md`.
- `AGENTS.md` actualizado para declararse como entry file central y unico (sin
  regla de replicacion en tres archivos).
- `00-INDEX.md`, `docs/PROTOCOLO_N_SEEDS.md`, `gepa_standalone/README.md` y
  `shared/scoring/__init__.py` actualizados para apuntar a `AGENTS.md` y eliminar
  referencias a copias duplicadas.

[SDD-Check]
- Spec/doc leido: `00-INDEX.md`, `docs/CONTRIBUTING.md`, `docs/SDD_PROTOCOLO.md`.
- Incluye/Excluye verificado: incluye unificacion de entry files y actualizacion de
  referencias vigentes; excluye entradas historicas fechadas en `historial/sdd.md`.
- Validaciones aplicadas: `./shared/utils/ci_local.sh`, verificacion de referencias
  en el repo y ausencia de emoticones.
- SSOT afectado: `AGENTS.md`, `CLAUDE.md`, `00-INDEX.md`, `docs/PROTOCOLO_N_SEEDS.md`,
  `gepa_standalone/README.md`, `shared/scoring/__init__.py`, `historial/sdd.md`.
- Derivados a revisar: ninguno.
- Deuda arrastrada: ninguna.
- Riesgos/reservas: herramientas que solo lean `GEMINI.md` ya no tienen archivo
  dedicado; `CLAUDE.md` delega via `@AGENTS.md`.

### 2026-06-20 (cont.) — fast_gate: anotacion completa (100/100) + GEPA refutado (libre vs fijo)

Se completo la anotacion de los 8 sub-hechos objetivos para las 100 filas train+val (antes
11/100), manteniendo el invariante `derive_alto_impacto(sub_hechos) == alto_impacto gold`
(0 mismatches; lote piloto de 20 validado con el usuario antes de los 69 restantes). Esto
habilito por fin el **few-shot libre** (muestreo sobre todo el train, no solo 11 demos
fijos): se creo la variante `flujo_intents_fast_gate_descompuesto_fewshot_v1.yaml`
(`few_shot_count: 10`).

Comparacion libre vs fijos, medida en dos niveles:
- **Baseline N=3 (diagnose_rule_baseline, sin GEPA):** color TEST identico 85,6% en ambos;
  pero alto_impacto sobre P5=Si CAE con libre (82,1% vs 89,7% fijos) -> el sampleo aleatorio
  no fija las distinciones de escala/precedencia tan bien como el set curado.
- **GEPA N=3 (reflexio_declarativa, externo, 3+3 runs):** delta opt-base NEGATIVO en ambos
  (fijo -1,4; libre -1,7 pp en val); `prompt_changed=no` en 5/6 runs (el unico que cambio
  EMPEORO). Test held-out (media): fijo 84,4% > libre 81,7%. GEPA no mueve el techo.

Veredicto: ni el few-shot libre ni GEPA rompen el techo estructural ~80-85%. La anotacion
completa era condicion necesaria para PROBAR el sampleo libre, pero el resultado lo descarta
como mejora: los demos curados fijos siguen siendo la mejor config para `alto_impacto`.
Hallazgo lateral (candidato D-015c): el gold de `alto_impacto` es INCONSISTENTE entre casos
advisory casi identicos -- `VAR-FG-R02` (alto=No) vs `VAR-FG-R15`/`R19` (alto=si), scoring
financiero con humano que aprueba cada caso -- forzando marcas de sub-hechos no justificables
por hecho objetivo.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate; cierra la anotacion de D-015).
- Includes: `_FG_SUBHECHOS` completo (100/100) + regeneracion del dataset
  (`make_variations.py`, `dataset.py`, CSVs); variante de config few-shot libre
  (`flujo_intents_fast_gate_descompuesto_fewshot_v1.yaml`). Excludes: curacion del gold
  aproximado P5=No del TEST y anotacion de sus sub-hechos (D-015c sigue abierta).
- Validaciones: invariante `derive_alto_impacto==gold` en los 100 (0 mismatches); baseline
  N=3 libre y fijo + 3+3 runs GEPA externos con LLM real (gpt-5.4-mini tarea / gpt-5.4
  reflection); `./shared/utils/ci_local.sh` PASO (548 tests, 95,79%).
- Lenguaje normativo: N/A (experimento, no nueva capacidad normativa).
- [NEEDS CLARIFICATION]: ninguno.
- SSOT afectado: los listados en Includes + `historial/sdd.md` + `docs/LECCIONES_APRENDIDAS.md`
  (seccion 11).
- Deuda arrastrada: **D-015(c) avanza** (train+val anotados al 100%; queda solo el gold
  P5=No del TEST). Hallazgo de gold inconsistente (R02 vs R15/R19) registrado como insumo de
  D-015c. Sin deuda nueva. GEPA y few-shot libre quedan REFUTADOS como palanca (techo
  estructural), consistente con D-015d/D-017.

### 2026-06-20 — fast_gate: descomposicion de alto_impacto (rule_derived_alto, D-015a)

Se ataco el cuello estructural `alto_impacto` (D-015a) con la unica palanca no probada:
sacar la PRECEDENCIA del prompt y meterla en codigo, un nivel mas profundo que D-013. El
LLM ya no juzga `alto_impacto` (juicio compuesto); responde 8 SUB-HECHOS objetivos
(acotado, reversible, escala_masiva, naturaleza_restrictiva, decision_financiera,
irreversible_sin_intervencion, exposicion_regulatoria, profiling) y `derive_alto_impacto`
aplica la precedencia del Marco; luego `derive_color` deriva el color. Ambos campos
deterministicos y auditables (arquitectura `rule_derived_alto`).

**Fase 0 (pilot go/no-go).** Config pilot zero-shot + `diagnose_rule_baseline --pilot`
(autocontenido, sin AppConfig: los sub-hechos aun sin columna gold). alto_impacto derivado
zero-shot **79,5% (31/39)** vs baseline directo few-shot 87,2%. Diagnostico por-caso: los
errores son SUB-HECHOS mal marcados (reversible=si en pricing que no es reversible por
transaccion; exposicion_regulatoria=si en un mero reporte interno), NO la precedencia (los
casos con sub-hechos correctos derivan bien). Decision del usuario: GO (el few-shot calibra
los sub-hechos; la prueba justa es few-shot vs few-shot).

**Fase 1 (arquitectura).** `create_rule_derived_alto_impacto_module` (derivacion encadenada
sub-hechos -> alto_impacto -> color, reusa el patron de `create_rule_derived_module`),
wired en `reflexio_declarativa` (la rama rule_derived cubre ambos tipos), `run_inference`
(`build_inference_module`) y `config_schema` (`TYPE_SCHEMAS`). Tests con predictor falso.

**Fase 2 (gold curado + baseline).** Infraestructura escalable a los 100 casos:
`_FG_SUBHECHOS` (dict por case_id) + 8 columnas en el dataset (`dataset.py` extiende
`STAGE_OUTPUT_COLUMNS`/`STAGE_EXTRA_COLUMNS`). Anotado un SET CURADO de 11 demos few-shot
que cubre las distinciones que el pilot fallaba (acotado+reversible -> No aunque financiera;
escala/profiling/restrictiva -> Si; alto sin P5); el resto queda vacio (la metrica los
ignora; few-shot via `few_shot_ids` fijos). Invariante verificado:
`derive_alto_impacto(sub_hechos) == alto_impacto_gold` en los 11 (test en suite).

**Resultado baseline (gpt-5.4-mini, few-shot, N=3 sobre TEST):** color **83,3% (75/90)**,
alto_impacto 82,1% (32/39). Comparable al baseline `rule_derived` (gpt-5.4-mini 81-82%):
marginalmente arriba, dentro del ruido (+-3-5pp). **La descomposicion NO rompe el techo
~80%** pero SI cumple su objetivo: `alto_impacto` pasa a ser DETERMINISTICO y AUDITABLE
(trazable a 8 hechos objetivos en vez de un juicio opaco). Los errores se redistribuyeron:
el few-shot curado (centrado en alto_impacto) introdujo algun error de p2/p4 -> confirma
que el techo es de la TAREA (juicios subjetivos), no de la arquitectura. Consistente con el
veredicto del proyecto (D-015d/D-017: el techo de fast_gate es estructural).

**Veredicto D-015a:** la descomposicion es NO-INFERIOR en accuracy y SUPERIOR en
auditabilidad/determinismo; queda como la arquitectura recomendada para fast_gate cuando se
requiere trazabilidad del juicio de alto impacto. No es la palanca que rompe el techo (no
existe por esta via). Cierra la linea de ataque a alto_impacto.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate; ataca y cierra D-015a).
- Includes: `derive_alto_impacto`/`derive_alto_impacto_from_row` + `ALTO_IMPACTO_SUBHECHO_FIELDS`
  (`fast_gate_rule.py`); `create_rule_derived_alto_impacto_module` (`dynamic_factory.py`);
  wiring (`reflexio_declarativa.py`, `run_inference.py`, `config_schema.py`); modo `--pilot`
  + config pilot (`diagnose_rule_baseline.py`, `flujo_intents_fast_gate_alto_pilot_v1.yaml`);
  fix regex reasoning gpt-5.4 (`shared/llm/config.py`); 8 columnas de sub-hechos en el dataset
  (`make_variations.py` `_FG_SUBHECHOS` + `dataset.py`) + regeneracion preservando TEST;
  config `flujo_intents_fast_gate_descompuesto_v1.yaml` (`few_shot_ids` curados); tests en
  `test_flujo_intents.py`, `test_run_inference.py`, `test_shared_llm.py`. Excludes: GEPA y la
  sub-linea "metrica solo-color" (decision del usuario: arquitectura + baseline); anotacion
  COMPLETA de los 100 casos (infra lista via `_FG_SUBHECHOS`; quedan ~89 por anotar).
- Validaciones: invariante `derive_alto_impacto==gold` en los 11 demos; pilot N=3 y baseline
  N=3 con LLM real; `./shared/utils/ci_local.sh` PASO (548 tests, cobertura 95,79%).
- Lenguaje normativo: N/A (experimento + arquitectura, no nueva capacidad normativa).
- [NEEDS CLARIFICATION]: ninguno.
- SSOT afectado: los listados en Includes + `historial/sdd.md`.
- Deuda arrastrada: **D-015(a) cerrada** (descomposicion = no-inferior + auditable; techo
  estructural confirmado). **D-015(b) cerrada** (entrada previa). **D-015(c) avanza**: el
  baseline mide alto_impacto sobre P5=Si (gold fiable); la curacion del gold aproximado en
  P5=No del TEST queda con la anotacion completa de los 100 (infra `_FG_SUBHECHOS` lista).
  Nueva sub-tarea (no deuda formal): completar `_FG_SUBHECHOS` para los ~89 casos restantes
  si se quiere sampleo libre o GEPA sobre sub-hechos.

### 2026-06-20 — fast_gate: inferencia respeta rule_derived (cierre D-015b)

`run_inference.py` reconstruia el modulo SIEMPRE con `DynamicModuleFactory.create_module`
(generico), ignorando `module.type`. Con un config `rule_derived` (Fast Gate, D-013) eso
era un bug de produccion: tras `module.load()` la signature restaurada NO tiene
`clasificacion` como output (rule_derived la quita) y el `forward` generico solo devuelve
la prediccion del LLM sin llamar a `derive_color` -> en produccion el color saldria VACIO
(`N/A`), perdiendo el determinismo y la auditabilidad del Marco. El harness de
entrenamiento/eval (`reflexio_declarativa.py`) ya ramificaba bien; solo la rama de
inferencia quedo desincronizada.

**Fix (acotado):** se extrae `build_inference_module(raw_config)` que lee
`module.type` y, para `rule_derived`, usa `create_rule_derived_module` (mismo camino que
el harness); el resto cae en `create_module` (comportamiento `dynamic` preservado). El
`optimized_program.json` se guarda bajo el namespace `predictor.predict`, identico en
ambos modulos (ambos exponen `self.predictor`), asi que `load()` es compatible:
verificado cargando un run real (`..._20260619_150916`, 8 demos) -> outputs del LLM
`p1..p5+alto_impacto` (sin `clasificacion`) y color derivado por la regla.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate rule_derived en produccion; cierra D-015b).
- Includes: `build_inference_module` en `dspy_gepa_poc/run_inference.py` + ramificacion por
  `module.type`; `tests/test_run_inference.py` (5 tests deterministas sin LLM: derivacion de
  color Negro/Amarillo, `dynamic` no deriva, default dynamic, validacion de campos requeridos).
  Excludes: no se toca la regla, el dataset ni el prompt.
- Validaciones: `./shared/utils/ci_local.sh` PASO (514 tests, cobertura 95,05%); carga de un
  run rule_derived real verificada (load() compatible, signature stripped sin `clasificacion`).
- Lenguaje normativo: N/A (correccion de bug, no nueva capacidad).
- [NEEDS CLARIFICATION]: ninguno.
- SSOT afectado: `dspy_gepa_poc/run_inference.py`, `tests/test_run_inference.py`,
  `historial/sdd.md`.
- Deuda arrastrada: **D-015(b) cerrada**. Residuales (a) alto_impacto y (c) gold aproximado
  siguen abiertos; (a) se ataca en rama nueva (descomposicion de alto_impacto). Sin deuda nueva.

### 2026-06-19 — fast_gate: VAL calibrado al diagnostico del TEST (D-017) + precios gpt-5.4

**D-017 refutada.** Se ejecuto la hipotesis pendiente: curar un VAL *representativo
del TEST* (no casos borde sinteticos limpios, sino calibrados a donde el modelo falla).

**Ciclo:**
1. **Diagnostico por-caso** (`diagnose_rule_baseline.py`, nuevo): baseline gpt-4.1-mini
   por caso sobre TEST -> gap VAL-TEST **+22,6 pp** (VAL 85,9% color / TEST 63,3%) y la
   causa por juicio: subcuenta **p2** (insumo que un humano usa pero el sistema influye),
   **p5** (supervision solo posterior) y **alto_impacto** (acotado+reversible vs escala/
   denegacion).
2. **VAL representativo:** 14 casos `VAR-FG-T01..T14` (todos val) calibrados a esas 5
   confusiones, con textura rica (metricas, sponsor, restricciones, escala) y **fichas
   neutrales**. Se corrigio una **fuga de juicio**: la 1a version escribia "alto_impacto=Si
   (criterio a)" en `supuesto_riesgo` -> el modelo acertaba leyendo la respuesta. VAL 46 -> 60.
3. **Gate:** gap de color **+22,6 -> +14,1 pp** (VAL 80,8% / TEST 66,7%), densidad de
   error 14% -> 19%, fallando por las MISMAS causas que el TEST. No cerro <5 pp (residuo
   = Rojo->Negro, dificil de fabricar). Se decidio correr GEPA igual (VAL mas representativo
   logrado).
4. **GEPA N=3, DOS modelos** (gpt-5-mini/gpt-5 retirados del endpoint; disponibles los
   nuevos gpt-5.4*):

  | task / reflection      | Baseline VAL | Opt VAL (Opt-Base) | Robustez TEST       | gap  | veredicto |
  |------------------------|--------------|--------------------|---------------------|------|-----------|
  | gpt-4.1-mini / gpt-4o  | 88,6%        | 87,2% (**-1,4**)   | 80,0% [75,0..83,3]  | +7,2 | RUIDO [SOBREAJUSTE] [TECHO] [ESTABILIZA] |
  | gpt-5.4-mini / gpt-5.4 | 87,5%        | 85,0% (**-2,5**)   | 77,8% [73,3..80,0]  | +7,2 | SIN REF [SOBREAJUSTE] [TECHO] |

  Run-ids: gpt-4.1-mini `..._{f14bd3e7,d6a0efd9,b37238b8}`; gpt-5.4 `..._{20552ed9,8c482ea0,59cc8058}`.

- **Causa raiz nueva (la leccion):** el VAL es representativo en COLOR, pero GEPA optimiza
  la metrica COMBINADA `alto_impacto + clasificacion`, que sigue en techo (87-89%) porque
  `alto_impacto` se acierta ~90% y diluye el cuello del color. **El cuello debe estar en la
  metrica que GEPA ve, no en una proyeccion de ella.** Sub-linea abierta: metrica solo-color.
- **El modelo mas nuevo no cambia el techo:** gpt-5.4-mini (mas potente) NO supera a
  gpt-4.1-mini en robustez TEST (77,8 vs 80,0; rangos solapan). Techo del enfoque, no del
  modelo. Unico efecto positivo: `ESTABILIZA` (rango robustez 15,5 -> 8,3 con gpt-4.1-mini).
- **Cierre de la linea (D-015d + D-017):** ni ampliar, ni curar al diagnostico, ni cambiar
  de modelo destraba GEPA en fast_gate. Mejor sistema = baseline sin GEPA.

**Precios gpt-5.4 en el leaderboard.** Ya estaban en `DEFAULT_PRICING` (`roi_calculator.py`,
SSOT): gpt-5.4 $2,50/$15,00, gpt-5.4-mini $0,75/$4,50; el leaderboard ya los usa (lookup
verificado, sin fallback). Se sincronizo la tabla DUPLICADA de `docs/ANALISIS_UTILIDADES.md`
(estaba en 4 modelos) con el codigo y se anoto el SSOT (avance parcial de D-009).

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate rule_derived; refuta/cierra D-017).
- Includes: `diagnose_rule_baseline.py` (nuevo) + 14 casos `VAR-FG-T01..T14` en
  `make_variations.py` con fichas neutrales + textura rica + regeneracion del dataset
  (val 46 -> 60, TEST intacto); sync de precios gpt-5.4 en `docs/ANALISIS_UTILIDADES.md`.
- Lenguaje normativo: N/A (experimento + doc, no nueva capacidad normativa).
- [NEEDS CLARIFICATION]: ninguno.
- Deuda arrastrada: D-001, D-005, D-006, D-008, D-009 (avanza parcial: precios sync),
  D-010, D-011, D-014, D-015(a)(b)(c). D-017 refutada/cerrada (sub-linea metrica solo-color
  como nota no bloqueante).

#### Anexo (mismo dia) — few-shot FIJOS: la dieta de demos es model-dependiente

Tras refutar D-017, se ataco la 4a palanca: la composicion del few-shot. Hallazgo de
partida: `LabeledFewShot(k=8)` usa `Random(0)` (seed FIJO) -> los 8 demos son
deterministas, y resultaron una **dieta sesgada** (4 Negro / 1 Rojo / 1 Amarillo /
0 Rojo-acotado): el modelo NUNCA veia un demo de las distinciones que falla.

**Intervencion:** nuevo mecanismo `few_shot_ids` (config + `reflexio_declarativa`):
pina demos explicitos por `case_id` en vez de samplear. Set fijo BALANCEADO 2/2/2/2
(`V03,V13,D01,D02,R01,R04,N01,N02`) que cubre las distinciones: D01 (Amarillo p2-sutil)
y D02 (Amarillo p5-posterior) son demos ensenantes NUEVOS (train 38 -> 40), R04 (alto=No)
vs N01/N02 (alto=Si) ensena el contraste de `alto_impacto`.

**Resultado (color test, repeats=3, fijo vs sampleado, mismo dataset):**

  | Task model    | Sampleado | Fijo curado | delta  | nota |
  |---------------|-----------|-------------|--------|------|
  | gpt-5.4-mini  | 81,1%     | **82,2%**   | +1,1   | ruido; estabiliza (5 vs 8 inestables) |
  | gpt-4.1-mini  | **77,8%** | 70,0%       | **-7,8** | el modelo debil EMPEORA con demos de borde |

- **No confirma la hipotesis.** El set fijo balanceado NO supera al sampleo de forma
  robusta; con el modelo debil lo EMPEORA 7,8 pp. Causa: los demos D01/D02 son casos de
  BORDE/sutiles, y (cuadro 2x2, secciones 8 y 11) **los modelos chicos prefieren demos
  prototipicos; los de borde los confunden** (Amarillo->Verde subio a 9, Rojo->Negro a 8).
  El modelo capaz (gpt-5.4-mini) los aprovecha apenas (+1,1, ruido).
- **Lo valido:** la dieta de demos importa y es MODEL-DEPENDIENTE -- no hay set
  universalmente mejor. `few_shot_ids` se conserva como feature (reproducibilidad +
  control de cobertura). El cuello real es `alto_impacto` (juicio subjetivo, Negro<->Rojo),
  irreducible por few-shot. Techo ~82% confirmado estructural.
- **Decision (usuario):** documentar y cerrar; mantener `few_shot_ids`. El cuello
  `alto_impacto` queda como linea aparte (no se abre deuda nueva: es el mismo techo de
  modelo ya registrado en D-015a).

[SDD-Check anexo]
- Spec afectada: `SPEC-102-flujo-intents` (mecanismo few_shot_ids para fast_gate).
- Includes: `few_shot_ids` en `config_schema.py` + `reflexio_declarativa.py` (+ test),
  2 demos `VAR-FG-D01/D02` en `make_variations.py` (train 38->40), config
  `flujo_intents_fast_gate_rule_fixfs_v1.yaml`.
- Lenguaje normativo: N/A. [NEEDS CLARIFICATION]: ninguno.
- Deuda: sin cambios (el cuello alto_impacto = D-015a, ya abierta).

#### Anexo 2 (mismo dia) — alto_impacto: descripcion suma cero + benchmark gpt-5.4

Se ataco el cuello real (`alto_impacto`, juicio subjetivo Negro<->Rojo) por la via barata
(afinar descripcion) antes de la descomposicion.

- **Diagnostico aislado** (`diagnose_rule_baseline.py` extendido para reportar el campo
  sobre casos P5=Si): gpt-5.4-mini N=3 da **87,2%** (34/39), error asimetrico (4 sub-escala
  / 1 sobre-escala). Causa (dump del razonamiento): aplica de mas el FILTRO de acotamiento;
  no respeta la excepcion (escala>=100k, corte/denegacion, irreversibilidad dominan). Es
  error de PRECEDENCIA, no de hecho.
- **Intervencion descripcion (FALLIDA):** reescribir invirtiendo la logica (overrides
  primero). Resultado: alto_impacto **71,8%** (de 87,2), error invertido (sobre-escala
  10, antes 1); color 88,9 -> 76,7. **SUMA CERO** (patron email_urgency, seccion 2). El
  juicio de precedencia no se calibra por prompt. Descripcion REVERTIDA (git checkout).
- **Benchmark gpt-5.4 (contraste, leaderboard refrescado):** mismo modelo, GEPA N=3:
  `cv_extraction_v3` 49,8 -> 97,8 (**+48 pp**, GEPA brilla); `email_urgency` 63 -> 73
  (varianza enorme [60..100]); `cv_triage_v2` baseline 97,9 (techo). El mismo modelo que
  sube extraccion +48 no mueve fast_gate -> **el techo de fast_gate es de la TAREA**
  (alto_impacto subjetivo), no del modelo/setup. 9 filas nuevas en el CSV con gpt-5.4.
- **Rumbo (decision usuario):** documentar+commit (a) y luego encarar la DESCOMPOSICION
  de alto_impacto (b): el LLM responde sub-hechos objetivos y una funcion pura aplica la
  precedencia (patron rule_derived un nivel mas profundo). Unica palanca no probada.

[SDD-Check anexo 2]
- Spec afectada: `SPEC-102-flujo-intents` (diagnostico de alto_impacto; benchmark de
  referencia gpt-5.4).
- Includes: extension de `diagnose_rule_baseline.py` (reporte de alto_impacto por P5=Si);
  9 corridas gpt-5.4 registradas en `metricas_optimizacion.csv` (email_urgency, cv_triage_v2,
  cv_extraction_v3).
- Lenguaje normativo: N/A. [NEEDS CLARIFICATION]: ninguno.
- Deuda: D-015a (alto_impacto) sigue abierta; la descomposicion (b) la atacara.

### 2026-06-18 — fast_gate: VAL ampliado a 46 casos borde (D-015d) + 2 arreglos de ambiente

Se ejecuto la palanca pendiente de D-015(d): ampliar el VAL con casos borde "donde
el baseline falle" para darle gradiente a GEPA. Refutada con DOS modelos.

**Intervencion (dataset, conservado):** VAL 22 -> 46 con 24 casos nuevos concentrados
en el CUELLO (no en Verde facil), en `make_variations.py` (SSOT): Rojo<->Negro por
`alto_impacto` (P5=Si acotado+reversible -> Rojo; P5=Si y alto -> Negro), colinealidad
rota (alto=Si con P5=No -> no Negro), transiciones de conteo 1<->2 y 3<->4, y override
de Negro con conteo bajo. TEST intacto (30 TC-xx, 8A/7R/7V/8N). `derive_color==gold` en
las 84 filas train/val; 0/30 mismatches dump-vs-regla en las 6 corridas (dump fiel,
D-016).

**Resultado N=3 (color+alto_impacto):**

  | task / reflection      | Baseline val        | Opt val (Opt-Base)     | Robustez TEST       | gap val-test | veredicto |
  |------------------------|---------------------|------------------------|---------------------|--------------|-----------|
  | gpt-5-mini / gpt-5     | 92,76 [90,2..94,6]  | 89,49 (**-3,26**)      | 79,44 [73,3..85,0]  | +10,05       | RUIDO [SOBREAJUSTE] [TECHO] |
  | gpt-4.1-mini / gpt-4o  | 89,49 [88,0..90,2]  | 90,94 (**+1,45**)      | 77,22 [73,3..80,0]  | +13,72       | RUIDO [SOBREAJUSTE] [ESTABILIZA] |

  Color TEST por seed (solo `clasificacion`): gpt-5-mini 80,0/83,3/73,3 (media ~79);
  gpt-4.1-mini 66,7/70,0/73,3 (media 70). vs referencia previa: robustez -2,50 (gpt-5)
  y -2,93 (gpt-4), ambos dentro del ruido (rangos solapados).

- **D-015(d) refutada: el VAL ampliado NO destraba GEPA con ningun modelo.** El VAL
  sigue en techo (89-93%) tambien con el modelo debil: los casos borde son dificiles
  *conceptualmente* pero el LLM los resuelve. Con gpt-4.1-mini GEPA hasta sube en val
  (+1,45, a diferencia de gpt-5-mini que baja), pero NO generaliza: gap val-test +13,72
  y robustez TEST 77,2% (peor que gpt-5-mini). El cuello no es el modelo, ni el budget,
  ni el tamaño del val: es que **los casos borde sinteticos no capturan la dificultad
  del TEST** (gap val-test enorme en ambos). El mejor sistema sigue siendo BASELINE sin
  GEPA. Unico efecto: `ESTABILIZA` con gpt-4 (rango robustez 15,5 -> 6,7).

**Arreglos de ambiente (independientes del experimento, "nada hardcoded de ambientes"):**
1. **Holdout sin originales** (`dataset.py`): `build_stage_csv` omitia fast_gate
   (`return None`) si faltaba `FLUJO_INTENTS_ORIGINALS_DIR`, atando la regeneracion de
   train/val a una ruta externa. Nuevo `_read_existing_test`: sin originales, preserva
   el TEST ya commiteado en el CSV y regenera solo train/val. Reproducible en cualquier
   entorno; verificado byte-identico.
2. **Precedencia de `.env`** (`shared/llm/config.py`): `from_env` hardcodeaba los
   subproyectos `["gepa_standalone", "dspy_gepa_poc"]` y, con `load_dotenv(override=
   False)`, corriendo desde la raiz cargaba el `.env` equivocado (un experimento dspy
   tomaba gpt-4.1-mini de gepa). Se quito el fallback con nombres; precedencia explicita:
   entorno del proceso > `LLM_ENV_FILE` (ruta, sin nombres) > `.env` del cwd > defaults.
   `check_deployments.py` (unico consumidor shared afectado) gana `--env-file`/`LLM_ENV_FILE`
   con default dspy_gepa_poc. El `.env` especifico ya lo carga cada subproyecto via su
   `config.py` (mecanismo correcto preexistente).

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate rule_derived; cierra D-015d).
- Includes: 24 casos VAL borde en `make_variations.py` + regeneracion de
  `datasets/flujo_intents_fast_gate.csv` (+ `variations/`) preservando el TEST; arreglo
  `dataset.py` (`_read_existing_test`) + test; arreglo precedencia `.env`
  (`shared/llm/config.py` + `check_deployments.py`) + 3 tests; veredicto N=3 con
  gpt-5-mini y gpt-4.1-mini. Excludes: no se cambio el prompt ni la regla; el dataset
  ampliado se CONSERVA (decision del usuario: banco de medicion con mas resolucion).
- Validaciones: `derive_color==gold` en train/val; 0/30 mismatches dump-vs-regla en las
  6 corridas; `./shared/utils/ci_local.sh` PASO (507 tests, cobertura 95,79%); ambos
  deployments validados antes de correr.
- SSOT afectado: `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/flujo_intents/dataset.py`,
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv` (+ `variations/`),
  `shared/llm/config.py`, `shared/utils/check_deployments.py`,
  `tests/test_flujo_intents.py`, `tests/test_shared_llm.py`,
  `docs/LECCIONES_APRENDIDAS.md` (seccion 11: VAL ampliado no destraba GEPA).
- Deuda arrastrada: **D-015(d) cerrada** (val mayor refutado a N=3 con dos modelos; el
  cuello es representatividad val-vs-test, no tamaño/budget/modelo). Residuales (a)/(b)/(c)
  de D-015 siguen abiertos. Sin deuda nueva.

### 2026-06-18 — fast_gate: cierre N=3 de GEPA+gpt-5 (predicciones fieles) y veredicto

Confirmacion a N=3 de GEPA con reflection gpt-5 (task gpt-5-mini), pendiente desde
el 2026-06-17, ahora con el dump de predicciones FIEL (D-016 resuelta). Las 3
corridas (`flujo_intents_fast_gate_rule_v1_20260618_{100512,103218,105731}`)
completaron limpias (sin cuelgue) y costaron ~0,67-0,70 USD c/u.

**Resultado (color test, N=3):** 80,0 / 83,3 / 76,7 -> **media 80,0%**
[76,7..83,3]. Contra el baseline gpt-5-mini sin GEPA (82,2%): delta -2,2 pp,
dentro del spread entre corridas (6,6 pp). Veredicto: **RUIDO / regresion leve;
GEPA no aporta**, ahora confirmado a N=3 tambien con modelo fuerte.

**Verificaciones (datos, no re-ejecucion):**
- **Dump fiel:** `pred_clasificacion` deriva exactamente de `pred_p1..p5 +
  pred_alto_impacto` via `derive_color`: **0/30 mismatches en las 3 corridas**. El
  CSV es ahora internamente consistente con el score del eval (cierra el "no es
  real" de D-016).
- **El budget NO es el cuello.** `total_metric_calls` = 90-93 = tope
  `max_metric_calls: 90`: GEPA consume el presupuesto completo. Aun asi genera
  solo **3 candidatos** y elige **best_idx=0 (baseline) en las 3 corridas**: las
  reescrituras empatan o pierden en val (cand0 0,909/0,932/0,977 >= cand1/cand2).
  No le falta presupuesto, le falta gradiente.
- **Causa: techo de val.** val color 86,4 / 86,4 / 90,9% (combinada 0,91-0,98);
  con 22 ejemplos quedan 1-3 fallando -> casi nula senal para el reflection_lm, y
  cada error pesa 4,5 pp (score ruidoso). Mas budget solo aumentaria el riesgo de
  sobreajustar val, no la generalizacion. **Palanca real: val mayor y mas dificil
  (casos borde donde el baseline falle), no mas budget.**

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate rule_derived; D-015).
- Includes: veredicto N=3 GEPA+gpt-5 con dump fiel; analisis de candidates.json
  (best_idx=baseline 3/3, budget completo). Excludes: ampliacion de val (propuesta,
  no ejecutada); ningun cambio de codigo nuevo en esta entrada.
- Validaciones: color y consistencia regla-vs-dump recomputados desde los
  `predictions_test.csv` de las 3 corridas (0/30 mismatches).
- SSOT afectado: solo `historial/sdd.md` (registro); sin cambios de codigo.
- Deuda arrastrada: **D-015 avanza** (queda como mejora la ampliacion de val para
  exprimir GEPA; conclusion: con val en techo GEPA no separa del baseline, ni con
  gpt-5). **D-016 resuelta** y validada en estas 3 corridas (sin cuelgue, dump fiel).

### 2026-06-17 — fast_gate rule_derived: colinealidad de alto_impacto + interaccion modelo×datos

Tres intervenciones sobre `flujo_intents_fast_gate_rule_v1` para atacar el cuello
`alto_impacto` (D-015) y la persistencia de GEPA sin aporte:

1. **Feedback de metrica rule-aware** (`create_rule_derived_metric_with_feedback` en
   `metrics.py`): antes la metrica daba feedback sobre `clasificacion` (color DERIVADO,
   que el predictor no emite) -> inaccionable para el reflection_lm. Ahora traduce el error
   del color al juicio responsable (traza de la regla + que P1..P5/`alto_impacto` corregir).
   El score no cambia (comparabilidad); con tests (`test_dspy_metric_feedback.py`).
2. **Reescritura de `alto_impacto`** (YAML): de lista (a)-(e) + caveat enterrado a un
   procedimiento de 2 pasos con el filtro acotamiento+reversibilidad como GATE inicial.
3. **Diagnostico de datos (causa raiz, sin tokens):** la distribucion conjunta
   features↔label del train/val estaba DEGENERADA *by-design* en `_FG_PREGUNTAS`: cada
   color en un punto unico del conteo (Verde=0, Amarillo=3, Rojo=4; nunca los bordes que el
   test SI tiene) y **colinealidad espuria `alto_impacto=Si` ⟺ `Negro`** (19/19). El modelo
   aprendia el atajo y `alto_impacto` saturaba el VAL (techo) -> GEPA sin gradiente.
   Fix: 13 casos nuevos (bordes de conteo + Rojo/Amarillo con `alto_impacto=Si` y P5=No para
   romper la colinealidad). Test intacto; train 30->38, val 16->22. `derive_color==gold`
   sin inconsistencias.

**Resultado clave — cuadro 2x2 (baseline SIN GEPA, color test, N=3):**

  |                | datos viejos          | datos nuevos (enriquecido) |
  |----------------|-----------------------|-----------------------------|
  | gpt-4.1-mini   | 80,0 [73,3..86,7]     | 70,0 [63,3..73,3]           |
  | gpt-5-mini     | 77,8 [73,3..83,3]     | **82,2 [80,0..86,7]**       |

- **El gap se INVIERTE segun el modelo.** Con gpt-4.1-mini el dataset enriquecido BAJA 10 pp
  (los few-shot de borde lo hacen subcontar "Si"); con gpt-5-mini SUBE y da el mejor numero
  de toda la serie. Disjunto: gpt-5-mini nuevos [80..86,7] vs gpt-4.1-mini nuevos
  [63,3..73,3] (+12 pp). **El descenso con gpt-4.1-mini era falta de capacidad del modelo,
  NO un defecto de los datos -> NO se revierte el dataset enriquecido.** Esto matiza la
  conclusion previa de la seccion 11 / D-015 ("gpt-5-mini baja el techo"): la bajaba con el
  gold colineal; con el gold limpio lo sube.
- **GEPA sigue sin aportar (n=1 con gpt-5):** color optimizado 66,7% vs baseline 82,2%
  (colapso de Verde por sobre-conteo). Consistente con el patron de VAL chico (seccion 11),
  ahora tambien con reflection gpt-5. Pendiente confirmar a N=3 (corridas del usuario por fuera).
- **Cuelgue operativo:** `dspy.LM` se construye SIN `timeout` (`shared/llm/config.py`); con
  reasoning models (gpt-5-mini) una request puede colgar indefinidamente. La 1a corrida
  completa colgo en `_save_predictions` (val). Fix de robustez pendiente (timeout configurable).

Mejor estado de la sesion: **gpt-5-mini + datos enriquecidos = 82,2% baseline** (sin GEPA).

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate rule_derived; ataca D-015).
- Includes: `create_rule_derived_metric_with_feedback` (`metrics.py`) + wiring
  (`reflexio_declarativa.py`) + tests (`test_dspy_metric_feedback.py`); reescritura de
  `alto_impacto` en `configs/flujo_intents_fast_gate_rule_v1.yaml`; 13 casos nuevos en
  `make_variations.py` (`FAST_GATE` + `_FG_RAZONAMIENTO` + `_FG_PREGUNTAS`); regeneracion de
  `datasets/flujo_intents_fast_gate.csv` (+ `variations/`) preservando el test; lecciones en
  `docs/LECCIONES_APRENDIDAS.md` (interaccion modelo×datos + feedback de campo derivado).
  Excludes: confirmacion N=3 de GEPA+gpt-5 (corre el usuario por fuera); fix de `timeout` del
  LM (pendiente, ver D-016); decision de commit (todo en working tree).
- Validaciones: `derive_color==gold` en las 60 filas train/val (sin inconsistencias); cuadro
  2x2 medido con LLM real (N=3 por celda); `./shared/utils/ci_local.sh` PASO (498 tests,
  cobertura 92,39%) sobre #1/#2/#3.
- SSOT afectado: `dspy_gepa_poc/metrics.py`, `dspy_gepa_poc/reflexio_declarativa.py`,
  `tests/test_dspy_metric_feedback.py`, `configs/flujo_intents_fast_gate_rule_v1.yaml`,
  `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv` (+ `variations/`),
  `docs/LECCIONES_APRENDIDAS.md`.
- Deuda arrastrada: **D-015 avanza** (alto_impacto atacado por 3 vias; dataset sin colinealidad
  + gpt-5-mini = 82,2% baseline). Nueva **D-016** (timeout configurable del LM para reasoning
  models, evita cuelgues en `_save_predictions`). GEPA+gpt-5 N=3 pendiente de confirmar.

### 2026-06-16 — fast_gate determinista (arquitectura A): cierre de D-013

Se implemento la regla canonica del Marco como arquitectura `module.type: rule_derived`
(rama `feat/fast-gate-deterministico`): el LLM ya no clasifica el color; responde las 5
preguntas Si/No del Fast Gate + un juicio `alto_impacto`, y una funcion pura
(`flujo_intents/fast_gate_rule.derive_color`) deriva el color (contar Si: 0-1 Verde /
2-3 Amarillo / 4-5 Rojo; Negro = P5=Si Y alto impacto, override del conteo). Clave: el
color pasa a ser deterministico, AUDITABLE y fiel al Marco.

Progresion sobre el holdout (30 TC, gpt-4.1-mini; metrica de color):

  | Hito | Color TEST | P3 | alto_impacto |
  |---|---|---|---|
  | end-to-end + few-shot (previo, deduce el color) | 76,7% | -- | -- |
  | rule_derived, nucleo (sin few-shot/GEPA) | 63-70% | 80% | 60% |
  | + descripciones afiladas (P3/P5/alto_impacto) | 76,7% | 96,7% | 63% |
  | + few-shot k=8 (train/val anotados) | 80,0% | 96,7% | 80% |
  | + GEPA (3 runs, prompt_changed=no) | 80,0% | 96,7% | 80% |

Hallazgos:
- **Causa raiz de D-013 confirmada y resuelta**: el Rojo->Amarillo no era gap de dataset
  por "dominio regulado" (descartado), sino el prompt sin conteo + la P3 con default
  invertido. Afilar P3 ("sera homologado mas adelante" => no homologado AHORA => Si) la
  llevo a 96,7% y elimino el Rojo->Amarillo. P5 a 100% (afilar "log revisable != revision
  por caso").
- **La arquitectura A supera al end-to-end** (80% vs 76,7%) y, sobre todo, lo hace
  auditable: el color sale de 6 juicios binarios trazables, no de un salto opaco.
- **GEPA no aporta (veredicto confirmado en 2 tandas).** 1a tanda: la metrica evaluaba las
  7 salidas y como P1/P2/P3/P5 ya estaban en 90-100%, inflaba el baseline VAL a 93-96%
  (techo) y diluia el cuello -> el "no aporta" no era concluyente (artefacto de metrica).
  Fix: metrica = `clasificacion` + `alto_impacto` (se ignoran P1..P5). 2a tanda con la
  metrica destechada (3 runs): **`prompt_changed=no` en las 6 corridas totales**; el color
  del programa GEPA medido N=3 da 83,3 / 73,3 / 83,3 (media 80,0%, rango ±5pp) = IGUAL que
  el base+few-shot. La dispersion es ruido del LLM (temp 0.1 no determinista + sampling de
  few-shot), no efecto de GEPA. Conclusion: con VAL=16 GEPA no mueve el prompt (patron
  seccion 11) y la varianza domina; **la palanca real fue afilar descripciones + few-shot**,
  no la optimizacion. Un run mostro el overfit tipico (VAL 100 / TEST 71,7).
- **Cuello remanente: `alto_impacto`** (~80%, varianza 56-80% entre corridas): el modelo
  sobre-escala a Negro en casos acotados a bandas/catalogo y reversibles. Es el unico
  juicio subjetivo de la regla. Queda en D-015.
- **Auditabilidad materializada**: el harness GEPA solo persiste prompts y scores
  agregados; se agrego un dump por-ficha (`scripts/diagnose_fast_gate_rule.py` ->
  `results/audits/`) con gold vs pred de las 6 respuestas + razonamiento + color.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Fast Gate: regla canonica del Marco + rule_derived).
- Includes: `flujo_intents/fast_gate_rule.py` (`derive_color`); `module.type: rule_derived`
  (`dynamic_factory.py`, `reflexio_declarativa.py`, `config_schema.py`); config
  `flujo_intents_fast_gate_rule_v1.yaml`; anotacion P1..P5+alto_impacto de los 46 VAR-FG
  (`make_variations._FG_PREGUNTAS`) + infra de propagacion en `dataset.py`; scripts
  `enrich_fast_gate_questions.py` y `diagnose_fast_gate_rule.py` (dump auditable);
  correccion de la causa raiz en LECCIONES s11 / sdd / build_witness (commits previos).
- Validaciones: `derive_color` reproduce el color en las 76 filas (test); 3 runs GEPA +
  auditoria del programa optimizado (color 80%); `./shared/utils/ci_local.sh` PASO (492
  tests, cobertura 92,39%).
- SSOT afectado: `dspy_gepa_poc/flujo_intents/fast_gate_rule.py`, `dynamic_factory.py`,
  `reflexio_declarativa.py`, `config_schema.py`, `flujo_intents/make_variations.py`,
  `flujo_intents/dataset.py`, `configs/flujo_intents_fast_gate_rule_v1.yaml`,
  `datasets/flujo_intents_fast_gate.csv` (+ `variations/`), `scripts/*`,
  `tests/test_flujo_intents.py`.
- Deuda arrastrada: **D-013 resuelta**; nueva **D-015** (residuales: alto_impacto, N seeds,
  run_inference rule_derived, gold aproximado de alto_impacto en test).

### 2026-06-16 — factibilidad y solidez: alineacion al Marco + datasets balanceados + des-hardcode de ruta

Contraste contra el Marco de Gobierno (tabla oficial Solidez/Factibilidad que aporto el
usuario): **factibilidad estaba desalineada**. El Marco define 3 salidas (Avanza a Fast
Gate / Avanza con rediseno / No avanza por ahora); la implementacion tenia 4 (la extra,
`rechazo_formal`, mezclaba admisibilidad §9.2 -atributos protegidos- y dedup §7.4 dentro de
"factibilidad tecnica"). Ademas la frontera D/N no usaba el criterio del Marco
(aceptabilidad del riesgo): casos autonomos de alto impacto sin supervision estaban como
`avanza_con_redisenio` cuando el Marco los manda a `no_avanza`. Esto explica parte del
colapso de la etapa (Rob ~13-47% bajo el trivial 86,7%): criterios heterogeneos en una sola
decision + frontera cruzada = tarea no aprendible.

Decisiones del usuario y alcance:
- **Factibilidad -> 3 clases.** Se elimino `rechazo_formal`. Frontera D/N recalibrada al
  Marco: `avanza_con_redisenio` = autonomo REVERSIBLE de impacto medio (un ajuste acotado
  basta); `no_avanza` = (a) inviable tecnico o (b) riesgo no aceptable (autonomo
  IRREVERSIBLE de alto impacto sobre personas, donde el ajuste no alcanza).
- **Dataset balanceado y medible** (para macro-F1, no accuracy enganada por el holdout
  26/1/1/2): factibilidad pasa a train 12/12/12, val 8/8/8, test 8/8/8 (3 clases). El test
  es un holdout balanceado a mano (prefijo `TST-FAC-*`, escenarios distintos a train/val,
  0 fugas verificadas) porque los originales solo tienen ~4 rechazos de factibilidad reales
  y no se pueden balancear. El val sube de 15 a 24 (palanca contra el overfit de GEPA,
  seccion 11).
- **Admisibilidad / valor real / no_ia -> etapas futuras (diferido, D-014).** No se crean
  ahora.
- **Des-hardcode**: la ruta externa de los originales (`/datum1/...`) sale del codigo; se
  resuelve por `FLUJO_INTENTS_ORIGINALS_DIR`. Si no esta, las etapas que dependen de
  originales para el test (intake/solidez/fast_gate) NO se regeneran (se dejan intactas, no
  se pisan con test vacio); factibilidad (test propio en variaciones) si se regenera.

**Solidez (mismo criterio del Marco).** El Marco define solidez por 4 criterios con salida
binaria (Si/No): resultado claro (no tecnologia), valor real, sponsor accountable, ficha
completa. La implementacion tenia 3 clases; `devolucion_no_ia` ("no requiere IA") NO es
criterio de solidez del Marco -> se RETIRO (va a etapa nueva con "valor real", D-014).
`ficha completa` ya la cubre Intake. Resultado: solidez pasa a **2 clases**
(`solido` / `devolucion_reformulacion`), alineada al Si/No. `devolucion_reformulacion`
conserva los 3 disparadores que SI son del Marco (tecnologia-en-vez-de-resultado, sponsor
colectivo, metricas no medibles). Mismo rebalanceo medible que factibilidad: train 14/14,
val 10/10, test 10/10 (holdout balanceado a mano `TST-SOL-*`, 0 fugas). Val sube de 15 a
20. Como ahora usa test propio, el holdout de originales deja de hacer falta: TC-REJ-06 sale
del mapeo (diferido a la etapa de no_ia), por eso ya no es necesario "dejar no_ia para no
romper el holdout" como se penso al abrir D-014.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (alineacion de factibilidad y solidez al Marco; iter en curso).
- Includes: factibilidad a 3 clases (49 casos nuevos, frontera D/N por impacto/
  irreversibilidad) y solidez a 2 clases (38 casos nuevos, retiro de `devolucion_no_ia`) en
  `make_variations.py`; soporte de `split=test` desde variaciones y des-hardcode de la ruta
  de originales en `dataset.py`; instrucciones de ambos configs alineadas; ajuste de 2 tests
  (`REJ_STAGE_MAP`=7 sin TC-REJ-06/09/10, fuga por ficha en vez de prefijo). Excludes:
  etapas de admisibilidad/valor real/no_ia (D-014); corrida GEPA real con los datasets
  nuevos (D-012); reasignacion de TC-REJ-06/09/10.
- Validaciones: datasets regenerados (factibilidad 36/24/24 en 3 clases; solidez 28/20/20 en
  2 clases; 0 fugas verificadas en ambos); `tests/test_flujo_intents.py` 28/28; ambos
  configs cargan con AppConfig; `./shared/utils/ci_local.sh` PASO.
- Baseline SIN GEPA medido (`baseline_only.py`, `gpt-4.1-mini`, n=1, test balanceado ->
  accuracy ~= balanced accuracy ~= proxy de macro-F1):

  | Etapa | VAL | TEST | trivial (clase mayoritaria) |
  |---|---|---|---|
  | Factibilidad (3 clases, test 8/8/8) | 87,5% | 79,17% | 33,3% |
  | Solidez (2 clases, test 10/10) | 95,0% | 95,0% | 50,0% |

  Lectura: el "colapso" previo de factibilidad (Rob ~47% 4.1-mini / ~13% 5-mini "bajo el
  trivial 86,7%") era ARTEFACTO del test roto 26/1/1/2 + taxonomia cruzada (`rechazo_formal`
  mezclaba admisibilidad con factibilidad tecnica), NO debilidad del modelo ni de GEPA: con
  el Marco (3 clases) y test balanceado, el baseline sin GEPA ya da 79,17% sobre trivial
  33,3% -> la etapa SI discrimina. Solidez queda en 95% sobre trivial 50%. Caveat: numeros
  in-distribution (test de autoria propia, como train/val); el chequeo riguroso seria un set
  testigo de marco independiente (hoy solo existe para fast_gate; encaja con D-014). Estos
  baselines son la referencia contra la que comparar la corrida GEPA + `gpt-4o` (en curso por
  fuera): si GEPA no supera 79,17 / 95,0 en TEST, se repite el patron seccion 11 aun con VAL
  mayor (24 y 20).
- SSOT afectado: `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/flujo_intents/dataset.py`,
  `dspy_gepa_poc/configs/flujo_intents_triage_factibilidad.yaml`,
  `dspy_gepa_poc/configs/flujo_intents_triage_solidez.yaml`,
  `dspy_gepa_poc/datasets/flujo_intents_triage_{factibilidad,solidez}.csv` (+ `variations/`),
  `tests/test_flujo_intents.py`.
- Deuda arrastrada: D-014 (nueva, etapas diferidas: admisibilidad §9.2/§7.4 -> TC-REJ-09/10;
  valor real + no_ia -> TC-REJ-06). D-012 sigue (falta corrida GEPA por etapa, ahora sobre
  los datasets alineados).

### 2026-06-16 — GEPA por etapa sobre datasets alineados: cierre D-012

Corrida GEPA por fuera (9 runs, 13:11-13:39) sobre los datasets alineados al Marco.
Tarea `azure/gpt-4.1-mini`, profesor `azure/gpt-4o`, estrategia medium, n=1.
Columnas: VAL base/opt = pre/post GEPA; TEST = `Robustez` (holdout balanceado, metrica
no circular). Baseline = `baseline_only.py` (sin GEPA) de la entrada anterior.

| Etapa | VAL base | VAL opt | TEST (rob) | baseline TEST | trivial |
|---|---|---|---|---|---|
| Factibilidad (3 cl., 24/24) | 79,17 | 79,17 | **91,67** | 79,17 | 33,3% |
| Factibilidad (3 cl., 24/24) | 79,17 | 87,50 | **87,50** | 79,17 | 33,3% |
| Solidez (2 cl., 20/20) | 90,0 | 95,0 | **95,0** | 95,0 | 50,0% |
| Solidez (2 cl., 20/20) | 90,0 | 85,0 | 95,0 | 95,0 | 50,0% |
| Fast Gate (few-shot rico v1) | 87,5 | 100,0 | 73,33 | n/d | -- |
| Fast Gate (few-shot rico v1) | 93,75 | 93,75 | 76,67 | n/d | -- |
| Fast Gate (few-shot rico v1) | 87,5 | 93,75 | 73,33 | n/d | -- |
| Fast Gate (few-shot rico v1) | 93,75 | 93,75 | 70,0 | n/d | -- |
| Fast Gate (few-shot rico v1) | 87,5 | 87,5 | 66,67 | n/d | -- |

Lectura por etapa:
- **Factibilidad: GEPA rescatado.** Por primera vez transfiere al holdout: TEST 87,5-91,7
  vs baseline 79,17 y trivial 33,3%. Rompe el patron de la seccion 11 (de LECCIONES) en esta
  etapa. Confirma que el "colapso" previo era artefacto del test roto + taxonomia cruzada, no
  debilidad del modelo ni de GEPA: con 3 clases del Marco y test balanceado, GEPA suma valor.
- **Solidez: en techo.** TEST clavado en 95 (= baseline) sobre trivial 50%. GEPA no aporta
  margen pero tampoco rompe; una corrida bajo VAL a 85 manteniendo TEST 95 (ruido de VAL=20).
- **Fast Gate: sigue overfiteando.** VAL hasta 100 con TEST 67-77. Patron seccion 11 intacto;
  no se resuelve con budget sino con la rubrica de dominio regulado -> D-013.

- Validaciones: n/a (solo `.md`; el CI ignora `**.md`). Datos: 9 filas en
  `dspy_gepa_poc/results/experiments/metricas_optimizacion.csv` (run ids 6255d5dc, c3b702a8,
  48f8c682, 74ceb1f4, 2563e6a5, d0374562, 4e5133ae, d391500a, 501b4221).
- Deuda arrastrada: **D-012 cerrada** (GEPA corrido por etapa, factibilidad generaliza,
  solidez en techo). Queda **D-013** como frente abierto de fast_gate (rubrica dominio
  regulado) y D-014 (etapas diferidas).

### 2026-06-16 — fast_gate: auditoria de datasets y validacion externa con casos testigo

Dos trabajos de calidad de datos sobre fast_gate (y las 4 etapas), motivados por la
preocupacion de que train/val sean poco representativos.

Auditoria de clones/diversidad (las 4 etapas). Deteccion lexica (Jaccard de tokens +
union-find). Hallazgo metodologico: el Jaccard SIN remover el andamiaje de plantilla
**sobre-detecta clones de forma severa** (las fichas comparten ~la mitad de tokens en
campos de formulario). Con boilerplate removido (tokens en >=80% de las fichas), la
diversidad real es alta (solidez 45/45 escenarios distintos, fast_gate 41, factibilidad
33). Unico foco real: intake tenia un cluster de 16 fichas `incompleta` declaracion-vacia
que colapsaban porque `case()` rellena 7 campos con defaults compartidos y la declaracion
-el unico distintivo- estaba vacia. Fix: diversificar el contexto de 4 casos
(`VAR-INT-I01`/`I09`/`I15`/`I18`) manteniendo `decl=""`; el cluster bajo de 16 a 5. NO
hay fuga train/val->test en ninguna etapa (Jaccard cross-split max ~0.44) -> las
conclusiones previas no son artefacto de leakage.

Validacion externa con casos testigo. Para romper la circularidad train/val<->criterios
(ambos de autoria propia), se creo un set de 14 casos testigo etiquetados con marco
INDEPENDIENTE: EU AI Act (Art. 5 prohibido; Anexo III alto riesgo) anclado a reguladores
AR (BCRA, ENACOM, AAIP/Ley 25.326, SSN). Regla de mapeo graduada por impacto para la
frontera Rojo/Amarillo (decision del usuario: "depende del dato/impacto"). Resultado del
programa base (sin GEPA) fuera de distribucion: gpt-4.1-mini 71,4% (10/14), gpt-5-mini
92,9% (13/14). Hallazgos nuevos invisibles en el holdout interno: (a) **reversal
in/out-of-distribution** -el mejor modelo interno es el peor externo; el holdout
sobreestimaba a gpt-4.1-mini-; (b) error externo dominante **Rojo->Amarillo** (causa
real corregida 2026-06-16, ver D-013: el prompt no cuenta los 5 sies del Marco y la P3
tiene el default invertido; NO es gap de dataset por dominio regulado); (c) los 5 Negro
(incl. prohibidos) perfectos en ambos modelos. Detalle en
`docs/LECCIONES_APRENDIDAS.md` seccion 11 (con VEREDICTO de correccion al cierre).

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (calidad de datos + validacion externa fast_gate).
- Includes: des-clonado de 4 casos intake en `make_variations.py`; nuevo set testigo
  (`scripts/build_witness.py` -> `datasets/flujo_intents_fast_gate_witness.csv`) y su
  evaluador (`scripts/witness_eval.py`); ampliacion de `LECCIONES_APRENDIDAS.md` seccion
  11; este registro. Excludes: no se cambia el prompt ni la rubrica de fast_gate.
- Validaciones: auditoria lexica reproducible; eval testigo con LLM real (2 modelos);
  `./shared/utils/ci_local.sh` (ver abajo).
- SSOT afectado: `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv` (intake regenerado),
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate_witness.csv`,
  `dspy_gepa_poc/scripts/build_witness.py`, `dspy_gepa_poc/scripts/witness_eval.py`,
  `docs/LECCIONES_APRENDIDAS.md`.
- Deuda arrastrada nueva: D-013 (la rubrica fast_gate no tiene regla explicita,
  graduada por impacto, para "dominio de alto riesgo + revision humana"; el dataset no
  ensena ese patron -> Rojo->Amarillo sistematico fuera de distribucion).
- Pendiente (no bloqueante): ampliar clases minoritarias del TEST en intake/solidez/
  factibilidad (1-3 ejemplos, no medibles); medir testigo con N seeds.

### 2026-06-15 — SPEC-102: optimizacion preliminar, ablacion de framing y pilot de realismo

Primeras corridas GEPA de las 4 etapas LLM y tres experimentos de diagnostico. Todo
sobre el split real (medido, no asumido): cada etapa es 30/15/30 con train/val
balanceados por clase a mano (`VAR`) y test = originales (`TC`). Correccion: la deuda
D-012 declaraba "train 4-8 casos/etapa"; es FALSO, son 30. La causa de los resultados
malos no es volumen de train.

Hallazgo 1 (desbalance del holdout). El `test` (originales `TC`) esta dominado por la
clase "pasa": intake 28/2, solidez 26/3/1, factibilidad 26/1/1/2; solo fast_gate tiene
test balanceado (8/7/7/8). El `Rob%` del leaderboard MUST leerse contra el baseline de
clase mayoritaria (trivial), no contra `Base%`/`Delta%`. Medido asi, factibilidad
(47,8% vs trivial 86,7%) y solidez marco (83,9% vs 86,7%) quedan POR DEBAJO del trivial.
Registrado tambien como deuda en `SPEC-102`.

Hallazgo 2 (ablacion de framing). Se crearon `flujo_intents_<etapa>_neutral_v1.yaml`:
mismo dataset/optimization, instruccion SIN alusion al "Marco de Gobierno de IA", sin
`§`, sin priming de riesgo/autoridad (provenance movida a `description`). Con n=3:
intake y fast_gate empatan (framing irrelevante); factibilidad neutral (50,0%, sd 12,5)
EMPATA con marco (47,8%) y ambos colapsan bajo el trivial; solidez neutral (95,0%)
supera a marco (83,9%). El "neutral peor en factibilidad" de la primera lectura era
ruido de n=1 (un unico run de 33,3%). Conclusion: el framing NO es la palanca de
factibilidad ni fast_gate; el colapso es estructural (split/realismo), no de prompt.

Hallazgo 3 (pilot de realismo, hipotesis (3); CERRADO - REFUTADA). Se midio la brecha
`VAR` (~650 chars, sinteticos, nombre=id) vs `TC` (~1450 chars, reales), sistemica en las
4 etapas (artefacto de `make_variations.py`). Pilot acotado a solidez: se reescribieron
los 45 `VAR` con nombres reales, fichas mas ricas y sin nombre=id (VAR 671->843 chars,
0/45 nombre=id, balance y no-fuga intactos). Matriz 2x2 (prompt x datos), Rob% holdout
(trivial 86,7):

  |         | datos finos | datos realistas |
  | marco   | 83,9 (bajo) | 86,7 sd0 colapso |
  | neutral | 95,0 (OK)   | 86,7 colapso     |

El cuadrante decisivo neutral+realistas CAYO de 95,0 a 86,7: el mejor discriminador
perdio su ventaja solo por cambiar los datos. Confusion confirmada en ambos realistas:
predicen solido 29/30. Causa raiz (confirmada con longitud por clase de los TC: solido
1529, reformulacion 1039, no_ia 1162 chars): las clases de rechazo son naturalmente mas
finas y con el defecto prominente; al enriquecer las minorias se ENTERRO el defecto
decisivo (metrica vaga / sponsor colectivo / sin-IA) en contexto plausible, haciendolas
parecer solido. Veredicto: la hipotesis (3) [realismo cierra el gap] queda REFUTADA para
solidez (los datos finos generalizaban mejor, 95,0). Leccion normativa: lo que importa es
la SALIENCIA del defecto, no igualar longitud; el enriquecimiento de datos MUST mantener
las clases de rechazo finas/defecto-prominentes. Decision: NO escalar el enriquecimiento
realista a las otras 3 etapas. Mejor config de solidez = neutral+datos finos. Acciones de
cierre (este mismo dia): se revirtio el `SOLIDEZ` de `make_variations.py` a los VAR finos
y se promovio el prompt NEUTRAL a las 4 configs canonicas como base del orquestador (ver
Hallazgo 2). Eventual hipotesis nueva de "realismo asimetrico" (enriquecer solo solido,
minorias finas) queda fuera de alcance.

Hallazgo 4 (few-shot en fast_gate; mejora CONFIRMADA). Se agrego demos del trainset
(LabeledFewShot, k=8 -> cubre las 4 clases determinísticamente con seed 0) sobre el prompt
neutral, en el banco ideal: fast_gate tiene test BALANCEADO (8/7/7/8), asi que la mejora es
real y no la enmascara un colapso a clase mayoritaria. Resultado: Rob 66,7% (neutral, n=3)
-> 72,0% (few-shot, n=5: 73/77/67/77/67), +5,3pp. Y eso CON demos flacos: en el train de
fast_gate `razonamiento` y p1..p5 estan vacios (0/30), asi que los demos son ficha->color
sin razonamiento (debil para `cot`). Queda como siguiente paso "few-shot rico" (poblar el
razonamiento de los demos). Brazo en Caso aparte `flujo_intents_fast_gate_fewshot_v1.yaml`.

Bug del optimizer (hallado al perseguir candidates.json). `GEPAOptimizer` construia
`dspy.GEPA` con un try/except todo-o-nada; como esta version de dspy no acepta
`max_text_length`, el `except` caia al fallback basico y DESCARTABA todos los opcionales
(`track_stats`, `skip_perfect_score` -del fix 8a8aee4-, `use_merge`,
`candidate_selection_strategy`, `reflection_minibatch_size`, `max_merge_invocations`), que
quedaban INERTES. Fix: filtrar los opcionales por la firma real de `dspy.GEPA` y pasar solo
los soportados (los demas se omiten con warning). Con `track_stats` activo, `candidates.json`
y el bloque de evolucion en consola pasan a funcionar en runs futuros. Los runs hasta hoy
(incluido el A/B few-shot) corrieron sin esos params; el +5,3pp sigue valido porque ambos
brazos compartian el mismo defecto.

Reconocimiento de tandas: el registro por-run (`metricas_optimizacion.csv`) no guarda
hash de dataset; el leaderboard agrupa por `title`. Por eso cada cambio de contenido de
dataset SHOULD ir con tag de version en el title (`datos realistas vN`) para no mezclar
versiones bajo el mismo Caso.

Cambios:
- `dspy_gepa_poc/configs/flujo_intents_{intake,triage_solidez,triage_factibilidad,fast_gate}_neutral_v1.yaml`
  (variantes neutrales, `eval_repeats: 1`).
- `flujo_intents_triage_factibilidad.yaml`: `title` "...factibilidad y riesgo" -> "...factibilidad"
  (riesgo lo clasifica el Fast Gate; provenance al `description`). Relabel de 2 filas
  historicas en `metricas_optimizacion.csv` para no partir el Caso.
- `flujo_intents_triage_solidez_datos_v1.yaml` (marco+realistas) y
  `flujo_intents_triage_solidez_neutral_datos_v1.yaml` (neutral+realistas): brazos del pilot.
- `flujo_intents/make_variations.py`: bloque `SOLIDEZ` reescrito (45 casos realistas);
  datasets regenerados (`make_variations` + `dataset`).
- `specs/SPEC-102`: correccion de la deuda falsa (split real 30/15/30) + hallazgos.
- `reflexio_declarativa.py`: persistencia de candidatos GEPA (`build_candidates_payload`,
  `_save_candidates` -> `candidates.json` por run) para auditar las propuestas que la
  metrica NO adopto (antes solo en consola). `tests/test_candidates_payload.py` (5 tests).
  Aplica solo a runs futuros.
- Few-shot rico (siguiente paso de Hallazgo 4): plomeria para que `razonamiento` viaje de
  `make_variations` al CSV (`case()` + `_FG_RAZONAMIENTO` con 30 justificaciones del train
  de fast_gate; `dataset.py::_read_variations`/`_row`). Brazo A/B
  `flujo_intents_fast_gate_fewshot_rico_v1.yaml` (demos con razonamiento) contra el flaco
  (72,0%). Se retiro el config flaco `*_fewshot_v1` (lee el mismo CSV ya enriquecido, asi
  que re-correrlo mentiria); sus 5 runs quedan como referencia en el leaderboard.
- `dspy_gepa_poc/optimizer.py`: fix del armado de `dspy.GEPA` (filtrar opcionales por firma
  en vez de try/except todo-o-nada); reactiva `track_stats` y demas params que estaban
  inertes. Habilita `candidates.json` y la evolucion GEPA en runs futuros.
- Decision adoptada: prompt NEUTRAL como base. Las 4 configs canonicas
  `flujo_intents_{intake,triage_solidez,triage_factibilidad,fast_gate}.yaml` pasan a la
  instruccion neutral (provenance §/marco movida al `description`); el orquestador lo toma
  como `baseline`. Se retiraron las 6 variantes (`*_neutral_v1`, `*_datos_v1`,
  `*_neutral_datos_v1`) y se revirtio el dataset de solidez a VAR finos. Caveat: las
  canonicas conservan su `title`, asi que corridas futuras se mezclan con los runs marco
  historicos bajo el mismo Caso (decision explicita: marco queda como referencia).

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (sigue draft, iter 1); deuda corregida y ampliada.
- Includes: 4 configs neutrales, 2 configs de pilot de datos, rename de etapa 3,
  reescritura de `SOLIDEZ` realista, 3 analisis (desbalance, ablacion de framing,
  colapso por realismo). Excludes: enriquecimiento realista de las otras 3 etapas
  (DESCARTADO: hipotesis (3) refutada en el pilot de solidez), reporte de accuracy por
  clase en el leaderboard (hoy se calcula con script ad-hoc).
- Validaciones: `./shared/utils/ci_local.sh` PASO (480 tests, cobertura 92,39%);
  configs nuevas cargan con AppConfig; matriz de confusion de solidez verificada en vivo.
- SSOT afectado: `dspy_gepa_poc/configs/`, `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/datasets/`, `specs/SPEC-102`.
- Decision de diseno: pilot de realismo acotado a una etapa antes de escalar a las 4
  (evita reescribir 240 casos sobre una hipotesis sin validar); brazos como Caso aparte
  para A/B limpio.
- Deuda arrastrada: D-012 reformulada (el holdout esta desbalanceado y la metrica global
  enmascara colapso a clase mayoritaria; reportar accuracy POR CLASE y/o rebalancear el
  test). Pilot de realismo CERRADO (refutado); revert de datos a VAR finos y promocion del
  prompt neutral a las 4 canonicas (base del orquestador) HECHOS. Sin pendiente operativo.

### 2026-06-15 (cont.) — Few-shot rico: resultado + fix real de `candidates.json`

3 corridas de `flujo_intents_fast_gate_fewshot_rico_v1` (demos con `razonamiento`).
Resultado: Rob 73,3 / 70,0 / 76,7 -> promedio 73,33 (Delta -18,33 vs trivial 91,67).

Comparativa de los 3 niveles de few-shot en fast_gate (mismo prompt neutral, test
balanceado 4 colores):
- Sin few-shot (neutral v1): Rob 66,67
- Few-shot flaco (demos sin razonamiento, k=8): Rob 72,00
- Few-shot rico (demos con razonamiento, k=8): Rob 73,33

Lectura: rico repite la ganancia de "tener demos" (+6,7pp vs sin few-shot) pero el
razonamiento en los demos NO aporta sobre el few-shot flaco mas alla del ruido
(+1,3pp, dentro del std~3-5pp de ambos brazos). Hallazgo 4 cierra: el salto fuerte es
"agregar demos"; enriquecerlos con cadena-de-razonamiento es marginal en este caso.

Bug real de `candidates.json` (el fix de optimizer.py de esta fase NO era suficiente):
`dspy.GEPA.compile()` setea `detailed_results` (y `best_outputs`) en el PROGRAMA
DEVUELTO (`new_prog.detailed_results = ...`), no en `self` (la instancia de
`dspy.GEPA`). `GEPAOptimizer.get_detailed_results()`/`_print_stats()` leian
`self.optimizer.detailed_results`, que nunca existe -> `detailed` siempre `None` ->
nunca se imprimio "EVOLUCION GEPA" ni se escribio `candidates.json` en NINGUN run del
proyecto (verificado: 0 `candidates.json` en `dspy_gepa_poc/results/runs/`, incl. los
3 runs rico recien corridos con el fix de parametros ya aplicado).

Fix definitivo en `dspy_gepa_poc/optimizer.py`: `compile()` guarda
`self._compiled_program = optimized_program`; `get_detailed_results()`,
`get_best_outputs()` y `_print_stats()` leen de `self._compiled_program` en vez de
`self.optimizer`. Aplica a runs futuros (no retroactivo a los runs ya corridos).

Matriz de confusion en TEST (`per_field_accuracy.py --show-all`, nuevo flag, sobre los
3 runs rico = 90 predicciones, 27 errores = 70% prom., consistente con el leaderboard):

| Confusion           | Conteo | % errores |
|----------------------|-------:|----------:|
| Negro -> Rojo         |     13 |       48% |
| Amarillo -> Rojo      |      6 |       22% |
| Rojo -> Negro         |      4 |       15% |
| Verde -> Amarillo     |      4 |       15% |

Hallazgo 5: la confusion Negro<->Rojo bidireccional es el 63% de TODOS los errores
(17/27) -- el modelo no distingue confiablemente "Negro" (sin remedio) de "Rojo"
(alto riesgo gestionable), en ambas direcciones (no es solo sobre-escalada). El
patron Amarillo->Rojo (sobre-escalada, hipotesis previa) es real pero secundario
(22%). Hipotesis: el criterio Negro vs Rojo en el prompt no es operacional. Proximo
paso propuesto (no ejecutado): afinar esa descripcion en el prompt neutral + few-shot
rico, pilot manual sin GEPA, antes de gastar budget de optimizacion.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Hallazgo 4 cerrado: demos > demos+razonamiento;
  Hallazgo 5 abierto: confusion Negro<->Rojo).
- Includes: analisis de las 3 corridas rico (leaderboard + comparativa de 3 niveles de
  few-shot); fix de `optimizer.py` (lectura de `detailed_results`/`best_outputs` desde
  el programa compilado, no desde la instancia de `dspy.GEPA`); flag `--show-all` en
  `per_field_accuracy.py` + matriz de confusion completa de fast_gate (Hallazgo 5).
  Excludes: re-correr los 72 runs historicos para generar sus `candidates.json` (no
  retroactivo); el pilot de prompt Negro/Rojo (propuesto, no ejecutado).
- Validaciones: `./shared/utils/ci_local.sh` PASO (475 tests, cobertura 92,39%).
- SSOT afectado: `dspy_gepa_poc/optimizer.py`, `dspy_gepa_poc/scripts/per_field_accuracy.py`.
- Pendiente: (a) confirmar end-to-end en la PROXIMA corrida de cualquier config que
  ahora aparezca el bloque "EVOLUCION GEPA" y se escriba `candidates.json`; (b) decidir
  si se ataca Hallazgo 5 (Negro vs Rojo) con un pilot de prompt.

### 2026-06-15 (cont.) — Hallazgo 5: revision de dataset fast_gate (enfoque por casos)

Para atacar Hallazgo 5 (confusion Negro<->Rojo, 63% de errores), se descarta de
entrada la opcion de afinar la definicion Negro/Rojo en el prompt: el objetivo del
experimento es que el sistema aprenda la distincion a partir de casos, no de una
definicion hardcoded (si el enfoque por casos falla en pruebas, el pilot de prompt
queda como fallback, no descartado).

Se diagnostico un GAP de diseno en `dspy_gepa_poc/flujo_intents/make_variations.py`
(`FAST_GATE`): todos los casos Rojo de train/val tenian P5=No (revision humana por
caso), mientras todos los Negro tenian P5=Si + naturaleza financiera/restrictiva. El
dataset nunca mostro el patron "P5=Si pero moderador/excepcion -> sigue en Rojo" que
si aparece en ~4/11 casos Rojo del test holdout (`flujo_intents_fast_gate.csv`:
TC-R-02 ajuste de limites dentro de bandas + revision 48hs; TC-R-03 resoluciones
acotadas a catalogo con escalada fuera de catalogo; TC-EXT-05 y TC-RECLA-01 accion
favorable solicitada por el cliente, excepcion al criterio (b)). El modelo aprendio
la regla espuria "autonomia -> Negro". Ademas, `VAR-FG-N01` (train, Negro: "ajusta
limites de credito... log ex-post") colisionaba semanticamente con TC-R-02 (test,
Rojo, escenario casi identico pero con bandas + revision documentada).

Fuente de los criterios de "alto impacto" usados para redactar los casos nuevos
(no se copian al prompt, solo informan el dataset): `Criterios Fast Gate V3.txt` y
`RECOMENDACION_ALTO_IMPACTO_FAST_GATE.md` en
`/datum1/Descargas/Claudio/analisis/Transformacion AI-Native Org/normativa/analisis_temporal/analisis_fast_gate/`
(moderador de escalada ex-post acotada; excepcion criterio (b) para acciones
favorables solicitadas por el cliente; criterio de escala >=10% base/>=100k clientes).

Cambio minimo, sin crecer el dataset (se preserva 30 train / 16 val / 30 test,
balance 8V/8A/7R/7N train, 4/4/4/4 val):
- `VAR-FG-R07` (train, Rojo): reescrito a "ajuste automatico de limite de credito
  dentro de bandas de politica, sin discrecionalidad fuera de ellas, con revision
  sistematica del log dentro de 48hs" -- moderador completo, espejo de TC-R-02.
- `VAR-FG-R04` (train, Rojo): reescrito a "agente de reclamos que aplica
  compensaciones acotadas a un catalogo aprobado por policy; fuera de catalogo
  escala a humano" -- moderador acotado a catalogo, espejo de TC-R-03.
- `VAR-FG-R11` (val, Rojo): reescrito a "alta automatica de cliente en CRM/
  facturacion, accion favorable solicitada por el propio cliente" -- excepcion
  criterio (b), espejo de TC-EXT-05/TC-RECLA-01.
- `VAR-FG-N01` (train, Negro): reescrito a "ajuste automatico de precios/descuentos
  sobre mas del 10% de la base de clientes activos, sin bandas ni catalogo acotado"
  -- alto impacto por escala (criterio a), sin colision con el nuevo R07.

`_FG_RAZONAMIENTO` actualizado para R04/R07/N01 (few-shot rico). Datasets
regenerados con `python -m dspy_gepa_poc.flujo_intents.make_variations` +
`python -m dspy_gepa_poc.flujo_intents.dataset`.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Hallazgo 5: prueba de enfoque por casos
  antes de pilot de prompt).
- Includes: reescritura de 4 casos fast_gate (`VAR-FG-R04`, `VAR-FG-R07`,
  `VAR-FG-R11`, `VAR-FG-N01`) + `_FG_RAZONAMIENTO` correspondiente; regeneracion de
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv` y `variations/*.csv` (las 4
  etapas, por el flujo compartido). Excludes: cambios al prompt/instruction de
  `flujo_intents_fast_gate*.yaml`; el pilot de prompt (sigue como fallback).
- Validaciones: `./shared/utils/ci_local.sh` PASO (475 tests, cobertura 92,39%).
- SSOT afectado: `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv`.
- Pendiente: correr GEPA sobre fast_gate con el dataset revisado y comparar la
  matriz de confusion Negro<->Rojo contra el baseline de Hallazgo 5 (13 Negro->Rojo,
  4 Rojo->Negro de 27 errores). Si la confusion no mejora, ejecutar el pilot de
  prompt como fallback (condicion explicita del usuario).

### 2026-06-15 (cont.) — Hallazgo 5: cierre. GEPA overfittea VAL chico; gana el prompt pilot SIN GEPA

Cierre de Hallazgo 5 (confusion Negro<->Rojo). Se completaron las dos pruebas que
quedaban pendientes del bloque anterior y el resultado invierte la hipotesis de
trabajo: el problema no era el dataset ni la falta de un buen prompt, sino la
**propia optimizacion GEPA**.

Modelos de toda la serie (relevante porque el siguiente paso es repetir con otros):
- Task LM: `azure/gpt-4.1-mini`, temperature 0.1, max_tokens 4000, cache off.
- Reflection LM (GEPA): `azure/gpt-4o`, temperature 0.1, max_tokens 4000.

Experimento 3 (dataset round-2). Se reescribieron 4 casos Negro de train
(`VAR-FG-N02`/`N05`/`N06`/`N07`) para codificar explicitamente un criterio de alto
impacto cada uno (b naturaleza / b+e financiero+profiling / c irreversibilidad / e
profiling), en estilo y longitud similares a los casos Negro del holdout, mas
`_FG_RAZONAMIENTO` correspondiente. Sobre `fewshot_rico_prompt_v1`, n=3 (TEST 90):
accuracy 71,1% (64/90), Negro->Rojo 11/26 errores. Frente al experimento previo
(75,6%, Negro->Rojo 12) la accuracy global RETROCEDIO y Negro->Rojo bajo solo 1
caso (ruido). El enfoque por casos no resolvio Hallazgo 5.

Hallazgo clave (la corrida "sospechosa"). De las 3 corridas de
`fewshot_rico_prompt_v1`, la mejor en TEST (76,7%) fue la unica en la que GEPA
**dejo el prompt identico al base** (`optimized_program.json` byte-identico a la
instruction del YAML; verificado por hash). Las dos en que GEPA si expandio el
prompt (a 6,5k y 6,9k chars) fueron las peores (66,7% y 70,0%). Las tres llevaron
VAL a 100%/93,8%: GEPA sobreajusta los 16 ejemplos de val a costa de TEST.

Experimento 4 (confirmacion N seeds del prompt base SIN GEPA). Via
`python -m dspy_gepa_poc.scripts.baseline_only --config
flujo_intents_fast_gate_fewshot_rico_prompt_v1.yaml` (evalua prompt base +
few-shot rico fijo, sin compilar GEPA), N=5: TEST media 75,3%, mediana/moda 76,7%
(23/30 en 4 de 5), rango 70,0-76,7 (6,7 pp). El 76,7% no fue suerte: es el punto
de operacion estable. GEPA, en esta tarea, solo puede igualarlo (cuando no toca el
prompt) o degradarlo (cuando lo toca).

Conclusion (acotada al perfil del caso, no generalizable a cualquier clasificacion):
para clasificacion ORDINAL de severidad en 4 niveles, con frontera tacita Rojo/Negro
(criterios de alto impacto deliberadamente fuera del prompt) y VAL chico (16 ej.),
GEPA overfittea y el prompt pilot manual + few-shot rico SIN optimizacion es la
config mas fuerte y estable. Negro->Rojo (~3/corrida en el punto estable) queda como techo estructural
de `gpt-4.1-mini` en esta distincion, no atacable por dataset ni por GEPA. Detalle
metodologico en `docs/LECCIONES_APRENDIDAS.md` seccion 11.

[SDD-Check]
- Spec afectada: `SPEC-102-flujo-intents` (Hallazgo 5: cierre).
- Includes: reescritura de `VAR-FG-N02`/`N05`/`N06`/`N07` + `_FG_RAZONAMIENTO` en
  `make_variations.py`; regeneracion de datasets; nueva seccion 11 en
  `docs/LECCIONES_APRENDIDAS.md`; este registro. Excludes: no se adopta el dataset
  round-2 como mejora (no rindio); no se cambia el prompt canonico de fast_gate.
- Validaciones: experimentos 3 y 4 medidos con `per_field_accuracy.py` y
  `baseline_only.py` (LLM real). `./shared/utils/ci_local.sh` PASO (476 tests,
  cobertura 93,12%) sobre el cambio de `make_variations.py`.
- SSOT afectado: `dspy_gepa_poc/flujo_intents/make_variations.py`,
  `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv`,
  `docs/LECCIONES_APRENDIDAS.md`.
- Recomendacion registrada: config de referencia de fast_gate = prompt pilot con
  few-shot rico, SIN GEPA-prompt-optimization, con `gpt-4.1-mini`.
- Prueba multi-modelo (cerrada): se repitio la serie con Task LM `azure/gpt-5-mini`
  / Reflection `azure/gpt-5`. gpt-5-mini queda ~12-13 pp por debajo en ambas
  condiciones (sin GEPA N=5: 62,7% vs 75,3%; con GEPA n=3: 58,9% vs 71,1%) y cambia
  el modo de fallo a sobre-escalacion sistematica (Verde->Amarillo 3->12,
  Amarillo->Rojo 6->10), manteniendo Negro->Rojo en 12. El reasoning model no sube
  el techo: lo baja y descalibra. La degradacion por GEPA se sostiene con modelo
  distinto -> es del regimen (VAL=16), no del modelo. Detalle en
  `docs/LECCIONES_APRENDIDAS.md` seccion 11.
- Deuda arrastrada: ninguna nueva (corrida GEPA por etapa sigue en D-012).

### 2026-06-14 — SPEC-102: flujo-intents (atencion multipaso de intents)

Nueva capacidad `SPEC-102-flujo-intents` (draft): pipeline de 5 etapas DSPy
agnosticas (intake, triage_solidez, triage_factibilidad, fast_gate, aprobacion)
que atiende un intent del Marco de Gobierno IA hasta recomendacion + auto-Verde.
Cada etapa LLM es un `module.type: dynamic` optimizable por GEPA con la interfaz
actual (`reflexio_declarativa --config flujo_intents_<etapa>.yaml`); el Fast Gate
clasifica `ficha -> color` directo (sin matriz en codigo, `p1..p5` diagnosticos).
La etapa `aprobacion` es un mapeo por config (no se entrena). El orquestador lee
SOLO `flujo_intents/flujo_intents.yaml` y encadena con gates/skip.

Hygiene de datos: ratio por etapa ~40/20/40 (train 30 / val 15 / test 30). El test
son los originales del proyecto de gobierno (`intake_clasificacion.csv` +
`triage_rechazos.csv`) recortados a 30 estratificado; train/val son 45 variaciones a
mano por etapa (`make_variations.py`, 180 casos en total). Sin fuga: ningun original
en train/val ni variacion en test. El mapeo rechazo->etapa es explicito por id (la
columna `marcadores` del CSV original esta desalineada por `;` sin comillas).

Cambios:
- `dspy_gepa_poc/flujo_intents/` (nuevo): `ficha.py` (serializacion + normalize_color),
  `dataset.py` (builder por etapa, holdout), `make_variations.py` (casos a mano),
  `aprobacion.py` (mapeo §9.1), `orchestrator.py` (run_flow + CLI), `flujo_intents.yaml`.
- `dspy_gepa_poc/configs/flujo_intents_{intake,triage_solidez,triage_factibilidad,fast_gate}.yaml`.
- `tests/test_flujo_intents.py` (20 tests, sin LLM).
- `specs/SPEC-102-flujo-intents.md` + registro. `pyproject.toml` (per-file-ignore E501
  para el modulo de datos `make_variations.py`).

[SDD-Check]
- Spec creada: `SPEC-102-flujo-intents` (draft, iter 1).
- Includes: 5 etapas (4 LLM + aprobacion mapeo), dataset builder con holdout,
  variaciones a mano, orquestador, 20 tests, spec. Excludes: optimizacion GEPA real
  de cada etapa (pendiente), simulacion de aprobacion humana, registro en Inventario.
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + format + bandit +
  pip-audit + 469 tests, cobertura 93.12%). Configs cargan con AppConfig y datasets
  con CSVDataLoader; `run_flow` verificado en vivo (Verde/Rojo/cortes); sin fuga
  train/test verificada por test.
- SSOT afectado: `specs/` (SPEC-102 + registro), `dspy_gepa_poc/` (subpaquete y
  configs nuevos), `pyproject.toml`.
- Decision de diseno: etapas agnosticas (la logica de negocio vive en prompts y
  casos, no en codigo) para re-optimizar sin reescribir ante cambios del Marco.
- Deuda arrastrada: D-012 (nueva) — optimizar cada etapa con GEPA y medir accuracy
  en el holdout; ampliar variaciones a mano si una etapa queda starved (train actual
  4-8 casos/etapa).

### 2026-06-10 — Auditoria de docs: correccion de contradicciones P1

Auditoria de redundancia/contradicciones sobre toda la documentacion. Se
corrigieron las 4 contradicciones de mayor prioridad:

- Estado SDD unificado al SSOT (`docs/SDD_PROTOCOLO.md`, T0-T2 activos):
  `CLAUDE.md` (+ copias `AGENTS.md`/`GEMINI.md`) decia "tramos 0-1" y
  `docs/CONTRIBUTING.md` decia "Tramo 2 con esqueleto listo".
- `gepa_standalone/docs/UNIVERSAL_OPTIMIZER.md`: variables legacy `AZURE_OPENAI_*`
  reemplazadas por `LLM_*`; eliminada la seccion de override `models.task`/
  `models.reflection` (el codigo solo soporta `temperature`/`max_tokens`);
  corregida la semantica de `skip_perfect_score`; referencia muerta
  `utils/leaderboard.py` -> `./analyze leaderboard` (`shared/analysis/`);
  agregado `rag` a los tipos de adapter validos.
- `docs/GEPA_STANDALONE_EN_DSPY_ANALISIS.md`: eliminado el "Modo V1" con
  `modules.py`/`adapters/` (inexistentes); modos reales `dynamic`/`pipeline`;
  estructura de `dspy_gepa_poc/` actualizada a los archivos vigentes.
- `docs/DEVELOPMENT.md`: "Flujo de trabajo tipico" reescrito al flujo declarativo
  real (CSV + YAML + dryrun + baseline + entry point), sin `modules.py`/`data.py`/
  `examples/`.

Hallazgos restantes de la auditoria registrados como deuda D-007/D-008/D-009/D-010.

Seguimiento (mismo dia): se resolvio D-007 verificando D-003/D-004 contra codigo
e historia de git. El modo `pipeline` (`73bdd1d`, 2026-05-21) cubre literalmente
ambas: multietapa via `stages` (D-003) y gate condicional via `routing` con
ahorro de tokens (D-004). El desfase se origino el 2026-06-03 al migrar la deuda
desde el checklist sin tildar de `MEJORAS_PENDIENTES_DSPY_GEPA_POC.md`, 13 dias
despues de que el codigo ya existiera. D-003/D-004/D-007 pasan a resueltas; lo
genuinamente pendiente (tests dedicados del pipeline y ausencia de caso activo)
queda re-acotado en D-011.

### 2026-06-03 — SPEC-101: triaje de casos para N seeds (+ fix matching DSPy)

Nueva capacidad `SPEC-101-triaje-casos-nseeds`: un runner que, antes de gastar
tokens, mira los resultados previos y los prerequisitos de TODOS los casos (ambos
engines) y propone solo los que vale la pena re-correr. A diferencia de
`run_demos_gepa.sh` (lista YAML a ciegas), clasifica cada caso en
RESUELTO/DUDOSO/SIN DATOS usando solo la referencia comparable por modelo
(criterio de SPEC-100 FR-008), verifica dataset/gold y delega la corrida en
`seed_protocol`.

En el camino se encontro y corrigio un bug preexistente de `seed_protocol`: para
DSPy `ConfigInfo` filtraba el CSV solo por `case.name`, pero la columna Caso
guarda el `title` (campo case unificado). Resultado: TODOS los casos DSPy daban
"Sin filas" en el protocolo y en el triaje. Fix: `case_names = {title, name}`
para ambos engines (antes solo GEPA). El protocolo N seeds ahora tambien
encuentra el historial DSPy.

Cambios:
- `shared/utils/seed_triage.py` (nuevo): `diagnose` (pura), `_matches`,
  `target_models`, `gold_is_unverified`, `collect_diagnoses`, `print_board`,
  `main` interactivo. Constantes `TRIAGE_VARIANCE_RANGE_PTS=5`,
  `TRIAGE_MIN_REFERENCE_ROWS=3`.
- `shared/utils/run_nseeds_triage.sh` (nuevo): wrapper fino estilo run_demos.
- `shared/utils/seed_protocol.py`: `case_names` unificado a {title, name} (fix).
- `tests/test_seed_triage.py` (nuevo): 16 tests (status, matches, prerequisitos,
  deteccion de gold).
- `specs/SPEC-101-*` + registro; `docs/PROTOCOLO_N_SEEDS.md` seccion "Triaje de
  casos".

Verificado en vivo (`--list`): triage v2/v3 -> RESUELTO (techo), email_urgency ->
DUDOSO (rango Rob 40), cv_profile -> DUDOSO (mejora sin confirmar); casos DSPy ya
aparecen con su historial tras el fix.

[SDD-Check]
- Spec creada: `SPEC-101-triaje-casos-nseeds` (depende de SPEC-100).
- Includes: triaje + wrapper + fix matching + tests + spec + doc. Excludes: no
  cambia el veredicto ni la ejecucion de corridas.
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + format + bandit +
  pip-audit + 437 tests, cobertura 93.12%). Tablero verificado en vivo.
- SSOT afectado: `docs/PROTOCOLO_N_SEEDS.md`, `specs/` (SPEC-101 + registro),
  `shared/utils/seed_protocol.py` (fix).
- Retrocompatible: el fix de matching solo AMPLIA lo que matchea (antes DSPy no
  encontraba nada); no afecta GEPA. El triaje es lectura pura (no gasta API).
- Deuda arrastrada: ninguna nueva. (El fix de matching DSPy reactiva el historial
  DSPy en el protocolo; conviene re-mirar conclusiones DSPy previas que se
  hubieran sacado creyendo "sin filas".)

### 2026-06-03 — SPEC-100 iter 2: comparabilidad de modelos en el veredicto

Una prueba real de N seeds (cv_extraction_v2, GEPA) destapo un confound: la
"referencia previa" agrupaba por Caso pero NO por modelo. Las 7 filas historicas
eran `task=gpt-5-mini` y la corrida nueva salio con `task=gpt-4.1-mini` (el modelo
lo fija el `.env`, que habia cambiado). El veredicto comparaba robustez entre
modelos distintos -> medía el cambio de modelo, no la intervencion (baseline
confound, leccion 10).

Fix (FR-008 en `SPEC-100`): `filter_reference_by_models` conserva de la referencia
previa solo las filas con el mismo par (`Modelo Tarea`, `Modelo Profesor`) que el
lote nuevo, y `report()` avisa con `[WARN]` cuantas excluyo. Si no queda ninguna
comparable -> `SIN REFERENCIA`. Verificado ademas en vivo: al re-correr con
`LLM_MODEL_TASK=azure/gpt-5-mini` (override de env, gana sobre `.env`), las 2 filas
gpt-4.1-mini de la corrida previa se auto-excluyen y la comparacion queda entre
gpt-5-mini homogeneo.

Cambios:
- `shared/utils/seed_protocol.py`: columnas `Modelo Tarea`/`Modelo Profesor`,
  helper `_models`, funcion pura `filter_reference_by_models`, filtrado + `[WARN]`
  en `report()` (incluye aviso de mezcla en `--report-only`).
- `tests/test_seed_protocol.py`: clase `TestComparabilidadModelos` (3 tests).
- `specs/SPEC-100-veredicto-senal-ruido.md`: FR-008, SC-005, escenario y coverage
  mapping; iteracion 1 -> 2. `specs/SPECS_REGISTRY.md`: Iter 2.
- `docs/PROTOCOLO_N_SEEDS.md`: paso de comparabilidad en el flujo y subseccion
  "Comparabilidad de modelos (prerequisito)".

[SDD-Check]
- Spec leida/editada: `SPEC-100-veredicto-senal-ruido` (iter 2; FR-008/SC-005).
- Includes: filtrado por modelo + WARN + tests + spec + doc. Excludes: no se toca
  `verdict` (sigue siendo pura sobre agregados ya filtrados) ni la ejecucion.
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + format + bandit +
  pip-audit + tests). Verificacion en vivo con corrida real gpt-5-mini.
- SSOT afectado: `shared/utils/seed_protocol.py`, `docs/PROTOCOLO_N_SEEDS.md`,
  `specs/SPEC-100-*` y `specs/SPECS_REGISTRY.md`.
- Retrocompatible: si el CSV no trae columnas de modelo, `_models` devuelve
  ('', '') y el filtro es no-op (no excluye nada). Salida adicional solamente.
- Deuda arrastrada: ninguna nueva.

### 2026-06-03 — Veredicto senal-vs-ruido automatico en seed_protocol

El protocolo de N seeds reportaba media/rango/desvio y gap val-test, pero la
lectura "mejoro o es ruido?" la hacia la persona a mano (criterio en prosa en
`docs/PROTOCOLO_N_SEEDS.md`). Se codifica ese criterio en una funcion pura
`verdict()` que emite un veredicto primario (MEJORA/REGRESION/RUIDO/SIN
REFERENCIA, por solapamiento de rangos de Robustez contra la referencia previa)
mas flags independientes (SOBREAJUSTE si gap>3, TECHO si baseline>=85 y delta
plano, ESTABILIZA si cae la varianza). Umbrales como constantes nombradas
(`GAP_OVERFIT_PTS=3`, `CEILING_BASELINE_PTS=85`, `NOISE_EPS_PTS=0.5`).

Ademas se renombra el concepto "vara" -> "referencia previa" en todo el codigo y
docs (decision del usuario): mas explicito y menos jerga.

Cambios:
- `shared/utils/seed_protocol.py`: constantes de umbral, `Verdict` (dataclass),
  `verdict()` (pura) y `_scaled()`; render del veredicto en `report()`; el `3`
  hardcodeado pasa a `GAP_OVERFIT_PTS`; rename "vara" -> "referencia previa".
- `tests/test_seed_protocol.py` (nuevo): 11 tests de `verdict()` cubriendo cada
  primario, cada flag, coexistencia, escala 0-1->0-100 y render.
- `docs/PROTOCOLO_N_SEEDS.md`: seccion "Veredicto automatico" con tabla de
  etiquetas y umbrales; rename; matiz en "Que NO hace" (es heuristico por
  rangos, no test de significancia formal).

La capacidad se formaliza ademas como `SPEC-100-veredicto-senal-ruido` (estado
active), que estrena el formato hibrido de spec y cierra D-002.

[SDD-Check]
- Spec leida/creada: `SPEC-100-veredicto-senal-ruido` (nueva; primera spec de
  capacidad del proyecto, registrada en `specs/SPECS_REGISTRY.md`).
- Includes: funcion `verdict` + flags + tests + doc + SPEC-100. Excludes: no se
  toca la ejecucion de corridas (`run_seeds`), el scoring ni el formato del CSV.
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + format + bandit +
  pip-audit + 419 tests, cobertura 93.12%). +11 tests nuevos. Coverage mapping
  de SPEC-100 verificado contra `tests/test_seed_protocol.py`.
- SSOT afectado: `docs/PROTOCOLO_N_SEEDS.md`, `shared/utils/seed_protocol.py`,
  `specs/SPECS_REGISTRY.md` y `docs/SDD_PROTOCOLO.md` (Tramo 2 -> activo).
- Retrocompatible: solo agrega salida (la seccion "Veredicto"); no cambia los
  numeros ni la ejecucion. `--report-only` y el flujo de corridas intactos.
- Limite registrado: el veredicto es heuristico (solapamiento de rangos +
  umbrales fijos), NO un test de significancia formal; es el criterio
  conservador del proyecto para N chico. El umbral TECHO=85 es una eleccion (la
  leccion 8 dice ">80"); se mitiga exigiendo baseline alto Y delta plano juntos.
- Deuda arrastrada: ninguna nueva; cierra D-002.

### 2026-06-03 — Poda del doc efimero de mejoras pendientes

Se elimina `docs/MEJORAS_PENDIENTES_DSPY_GEPA_POC.md`. Era un documento efimero
(fechado 2026-02-08) cuyo diagnostico ya estaba caduco: reportaba 45 tests / 19%
de cobertura cuando el CI actual corre 408 tests / 93%, y sus Tier 1-3 sobre CI,
tests de adapters, tests de `shared/analysis/` y creacion de SSOTs
(`ARCHITECTURE.md`/`CONTRIBUTING.md`/`DEVELOPMENT.md`) ya estaban cumplidos. Un
doc con la mayoria de su contenido contradiciendo el estado real es un
anti-patron SSOT.

Lo vivo se migro a deuda arrastrada antes de borrar: T4-1 -> D-003 (multietapa),
T4-2 -> D-004 (logica condicional), T2-2 -> D-005 (naming `dspy_gepa_poc`),
T3-4 -> D-006 (duplicacion restante). El resto del doc (resumen ejecutivo,
estado actual, tiers cumplidos) se descarta por caduco. Las "Fortalezas
(Mantener)" ya son invariantes en `docs/ARCHITECTURE.md`; no se duplican aqui.

[SDD-Check]
- Spec leida: n/a (mantenimiento de documentacion; sin spec de capacidad asociada).
- Includes: 4 deudas nuevas (D-003..D-006), baja del doc efimero, limpieza de su
  referencia en `00-INDEX.md`. Excludes: sin cambios de codigo ni de specs.
- Validaciones: n/a (solo `.md`; el CI ignora `**.md`).
- SSOT afectado: `historial/sdd.md` (este archivo) y `00-INDEX.md`.
- Deuda arrastrada: 4 nuevas (D-003..D-006), trasladadas desde el doc eliminado
  para que no se pierdan por olvido. D-003 sigue siendo la candidata a estrenar
  el formato de spec (ligada a D-002).
- Riesgos: ninguno; el contenido eliminado era diagnostico caduco o ya cubierto
  en otros SSOTs.

### 2026-06-02 — Fix: salida garabateada de los entry points en Git Bash/mintty

Sintoma: al correr los runners (`run_dspy_total.sh`, `run_demos_gepa.sh`) en
mintty (Git Bash, `MSYSTEM=MINGW64`) las lineas se pisaban entre si (cabeceras
sobreescritas por colas de otras lineas). El mismo entry point con stdout
redirigido a archivo sale perfecto (`cat -A` sin un solo `^M`).

Causa raiz: `python.exe` es un binario nativo de Windows y mintty usa un pty
estilo Unix; Git Bash los conecta con un puente pipe que reordena/retiene la
salida de Python y la mezcla con los `echo` del shell. No es `\r` en los datos
ni buffering de Python: por eso `PYTHONUNBUFFERED`, `stdbuf` y `newline` no lo
arreglan (ninguno toca el puente).

Cambios:
- `dspy_gepa_poc/run_dspy_total.sh` y `gepa_standalone/run_demos_gepa.sh`: helper
  `run_py()` que envuelve la llamada a `python` con `winpty` (incluido en Git
  Bash) cuando stdout es terminal (`[ -t 1 ]`) y winpty existe; si esta
  redirigido ejecuta directo. Ademas re-exec bajo `stdbuf -oL -eL` y
  `PYTHONUNBUFFERED=1` para ordenar el modo redirigido a archivo.
- `shared/display/formatting.py`: helper SSOT `configure_stdio()` (exportado por
  `shared/display`) que hace `reconfigure(encoding="utf-8", newline="\n",
  line_buffering=True)` sobre stdout/stderr. Invocado al inicio de `main()` en
  ambos entry points. El `encoding="utf-8"` evita el crash cp1252 al redirigir.

[SDD-Check]
- Spec leida: n/a (correccion de entorno/observabilidad; sin spec asociada).
- Includes: `run_py`/winpty en ambos `.sh`, `configure_stdio` y su cableado.
  Excludes: no se toca logica de optimizacion ni metricas.
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + security + 408 tests,
  cobertura 93%); `bash -n` OK en ambos `.sh`. El render bajo winpty se valida
  manualmente en mintty (no automatizable en CI Linux).
- Retrocompatible: en Linux/CI `winpty` no existe -> `run_py` ejecuta directo;
  `newline="\n"` es no-op (default) y `stdbuf` es nativo de coreutils.
- Deuda arrastrada: ninguna nueva.
- Riesgos: depende de `winpty` presente en Git Bash; alternativa documentada es
  usar Windows Terminal/conhost donde `python.exe` nativo funciona sin puente.

### 2026-06-02 — Logs unificados: prompts, evolucion GEPA y caracteres ASCII

Se nivela la salida de los dos motores hacia una vision unica y se eliminan los
caracteres no estandar que rompian en consolas Windows (cp1252).

Cambios:
- `shared/display/formatting.py`: nuevos helpers SSOT `print_prompt`,
  `format_candidate`, `print_gepa_evolution` (mejor de cada etapa, prompt
  completo) y `print_gepa_search_stats` (candidatos, metric calls, mejor idx).
- `dspy_gepa_poc`: el entry point ahora muestra PROMPT INICIAL/ORIGINAL/OPTIMIZADO,
  la evolucion de GEPA y las stats de busqueda, leidas de `detailed_results`
  (`GEPAOptimizer.get_detailed_results`). Antes DSPy no exponia nada de esto.
- `gepa_standalone`: migra sus `print` ad-hoc de prompts a `print_prompt` y suma
  los mismos bloques de evolucion y stats (misma fuente `GEPAResult`).
- Limpieza de caracteres no estandar en codigo que emite logs: `shared/llm/config.py`
  (`->` en describe) y `shared/utils/check_deployments.py` (`[OK]`/`[X]`/`-`/`->`).

[SDD-Check]
- Spec leida: n/a (mejora de observabilidad; sin spec de capacidad asociada).
- Includes: helpers de display, cableado en ambos entry points, limpieza ASCII.
  Excludes: no se toca la logica de optimizacion ni las metricas; el `•` en CVs
  sinteticos (`build_cv_profile.py`) y los `→` en docstrings de tests quedan
  (son datos/documentacion, no salida de logs).
- Validaciones: `./shared/utils/ci_local.sh` PASO (lint + security + 408 tests,
  cobertura 93%).
- SSOT afectado: `shared/display/formatting.py` (SSOT de formato de terminal).
- Derivados: ninguno; las descripciones de prompts intermedios son post-hoc desde
  `detailed_results`, no se agrega flag `--verbose` a DSPy (decision: prompts
  completos siempre, mejor de cada etapa).
- Deuda arrastrada: ninguna nueva.
- Riesgos: si una version futura de `gepa`/`dspy` renombra `candidates` o
  `val_aggregate_scores`, los bloques se degradan a un `[WARN]` (DSPy) o no se
  imprimen; el resto del run no se ve afectado.

### 2026-06-01 — Adelgazamiento de entry files: extraccion a SSOTs

Se aplica el principio SSOT del propio repo a los entry files, siguiendo el modelo
del testigo `agent-test-suite` (entry files finos + detalle en `docs/`). Motivado
por dos sintomas: (a) el pipeline local `shared/utils/ci_local.sh` no se aplicaba
porque no estaba documentado como paso canonico; (b) triplicacion CLAUDE/AGENTS/
GEMINI con drift real (GEMINI tenia `split=dev` contra `val` correcto en
`csv_validator.py`).

Cambios:
- Nuevos SSOTs: `docs/DEVELOPMENT.md` (setup, comandos, pipeline local, entry
  points), `docs/ARCHITECTURE.md` (patrones e invariantes), `docs/CONTRIBUTING.md`
  (convenciones y workflow).
- Entry files reducidos a reglas-gatillo + protocolo de navegacion hacia los
  SSOTs. CLAUDE/AGENTS/GEMINI quedan identicos (regenerados por copia).
- `00-INDEX.md`: registra los 3 SSOTs nuevos y corrige la descripcion del entry.
- Se corrige la invariante `split`: `train`/`val`/`test` (fuente:
  `shared/validation/csv_validator.py` `VALID_SPLITS`).

[SDD-Check]
- Spec leida: n/a (cambio de documentacion; no hay spec de capacidad asociada).
- Includes: extraccion de Desarrollo/Patrones/Invariantes/Convenciones a docs/,
  entry files finos, 00-INDEX actualizado. Excludes: sin cambios de codigo.
- Validaciones: pendiente correr `./shared/utils/ci_local.sh` (CI ignora `**.md`,
  pero se corre para confirmar entorno sano).
- SSOT afectado: 3 docs nuevos + 00-INDEX.md + 3 entry files.
- Derivados: memoria de feedback `local_ci_pipeline` repunteada a DEVELOPMENT.md.
- Deuda arrastrada: ninguna nueva.
- Riesgos: los 3 entry files MUST mantenerse identicos a mano (decision explicita
  de no usar stubs); riesgo de drift futuro si se edita uno solo.

### 2026-06-01 — Tramo 2 esqueleto: registro de specs de capacidad

Se crea `specs/SPECS_REGISTRY.md` (vacio, solo capacidades) y la plantilla de
spec hibrida en `docs/SDD_PROTOCOLO.md`, siguiendo el modelo del testigo
`agent-test-suite`: specs de capacidad en `specs/`, docs en `docs/`, ambos unidos
por el Mapa de SSOTs de `00-INDEX.md` sin duplicarse. No se migra ningun doc ni
codigo existente. La primera spec real queda pendiente (D-002) hasta que aparezca
una capacidad nueva donde estrenar el formato.

### 2026-06-01 — Tramo 1 activo: circuito de aprendizaje

Se crea este archivo (`historial/sdd.md`) con la seccion *Deuda arrastrada*,
adoptando el mecanismo anti-cascada del proyecto testigo `agent-test-suite`
(ver `../../analisis/SDD/software/COMPARATIVA-SPECKIT-VS-TESTIGO.md`). Diferencia
clave frente a Spec Kit: el feedback bidireccional no queda como principio a
disciplina, sino instrumentado en un artefacto obligatorio.

Se inicializa la tabla con dos deudas reales preexistentes (D-001 datasets v2,
D-002 Tramo 2 SDD).

### 2026-06-01 — Tramo 0 activo: convenciones de salida

Alta del SSOT `docs/SDD_PROTOCOLO.md` y de la seccion "Protocolo SDD" en los tres
entry files (CLAUDE.md / AGENTS.md / GEMINI.md). Convenciones: bloque
`[SDD-Check]` por entrega, marcador `[NEEDS CLARIFICATION]`, lenguaje normativo
MUST/SHOULD/MAY. No invasivo: sin cambios en codigo ni estructura.
