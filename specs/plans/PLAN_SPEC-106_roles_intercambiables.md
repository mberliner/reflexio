# Plan de implementacion — SPEC-106 roles intercambiables

Fuente del plan de ejecucion de [[SPEC-106-roles-intercambiables]]. La spec
define que debe cumplirse (FR/SC); este documento define en que orden se
implementa, con que modelo de agente, que decisiones de diseno ya estan tomadas
y en que estado esta cada subfase. Si cambia un requisito, se edita la spec y
aca solo se ajusta la referencia.

Creado: 2026-11-27. Base: `8aa6ff7` (SPEC-106 iteracion 2). Dependencias
cumplidas: SPEC-103, SPEC-104 y SPEC-105 `active`.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude -p`): cambios que cruzan el punto de llamada y la
  clasificacion de fallas (SPEC-104/105), revision integral y cierre.
- Sonnet 5.5 (`claude-e -p`): implementacion guiada por la spec, por las
  decisiones D1 a D11 de este plan y por tests ya escritos.

Las decisiones de diseno se fijaron al escribir este plan, leyendo el codigo
(no hay subfases de diseno aparte): asi cada sesion Sonnet arranca con el
diseno resuelto y no gasta tokens en explorarlo. Si una decision choca con el
codigo, la sesion lo anota como bloqueo (ver Reglas) y no improvisa.

## Reglas de ejecucion

- La spec queda en `draft` hasta el Cierre. Ninguna subfase la pasa a
  `active` ni toca su fila en `specs/SPECS_REGISTRY.md` (misma convencion que
  SPEC-103 y SPEC-104).
- Tests primero. Cuando RED y GREEN van en la misma subfase, la sesion escribe
  primero los tests, verifica que fallan por la razon correcta y despues
  implementa. Cuando van en subfases distintas, los tests RED se marcan
  `@pytest.mark.xfail(strict=True, reason="SPEC-106 <subfase que los cierra>")`
  para que `ci_local.sh` quede verde; la subfase GREEN quita la marca.
- Los tests verifican la spec, no el codigo actual (`docs/ARCHITECTURE.md`,
  Invariantes). Respuestas de LLM con `litellm.ModelResponse` via el helper de
  `tests/conftest.py`; excepciones de proveedor desde
  `tests/litellm_failure_payloads.py`. Sin red: ningun test llama a una API.
- Cada subfase cierra con `./shared/utils/ci_local.sh` verde y un commit
  `feat(spec-106): <subfase> <resumen>` (o `test(...)`, `docs(...)`). Commits
  sin trailer `Co-Authored-By`. Sin mezclar `-n`/`-q` con `git commit` en el
  mismo comando.
- Al cerrar una subfase: marcarla `hecho (<hash>)` en la tabla y pasar a
  vigente la fila del Coverage mapping de la spec que corresponda, en un commit
  aparte `docs(spec-106): estado de <subfase>`.
- "Archivos" del Detalle es la lista cerrada que usa el control de salida: el
  diff MUST NOT tocar otros (este plan siempre se puede editar). Si hace falta
  otro archivo, la sesion lo anota como bloqueo en "Bloqueos" y no commitea.
  Excepcion (decision del usuario, 2026-11-27): la spec manda y los tests se
  adaptan a ella. Un test existente, de cualquier archivo, cuya asercion fija una
  conducta que la spec cambia MAY ajustarse para que verifique la conducta nueva
  (asercion, fixture o constante de esquema que la spec modifica), sin bloqueo,
  listandolo en el resumen y en la nota de la subfase con el FR que lo motiva.
  Cualquier otro cambio fuera de la lista sigue siendo bloqueo.
- Arquitectura (`docs/ARCHITECTURE.md`): toda llamada al LLM pasa por
  `shared/llm/call.py`; `shared/` no importa `gepa_standalone` ni
  `dspy_gepa_poc`; en `shared/` solo `dspy_lm.py` importa `dspy`; solo API
  publica de `dspy`, `gepa` y `litellm`. Sin emoticones. Un doc, un proposito.

## Consumo de tokens (aplica a toda sesion `-p`)

- Leer solo: la spec, de este plan las secciones "Reglas de ejecucion",
  "Consumo de tokens", las decisiones que nombra la fila y el "Detalle" de la
  subfase. `AGENTS.md` ya llega por `CLAUDE.md`. No leer otros planes, ni
  `historial/sdd.md`, ni docs que la subfase no edita.
- Archivos de mas de 300 lineas: ubicar con Grep el simbolo y leer solo ese
  rango (`offset`/`limit`). Los rangos de "Puntos de entrada" del Detalle son
  orientativos al `8aa6ff7`.
- Durante el trabajo, pytest dirigido (`-q -x` sobre los tests de la subfase).
  `ci_local.sh` una vez al final, con la salida recortada (`| tail -n 40`); se
  repite solo si fallo.
- No explorar librerias instaladas: ninguna subfase de este plan lo necesita.
  Si una lo necesita, es un bloqueo.
- Resumen final de la sesion: maximo 15 lineas (subfase, commit, tests nuevos,
  desvios o bloqueos). El detalle va al plan, no a la salida.

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 1 Conexion por rol (`shared/llm`) | 1a Tests: golden de regresion de parametros (verde hoy) y tests RED de resolucion por rol, no fuga y validacion local | FR-001, FR-002, FR-003, SC-003, SC-004 | D1, D2, D3, D4 | Sonnet 5.5 | hecho (404af1d) |
| | 1b Funcion de proveedor, resolucion por rol con proveedor ancla, `api_base` explicito en `anthropic/`, validacion local por rol, `LLM_ENV_FILE`, `endpoint_host` y `connection_summary` (GREEN) | FR-001, FR-002, FR-003, FR-005 (ultimo punto), FR-007 (metodo) | D1 a D4, D7 | Sonnet 5.5 | hecho (c0f7c64) |
| 1 (correccion) | 1b-fix-1 Modelo sin default: `LLM_MODEL_<ROL>` ausente o vacio falla en `validate()` nombrando rol y variable (test RED previo) | FR-001 (enmienda), FR-003 (ancla) | D12 | Sonnet 5.5 | hecho (1e23351) |
| 2 Validacion al arrancar | 2a Sonda por el punto de llamada comun, clasificacion de SPEC-104 y `LLMConnectionError` con rol y variable; quitar la excepcion de `test_single_call_point.py` | FR-005 | D5 | Opus 5.5 | hecho (7cc3840) |
| | 2b Entry points: validar solo los roles usados e imprimir rol, proveedor, modelo y host | FR-005, FR-007, SC-005 (tarea y profesor) | D6, D7 | Sonnet 5.5 | hecho (27f111f) |
| 3 Juez como rol | 3a Bucket `judge` en `UsageTracker`, `Tokens Reflection` = reflexion + juez, juez tarifado con su modelo | FR-004 (uso), H1 | D9 | Sonnet 5.5 | hecho (890d343) |
| | 3b `LLM_MODEL_JUDGE`, configuracion del juez en `build_llm_configs`, validacion en el Step 2 e inyeccion al adapter RAG | FR-004, FR-005, SC-005 (juez) | D8 | Sonnet 5.5 | hecho (e9fbb0f) |
| 4 Registro y comparabilidad | 4a `run.json` con proveedor y host por rol; columna `Modelo Juez`; logger sobre CSV sin migrar; migracion | FR-006, SC-006 | D7, D10 | Sonnet 5.5 | hecho (e902fba) |
| | 4b Terna de comparabilidad en `seed_protocol` y `seed_triage` (`target_models` con juez en RAG) | FR-006, SC-002 (sin red) | D11 | Sonnet 5.5 | hecho (a10f647) |
| 5 Herramientas y docs | 5a `check_deployments.py` por rol y carga de `LLM_ENV_FILE` | FR-005 (ultimo punto), FR-008 | D2, D7 | Sonnet 5.5 | hecho (496ece3) |
| | 5b Documentacion y `.env.example` | FR-009 | todas | Sonnet 5.5 | hecho (d516fcf) |
| 6 Revision | 6 Revision integral sin red contra la spec (diff `8aa6ff7..HEAD`); hallazgos al plan | todos, SC-003 a SC-006 | todas | Opus 5.5 | hecho (35ec0a6) |
| 6 (correcciones) | 6-fix-1 (R1) Migracion: sin `run.json`, clasificar la fila por `config_snapshot.yaml` | FR-006, SC-006 | D10 | Sonnet 5.5 | hecho (b6b4102) |
| | 6-fix-2 (R2) Juez heredado: sin sonda propia y mensajes con las variables del profesor | FR-004, FR-005 | D8, D13 | Sonnet 5.5 | hecho (dcd48c9) |
| | 6-fix-3 (R3, R5) `from_env` rechaza overrides de conexion; borrar `validate_llm_connection` | FR-003 | D14 | Sonnet 5.5 | hecho (36e9ec8) |
| 7 Verificacion real (sesion interactiva, gasta API) | Corridas cortas Azure + Claude en ambos subproyectos | SC-001, SC-002 | - | Sonnet 5.5 | hecho (verificado 2026-11-27; ver "Verificacion real (fase 7)") |
| 7 (correcciones) | 7-fix-1 (R8) `check_deployments` decide el juez despues de cargar `LLM_ENV_FILE` | FR-008 | D2 | Opus 5.5 (interactiva) | hecho (ab91cea) |
| | 7-fix-2 (R9) Migracion: snapshot DSPy (`module`, sin `adapter.type`) es no RAG | FR-006 | D10 | Opus 5.5 (interactiva) | hecho (d864369) |
| Cierre (sesion interactiva) | `[SDD-Check]`, estado de D-028 y D-029, spec y registro a `active`, plan cerrado | todos | - | Opus 5.5 | hecho (2026-11-27; ver `historial/sdd.md`) |

## Dependencias

- 1a -> 1b -> 1b-fix-1. Todo lo demas requiere 1b-fix-1.
- 2a requiere 1b. 2b requiere 2a.
- 3a requiere 1b. 3b requiere 2b y 3a.
- 4a requiere 3b. 4b requiere 4a.
- 5a requiere 2a. 5b requiere 4b y 5a.
- 6 requiere 5b. 6-fix-1, 6-fix-2 y 6-fix-3 requieren 6 (independientes entre si; se corren en ese orden). 7 requiere 6 y sus correcciones. 7-fix-1 y 7-fix-2 requieren 7. Cierre requiere 7 y sus correcciones.

Orden lineal recomendado: 1a, 1b, 1b-fix-1, 2a, 2b, 3a, 3b, 4a, 4b, 5a, 5b, 6, 6-fix-1, 6-fix-2, 6-fix-3, 7, 7-fix-1, 7-fix-2, Cierre.

## Huecos de la spec

- H1 (antes de 3a). La spec separa el bucket `judge` (FR-004) pero no dice con
  que precio se tarifa. Hoy `roi_calculator.cost_from_usage(usage, task_model,
  reflection_model)` tarifa `reflection` (que incluye al juez) con el modelo
  del profesor. Con un juez de otro proveedor, `Costo Real USD` quedaria mal.
  Propuesta: agregar a FR-004 "El costo del bucket `judge` MUST tarifarse con
  el modelo del juez; `Costo Real USD` conserva su semantica (total de la
  corrida)". No adelanta SPEC-120: es mantener correcto el total vigente.
  Estado: resuelta (2026-11-27, aprobada por el usuario): FR-004 de la spec
  agrega que cada bucket se tarifa con el modelo de su rol.

## Decisiones de diseno

D1. Proveedor de un modelo. Funcion publica `provider_of(model: str) -> str` en
`shared/llm/config.py`: el prefijo antes de la primera `/`, en minusculas; sin
`/` devuelve `"openai"` (convencion de LiteLLM). Unica fuente del proveedor:
la usan `CheckedEngine._provider` (`shared/llm/dspy_lm.py`), `validate()`,
`validate_connection()`, `LLMConfigError` y `LLMConnectionError` (hoy
`"unknown"` en `config.py`/`errors.py` y `"openai"` en `dspy_lm.py`). Cada
prefijo distinto es un proveedor distinto (`azure`, `openai`, `anthropic` y
cualquier otro). `_is_anthropic` se conserva (decide la rama de
`apply_constraints` por prefijo).

D2. Resolucion de la conexion en `LLMConfig.from_env(model_name)`:
- `_env(name)`: `os.getenv` con `strip()`; vacio cuenta como no definido
  (FR-001, mismo criterio que SPEC-103 FR-008).
- `ROL = model_name.upper()`. Modelo: `LLM_MODEL_<ROL>`, sin default (enmienda
  de 2026-11-27, ver D12; reemplaza el default `azure/gpt-4.1-mini`).
- Proveedor ancla: `provider_of` del modelo de `task`, leido con la misma regla
  (para `task` es el propio). Sin `LLM_MODEL_TASK` no hay ancla (D12).
- `hereda = provider_of(model) == ancla`.
- `api_key = LLM_API_KEY_<ROL>`, si no, `LLM_API_KEY` solo si `hereda`.
- `api_base = LLM_API_BASE_<ROL>`, si no, `LLM_API_BASE` solo si `hereda` y el
  proveedor no es `anthropic`.
- `api_version = LLM_API_VERSION_<ROL>`, si no, `LLM_API_VERSION` o el default
  `2024-02-15-preview` solo si `hereda` y el proveedor no es `anthropic`; en
  otro caso `None`. El campo pasa a `str | None`; el default del dataclass no
  cambia (construcciones directas y tests vigentes).
- Campo nuevo `env_sources: dict[str, str]` (`compare=False`, `repr=False`):
  para `api_key`, `api_base` y `api_version`, el nombre de la variable de la que
  salio el valor (`LLM_API_KEY_REFLECTION`, `LLM_API_KEY` o `default`). Nunca el
  valor. Los overrides de `from_env(**overrides)` se aplican despues, como hoy.
- `LLM_ENV_FILE` se carga si no hay ninguna credencial definida: ni
  `LLM_API_KEY` ni ninguna variable `LLM_API_KEY_*` no vacia (FR-005).
- Con un `.env` sin variables por rol y todos los roles del mismo proveedor,
  `hereda` es siempre verdadero y los kwargs son los de hoy (FR-002). El golden
  de 1a lo verifica.

D3. `anthropic/` (enmienda a SPEC-103 FR-007). `apply_constraints` quita
siempre `api_version` y conserva `api_base` si la config lo tiene: por D2,
`from_env` solo lo pone desde `LLM_API_BASE_<ROL>`, asi que es explicito. El
aviso de `_warn_once` "LLM_API_BASE is ignored" se reemplaza por uno solo
cuando `LLM_API_BASE` global esta definido, el rol es `anthropic/` y no define
`LLM_API_BASE_<ROL>` ("el global no se hereda"). Con `LLM_API_BASE_<ROL>` no hay
aviso. `tests/test_anthropic_matrix.py`: el caso de `api_base` pasa a probar
por `from_env` (global no enviado, por rol enviado).

D4. Validacion local (`validate()`), antes de cualquier llamada:
- Falta credencial: `LLMConnectionError` que nombra rol, proveedor y la
  variable esperada: `LLM_API_KEY_<ROL>` si el rol no hereda; `LLM_API_KEY_<ROL>
  o LLM_API_KEY` si hereda. Igual para `api_base` en `azure/`.
- `LLMConnectionError` gana campos opcionales `role`, `failure_class` y
  `variable`, que `format_error()` muestra (`Role:`, `Class:`, `Variable:`).
  Las sugerencias nombran la variable concreta segun `env_sources`
  (`LLM_API_KEY_REFLECTION` si la credencial salio de ella).
- Ningun mensaje incluye el valor de una credencial.

D5. Sonda de conexion (FR-005), en `shared/llm/call.py`:
- `_raw_completion(kwargs, messages)`: unico sitio de `litellm.completion` en
  produccion, con `num_retries=0`. Lo usan `checked_response` y la sonda.
- `probe_completion(kwargs, role) -> None`: un intento, sin reintento propio
  (igual que la sonda de hoy), sin `record_usage` (la sonda no es uso de la
  corrida; hoy tampoco se registra) y sin tocar el `FailureTracker` (no fija
  aborto: todavia no hay corrida). Una excepcion se clasifica con
  `classify_exception` (capa 1, sin leer el texto) y sale como
  `LLMCallFailure` con su `failure.clase`. Una respuesta `None` es
  `configuracion`. Una respuesta sin texto (`sin_texto`, `presupuesto`,
  `filtro_salida`) cuenta como conexion valida con `[WARN]`: el endpoint y la
  credencial respondieron.
- `LLMConfig.validate_connection()` llama a `probe_completion` y traduce
  `LLMCallFailure` a `LLMConnectionError` con `role`, `failure_class` y
  `variable`. Mensaje por clase: `configuracion` -> credencial, endpoint o
  modelo invalido; `infraestructura` -> 429, timeout o red, reintentar mas
  tarde (no "credencial invalida"); otras -> la clase. Se eliminan las ramas
  por subcadena (`"401"`, `"404"`, `"429"`, `"VNet"`). Se conservan los
  `extra_details` diagnosticos.
- `tests/test_single_call_point.py`: se quita la excepcion
  `("shared/llm/config.py", "validate_connection")`; la de
  `shared/utils/check_deployments.py` se conserva (herramienta de diagnostico,
  fuera de FR-005).

D6. Roles por entry point (FR-005):
- `gepa_standalone/universal_optimizer.py`: `validate_llm_connections` recorre
  `task`, `reflection` y, en RAG, `judge` (`self.judge_config`, D8). Primero
  `validate()` de todos (sin red) y despues `validate_connection()` de cada uno,
  asi un error local de cualquier rol sale sin llamadas.
- `dspy_gepa_poc/reflexio_declarativa.py`: `setup_models(roles=("task",
  "reflection"))`. Con `roles=("task",)` no construye ni valida la reflexion
  (`self.reflection_config = None`, `self.reflection_lm = None`).
  `scripts/baseline_only.py` lo llama asi. `abort_message` y
  `collect_model_info` toleran `reflection_config is None`.
- Una falla de validacion sale como `LLMConnectionError` antes de la primera
  llamada de optimizacion y no escribe `run.json` (hoy `run.json` se escribe
  despues; 2b lo fija con tests).

D7. Endpoint efectivo (FR-006, FR-007):
- Propiedad `LLMConfig.endpoint_host -> str | None`: `hostname` de `api_base`
  si se envia (tras `apply_constraints`); si no, default del proveedor
  (`openai` -> `api.openai.com`, `anthropic` -> `api.anthropic.com`); si no se
  conoce, `None`.
- `LLMConfig.connection_summary() -> str`: una linea `rol | proveedor | modelo
  | host`. Nunca la credencial ni el `api_base` completo.
- `effective_params()` agrega las claves `provider` y `endpoint_host` (4a): asi
  `collect_model_info` las deja en `run.json` sin otro cambio.

D8. Juez (FR-004), solo en el adapter RAG de `gepa_standalone`:
- `resolve_judge_config(reflection_config: LLMConfig) -> LLMConfig` en
  `shared/llm/config.py`. Sin `LLM_MODEL_JUDGE`:
  `dataclasses.replace(reflection_config, role="judge")` (configuracion resuelta
  del profesor, incluidos los overrides del YAML) y `[WARN]` si esta definida
  alguna de `LLM_API_KEY_JUDGE`, `LLM_API_BASE_JUDGE`, `LLM_API_VERSION_JUDGE`,
  `LLM_EFFORT_JUDGE`, `LLM_THINKING_JUDGE`. Con `LLM_MODEL_JUDGE`:
  `LLMConfig.from_env("judge")` (D2, effort y thinking de SPEC-103).
- `build_llm_configs`: si `adapter.type == "rag"`, arma `self.judge_config` con
  los mismos overrides del YAML que el profesor (`temperature` si el YAML lo
  fija, `max_tokens` si el YAML lo fija, `cache`), sin el
  `_REFLECTION_DEFAULT_MAX_TOKENS` (el juez fija `judge_max_tokens` por
  llamada). Fuera de RAG, `self.judge_config = None` y `LLM_MODEL_JUDGE` se
  ignora (log DEBUG).
- `SimpleRAGAdapter.__init__` recibe `judge_config: LLMConfig` (obligatorio) y
  deja de importar `get_reflection_config`. `abort_message` y `_run_models` usan
  `self.judge_config`.
- FR-002: el unico YAML RAG (`gepa_standalone/experiments/configs/
  rag_optimization.yaml`) no tiene `models:`, asi que el juez sin
  `LLM_MODEL_JUDGE` envia lo mismo que hoy. El golden de 1a lo cubre.

D9. Uso y costo (FR-004, H1):
- `UsageTracker` con buckets `task`, `reflection` y `judge`; `judge` deja de
  plegarse en `reflection`. `snapshot()` agrega la clave `judge` (misma forma) y
  `total_tokens` suma los tres. Un rol desconocido sigue cayendo en `task`.
- `reflection_tokens_for_csv(usage) -> int` en `shared/llm/usage.py`:
  reflexion + juez. La usan los dos orquestadores para `Tokens Reflection`.
- `cost_from_usage(usage, task_model, reflection_model, pricing=None,
  judge_model=None)`: `judge` se tarifa con `judge_model` o, si es None, con
  `reflection_model`. Sin dimension de fase: la agrega SPEC-120 sobre esta
  forma plana por rol.
- Sin juez, `snapshot()["judge"]` queda en ceros. FR-004 ("los casos sin juez
  MUST NOT registrar un rol `judge`") se cumple en `models` de `run.json` y en
  `Modelo Juez` del CSV; el bucket en ceros no es un rol registrado.

D10. CSV maestro (FR-006):
- `STANDARD_COLUMN_MAPPING` agrega `"judge_model": "Modelo Juez"` despues de
  `reflection_model`. `log_experiment_result` recibe `judge_model` (default
  `""`); `gepa_standalone` pasa el modelo del juez en RAG.
- `_sync_active_keys_to_file`: si el archivo no tiene columnas del mapeo, lo
  reescribe (archivo temporal y reemplazo) agregando esas columnas en el orden
  del mapeo, vacias en las filas existentes, y emite `[WARN]` que pide correr
  `migrate_metrics_csv.py` para completar `Modelo Juez` en filas RAG previas.
  Las columnas del archivo que el mapeo no conoce se conservan (como hoy).
- `migrate_metrics_csv.py`: completa `Modelo Juez` vacio con `Modelo Profesor`
  en filas RAG. Una fila es RAG si su `run.json` tiene `models.judge` o, sin
  eso, si `config_snapshot.yaml` del run tiene `adapter.type: rag`. Sin forma
  de saberlo, la deja vacia y la cuenta en el reporte.

D11. Comparabilidad (FR-006, enmienda a SPEC-100 FR-008 y SPEC-101 FR-002):
- `seed_protocol._models(row)` devuelve la terna (`Modelo Tarea`,
  `Modelo Profesor`, `Modelo Juez`) con la cadena cruda (sin normalizar).
- `seed_triage.target_models(framework, adapter_type)` devuelve la terna:
  juez = `LLM_MODEL_JUDGE` o, si falta, el profesor, solo si `adapter_type ==
  "rag"`; si no, `""`. `_matches` compara tres componentes (vacio en el
  objetivo = comodin, como hoy).
- Una fila RAG sin `Modelo Juez` (CSV sin migrar) no es comparable con una
  corrida nueva; el mensaje de "sin referencia comparable" sugiere migrar.
- D-028 (effort y thinking) queda fuera: SC-002 con profesor Claude se
  verifica en la fase 7 con effort y thinking constantes.

D12. Modelo sin default (enmienda a FR-001 del 2026-11-27, decision del
usuario al revisar 1b):
- `from_env` no inventa modelo: `model = _env("LLM_MODEL_<ROL>") or ""` y
  `env_sources["model"]` = `LLM_MODEL_<ROL>` o `unset`. El default del dataclass
  no se toca (construcciones directas).
- Sin `LLM_MODEL_TASK` no hay ancla: ningun rol distinto de `task` hereda los
  globales. `task` sin modelo no se resuelve contra un proveedor inventado.
- `validate()` falla antes de cualquier llamada con `LLMConnectionError` que
  nombra el rol y `LLM_MODEL_<ROL>` (campo `variable`), tambien con el modelo
  vacio. Con modelo vacio el `provider` del error no es `openai` (no hay
  proveedor): usar `None` o `unset`, nunca un proveedor inventado. Se elimina el
  texto generico `LLM_MODEL_*`.
- Se valida en `validate()` y no en `from_env`: es el punto de validacion local
  de D4, y D6 (2b) lo corre para todos los roles usados antes de la primera
  sonda; asi una herramienta que construye un rol que no usa no se rompe.
- El juez sin `LLM_MODEL_JUDGE` no pasa por aca: usa la config del profesor
  (FR-004, 3b).

D13. Juez heredado (R2, aclaracion de FR-004 del 2026-11-27):
- `LLMConfig` gana `env_role: str | None` (`compare=False`, `repr=False`, default
  `None` = el propio `role`): rol cuyas variables de entorno se usaron.
  `resolve_judge_config` sin `LLM_MODEL_JUDGE` lo fija en `"reflection"`.
- `validate()` y `_source_variable` nombran las variables con `env_role` cuando
  esta definido (`LLM_API_KEY_REFLECTION`, `LLM_MODEL_REFLECTION`), nunca
  `LLM_*_JUDGE` para el juez heredado.
- `validate_llm_connections` (GEPA): el juez heredado pasa por `validate()` (sus
  overrides de YAML pueden diferir) e imprime su `connection_summary()`, pero no
  se sondea; se loguea que usa la conexion del profesor ya sondeada. Con
  `LLM_MODEL_JUDGE` se sondea como hoy.

D14. Overrides de conexion (R3) y limpieza (R5):
- `LLMConfig.from_env(**overrides)` MUST rechazar con `ValueError` los overrides
  `model`, `api_key`, `api_base` y `api_version` (dejarian `inherits_global` y
  `env_sources` desalineados). El resto de overrides sigue igual.
- Se elimina `gepa_standalone/core/llm_factory.py::validate_llm_connection` (sin
  llamadores; semantica previa a D6).

## Riesgos del plan

- FR-002 es el riesgo mayor: un cambio en `from_env` altera en silencio los
  kwargs de corridas que hoy funcionan. Mitigacion: el golden de 1a se escribe
  y queda verde ANTES de tocar `from_env`, con dicts literales.
- 2a cambia el sitio unico de `litellm.completion`. Mitigacion: `_raw_completion`
  conserva el `num_retries=0` y `test_single_call_point.py` lo verifica.
- 4a reescribe el CSV maestro en disco. Mitigacion: los tests trabajan sobre
  copias en `tmp_path`; la reescritura es atomica (temporal y reemplazo).
- La fase 7 gasta API real y exige credenciales de dos proveedores.

## Detalle por subfase

Toda sesion de subfase lee antes la spec y, de este plan, lo indicado en
"Consumo de tokens". "Archivos" es la lista cerrada del control de salida.

### 1a Tests (golden verde y RED) — Sonnet 5.5

- `tests/test_role_connection_golden.py` (nuevo, VERDE con el codigo de hoy):
  con `monkeypatch` del entorno y `from_env(..., load_env=False)`, dicts
  literales de `to_kwargs()`, de los kwargs de la sonda (`_base_kwargs` con
  `max_tokens=5` y `apply_constraints`) y de `get_dspy_lm().engine` (los
  `params` que lleva) para `task`, `reflection` y el juez de hoy
  (`from_env("reflection")` con rol `judge`) en tres `.env`: (a) todo `azure/`
  con globales; (b) todo `openai/` con `LLM_API_BASE` de proxy; (c) todo
  `anthropic/` con `LLM_API_KEY` y un `LLM_API_BASE` global (hoy quitado). Los
  valores esperados se escriben literales en el test, no se calculan.
- `tests/test_role_connection.py` (nuevo, RED con `xfail(strict=True,
  reason="SPEC-106 1b")`): `provider_of` (D1); variables por rol y vacio = no
  definido (FR-001); no fuga: rol `anthropic/` con `LLM_API_KEY` global de
  Azure falla en `validate()` nombrando `reflection`, `anthropic` y
  `LLM_API_KEY_REFLECTION`, con `litellm.completion` parcheado para fallar si
  se llama, y la clave global no esta en sus kwargs (SC-003); `api_version` y
  su default no se heredan a otro proveedor; `anthropic/` con
  `LLM_API_BASE_REFLECTION` lo envia sin aviso y sin `api_version`; aviso
  cuando hay `LLM_API_BASE` global y el rol `anthropic/` no lo hereda (D3);
  `env_sources`; `LLM_ENV_FILE` se carga sin credenciales y no se carga con
  solo `LLM_API_KEY_TASK` definida; `endpoint_host` y `connection_summary` sin
  credencial (D7).
- Archivos: los dos tests nuevos.
- Puntos de entrada: `shared/llm/config.py` (`from_env` ~L451,
  `apply_constraints` ~L299, `validate` ~L611), `tests/conftest.py`.

### 1b Conexion por rol (GREEN) — Sonnet 5.5

- Implementa D1 a D4 y D7 (sin las claves nuevas de `effective_params`, que van
  en 4a). Quita el `xfail` de `tests/test_role_connection.py`. El golden sigue
  verde sin editarlo (si hay que editarlo, es un bloqueo: FR-002).
- Archivos: `shared/llm/config.py`, `shared/llm/dspy_lm.py`,
  `shared/llm/errors.py`, `shared/llm/__init__.py` (exportar `provider_of`),
  `tests/test_role_connection.py`, `tests/test_anthropic_matrix.py` (caso
  `api_base`, D3), `tests/test_shared_llm.py` (solo si un test fija el
  `"unknown"` o el aviso viejo).
- Parada obligatoria al terminar: el usuario revisa el nucleo.

### 1b-fix-1 Modelo sin default — Sonnet 5.5

- Implementa D12. Tests primero en la misma sesion (verificar que fallan por la
  razon correcta antes de implementar), en `tests/test_role_connection.py`:
  `LLM_MODEL_TASK` ausente y vacio -> `validate()` lanza `LLMConnectionError`
  con `role == "task"`, `variable` con `LLM_MODEL_TASK` y sin llamadas de red;
  igual para `reflection`; el error con modelo vacio no informa `openai` como
  proveedor; sin `LLM_MODEL_TASK` un rol `reflection` con `LLM_API_KEY` global
  no la hereda; `env_sources["model"]`.
- El golden de 1a sigue verde sin editarlo (si hay que editarlo, es un bloqueo:
  FR-002).
- Tests existentes que hoy dependen del default (construyen un rol sin
  `LLM_MODEL_<ROL>` y llaman `validate()` o a la red): MAY ajustarse solo
  agregando `LLM_MODEL_<ROL>` al entorno del test (`setenv` o el fixture
  `mock_env` de `tests/conftest.py`), sin cambiar aserciones. Si un test asevera
  el default `azure/gpt-4.1-mini` o el texto `LLM_MODEL_*`, la asercion pasa a
  D12. Cualquier otro cambio en esos tests es un bloqueo.
- Archivos: `shared/llm/config.py`, `shared/llm/errors.py` (solo si hace falta
  para el `provider` sin modelo), `tests/test_role_connection.py`,
  `tests/conftest.py` (`mock_env`) y los tests existentes que caen en la regla
  anterior (listarlos en el resumen).

### 2a Sonda por el punto comun — Opus 5.5

- Tests primero en la misma sesion: `tests/test_role_probe.py` (nuevo) con
  payloads de `tests/litellm_failure_payloads.py`: 401 y 404 -> `configuracion`;
  429 y timeout -> `infraestructura` y el mensaje no dice credencial invalida;
  el error nombra rol, proveedor, modelo y `LLM_API_KEY_REFLECTION` cuando la
  credencial salio de ella; la sonda no registra uso ni fija aborto; una
  llamada HTTP con `num_retries=0`; respuesta sin texto = conexion valida con
  aviso.
- Implementa D5. `test_single_call_point.py` sin la excepcion de
  `validate_connection`.
- Archivos: `shared/llm/call.py`, `shared/llm/config.py`,
  `shared/llm/errors.py`, `tests/test_role_probe.py`,
  `tests/test_single_call_point.py`, `tests/test_shared_llm.py` (tests de
  `validate_connection` por subcadena que contradigan D5).
- Parada obligatoria al terminar: el usuario revisa la sonda.

### 2b Entry points — Sonnet 5.5

- Implementa D6 y la impresion de FR-007 con `connection_summary()` en el log
  de arranque de ambos subproyectos.
- Tests (`tests/test_role_startup.py`, nuevo): SC-005 para tarea y profesor en
  ambos subproyectos (credencial invalida -> `LLMConnectionError` antes de la
  primera llamada de optimizacion, sin `run.json` en `tmp_path`); validacion
  local de todos los roles antes de la primera sonda; `baseline_only.py` con el
  profesor mal configurado no falla (escenario 10).
- Archivos: `gepa_standalone/universal_optimizer.py`,
  `gepa_standalone/core/llm_factory.py` (`validate_llm_connection`),
  `dspy_gepa_poc/reflexio_declarativa.py`,
  `dspy_gepa_poc/scripts/baseline_only.py`, `tests/test_role_startup.py` y los
  tests existentes de esos modulos que fijen el orden viejo de validacion.
- Puntos de entrada: `validate_llm_connections` (~L324),
  `setup_models` (~L183).

### 3a Bucket del juez y costo — Sonnet 5.5

- Implementa D9 (FR-004, costo por bucket con el modelo de su rol).
- Tests: bucket `judge` separado; `Tokens Reflection` = reflexion + juez;
  `cost_from_usage` con juez de otro modelo; sin juez, total igual al de hoy.
- Archivos: `shared/llm/usage.py`, `shared/analysis/roi_calculator.py`,
  `gepa_standalone/universal_optimizer.py` (`save_results`,
  `save_aborted_run`), `dspy_gepa_poc/reflexio_declarativa.py` (tokens del
  CSV), tests de uso y de `roi_calculator`, `tests/test_failure_call.py` (desvio
  aceptado, asercion del bucket del juez).

### 3b Juez como rol — Sonnet 5.5

- Implementa D8; el juez entra en la validacion de D6.
- Tests (`tests/test_judge_role.py`, nuevo): escenarios 7 a 9 de la spec; SC-005
  para el juez; `[WARN]` con `LLM_*_JUDGE` sin `LLM_MODEL_JUDGE`; overrides del
  YAML aplicados al juez; el adapter no lee el entorno para el juez.
- Archivos: `shared/llm/config.py` (`resolve_judge_config`),
  `gepa_standalone/universal_optimizer.py`,
  `gepa_standalone/adapters/simple_rag_adapter.py`,
  `gepa_standalone/core/llm_factory.py` (solo si `get_reflection_config` queda
  sin uso), `tests/test_judge_role.py` y los tests que construyen
  `SimpleRAGAdapter`.

### 4a Registro — Sonnet 5.5

- Implementa D7 (claves `provider` y `endpoint_host` en `effective_params`) y
  D10.
- Tests: `run.json` con proveedor y host por rol y sin credencial; `Modelo
  Juez` en RAG y vacia en el resto; SC-006 sobre una copia sintetica del CSV
  (con y sin migracion previa); migracion de filas RAG por `run.json` y por
  `config_snapshot.yaml`.
- Archivos: `shared/llm/config.py`, `shared/logging/csv_writer.py`, el modulo
  que define `log_experiment_result` (ubicarlo con Grep),
  `shared/utils/migrate_metrics_csv.py`,
  `gepa_standalone/universal_optimizer.py`, tests de esos modulos,
  `tests/test_sc006_no_failure_regression.py` (`CSV_COLUMNS` con `Modelo
  Juez`, aprobado por el usuario).

### 4b Comparabilidad — Sonnet 5.5

- Implementa D11.
- Tests: `azure/gpt-4o` y `openai/gpt-4o` no comparables; cambiar solo el juez
  separa las filas; terna en `target_models` para RAG y no RAG; fila RAG sin
  migrar no comparable y el mensaje sugiere migrar.
- Archivos: `shared/utils/seed_protocol.py`, `shared/utils/seed_triage.py`,
  sus tests.

### 5a `check_deployments` — Sonnet 5.5

- FR-008: cada rol (`task`, `reflection`, `judge` si `LLM_MODEL_JUDGE`) contra
  su propio endpoint y credencial (D2); un rol no Azure se informa "no aplica".
  Carga de `LLM_ENV_FILE` con la regla de D2.
- Archivos: `shared/utils/check_deployments.py`, su test.

### 5b Documentacion — Sonnet 5.5

- FR-009: `docs/configuracion/LLM_CONFIG.md` (variables por rol, proveedor ancla, ejemplo
  Azure + Claude, juez), `docs/analisis/METADATA_REPRODUCIBILIDAD.md` (proveedor y host
  por rol, bucket `judge`), `docs/PROTOCOLO_N_SEEDS.md` (terna),
  `gepa_standalone/.env.example`, `dspy_gepa_poc/.env.example`. Enlazar, no
  duplicar (SSOT). En `docs/configuracion/LLM_CONFIG.md`, `LLM_MODEL_TASK` y
  `LLM_MODEL_REFLECTION` pasan a obligatorias, sin default (D12).
- Archivos: esos cinco y las filas del Coverage mapping de la spec.

### 6 Revision integral — Opus 5.5

- Diff `8aa6ff7..HEAD` contra el texto de cada FR y SC (no contra los
  resumenes de las sesiones). Verifica SC-003 a SC-006 sin red y las reglas de
  arquitectura.
- Salida: seccion "Hallazgos de la revision" en este plan, cada uno con
  severidad, archivo y FR. No corrige: cada hallazgo aprobado por el usuario se
  resuelve en una subfase `6-fix-N` (Sonnet 5.5, test RED previo).
- Archivos: solo este plan.

### 6-fix-1 Migracion sin `run.json` (R1) — Sonnet 5.5

- Test RED primero: fila RAG con `config_snapshot.yaml` (`adapter.type: rag`) y
  sin `run.json` -> `Modelo Juez` = `Modelo Profesor`; fila no RAG con snapshot
  y sin `run.json` -> vacia; sin ninguno de los dos -> vacia y contada en
  `judge_unknown`.
- Implementacion: en `_is_rag_run`, si no hay `run.json`, seguir al snapshot.
- Archivos: `shared/utils/migrate_metrics_csv.py`, `tests/test_judge_registry.py`
  o `tests/test_migrate_metrics_csv.py`.

### 6-fix-2 Juez heredado (R2) — Sonnet 5.5

- Implementa D13. Tests RED primero en `tests/test_judge_role.py`: sin
  `LLM_MODEL_JUDGE`, la validacion de GEPA hace una sola sonda por endpoint
  (tarea y profesor, no el juez) con `make_completion_response` y conteo de
  llamadas; un error de validacion local del juez heredado nombra
  `LLM_*_REFLECTION` y no `LLM_*_JUDGE`; con `LLM_MODEL_JUDGE` el juez se sondea.
- Archivos: `shared/llm/config.py`, `gepa_standalone/universal_optimizer.py`,
  `tests/test_judge_role.py`, `tests/test_role_startup.py` (si fija la sonda del
  juez heredado).

### 6-fix-3 Overrides de conexion y limpieza (R3, R5) — Sonnet 5.5

- Implementa D14. Test RED primero en `tests/test_role_connection.py`:
  `from_env("task", model=...)` (y `api_key`, `api_base`, `api_version`) lanza
  `ValueError`; `max_tokens=...` sigue funcionando.
- Archivos: `shared/llm/config.py`, `gepa_standalone/core/llm_factory.py`,
  `tests/test_role_connection.py`.

### 7 Verificacion real — sesion interactiva

- `gepa_standalone` con `rag_optimization.yaml` (ejercita el juez) y un caso
  corto de `dspy_gepa_poc`, presupuesto minimo, estudiante
  `azure/gpt-4.1-mini` y profesor `anthropic/claude-sonnet-5-5` con
  `LLM_API_KEY_REFLECTION`. Effort y thinking constantes en todo el lote
  (precondicion de SC-002 mientras D-028 siga abierta).
- Registrar en este plan: log de arranque por rol, `models` y `usage` de
  `run.json`, filas del CSV y el resultado de `seed_triage` sobre ellas.

### 7-fix-1 Juez en `check_deployments` con `--env-file` (R8) — Opus 5.5, interactiva

- Test RED primero en `tests/test_check_deployments.py`: `--env-file` con
  `LLM_MODEL_JUDGE` definido solo en el archivo -> el juez figura en la salida.
- Implementacion: `role_configs` resuelve `task` y `reflection` con `from_env` (que
  carga `LLM_ENV_FILE`) antes de leer `LLM_MODEL_JUDGE`.
- Archivos: `shared/utils/check_deployments.py`, `tests/test_check_deployments.py`.

### 7-fix-2 Snapshot DSPy en la migracion (R9) — Opus 5.5, interactiva

- Test RED primero en `tests/test_judge_registry.py`: fila con snapshot DSPy
  (`module:` y `adapter:` sin `type`) y sin `run.json` -> `Modelo Juez` vacio y no
  contada en `judge_unknown`; snapshot sin `module` ni `adapter.type` sigue
  contando como desconocido.
- Implementacion: en `_is_rag_run`, un snapshot sin `adapter.type` con seccion
  `module` (exclusiva de DSPy, que no tiene RAG) es no RAG. Mensaje de `main` con
  la causa exacta.
- Archivos: `shared/utils/migrate_metrics_csv.py`, `tests/test_judge_registry.py`.

### Cierre — sesion interactiva, Opus 5.5

- `[SDD-Check]` en `historial/sdd.md`; estado de D-028 y D-029 (a); Coverage
  mapping vigente; spec y `specs/SPECS_REGISTRY.md` a `active`; plan marcado
  cerrado.

## Lanzamiento por CLI (modo no interactivo)

Cada subfase de las fases 1 a 6 corre como una sesion `-p` aparte, desde Git
Bash en la raiz del repo, con el modelo de la tabla. La fase 7 y el Cierre van
en sesion interactiva.

- Subfases Opus 5.5: `claude -p ... --model claude-opus-5-5`.
- Subfases Sonnet 5.5: `claude-e -p ... --model claude-sonnet-5-5` (perfil de
  empresa; ver la referencia de los wrappers en la memoria del proyecto).

```bash
SUB=1a                                   # subfase a ejecutar
CLI=claude-e; MODEL=claude-sonnet-5-5    # Opus: CLI=claude; MODEL=claude-opus-5-5
export PYTHONUTF8=1                      # salida redirigida en Windows (cp1252)
mkdir -p "$HOME/spec106_logs"            # logs fuera del repo
"$CLI" -p "Implementar SPEC-106 subfase $SUB segun specs/plans/PLAN_SPEC-106_roles_intercambiables.md. \
Leer solo lo indicado en 'Consumo de tokens' del plan. \
Los tests MUST verificar el comportamiento de la spec, con respuestas reales via el helper de tests/conftest.py. \
Al cerrar: ci_local.sh verde, commit de la subfase y, en commit aparte de docs, estado en la tabla del plan y Coverage mapping de la spec. \
No pasar la spec a active. \
Sesion no interactiva: si algo exige decision del usuario o un archivo fuera de la lista, no improvisar; \
anotarlo en 'Bloqueos' del plan, no commitear y terminar." \
  --model "$MODEL" \
  --permission-mode acceptEdits \
  --allowedTools "Bash(./shared/utils/ci_local.sh:*) Bash(.venv/Scripts/python.exe -m pytest:*) Bash(.venv/Scripts/python.exe -m ruff:*) Bash(git status) Bash(git diff:*) Bash(git log:*) Bash(git add:*) Bash(git commit:*)" \
  | tee "$HOME/spec106_logs/$SUB.log"
```

Reglas:

- Una subfase por invocacion, en el orden de Dependencias.
- En este equipo el interprete es `.venv/Scripts/python.exe` (Windows); en
  Unix, `.venv/bin/python`, y se ajusta `--allowedTools`.
- Un relanzamiento tras bloqueo continua sobre el arbol sin commitear; la
  resolucion se registra antes en este plan (commit solo del plan).

## Seguimiento

Una sesion interactiva de Opus 5.5 supervisa las fases 1 a 6. No implementa ni
guarda estado propio: el estado es la columna Estado de este plan.

Arranque: "Supervisar SPEC-106 segun la seccion Seguimiento de
specs/plans/PLAN_SPEC-106_roles_intercambiables.md".

Ciclo por subfase:

1. Tomar la primera subfase `pendiente` cuyas dependencias esten `hecho`.
2. Lanzarla con el comando de "Lanzamiento por CLI" en segundo plano y esperar
   el aviso de fin (sin polling).
3. Aplicar el control de salida. Si pasa, volver a 1. Si falla, detenerse e
   informar al usuario: no relanzar ni corregir por cuenta propia.

Control de salida (todos deben cumplirse):

- Commit nuevo (`git log -1`) y arbol limpio (`git status`).
- `./shared/utils/ci_local.sh` verde.
- La subfase figura `hecho` con el hash y no hay bloqueo nuevo en "Bloqueos".
- `git diff --stat` del commit toca solo los "Archivos" de la subfase.
- El diff cumple los FR de la fila, contrastado con el texto de la spec. Diff
  completo en 1b, 2a y 3b, y cuando otro punto falla.
- La spec sigue en `draft`.

Paradas obligatorias (la sesion se detiene y espera al usuario):

- Despues de 1b (nucleo) y despues de 2a (sonda).
- Despues de 6: el usuario aprueba los hallazgos que se corrigen.
- Antes de la fase 7: gasta API real.

Contexto del supervisor: de cada log leer solo el final (`tail -n 40`); abrir el
log completo o el diff solo cuando un control falla.

## Hallazgos de la revision

Subfase 6 (2026-11-27, Opus 5.5): diff `8aa6ff7..HEAD` contrastado con el texto de
cada FR y SC de la spec, sin red. Severidad: alta (incumple un MUST en un caso
alcanzable), media (incumple un MUST en un caso borde), baja (robustez o
limpieza, sin incumplir la spec). Ningun hallazgo se corrigio: cada uno que el
usuario apruebe va a una subfase `6-fix-N` (Sonnet 5.5, test RED previo).

Sin hallazgos de severidad alta.

- R1 (media, FR-006, `shared/utils/migrate_metrics_csv.py::_is_rag_run`). Si el
  run no tiene `run.json`, devuelve "desconocido" sin mirar `config_snapshot.yaml`:
  la consulta del snapshot solo ocurre cuando `run.json` existe y no tiene
  `models.judge`. D10 dice "por `run.json` o, sin eso, por `config_snapshot.yaml`".
  Una fila RAG previa con snapshot pero sin `run.json` queda con `Modelo Juez`
  vacio y, por D11, no es comparable con una corrida nueva (SC-006 en ese caso
  borde). Correccion propuesta: si `_run_json` es None, seguir al snapshot.
- R2 (baja, FR-004, `shared/llm/config.py::resolve_judge_config` y
  `LLMConfig.validate`). Sin `LLM_MODEL_JUDGE`, el juez es una copia del profesor
  con `role="judge"`; si su validacion local fallara, el mensaje pediria
  `LLM_API_KEY_JUDGE` / `LLM_MODEL_JUDGE`, variables que FR-004 manda ignorar en
  ese caso. Hoy no es alcanzable: el profesor, con la misma configuracion, se
  valida antes y falla primero. Ademas la sonda se repite contra el mismo
  endpoint y modelo (una llamada de red mas por corrida RAG, sin informacion
  nueva). Propuesta: decidir si el juez heredado se sondea (FR-005 dice "los
  roles que esa corrida usa") y, si se mantiene, que sus mensajes nombren las
  variables del profesor (`env_sources` ya las tiene).
- R3 (baja, FR-003, `LLMConfig.from_env`). Los `**overrides` se aplican despues
  de resolver proveedor, ancla, herencia y `env_sources`; un override de `model`
  (o `api_key`) dejaria `inherits_global` y `env_sources` desalineados con la
  config final. Ningun llamador de produccion lo hace (`llm_factory` solo pasa
  `max_tokens`). Propuesta: documentarlo en el docstring o rechazar overrides de
  conexion.
- R4 (baja, FR-006, `shared/utils/seed_triage.py::print_targets`). Muestra una
  terna por framework tomada del primer diagnostico; en `gepa` conviven casos RAG
  y no RAG, asi que la linea "Juez (RAG)" depende del orden y puede decir
  "(no aplica)" aunque haya casos RAG. Solo afecta la impresion; la terna de cada
  diagnostico (`Diagnosis.target`) es correcta.
- R5 (baja, limpieza, `gepa_standalone/core/llm_factory.py::validate_llm_connection`).
  Funcion sin llamadores que valida solo `task` (semantica previa a D6). Propuesta:
  eliminarla.
- R6 (observacion, fuera de alcance de SPEC-106, `gepa_standalone/adapters/
  base_adapter.py`). `BaseAdapter.__init__` reconstruye la config de tarea desde
  el entorno (`get_task_config()`) en lugar de recibir la que se valido en el
  Step 2: es el mismo patron que FR-004 prohibio para el juez. Hoy la conexion
  resultante es la misma (mismo `from_env`), asi que no incumple FR-005. Registrar
  como deuda en el Cierre, junto a la de `variable` en `infraestructura`.

Verificado sin hallazgos:

- FR-001: `_env` con `strip()`, vacio = no definido; modelo sin default y
  `validate()` nombra rol y `LLM_MODEL_<ROL>` con proveedor `unset`.
- FR-002 / SC-004: `tests/test_role_connection_golden.py` sin editar desde 1a;
  `ci_local.sh` verde en esta revision.
- FR-003 / SC-003: herencia solo con proveedor igual al ancla; `api_base` y
  `api_version` (con su default) nunca a `anthropic/` ni a otro proveedor;
  `LLM_API_BASE_<ROL>` en `anthropic/` se envia sin aviso; `provider_of` unica
  fuente en `config.py`, `errors.py` y `dspy_lm.py`;
  `TestNoLeakBetweenProviders` sin red.
- FR-004: bucket `judge` propio, `Tokens Reflection` = reflexion + juez en ambos
  orquestadores, costo por bucket con el modelo de su rol, juez construido en
  `build_llm_configs`, validado en el Step 2 e inyectado (`SimpleRAGAdapter` ya no
  lee el entorno); `Modelo Juez` vacio fuera de RAG.
- FR-005 / SC-005: sonda por `_raw_completion` con `num_retries=0`, sin uso ni
  contador; clasificacion por capa 1 sin ramas por subcadena;
  `LLMConnectionError` con rol, clase y variable; validacion local de todos los
  roles antes de la primera sonda; `baseline_only.py` solo con `task`; carga de
  `LLM_ENV_FILE` sin ninguna credencial en `config.py` y `check_deployments.py`.
- FR-006 / SC-006: `provider` y `endpoint_host` en `effective_params` (llegan a
  `run.json` por `collect_model_info`), sin credencial; logger agrega columnas
  faltantes con reescritura atomica y `[WARN]`; terna cruda en `seed_protocol` y
  `seed_triage`, con sugerencia de migrar (salvo R1).
- FR-007: `connection_summary()` impreso por rol en ambos subproyectos, sin
  credencial ni `api_base` completo.
- FR-008: `check_deployments` por rol y endpoint; rol no Azure "no aplica".
- FR-009: docs y `.env.example` cubiertos en 5b (no releidos en esta revision,
  fuera de "Consumo de tokens").
- Arquitectura: `litellm.completion` solo en `shared/llm/call.py::_raw_completion`
  (mas la excepcion de `check_deployments`); `shared/` no importa los
  subproyectos; solo `dspy_lm.py` importa `dspy`; tests nuevos con
  `make_completion_response` / `patch_litellm_completion` y payloads de
  `tests/litellm_failure_payloads.py`.

## Verificacion real (fase 7)

Sesion interactiva, 2026-11-27, base `77b3351`. Estudiante `azure/gpt-4.1-mini`
(conexion global Azure), profesor `anthropic/claude-sonnet-5-5`
(`LLM_API_KEY_REFLECTION`); en `gepa_standalone` juez propio
`anthropic/claude-sonnet-5-5` (`LLM_MODEL_JUDGE`, `LLM_API_KEY_JUDGE`). Effort y
thinking sin definir en el `.env`: el profesor y el juez Claude quedaron en
`effort: medium (default)` y `thinking: adaptive` en ambas corridas (constantes en
el lote, precondicion de SC-002 con D-028 abierta).

Pasos previos:

- `check_deployments --env-file` en ambos `.env`: `task` `[OK] Activo`
  (`gpt-4.1-mini` en `a-sand-openai.openai.azure.com`), `reflection` "no aplica".
  El juez no se listo en `gepa_standalone` (ver R8).
- `migrate_metrics_csv` sobre ambos CSV maestros (backups
  `.bak-20261127_160646` y `.bak-20261127_160657`): GEPA 690 filas, 18 RAG con
  `Modelo Juez` = `Modelo Profesor`, 395 sin saber si son RAG; DSPy 614 filas, todas
  "sin saber si son RAG" (ver R9).

SC-001, GEPA (`rag_optimization.yaml`, 60 metric calls, usados 68; run `235a07e5`,
`runs/rag_optimization/2026-11-27_161410_2909060d`):

- Log de arranque (Step 2): `Rol: task | azure | azure/gpt-4.1-mini |
  a-sand-openai.openai.azure.com`, `Rol: reflection | anthropic |
  anthropic/claude-sonnet-5-5 | api.anthropic.com`, `Rol: judge | anthropic |
  anthropic/claude-sonnet-5-5 | api.anthropic.com`; aviso de que `LLM_API_BASE` no
  se hereda a `reflection` ni a `judge`; sondas de los tres roles OK.
- `run.json` `models`: `provider`/`endpoint_host` `azure`/`a-sand-openai...` (task),
  `anthropic`/`api.anthropic.com` (reflection y judge).
- `usage`: task 78 llamadas (53490 + 9359 tokens), reflection 8 (21101 + 11003),
  judge 78 (60777 + 16067); `cost_usd` 0,448095.
- Fila CSV: `Modelo Juez` = `anthropic/claude-sonnet-5-5`; `Tokens Task` 62849;
  `Tokens Reflection` 108948 (= reflexion + juez, FR-004); `Costo Real USD`
  0,448095. Baseline 31,25, optimizado 93,75, test 92,50.

SC-001, DSPy (`dynamic_sentiment_hard.yaml`, 30 metric calls; run `3182b393`,
`runs/sentiment_hard_20261127_160756`):

- Log de arranque: `task | azure | azure/gpt-4.1-mini |
  a-sand-openai.openai.azure.com` y `reflection | anthropic |
  anthropic/claude-sonnet-5-5 | api.anthropic.com`.
- `run.json` `models` con proveedor y host por rol; `usage`: task 69 llamadas
  (33465 + 5936), reflection 1 (850 + 753), judge 0; `cost_usd` 0,017811.
- Fila CSV: `Modelo Juez` vacio (no RAG); `Tokens Reflection` 1603. Baseline 75,00,
  optimizado 75,00, test 86,67.

SC-002 (sin red, sobre las filas resultantes):

- `seed_triage --list`: `rag_optimization` N=1 ("45 fila(s) previa(s) de otro
  modelo se ignoran") y `dynamic_sentiment_hard` N=1 ("20 ... se ignoran").
- `seed_protocol.filter_reference_by_models` con la fila nueva como lote: RAG 0 de
  45 previas comparables (ternas previas: `azure/gpt-4.1-mini` / `azure/gpt-4o` /
  `''` 27, `.../azure/gpt-4o/azure/gpt-4o` 5, otras de gpt-5 y gpt-5.4); sentiment 0
  de 20 (`azure/gpt-4.1-mini` / `azure/gpt-4o` 15, gpt-5.4 5). Mismo caso, dataset y
  estudiante; solo cambia el profesor (y el juez en RAG): las filas nuevas no se
  comparan con la combinacion anterior.
- `seed_protocol --report-only` no filtra sin lote nuevo y lo avisa con `[WARN]`
  (conducta de SPEC-100, sin cambio).

Hallazgos nuevos de la fase 7 (sin corregir; pendientes de decision del usuario):

- R8 (media, FR-008, `shared/utils/check_deployments.py::role_configs`). Decide si
  incluye `judge` leyendo `LLM_MODEL_JUDGE` de `os.environ` antes de que
  `LLMConfig.from_env` cargue `LLM_ENV_FILE` (la carga es perezosa, en el primer
  `from_env`). Con `--env-file` (o `LLM_ENV_FILE`) y el juez definido solo en ese
  `.env`, el juez no se verifica. Correccion propuesta: cargar el `.env` antes de
  armar la lista de roles (o resolver `task` primero y despues decidir el juez).
  Test RED: `--env-file` con `LLM_MODEL_JUDGE` solo en el archivo -> el juez figura.
- R9 (baja, FR-006, `shared/utils/migrate_metrics_csv.py`). En el CSV de DSPy cada
  fila cuenta como "sin saber si son RAG (sin run.json ni config_snapshot.yaml)":
  los snapshots de DSPy existen pero no tienen `adapter.type`. El resultado
  (`Modelo Juez` vacio) es correcto porque DSPy no tiene RAG; el conteo y el mensaje
  engañan. Propuesta: tratar un snapshot sin `adapter` (DSPy) como no RAG, o ajustar
  el mensaje.

## Bloqueos

(ninguno)

4a hecha (e902fba). Tests existentes ajustados (FR-006):
`tests/test_sc006_no_failure_regression.py` (`CSV_COLUMNS` con `Modelo Juez`) y
`tests/test_shared_logging_consolidation.py::test_append_adds_missing_columns_to_legacy_header`.

Resuelto 2026-11-27, 4a: el usuario aprueba agregar `"Modelo Juez"` despues de
`"Modelo Profesor"` en `CSV_COLUMNS` de `tests/test_sc006_no_failure_regression.py`
(sin tocar aserciones) y acepta el cambio de
`tests/test_shared_logging_consolidation.py::test_append_adds_missing_columns_to_legacy_header`
(FR-006: columnas faltantes se agregan, no se descartan). Relanzar 4a sobre el
arbol sin commitear: aplicar la correccion, `ci_local.sh` y commitear.

4b hecha (a10f647). Tests existentes ajustados (FR-006, terna): `TARGET` y el
helper `_row` de `tests/test_seed_triage.py` (agregan juez) y sus aserciones de
`_matches`. `ConfigInfo` expone `adapter_type` (en `seed_protocol.py`, archivo de
la lista). Desvio menor: `target_models(framework, adapter_type="")`.

## Proxima sesion

**Plan cerrado (2026-11-27).** SPEC-106 `active` (iteracion 2); fases 1 a 7, sus
correcciones y Cierre `hecho`. Resumen y `[SDD-Check]` en `historial/sdd.md`
(entrada 2026-11-27). D-028 y D-029 siguen abiertas; la deuda sin corregir quedo
registrada como D-030 (R4), D-031 (R6), D-032 (R7) y D-033 (`variable` en
`infraestructura`). Lo que sigue debajo es el estado historico de la ejecucion.

Plan aprobado por el usuario el 2026-11-27, con H1 resuelta. 1a hecha
(404af1d) y 1b hecha (c0f7c64). Revision del nucleo por el usuario
(2026-11-27): aprobado con una correccion, el modelo sin default (D12, subfase
1b-fix-1, hecha en 1e23351). Siguiente subfase: 2a (Opus 5.5). Tests existentes
ajustados en 1b-fix-1: `mock_env` (agrega `LLM_MODEL_REFLECTION`),
`test_shared_llm.py::test_defaults_without_env` (asevera el default, pasa a D12)
y `TestEnvSources` (la igualdad de `env_sources` incluye `model`).
2a hecha (7cc3840): `_raw_completion` es el unico sitio de `litellm.completion`
en `shared/llm/call.py`; `probe_completion` y `validate_connection` sin ramas
por subcadena. Notas para la revision de la sonda: (1) `variable` del error es
siempre la de la credencial (`env_sources["api_key"]`, o la esperada si no hay
fuente), tambien en `infraestructura`; las sugerencias de `configuracion` nombran
ademas la variable de endpoint y de modelo. (2) Una respuesta 200 no sana con
texto parcial (`length` con texto) tambien cuenta como conexion valida con
`[WARN]`, igual que sin texto. (3) `test_shared_llm.py`: los tests por subcadena
(401/404/429/VNet/generico) pasan a excepciones tipadas de LiteLLM; el de VNet
se reemplaza por uno que fija que el texto "429" no decide la clase. Parada
obligatoria: el usuario revisa la sonda antes de 2b.
Revision de la sonda por el usuario (2026-11-27): nota (2) aceptada. Nota (1)
aceptada para esta spec; mejora posterior, fuera de SPEC-106: en
`infraestructura` el campo `variable` no deberia nombrar la credencial (no es
la causa). Registrarla como deuda en el Cierre.
2b hecha (27f111f). `setup_models(roles=("task", "reflection"))` valida todos los
roles usados antes de la primera sonda e imprime `connection_summary()`;
`baseline_only.py` pide `roles=("task",)`; `validate_llm_connections` (GEPA)
valida y sondea `judge_config` si existe (lo construye 3b; hoy no existe). Tests
existentes ajustados: `test_dspy_orchestrator_failures.py` (los stubs de
`setup_models` aceptan `roles`). Observacion para 3b/4a: `collect_model_info`
(`shared/logging/metadata.py`, fuera de los archivos de 2b) no tolera
`reflection_config is None`; `baseline_only.py` no lo llama, asi que no hay
fallo hoy. En `save_aborted_run` de DSPy la reflexion tampoco es None porque el
optimizador usa ambos roles.
3a hecha (890d343). `UsageTracker` con bucket `judge`; `reflection_tokens_for_csv`
en ambos orquestadores; `cost_from_usage(..., judge_model=None)`. En GEPA el
modelo del juez sale de `adapter.judge_config` (`_judge_model()`; None sin juez
-> tarifa con el profesor). En DSPy no hay juez, no pasa `judge_model`. Test
existente ajustado: `test_failure_call.py::test_success_records_token_usage`
(asevera el pliegue viejo del juez en `reflection`; pasa al bucket `judge`).
Fuera de la lista de Archivos de 3a: desvio aceptado por el usuario
(2026-11-27) como correccion de una asercion que contradice FR-004; el archivo
se agrega a la lista de 3a.
3b hecha (e9fbb0f). `resolve_judge_config` en `shared/llm/config.py`; `build_llm_configs` arma
`self.judge_config` solo en RAG (overrides del YAML sin el max_tokens por defecto de la
reflexion) y `initialize_adapter` lo inyecta: `SimpleRAGAdapter(judge_config, ...)` es
obligatorio. `get_reflection_config` sigue en uso (profesor). Tests existentes ajustados
solo en la construccion del adapter (pasan `LLMConfig`): `test_anthropic_matrix`,
`test_describe_effective`, `test_empty_response`, `test_gepa_adapters`,
`test_gepa_adapters_failures`, `test_rag_judge_json`, `test_single_call_point`.
5a hecha (496ece3). `check_deployments` verifica `task`, `reflection` y `judge` (solo con
`LLM_MODEL_JUDGE`) con `LLMConfig.from_env` por rol; los deployments escaneados se llevan por
endpoint (api_base, credencial, version); un rol no Azure se informa "no aplica"; escaneo una vez
por endpoint Azure distinto; `LLM_ENV_FILE` se fija solo sin ninguna credencial (global ni por
rol). Tests nuevos en `tests/test_check_deployments.py` (9). Sin tests existentes ajustados.
6 hecha (35ec0a6). Revision sin red: sin hallazgos altos; R1 (media, migracion sin
`run.json` no consulta `config_snapshot.yaml`), R2 a R5 (bajas) y R6 (observacion fuera de
alcance), detalle en "Hallazgos de la revision". Sin cambios de codigo ni de la spec: ninguna
fila del Coverage mapping cambia por una revision. Parada obligatoria: el usuario aprueba que
hallazgos se corrigen (subfases `6-fix-N`) antes de la fase 7.
Hallazgos aprobados por el usuario (2026-11-27): R1 (6-fix-1), R2 (6-fix-2,
con aclaracion de FR-004 en la spec, D13) y R3 + R5 (6-fix-3, D14). Deuda para
el Cierre (no se corrigen en SPEC-106): R4 (`print_targets` muestra un juez por
framework segun el orden de los casos), R6 (`BaseAdapter` reconstruye la config
de tarea desde el entorno), R7 (supervisor: `save_aborted_run` y
`collect_model_info` no toleran `reflection_config is None`; hoy no alcanzable) y
`variable` en `infraestructura` (revision de la sonda 2a). Siguiente: 6-fix-1.
6-fix-2 hecha (dcd48c9). `LLMConfig.env_role` (D13); `validate`, `_source_variable` y
`_param_names` nombran las variables del profesor para el juez heredado;
`validate_llm_connections` valida el juez heredado pero no lo sondea. Con `LLM_MODEL_JUDGE`
sigue sondeandose. Tests nuevos en `tests/test_judge_role.py`; sin tests existentes
ajustados. Archivos: solo los de la lista (sin cambios en `test_role_startup.py`).
6-fix-3 hecha (36e9ec8). `from_env` lanza `ValueError` ante overrides `model`, `api_key`,
`api_base`, `api_version` (D14); `max_tokens` sigue. Borrada `validate_llm_connection`. Tests nuevos en
`tests/test_role_connection.py::TestConnectionOverridesRejected` (5); sin tests existentes ajustados.
Estado al 2026-11-27 (fin de la supervision de las fases 1 a 6): todas las subfases de
1a a 6-fix-3 `hecho`, `ci_local.sh` verde (2633 tests), spec en `draft`, sin bloqueos.
`.env.example` de ambos subproyectos revisados contra el codigo (332c569). Los `.env`
reales (no versionados) quedaron listos para la fase 7: estudiante `azure/gpt-4.1-mini`
con la conexion global de Azure, profesor `anthropic/claude-sonnet-5-5` con
`LLM_API_KEY_REFLECTION`, y en `gepa_standalone` juez propio (`LLM_MODEL_JUDGE` y
`LLM_API_KEY_JUDGE`); validacion local verde por rol, sin red. Effort y thinking sin
definir (default constante en todo el lote, precondicion de SC-002 con D-028 abierta).
No hace falta `.env` en la raiz del repo: cada subproyecto carga el suyo.

Siguiente: fase 7, sesion interactiva (gasta API). Pasos previos:
1. `python -m shared.utils.check_deployments --env-file gepa_standalone/.env`
   (y con `dspy_gepa_poc/.env`): una llamada minima por rol; confirma claves y el
   deployment `gpt-4.1-mini`.
2. `python -m shared.utils.migrate_metrics_csv` sobre el CSV maestro antes de la primera
   corrida, para que las filas RAG previas tengan `Modelo Juez` y sean comparables.
3. Corridas cortas segun el Detalle de la fase 7 y registro en este plan.
Arrancar con: "Fase 7 de SPEC-106 segun specs/plans/PLAN_SPEC-106_roles_intercambiables.md".
Fase 7 hecha (2026-11-27): SC-001 y SC-002 verificados con API real en ambos
subproyectos (detalle en "Verificacion real (fase 7)"). Dos hallazgos nuevos, R8
(media, `check_deployments` no ve el juez definido solo en `--env-file`) y R9 (baja,
conteo de la migracion en DSPy), pendientes de decision del usuario: corregir en
subfases `7-fix-N` (Sonnet 5.5, test RED previo) antes del Cierre, o registrarlos
como deuda en el Cierre. Siguiente: esa decision y despues el Cierre (Opus 5.5).
Hallazgos R8 y R9 aprobados por el usuario (2026-11-27): se corrigen ambos, en sesion
interactiva (Opus 5.5) en lugar de `-p` Sonnet.
Precondicion encontrada al correr `ci_local.sh` (7b7ad1c): con el `.env` real de la fase 7
(juez Anthropic y `LLM_API_KEY_JUDGE`) fallaban en local, no en CI, `test_sc005_logs_vs_run_json.py::
TestGepaStandalone::test_completed_rag_run_with_judge_failures` (aviso de herencia del juez) y
`test_shared_llm.py::TestLLMConfigFromEnv::test_env_file_override_loads_when_no_api_key` (una
credencial por rol impedia cargar `LLM_ENV_FILE`). Causa: `config.py` de cada subproyecto hace
`load_dotenv` al importarse y `clear_env` solo conocia las 6 variables globales previas a
SPEC-106. `tests/conftest.py` (fuera de las listas, excepcion de tests por FR-001: fixture que
la spec deja incompleto) fuerza esa carga y quita todo `LLM_*` del proceso; `clear_env` borra
por prefijo; se elimina `LLM_ENV_VARS`.
7-fix-1 hecha (ab91cea). `role_configs` resuelve `task` y `reflection` antes de leer
`LLM_MODEL_JUDGE`. Test nuevo `TestEnvFileTrigger::test_judge_defined_only_in_env_file_is_checked`;
`isolated_env` de `tests/test_check_deployments.py` deja de usar monkeypatch (un `delenv` sobre lo
que escribio `load_dotenv` lo restauraba en el teardown). Verificado sobre `gepa_standalone/.env`:
el juez figura en `check_deployments --quick --env-file`.
7-fix-2 hecha (d864369). `_is_rag_run`: snapshot con `module` y sin `adapter.type` -> no RAG;
mensaje de `main` con la causa exacta. Tests nuevos en `TestMigrationOfJudgeModel` (2). Sobre los
CSV reales: DSPy 615 filas no RAG (antes 614 "sin saber"); GEPA sin cambio (19 RAG, 277 no RAG,
395 sin directorio de corrida). `ci_local.sh` verde (2636 tests).
Siguiente: Cierre (Opus 5.5, interactiva). Deuda a registrar: R4, R6, R7 y `variable` en
`infraestructura`. Arrancar con: "Cierre de SPEC-106 segun specs/plans/PLAN_SPEC-106_roles_intercambiables.md".
