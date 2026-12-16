# Plan de implementacion — SPEC-115 limite de tasa del proveedor

Fuente del plan de ejecucion de [[SPEC-115-limite-de-tasa-proveedor]]. La spec
define que debe cumplirse (FR/SC); este documento define en que orden se
implementa, con que modelo de agente, que decisiones de diseno ya estan tomadas
y en que estado esta cada subfase. Si cambia un requisito, se edita la spec y
aca solo se ajusta la referencia.

Creado: 2026-11-27. Base: `e1a97e8` (SPEC-115 iteracion 2, `draft`; la
iteracion 3, del mismo dia, agrega FR-013 y SC-012, ver D18 y C9). Dependencias
cumplidas: SPEC-104, SPEC-105 y SPEC-106 `active`. Estado del plan: aprobado el
2026-11-27 (C1 a C8 confirmadas, ver "Decisiones a confirmar"); sin subfases
ejecutadas.

Revisado: 2026-11-29, base `2149318` (21 commits despues, SPEC-111 cerrada):
revision de conformidad de la spec y del plan con la arquitectura y las normas
(seccion "Revision de conformidad"). Agrega la subfase 0 (enmiendas de la spec
`draft` antes de los tests), C10 a C16, D19 a D23 ("Revision funcional") y el
entorno Linux.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude -p ... --model claude-opus-5-5`, perfil por defecto):
  cambios que cruzan el punto de llamada y la clasificacion de fallas
  (SPEC-104/105), concurrencia, sonda de conexion, enmiendas normativas a specs
  `active`, revision integral y cierre.
- Sonnet 5.5 (`claude-e -p ... --model claude-sonnet-5-5`, perfil de empresa):
  implementacion guiada por la spec, por las decisiones D1 a D23 de este plan y
  por tests ya escritos.

Leccion registrada (SPEC-104, subfase 2a): una subfase del punto de llamada
lanzada con Sonnet tuvo que relanzarse con Opus. Ante la duda en el punto de
llamada (`shared/llm/call.py`, `failures.py`, `attribution.py`), Opus.

Las decisiones de diseno se fijaron al escribir este plan, leyendo el codigo
(no hay subfases de diseno aparte). Si una decision choca con el codigo, la
sesion lo anota como bloqueo (ver Reglas) y no improvisa.

## Reglas de ejecucion

- La spec queda en `draft` hasta el Cierre. Ninguna subfase la pasa a `active`
  ni toca su fila en `specs/SPECS_REGISTRY.md`.
- Tests primero. Cuando RED y GREEN van en la misma subfase, la sesion escribe
  primero los tests, verifica que fallan por la razon correcta y despues
  implementa. Cuando van en subfases distintas (fase 1), los tests RED se marcan
  `@pytest.mark.xfail(strict=True, reason="SPEC-115 <subfase que los cierra>")`
  para que `ci_local.sh` quede verde; la subfase GREEN quita la marca. Los
  simbolos que aun no existen se importan dentro del test (no a nivel de
  modulo), para que el RED sea `xfail` y no un error de coleccion.
- Los tests verifican la spec, no el codigo actual (`docs/ARCHITECTURE.md`,
  Invariantes). Respuestas de LLM con `litellm.ModelResponse` via el helper de
  `tests/conftest.py`; excepciones de proveedor desde
  `tests/litellm_failure_payloads.py` (un payload nuevo se agrega ahi, D16).
  Sin red: ningun test llama a una API. Ningun test duerme de verdad (D15).
- Cada subfase cierra con `./shared/utils/ci_local.sh` verde y un commit
  `feat(spec-115): <subfase> <resumen>` (o `test(...)`, `docs(...)`). Commits
  sin trailer `Co-Authored-By`. Sin mezclar `-n`/`-q` con `git commit` en el
  mismo comando.
- Al cerrar una subfase: marcarla `hecho (<hash>)` en la tabla y pasar a
  vigente la fila del Coverage mapping de la spec que corresponda, en un commit
  aparte `docs(spec-115): estado de <subfase>`.
- "Archivos" del Detalle es la lista cerrada que usa el control de salida: el
  diff MUST NOT tocar otros (este plan siempre se puede editar). Si hace falta
  otro archivo, la sesion lo anota como bloqueo en "Bloqueos" y no commitea.
  Excepcion (decision del usuario, 2026-11-27, vigente desde SPEC-106): la spec
  manda y los tests se adaptan a ella. Un test existente, de cualquier archivo,
  cuya asercion fija una conducta que la spec cambia MAY ajustarse para que
  verifique la conducta nueva (asercion, fixture o constante que la spec
  modifica), sin bloqueo, listandolo en el resumen y en la nota de la subfase
  con el FR que lo motiva. Cualquier otro cambio fuera de la lista sigue siendo
  bloqueo.
- Arquitectura (`docs/ARCHITECTURE.md`): toda llamada al LLM pasa por
  `shared/llm/call.py::_raw_completion`; `shared/` no importa `gepa_standalone`
  ni `dspy_gepa_poc`; en `shared/` solo `dspy_lm.py` importa `dspy`; solo API
  publica de `dspy`, `gepa` y `litellm` (`litellm_response_headers` entra como
  superficie, FR-002). Sin emoticones. ASCII. Un doc, un proposito.

## Consumo de tokens (aplica a toda sesion `-p`)

- Leer solo: la spec, de este plan las secciones "Reglas de ejecucion",
  "Consumo de tokens", las decisiones que nombra la fila y el "Detalle" de la
  subfase. `AGENTS.md` ya llega por `CLAUDE.md`. No leer otros planes, ni
  `historial/sdd.md` (salvo 4b y Cierre), ni docs que la subfase no edita.
- Archivos de mas de 300 lineas: ubicar con Grep el simbolo y leer solo ese
  rango (`offset`/`limit`). Los rangos de "Puntos de entrada" son orientativos
  al `e1a97e8`.
- Durante el trabajo, pytest dirigido (`-q -x` sobre los tests de la subfase).
  `ci_local.sh` una vez al final, con la salida recortada (`| tail -n 40`); se
  repite solo si fallo.
- No explorar librerias instaladas: la verificacion de LiteLLM ya esta hecha en
  este plan ("Verificacion empirica"). Si una subfase la necesita, es un bloqueo.
- Resumen final de la sesion: maximo 15 lineas (subfase, commit, tests nuevos,
  tests existentes ajustados con su FR, desvios o bloqueos). El detalle va al
  plan, no a la salida.

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Spec | 0 Enmiendas de SPEC-115 (`draft`) antes de los tests: H1 a H6, C2, C4 a C6, R2 a R4, N5, N6, D19 (FR-013) y C14 a C16; fila en `specs/SPECS_REGISTRY.md` (iteracion 4) | FR-002 a FR-005, FR-009, FR-011 a FR-013, SC-003, SC-012 | C1 a C16, D19, D21 | Opus 5.5 (interactiva) | hecho (b2fbd54) |
| 1 Nucleo (`shared/llm`) | 1a Tests RED: funciones puras de limite de tasa, contador, validador y punto de llamada (xfail strict por subfase); payloads 429 nuevos | FR-001 a FR-004, FR-006 a FR-010 (contador), FR-013, SC-001 a SC-005, SC-007, SC-008 (contador), SC-011, SC-012 | D1 a D8, D11, D15, D16, D18 | Sonnet 5.5 | hecho (a821458) |
| | 1b `shared/llm/rate_limit.py` (decision, cabeceras, backoff, reloj), `LLMFailure.es_limite_tasa`, `FailureTracker` (presupuesto, conteo, esperas, cooldown, corte, `snapshot`, `is_rate_limit_abort`, `EXIT_RATE_LIMIT`), validador y reloj simulado autouse (GREEN de lo marcado "1b") | FR-001 (campo), FR-002, FR-003 (decision), FR-004, FR-009, FR-010 (contador), FR-013 (estado), SC-002, SC-008 (contador), SC-011 | D1, D2, D5 (estado), D7, D8, D11, D15, D18 (estado) | Sonnet 5.5 | hecho (cfd8840) |
| | 1c Punto de llamada: presupuesto propio del 429, espera por cabecera o backoff, 429 no transitorio sin espera, espera interrumpible, aviso `INFO` con modelo, corte por limite persistente; ajuste de los conteos de tests existentes (GREEN de "1c") | FR-001, FR-002, FR-003, FR-004, FR-005 (emision), FR-006, FR-008, FR-013, SC-001, SC-003, SC-004, SC-005, SC-012 | D2, D3, D4, D6, D18 | Opus 5.5 | hecho (73f3830) |
| | 1c-fix Correcciones de la revision de 1c: consola con stdout cerrado (A1), aborto inmediato en el punto de llamada (A2), test del tope con jitter (M1), corte consultado al terminar cada tramo (M2), `check_abort` antes de contar la espera (B1), lock de `FakeClock` (B2) | FR-002, FR-003 (ii), FR-005, FR-013, SC-004 | C14 (precision), C16, D4, D6, D19 | Opus 5.5 | hecho (f3d543d) |
| | 1d Cooldown compartido por rol entre hilos y propagacion de `es_limite_tasa` y `aborto_inmediato` por la atribucion contra el baseline (GREEN de "1d") | FR-007, FR-001 (propagacion), SC-007 | D2, D5 | Opus 5.5 | hecho (cc48a1f) |
| 2 Sonda y entry points | 2a Sonda con espera solo ante 429; `LLMConnectionError.rate_limited`; mensaje por causa | FR-011 (sonda), SC-009 (sonda) | D9 | Opus 5.5 | hecho (9e11929) |
| | 2b Entry points: codigo 75, orden `configure_failure_tracker` antes de la sonda en GEPA, handler `INFO` acotado, claves nuevas del YAML; SC-006 visible en consola | FR-005 (consola), FR-010, FR-011 (orden), SC-006, SC-008, SC-009 | D6, D8, D10, D11, D17 | Sonnet 5.5 | hecho (3b93be5) |
| 3 Runners | 3a `BATCH_COOLDOWN` y corte ante 75 en `run_dspy_total.sh` y `run_demos_gepa.sh` (helper comun), tests con python simulado | FR-012 (runners), SC-010 (runners) | D12, D13 | Sonnet 5.5 | hecho (2949fda) |
| | 3b `run_seeds`: corte ante 75 y `BATCH_COOLDOWN` con `--jobs 1` | FR-012 (`run_seeds`), SC-010 (`run_seeds`) | D14 | Sonnet 5.5 | hecho (0ae679a) |
| 4 Docs y enmiendas | 4a Docs: `GEPA_MANEJO_ERRORES.md`, `LLM_CONFIG.md`, `YAML_CONFIG_REFERENCE.md`, `METADATA_REPRODUCIBILIDAD.md`, `DEVELOPMENT.md`, `PROTOCOLO_N_SEEDS.md` | FR-004, FR-005, FR-009, FR-010, FR-011, FR-012 (docs) | todas | Sonnet 5.5 | hecho (e0fc52b) |
| | 4a-fix Correcciones de la revision de 2b a 4a: `baseline_only.py` con 75 tambien ante la sonda (F1), tests de consola de los `main()` sin fuga del logger (F2), docs de C16, H1 y el 429 de tamano (F3), corte durante la espera de cooldown de un hilo que ya espero (F5) | FR-005, FR-010, FR-011, FR-013, SC-006 | C16, D6, D8, D19 | Opus 5.5 | hecho (0d2b8b1) |
| | 4b Enmiendas de SPEC-104 (FR-006, FR-007, FR-011, FR-015), SPEC-105 (FR-002, FR-011; C10) y SPEC-106 (FR-005) con traza en `historial/sdd.md` | FR-003, FR-005, FR-011 | C10 | Opus 5.5 | hecho (5a09ca7) |
| 5 Revision | 5 Revision integral sin red contra la spec (diff `b2fbd54..HEAD`); hallazgos al plan | todos | todas | Opus 5.5 | hecho (157041e) |
| | 5-fix-1 Limpieza de `tests/test_rate_limit_wait.py` (R2): quitar `red()` y actualizar el docstring del modulo | - | - | Sonnet 5.5 | hecho (a4237ec) |
| 6 Verificacion (sesion interactiva, opcional) | Corrida corta real por subproyecto sin 429 forzado (regresion: `rate_limit_waits` en cero, salida 0); el 429 se verifica simulado | SC-005, SC-006 (regresion) | - | Sonnet 5.5 | hecho (2026-11-29, base `117927d`) |
| Cierre (sesion interactiva) | `[SDD-Check]`, spec y registro a `active`, Coverage mapping vigente, deuda | todos | - | Opus 5.5 | hecho (2026-11-29; ver `historial/sdd.md`) |

## Dependencias

- 0 -> 1a -> 1b -> 1c -> 1c-fix -> 1d. Todo lo demas requiere 1b.
- Con `specs/plans/PLAN_SPEC-105_revision_conformidad.md` (C11): su D4 cambia
  `_raw_completion` (`drop_params` por llamada, subfase 2c) y su D7 solo agrega
  "Relacionada con SPEC-115" (el texto de FR-002/FR-011 es de 4b, C10). Ninguna subfase de 1c a 2a corre mientras una
  subfase de ese plan tenga cambios sin commitear en `shared/llm/call.py`.
  Su D6 (`TestSurfaceInventoryIsComplete`, N8): si ya existe cuando corre 1b,
  la superficie `litellm.response_headers` se agrega tambien a
  `USED_NAME_TO_SURFACE` si el test la detecta (`rate_limit.py` lee la
  cabecera con `getattr` sobre la excepcion, sin importar `litellm`).
- 2a requiere 1c. 2b requiere 2a y 1d.
- 3a y 3b requieren 1b (usan `EXIT_RATE_LIMIT`); son independientes de la fase 2.
- 4a requiere 2b, 3a y 3b. 4a-fix requiere 4a. 4b requiere 4a-fix y las "Decisiones a confirmar".
- 5 requiere 4b. 5-fix-1 requiere 5. 6 requiere 5 y sus correcciones. Cierre requiere 6 (o su
  omision decidida por el usuario).

Orden lineal recomendado: 0, 1a, 1b, 1c, 1c-fix, 1d, 2a, 2b, 3a, 3b, 4a, 4a-fix, 4b, 5, 5-fix-1, 6, Cierre.

## Verificacion empirica (2026-11-27, al escribir el plan)

Entorno `.venv`: litellm 1.108.5, openai 3.57.0, httpx 0.28.1, dspy 3.5.0,
gepa 0.1.4. Sin red: `httpx.Client.send` interceptado con el mismo mecanismo de
`tests/test_litellm_failure_mapping.py::intercept_httpx`, llamando a
`litellm.completion(..., num_retries=0)` como `_raw_completion`. Scripts y salida
fuera del repo (`$HOME/spec107_logs/`: `test_verify_headers.py`,
`test_verify_azure_quota.py`, `test_verify_runner_fake_python.py`), corridos con
`.venv/Scripts/python.exe -m pytest <script> -s -p no:cacheprovider
--rootdir=<dir>`; no dejan archivos en el arbol.

Resultados (una llamada HTTP en todos los casos, `classify_exception` como se
indica):

| Caso (proveedor, respuesta) | Excepcion raiz | Clase SPEC-104 | `response.headers` | `headers` | `litellm_response_headers` | `body` |
|---|---|---|---|---|---|---|
| Azure 429 TPM, `retry-after: 20`, `x-ms-retry-after-ms: 19500` | `RateLimitError` 429 | infraestructura | `{}` | `None` | `httpx.Headers` con ambas | `None` |
| OpenAI 429 TPM, `retry-after: 2`, `retry-after-ms: 1500` | `RateLimitError` 429 | infraestructura | `{}` | `None` | `httpx.Headers` con ambas | dict (`code=rate_limit_exceeded`) |
| Anthropic 429, `retry-after: 7` | `RateLimitError` 429 | infraestructura | `{}` | `None` | `httpx.Headers` con `retry-after` | `None` |
| OpenAI 429 `insufficient_quota` | `RateLimitError` 429 | infraestructura | `{}` | `None` | sin `retry-after` | dict, `type` y `code` = `insufficient_quota` |
| Azure 429 `insufficient_quota` | `RateLimitError` 429 | infraestructura | `{}` | `None` | sin `retry-after` | `None` (ver H1) |
| OpenAI 429 "Request too large for ... (TPM)" | `RateLimitError` 429 | infraestructura | `{}` | `None` | sin `retry-after` | dict |
| OpenAI 413 "Request too large" (payload `413_too_large`) | `RateLimitError` 429 | infraestructura | `{}` | `None` | sin `retry-after` | dict |
| Azure 413 "Request too large" (payload `413_too_large`) | `APIError` 413 | configuracion | sin atributo `response` | sin atributo | `httpx.Headers` | `None` (ver H2) |
| OpenAI 429 `retry-after` en fecha HTTP | `RateLimitError` 429 | infraestructura | `{}` | `None` | la fecha tal cual (texto) | dict |

Conclusiones:

- Confirmado lo que afirma la spec sobre cabeceras: en los tres proveedores
  `exc.response.headers` llega vacio, `exc.headers` es `None` y las cabeceras
  del proveedor estan en `exc.litellm_response_headers` (`httpx.Headers`). Lo
  verificado es el transporte (lo que el proveedor envie llega ahi); que cada
  proveedor envie esas cabeceras concretas sale de su documentacion y de la
  revision externa, no se puede verificar sin red.
- Confirmado para OpenAI: `insufficient_quota` llega como `RateLimitError(429)`
  sin `Retry-After` y con `exc.body["type"]` y `exc.body["code"]` =
  `insufficient_quota`. NO confirmado para Azure: hallazgo H1.
- La conversion de "Request too large" a `RateLimitError` existe solo en la
  rama de mapeo OpenAI de LiteLLM (`exception_mapping_utils.py`, ~L432); en
  Azure el mismo texto queda `APIError(413)`: hallazgo H2 (solo redaccion).
- Runners: la prueba con python simulado funciona en Windows (Git Bash) con
  `.venv/bin/python` como script bash, `sleep` falso en `PATH`, stdin en bytes
  (`b"all\n1\n"`; en texto, Windows convierte a CRLF y el runner rechaza la
  seleccion), `SKIP_ENV_CHECK=1` y `KEEP_AWAKE=0`. Linea base registrada: hoy,
  con `CONTINUE_ON_FAIL=1`, una prueba que sale con 75 no detiene el batch
  (RED de SC-010). Cada invocacion del runner tarda 10 a 17 s en este equipo.

## Hallazgos (spec vs codigo o entorno) y enmiendas propuestas

Aprobadas el 2026-11-27; las aplica la subfase 0 (revision del 2026-11-29, R1).

- H1 (media, FR-003 (ii) y Contexto). En Azure, `insufficient_quota` llega como
  `RateLimitError(429)` con `exc.body = None`; el cuerpo con `type`/`code` =
  `insufficient_quota` solo queda en la cadena implicita `__context__`
  (`AzureOpenAIError` interna de LiteLLM y `openai.RateLimitError`), no en
  `__cause__` ni en un atributo publico. Atributos de la raiz: `code='429'`,
  `type='throttling_error'`, `rate_limit_type=None`, `category=
  'vendor_rate_limit'`; el texto solo dice "You exceeded your current quota".
  Consecuencia con el diseno de este plan: en Azure ese caso se trata como 429
  transitorio sin cabecera (7 llamadas, hasta 195 s por caso) y, si aborta,
  sale igual con 75 (`es_limite_tasa=True`). Enmienda propuesta: FR-003 (ii) y
  el Contexto dicen "en OpenAI"; "en Azure (litellm 1.108.5) el cuerpo no llega
  a `exc.body` y el caso se trata como transitorio sin cabecera"; un test de
  contrato fija `body is None` en Azure para que un upgrade que lo preserve se
  note. Alternativas descartadas: recorrer `__context__` (implicito, no es API
  publica, SPEC-105 FR-007) y buscar "exceeded your current quota" en el texto
  (excepcion textual nueva a SPEC-104 FR-015). Decision a confirmar C1.
- H2 (baja, Contexto, redaccion). "LiteLLM convierte en `RateLimitError` todo
  error cuyo texto contenga 'Request too large'" vale para la rama OpenAI del
  mapeo; Azure conserva `APIError(413)` (`configuracion`), como ya dice la
  fila de la matriz. Enmienda: "en la rama OpenAI del mapeo de LiteLLM".
- H3 (baja, FR-005, precision). Un handler en el logger `shared.llm` mismo
  desactiva el `lastResort` de Python para los WARNING/ERROR de
  `shared.llm.failures` (que hoy salen por `lastResort`, sin formato) y los
  pasaria por ese handler. El plan usa un logger hijo dedicado,
  `shared.llm.rate_limit` (D6). Enmienda: "acotado al logger
  `shared.llm.rate_limit`".
- H4 (baja, FR-011). "Si el 429 persiste o es no transitorio, la corrida MUST
  salir con 75" incluye literalmente el 429 de tamano (iii), que FR-003 marca
  `es_limite_tasa=False`. En la sonda (5 tokens) es inalcanzable. El plan sale
  con 75 si y solo si `es_limite_tasa` (coherente con FR-010). Enmienda: "si el
  429 por limite de tasa persiste o es no transitorio".
- H5 (baja, FR-004). Resuelta (C3, 2026-11-27): `failures.rate_limit_max_wait`
  acota solo el `Retry-After` (FR-003 (i)), no el backoff sin cabecera. Con los
  defaults no importa (60 < 120); con `rate_limit_max_wait: 10` el backoff
  llegaria igual a 60 s. Reabierta por F2 (C14): ver "Revision funcional".
- H6 (baja, matriz de proporcionalidad, redaccion). "195 s como maximo por
  caso" vale por llamada: un caso con varias llamadas (tarea y juez en RAG, o
  sonda de atribucion contra el baseline) puede sumar mas de una espera
  completa. Enmienda: "por llamada" en la matriz y en SC-003 donde aplique.

Decisiones del plan que interpretan o extienden la letra de la spec y que la
subfase 0 MUST llevar al texto de SPEC-115 (para que al Cierre la spec describa la
conducta implementada): C2 (FR-012: `seed_protocol` salta tambien los
`--config` restantes y devuelve 75), C4 (FR-005 y FR-009: las esperas por
cooldown emiten linea `INFO` y cuentan en `waits`/`seconds`), C5 (FR-009 y
FR-011: las esperas de la sonda cuentan en `rate_limit_waits`) y C6 (FR-012:
los runners salen con 75 al detenerse por limite del proveedor).

## Revision de conformidad (2026-11-29, al `2149318`)

Contra `docs/SDD_PROTOCOLO.md` (plantilla, Tramo 2), `docs/ARCHITECTURE.md`,
`docs/CONTRIBUTING.md`, las specs de las que depende y el codigo actual.
Severidad: ALTA = contradice una norma MUST o una spec `active`, o deja a una
subfase con dos fuentes en conflicto; MEDIA = deriva entre SSOTs o redaccion
fuera de norma; BAJA = estilo o precision.

| Id | Sev. | Donde | Hallazgo | Norma | Resuelve |
|---|---|---|---|---|---|
| R1 | ALTA | spec (Contexto, FR-003, FR-005, FR-009, FR-011, FR-012) vs este plan | Las enmiendas ya aprobadas (H1 a H6, C2, C4, C5, C6) quedaron para 4b, despues de la implementacion. Las subfases `-p` leen la spec y "los tests verifican la spec": 1a escribiria tests contra el texto viejo (p. ej. Contexto dice que `insufficient_quota` de Azure trae `exc.body`, el escenario 9 y H1 dicen lo contrario; FR-005 dice handler en `shared.llm`, D6 en `shared.llm.rate_limit`). Una spec `draft` se corrige antes de derivar | SDD Tramo 2 (la spec manda, el plan no repite requisitos); CONTRIBUTING (tests verifican la spec) | Subfase 0 |
| R2 | ALTA | spec, "Docs y specs con enmienda" | SPEC-105 (`active`) FR-002 dice "el unico reintento es el de infraestructura de SPEC-104" y FR-011 "el unico reintento es el de `infraestructura`". FR-001/FR-004 de SPEC-115 agregan un presupuesto propio del 429 y la spec no lista la enmienda de SPEC-105 | Coherencia entre specs vigentes | 0 (lista) y 4b (texto), C10 |
| R3 | MEDIA | spec, cabecera (`Origen`, iteraciones 2 y 3) | La cabecera narra la historia de las iteraciones (revision contrastada, huecos agregados, matriz por corrida). La plantilla tiene `Iteracion` y nada mas; la historia vive en `historial/sdd.md` | SDD Tramo 1/2; un doc, un proposito | 0: dejar en la spec solo el motivo (dos lineas: el 429 de Azure y la espera insuficiente) y llevar el resto a una entrada de `historial/sdd.md` |
| R4 | MEDIA | spec, Coverage mapping | "el plan de fases se crea al aprobar la spec": el plan existe y no esta enlazado | SDD Tramo 2: "La spec enlaza a su plan" | 0 |
| R5 | MEDIA | spec, Contexto | "estado al 2026-11-27" describe el codigo previo en presente (reintento unico, sonda sin reintento, `run_seeds` sin corte). Hoy es cierto; al implementar sera falso (mismo defecto que R2 de la revision de SPEC-105) | SSOT | Cierre: reemplazar por "Hechos de las librerias en que se apoyan los FR" (cabeceras, `body`, enrutado de "Request too large") y llevar el estado previo del codigo a `historial/sdd.md` |
| R6 | ALTA | este plan, "Lanzamiento por CLI", "Verificacion empirica", D13 | Escrito para Windows (Git Bash, `.venv/Scripts/python.exe`, `PYTHONUTF8`, CRLF). El equipo actual es Linux: el `--allowedTools` con `.venv/Scripts/python.exe` deja a la sesion `-p` sin permiso para correr pytest | Operativo | Corregido en esta revision ("Lanzamiento por CLI"); la tecnica de D13 es la misma en Linux sin el detalle de CRLF, y winpty queda sin verificacion local (riesgo ya listado) |
| R7 | MEDIA | `dspy_gepa_poc/reflexio_declarativa.py` (965 lineas), `gepa_standalone/universal_optimizer.py` (790) | 2b agrega codigo a dos archivos en o sobre el tope de 800 lineas (regla de estilo del agente, `~/.claude/rules-lib/common/coding-style.md`; no es SSOT del repo). El primero ya lo supera (previo) | Coding style | C12: en los entry points solo la llamada a `exit_code_for(e)`, `enable_rate_limit_console()` y las dos claves de `configure_failure_tracker`; la logica queda en `shared/llm`. Diff de 2b por entry point <= 15 lineas netas; la extraccion queda como deuda |
| R8 | BAJA | `shared/llm/failures.py` (513 lineas) | D2, D5, D7, D8, D11 y D18 suman estado al `FailureTracker` (estimado +150). Cabe bajo 800, pero mezcla conteo y espera | Cohesion | C13: el estado de espera (esperas, cooldown, corte) vive en una clase `RateLimitState` de `rate_limit.py`, propiedad del tracker (lo crea `_init_state`, comparte el lock); el tracker solo expone los metodos de D5, D7 y D18 |
| R9 | BAJA | spec FR-009 | `run.json` registra cuanto se espero pero no con que presupuesto (`rate_limit_retries`, `rate_limit_max_wait`); tampoco hoy `infra_retries`. Dos corridas con distinto presupuesto pueden diferir en casos NE | Espiritu de SPEC-111 (parametros efectivos) | Sin cambio en SPEC-115 (fuera de alcance); deuda en el Cierre |
| R10 | BAJA | este plan, "Puntos de entrada" | Rangos al `e1a97e8`; hoy `main` DSPy ~L940, `configure_failure_tracker` DSPy ~L154, GEPA ~L119, `run` GEPA ~L206, `call_with_infra_retry` ~L58, `checked_response` ~L176, `probe_completion` ~L225 | Precision | Orientativos (Grep); sin cambio |

Verificado sin hallazgo (al `2149318`): `ROLES`, `DEFAULT_THRESHOLDS` (sin
`infraestructura` en `reflection`), `DEFAULT_MIN_ATTEMPTS` (`task` 20) y
`DEFAULT_INFRA_RETRIES = 3` coinciden con el Contexto; `probe_completion` sigue
sin reintento; en GEPA `validate_llm_connections` (~L237) sigue antes de
`configure_failure_tracker` (~L258) y en DSPy despues; ambos `main` salen con 1
ante `RunAborted` y 130 ante Ctrl+C; `run_seeds` no cambio desde la base (SPEC-111
toco solo el informe) y ningun test lo llama; `litellm.exceptions` ya cubre
`status_code` y `body` en `SURFACES`, falta solo `litellm_response_headers`;
`call.py` (267 lineas) tiene margen; las referencias a SPEC-104 FR-006, FR-007,
FR-011, FR-015 y SPEC-106 FR-005 apuntan al texto correcto; las secciones
Contexto, Fuera de alcance y Alternativas descartadas son uso comun de las specs
del repo (SPEC-103 a SPEC-120), no desvio de la plantilla.

## Revision funcional (2026-11-29, segunda revision)

Criterio rector de la spec: la minima espera posible ante cada error y
continuidad de la corrida y del batch cuando el error se recupera; detencion
inmediata y con causa clara cuando no. Una revision externa contrastada con el
codigo (verificada en esta sesion) encontro, ademas de N1 a N9 (referencias del
plan, ya corregidas en el texto), estos defectos de diseno:

| Id | Sev. | Defecto | Resuelve |
|---|---|---|---|
| F1 | ALTA | Cooldown (D5) y corte (D18) con `num_threads > 1`: el corte no limpia el cooldown, la espera previa no mira el corte y un hilo dormido solo mira `check_abort` entre tramos. Tras el corte, llamadas del rol pueden dormir 60 a 120 s: incumple "0 s tras el corte" (FR-013). Todos los hilos despiertan del cooldown en el mismo instante (rafaga de 429) | D19 |
| F2 | ALTA | Sin tope acumulado por llamada: `Retry-After: 120` repetido 6 veces = 12 min por llamada antes del corte (y otros 12 en la sonda); `rate_limit_max_wait: 0` igual espera 195 a 234 s sin cabecera (C3) | C14 |
| F3 | ALTA | D5 re-sondea `monotonic()` en un `while`: con `time.sleep` parcheado o un despertar anticipado gira en vacio emitiendo lineas `INFO` y sumando `waits`. Mismo antipatron que D4 evito | D20 |
| F4 | MEDIA | (1) Azure `insufficient_quota` (H1) cuesta 195 a 234 s en la sonda, donde no hay corte. (2) `insufficient_quota` a mitad de corrida no aborta si no supera el umbral de SPEC-104 (p. ej. 20 de 200 = 0.10): la corrida termina `completed` con test NE y sale 0, el batch sigue sin saldo | (1) C14 la acota a 120 s; (2) C16 |
| F5 | MEDIA | (1) En `decide`, (i) gana sobre (iii): un "Request too large" con `Retry-After` alto marca `es_limite_tasa=True` y puede frenar el batch por un prompt grande. (2) `response_headers` toma la primera fuente no vacia aunque no tenga la cabecera. (3) `body` anidado en `body["error"]`. (4) La sonda reusa la espera con `check_abort` del tracker; `validate_connection` descarta el mensaje de la falla cuando hay `cause` | D21, D22, C15 |
| F6 | BAJA | `rate_limit_retries: 0` activaria el corte en el primer 429 sin haber esperado; `(( ))` en bash lee `08` como octal; `BATCH_COOLDOWN` no pausa entre `--config` de `seed_protocol`; el corte, como el cooldown, es por rol aunque los roles compartan cuota | D23; deuda en el Cierre |

D19. Corte y cooldown coherentes (F1; cambia la letra de FR-013, va en la
subfase 0):
- `activate_rate_limit_cut(rol)` limpia el cooldown del rol;
  `extend_cooldown` no hace nada con el rol en corte; la espera previa de D5 se
  omite con el rol en corte.
- `_rate_limit_wait` consulta entre tramos `check_abort()` y
  `rate_limit_cut(rol)`: si otro hilo activo el corte, la espera se interrumpe
  en el tramo siguiente (5 s como maximo) y la llamada falla sin reintento, como
  un 429 en corte. FR-013 pasa de "termina esa espera" a "la interrumpe en a lo
  sumo un tramo de FR-006". `seconds` cuenta lo dormido.
- Al despertar de un cooldown cada hilo suma su propio jitter `U(0, 0.25)` s
  (SC-007 se cumple: nunca antes de T).

D20. Espera previa sin bucle (F3): cada llamada lleva `waited_until` local
(inicial `-inf`). Espera solo si `cooldown_until(rol) > waited_until`, y tras
esperar fija `waited_until = until` esperado. Re-espera solo si otro hilo
extendio el cooldown mas alla, nunca porque `monotonic()` no avanzo. El
`FakeClock` de D15 es thread-safe (lock propio).

D21. Decision y cabeceras (F5.1 a F5.3):
- Orden de `decide` (C15): (ii) `insufficient_quota`, (iii) "request too
  large", (i) `Retry-After` > tope. Los tres siguen con 0 s de espera; solo
  cambia que un prompt grande nunca marca `es_limite_tasa=True`.
- `response_headers` deja de elegir una fuente: `retry_after_seconds` recorre
  las tres fuentes en el orden de FR-002 y, en cada una, las cabeceras por
  prioridad; gana la primera cabecera valida encontrada.
- `insufficient_quota` se busca en `body` y en `body["error"]` cuando es dict
  (campos estructurados, sin texto: SPEC-104 FR-015).

D22. Sonda (F5.4, D-033): `probe_completion` usa la misma espera sin consultar
el aborto del tracker (`check_abort=False`; no hay corrida) y con
`model=kwargs.get("model")`. `validate_connection`, con `rate_limited`, arma el
mensaje desde la `LLMCallFailure` (causa y espera) y no informa `variable` (la
credencial no es la causa): cierra D-033 para el 429; timeout y 5xx siguen como
D-033 abierta.

D23. Bordes (F6): el corte se activa solo si la llamada espero al menos una vez
(con `rate_limit_retries: 0` o `rate_limit_max_wait: 0` no hubo espera que
ahorrar; FR-013 iteracion 4); `batch_control.sh` compara con `[ "$BATCH_COOLDOWN" -gt 0 ]`;
`run_seeds` con `--jobs 1` pausa tambien entre el ultimo seed de un `--config`
y el primero del siguiente. Corte y cooldown por deployment y no por rol: deuda.

## Revision de 1c (2026-11-29, al `11b5614`)

Revision externa del diff de 1c, verificada por la sesion de Seguimiento contra
el codigo (A1 reproducido). Correcciones en 1c-fix salvo donde se indica.

| ID | Sev. | Hallazgo | Resolucion |
|---|---|---|---|
| A1 | ALTA | `_CurrentStdoutHandler.emit` llama `setStream`, que hace `flush()` del stream anterior fuera del `try` de `emit`: con ese stream cerrado (`capsys` entre tests, stdout redirigido) la linea `INFO` lanza `ValueError` y rompe la llamada. Latente hasta 2b | 1c-fix: asignar `self.stream = sys.stdout` en `emit` (el lock lo toma `Handler.handle`); test con un `TextIOWrapper` cerrado entre dos emisiones |
| A2 | ALTA | `insufficient_quota` solo marca `aborto_inmediato`; el aborto espera a `record()`. Se pierde en la atribucion contra el baseline (`BaselineOutcome` no lo lleva) y en DSPy con hilos se demora hasta la metrica (`FailedCallPrediction`) | 1c-fix: `_handle_rate_limit` llama `tracker.abort(marked, MOTIVO_ABORTO_INMEDIATO)` (aborto pendiente, como `configuracion`; `record` lo liquida sin duplicar el ERROR). 1d: `BaselineOutcome` y `attribute_failure` propagan tambien `aborto_inmediato` |
| M1 | MEDIA | FR-002 decia "sin superar el tope" y C14 (a) admite exceder en el jitter; `test_header_waits_never_exceed_the_cap_in_total` pasa por aritmetica (con `retry-after: 10` daria 30.375 s) | Spec iteracion 5 (FR-002 y matriz). 1c-fix: el test verifica la suma de lo pedido <= tope y lo dormido <= tope + 0.25 s por espera, con jitter `_high`; test `Retry-After: 60` repetido con `_high` -> 2 esperas |
| M2 | MEDIA | `test_thread_waiting_when_the_cut_is_activated_fails_without_waiting_again` fija 2 llamadas (reintenta tras un tramo unico) y FR-013 dice "fallar sin reintentar" | Usuario, 2026-11-29: 1 llamada. Spec iteracion 5 (FR-013: el corte se consulta tambien al terminar cada tramo). 1c-fix: implementarlo en `_rate_limit_wait` y ajustar ese test a `fn.calls == 1`; si `test_wait_is_interrupted_within_one_chunk_when_another_thread_cuts` pasa a XPASS, quitar su marca "1d" |
| B1 | BAJA | `_rate_limit_wait` cuenta la espera y emite la linea `INFO` antes del primer `check_abort`: espera fantasma de 0 s si el aborto llego con `fn()` en vuelo | 1c-fix: `check_abort` al inicio de `_rate_limit_wait`, con test |
| B2 | BAJA | (a) `FakeClock.sleep` intercambia `on_sleep` fuera del lock; (b) `test_cooldown_wait_does_not_consume_the_rate_limit_budget` no verifica que la espera de cooldown ocurrio; (c) Coverage mapping con frase residual y "Pendientes" incompleto | (a) 1c-fix; (b) 1d (asercion `clock.total >= 11.0` al existir la espera previa); (c) spec iteracion 5 |

## Revision de 2b a 4a (2026-11-29, al `cb9694c`)

Revision externa de las subfases 2b, 3a, 3b y 4a, verificada por la sesion de
Seguimiento contra el codigo. Correcciones en 4a-fix salvo donde se indica.

| ID | Sev. | Hallazgo | Resolucion |
|---|---|---|---|
| F1 | MEDIA | `baseline_only.py` sale con `exit_code_for` ante `RunAborted` (contra la decision de D6/D8 que decia 1) y no captura `LLMConnectionError`: un 429 persistente en su sonda sale con traceback y 1 | Usuario, opcion a: 4a-fix captura `LLMConnectionError` con `exit_code_for(e)` (test con `rate_limited` -> 75 y sin -> 1); decision reescrita en este plan (bloque de `baseline_only.py`) |
| F2 | MEDIA | Ningun test verifica que los tres `main()` llamen a `enable_rate_limit_console()`; `_gepa_main`/`_dspy_main` de `tests/test_rate_limit_exit.py` dejan el handler instalado en `shared.llm.rate_limit` (fuga entre modulos de test) | 4a-fix: fixture que restaura handlers y nivel del logger; un test por `main()` (GEPA, DSPy, `baseline_only`) que verifica el handler instalado |
| F3 | MEDIA | `docs/frameworks/GEPA_MANEJO_ERRORES.md` ("Aborto de la corrida") omite el aborto inmediato por `insufficient_quota` (C16); `docs/configuracion/LLM_CONFIG.md` dice que todo 429 no transitorio de la sonda sale con 75 (el de tamano sale con 1) y omite H1 (Azure `insufficient_quota` con `body=None`, transitorio sin cabecera acotado por el tope y FR-013) | 4a-fix: ajustar esos dos parrafos, enlazando a la spec sin copiar la matriz |
| F4 | BAJA | `0ae679a` y `5077a54` (3b) llevan `Co-Authored-By`; la fila de 4b omitia SPEC-104 FR-006 | Historia sin reescribir; la fila de 4b ya nombra FR-006 y 4b agrega `specs/SPECS_REGISTRY.md` a sus Archivos |
| F5 | BAJA/MEDIA | (a) `test_falla_comun_no_activa_la_pausa_posterior` contradice su asercion; (b) sin test e2e de `cortes` en consola (SC-006); (c) un hilo con `budget.attempt > 0` que espera un cooldown extendido por otro hilo y ve activarse el corte hace una llamada mas (FR-013 iteracion 5: "fallar sin reintentar") | 4a-fix: (a) renombrar; (b) test e2e con lineas de corte activado = `cortes` de `run.json`; (c) ese hilo falla sin la llamada siguiente (0 llamadas HTTP extra, `es_limite_tasa=True`, mensaje que nombra el corte); con `budget.attempt == 0` la llamada se sigue haciendo (decision de 1d, FR-013) |

## Hallazgos de la revision (subfase 5, 2026-11-29, al `fde1202`)

Revision integral sin red del diff `b2fbd54..HEAD` contra el texto de FR-001 a
FR-013 y SC-001 a SC-012 (no contra los resumenes de las sesiones). El rango
incluye 11 commits de `PLAN_SPEC-105_revision_conformidad.md` (C11: `a17b5fd` a
`9b418ce`, `drop_params` por llamada y docs de SPEC-105); se revisaron solo en
lo que toca a SPEC-115 (`_raw_completion` definitivo, sin conflicto).

Verificado:

- Nucleo (`shared/llm/rate_limit.py`, `call.py`, `failures.py`,
  `attribution.py`, `errors.py`, `config.py`): FR-001 (clase `infraestructura`
  sin clave nueva, `es_limite_tasa` y `aborto_inmediato` con default y
  propagados por la atribucion), FR-002 (tres fuentes en orden defensivo,
  prioridad ms antes que s, fecha HTTP acotada a >= 0, invalidos ignorados, sin
  `x-ratelimit-reset-*`, jitter positivo fuera del tope, backoff truncado al
  resto, cabecera mayor que el resto falla sin esperar), FR-003 (orden (ii),
  (iii), (i); `body` y `body["error"]`; aborto inmediato fijado en el punto de
  llamada), FR-004 (presupuestos independientes de `infra_retries`; `0` = nunca
  esperar; validacion en `configure` y `BaseConfigValidator`), FR-005 (logger
  `shared.llm.rate_limit`, handler solo en ese logger, `model` desde
  `checked_response`), FR-006 (tramos de 5 s, `check_abort` antes de contar y de
  cada tramo, `try/finally` para el tramo parcial), FR-007 (cooldown por rol bajo
  el lock, `waited_until` sin re-sondeo, jitter propio, omitido en corte, limpio
  con `reset`), FR-008 (mismo `fn`), FR-009 (`rate_limit_waits` en `snapshot`,
  ceros por rol), FR-010 (`EXIT_RATE_LIMIT`, `is_rate_limit_abort` por motivo,
  `infraestructura` y `total`; `exit_code_for` unica regla), FR-011 (sonda sin
  aborto, corte ni cooldown, esperas contadas, mensaje sin la variable de
  credencial, 75 solo con `es_limite_tasa`), FR-013 (corte solo tras una espera,
  limpia el cooldown, consultado en cada 429 y al terminar cada tramo, levantado
  por cualquier respuesta, linea `INFO` sin ` espera `).
- Entry points: `configure_failure_tracker` una sola vez y antes de la sonda en
  GEPA (DSPy ya lo hacia), `enable_rate_limit_console` en los tres `main()`,
  salida `exit_code_for` ante `RunAborted` y `LLMConnectionError`
  (`baseline_only.py` incluido, decision F1 de 4a-fix).
- Runners y `seed_protocol` (FR-012): validacion por regex antes de la primera
  prueba, pausa solo entre pruebas, 75 detiene aun con `CONTINUE_ON_FAIL=1`,
  resumen con causa y pruebas sin ejecutar, salida 75; `run_seeds` corta, `main`
  salta los `--config` restantes y devuelve 75, `BATCH_COOLDOWN` solo con
  `--jobs 1` (entre seeds y entre `--config`).
- Arquitectura: el 429 pasa solo por `_raw_completion`; `rate_limit.py` sin
  `dspy` ni imports de `shared.llm`; `shared/` no importa los subproyectos;
  superficie `litellm.response_headers` en `SURFACES` y `MUTATIONS`; ASCII y
  sin emoticones en el codigo y los tests nuevos.
- Tests: SC-001 a SC-012 corridos sin red (`tests/test_rate_limit_wait.py`,
  `test_rate_limit_exit.py`, `test_batch_runners.py` con python simulado,
  `test_seed_protocol.py`, `test_failures.py`, `test_role_probe.py`,
  `test_sc005_logs_vs_run_json.py`, `test_sc006_no_failure_regression.py`,
  `test_lib_contracts.py`, `test_shared_validation.py`, `test_attribution.py`,
  `test_litellm_failure_mapping.py`, `test_single_call_point.py`,
  `test_shared_llm.py`): 1368 passed, 0 skipped (los runners corrieron con bash),
  sin `xfail` de SPEC-115 pendientes, 26 s (reloj simulado, nadie duerme).

Hallazgos (ninguno ALTA ni MEDIA; ninguno toca el punto de llamada):

| ID | Sev. | Archivo | FR | Hallazgo | Propuesta |
|---|---|---|---|---|---|
| R1 | BAJA | `shared/llm/call.py::_cooldown_wait`; spec FR-002, FR-007 y matriz | FR-002, FR-007 | Las esperas de cooldown (`fuente=cooldown`) no descuentan del tope por llamada (`budget.consumed`): con `num_threads > 1` una llamada puede sumar esperas de cooldown mas sus propios 120 s. La letra de FR-002 cuenta solo cabecera y backoff, pero la User Story dice "nunca mas que un tope por llamada" y la matriz "a lo sumo `rate_limit_max_wait` acumulado por llamada". Con 429 persistente lo acota el corte (FR-013 limpia el cooldown); sin corte la cuota se esta recuperando. Resuelto por el usuario (2026-11-29): el tope excluye el cooldown. | Recomendado: enmienda de redaccion de la spec (FR-002 y matriz: "las esperas de cooldown de FR-007 no descuentan del tope; las acota FR-013"), sin cambio de codigo. Alternativa: descontarlas de `budget.consumed` (`5-fix`, Opus: toca el punto de llamada) |
| R2 | BAJA | `tests/test_rate_limit_wait.py` (docstring L9-L12, `red()` L61-L63) | - | Residuo del RED de 1a: el helper `red()` ya no se usa y el docstring del modulo sigue describiendo marcas `xfail` por subfase que no existen | `5-fix-1` (Sonnet): quitar `red()` y actualizar el docstring; sin test RED (no cambia conducta) |
| R3 | BAJA | `shared/llm/call.py` (`call_with_infra_retry` ~75 lineas, `_handle_rate_limit` ~57), `tests/test_rate_limit_wait.py` (1292 lineas) | - | Por encima de las guias de estilo (funciones < 50 lineas, archivos < 800). Sin defecto funcional | Deuda en el Cierre (no corregir ahora: extraer del punto de llamada exige Opus y no cambia conducta) |

Parada obligatoria (Seguimiento): el usuario aprueba que hallazgos se corrigen
antes de 6.

Resolucion (usuario, 2026-11-29, tras una revision externa que confirmo R1 a R3):

- R1: enmienda de redaccion, sin cambio de codigo (SPEC-115 iteracion 6: FR-007,
  matriz y User Story; las esperas de cooldown no descuentan del tope).
- R2: subfase `5-fix-1` (Sonnet 5.5).
- R3: deuda en el Cierre.
- Agregados de la revision externa, aplicados en el mismo commit que R1: P1
  ("Limites conocidos de la deteccion" de SPEC-104 decia que el 413 generico de
  OpenAI se reintenta; contradecia FR-015 enmendado en 4b), P2.1 (FR-010 de
  SPEC-115 nombra `baseline_only.py`, decision F1) y P2.2
  (`docs/frameworks/GEPA_MANEJO_ERRORES.md`: el aborto pendiente aplica tambien a
  `insufficient_quota`). R4 de la sesion de Seguimiento: la cabecera
  "Enmendada por" de 4b no esta en la plantilla SDD; se quita de SPEC-104,
  SPEC-105 y SPEC-106 y SPEC-115 lleva la linea `Enmienda:` (convencion
  existente).

## Decisiones de diseno

D1. Modulo nuevo `shared/llm/rate_limit.py` (sin `dspy` y sin importar nada de
`shared.llm`: la direccion es `failures.py -> rate_limit.py`, N3/C13; quien
llama pasa la excepcion raiz ya resuelta con `root_exception`). Funciones puras
y reloj:
- `RATE_LIMIT_LOGGER = "shared.llm.rate_limit"` (D6).
- `is_rate_limit(root) -> bool`: sobre la excepcion raiz, clase
  `RateLimitError` en el MRO o `status_code == 429`. Solo se consulta cuando
  `classify_exception` dio `infraestructura` (FR-001).
- `response_headers(root) -> Mapping[str, str]`: primer no vacio de
  `root.litellm_response_headers`, `root.response.headers`, `root.headers`
  (FR-002, orden defensivo; `getattr` con default, sin lanzar; claves sin
  distinguir mayusculas: `httpx.Headers` ya lo hace, un dict se normaliza).
- `retry_after_seconds(headers, now_wall) -> tuple[float, str] | None`:
  prioridad `retry-after-ms` (/1000), `x-ms-retry-after-ms` (/1000),
  `retry-after` (segundos `float`, o fecha HTTP con
  `email.utils.parsedate_to_datetime` menos `now_wall`, fecha sin zona = UTC,
  acotada a >= 0). Devuelve `(segundos, nombre_de_cabecera)`. Un valor no
  numerico, negativo, `nan` o `inf` se ignora y se pasa a la siguiente; ninguna
  valida = `None` (sin cabecera). MUST NOT leer `x-ratelimit-reset-*`.
- `RateLimitDecision` (dataclass frozen): `transitorio: bool`, `espera_pedida:
  float | None`, `fuente: str | None` (cabecera o `None`), `motivo: str | None`
  (`"insufficient_quota"`, `"retry_after_excede_tope"`, `"request_too_large"`),
  `es_limite_tasa: bool`.
- `decide(exc, max_wait, now_wall) -> RateLimitDecision`, orden (FR-003, campos
  estructurados primero): (ii) `exc.body` dict con `code` o `type` =
  `insufficient_quota` -> no transitorio, `es_limite_tasa=True`; (i) cabecera
  valida > `max_wait` -> no transitorio, `es_limite_tasa=True`, `espera_pedida`
  para el mensaje; (iii) "request too large" en `str(root).lower()` -> no
  transitorio, `es_limite_tasa=False`; si no, transitorio con la cabecera (o sin
  ella), `es_limite_tasa=True`. Igual a `max_wait` es transitorio.
- `backoff_seconds(n, uniform) = min(5 * 2**n, 60) * uniform(0.8, 1.2)` (n desde
  0); `header_wait(s, uniform) = s + uniform(0, 0.25)` (jitter positivo, el MAY
  de FR-002 se adopta; C7).
- Reloj inyectable: protocolo `Clock` con `monotonic()`, `time()` (pared, para
  la fecha HTTP), `sleep(s)` y `uniform(a, b)`. `SystemClock` resuelve
  `time.sleep`/`time.monotonic`/`time.time`/`random.uniform` en cada llamada
  (los parches globales vigentes de `time.sleep` siguen valiendo).
  `get_clock()`, y `use_clock(clock)` (context manager) para tests. Solo la
  espera de limite de tasa usa el reloj; el backoff de 1, 2 y 4 s de las demas
  fallas sigue con `time.sleep` (SC-005: 0 diferencias).

D2. `es_limite_tasa` hasta el contador (FR-001, FR-010):
- C16: `LLMFailure` gana tambien `aborto_inmediato: bool = False` (lo fija la
  capa de llamada con `insufficient_quota`); `record` fija el aborto con motivo
  `insufficient_quota` sin mirar umbral ni `min_attempts`.
- `LLMFailure.es_limite_tasa: bool = False` (ultimo campo, con default: las
  construcciones posicionales vigentes no cambian). Lo fija la capa de llamada
  (`call_with_infra_retry`, `probe_completion`) con `decision.es_limite_tasa`
  cuando la clase es `infraestructura` y `is_rate_limit`; en todo otro caso
  `False`.
- `with_case` y `dataclasses.replace` lo conservan. `BaselineOutcome` gana
  `es_limite_tasa: bool = False` (lo llena `BaselineProbe.outcome` desde la
  falla); `attribute_failure`, cuando sustituye la clase del caso por la del
  baseline, toma tambien su `es_limite_tasa` (1d). `failure_to_dict` lo incluye
  por `asdict` (la falla por caso de `base_adapter` gana la clave).
- `FailureTracker.record(failure)`: despues del filtro de `entrada_dato`
  repetido, suma `_rate_limit_failures[rol]` si `failure.es_limite_tasa`. No es
  una clave de conteo: `counts` no cambia (FR-001).

D3. Firma y bucle del punto de llamada (FR-001 a FR-005, FR-008):
- `call_with_infra_retry(fn, role, *, model=None, infra_retries=None,
  backoff_base=1.0, rate_limit_retries=None, rate_limit_max_wait=None)`. `None`
  = lo del `FailureTracker`. `model` es keyword con default `None` para no
  romper llamadas directas de tests; produccion siempre lo pasa y el aviso usa
  `"(sin modelo)"` si falta. `checked_response` pasa `model=kwargs.get("model")`
  (cubre `checked_completion*` y `CheckedEngine.complete`, que ya pone `model`
  en `kwargs`). Sin parametros nuevos en `checked_*`.
- Dos contadores independientes por llamada: `attempt_infra` (presupuesto
  `infra_retries`, espera `backoff_base * 2**n` con `time.sleep` y log DEBUG,
  igual que hoy) y `attempt_rl` (presupuesto `rate_limit_retries`). Un 429 solo
  consume el suyo; un 5xx solo el suyo.
- 429 (`infraestructura` y `is_rate_limit`): `decide(...)`. No transitorio ->
  lanza `LLMCallFailure` sin esperar, con `es_limite_tasa` de la decision y
  mensaje con la causa (`insufficient_quota`; "el proveedor pide N s, mayor que
  failures.rate_limit_max_wait=M s"; "request too large"). Transitorio con
  intentos -> espera `header_wait` o `backoff_seconds(attempt_rl)`, fija el
  cooldown del rol (D5), espera (D4) y reintenta. Agotado -> `LLMCallFailure`
  `infraestructura` con `es_limite_tasa=True` y mensaje "limite de tasa
  persistente tras N esperas".
- FR-008: el bucle llama siempre al mismo `fn` (mismos kwargs); el test lo fija
  comparando el `model` de cada llamada HTTP interceptada.

D4. Espera interrumpible (FR-006, FR-009): `_rate_limit_wait(role, model,
seconds, intento, total, fuente)` en `call.py`:
- Emite una linea `INFO` (D6) y llama `tracker.start_rate_limit_wait(rol)`
  (`waits += 1`). Una linea = una espera.
- Duerme en tramos de `RATE_LIMIT_CHUNK_S = 5.0` como maximo sobre una duracion
  planificada (no se re-sondea `monotonic` para decidir cuanto falta: con
  `time.sleep` parcheado a no-op el bucle no gira en vacio). Antes de cada tramo
  `tracker.check_abort()`. Cada tramo se mide con `clock.monotonic()` antes y
  despues, en `try/finally`, y suma a `tracker.add_rate_limit_seconds(rol, s)`:
  un `RunAborted` o Ctrl+C deja contado el tramo parcial.

D5. Cooldown por rol (FR-007, confirmado por el usuario):
- Estado en `FailureTracker` bajo su lock: `_cooldown_until: dict[rol, float]`
  (valores de `clock.monotonic()`, opacos para el tracker),
  `extend_cooldown(rol, until)` (conserva el maximo) y `cooldown_until(rol)`.
  `reset()` lo limpia (vive en `_init_state`).
- Lo fija el hilo que recibe un 429 transitorio, antes de dormir:
  `until = monotonic() + espera` (cabecera o backoff: ambos son "un 429 con
  espera").
- Antes de cada llamada (`fn()` en `call_with_infra_retry`), mientras
  `cooldown_until(rol) - monotonic() > 0`: espera ese resto con D4 (linea `INFO`
  con `fuente=cooldown`, cuenta en `waits` y `seconds`; C4). El hilo que fijo el
  cooldown no espera dos veces: al despertar, `monotonic() >= until`. La espera
  por cooldown MUST NOT consumir `attempt_rl` ni `attempt_infra`: el hilo no
  recibio un 429, solo difiere su llamada.
- Limitacion aceptada (letra de FR-007, "por rol"): el cooldown no se comparte
  entre roles aunque usen el mismo deployment (SPEC-106 permite, p. ej., tarea y
  juez sobre el mismo modelo); el 429 de un rol no difiere las llamadas del
  otro. Queda como deuda en el Cierre.
- Es reactivo: no limita hilos ni tasa (fuera de alcance de la spec). En
  `gepa_standalone` no hay hilos (no existe `num_threads`); aplica a
  `dspy_gepa_poc` (`dspy.Evaluate` y `dspy.GEPA` con `num_threads`).

D6. Aviso visible (FR-005, H3):
- Logger dedicado `shared.llm.rate_limit` (hijo de `shared.llm`), `logger.info`.
  Mensaje fijo (lo parsea SC-006): `Limite de tasa: rol=<rol> modelo=<modelo>
  intento <n>/<m> espera <s>s fuente=<retry-after-ms|x-ms-retry-after-ms|
  retry-after|backoff|cooldown>`, con `n` = intento que se va a hacer y `m = 1 +
  rate_limit_retries`; `s` con un decimal. En una espera por cooldown (D5) el
  hilo no recibio un 429: `n = attempt_rl + 1` de esa llamada (la llamada que
  difiere), sin consumir intento.
- `enable_rate_limit_console()` en `rate_limit.py`, exportada: agrega a ese
  logger (y solo a ese) un handler `INFO` que escribe en el `sys.stdout`
  vigente al emitir (subclase de `StreamHandler` con `stream` resuelto en
  `emit`, para que `capsys` lo vea), formato `"[INFO]  %(message)s"` (mismo
  prefijo que `shared.display.log_info`, sin importarlo), fija el nivel del
  logger en `INFO` y es idempotente. `propagate` queda en `True` (`caplog` lo
  captura; la raiz no tiene handlers, no hay duplicado). MUST NOT tocar el
  logger raiz ni `shared.llm`.
- La llaman los `main()` de ambos entry points tras `configure_stdio()` (2b) y
  `dspy_gepa_poc/scripts/baseline_only.py` al inicio de su `main` (SHOULD,
  mismo commit; ese script hoy no llama a `configure_stdio()`).
- No es una falla: no pasa por `record`, no suma a `counts` ni a `usage`.

D7. `run.json` (FR-009, SC-006): `FailureTracker.snapshot()` agrega
`"rate_limit_waits": {rol: {"waits": int, "seconds": float, "cortes": int}}`
(`cortes`: D18) para cada rol de
`ROLES`, siempre (ceros sin esperas), `seconds` redondeado a 3 decimales. Vive
dentro de `failures`; las claves de primer nivel de `run.json` no cambian
(`create_run` pasa `failures` tal cual). `tests/test_sc006_no_failure_regression.py`
asevera campos sueltos, no el dict completo: sigue verde y gana la asercion de
ceros.

D8. Codigo de salida (FR-010, SC-008):
- `EXIT_RATE_LIMIT = 75` en `failures.py`, reexportado en
  `shared/llm/__init__.py`.
- `FailureTracker.is_rate_limit_abort() -> bool`, bajo el lock, sobre el aborto
  fijado (`clave` K y rol R): sin aborto -> `False`; `motivo ==
  "insufficient_quota"` (C16, aborto inmediato fijado por `record` cuando la
  falla trae ese motivo) -> `True`; K = `infraestructura` ->
  `_rate_limit_failures[R] / counts["infraestructura"][R] > 0.5`; K = `total` ->
  `_rate_limit_failures[R] / sum(counts[*][R]) > 0.5`; denominador 0 u otra K ->
  `False`. Lee el estado del contador, no la excepcion: vale aunque GEPA se haya
  tragado el `RunAborted` y lo relance `check_abort`.
- `exit_code_for(exc) -> int` en `shared/llm/errors.py` (importa `failures`; no
  hay ciclo), exportada: `RunAborted` -> 75 si `is_rate_limit_abort()`, si no 1;
  `LLMConnectionError` con `rate_limited` (D9) -> 75, si no 1; otra -> 1. Unica
  regla para ambos entry points.

D9. Sonda (FR-011, SC-009): `probe_completion(kwargs, role)` pasa a un bucle:
- Excepcion `infraestructura` con `is_rate_limit` -> `decide(...)` con la
  configuracion del tracker: no transitorio -> `LLMCallFailure` inmediata;
  transitorio con intentos -> espera D4 (mismo aviso, cuenta en
  `rate_limit_waits`) y reintenta; agotado -> `LLMCallFailure` con
  `es_limite_tasa=True`. Cualquier otra clase -> `LLMCallFailure` inmediata, 0
  reintentos (credencial, 404, red, 5xx: igual que hoy).
- Sigue sin `record_usage`, sin `record` y sin `abort` (no hay corrida).
- `LLMConnectionError` gana `rate_limited: bool = False`. `validate_connection`
  lo fija con `failure.es_limite_tasa` y, en ese caso, el mensaje dice "limite de
  tasa del proveedor (429)" con la causa (persistente tras N esperas, o no
  transitorio con la espera pedida o `insufficient_quota`) en lugar del texto
  generico de `infraestructura`.
- El entry point sale con `exit_code_for(e)` (D8): 75 con `rate_limited`.

D10. Orden en `gepa_standalone/universal_optimizer.py::run` (FR-011): mover
`self.configure_failure_tracker()` a justo despues de `build_llm_configs()` y
antes de `validate_llm_connections()`, y quitar la llamada de ~L258 (un segundo
`reset()` borraria las esperas de la sonda y el cooldown). Entre ambos puntos no
hay llamadas al LLM (`load_data`, `initialize_adapter` y `set_baseline` no
llaman; `set_baseline` solo crea el probe). `get_tracker().reset()` (uso) queda
donde esta. En `dspy_gepa_poc` el orden ya es el correcto (`setup_models`).
Consecuencia: las esperas de la sonda cuentan en `rate_limit_waits` en ambos
subproyectos (C5).

D11. Configuracion (FR-004, SC-011):
- `FailureTracker`: `DEFAULT_RATE_LIMIT_RETRIES = 6`,
  `DEFAULT_RATE_LIMIT_MAX_WAIT = 120.0`; propiedades `rate_limit_retries` y
  `rate_limit_max_wait`; `configure(..., rate_limit_retries=None,
  rate_limit_max_wait=None)`: `rate_limit_retries` entero >= 0 no booleano
  (regla de `infra_retries`); `rate_limit_max_wait` `int`/`float` >= 0, no
  booleano, finito. `ValueError` si no.
- `FAILURES_KEYS` agrega `rate_limit_retries` y `rate_limit_max_wait`;
  `_validate_failures` los pasa a `FailureTracker().configure(...)` (falla antes
  de gastar tokens). `configure_failure_tracker()` de ambos entry points los
  lee de la seccion `failures` del YAML.

D12. Runners (FR-012, SC-010):
- Helper nuevo `shared/utils/batch_control.sh` (lo hacen `source` ambos
  runners; SSOT de la logica comun): `EXIT_RATE_LIMIT=75`,
  `batch_cooldown_require` (valida `BATCH_COOLDOWN` con `^[0-9]+$`, default 0;
  invalido -> `[ERROR]` claro y `exit 1`; se llama junto a `python_env_require`,
  antes de los prompts y de la primera prueba) y `batch_cooldown_pause
  <current_test>` (pausa `sleep "$BATCH_COOLDOWN"` con una linea `>>> Pausa
  BATCH_COOLDOWN=N s` solo si `current_test > 1` y N > 0; se llama al inicio de
  cada prueba, asi no hay pausa antes de la primera, tras la ultima ni tras una
  detencion).
- Captura del codigo: `rc=0; ejecutar_prueba ... || rc=$?`. Con `rc == 75`:
  `aborted=1`, `rate_limited=1`, `>>> BATCH DETENIDO: limite del proveedor
  (codigo 75)` y `break 2`, tambien con `CONTINUE_ON_FAIL=1`. Resumen: `Causa:
  limite del proveedor (codigo 75)` y `N sin ejecutar`. El runner sale con 75 en
  ese caso (propaga el codigo; C6), con 1 ante otras fallas y 0 sin fallas.
- `sleep` se invoca como comando externo (bash no tiene `sleep` builtin): el
  test lo sustituye en `PATH`.
- `tests/test_batch_runners.py` fija que `EXIT_RATE_LIMIT` del helper es igual a
  la constante de Python (una sola cifra en dos lenguajes, con test).

D13. Prueba de los runners sin LLM (SC-010), en `tests/test_batch_runners.py`
(harness en el mismo archivo), tecnica verificada en este plan:
- Repo temporal en `tmp_path` con copia del runner, de
  `shared/utils/{keep_awake,python_env,batch_control}.sh` y tres YAML vacios; un
  `.venv/bin/python` falso (script bash: devuelve el k-esimo codigo de
  `FAKE_EXIT_CODES` y registra la llamada) y un `sleep` falso al frente del
  `PATH` (registra el argumento). Sin `.venv/Scripts/python.exe`, el helper
  elige `.venv/bin/python` en Windows y en Linux (CI en ubuntu).
- `subprocess.run([bash, runner], input=b"all\n1\n")` (bytes: CRLF), env
  `SKIP_ENV_CHECK=1`, `KEEP_AWAKE=0`, sin `TERM`. `bash` via `shutil.which`,
  excluyendo el lanzador de WSL (`System32`); sin bash -> `skip`.
- Casos (maximo 6 invocaciones: 10 a 17 s cada una en Windows): K=3 con
  `BATCH_COOLDOWN=7` -> 2 pausas de 7 s; 75 en la segunda -> 0 pausas despues,
  1 sin ejecutar, salida 75, aun con `CONTINUE_ON_FAIL=1`; falla 1 con
  `CONTINUE_ON_FAIL=1` sigue (sin regresion); `BATCH_COOLDOWN=abc` -> error
  antes de la primera prueba (0 llamadas). Un runner parametrizado por
  `run_dspy_total.sh` y `run_demos_gepa.sh` donde aplique.
- Limite: el camino `winpty` (stdout en terminal) no se prueba (sin tty); la
  conservacion de 75 bajo winpty queda para la verificacion manual (riesgo).

D14. `seed_protocol.run_seeds` (FR-012, SC-010):
- Devuelve `SeedRunResult(failures: int, rate_limited: bool, not_run: int)`
  (dataclass; hoy ningun test llama a `run_seeds`). Parametros inyectables
  `runner=subprocess.run`, `popen=subprocess.Popen` y `sleep=time.sleep` para
  tests sin procesos ni espera.
- `--jobs 1`: tras cada seed, `returncode == 75` -> `[STOP] limite del
  proveedor (codigo 75): N seeds sin ejecutar` y corta. `BATCH_COOLDOWN` (misma
  validacion que D12, en `main` antes de la primera seed; invalido ->
  `parser.error`) pausa entre seeds (no antes de la primera, no tras la ultima ni
  tras un corte).
- `--jobs > 1`: al drenar un lote, si algun proceso salio con 75 no se lanza
  ninguno mas; los que ya corren se esperan (no se matan). `BATCH_COOLDOWN` no
  aplica (SHOULD solo con `--jobs 1`); si esta definido se avisa una vez.
- `main`: con `rate_limited`, informa el caso con lo que haya, marca los
  `--config` restantes `[SKIP] limite del proveedor` y devuelve 75 (C2).

D15. Tests sin dormir: `tests/conftest.py` gana `FakeClock` (monotonic y pared
simulados, `sleep(s)` avanza el reloj y registra `s` con el hilo, `uniform`
determinista configurable) y un fixture autouse que lo instala con `use_clock`
en todo test (1b). Ningun test de la suite duerme por limite de tasa aunque no
lo sepa; el fixture `fake_clock` expone las esperas a quien las mide.

D16. Payloads: `tests/litellm_failure_payloads.py` gana una tabla
`RATE_LIMIT_CASES` con los casos de la "Verificacion empirica" (429 con
cabeceras por proveedor, `insufficient_quota` OpenAI y Azure, "Request too large"
429 de OpenAI, `retry-after` en fecha HTTP, Anthropic sin cabecera), con
`headers`, `expected_exception`, `expected_body_code` y un campo nuevo
`expected_retry_after` (segundos y cabecera de origen). `RETRY_CASES` no cambia:
sus `expected_http_calls` miden a LiteLLM, no al punto de llamada.

D17. Mensaje del aborto: `shared/display/formatting.py::format_abort_error`
gana el parametro `rate_limited: bool = False` y, con `True`, agrega "Causa:
limite de tasa del proveedor; el batch se detiene (codigo 75)". Quien decide es
el `abort_message` de cada orquestador, que llama a
`get_failure_tracker().is_rate_limit_abort()` y pasa el flag: `shared/display`
MUST NOT leer el estado del contador (a nivel de modulo importa solo
`shared.scoring`; `shared.llm.config` entra por un import tardio en
`format_abort_error`, que no lee el contador). Sin
cambiar el resto del texto (lo parsea SC-005 de SPEC-104 solo en la linea ERROR
del contador, que no cambia).

D18. Corte por limite persistente (FR-013, SC-012; C9):
- Estado en `FailureTracker` bajo su lock, en `_init_state` (lo limpia
  `reset()`): `_rate_limit_cut: set[rol]` y `_cortes: dict[rol, int]`.
  `activate_rate_limit_cut(rol) -> bool` (True solo si no estaba activo; suma a
  `cortes` solo en ese caso), `clear_rate_limit_cut(rol) -> bool` (True si
  estaba activo) y `rate_limit_cut(rol) -> bool`. No toca `counts`, umbrales ni
  `abort`.
- En `call_with_infra_retry` (1c):
  - `fn()` que vuelve sin excepcion -> `clear_rate_limit_cut(rol)` antes de
    devolver; si devolvio True, linea `INFO` `Limite de tasa: rol=<rol>
    modelo=<modelo> corte levantado`. Cuenta cualquier respuesta, aunque despues
    `raise_for_response` la clasifique (`sin_texto`, etc.): la cuota respondio.
  - 429 transitorio (tras `decide`) con `rate_limit_cut(rol)` -> `LLMCallFailure`
    inmediata, `infraestructura`, `es_limite_tasa=True`, mensaje "rol <rol> en
    corte por limite de tasa persistente (sin espera)". Sin espera, sin
    cooldown, sin consumir `attempt_rl`. Se consulta en cada 429, no solo al
    empezar la llamada: un hilo que ya esperaba falla sin esperar en su 429
    siguiente.
  - Presupuesto agotado (`attempt_rl == rate_limit_retries`) ->
    `activate_rate_limit_cut(rol)`; si devolvio True, linea `INFO`
    `Limite de tasa: rol=<rol> modelo=<modelo> corte activado tras <m>
    intentos`; despues lanza como en D3.
  - Las lineas de corte no contienen ` espera `: el parser de SC-006 cuenta
    `waits` solo con las lineas de espera y `cortes` con las de activacion.
- `probe_completion` (D9) no llama a ninguno de los tres metodos.
- 429 no transitorios (FR-003) y demas `infraestructura`: sin cambio.

`dspy_gepa_poc/scripts/baseline_only.py` (decision explicita, revisada por el
usuario el 2026-11-29, F1 opcion a): recibe el handler de D6 y SHOULD salir como
los dos entry points de FR-010, con `exit_code_for(e)` ante `RunAborted` y ante
`LLMConnectionError` (75 si es limite de tasa, 1 si no). FR-010 nombra solo los
dos entry points y ningun runner invoca `baseline_only.py`.

## Tests existentes que la spec obliga a ajustar (con su FR)

Lista de partida; la subfase indicada los ajusta bajo la excepcion de "Reglas" y
los nombra en su nota.

- `tests/test_litellm_failure_mapping.py::test_retry_counts_checked_lm` (1c): 429
  -> `1 + DEFAULT_RATE_LIMIT_RETRIES`; `openai_retry_413_too_large` -> 1 llamada
  (FR-003 (iii), FR-004).
- `tests/test_reflection_guard.py` (~L125) y `tests/test_single_call_point.py`
  (~L68): intentos esperados por clase, 429 aparte (FR-004) (1c).
- `tests/test_sc005_logs_vs_run_json.py`: `_rate_limit()` sin cabecera pasa por
  el presupuesto del 429 (FR-004); se extiende con SC-006 (FR-005, FR-009) (2b).
- `tests/test_lib_contracts.py`: superficie `litellm.response_headers` en
  `SURFACES` y su `Mutation` (cabeceras movidas fuera de
  `litellm_response_headers` -> contrato rojo) (FR-002) (1b).
- `tests/test_role_probe.py::test_infraestructura_is_not_retried` y
  `::test_rate_limit_or_timeout_is_infraestructura` (~L106, `calls == 1` sobre
  `azure_retry_429_rate_limit`): el 429 sale de `INFRA_CASES` y pasa al test
  nuevo de la sonda con espera; quedan 5xx/timeout con 1 llamada (FR-011) (2a).
- `tests/test_sc006_no_failure_regression.py`: asercion de
  `rate_limit_waits` en cero (FR-009) (2b).
- Probables, a confirmar al correr la suite en 1c: `tests/test_failure_call.py`,
  `tests/test_attribution.py`, `tests/test_gepa_adapters_failures.py`
  (`configure(infra_retries=0)` con `RateLimitError`),
  `tests/test_universal_optimizer_failures.py`,
  `tests/test_dspy_call_failures.py`, `tests/test_dspy_orchestrator_failures.py`,
  `tests/test_shared_llm.py::test_error_429` (mensaje de la sonda, 2a),
  `tests/test_shared_validation.py` (lista de claves validas de `failures`, 1b).
  Regla: un 429 que hoy espera `1 + infra_retries` pasa a `1 +
  rate_limit_retries` o se fija `rate_limit_retries` en el test; nunca se cambia
  una asercion de otra clase.

## Riesgos del plan

- 1c cambia el bucle del punto de llamada de todas las corridas. Mitigacion:
  SC-005 (0 diferencias en los payloads que no son 429) se escribe en 1a y queda
  verde con el codigo de hoy (no `xfail`), antes de tocar el bucle.
- Hilos (1d): un reloj simulado compartido suma las esperas de varios hilos.
  SC-007 solo exige la cota inferior ("ninguna llamada antes de T"), que el reloj
  aditivo respeta; el test registra el instante simulado de cada llamada.
- Un handler mal ubicado silencia los WARNING del contador (H3). Mitigacion: D6
  y un test que, con el handler instalado, verifica que una falla sigue saliendo
  a WARNING por `lastResort`/`caplog` sin formato `[INFO]`.
- Runners: la tecnica no cubre `winpty` (D13) y cada invocacion es lenta en
  Windows. Mitigacion: maximo 6 invocaciones; verificacion manual en la fase 6.
- H1: en Azure, `insufficient_quota` se trata como 429 transitorio sin
  cabecera. Sin D18 costaba un presupuesto por caso (unos 195 s) hasta llegar a
  `min_attempts` (20 en `task`): de 55 a 65 min en secuencial. Con D18 (FR-013)
  cuesta un solo presupuesto por rol; los casos siguientes fallan sin esperar y
  el aborto sale con 75 y frena el batch.
- D18 levanta el corte con cualquier respuesta del rol: con una cuota que
  oscila, cada reapertura rearma un presupuesto completo. Es lo pedido ("esperar
  cuando la cuota reabre"); el costo por corrida queda acotado por los umbrales
  de SPEC-104.

## Detalle por subfase

Toda sesion de subfase lee antes la spec y, de este plan, lo indicado en
"Consumo de tokens". "Archivos" es la lista cerrada del control de salida.

### 0 Enmiendas de la spec `draft` — Opus 5.5, sesion interactiva

- Aplica a SPEC-115 lo ya aprobado, sin cambiar el diseno: H1 (FR-003 (ii) y
  Contexto: `insufficient_quota` estructurado solo en OpenAI; en Azure,
  transitorio sin cabecera), H2 (rama OpenAI del mapeo), H3 (FR-005: logger
  `shared.llm.rate_limit`), H4 (FR-011: 75 si y solo si `es_limite_tasa`), H5
  (FR-004: `rate_limit_max_wait` acota solo `Retry-After`), H6 ("por llamada"
  en la matriz y SC-003), C2 y C6 (FR-012), C4 y C5 (FR-005, FR-009).
- Conformidad: R2 (agregar SPEC-105 FR-002 y FR-011 a "Docs y specs con
  enmienda" y a `Depende de`), R3 (cabecera sin historia; entrada en
  `historial/sdd.md`), R4 (Coverage mapping enlaza a este plan).
- Revision funcional: D19 (FR-013: la espera en curso se interrumpe al
  activarse el corte; el corte limpia el cooldown), C14 (tope acumulado por
  llamada: FR-002, FR-003 (i), FR-004, matriz, SC-003, SC-012 y el escenario de
  5, 10, 20, 40, 60 y 60 s), C15 (orden de FR-003), C16 (FR-003 (ii) y FR-010;
  enmienda de SPEC-104 FR-006 que aplica 4b).
- N5: cada sentencia obligatoria de FR-001 a FR-013 con `MUST`/`MUST NOT` al
  inicio (FR-001 "La clase sigue siendo", FR-002 "Sin cabecera", FR-003 (i) a
  (iii), FR-009 campos, FR-010 reglas, FR-013 bullets). N6: Coverage de SC-010
  (`tests/test_batch_runners.py`, `tests/test_seed_protocol.py`) y SC-011
  (`tests/test_shared_validation.py`).
- Sube la iteracion a 4 (rev. 2026-11-29) y la fila de
  `specs/SPECS_REGISTRY.md`. La spec sigue `draft`.
- Sin `[NEEDS CLARIFICATION]` nuevo: si aparece uno, se resuelve con el usuario
  en la misma sesion antes del commit.
- Archivos: `specs/SPEC-115-limite-de-tasa-proveedor.md`,
  `specs/SPECS_REGISTRY.md`, `historial/sdd.md`, este plan.
- Commit `docs(spec-115): 0 enmiendas aprobadas y conformidad (iteracion 4)`;
  `ci_local.sh` verde (tambien en commits de docs).

### 1a Tests RED del nucleo — Sonnet 5.5

- `tests/test_rate_limit_wait.py` (nuevo). Imports de simbolos nuevos dentro de
  cada test. Marcas `xfail(strict=True)` por subfase que los cierra:
  - "SPEC-115 1b": `retry_after_seconds` (prioridad ms antes que s, fecha HTTP,
    invalidos ignorados, `x-ratelimit-reset-*` ignorado); `response_headers`
    (orden defensivo); `decide` (los tres no transitorios con `es_limite_tasa`
    de FR-003, igual al tope = transitorio); `backoff_seconds` en [0.8, 1.2] x
    `min(5 * 2**n, 60)`; `header_wait` >= cabecera y <= cabecera + 0.25. SC-002
    con `RATE_LIMIT_CASES` e `intercept_httpx` (cabecera leida por proveedor).
  - "SPEC-115 1c": SC-001 (`Retry-After: 2` y respuesta sana: espera >= 2 s y <
    tope, 0 fallas); SC-003 (sin cabecera persistente: `1 + rate_limit_retries`
    llamadas, esperas en rango, una falla `infraestructura` por caso); SC-004
    (tres no transitorios: 1 llamada, 0 esperas, mensaje con la espera pedida en
    (i)); FR-006 (aborto fijado por otro hilo durante la espera -> `RunAborted`
    en el tramo siguiente, tramo parcial contado); FR-008 (mismo `model` en
    todas las llamadas); una linea `INFO` por espera en `caplog` con rol,
    modelo, intento n/m y segundos. SC-012 y FR-013: con `num_threads=1` y 429
    sin cabecera permanente en `task`, espera total <= 234 s simulados, las
    llamadas tras el corte hacen 1 llamada HTTP y 0 esperas, una linea de
    activacion, `cortes == 1` y aborto con `is_rate_limit_abort()`; una
    respuesta sana tras el corte lo levanta (linea `INFO`) y el 429 siguiente
    vuelve a `1 + rate_limit_retries` llamadas; un 5xx con el rol en corte sigue
    con `infra_retries`; un hilo que esperaba al activarse el corte falla sin
    esperar en su 429 siguiente.
  - "SPEC-115 1d": SC-007 (dos hilos, `Retry-After: 10` en uno: ninguna llamada
    del rol antes de 10 s simulados; otro rol no espera; `reset()` limpia).
  - Revision funcional, con la marca de la subfase que los cierra: C14 (suma de
    esperas por llamada <= `rate_limit_max_wait`; `rate_limit_max_wait: 0` -> 0
    esperas; `Retry-After` mayor que el resto -> falla sin esperar), C15
    ("Request too large" con `Retry-After: 3600` -> `es_limite_tasa=False`),
    D21 (cabecera en la segunda fuente; `body["error"]`), D23
    (`rate_limit_retries: 0` -> `cortes == 0`) en "1b"/"1c"; D19 (corte limpia
    cooldown, espera interrumpida en <= 5 s por el corte de otro hilo, jitter por
    hilo al despertar) y D20 (`time.sleep` no-op: una sola linea de cooldown)
    en "1d"; C16 (aborto inmediato con 75) en "1c".
  - Sin marca (verde hoy): SC-005, 1 + `infra_retries` llamadas con 1, 2 y 4 s
    para todos los payloads de `RETRY_CASES` que no son 429.
- `tests/test_failures.py` (existente, se agrega): `es_limite_tasa` default;
  `configure` de las claves nuevas (SC-011); `snapshot()["rate_limit_waits"]`
  con los tres roles en cero; `start_rate_limit_wait`/`add_rate_limit_seconds`;
  `is_rate_limit_abort` con los cuatro casos de SC-008; `EXIT_RATE_LIMIT == 75`;
  estado del corte (D18: activar dos veces suma un solo `corte`, `clear`
  devuelve si estaba activo, `cortes` en `snapshot`); `reset` limpia conteo,
  esperas, cooldown y corte. Marca "SPEC-115 1b".
- Validador: test en el archivo de tests del validador de `failures` (ubicarlo
  con Grep `FAILURES_KEYS`) para SC-011 (negativo, no numerico, booleano, `nan`
  en `rate_limit_max_wait`). Marca "SPEC-115 1b".
- `tests/litellm_failure_payloads.py`: `RATE_LIMIT_CASES` (D16).
- `FakeClock` provisorio dentro de `tests/test_rate_limit_wait.py` (pasa a
  `tests/conftest.py` en 1b).
- Contrato de H1/C1 (N4): en `tests/test_lib_contracts.py` (o junto a
  `RATE_LIMIT_CASES`), Azure `insufficient_quota` llega con `body is None`; si
  un upgrade de LiteLLM lo preserva, el test se pone rojo y se revisa FR-003
  (ii). Sin marca: verde hoy.
- Archivos: `tests/test_rate_limit_wait.py`, `tests/test_failures.py`, el test
  del validador, `tests/litellm_failure_payloads.py`, `tests/test_lib_contracts.py`.

Nota 1a (hecho, `a821458`): 155 tests RED `xfail(strict)` ("1b": funciones puras,
contador, validador, SC-002; "1c": punto de llamada, FR-005, FR-006, FR-013,
SC-001/003/004/012, C14, C16; "1d": cooldown, D19, D20) y verdes sin marca
(SC-005, payloads, contrato Azure, dobles). Sin tests existentes ajustados.
Desvios y avisos para 1b/1c:
- Todo RED falla hoy por simbolo inexistente (`shared.llm.rate_limit`, campos de
  `LLMFailure`, metodos del contador): el motivo del xfail de "1c"/"1d" es el
  modulo ausente, no la conducta; se confirma al llegar su GREEN.
- Los hilos se simulan sin hilos reales: `FakeClock.on_sleep` ejecuta el codigo
  del "otro hilo" dentro de la espera (determinista). Solo la activacion del corte
  usa hilos reales (`tests/test_failures.py`).
- D1 y D21 se contradicen en la API de cabeceras (`retry_after_seconds(headers,
  now_wall)` vs recorrer las tres fuentes). Los tests fijan solo `retry_after_seconds(
  httpx.Headers, now_wall)`, `response_headers(root)` (devuelve las de
  `litellm_response_headers` si las hay, nunca lanza) y `decide(root, max_wait,
  now_wall)` (segunda fuente D21). Si 1b cambia `retry_after_seconds`, ajustar solo
  `TestRetryAfterSeconds._parse`.
- C14 con jitter positivo: "`Retry-After: 60` repetido = 2 esperas" solo vale si
  se compara la cabecera sin jitter con el resto; el test usa jitter 0
  (`uniform` devuelve el piso). Con jitter > 0 el resultado es 1 o 2 esperas
  segun la regla que adopte 1c; si hace falta fijarla, es una decision de spec.
- Nombres tomados del plan: `aborto_inmediato`, `start_rate_limit_wait`,
  `add_rate_limit_seconds`, `activate_rate_limit_cut`, `clear_rate_limit_cut`,
  `rate_limit_cut`, `extend_cooldown`, `SystemClock`, `use_clock`.

### 1b Modulo, contador y validador (GREEN "1b") — Sonnet 5.5

- Con C13: el estado de D5, D7 y D18 vive en `RateLimitState` (`rate_limit.py`,
  recibe roles y lock por constructor, sin importar `failures.py`: N3).
- Implementa D1, D2 (campo y conteo en `record`), D5 (solo estado), D7, D8
  (constante, metodo; `exit_code_for` va en 2b), D11 y D15 (mover `FakeClock` a
  `tests/conftest.py` con el fixture autouse). Exporta `EXIT_RATE_LIMIT` en
  `shared/llm/__init__.py` (`enable_rate_limit_console` se implementa y exporta
  en 1c).
- `tests/test_lib_contracts.py`: superficie y mutacion de
  `litellm_response_headers` (FR-002).
- Quita las marcas "SPEC-115 1b".
- Archivos: `shared/llm/rate_limit.py` (nuevo), `shared/llm/failures.py`,
  `shared/llm/__init__.py`, `shared/validation/base_validator.py`,
  `tests/conftest.py`, `tests/test_rate_limit_wait.py`, `tests/test_failures.py`,
  el test del validador, `tests/test_lib_contracts.py`,
  `tests/test_shared_validation.py` (si fija la lista de claves validas).

Nota 1b (hecho, `cfd8840`): `rate_limit.py` con `RateLimitState` (C13), campos de
`LLMFailure`, metodos del `FailureTracker`, claves `rate_limit_*` del validador,
`FakeClock` y fixture autouse `fake_clock` en `tests/conftest.py`, superficie y
mutacion `litellm.response_headers` en `tests/test_lib_contracts.py`. Sin tests
existentes ajustados. Desvios para 1c/1d:
- 2 tests marcados "1c" pasaban con 1b sola (XPASS estricto) y perdieron la marca:
  `TestSc001HeaderWaitThenSuccess::test_same_request_on_every_attempt_fr008` y
  `TestSc004NonTransient::test_insufficient_quota_record_aborts_the_run_with_exit_75_semantics`.
  Las marcas de clase de ambas pasaron a metodo para el resto.
- `response_headers(root)` devuelve la union de las tres fuentes (la primera que
  trae cada clave gana); `decide` recorre las fuentes con `retry_after_seconds` (D21).
- `is_rate_limit_abort` reconoce el aborto inmediato por la constante
  `MOTIVO_ABORTO_INMEDIATO` de `failures.py` (C16); `record` lo fija sin umbral.
- `enable_rate_limit_console` queda para 1c (segun el Detalle).

### 1c Punto de llamada (GREEN "1c") — Opus 5.5

- Implementa D3, D4, D6 (emision y `enable_rate_limit_console`, sin llamarla
  desde entry points), D18 (bucle), C14 (con su precision sobre el jitter), C16,
  D21 (orden) y D23 (corte). Quita las marcas "SPEC-115 1c". Corre la suite completa
  y ajusta los conteos de 429 de los tests de la lista "Tests existentes"
  (FR-004, FR-003 (iii)), listandolos.
- Test extra (riesgo H3): con `enable_rate_limit_console()` instalado, una falla
  del contador sigue a WARNING sin prefijo `[INFO]`.
- Archivos: `shared/llm/call.py`, `shared/llm/rate_limit.py`,
  `shared/llm/__init__.py`, `tests/test_rate_limit_wait.py` y los tests
  existentes que caen en la excepcion de "Reglas".
- Puntos de entrada: `call_with_infra_retry` (~L58), `checked_response` (~L176).
- Parada obligatoria al terminar: el usuario revisa el bucle del punto de
  llamada.

Nota 1c (hecho, `73f3830`): `call_with_infra_retry` con `model`,
`rate_limit_retries` y `rate_limit_max_wait`; el 429 va a `_handle_rate_limit`
(decision, corte, presupuesto por intentos y por tope C14 con la precision del
jitter, cooldown fijado, espera) y `_rate_limit_wait` (linea `INFO`, tramos de 5 s
con `check_abort`, tramo parcial contado en `finally`). `checked_response` pasa
`model=kwargs.get("model")`. `enable_rate_limit_console` en `rate_limit.py`,
exportada (sin llamarla desde entry points). Sin bloqueos.
- Tests nuevos: `TestRateLimitConsole` (H3: linea con `[INFO]` en stdout,
  idempotente, solo su logger; el WARNING del contador sigue a WARNING sin
  `[INFO]`).
- Ajustes en `tests/test_rate_limit_wait.py`: `_per_wait` mide el tiempo entre
  llamadas (`Script` con reloj) en lugar de deducirlo de tramos de 5 s (con
  esperas de 5, 10, 20 y 40 s exactas todos los tramos son de 5 s y las esperas no
  se distinguian); `TestSc005OtherInfrastructureUnchanged` excluye
  `openai_retry_413_too_large` (es un 429 de tamano, FR-003 (iii), cubierto por
  `TestSc004NonTransient`).
- XPASS con 1c sola (perdieron la marca "1d", las de clase pasaron a metodo):
  `TestCutInterruptsWaitingThreads::test_activating_the_cut_clears_the_cooldown`,
  `::test_cooldown_is_not_extended_while_the_role_is_cut`,
  `TestSc007Cooldown::test_reset_clears_the_cooldown` y
  `::test_cooldown_wait_does_not_consume_the_rate_limit_budget`: sin espera previa
  pasan trivialmente; 1d les da contenido. Quedan 4 xfail "1d".
- Tests existentes ajustados (excepcion de "Reglas", FR-003 (iii) y FR-004): helper
  `expected_attempts` y constante `DEFAULT_RATE_LIMIT_CALLS = 6` en
  `tests/test_litellm_failure_mapping.py` (con el tope de 120 s por defecto el 429
  sin cabecera hace 6 llamadas, 5, 10, 20, 40 y 45 s, no `1 +
  DEFAULT_RATE_LIMIT_RETRIES` como decia la lista de partida, previa a C14; el 429
  de tamano hace 1), usado en `test_retry_counts_checked_lm`,
  `tests/test_failure_call.py::test_persistent_error_call_count_and_class`,
  `tests/test_reflection_guard.py::_expected_calls`,
  `tests/test_single_call_point.py::_expected_calls`,
  `tests/test_dspy_call_failures.py::test_case_is_ne_with_its_class` y
  `tests/test_universal_optimizer_failures.py`
  (`test_eval_repeats_counts_case_evaluated_if_any_repeat_was`,
  `test_eval_repeated_stops_between_repeats_on_threshold_abort`).
- Para 1d: D19 (interrumpir la espera si otro hilo activa el corte) no esta en 1c:
  `_rate_limit_wait` consulta solo `check_abort`; el corte se consulta en cada 429.
  El cooldown ya se fija (`extend_cooldown` antes de dormir) pero no hay espera
  previa a la llamada.

### 1c-fix Correcciones de la revision de 1c — Opus 5.5

- Aplica la columna "Resolucion" de "Revision de 1c" que dice 1c-fix: A1, A2
  (solo el punto de llamada; nunca en `probe_completion`, FR-011), M1 (tests),
  M2 (codigo y test), B1 y B2 (a). Spec en iteracion 5 (FR-002, FR-013).
- Tests primero: cada correccion con su test que falla antes del cambio (A1
  stream cerrado; A2 `tracker.aborted` verdadero al salir la `LLMCallFailure`
  sin pasar por `record`, y un solo ERROR tras `record`; M1 con `_high`; M2 una
  espera de 4 s con corte -> 1 llamada; B1 aborto fijado durante `fn()` -> 0
  esperas contadas y 0 lineas `INFO`). Sin marcas `xfail` nuevas.
- Archivos: `shared/llm/call.py`, `shared/llm/rate_limit.py`,
  `tests/test_rate_limit_wait.py`, `tests/conftest.py`.
- Commit `fix(spec-115): 1c-fix correcciones de la revision de 1c`.

Nota 1c-fix (hecho, `f3d543d`): A1 `_CurrentStdoutHandler.emit` asigna
`self.stream = sys.stdout` (sin `setStream`). A2 `_handle_rate_limit` llama
`tracker.abort(marked, MOTIVO_ABORTO_INMEDIATO)` ante `insufficient_quota` (aborto
pendiente; `record` lo liquida con un solo ERROR); `probe_completion` no se toco.
M2 `_rate_limit_wait` devuelve `False` si el rol entro en corte al terminar un
tramo y `_handle_rate_limit` lanza la falla "en corte ... espera interrumpida, sin
reintento". B1 `check_abort` al inicio de `_rate_limit_wait`. B2 (a) `FakeClock`
toma `on_sleep` bajo su lock. Sin bloqueos.
- Tests nuevos (`tests/test_rate_limit_wait.py`): A1
  `TestRateLimitConsole::test_a_closed_previous_stdout_does_not_break_the_next_line`;
  A2 `TestAbortDuringWait::test_insufficient_quota_sets_the_abort_at_the_call_point_and_one_error`;
  B1 `::test_abort_set_while_the_call_is_in_flight_counts_no_wait`; M1
  `TestCumulativeCapPerCall::test_header_waits_never_exceed_the_cap_in_total`
  reescrito (`_high`, `retry-after: 10`, tope 30 s: 3 esperas, lo pedido <= tope,
  lo dormido <= tope + 0.25 s por espera) y
  `::test_repeated_retry_after_60_with_high_jitter_still_waits_twice`. Los de M1
  pasan antes del cambio: 1c ya implementaba la precision C14 (a); fijan la letra
  de la iteracion 5. A1, A2, M2 y B1 fallaron antes del cambio por la razon
  esperada.
- M2: `test_thread_waiting_when_the_cut_is_activated_fails_without_waiting_again`
  pasa a `fn.calls == 1` (y nombra el corte);
  `TestCutInterruptsWaitingThreads::test_wait_is_interrupted_within_one_chunk_when_another_thread_cuts`
  quedo XPASS y perdio su marca "1d". Quedan 3 xfail "1d".
- Ningun test existente de otro archivo se ajusto.

### 1d Cooldown y atribucion (GREEN "1d") — Opus 5.5

- Implementa D5 (espera previa a cada llamada) con D19 y D20, y la parte de D2 de
  `BaselineOutcome`/`attribute_failure`, que propagan `es_limite_tasa` y
  `aborto_inmediato` (A2 de "Revision de 1c"). Quita las marcas "SPEC-115 1d".
- Tests nuevos: atribucion con baseline rate-limited conserva `es_limite_tasa`
  en la falla sustituida y un baseline con `insufficient_quota` deja
  `aborto_inmediato=True` (`tests/test_attribution.py`); cooldown con
  `ThreadPoolExecutor` y `FakeClock`. B2 (b): agregar `clock.total >= 11.0` a
  `test_cooldown_wait_does_not_consume_the_rate_limit_budget`.
- Archivos: `shared/llm/call.py`, `shared/llm/failures.py`,
  `shared/llm/attribution.py`, `tests/test_rate_limit_wait.py`,
  `tests/test_attribution.py`.

Nota 1d (hecho, `cc48a1f`): `call_with_infra_retry` llama `_cooldown_wait` antes
de cada `fn()` con `waited_until` local (`-inf`); `_handle_rate_limit` devuelve el
`until` que fijo y espero, asi el hilo no espera dos veces. `_cooldown_wait` itera
solo mientras `cooldown_until(rol) > waited_until` (re-espera si otro hilo lo
extendio; no re-sondea el reloj), se omite con el rol en corte, suma su jitter
`U(0, 0.25)` y emite `fuente=cooldown` con intento `attempt_rl + 1` sin consumir
presupuesto. Si el corte se activa durante la espera de cooldown la llamada se
hace igual (en corte falla en el acto, FR-013). `BaselineOutcome` gana
`es_limite_tasa` y `aborto_inmediato` (los llena `BaselineProbe.outcome` desde la
falla); `attribute_failure` los toma al sustituir la clase. `failures.py` no
necesito cambios. Sin bloqueos.
- Tests nuevos: `tests/test_attribution.py::TestAttributionKeepsRateLimit` (6:
  sustitucion con `es_limite_tasa` y `aborto_inmediato`, falla conservada sin
  ellos, baseline real `azure_429_tpm` y `openai_429_insufficient_quota` con
  aborto y `is_rate_limit_abort`); `tests/test_rate_limit_wait.py::TestSc007Cooldown`
  `test_threads_of_the_role_wait_for_the_cooldown_in_a_pool` (`ThreadPoolExecutor`,
  barrera en el jitter para que los 3 hilos lean el resto antes de dormir sobre el
  reloj compartido), `test_cooldown_is_skipped_with_the_role_in_cut`,
  `test_a_thread_waits_again_only_if_the_cooldown_was_extended`. B2 (b):
  `clock.total >= 11.0`. Quitadas las 3 marcas "1d" (quedan 0 xfail de SPEC-115).
- Ajuste en el mismo archivo (FR-007):
  `TestWaitInChunks::test_header_wait_has_a_positive_jitter_only` reinicia el
  contador entre sus dos vueltas: el cooldown de la primera quedaba en el futuro
  del reloj nuevo de la segunda. Ningun test de otro archivo se ajusto.

### 2a Sonda — Opus 5.5

- Tests primero en `tests/test_role_probe.py`: 429 con `Retry-After: 2` y luego
  200 -> conexion valida tras una espera >= 2 s y una linea `INFO`; 429
  persistente -> `LLMConnectionError` con `rate_limited` y `1 +
  rate_limit_retries` llamadas; `Retry-After: 3600` e `insufficient_quota` -> 1
  llamada, 0 esperas, `rate_limited`; 401/404/5xx/timeout -> 1 llamada (el test
  vigente de 429 sin reintento pasa a 5xx/timeout, FR-011); la sonda sigue sin
  uso y sin aborto.
- Implementa D9 con D22.
- Archivos: `shared/llm/call.py`, `shared/llm/config.py`,
  `shared/llm/errors.py`, `tests/test_role_probe.py`, `tests/test_shared_llm.py`
  (tests de mensaje de la sonda ante 429).
- Parada obligatoria al terminar: el usuario revisa la sonda.

Nota 2a (hecho, `9e11929`): `probe_completion` arma un `_RateLimitBudget` con la
configuracion del tracker y reintenta solo `infraestructura` con `is_rate_limit`
(`_probe_rate_limit`): `decide`; no transitorio -> `LLMCallFailure` inmediata con
`es_limite_tasa` de la decision (`insufficient_quota` no fija el aborto: no hay
corrida); `_planned_wait` igual que la corrida (tope acumulado C14); agotado ->
`LLMCallFailure` con la causa "limite de tasa persistente tras N esperas". Sin
cooldown y sin corte. `_rate_limit_wait` gana `in_run: bool = True`; con `False`
(sonda, D22) no consulta `check_abort` ni `rate_limit_cut`, y la espera cuenta en
`rate_limit_waits` (C5). La causa compartida se extrajo a `_persistent_cause`.
`LLMConnectionError` gana `rate_limited: bool = False`; `validate_connection`, con
`es_limite_tasa`, arma el mensaje "limite de tasa del proveedor (429), class
infraestructura: <falla>" con sugerencias de cuota, y `variable=None`. El 429 de
tamano sale con `rate_limited=False` y el mensaje generico de `infraestructura`.
Sin bloqueos.
- Tests nuevos: `tests/test_role_probe.py::TestProbeRateLimit` (10: 429
  `Retry-After: 2` y 200 -> valida tras >= 2 s, 1 linea `INFO` con rol y modelo,
  `waits` 1, sin uso ni fallas; persistente con `rate_limit_retries: 2` -> 3
  llamadas, `rate_limited`, sin credencial; sin cabecera -> espera <= tope, sin
  corte; `rate_limit_max_wait: 0` -> 1 llamada; `Retry-After: 3600` e
  `insufficient_quota` -> 1 llamada, 0 esperas, `rate_limited`, sin aborto;
  "request too large" -> `rate_limited=False`; aborto previo y rol en corte no
  frenan la sonda ni el corte se levanta; `probe_completion` marca
  `es_limite_tasa`); `tests/test_shared_llm.py` (mensaje ante 429 persistente,
  `insufficient_quota`, tamano, 5xx, default de `rate_limited`).
- Ajustes (FR-011, en archivos de la lista): `INFRA_CASES` y
  `test_infraestructura_is_not_retried` de `tests/test_role_probe.py` pasan del
  429 a 5xx/timeout (`test_rate_limit_or_timeout_is_infraestructura` renombrado
  a `test_server_error_or_timeout_is_infraestructura`); `test_error_429` de
  `tests/test_shared_llm.py` pasa de "retry later" al mensaje de limite de tasa.
  Ningun test de otro archivo se ajusto.

### 2b Entry points — Sonnet 5.5

- Implementa `exit_code_for` (D8), D10, la llamada a
  `enable_rate_limit_console()` (D6), las claves nuevas en
  `configure_failure_tracker()` (D11) y D17.
- Tests: SC-008 en ambos entry points (`main()` con `RunAborted` simulado por el
  contador: 2 de 3 -> `SystemExit(75)`, 1 de 3 -> 1; reflexion por `total` 3 de
  4 -> 75); SC-009 (`LLMConnectionError` con `rate_limited` -> 75, sin -> 1); en
  GEPA, `configure_failure_tracker` antes de la primera sonda (orden de
  llamadas) y una sola vez; SC-006 extendiendo
  `tests/test_sc005_logs_vs_run_json.py`: corrida con 429 con cabecera, la linea
  `INFO` sale en `capsys` (consola, no solo `caplog`) con el modelo, `waits` de
  `run.json` = numero de lineas, `counts` y claves de primer nivel sin cambio;
  `tests/test_sc006_no_failure_regression.py` con `rate_limit_waits` en cero.
- Archivos: `shared/llm/errors.py`, `shared/llm/__init__.py`,
  `shared/display/formatting.py` (D17), `dspy_gepa_poc/reflexio_declarativa.py`,
  `dspy_gepa_poc/scripts/baseline_only.py`,
  `gepa_standalone/universal_optimizer.py`, `tests/test_sc005_logs_vs_run_json.py`,
  `tests/test_sc006_no_failure_regression.py`, un test nuevo
  `tests/test_rate_limit_exit.py`, y los tests existentes de los entry points
  que fijen el orden viejo o el `sys.exit(1)` ante `RunAborted`.
- Puntos de entrada: `main` (DSPy ~L919, GEPA ~L737), `run` de GEPA (~L206),
  `configure_failure_tracker` (DSPy ~L151, GEPA ~L119).

Nota 2b (hecho, `3b93be5`): `exit_code_for` en `errors.py` (reexportada);
`abort_message` de ambos orquestadores pasa `rate_limited` a `format_abort_error`
(D17); ambos `main()` llaman `enable_rate_limit_console()` tras `configure_stdio()`
y salen con `exit_code_for(e)`; `baseline_only.py` (SHOULD de D6) la llama y
devuelve `exit_code_for(e)`; en GEPA `configure_failure_tracker` va tras
`build_llm_configs()` y se quito la llamada de despues del adapter (D10). Las claves
`rate_limit_*` ya las validaba el validador; ahora las leen ambos
`configure_failure_tracker`. Tests nuevos: `tests/test_rate_limit_exit.py` (31) y
dos de consola en `tests/test_sc005_logs_vs_run_json.py` (SC-006, el handler se
instala y retira en un fixture); `test_sc006_no_failure_regression.py` gana la
asercion de ceros. Tests existentes ajustados: ninguno. Diff por entry point <= 15
lineas netas (C12).

### 3a Runners — Sonnet 5.5

- Tests primero (`tests/test_batch_runners.py`, D13): fallan hoy por la razon
  correcta (no hay pausas, 75 no detiene con `CONTINUE_ON_FAIL=1`).
- Implementa D12 (con D23) en ambos runners via `shared/utils/batch_control.sh`.
- Archivos: `shared/utils/batch_control.sh` (nuevo),
  `dspy_gepa_poc/run_dspy_total.sh`, `gepa_standalone/run_demos_gepa.sh`,
  `tests/test_batch_runners.py` (nuevo), `00-INDEX.md` (fila de `shared/utils/`,
  N7).

Nota 3a (hecho, `2949fda`): `shared/utils/batch_control.sh` (`EXIT_RATE_LIMIT=75`,
`batch_cooldown_require`, `batch_cooldown_pause`; validacion por regex, '08' es
decimal) y ambos runners: `source` del helper, `batch_cooldown_require` tras
`python_env_require`, pausa al inicio de cada prueba, captura `rc=0; ... || rc=$?`,
75 -> `aborted`/`rate_limited`, `>>> BATCH DETENIDO: limite del proveedor (codigo
75)`, `break 2` aun con `CONTINUE_ON_FAIL=1`, linea `Causa:` con las pruebas sin
ejecutar y `exit 75` (1 ante otras fallas). `tests/test_batch_runners.py` (29
casos, ambos runners): K-1 pausas, sin pausa con 0 o sin definir, '08', valor
invalido (`abc`, `-1`, `1.5`) -> `[ERROR]` y 0 llamadas, 75 en la primera, segunda
y ultima, con y sin `CONTINUE_ON_FAIL`, falla comun sin regresion, y la
igualdad de `EXIT_RATE_LIMIT` con la constante de Python. Desvio de D13: ademas de
`sleep`, el harness sustituye `clear` en el `PATH` (el real sale con 1 sin `TERM` o
con `TERM=dumb` y los runners usan `set -e`; sin tocar los runners). El helper
queda sin bit de ejecucion, como `python_env.sh` (se hace `source`). Tests
existentes ajustados: ninguno. Sin bloqueos.

### 3b `run_seeds` — Sonnet 5.5

Nota 3b (hecho, `0ae679a`): `SeedRunResult(failures, rate_limited, not_run)`;
`run_seeds(..., *, cooldown, runner, popen, sleep)` corta ante 75 (con `--jobs > 1`
espera los procesos en curso y no lanza mas) e imprime `[STOP] limite del
proveedor`; `_read_cooldown` valida `BATCH_COOLDOWN` por regex (`parser.error`,
sin tocar `--report-only`); con `--jobs > 1` avisa una vez y lo ignora; `main`
pausa entre `--config`, salta los restantes con `[SKIP]` y devuelve 75. 16 tests
nuevos en `tests/test_seed_protocol.py` (procesos y `sleep` falsos). Tests
existentes ajustados: ninguno. Sin bloqueos.

- Tests primero en `tests/test_seed_protocol.py` (sin procesos: `runner`/`popen`
  falsos con codigos de salida; `sleep` falso): `--jobs 1` corta ante 75 con N
  sin ejecutar y el texto "limite del proveedor"; `BATCH_COOLDOWN=N` -> K - 1
  pausas y 0 tras el corte; invalido -> error antes de la primera seed;
  `--jobs 2` no lanza mas tras un 75; `main` devuelve 75 y salta los `--config`
  restantes (si C2 se aprueba).
- Implementa D14 con D23 (pausa entre `--config`).
- Archivos: `shared/utils/seed_protocol.py`, `tests/test_seed_protocol.py`.

### 4a Documentacion — Sonnet 5.5

- `docs/frameworks/GEPA_MANEJO_ERRORES.md` (presupuesto propio del 429, matriz de
  proporcionalidad enlazada a la spec, aviso `INFO` como excepcion al "todo
  intermedio a DEBUG", cooldown, codigo 75); `docs/configuracion/LLM_CONFIG.md` (la sonda espera
  ante 429, H1 si se aprueba); `docs/configuracion/YAML_CONFIG_REFERENCE.md`
  (`failures.rate_limit_retries`, `failures.rate_limit_max_wait`);
  `docs/analisis/METADATA_REPRODUCIBILIDAD.md` (`failures.rate_limit_waits`);
  `docs/DEVELOPMENT.md` (codigo 75, `BATCH_COOLDOWN`, corte de los runners);
  `docs/PROTOCOLO_N_SEEDS.md` (corte de `run_seeds`, `BATCH_COOLDOWN` con
  `--jobs 1` y entre `--config`; `seed_triage.py` y `run_nseeds_triage.sh`
  propagan el 75 sin cambio de codigo, F6). Enlazar a la spec, no copiar la
  matriz (SSOT).
- Archivos: esos seis y las filas del Coverage mapping de la spec.

### 4a-fix Correcciones de la revision de 2b a 4a — Opus 5.5

- Aplica la columna "Resolucion" de "Revision de 2b a 4a" que dice 4a-fix: F1,
  F2, F3 y F5 (a), (b) y (c).
- Tests primero: F1 (sonda `rate_limited` en `baseline_only` -> 75), F2 (cada
  `main()` instala el handler; el logger queda como estaba tras el test) y F5 (c)
  (corte activado durante la espera de cooldown de un hilo que ya espero -> sin
  llamada siguiente) fallan antes del cambio. Sin marcas `xfail` nuevas.
- Archivos: `shared/llm/call.py`, `dspy_gepa_poc/scripts/baseline_only.py`,
  `docs/frameworks/GEPA_MANEJO_ERRORES.md`, `docs/configuracion/LLM_CONFIG.md`,
  `tests/test_rate_limit_exit.py`, `tests/test_rate_limit_wait.py`,
  `tests/test_batch_runners.py`, `tests/test_sc005_logs_vs_run_json.py`.
- Commit `fix(spec-115): 4a-fix correcciones de la revision de 2b a 4a`.
- Nota (hecho, `0d2b8b1`): RED verificado en F1 (`run_baseline` dejaba escapar
  `LLMConnectionError`) y F5 (c) (el hilo hacia la llamada siguiente). Desvio:
  los tests de consola de F2 pasan tambien antes del cambio, porque los tres
  `main()` ya llamaban a `enable_rate_limit_console()`; lo que faltaba era la
  cobertura y el aislamiento (fixture autouse que deja el logger sin handlers al
  empezar y lo restaura al terminar), y `test_logger_starts_without_console`
  fija esa precondicion. F5 (c) en `call.py`: `_RateLimitBudget` guarda el ultimo
  429 esperado y `_cooldown_wait` falla con `es_limite_tasa=True` y un mensaje
  que nombra el corte cuando `_rate_limit_wait` devuelve `False` y
  `budget.attempt > 0`; con `attempt == 0` la llamada se hace (test agregado).
  Sin tests existentes ajustados por la excepcion; sin marcas `xfail` nuevas.

### 4b Enmiendas — Opus 5.5

- SPEC-104: FR-006 (con C16, `insufficient_quota` estructurado aborta la
  corrida sin esperar umbral), FR-007 (el aviso `INFO` de espera es la unica excepcion a "intentos
  intermedios a DEBUG"), FR-011 (el 429 tiene presupuesto y espera propios,
  enlace a SPEC-115 FR-002/FR-004), FR-015 (excepcion textual "request too
  large", justificada por el enrutado de LiteLLM). SPEC-106: FR-005 (la sonda
  espera ante 429). SPEC-105: FR-002 y FR-011 ("los unicos reintentos son los
  del punto de llamada: SPEC-104 FR-011 y, para el 429, SPEC-115 FR-004");
  dueno unico de esta enmienda (C10; la D7 del plan de SPEC-105 no la toca). Cada una trazada en `historial/sdd.md` (entrada fechada). Las
  enmiendas de SPEC-115 ya no van aca: las aplica la subfase 0.
- Archivos: `specs/SPEC-104-fallas-tecnicas-justas.md`,
  `specs/SPEC-105-punto-llamada-desacoplado.md`,
  `specs/SPEC-106-roles-intercambiables.md`, `specs/SPECS_REGISTRY.md` (fila de
  cada spec enmendada, si sube su iteracion), `historial/sdd.md`.
- Nota (hecho, `5a09ca7`): SPEC-104 a iteracion 5, SPEC-105 a 7 y SPEC-106 a 3,
  cada una con cabecera "Enmendada por" y su fila del registro; el texto de cada
  FR enmendado cita el FR de SPEC-115 que lo motiva. Entrada fechada
  "2026-11-29 (cont. 5)" en `historial/sdd.md` con `[SDD-Check]`. Sin cambios de
  codigo ni tests; sin desvios.

### 5 Revision integral — Opus 5.5

- Diff `<commit de 0>..HEAD` contra el texto de cada FR y SC (no contra los
  resumenes de las sesiones). Verifica sin red SC-001 a SC-012 y las reglas de
  arquitectura; corre una vez los runners con python simulado.
- Salida: seccion "Hallazgos de la revision" en este plan, cada uno con
  severidad, archivo y FR. No corrige: cada hallazgo aprobado va a `5-fix-N`
  (Sonnet 5.5, test RED previo; Opus si toca el punto de llamada).
- Archivos: solo este plan.
- Nota: hallazgos R1 a R3 en "Hallazgos de la revision" (tres BAJA, ninguno
  ALTA ni MEDIA). Sin cambios de codigo, tests ni spec; el Coverage mapping de
  la spec no cambia (la revision no agrega derivados). Sin desvios.

### 5-fix-1 Limpieza del archivo de tests (R2) — Sonnet 5.5

- Quitar el helper `red()` de `tests/test_rate_limit_wait.py` (sin uso) y
  reescribir el docstring del modulo: describe lo que el archivo prueba hoy
  (SPEC-115, sin red y sin dormir, reloj simulado de `tests/conftest.py`), sin
  mencionar el RED de 1a ni marcas `xfail` por subfase. Si `pytest` queda sin
  uso tras quitar `red()`, no tocar el import si otro uso existe.
- Sin test RED (no cambia conducta). Sin cambios de aserciones.
- Archivos: `tests/test_rate_limit_wait.py`.
- Commit `test(spec-115): 5-fix-1 limpieza de test_rate_limit_wait.py`.
- El Coverage mapping de la spec no cambia.

### 6 Verificacion — sesion interactiva, opcional

- Forzar un 429 real exige agotar el TPM del deployment (costo y espera): no se
  hace. El 429 queda verificado simulado (SC-001 a SC-012 por `httpx`
  interceptado, runners con python simulado).
- Corrida corta real por subproyecto (presupuesto minimo, como la fase 7 de
  SPEC-106): salida 0, `failures.rate_limit_waits` en cero, sin lineas `INFO` de
  espera, `counts` sin cambio. Si durante la corrida aparece un 429 real, se
  registra la linea `INFO` y la cabecera leida. Un runner real con 1 prueba bajo
  winpty para ver que el 0 se conserva.
- Registrar el resultado en este plan.
- Resultado (2026-11-29, sesion interactiva, base `117927d`, Linux): corrida
  completa de un caso por subproyecto, en paralelo, sin 429 real.
  - GEPA `rag_optimization.yaml` (60 metric calls; task `azure/gpt-4.1-mini`,
    reflection y judge `anthropic/claude-sonnet-5-5`; run
    `gepa_standalone/results/runs/rag_optimization/2026-11-29_203132_17cef344`):
    salida 0, `completed`, `failures.counts` vacio, `rate_limit_waits` en cero
    en los tres roles (`waits` 0, `seconds` 0.0, `cortes` 0), ninguna linea
    `INFO` de espera; `usage` task 72, reflection 7, judge 72 llamadas,
    `cost_usd` 0,4248. Baseline 37,50, test 62,50.
  - DSPy `dynamic_sentiment_hard.yaml` (30 metric calls; task
    `anthropic/claude-haiku-5-5`, reflection `anthropic/claude-sonnet-5-5`; run
    `dspy_gepa_poc/results/runs/sentiment_hard_20261129_202603`): salida 0,
    `completed`, `failures.counts` vacio, `rate_limit_waits` en cero, ninguna
    linea `INFO` de espera; `usage` task 69, reflection 1 llamadas,
    `cost_usd` 0,0194.
  - Runner bajo winpty: no aplica en este equipo (Linux); queda la deuda
    "winpty sin test" del Cierre.

### Cierre — sesion interactiva, Opus 5.5

- `[SDD-Check]` en `historial/sdd.md`; Coverage mapping de "previsto" a vigente
  en todas las filas; spec y `specs/SPECS_REGISTRY.md` a `active`; deuda nueva
  (p. ej. H1 si queda como limite, winpty sin test, cooldown por rol y no por
  deployment, D5); plan marcado cerrado.
- Pendientes anotados en la parada de 5: R3 (largo de `call_with_infra_retry`,
  `_handle_rate_limit` y `tests/test_rate_limit_wait.py`) como deuda; R5 de la
  revision de conformidad (Contexto a "Hechos de las librerias"); quitar
  ", `draft`" de la referencia a SPEC-115 en SPEC-105; actualizar D-033 en
  `historial/sdd.md` (429 cerrado por FR-011; siguen timeout y 5xx); R9 y F6.

## Lanzamiento por CLI (modo no interactivo)

Cada subfase de las fases 1 a 5 corre como una sesion `-p` aparte, desde bash
en la raiz del repo, con el modelo de la tabla. La subfase 0, la fase 6 y el
Cierre van en sesion interactiva.

- Subfases Opus 5.5: `claude -p ... --model claude-opus-5-5`.
- Subfases Sonnet 5.5: `claude-e -p ... --model claude-sonnet-5-5` (perfil de
  empresa; ver la referencia de los wrappers en la memoria del proyecto).

```bash
SUB=1a                                   # subfase a ejecutar
CLI=claude-e; MODEL=claude-sonnet-5-5    # Opus: CLI=claude; MODEL=claude-opus-5-5
PY=.venv/bin/python                      # Windows: PY=.venv/Scripts/python.exe y export PYTHONUTF8=1
mkdir -p "$HOME/spec107_logs"            # logs fuera del repo
"$CLI" -p "Implementar SPEC-115 subfase $SUB segun specs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md. \
Leer solo lo indicado en 'Consumo de tokens' del plan. \
Los tests MUST verificar el comportamiento de la spec, sin red y sin dormir (reloj simulado, D15). \
Al cerrar: ci_local.sh verde, commit de la subfase y, en commit aparte de docs, estado en la tabla del plan y Coverage mapping de la spec. \
No pasar la spec a active. \
Sesion no interactiva: si algo exige decision del usuario o un archivo fuera de la lista, no improvisar; \
anotarlo en 'Bloqueos' del plan, no commitear y terminar." \
  --model "$MODEL" \
  --permission-mode acceptEdits \
  --allowedTools "Bash(./shared/utils/ci_local.sh:*) Bash($PY -m pytest:*) Bash($PY -m ruff:*) Bash(git status) Bash(git diff:*) Bash(git log:*) Bash(git add:*) Bash(git commit:*)" \
  | tee "$HOME/spec107_logs/$SUB.log"
```

Reglas:

- Una subfase por invocacion, en el orden de Dependencias.
- En este equipo (Linux, desde 2026-11-29) el interprete es `.venv/bin/python`
  (symlink a un venv fuera del repo: no explorar su codigo, ver "Consumo de
  tokens"). En Windows se usa `.venv/Scripts/python.exe` con `PYTHONUTF8=1`.
- 3a necesita ademas ejecutar `bash` desde pytest (lo hace el propio test, no la
  sesion): no requiere permisos extra.
- Un relanzamiento tras bloqueo continua sobre el arbol sin commitear; la
  resolucion se registra antes en este plan (commit solo del plan).

## Seguimiento

Una sesion interactiva de Opus 5.5 supervisa las fases 1 a 5. No implementa ni
guarda estado propio: el estado es la columna Estado de este plan.

Arranque: "Supervisar SPEC-115 segun la seccion Seguimiento de
specs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md".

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
- `git diff --stat` del commit toca solo los "Archivos" de la subfase (mas los
  tests existentes de la excepcion, listados en la nota).
- El diff cumple los FR de la fila, contrastado con el texto de la spec. Diff
  completo en 1c, 1c-fix, 1d, 2a y 4a-fix, y cuando otro punto falla.
- Ningun test nuevo duerme de verdad (la duracion de `ci_local.sh` no crece mas
  que la de los tests de runners de 3a).
- La spec sigue en `draft`.

Paradas obligatorias (la sesion se detiene y espera al usuario):

- Antes de 1a: subfase 0 hecha.
- Despues de 1c (punto de llamada) y despues de 2a (sonda).
- Antes de 4b: enmiendas a specs `active`.
- Despues de 5: el usuario aprueba los hallazgos que se corrigen.

Contexto del supervisor: de cada log leer solo el final (`tail -n 40`); abrir el
log completo o el diff solo cuando un control falla.

## Decisiones a confirmar

Estado: C1 a C8 CONFIRMADAS por el usuario el 2026-11-27 con el valor
"Recomendado: si" de cada una (C6 consultada aparte: salida 75 de los runners,
codigo definido en `shared/llm/failures.py`, traducido por
`exit_code_for` en `shared/llm/errors.py` y propagado por
`shared/utils/batch_control.sh`). Las enmiendas H1 a H6 pasan a la subfase 0 (revision 2026-11-29).

- C1 (H1). Azure `insufficient_quota`: aceptar el limite (transitorio sin
  cabecera en Azure, test de contrato que fija `body is None`, enmienda de
  FR-003 (ii)). Recomendado: si.
- C2 (D14). `seed_protocol` ante 75: ademas de cortar las seeds del caso, saltar
  los `--config` restantes y devolver 75. Recomendado: si (mismo proveedor y
  cuota). La spec solo dice "las seeds restantes".
- C3 (H5). `rate_limit_max_wait` no acota el backoff sin cabecera. Recomendado:
  si (letra de la spec); alternativa: `min(backoff, max_wait)`.
- C4 (D5). Las esperas por cooldown de otros hilos emiten su linea `INFO` y
  cuentan en `waits`/`seconds` (lectura de "acumulados por hilo" y de SC-006).
  Recomendado: si.
- C5 (D10). Las esperas de la sonda cuentan en `rate_limit_waits` de la corrida.
  Recomendado: si.
- C6 (D12). Los runners salen con 75 (no 1) cuando se detienen por limite del
  proveedor. Recomendado: si ("propagar el codigo 75").
- C7 (D1). Adoptar el jitter positivo [0, 0.25] s sobre la espera de cabecera
  (MAY de FR-002). Recomendado: si.
- C8. Aprobar las enmiendas de redaccion H2, H3 y H4 para 4b.
- C9 (D18, revision del plan, 2026-11-27). Ante un 429 que no se recupera, corte
  por rol que se levanta solo (opcion A) en lugar de abortar al agotar el
  presupuesto, un tope de espera acumulada o aceptar el costo. CONFIRMADA por el
  usuario; llevada a la spec como FR-013 y SC-012 (iteracion 3).

Revision de conformidad y funcional (2026-11-29): C10 a C16, D19 y D21
CONFIRMADAS por el usuario el 2026-11-29 con el valor recomendado de cada una
(C14: tope acumulado con la misma clave, revoca C3).

- C10 (R2). Enmendar SPEC-105 FR-002 y FR-011 en 4b (texto en el Detalle de
  4b), unico dueno (la D7 del plan de SPEC-105 solo agrega la relacion).
  Recomendado: si.
- C11. Orden respecto de `PLAN_SPEC-105_revision_conformidad.md`: ejecutar
  antes su fase 1 (enmiendas a SPEC-105) y su subfase 2c (D4
  `drop_params` en `_raw_completion`), y despues 1c de este plan, para que el
  bucle nuevo del 429 se escriba sobre el `_raw_completion` definitivo.
  Recomendado: si. Alternativa: SPEC-115 primero y D4 de SPEC-105 despues (sin
  conflicto de funciones, pero dos cambios seguidos del mismo archivo).
- C12 (R7). Entry points con diff minimo y logica en `shared/llm`; la
  extraccion de `reflexio_declarativa.py` (965 lineas) queda como deuda, fuera
  de SPEC-115. Recomendado: si.
- C13 (R8). Estado de espera en `RateLimitState` (`rate_limit.py`), propiedad
  del `FailureTracker`. Cambia el "donde" de D5, D7 y D18, no la conducta ni
  los tests. Recomendado: si.
- C14 (F2, revoca C3). `failures.rate_limit_max_wait` (default 120 s) pasa a
  ser el tope de espera acumulada por llamada (y por sonda): cada espera de
  backoff se trunca al resto; una cabecera que pide mas que el resto falla en
  el acto (esperar menos que lo pedido no sirve, FR-002); un solo `Retry-After`
  mayor que el tope sigue siendo no transitorio (FR-003 (i)). Sin cabecera:
  5, 10, 20, 40 y 45 s = 120 s como maximo (antes 195 a 234 s); con
  `Retry-After: 60` repetido, 2 esperas (antes 6 = 6 min); `0` = nunca esperar.
  Cubre dos ventanas de un limite por minuto. Recomendado: si. Alternativas:
  clave nueva para el tope (mas configuracion), o dejar C3 (sin tope).
  Precision C14 con jitter (usuario, 2026-11-29, opcion a): el resto del tope
  descuenta lo pedido por la cabecera, sin el jitter positivo de D1 (C7); el
  backoff sin cabecera descuenta su valor ya truncado. `Retry-After: 60`
  repetido = 2 esperas; lo dormido puede exceder el tope en a lo sumo 0.25 s
  por espera. Alternativa descartada: descontar lo dormido (1 espera).
  Llevada a FR-002 en la iteracion 5 (revision de 1c, M1).
- C15 (F5.1). Orden (ii), (iii), (i) en FR-003. Recomendado: si.
- C16 (F4.2). `insufficient_quota` detectado por campo estructurado aborta la
  corrida de inmediato con 75 (el saldo no vuelve dentro de la corrida y seguir
  produce una corrida `completed` con test NE). Enmienda SPEC-104 FR-006 como
  unica excepcion a los umbrales. Azure (H1) no lo detecta y sigue por el corte
  de FR-013. Recomendado: si. Alternativa: mantener los umbrales y documentar
  el limite.

## Bloqueos

(ninguno)

## Proxima sesion

Plan creado y aprobado el 2026-11-27 (C1 a C9 confirmadas); revisado el
2026-11-29 (conformidad y revision funcional, C10 a C16 confirmadas).
Subfase 0 hecha (`b2fbd54`, spec en iteracion 4). 1a hecha (`a821458`), 1b
(`cfd8840`), 1c (`73f3830`), 1c-fix (`f3d543d`), 1d (`cc48a1f`) y 2a
(`9e11929`); 2b (`3b93be5`); 3a (`2949fda`); 3b (`0ae679a`); 4a (`e0fc52b`);
4a-fix (`0d2b8b1`); 4b (`5a09ca7`); 5 (`157041e`, hallazgos R1 a R3, todos
BAJA). Resueltos por el usuario: R1 enmienda (spec iteracion 6), R2 `5-fix-1`,
R3 deuda del Cierre. `5-fix-1` hecha (`a4237ec`); 6 hecha (regresion real
sin 429 en ambos subproyectos); Cierre hecho.

Plan CERRADO el 2026-11-29: SPEC-115 `active` (iteracion 7); D-033 cerrada
para el 429; deuda nueva D-035 a D-038 en `historial/sdd.md`.
