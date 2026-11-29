# Plan de revision — SPEC-105 conformidad con arquitectura y normas

Fuente del plan de ejecucion de la revision de
[[SPEC-105-punto-llamada-desacoplado]]. La spec esta `active` (iter 5) y su
implementacion se hizo dentro de D-018 (`historial/sdd.md`, pasos b1 a c2) sin
plan propio. Este plan no reabre la implementacion: corrige la spec y sus
derivados donde se apartan del protocolo SDD (`docs/SDD_PROTOCOLO.md`), de
`docs/ARCHITECTURE.md` y de `docs/CONTRIBUTING.md`. Si cambia un requisito, se
edita la spec y aca solo se ajusta la referencia.

Creado: 2026-11-29. Base: `2149318`. Ajustado el 2026-11-29 tras la iteracion 4
de [[SPEC-115-limite-de-tasa-proveedor]] (`b2fbd54`): D7 sin texto de FR-002,
base del diff de la fase 3 y coordinacion con su plan.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude`, interactiva): enmiendas normativas a la spec `active`,
  decisiones D1 a D7 con el usuario, todo cambio en el punto de llamada
  (`shared/llm/call.py`, `shared/llm/dspy_lm.py`) y la revision y cierre.
- Sonnet 5.5 (`claude-e -p`): cambios de derivados (docs, docstrings, filas de
  coverage) y tests nuevos fuera del punto de llamada, guiados por las
  decisiones ya tomadas. Si una decision choca con el codigo, se anota en
  "Bloqueos" y no se improvisa.

## Hallazgos de la revision (al `2149318`)

Severidad: ALTA = contradice una norma MUST o deja un requisito sin derivado
real; MEDIA = deriva entre SSOTs o redaccion fuera de norma; BAJA = estilo.

| Id | Sev. | Donde | Hallazgo | Norma |
|---|---|---|---|---|
| R1 | MEDIA | spec, Requisitos funcionales | Dos bullets "Resuelto (2026-11-25, D-018 b2/b3)" no son requisitos sino historia; lo mismo la "Transicion" de FR-002, "Revisado con el engine (D-018 b3)" de FR-009 y "(iter 5, D-018 c2)" de FR-012 | SDD Tramo 1/2: la historia vive en `historial/sdd.md`; un doc, un proposito |
| R2 | MEDIA | spec, Contexto | "estado al 2026-11-25" describe el codigo previo en presente (`CheckedLM` sobrescribe ..., `call_failures.py` subclasea ...): hoy es falso. Repite en largo la fila D-018 | SSOT; la plantilla hibrida no tiene Contexto |
| R3 | MEDIA | spec, FR-002, FR-005, FR-012 | Sentencias normativas sin `MUST` al inicio ("el engine las relanza ...", "el codigo de produccion crea CoT solo con ...", "Igual con el campo `reasoning`"); FR-005 dice "Lo que hoy lo hace ... MUST reemplazarse" (ya hecho: queda como tarea, no como invariante) | SDD Tramo 0, lenguaje normativo |
| R4 | ALTA | spec FR-001 vs `tests/test_single_call_point.py::ALLOWED_CALL_SITES` | `shared/utils/check_deployments.py` llama a `litellm.completion` directo; el test lo permite, la spec dice "toda llamada" sin excepcion | CONTRIBUTING: los tests verifican la spec; una excepcion no declarada es un requisito sin derivado fiel |
| R5 | ALTA | `shared/llm/config.py:767,851`, `gepa_standalone/core/llm_factory.py:148`, `gepa_standalone/adapters/simple_rag_adapter.py:115` | `litellm.drop_params = True` se fija como estado global fuera del punto de llamada. Que una corrida lo tenga activo depende de que funcion corrio antes en el proceso; el camino DSPy (`CheckedEngine`) puede correr sin el. Contradice FR-002 ("el engine MUST ser dueno de ... los parametros de generacion") y FR-003 ("igual en los dos subproyectos"); un parametro descartado en silencio tampoco queda en los parametros efectivos (SPEC-111) | ARCHITECTURE: el punto de llamada es el unico que invoca LiteLLM; no apagar en silencio (espiritu de FR-009) |
| R6 | MEDIA | spec SC-001, SC-002, SC-003 | Atados a un unico paso ya cumplido (3.4.1 -> 3.5.0). No miden el proximo upgrade; la plantilla pide criterios medibles y agnosticos | SDD Tramo 2, plantilla |
| R7 | MEDIA | spec, cabecera y FR-002 | "las credenciales por rol viviran en este punto de llamada" (SPEC-106 ya `active`); falta [[SPEC-115-limite-de-tasa-proveedor]] (`draft`), que depende de esta spec y agrega reintentos de 429: FR-002 dice "el unico reintento es el de infraestructura de SPEC-104" | Relaciones entre specs vigentes |
| R8 | BAJA | spec | No enlaza a un plan | SDD Tramo 2: "La spec enlaza a su plan" |
| R9 | MEDIA | `docs/ARCHITECTURE.md:84` | Cita `tests/test_dspy_call_failures.py` como golden de SC-008; el golden es `tests/test_dspy_engine.py::TestTaskPromptUnchanged` | SSOT: referencia rota |
| R10 | MEDIA | `dspy_gepa_poc/call_failures.py:4,149` | Docstrings nombran `CheckedLM` (eliminado en b3); hoy es `CheckedEngine` via `checked_lm` | Derivado desactualizado |
| R11 | MEDIA | `specs/SPEC-104-fallas-tecnicas-justas.md`, coverage FR-004 | Dice "`finish_reason` del baseline sano desde el historial del LM": contradice SPEC-105 FR-004 y el codigo (`capture_finish_reason`) | Coverage mapping fiel |
| R12 | BAJA | spec coverage FR-007 y SC-006 | Conteos fijos ("30 superficies", "31 cambios"): hoy coinciden (verificado), pero envejecen con cada superficie nueva | SSOT: el numero vive en `SURFACES`/`MUTATIONS` |
| R13 | BAJA | `docs/LECCIONES_APRENDIDAS.md:196` | "`cache: true` se rechaza hasta el engine de dspy 3.5": con el engine sigue rechazada (FR-009 revisado) | Derivado desactualizado |
| R14 | MEDIA | `tests/test_lib_contracts.py` | El inventario `SURFACES` es manual. La regla de ARCHITECTURE "toda superficie publica que se empiece a usar entra al inventario" no tiene verificacion: una superficie nueva sin contrato pasa el CI | FR-007 / SC-006 sin enforcement de completitud |

Verificado sin hallazgo: versiones exactas en `requirements.txt` (FR-008);
en `shared/` solo `shared/llm/dspy_lm.py` importa `dspy`; `PRODUCTION_DIRS` del
test de SC-005 cubre todos los paquetes de produccion; `SURFACES` = 30 y
`MUTATIONS` = 31 coinciden con la spec; FR-001 cubre juez y tarea en
`gepa_standalone` (`test_rag_adapter_task_and_judge`).

## Decisiones de diseno

Propuestas al escribir el plan. Las marcadas "requiere OK" son normativas o
cambian comportamiento y se confirman con el usuario en la fase 1.

D1. Contexto (R2). Reemplazar "Contexto (estado al 2026-11-25)" por "Hechos de
las librerias en que se apoyan los FR" (dspy 3.5.0, gepa 0.1.4), en presente y
solo lo que sigue siendo cierto y justifica un FR: `error_boundary` que envuelve
al engine (FR-002), `XMLAdapter` por defecto (FR-012), `dspy.Reasoning` en CoT
(FR-012), `response_format` canonico de lm15 (SC-008), sin conversor publico de
`Request` (FR-002), proposer por defecto de `dspy.GEPA` (FR-010), reintento de
reflexion de GEPA 0.1.4 (FR-011). El estado previo del codigo y la secuencia de
hallazgos quedan en D-018 con un enlace. Maximo 25 lineas.

D2. Historia fuera de los FR (R1, R3). Borrar los dos bullets "Resuelto": su
contenido ya esta en D-018 (b2, b3); la evidencia de 3.5.0 del proposer queda en
la fila FR-010 del coverage. Quitar la "Transicion" de FR-002 y el "Revisado
..." de FR-009 (dejar la razon en una frase normativa: "MUST fallar ... porque
una respuesta cacheada no pasa por el punto de llamada"). FR-005 pasa a
invariante: "El codigo del repo MUST NOT sobrescribir ...", sin la lista de lo
eliminado (va al coverage). FR-012 se parte en FR-012 (adapter) y FR-013 (tipo
de `reasoning` de CoT), cada uno con `MUST` al inicio.

D3. Excepcion de FR-001 (R4), requiere OK. Agregar a FR-001: "La herramienta de
diagnostico `shared/utils/check_deployments.py` MAY llamar a LiteLLM directo:
no corre experimentos ni escribe `run.json`. Toda otra excepcion MUST
declararse aca y en `ALLOWED_CALL_SITES`." Alternativa descartada: pasarla por
el punto de llamada (cuenta fallas y tokens de una herramienta que no es
experimento).

D4. `drop_params` (R5), requiere OK. Recomendado: un unico lugar, el punto de
llamada, pasando `drop_params` por llamada en `_raw_completion` y eliminando los
cuatro `litellm.drop_params = True` globales. Antes de decidir el valor, la fase
1 MUST medir sin red que valor ve hoy el camino DSPy en un entry point
(`litellm.drop_params` al entrar a `_raw_completion`):
- si es `True` en los dos subproyectos: mover sin cambio de comportamiento
  (FR-006);
- si difiere entre caminos: es un hallazgo de FR-003 y elegir el valor es un
  cambio de comportamiento (con `True` un parametro no soportado se descarta en
  silencio; con `False` falla como `configuracion`). [NEEDS CLARIFICATION:
  valor unico de `drop_params` si hoy difiere entre caminos].
El contrato `litellm.drop_params` de `SURFACES` cambia de "global" a "kwarg de
`completion`" con su mutacion.

D5. Criterios de exito (R6), requiere OK. Reescribir sin version fija:
- SC-001 Un upgrade de `dspy` o `gepa` que no cambia ninguna superficie de
  `SURFACES` no requiere cambios de codigo fuera de `shared/llm/` y de los tests
  de contrato.
- SC-002 Todo upgrade de `dspy` o `gepa` que se fija en `requirements.txt` MUST
  tener una regresion con N=5 seeds (SPEC-100, `--cross-versions`) con primario
  `RUIDO` o `MEJORA` en los casos de referencia, registrada en `historial/sdd.md`.
- SC-003 se mantiene (corrida simulada igual antes y despues del cambio del
  punto de llamada), sin nombrar la version.
El paso 3.4.1 -> 3.5.0 (D-018 b3, c2) queda como evidencia en el coverage.

D6. Inventario verificado (R14). Test nuevo en `tests/test_lib_contracts.py`,
`TestSurfaceInventoryIsComplete`: recorre por AST los paquetes de
`PRODUCTION_DIRS` y junta los nombres usados de `dspy`, `gepa` y `litellm`
(`import`/`from ... import` y accesos `modulo.atributo` sobre esos nombres);
cada uno MUST mapear a una clave de `SURFACES` mediante una tabla
`USED_NAME_TO_SURFACE` en el mismo test. Un nombre sin mapeo pone el CI rojo con
el nombre y el archivo. No mira tests. Se agrega como derivado de FR-007 (sin
FR nuevo).

D7. Relaciones (R7). Cabecera: SPEC-106 en presente ("las credenciales por rol
viven en este punto de llamada", verificando en `shared/llm/call.py` o
`config.py` donde estan) y "Relacionada con [[SPEC-115-limite-de-tasa-proveedor]]
(reintentos de 429 en el punto de llamada, `draft`)". El texto de FR-002 y
FR-011 ("el unico reintento es el de infraestructura") MUST NOT tocarse aca:
mientras SPEC-115 no este implementada sigue siendo cierto, y su enmienda es de
la subfase 4b de `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md` (C10),
que la aplica con el codigo ya hecho. Un unico dueno por enmienda.

### Decisiones confirmadas en la fase 1 (2026-11-29)

D3, D4 y D5 confirmadas por el usuario con el valor recomendado.

- Medicion de D4 (sin red, `_raw_completion` reemplazado por un doble que lee
  `litellm.drop_params` al entrar): orquestador de `dspy_gepa_poc`
  (`reflexio_declarativa.setup_models`) `True`, solo porque
  `validate_connection` lo fija antes de la primera llamada de DSPy;
  `run_inference`, `flujo_intents/orchestrator.py` y los scripts de
  `dspy_gepa_poc` (sin sonda) `False`; `universal_optimizer` (sonda +
  `get_lm_function`) y `call_llm` `True`. Ningun camino pasa `drop_params` como
  kwarg. Difiere entre caminos: hallazgo de FR-003.
- Valor elegido: `True` en cada llamada (resuelve el `[NEEDS CLARIFICATION]` de
  D4). Las optimizaciones de los dos subproyectos no cambian (FR-006); cambian
  `run_inference`, `flujo_intents` y los scripts, que pasan a llamar igual que
  la optimizacion que produjo el programa. Queda como FR-014 de la spec (sin
  tocar FR-002 ni FR-003: el texto de reintentos de FR-002 es de C10).

## Reglas de ejecucion

- TDD en las subfases con codigo: primero el test, verificar que falla por la
  razon correcta (no por import roto), despues implementar. Sin `xfail`. Sin
  red.
- Cada subfase cierra con `./shared/utils/ci_local.sh` verde (tambien las de
  solo docs) y un commit `<tipo>(spec-105): <subfase> <resumen>`. Commits sin
  trailer `Co-Authored-By`. No mezclar `-n`/`-q` con `git commit` en el mismo
  comando.
- Al cerrar: marcar la subfase `hecho (<hash>)` en la tabla de Fases, en un
  commit aparte `docs(spec-105): estado de <subfase>`.
- "Archivos" del Detalle es lista cerrada (este plan siempre se puede editar).
  Si hace falta otro, se anota en "Bloqueos" y no se commitea.
- La spec queda en `active`; la iteracion sube a 6 en la fase 1 y la fila de
  `specs/SPECS_REGISTRY.md` se actualiza ahi. Ninguna subfase Sonnet toca la
  spec salvo filas del coverage nombradas en su Detalle.
- Sin emoticones. Un doc, un proposito.

## Consumo de tokens (aplica a toda sesion `-p`)

- Leer solo: la spec, de este plan "Reglas de ejecucion", "Consumo de tokens",
  las decisiones que nombra la fila y el "Detalle" de la subfase. `AGENTS.md`
  ya llega por `CLAUDE.md`. No leer otros planes ni `historial/sdd.md`.
- Archivos de mas de 300 lineas: ubicar con Grep y leer solo el rango.
- Durante el trabajo, pytest dirigido (`-q -x`). `ci_local.sh` una vez al final,
  con `| tail -n 40`; se repite solo si fallo.
- No explorar librerias instaladas, salvo la 2b (D6), que puede listar nombres
  publicos con `.venv/bin/python -c`.
- Resumen final: maximo 15 lineas. El detalle va al plan.

## Fases

| Fase | Subfase | Hallazgos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Revision y plan (interactiva) | Hallazgos, este plan, indice | todos | propuestas | Opus 5.5 | hecho (2026-11-29) |
| 1 Enmiendas (interactiva) | 1 OK del usuario a D3/D4/D5; medicion de `drop_params` (D4); SPEC-105 iter 6; fila del registro; enlace spec -> plan | R1 a R4, R6 a R8 | D1, D2, D3, D5, D7; D4 (decision) | Opus 5.5 | hecho (e36830a) |
| 2 Derivados | 2a Docs, docstrings y coverage de SPEC-104 | R9 a R13 | D2 | Sonnet 5.5 | hecho (24c8efc) |
| | 2b Inventario verificado de superficies | R14 | D6 | Sonnet 5.5 | hecho (ca53af1) |
| | 2c `drop_params` en el punto de llamada | R5 | D4 | Opus 5.5 | pendiente (condicional a D4) |
| 3 Revision y cierre (interactiva) | Diff de los commits `spec-105` desde `2149318` (`git log --grep=spec-105`; el rango incluye commits de SPEC-115) contra la spec, coverage final, `[SDD-Check]`, log en `historial/sdd.md` | todos | todas | Opus 5.5 | pendiente |

## Dependencias

- 1 -> 2a, 2b, 2c (las enmiendas fijan el texto que los derivados citan).
- 2a, 2b y 2c son independientes entre si. 3 requiere las tres (o 2c descartada
  en 1).
- Con `docs/plans/PLAN_SPEC-115_limite_de_tasa_proveedor.md` (su C11): 2c MUST
  hacerse antes de las subfases 1c a 2a de SPEC-115, porque las dos cambian
  `shared/llm/call.py` y comparten `tests/test_single_call_point.py` y
  `tests/test_lib_contracts.py` (aca la superficie `litellm.drop_params`, alla
  `litellm.response_headers`). 1b de SPEC-115 MAY correr en paralelo con 2a y 2b
  de este plan si no comparten archivos sin commitear. Si 2c se descarta en la
  fase 1, SPEC-115 sigue sin esperar.

Orden lineal sugerido: 1, 2a, 2b, 2c, 3.

## Detalle por subfase

### 1 Enmiendas (Opus, interactiva)

- Confirmar D3, D4 y D5 con el usuario. Para D4, medir sin red el valor de
  `litellm.drop_params` que ve `_raw_completion` en: un orquestador de
  `dspy_gepa_poc` (camino `CheckedEngine`), `universal_optimizer` y
  `run_inference` (sonda pytest con `intercept_httpx`).
- Reescribir la spec segun D1, D2, D3, D5, D7; iteracion 6 (rev. fecha);
  agregar "Plan: `docs/plans/PLAN_SPEC-105_revision_conformidad.md`" en la
  cabecera; quitar conteos del coverage (R12).
- Archivos: `specs/SPEC-105-punto-llamada-desacoplado.md`,
  `specs/SPECS_REGISTRY.md` (iteracion), este plan.
- Commit: `docs(spec-105): 1 iter 6, conformidad SDD`.

### 2a Docs, docstrings y coverage de SPEC-104 (Sonnet)

- `docs/ARCHITECTURE.md:84`: golden de SC-008 ->
  `tests/test_dspy_engine.py::TestTaskPromptUnchanged` (R9). Si la fase 1
  partio FR-012 en FR-012/FR-013, ajustar la cita de la regla de defaults.
- `shared/llm/dspy_lm.py`: el docstring de `chain_of_thought` (cerca de la linea
  326) cita FR-012; pasa a FR-013 (la fase 1 partio FR-012). Solo docstrings.
- `dspy_gepa_poc/call_failures.py`: docstrings de las lineas 4 y 149, `CheckedLM`
  -> el LM de `checked_lm` (`CheckedEngine`). Solo docstrings (R10).
- `specs/SPEC-104-fallas-tecnicas-justas.md`, fila FR-004 del coverage: el
  `finish_reason` del baseline sano sale de `capture_finish_reason` del punto de
  llamada (SPEC-105 FR-004), no del historial del LM (R11). Solo esa fila.
- `docs/LECCIONES_APRENDIDAS.md:196`: `cache: true` sigue rechazada con el
  engine; razon y enlace a SPEC-105 FR-009 (R13).
- Verificar con `grep -rn CheckedLM` fuera de `historial/` que no quedan
  referencias vigentes (las de la spec en Hechos/coverage historico son validas
  solo si la fase 1 las dejo).
- Archivos: los cuatro de arriba, `shared/llm/dspy_lm.py` (solo docstrings) y
  este plan.
- Commit: `docs(spec-105): 2a derivados al dia`.

### 2b Inventario verificado de superficies (Sonnet, TDD)

- Implementar D6 en `tests/test_lib_contracts.py`. Primero el test con
  `USED_NAME_TO_SURFACE` vacio: MUST fallar listando los nombres usados. Despues
  completar el mapeo con las claves existentes de `SURFACES`.
- Si un nombre usado no tiene superficie: agregar la entrada a `SURFACES` y una
  mutacion en `MUTATIONS` que ponga rojo su contrato (y el contrato, si no
  existe), en el mismo archivo. Listar cada superficie nueva en el resumen.
- Agregar a `MUTATIONS` un caso que simule un import nuevo sin mapeo y exija que
  el test de inventario falle (SC-006 sobre la propia regla).
- Fila FR-007 del coverage de la spec: agregar `TestSurfaceInventoryIsComplete`.
- Archivos: `tests/test_lib_contracts.py`,
  `specs/SPEC-105-punto-llamada-desacoplado.md` (solo fila FR-007 del coverage),
  este plan.
- Commit: `test(spec-105): 2b inventario de superficies verificado`.

### 2c `drop_params` en el punto de llamada (Opus, TDD; condicional a D4)

- Test primero en `tests/test_single_call_point.py`: ningun modulo de
  produccion asigna `litellm.drop_params` (AST) y `_raw_completion` pasa
  `drop_params=True` en cada llamada (FR-014); un test por camino (DSPy engine
  sin sonda previa, `get_lm_function`, `call_llm`, RAG adapter, sonda) con
  `drop_params=True` en los kwargs y el global sin cambiar.
- Implementar: kwarg en `shared/llm/call.py::_raw_completion`; quitar las
  cuatro asignaciones globales. Actualizar la superficie `litellm.drop_params`
  y su mutacion en `tests/test_lib_contracts.py`.
- `tests/test_sc006_no_failure_regression.py` y `tests/orchestrator_e2e.py`
  MUST seguir verdes sin tocarlos (FR-006). Cambio de comportamiento elegido en
  D4: el camino DSPy sin sonda pasa de `False` a `True`; los tests que hoy fijan
  el global en `False` y esperan el fallo de un parametro no soportado en ese
  camino (p. ej. `tests/test_anthropic_matrix.py::test_dspy_lm_without_drop_params`)
  se ajustan citando FR-014 y se listan en el resumen.
- Archivos: `shared/llm/call.py`, `shared/llm/config.py`,
  `gepa_standalone/core/llm_factory.py`,
  `gepa_standalone/adapters/simple_rag_adapter.py`,
  `tests/test_single_call_point.py`, `tests/test_lib_contracts.py`,
  `specs/SPEC-105-punto-llamada-desacoplado.md` (fila FR-014 del coverage y su
  frase en el encabezado del coverage), los tests que fijan el global de
  `drop_params` (lista en el resumen), este plan. Ampliada al ejecutar 2c:
  `specs/SPEC-104-fallas-tecnicas-justas.md`, solo el limite conocido del 422 de
  OpenAI (afirmaba que `get_lm_function` y `validate()` activan el global), y
  `tests/test_reflection_guard.py` (fija el global y esperaba 2 llamadas en el 422).
- Resultado de 2c: el camino DSPy sin sonda pasa a `drop_params=True`; la rareza
  D-023 del 422 de OpenAI (2 llamadas y `None`) es solo del global, asi que con el
  kwarg el 422 sale como `BadRequestError` en 1 llamada en los dos subproyectos
  (misma clase `configuracion`, mismo conteo y aborto). Tests ajustados por FR-014:
  `tests/test_single_call_point.py::TestPathsDelegate::test_get_lm_function_http_calls`,
  `tests/test_reflection_guard.py::TestReflectionProposer::test_standalone_layer1_payload_counts_once_per_proposal`;
  contrato `litellm.drop_params` de global a kwarg (`test_drop_params_kwarg`, mutacion
  "LiteLLM deja de leer el kwarg"). `tests/test_anthropic_matrix.py`,
  `tests/test_sc006_no_failure_regression.py` y `tests/orchestrator_e2e.py` verdes sin
  cambios.
- Commit: `fix(llm): 2c drop_params solo en el punto de llamada (SPEC-105)`.

### 3 Revision y cierre (Opus, interactiva)

- Diff de los commits `spec-105` desde `2149318` (no el rango completo: incluye
  commits de SPEC-115) contra la spec iter 6; cada FR/SC con derivado real.
- `ci_local.sh` verde; `[SDD-Check]`; entrada en el log de fases de
  `historial/sdd.md`; deuda nueva (si la hay) en la tabla.

## Bloqueos

Ninguno al crear el plan.
