# Historial SDD — deuda abierta y log en curso

Punto de entrada del historial. Contiene solo lo vigente; lo cerrado se conserva
literal en otros archivos. SSOT del protocolo: `../docs/SDD_PROTOCOLO.md`.

| Archivo | Contenido |
|---|---|
| `historial/sdd.md` | Deuda abierta y entradas de entregas en curso |
| `historial/deuda_resuelta.md` | Deuda cerrada, con fecha y cierre |
| `historial/archivo/AAAA-MM.md` | Entradas cerradas del log, por mes |

Reglas:

- Cuando un bloque `[SDD-Check]` deja "Deuda arrastrada" distinta de "ninguna",
  ese item MUST aparecer en la tabla de abajo. Un pendiente no desaparece por
  olvido: sigue listado hasta que se cierra o se descarta con justificacion.
- Al resolver una deuda, su fila MUST pasar a `historial/deuda_resuelta.md` con
  la fecha y el cierre.
- Las entradas del log se fechan (`### YYYY-MM-DD — titulo`) y dicen que cambio y
  por que. Al cerrar la entrega, su entrada MUST pasar al inicio del archivo de
  su mes (debajo de `<!-- LOG -->`), sin reescribirse.
- Para una entrada o un `D-NNN` que no este aca, buscar con
  `grep -rn "D-NNN" historial/` y leer solo ese tramo. Los archivos mensuales
  SHOULD NOT leerse completos.
- Las entradas archivadas conservan las rutas de su epoca. Equivalencias con las
  actuales: entrada 2026-12-16 de `historial/archivo/2026-12.md`.
- Las ideas sin compromiso no son deuda: van a `docs/IDEAS.md`.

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
| D-039 | Observaciones preventivas del fix RAG `judge_max_tokens` (E4.2, 2026-12-02): (a) los topes fijos `SimpleRAGAdapter.task_max_tokens=400` y `SimpleSQLAdapter.task_max_tokens=200` no presentan cortes en los datasets actuales (`rag_qa.csv`, `text_to_sql.csv`), pero quedan expuestos (2026-12-17: primer corte real en RAG, `val-13` de `rag_qa_v4.csv`; en RAG ya se configura con `adapter.task_max_tokens`, SPEC-130 FR-007; falta SQL) si se corren datasets de respuestas largas o queries multi-CTE con `thinking=off` (donde SPEC-103 FR-006 no eleva a `16000`); (b) la verificacion empirica en API real de `claude-sonnet-5-5` con `LLM_THINKING_JUDGE=off` (`between_tools`) y `judge_max_tokens=600` queda opcional si se re-corre el brazo `E4.2` | Fix RAG `judge_max_tokens` / E4.2 (`docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md`) | **Abierta solo por (a) (baja / preventiva).** **(b) cerrada 2026-12-03:** piloto `E4.2` post-fix (`N=1`, run `99d3bd28`, `$0.4600`) verificado en API real con `thinking_param={"type": "between_tools"}` y `max_tokens=600` (`70/70` llamadas del juez con `0` cortes `presupuesto`, `0` fallas, `4/4` val y `2/2` test evaluados) |
| D-040 | El 429 de Gemini informa la espera en el cuerpo (`RetryInfo.retryDelay`) y no en un header; LiteLLM 1.108.5 no lo interpreta, asi que SPEC-115 usa el backoff sin header y puede esperar de mas o de menos. Leerlo exigiria interpretar el cuerpo del error en el punto de llamada | SPEC-125 (Contexto, 2026-12-04) | Abierta. Excluida de SPEC-125; revisar si los 429 de Gemini cortan corridas |
| D-041 | Un 400 de seguridad de Gemini (`INVALID_ARGUMENT`, "blocked due to safety reasons") sale de LiteLLM 1.108.5 como `BadRequestError` y SPEC-104 lo clasifica `configuracion`, que aborta la corrida; la causa real es de entrada. Payload armado con el formato de error de Google, no capturado de la API real | SPEC-125 fase 1 (verificacion sin red, 2026-12-05) | Abierta. Confirmar con un payload real si aparece en SC-003 |
| D-042 | Un 200 de Gemini con `promptFeedback.blockReason` y sin `usageMetadata` hace fallar el parser de LiteLLM 1.108.5 (`KeyError`) y sale como `APIConnectionError`: SPEC-104 lo clasifica `infraestructura`, reintenta 3 veces y registra la causa equivocada. Con `usageMetadata` el mismo bloqueo sale bien (`filtro_salida`) | SPEC-125 fase 1 (verificacion sin red, 2026-12-05) | Abierta. No se parchea LiteLLM (Alcance de SPEC-125) |
| D-044 | Vulnerabilidades de `orjson` sin version corregida (PYSEC-2026-4403 a PYSEC-2026-4406), exceptuadas por ID en `pip-audit` (`shared/utils/ci_local.sh` y `.github/workflows/ci.yml`). Es dependencia transitiva (`dspy` 3.5.0 pide `orjson>=3.9.0`); la ultima publicada, 3.13.0, esta afectada por las cuatro, y la 3.11.7 del `.venv` por todas menos 4404. El repo no importa `orjson`; `dspy` lo usa al guardar y cargar programas, en cache (desactivada en `shared/llm/dspy_lm.py`), streaming y algunos optimizadores | Reordenamiento de docs (2026-12-16) | Abierta. Riesgo aceptado por el usuario el 2026-12-16. Mientras tanto, SHOULD NOT cargar programas DSPy de origen no confiable. Al publicarse una version corregida: exigirla en `requirements.txt`, quitar las cuatro excepciones de ambos archivos y cerrar |
| D-045 | Resultados historicos de `rag_optimization` invalidos: hasta el 2026-12-16 `SimpleRAGAdapter` leia `context` y `answer` del nivel superior del ejemplo, pero `load_gepa_data` los deja en `extracted`. El estudiante respondia con contexto vacio y el juez puntuaba con la respuesta ideal vacia y sin ver el contexto. Afecta las 136 filas de RAG de `gepa_standalone/results/experiments/metricas_optimizacion.csv` (el origen es la version inicial del repo, `883e0b6`), y con ellas `E3a.4`, `E4`, `G4`, `B0`/`B1` y el piloto con profesor `claude-fable-5-2` (`5b4998f4`). El codigo ya esta corregido (test `tests/test_rag_loader_to_adapter.py`). Baseline valido medido con `rag_optimization_v2` (ver log, 2026-12-16) y piloto GEPA `N=1` (`7bd16010`), sin mejora demostrada. Con 10 casos de train mas dificiles (v3) el prompt inicial obtiene 97.67%: no se corrio GEPA con ese estudiante. Con `gpt-4.1-mini` el piloto (`a494ac0f`) si mejora val; en el set ciego `rag_qa_blind_v1` no hubo margen (20/20 sin GEPA). En el set ciego `rag_qa_blind_v2`, mas dificil, la mejora no se confirma | Piloto con profesor Fable 5.2 (2026-12-16) | Abierta. Al re-medir: (a) MUST usarse un `case.name`/`case.title` nuevo, porque la comparabilidad de SPEC-100 filtra por modelos y versiones y tomaria las filas invalidas como referencia; (b) y (c) cumplidos el 2026-12-16: test ampliado a 20 casos y baseline sin GEPA medido. Set ciego mas dificil medido el 2026-12-17: el prompt `a494ac0f` empeora a `gpt-4.1-mini` (7/20 contra 16/20). Gold de `train-10` a `train-19` revisado el 2026-12-17. Solo queda decidir el cierre |

## Log en curso

### 2026-12-16 — Fix del caso RAG: contexto y respuesta ideal llegaban vacios

- Sintoma: el prompt que escribio `claude-fable-5-2` como profesor afirmaba que el contexto vacio "es frecuente"; las 15 filas de `rag_qa.csv` tienen contexto.
- Causa y alcance: ver `D-045`.
- Codigo: `gepa_standalone/adapters/simple_rag_adapter.py` lee `extracted`, valida el lote completo antes de la primera llamada (`ValueError` si falta pregunta, contexto o respuesta) y pasa el contexto al juez, cuyo prompt ya pedia evaluar contra el.
- Tests: `tests/test_rag_loader_to_adapter.py` recorre loader y adapter reales. Los ejemplos de los tests previos usaban una forma que el loader no produce y por eso no lo detectaron; se pasaron a la forma real.
- Docs: aviso en los analisis, planes y guias que citan resultados de RAG; los numeros historicos no se modificaron.

### 2026-12-16 — Programa Fable 5.2 y evaluacion de un solo split

- Resultados y plan: `docs/experiments/EXPERIMENTOS_FABLE.md` (`P1`..`P3` y `S0`..`S3` cerrados).
- `dspy_gepa_poc/scripts/baseline_only.py`: `--split val|test` evita pagar el conjunto que no se necesita y `--output` guarda score, costo y respuestas por caso para auditar el gold. Sin flags se comporta igual que antes.

### 2026-12-16 — Baseline RAG v2, primera medicion valida tras D-045

- Datos: `rag_qa_v2.csv` (9 train, 10 val, 20 test), con politicas en los casos nuevos que no aparecen en train. Config `rag_optimization_v2.yaml`, `eval_repeats: 3`. Casos aprobados por el usuario; cambia el gold del perro de terapia respecto de `rag_qa.csv`. La columna `gold_verificado` sigue en `no`.
- Herramienta: `gepa_standalone/scripts/baseline_only.py` (tests en `tests/test_gepa_baseline_only.py`). No escribe en el CSV de metricas.
- Juez `claude-sonnet-5-5 medium`, sin GEPA, `0` casos `NE`, costo total `$0.74`. Rango entre las 3 repeticiones, entre parentesis:

| Estudiante | Val | Test | Costo |
|---|---:|---:|---:|
| `claude-haiku-5-5 low` | 89.00% (2.5 pp) | 90.67% (2.2 pp) | `$0.38` |
| `gemini-3.5-flash-lite low` | 87.50% (8.0 pp) | 85.42% (5.7 pp) | `$0.36` |

- `flash-lite` comete errores de razonamiento intermitentes: `test-08` (resta de dias), `test-09` (plazo de 60 dias) y `test-18` (umbral de 15 kg). `haiku` llega casi siempre a la conclusion correcta; solo `test-13` baja de 0.5 en una repeticion. El resto de su perdida son agregados que no estan en el contexto, que el juez descuenta.
- El prompt inicial pide usar "conocimiento general", lo que favorece esos agregados. No es un techo (menos de 95%), pero el margen de `haiku` es sobre todo de estilo.
- Respuestas por caso: `gepa_standalone/results/baselines/rag_v2_*.json` (no versionado).

### 2026-12-16 — Piloto GEPA RAG v2 (`N=1`, run `7bd16010`)

- `T=gemini-3.5-flash-lite low`, profesor y juez `claude-sonnet-5-5 medium`, `$0.76`, 4 reflexiones, `0` `NE`.
- Val 87.67% -> 87.17%. Test 89.33%, contra 85.42% del baseline medido aparte. Con `N=1` y val sin mejora, la diferencia no esta demostrada.
- Errores que motivaron el piloto: `test-08` (0.28 -> 0.85) y `test-18` (0.50 -> 1.00) mejoran en las 3 repeticiones; `test-09` (plazo de 60 dias) sigue fallando (0.28 -> 0.03). `test-13` falla ahora en 1 de 3.
- Limite del diseno: el prompt inicial ya obtiene entre 93% y 100% en los lotes de train usados, asi que el profesor casi no ve fallos. El prompt optimizado pide brevedad y eso resta detalles que el gold espera (`val-01`, `val-04`, `test-16`).
- Antes de mas seeds SHOULD ampliarse train con casos de plazos, topes acumulados y condiciones combinadas, sin reutilizar las politicas de val y test.

### 2026-12-16 — RAG v3: train dificil probado sin GEPA, piloto no corrido

- `rag_qa_v3.csv` agrega a v2 10 casos de train (plazos, topes usados en parte, condiciones combinadas) con politicas ausentes en val y test. Config `rag_optimization_v3.yaml`.
- Regla fijada antes de medir: correr GEPA solo si al menos 3 de los 10 promediaban menos de 0.75. Resultado: 97.67% con `gemini-3.5-flash-lite low` (3 repeticiones, `$0.10`) y `0` casos bajo 0.75. No se corrio GEPA.
- Lectura: los fallos de `flash-lite` en test (`test-08`, `test-09`, `test-18`) son puntuales; casos del mismo tipo salen bien con el prompt inicial.
- Costo de tarea por 1k consultas en el baseline v2: `claude-haiku-5-5 low` `$0.21`, `gemini-3.5-flash-lite low` `$0.37`.

### 2026-12-16 — Baseline RAG v2 con `azure/gpt-4.1-mini`

- Mismo juez y `eval_repeats: 3`, `$0.30`. Test 89.58% (3.0 pp), val 77.04% (12.2 pp) sobre 9 de 10 casos. Costo de tarea: `$0.17` por 1k consultas.
- Filtro de Azure: bloquea siempre `val-01` (falso positivo, categoria `sexual` con severidad `high` sobre el tope de cenas de equipo). Aborta la corrida con el umbral por defecto; se midio con una copia temporal de la config con `failures.thresholds.filtro_salida.task: 0.2`. El caso queda `NE`.
- Val sin `val-01`, para comparar sobre los mismos 9 casos: `haiku` 87.78%, `flash-lite` 86.11%, `gpt-4.1-mini` 77.04%.
- Fallo sistematico: cuando el contexto no dice algo, lo completa con una inferencia (`val-02`, `val-03`, `val-07`, `test-15`). Tambien falla `test-09` en las 3 repeticiones. Train tiene un solo caso de informacion ausente (`train-04`).

### 2026-12-16 — Piloto GEPA RAG v3 con `azure/gpt-4.1-mini` (`N=1`, run `a494ac0f`)

- Cambios en `rag_qa_v3.csv`, aprobados por el usuario: `val-01` (bloqueado por Azure) se reemplaza por `val-11`, y train suma 4 casos de informacion ausente (23 en total). Test no cambia. `val-11` da 1.00 en los tres estudiantes; val sobre los mismos 10 casos, sin GEPA: `haiku` 89.00%, `flash-lite` 87.50%, `gpt-4.1-mini` 79.33%.
- Piloto con profesor y juez `claude-sonnet-5-5 medium`, `$0.75`, 4 reflexiones, `0` bloqueos, `0` `NE`.
- Val 76.33% -> 89.67%, con rangos entre repeticiones disjuntos (`[75.0..77.5]` y `[87.0..91.0]`). Test 91.75% `[91.5..92.2]`, contra 89.58% `[88.0..91.0]` del baseline medido aparte.
- Corrige: informacion ausente (`val-03`, `val-07`, `test-15`) y plazo de 60 dias (`test-09`, 0.07 -> 1.00). Empeora: `test-07` (1.00 -> 0.50, empieza con "No" y despues concede la licencia), `test-12` y `test-16` (omiten calculos).
- El prompt pasa de 160 a 4717 caracteres; costo de tarea estimado `~$0.6` por 1k consultas, contra `$0.17` sin GEPA y `$0.21` de `haiku` sin GEPA.
- Limites: `N=1`, y los casos de train se eligieron despues de ver los fallos de val y test. MUST confirmarse con casos no vistos antes de afirmar una mejora.

### 2026-12-16 — Set ciego RAG y comparacion con el profesor

- `rag_qa_blind_v1.csv`: 20 casos con 5 politicas nuevas, aprobados por el usuario. MUST NOT usarse para optimizar. Cada combinacion responde 3 veces; costo total `$1.45`.
- Metrica principal: conclusion correcta, clasificada por Claude a mano y sin ver el modelo. Regla previa: mejora confirmada si GEPA acierta al menos 3 casos mas; con 18 o mas aciertos de partida, "sin margen".

| Estudiante y prompt | Casos correctos | Respuestas correctas | Juez `sonnet` | Juez `haiku` |
|---|---:|---:|---:|---:|
| `gpt-4.1-mini`, inicial | 20/20 | 59/60 | 97.75% | 94.17% |
| `gpt-4.1-mini`, GEPA (`a494ac0f`) | 20/20 | 60/60 | 98.17% | 94.58% |
| `sonnet-5-5 medium`, inicial | 20/20 | 60/60 | 87.50% | 75.92% |
| `sonnet-5-5 medium`, GEPA | 20/20 | 60/60 | 99.92% | 99.58% |

- Veredicto: **sin margen**. La mejora de GEPA no queda confirmada ni descartada: el set resulto facil. Unico error: `blind-08`, 1 de 3, `gpt-4.1-mini` con prompt inicial.
- El puntaje del juez no mide solo acierto: `sonnet` con prompt inicial acierta todo y saca el peor puntaje, porque agrega consejos fuera del contexto. Ambos jueces coinciden, asi que no es un sesgo del juez `sonnet` a favor propio.
- Para medir accuracy hace falta un set mas dificil, filtrado antes con el prompt inicial.

### 2026-12-17 — Baseline de GEPA: solo los roles que usa, y gold de RAG

- `gepa_standalone/scripts/baseline_only.py` ya no valida ni registra al profesor (SPEC-106 FR-005, iteracion 5): usa tarea y, en RAG, juez. Un juez heredado se sondea, porque nadie sondeo antes esa conexion.
- `gold_verificado` pasa a `si` en `rag_qa_v2.csv` y `rag_qa_v3.csv`, con aprobacion del usuario. Quedan en `no` los 10 casos dificiles de train de v3 (`train-10` a `train-19`), cuya revision se posterga (`D-045`).
- Tests nuevos: limite de tasa (salida 75), aborto, split vacio, config v3, y set ciego sin preguntas ni contextos en comun con los otros CSV.

### 2026-12-17 — Baseline de GEPA: evaluar prompts guardados y guardado parcial

- `gepa_standalone/scripts/baseline_only.py` suma `--prompt` (el `final_prompt.txt` de un run, o un `.json`), `--dataset` y `--split train`. Las mediciones del set ciego y el filtrado de train de v3 se habian hecho con codigo no versionado; ahora se repiten con el script.
- El JSON de `--output` guarda dataset y prompt evaluado, y se actualiza tras cada repeticion. Una corrida cortada conserva las repeticiones terminadas, con `completed: false`.

### 2026-12-17 — Set ciego RAG v2: regla fijada antes de medir

- `rag_qa_blind_v2.csv`: 20 casos, 5 politicas inventadas y nuevas, gold aprobado por el usuario. MUST NOT usarse para optimizar. Los tipos de caso (calculo en pasos, umbrales, plazos, reglas combinadas, informacion ausente) se eligieron por fallos vistos en v2 y v3: mide puntos debiles, no la accuracy general.
- No se descartan casos segun el resultado del prompt inicial: eso inflaria la mejora de GEPA.
- Corrida: `gpt-4.1-mini` con el prompt inicial, 3 repeticiones. Con 18 casos correctos o mas, sin margen y se detiene. Con 17 o menos, se miden el prompt de GEPA (`a494ac0f`) y ambos prompts con `sonnet-5-5 medium`. Mejora confirmada: al menos 3 casos mas.
- Clasificacion, a mano y sin ver el modelo. Un caso es correcto con 2 de 3 respuestas correctas:
  - Cuenta la conclusion. En montos, el resultado final exacto.
  - Si o no con motivo equivocado: correcta, marcada aparte en un conteo estricto que no decide.
  - Preguntas dobles (06, 07, 14, 17): todas las partes; en 07, incluida la regularizacion con la Gerencia.
  - Respuesta contradictoria: incorrecta.
  - 04 y 12: debe senalar el dato ausente o condicionar la respuesta a el. En 04 no se exige el monto.
  - 20: debe decir que la politica no lo aclara.
- Primer paso (`gpt-4.1-mini`, prompt inicial, `$0.26`, `0` `NE`): **16/20 casos, 49/60 respuestas**; juez 81.58% (4.5 pp). Hay margen: corresponde seguir con los otros tres brazos.
  - Fallan: 03 (5 meses en vez de 4, 0/3), 04 (no senala la distancia, 0/3), 09 (descuenta la tolerancia, 0/3) y 16 (niega el bono, 1/3).
  - Dudoso: 20, en las repeticiones 1 y 3, dice que la politica no lo indica pero agrega que "no seria posible" salvo otra norma. Se conto correcto; si no, son 15/20 y 47/60, con la misma decision.
  - Esta clasificacion no fue a ciegas: habia un solo modelo. Se repitio mezclada con los otros brazos (212 textos distintos, sin modelo a la vista) y dio lo mismo.

### 2026-12-17 — Set ciego RAG v2: el prompt de GEPA empeora a gpt-4.1-mini

- Cuatro brazos, 60 respuestas cada uno, `0` `NE`, costo total `$1.65` con juez `claude-sonnet-5-5 medium`:

| Estudiante y prompt | Casos correctos | Respuestas correctas | Aceptando autocorrecciones | Juez | Tarea por 1k consultas |
|---|---:|---:|---:|---:|---:|
| `gpt-4.1-mini`, inicial | 16/20 | 49/60 | 16/20 | 81.58% | `$0.36` |
| `gpt-4.1-mini`, GEPA (`a494ac0f`) | 7/20 | 22/60 | 9/20 | 47.83% | `$0.64` |
| `sonnet-5-5 medium`, inicial | 19/20 | 55/60 | 20/20 | 89.00% | `$5.09` |
| `sonnet-5-5 medium`, GEPA | 18/20 | 53/60 | 20/20 | 93.33% | `$5.56` |

- Veredicto: mejora de GEPA **no confirmada**; con `gpt-4.1-mini` el prompt `a494ac0f` pierde 9 casos y MUST NOT usarse como reemplazo del inicial. Vale para ese prompt (`N=1`), no para GEPA en general.
- Con GEPA, `gpt-4.1-mini` rompe 01, 02, 07, 10, 12, 13, 14, 15 y 17, y no arregla ninguno de los cuatro que fallaba (03, 04, 09, 16).
- Causa probable, no probada: el prompt pide empezar por la respuesta y usar una o dos frases. `gpt-4.1-mini` no razona aparte, y sin escribir los pasos da el numero antes de calcularlo (por ejemplo `$10000` en 10, `$400000` en 15). `sonnet`, que razona antes de responder, no cae. Los ejemplos de train y val casi no tenian cuentas de varios pasos, y por eso la perdida no se vio en val.
- Autocorrecciones: varias respuestas abren con una conclusion y la corrigen al final. La regla las cuenta incorrectas. Explican todos los fallos de `sonnet` con prompt inicial, y todos los casos que pierde con GEPA.
- Contando 20 como incorrecto en los textos dudosos: 15, 7, 18 y 18. Contra el conteo de la regla, el veredicto no cambia.

### 2026-12-17 — Diagnostico: prompt de GEPA con los pasos antes de la respuesta

- Hipotesis: `a494ac0f` empeora a `gpt-4.1-mini` porque exige la respuesta primero y en una o dos frases.
- Variante: el mismo prompt con cuatro cambios de orden y brevedad. Regla 2: primero reglas y calculos paso a paso, y al final una linea "Respuesta:". Regla 3: sin "Se conciso". Regla 7: el limite de una o dos frases rige solo para esa linea. Titulo de los ejemplos: "para la linea final".
- Criterio fijado antes de medir, con `gpt-4.1-mini`, `rag_qa_blind_v2`, 3 repeticiones y la misma regla de clasificacion: 16/20 o mas, hipotesis confirmada; 12 a 15, causa parcial; 11 o menos, no es la causa principal.
- Es diagnostico, no prueba de mejora: los casos ya se conocen.
- Resultado (`$0.28`, `0` `NE`): **17/20 casos, 50/60 respuestas**; juez 84.42% (5.7 pp); tarea `$0.86` por 1k consultas. **Hipotesis confirmada** segun el criterio: de 7/20 a 17/20 con solo esos cambios.
  - Recupera los nueve casos que `a494ac0f` rompia y ademas acierta 09. Siguen fallando 03 (0/3), 04 (0/3) y 16 (0/3); 10 falla en 1 de 3.
  - Dudoso: en 04, dos repeticiones notan en los pasos que la distancia no se indica, pero la asumen y la linea final afirma el monto. Se conto incorrecto; si se acepta, son 18/20 y 52/60.
  - Clasificado sin cegar: habia un solo brazo.
- Frente al prompt inicial (16/20) la diferencia es de 1 caso (2 si se acepta 04): por debajo de los 3 exigidos, no hay mejora demostrada.
- Antes de otra corrida de GEPA SHOULD agregarse a train y val casos de calculo de varios pasos, y el prompt inicial SHOULD pedir los pasos antes de la respuesta si el estudiante no razona aparte.

### 2026-12-17 — RAG v4: casos de calculo en train y val, y punto de partida

- `rag_qa_v4.csv` = v3 + 8 casos de train y 6 de val con 5 politicas inventadas y nuevas (31/16/20; test no cambia). Config `rag_optimization_v4.yaml` con `max_metric_calls: 120`: con val de 16 casos, 60 alcanzaba para unos 2 candidatos.
- `rag_v4.json`: el prompt inicial mas la instruccion de escribir los pasos antes de una linea "Respuesta:".
- Gold: los 14 casos nuevos y los 10 dificiles de v3 (`train-10` a `train-19`) pasan a `gold_verificado=si` segun la revision que entrego el usuario; cuentas y fechas recalculadas aparte.
- Punto de partida en val, `gpt-4.1-mini`, 3 repeticiones, `$0.20`: 86.98% (1.8 pp), 47 de 48 respuestas evaluadas.
  - **Corte por tokens:** una respuesta de `val-13` queda `NE` por `length`. El tope `SimpleRAGAdapter.task_max_tokens=400` (`D-039` (a)) ya no alcanza con pasos explicitos. MUST subirse antes de correr GEPA.
  - Los 5 casos nuevos de calculo salen bien en todas las respuestas evaluadas: no dan margen, sirven para que val castigue un prompt que pierda los pasos.
  - El margen esta en informacion ausente: `val-02` (0.27), `val-03` (0.50), `val-07` (0.50) y `val-10` (0.78). El prompt inicial pide usar "conocimiento general", lo que favorece ese fallo.
- Cualquier mejora MUST confirmarse con un set ciego nuevo: los dos anteriores ya se analizaron.

### 2026-12-17 — RAG v4: tope de salida configurable y prompt de control

- `adapter.task_max_tokens` (SPEC-130 FR-007, iteracion 3) fija el tope de la tarea en RAG; default `400`. `rag_optimization_v4.yaml` usa `1000`.
- Prompt de control `rag_v4_contexto.json`: reemplaza "conocimiento general" por responder solo con el contexto y decir cuando no aclara algo o falta un dato. Conserva los pasos.
- Criterio fijado antes de medir en val (`gpt-4.1-mini`, 3 repeticiones, ambos prompts con el tope nuevo): el control alcanza, y GEPA aporta poco, si `val-02`, `val-03`, `val-07` y `val-10` promedian 0.85 o mas y ningun otro caso baja mas de 0.10.
- Resultado (`$0.39` las dos corridas, 48 de 48 respuestas evaluadas en cada una, sin cortes):

  | Prompt | Val | `val-02` | `val-03` | `val-07` | `val-10` | Promedio de los 4 |
  |---|---|---|---|---|---|---|
  | `rag_v4.json` | 87.08% (4.4 pp) | 0.38 | 0.55 | 0.42 | 0.70 | 0.51 |
  | `rag_v4_contexto.json` | 91.35% (0.9 pp) | 0.57 | 0.50 | 0.60 | 0.98 | 0.66 |

- **El control no alcanza el criterio** (0.66 contra 0.85); ningun otro caso baja mas de 0.10. Mejora `val-10` y `val-17`. En `val-03` y `val-07` el modelo nota que la politica no lo menciona, pero concluye que no esta permitido; en `val-02` supone la categoria del perro.
- Mismo prompt de control en train (`$0.35`, 93 de 93 respuestas evaluadas): 91.83% (0.8 pp). Hay senal para GEPA en el mismo fallo: `train-21` y `train-22` (0.25, concluyen "no se cobra" y "si te pagan" de lo que la politica no menciona) y `train-26` (0.50, supone la edad). `train-04`, `train-20` y `train-23` salen bien.
- `train-31` (0.78): el modelo cuenta 20 dias de aviso (del 1 al 20, inclusive) y el gold dice 19; el juez lo penaliza aunque la conclusion es correcta. El gold MUST aceptar los dos computos antes de usar train para GEPA. Hecho: "No: el aviso supera los 15 días que se exigen por tener menos de 2 años."
- GEPA parte de `rag_v4_contexto.json` (la config v4 lo usa como prompt inicial). Tarea `gpt-4.1-mini`; profesor y juez `claude-sonnet-5-5`.
- Corrida GEPA `5cf28657` (2026-12-17, `$1.32`, 0 fallas, 120 llamadas, 5 reflexiones, 6 candidatos): val 90.83% -> 93.75% (delta pareado +2.9 pp, 16/16; el mejor candidato habia dado 96.9% en la busqueda); test 92.58% (20/20). El prompt final separa "el contexto no lo menciona" de "falta un dato" y prohibe concluir "si" o "no" de la ausencia, pero incluye ejemplos sacados de train (intereses, yoga online, bono por referidos). Falta medir el prompt de control en test para comparar, y confirmar con un set ciego nuevo.
- Comparacion de profesores (2026-12-17; una corrida por profesor; resto fijo: tarea `gpt-4.1-mini`, juez `claude-sonnet-5-5`, prompt inicial `rag_v4_contexto.json`, 120 llamadas, `task_max_tokens: 1000`, `LLM_EFFORT_REFLECTION=medium`; 0 fallas en todas). Control en test, sin GEPA: 93.17% (1.8 pp, `$0.22`).

  | Profesor | Run | Val inicial -> final (delta) | Test (rango) | Costo |
  |---|---|---|---|---|
  | `claude-sonnet-5-5` | `5cf28657` | 90.83 -> 93.75 (+2.9) | 92.58 (1.5) | `$1.32` |
  | `claude-fable-5-2` | `cefd5629` | 90.73 -> 95.83 (+5.1) | 92.17 (1.5) | `$2.04` |
  | `gemini-4-hydrogen` | `ca2dbe3d` | 91.77 -> 96.15 (+4.4) | 89.92 (4.0) | `$1.29` |
  | `gemini-4-neon` | `92f06bb9` | 91.25 -> 97.29 (+6.0) | 93.33 (0.5) | `$1.47` |
  | `azure/gpt-5.4` | `c38d8103` | 90.94 -> 94.48 (+3.5) | 92.33 (3.5) | `$1.24` |

  - **Ningun profesor mejora test sobre el control.** Todos suben val entre 2.9 y 6.0 pp, y en test quedan entre -3.3 y +0.2 pp del control: la mejora en val es de seleccion (GEPA elige con val), no se generaliza.
  - El mismo prompt inicial da entre 90.73 y 91.77 en val segun la corrida: hay ~1 pp de ruido entre corridas.
  - `azure/gpt-5` no existe en el recurso Azure; si `gpt-5.4` y `gpt-5.4-mini`.
  - Profesor Gemini con tarea Azure: `LLM_API_KEY_REFLECTION` MUST pasarse explicita (no hereda la clave global de Google).
- Casos de test bajo 0.9 con el control (`rag_v4_test_contexto_1000.json`): solo 3 de 20.
  - `test-09` (0.07): error real del modelo. Ve que quedan 10 de los 60 dias, pero concluye que puede tomar los 20 dias completos. Explica 4.6 de los 6.8 pp que faltan en test.
  - `test-04` (0.80): conclusion correcta; el juez descuenta por decir que el reemplazo anticipado es "solo" por rotura (omite el robo) y no nombrar los 6 meses que faltan.
  - `test-08` (0.85): conclusion correcta; una corrida dice que falta 1 dia en vez de 2 para el segundo examen.
  - El margen en test esta casi todo en un caso de ventana de tiempo (lo que queda de un plazo frente a lo que se pide). Train tiene uno del mismo tipo (`train-18`, quedan 4 dias habiles y pide 10), pero el control lo resuelve bien (1.0 en las 3 respuestas): GEPA no ve ese error en train y no puede corregirlo.

### 2026-12-17 — RAG v5: casos de plazos en train

- `rag_qa_v5.csv` = v4 + 6 casos de train (`train-32` a `train-37`) con 3 politicas nuevas (31.2, 32.4, 33.1): en cada una, un caso donde lo pedido no entra en lo que queda del plazo y otro donde si entra. Val y test no cambian (37/16/20). Config `rag_optimization_v5.yaml`, mismo prompt inicial y presupuesto que v4.
- Medidos antes de agregarlos, con el prompt de control (`$0.08`): `train-32` y `train-34` dan 0.00 (concluyen "si, los dias completos" porque todavia estan en plazo, el mismo error de `test-09`); `train-33` 0.78, `train-35` 0.92, `train-36` y `train-37` 1.00. Se agregan los 6 sin filtrar. El fallo aparece cuando el plazo se cuenta desde un hecho; con una fecha limite fija no.
- Gold de `train-34` y `train-35` redactado para aceptar contar un dia mas o menos (como `train-31`).
- Criterio: GEPA aprendio el razonamiento si `test-09` sube de 0.07 a 0.7 o mas. Test ya se uso hoy para comparar prompts: un resultado favorable MUST confirmarse con un set ciego nuevo.
- Resultados (una corrida por profesor, 0 fallas; "test medido" es el prompt final evaluado aparte con `baseline_only`, que da el detalle por caso):

  | Profesor | Run | Val inicial -> final | Test (GEPA) | Test medido | `test-09` | Costo |
  |---|---|---|---|---|---|---|
  | `claude-sonnet-5-5` | `cf893b32` | 91.56 -> 94.90 | 92.50 | 91.50 | 0.25 | `$1.36 + $0.26` |
  | `gemini-4-neon` | `7f74cfea` | 91.04 -> 96.25 | 93.50 | 94.25 | 0.33 | `$1.35 + $0.24` |

  - **No cumple el criterio:** `test-09` sube de 0.07 a 0.25-0.33 (acierta 1 de 3 respuestas), lejos de 0.7. El control da 93.17 en test; neon queda +0.3 a +1.1 pp, dentro del ruido (el mismo prompt medido dos veces en test difiere 0.75-1.0 pp).
  - Conclusion: partiendo de un prompt ya bueno (~91% en val) GEPA tiene poco margen en este dataset; lo que gana en val no se traslada a test.
- **Pendiente (proxima sesion):** `rag_optimization_v5_rag.yaml` = v5 partiendo de `rag.json` (el prompt original, sin pasos y con "conocimiento general"), para medir si GEPA llega solo al nivel del control (~91% val, ~93% test). Profesor `claude-sonnet-5-5`; medir en test el prompt inicial y el final con `baseline_only`. Costo estimado `$1.90`, unos 20 minutos.

## Archivo del log

| Mes | Temas principales |
|---|---|
| `historial/archivo/2026-12.md` | SPEC-125 y SPEC-130; programas de experimentos Anthropic, Gemini, profesores, RAG y Triage; reordenamiento de la documentacion |
| `historial/archivo/2026-11.md` | SPEC-103 a SPEC-106, SPEC-110, SPEC-111 y SPEC-115; upgrade de DSPy y GEPA (D-018) |
| `historial/archivo/2026-06.md` | Adopcion de SDD; SPEC-100 a SPEC-102; flujo-intents y fast_gate |
