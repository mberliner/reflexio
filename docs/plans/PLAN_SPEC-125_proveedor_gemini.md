# Plan de implementacion — SPEC-125 proveedor Gemini

Fuente del plan de ejecucion de [[SPEC-125-proveedor-gemini]]. La spec define
que debe cumplirse (FR/SC, reglas de soporte, valores); este documento define en
que orden se implementa, con que modelo de agente, que decisiones de diseno ya
estan tomadas y en que estado esta cada subfase. No repite requisitos: si cambia
uno, se edita la spec y aca solo se ajusta la referencia.

Creado: 2026-12-04 (rev. 2026-12-05, spec iteracion 3). Base: `ba4e515`.
Dependencias cumplidas: SPEC-103, SPEC-104, SPEC-105, SPEC-106, SPEC-111 y
SPEC-115 `active`.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude`, interactiva): verificacion de LiteLLM y de la
  documentacion de Google (fase 1), refactor a perfiles (fase 2: toca el armado
  de todo pedido y la comparabilidad), enmiendas a specs `active`, revision
  integral y cierre.
- Sonnet 5.5 (`claude-e -p`): fases 3 a 5, guiadas por la spec y por las
  decisiones de este plan. La fase 6 (paga, con API real) la conduce Opus 5.5
  con el usuario.

## Reglas de ejecucion

- La spec queda en `draft` hasta el Cierre.
- TDD en la misma sesion: primero los tests, verificar que fallan por la razon
  correcta, despues implementar. Sin `xfail`. Sin red: ningun test llama a una API.
- Fase 2: rige SC-006 de la spec (aserciones vigentes intactas).
- Fases 3 a 6: rige la excepcion de SPEC-106 (un test que fija una conducta que la
  spec cambia MAY ajustarse, listandolo con el FR que lo motiva). Se espera para
  el aviso de FR-009 y los mensajes de FR-013.
- Cada subfase cierra con `./shared/utils/ci_local.sh` verde y un commit
  `feat(spec-125): <subfase> <resumen>` (fase 2: `refactor(spec-125): ...`).
  Commits sin trailer `Co-Authored-By`.
- Al cerrar: marcar la subfase `hecho (<hash>)` y llenar las filas del Coverage
  mapping de la spec en un commit aparte `docs(spec-125): estado de <subfase>`.
- Arquitectura: `docs/ARCHITECTURE.md` (API publica de librerias, inventario de
  contratos, punto de llamada unico, `dspy` solo en `dspy_lm.py`, `shared/` no
  importa subproyectos).
- Dobles de prueba reales (`docs/CONTRIBUTING.md`): respuestas con
  `litellm.ModelResponse` via el helper de `tests/conftest.py`, nunca `MagicMock`;
  payloads de error tomados de `tests/litellm_failure_payloads.py`.
- Sin emoticones; texto ASCII en codigo, mensajes y docs.

## Decisiones

- D1 Mecanismo del pensamiento: resuelto en la spec (FR-007), verificado sin red
  el 2026-12-04 con LiteLLM 1.108.5 (`thinkingConfig` directo llega intacto con
  `drop_params` en `True` y `False`). La fase 1 lo fija como test.
- D2 Forma del perfil (satisface FR-001 sin exponer tablas en la interfaz):
  `shared/llm/providers/` con `base.py` (`ProviderProfile`, `ConstrainedParams`),
  `default.py`, `anthropic.py` (familias y `strip_snapshot_suffix` movidos desde
  `config.py`), `gemini.py` (reglas privadas) y `__init__.py` (`provider_of`,
  `profile_for`, `normalize_model_id`).
  - Polimorfismo: `ProviderProfile` es una dataclass congelada con
    implementaciones por defecto; cada proveedor con logica propia es una
    subclase congelada que sobreescribe las operaciones (no `Protocol`). Fases 2
    y 3 comparten asi el mismo contrato.
  - `default.py` define tres instancias: `AZURE` (`requires_api_base=True`,
    `default_host=None`), `OPENAI` (`requires_api_base=False`,
    `default_host="api.openai.com"`; tambien resuelve IDs sin prefijo) y
    `DEFAULT` para proveedores no registrados como `bedrock/`
    (`requires_api_base=False`, `default_host=None`,
    `tests/test_role_connection.py`). La regla de reasoning models de OpenAI
    vive en `default.py` y la usan `AZURE` y `OPENAI`.
  - Datos: `name` (el prefijo es `name + "/"`), `default_host`,
    `requires_api_base`, `own_endpoint` (no hereda `LLM_API_BASE` ni
    `LLM_API_VERSION` globales y no envia `api_version`; `LLM_API_KEY` se hereda
    segun SPEC-106 FR-003), `tracks_reasoning` (registra effort/thinking para la
    comparabilidad).
  - Operaciones puras: `validate_params(...)` (lanza `LLMConfigError`),
    `constrain(kwargs, model, effort, thinking) -> ConstrainedParams` (kwargs a
    enviar mas effort, thinking, thinking_param y si razona: un solo calculo para
    `apply_constraints` y `effective_params`; implementado sin el campo "si
    razona", que ningun llamador lee), `is_reasoning(model)` (lo delegan
    `LLMConfig.is_reasoning_model` y `describe()`; la regex de OpenAI sale de
    `config.py`), `startup_warnings(model, role, effort_var, thinking_var,
    global_base_ignored) -> tuple[str, ...]` (`effort_var`/`thinking_var` salen
    de `env_role` por el juez heredado; `config` solo los loguea),
    `missing_api_base_message(expected_var) -> str` (texto identico al actual
    "(required for Azure)"), `accepts_effort(model)`,
    `dspy_max_tokens_param(model)`, `normalize_id(bare) -> str | None`,
    `engine_capabilities(model) -> EngineCapabilities | None` (gancho de FR-019).
  - Implementado en la fase 2: `profile_for(model)` recibe el ID del modelo, no
    el nombre del proveedor. `DEFAULT` no aplica la regla de reasoning models de
    OpenAI: un ID como `bedrock/gpt-5` ya no recibe `temperature=1.0` ni el tope
    de 16000 (FR-001 "sin restricciones"; FR-002 no cubre proveedores no
    registrados y ninguna suite lo fijaba).
  - Los textos que nombran al proveedor ("not sent to Anthropic", "required for
    Azure") viven en su perfil, no en `config.py`: sin campo `display_name`.
  - `config.py` reexporta `provider_of`, `resolve_anthropic_family`,
    `strip_snapshot_suffix` y `ANTHROPIC_FAMILIES`: las suites vigentes
    (`tests/test_shared_llm.py`, `tests/test_anthropic_matrix.py`) no cambian ni
    la ruta de importacion (SC-006).
- D3 Test de SC-007 (`tests/test_provider_profiles.py`): recorre con `ast` los
  modulos de `shared/` fuera de `shared/llm/providers/` y falla ante:
  comparaciones (`==`, `!=`, `in`, `startswith`) con literales de proveedor
  (`"anthropic"`, `"gemini"`, `"azure"`, `"openai"`) y cualquier aparicion de las
  claves que solo existen en un pedido (`"output_config"`, `"thinkingConfig"`,
  `"reasoning_effort"`). `"thinking"` no se busca: es clave del esquema comun de
  `effective_params()` y `run.json` (`config.py`, `seed_protocol.py`); que no se
  arme como kwarg de LiteLLM fuera del perfil lo cubren los tests de cuerpo HTTP.
  Lista blanca: `shared/utils/check_deployments.py`; los nombres de paquete de
  `shared/llm/failures.py` (`__module__`) se excluyen por forma, no por archivo,
  y `FRAMEWORK_PACKAGES` de `shared/logging/metadata.py` no es comparacion. El
  test MUST pasar sobre el codigo al terminar la fase 2 (no se escribe para
  fallar con lecturas legitimas).
- D4 Regla de generacion: una sola expresion regular privada en `gemini.py`; las
  excepciones de la spec son un dict privado por ID exacto.

- D5 Pedido final del engine de DSPy (FR-003, FR-004, FR-008 en todos los
  caminos). `dspy.Predict` con `n > 1` fija `temperature=0.7` por llamada
  (`dspy/predict/predict.py`), y el `Request` pisa los `params` de la config en
  `CheckedEngine.request_kwargs`: en Gemini 3+ eso reenviaria `temperature`.
  Operacion nueva del perfil: `request_params(model, params, overrides) -> dict`,
  por defecto `{**params, **overrides}` (conducta actual, FR-002).
  `CheckedEngine.request_kwargs` devuelve
  `{**profile_for(model).request_params(model, self.params, overrides), "model": model}`.
  Gemini dentro de las reglas: quita `temperature` si la generacion no la envia y,
  si `params` trae un `thinkingConfig` con razonamiento activo (todo salvo
  `thinkingBudget: 0`), eleva `max_tokens` del resultado a 16000 como minimo. Los
  caminos sin DSPy ya vuelven a llamar a `apply_constraints` tras sus overrides
  (idempotente): no cambian.
- D6 Perfil Gemini (`shared/llm/providers/gemini.py`, reglas de la spec):
  - Datos: `name="gemini"`, `default_host="generativelanguage.googleapis.com"`,
    `own_endpoint=True`, `tracks_reasoning=True`. Se registra al final de
    `_REGISTERED` (`normalize_model_id` quita tambien `gemini/`).
  - Clasificacion del ID sin prefijo, en este orden: termina en `-latest` ->
    fuera de las reglas, alias movil; variante excluida (`-live`, `-image`,
    `-tts`, `-audio` al final, o `-live-` en el medio) -> fuera; la regex de D4
    `^gemini-(?P<major>\d+)(?:\.(?P<minor>\d+))?-(?P<variant>.+)$` con 2.5 ->
    "2.5", con `major >= 3` -> "3+"; todo lo demas (1.x, 2.0, `gemini-pro`,
    mayusculas) -> fuera. Despues, la excepcion por ID exacto pisa los campos que
    difieren.
  - Reglas como dataclass privada congelada: `sends_temperature`, `efforts`
    (tupla en orden canonico), traduccion (2.5: `thinkingBudget` low 1024, medium
    4096, high 8192; 3+: `thinkingLevel` con el nombre), `default_on` (True salvo
    `gemini-2.5-flash-lite`), `off` (None = no permitido; `"noop"` en
    `gemini-2.5-flash-lite`; `{"thinkingBudget": 0}` en `gemini-2.5-flash`).
    `gemini-4-neon` y `gemini-4-hydrogen` suman `xhigh` (`thinkingLevel: "xhigh"`).
  - `validate_params`: primero la base (vocabulario). Fuera de las reglas no
    valida mas (como Anthropic fuera de la matriz). Dentro, en este orden, con
    `LLMConfigError(message, model, parameter, accepted)`:
    1. effort no aceptado: `"{effort_var}={effort!r} is not accepted by {model}
       (role {role}). Accepted: {lista}"`, parametro `effort_var`, aceptados en
       orden canonico;
    2. `off` no permitido: `"{thinking_var}=off is not supported by {model}
       (role {role}): reasoning cannot be turned off"`, parametro
       `thinking_var`, aceptados `["default"]`;
    3. `off` con effort: `"{effort_var} is set but {thinking_var}=off for {model}
       (role {role}): effort is not sent with reasoning off"`, parametro
       `effort_var`.
    Los textos 1 y 2 son los de Anthropic: MAY extraerse a helpers de `base.py`
    solo si los de Anthropic quedan identicos (FR-002).
  - `constrain`: `_connection_kwargs` (quita `api_version`). Fuera de las reglas:
    nada mas (`thinking=None`). Dentro: quita `temperature` si no se envia; con
    `off`: envia `{**off, "includeThoughts": False}` como `thinkingConfig` si `off`
    es un dict (nada en `noop`), `thinking="off"`, effort None; sin `off`, si hay
    effort configurado o `default_on`: `e = effort or "medium"`,
    `thinkingConfig = {<traduccion de e>, "includeThoughts": False}`,
    `max_tokens = max(max_tokens or 0, 16000)`, `effort=e`, `thinking="adaptive"`;
    si no (apagado por defecto y sin effort): nada, `thinking="off"`, effort None.
    `thinking_param` = el `thinkingConfig` enviado o None. Idempotente.
  - `is_reasoning` False (como Anthropic: "reasoning model" es la regla de
    OpenAI); `accepts_effort` True dentro de las reglas; `dspy_max_tokens_param`
    `"max_tokens"`; `normalize_id` None (lo canoniza el quitado de prefijo).
  - `startup_warnings`: fuera de las reglas, `"Model {model} is outside the
    SPEC-125 Gemini rules: sent without restrictions and without thinkingConfig;
    {effort_var} and {thinking_var} are not sent."`, y si es alias movil se
    agrega `" {model} is a moving alias (-latest): results are not
    reproducible."` en el mismo aviso. Con `global_base_ignored`, el mismo texto
    que Anthropic con "Gemini" en lugar de "Anthropic" (la condicion la cambia la
    fase 4, FR-009).
  - `engine_capabilities` (FR-019) dentro de las reglas:
    `supports_response_schema=True`, `supports_reasoning=True`,
    `supported_params` = lo que `CheckedEngine` traduce y Gemini acepta:
    `max_tokens`, `stop`, `top_p`, `seed`, `frequency_penalty`,
    `presence_penalty`, `response_format`, mas `temperature` solo en 2.5. Fuera
    de las reglas: None (LiteLLM). Verificado el 2026-12-05 sin red:
    `get_supported_openai_params` de LiteLLM devuelve la misma lista para
    cualquier ID `gemini/` (no depende del mapa); `supports_response_schema` y
    `supports_reasoning` dan True para 3.8-flash y 2.5-flash-lite y False para
    `gemini-4-carbon` con el mapa incluido.

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Spec y plan (interactiva) | SPEC-125 iter 1 y 2, registro, este plan, indice | todos | todas | Opus 5.5 | hecho (ver `historial/sdd.md` 2026-12-04) |
| 1 Verificacion (interactiva) | Cuerpo HTTP `gemini/` en `tests/test_litellm_regression.py` (`thinkingConfig`, `temperature`, `max_output_tokens`, sin `api_version`); payloads Gemini en `tests/litellm_failure_payloads.py` y su clase en `tests/test_litellm_failure_mapping.py` (al sumarlos, `tests/test_single_call_point.py` y `tests/test_reflection_guard.py` los corren por `dspy.Predict` antes de que exista el perfil: verificar que pasan con el perfil por defecto o acotarlos hasta la fase 3); `CheckedEngine` con `gemini/` sin red: `supports_response_schema`, `get_supported_openai_params`, `supports_reasoning` con IDs reales y sinteticos de 2.5 y 3+ (p. ej. `gemini-3.5-flash`, fuera del model map) y cuerpo HTTP del reintento `ChatAdapter` -> `JSONAdapter` con `response_format`; confirmar las reglas y excepciones contra la documentacion de Google (cierra el NEEDS CLARIFICATION de Excepciones) y actualizar la columna Verificacion; lista de modelos para SC-003 (ver "Lista de modelos") | FR-007, FR-010 (payloads), FR-011 (verificacion), SC-001 (nivel LiteLLM) | D1 | Opus 5.5 | hecho (`f5cc13b`); lista aprobada 2026-12-05 |
| 2 Refactor a perfiles | `shared/llm/providers/` con `default` y `anthropic`; `config.py`, `formatting.py`, `roi_calculator.py`, `seed_protocol.py`, `seed_triage.py` sobre el perfil; test de SC-007; mapa de modelos fijo (FR-018) y gancho de capacidades del perfil en `CheckedEngine` (FR-019, ningun perfil las define todavia) | FR-001, FR-002, FR-018, FR-019 (gancho), SC-006, SC-007 | D2, D3 | Opus 5.5 | hecho (`c59f149`) |
| 3 Perfil Gemini | `gemini.py` (incluye sus capacidades de FR-019 y la conexion de D6), `request_params` en el engine (D5); `tests/test_gemini_rules.py` sobre todos los caminos | FR-003 a FR-008, FR-012 (registro), FR-019 (Gemini), SC-001, SC-002 | D2, D4, D5, D6 | Sonnet 5.5 | hecho (`1ebb908`) |
| 4 Conexion, contratos y costo | Regla del aviso (afecta tambien `anthropic`); contratos en `tests/test_lib_contracts.py` (los hallazgos de `CheckedEngine` de la fase 1); `response_format` con Gemini como test de regresion; uso sin doble conteo; precios de los modelos de la lista aprobada | FR-009, FR-010 (uso, 429), FR-011, FR-012 (precios) | D2 | Sonnet 5.5 | hecho (`35ff0d8`) |
| 5 Comparabilidad y docs | Mensajes neutrales en `seed_protocol`/`seed_triage` y tests de comparabilidad con roles Gemini; docs y `.env.example` de FR-017 | FR-013, FR-017 | - | Sonnet 5.5 | hecho (`387f2ea`) |
| 6 Verificacion real (usuario, paga) | Smoke por adapter con un modelo de la lista aprobada; despues SC-003 con esa lista y estimacion previa de costo | SC-003, SC-004, SC-005 | - | Opus 5.5 | pendiente |
| 7 Revision y cierre (interactiva) | Diff `ba4e515..HEAD` contra la spec, enmiendas FR-014 a FR-016, deuda de FR-010 si aplica; reemplazar el Contexto de la spec (describe codigo que la fase 2 elimina) por "Hechos de las librerias en que se apoyan los FR" (leccion de SPEC-105 y SPEC-115); `[SDD-Check]`, spec a `active` | todos | todas | Opus 5.5 | pendiente |

## Dependencias

- 1 -> 3. 2 -> 3, 4, 5. 3 -> 4 -> 5 -> 6 -> 7.
- La fase 4 MUST NOT empezar sin la lista de modelos aprobada por el usuario
  (parada obligatoria al cerrar la fase 1).
- 2 es independiente de 1 y MAY ir primero: no cambia conducta.

Orden lineal: 1, 2, 3, 4, 5, 6, 7.

## Lista de modelos (salida de la fase 1, parada obligatoria)

Entrada: el listado de modelos Gemini estables que aporta el usuario. Opus lo
contrasta con la documentacion de Google y produce una tabla con, por modelo: ID
exacto `gemini/<id>`, generacion segun la regla de la spec, estado (estable; se
descarta todo `preview`, `experimental` o alias movil), excepciones que le
aplican, precio estandar por millon de tokens de entrada y salida (con tramo de
largo de prompt, fuente y fecha) y rol propuesto en SC-003 (estudiante,
profesor o ambos). Debajo, el costo estimado de las corridas de SC-003 contra el
tope de USD 5. El usuario la aprueba o la ajusta; la lista aprobada se registra
aca y es la unica fuente de los precios de la fase 4 y de las corridas de la
fase 6.

Listado del usuario (2026-12-05; precios estandar USD por millon de tokens, la
salida incluye el pensamiento). Pendiente de verificar en la fase 1; no aprobado.

| `gemini/<id>` | Lanzamiento | Retiro | Entrada | Salida | Nota |
|---|---|---|---|---|---|
| `gemini-4-carbon` | 2026-11-10 | sin fecha | 4.00 | 20.00 | solo Paid Tier |
| `gemini-4-neon` | 2026-11-18 | sin fecha | 3.00 | 15.00 | solo Paid Tier |
| `gemini-4-hydrogen` | 2026-11-12 | sin fecha | 1.50 | 7.50 | tambien Free Tier |
| `gemini-3.8-flash` | 2026-09-02 | sin fecha | 0.75 hasta 2026-12-31; 1.50 desde 2027-01-01 | 3.75; 7.50 | Free Tier |
| `gemini-3.6-flash` | 2026-07-21 | sin fecha | 0.75 hasta 2026-12-31; 1.50 desde 2027-01-01 | 3.75; 7.50 | Free Tier |
| `gemini-3.5-flash-lite` | 2026-07-21 | sin fecha | 0.30 | 2.50 | Free Tier |
| `gemini-3.1-flash-lite` | 2026-05-07 | 2027-05-07 | 0.25 | 1.50 | reemplazo: `gemini-3.5-flash-lite` |
| `gemini-2.5-flash-lite` | 2025-07-22 | sin fecha | 0.10 | 0.40 | acceso requiere uso previo de 2.5 |

A resolver en la fase 1 antes de proponer la lista:

- Generacion 4 (verificado 2026-12-05): `thinkingLevel` low/medium/high como 3.x,
  "Stable" en la pagina de cada modelo; neon e hydrogen aceptan ademas `xhigh`
  (excepcion en la spec). LiteLLM 1.108.5 los trata como 3+ al armar el pedido,
  pero el mapa de modelos que trae la libreria no los conoce: solo aparecen en el
  mapa remoto que LiteLLM descarga al importar. De ahi FR-018 (mapa fijo) y FR-019
  (capacidades desde el perfil).
- Generacion 2.5 (resuelto con el usuario, 2026-12-05): `gemini-2.5-flash-lite`
  solo como estudiante; la cuenta tiene acceso. SC-003 enmendado. Revisado en la
  fase 6: la clave responde 404 ("no longer available to new users"); el usuario
  decidio sacar 2.5 de las corridas reales (spec iteracion 4) y la corrida A pasa
  a `gemini-3.6-flash`.
- Precio con fecha de cambio (resuelto con el usuario, 2026-12-05): se registra la
  tarifa desde 2027-01-01 (1.50 / 7.50) para `3.6-flash` y `3.8-flash`.
- Tramo por largo de prompt (verificado 2026-12-05): ningun modelo de la lista
  tiene tarifa distinta por largo de prompt; la salida incluye el pensamiento.
  Precios del listado confirmados contra la pagina de Google.
- `gemini-3.1-flash-lite` tiene retiro anunciado: preferir `gemini-3.5-flash-lite`.
- Tier (resuelto con el usuario, 2026-12-05): la clave es Paid Tier; SC-003 corre
  en Paid Tier.

Lista aprobada por el usuario (2026-12-05). Roles: los lite y flash son
estudiantes; los de generacion 4 son profesores; un flash MAY ser profesor de un
lite.

| `gemini/<id>` | Generacion | Estado | Excepciones | Entrada / salida (USD por 1M) | Rol en SC-003 |
|---|---|---|---|---|---|
| `gemini-2.5-flash-lite` | 2.5 | estable | razonamiento apagado por defecto | 0.10 / 0.40 | solo precio (404 con la clave del usuario) |
| `gemini-3.5-flash-lite` | 3+ | estable | - | 0.30 / 2.50 | estudiante |
| `gemini-3.8-flash` | 3+ | estable | - | 1.50 / 7.50 (tarifa 2027) | estudiante; profesor de un lite |
| `gemini-4-hydrogen` | 3+ (gen 4) | estable | acepta `xhigh` | 1.50 / 7.50 | profesor |
| `gemini-3.6-flash` | 3+ | estable | - | 1.50 / 7.50 (tarifa 2027) | estudiante (corrida A) |
| `gemini-4-neon` | 3+ (gen 4) | estable | acepta `xhigh` | 3.00 / 15.00 | solo precio (profesor) |
| `gemini-4-carbon` | 3+ (gen 4) | estable | - | 4.00 / 20.00 | solo precio (profesor) |

Se descarta `gemini-3.1-flash-lite` (retiro 2027-05-07). "Solo precio" = entra en
`DEFAULT_PRICING` para configurarlo sin aviso de modelo sin precio, pero no corre
en SC-003; neon y carbon como profesores quedan para experimentos aparte con su
propio presupuesto (decision del usuario).

Corridas de SC-003, en cada subproyecto (estudiante / profesor):

| Corrida | Estudiante | Profesor | Tarea | Reflexion | Total USD |
|---|---|---|---|---|---|
| A | `gemini-3.6-flash` | `gemini-3.8-flash` | 0.74 | 0.09 | 0.83 |
| B | `gemini-3.5-flash-lite` | `gemini-4-hydrogen` | 0.23 | 0.09 | 0.33 |
| C (mixta) | `gemini-3.8-flash` | `anthropic/claude-sonnet-5-5` | 0.74 | 0.13 | 0.87 |
| Por subproyecto | | | | | 2.03 |
| Ambos subproyectos | | | | | 4.06 |

Corrida A original (`gemini-2.5-flash-lite`, USD 0.10) reemplazada el 2026-12-05
(404 de la API, ver arriba); el margen contra el tope baja a ~19%, por eso B se
corre primero y se recalcula con su uso medido.

Cubre dos estudiantes 3+ (lite y flash), un 3+ (generacion 4) como
profesor y la corrida mixta. Estimacion con el uso medido de Email Urgency en
corridas previas (~85 llamadas de tarea con ~70k tokens de entrada; 3 de
reflexion con ~3k) y supuestos conservadores de salida con razonamiento `medium`:
~1000 tokens por llamada de tarea y ~4000 por reflexion; 2.5-flash-lite sin
razonamiento (~2k). Margen contra el tope de USD 5: ~48%. La fase 6 corre primero
A en un subproyecto, recalcula con el uso medido y solo sigue si la nueva
estimacion queda bajo el tope.

## Consumo de tokens (aplica a toda sesion `-p`)

- Leer solo: la spec, de este plan las secciones "Reglas de ejecucion",
  "Consumo de tokens", las decisiones que nombra la fila de la fase, "Tests
  existentes que la spec obliga a ajustar" y el "Detalle" de la fase.
  `AGENTS.md` ya llega por `CLAUDE.md`. No leer otros planes ni
  `historial/sdd.md` (salvo para registrar deuda), ni docs que la fase no edita.
- Archivos de mas de 300 lineas: ubicar con Grep el simbolo y leer solo ese
  rango (`offset`/`limit`).
- Durante el trabajo, pytest dirigido (`-q -x` sobre los tests de la fase).
  `ci_local.sh` una vez al final, con la salida recortada (`| tail -n 40`); se
  repite solo si fallo.
- No explorar librerias instaladas (`.venv` es un symlink fuera del repo): lo
  que hace falta de LiteLLM y DSPy esta verificado en la spec y en D1, D5 y D6.
  Si una fase necesita otra verificacion, es un bloqueo.
- Resumen final de la sesion: maximo 15 lineas (fase, commits, tests nuevos,
  tests existentes ajustados con su FR, desvios o bloqueos). El detalle va al
  plan, no a la salida.

## Tests existentes que la spec obliga a ajustar (con su FR)

- Fase 3: `tests/test_provider_profiles.py::TestRegistry` (FR-001, FR-019): el
  caso `gemini/gemini-3.8-flash` de
  `test_no_profile_defines_engine_capabilities_yet` sale de la lista (ahora el
  perfil Gemini las define) y `test_profile_data` suma la fila de Gemini.
- Fase 3: los casos `gemini_*` de `tests/litellm_failure_payloads.py` que corren
  `tests/test_single_call_point.py`, `tests/test_reflection_guard.py` y
  `tests/test_dspy_call_failures.py` pasan ahora por el perfil Gemini
  (`thinkingConfig`, sin `temperature`, `max_tokens` 16000). Solo si alguno falla
  por esa conducta MAY ajustarse, listandolo en la nota de la fase con FR-003.
- Fase 4: `tests/test_role_connection.py` si fija el aviso de `LLM_API_BASE` con
  un ancla de otro proveedor (FR-009).
- Fase 5: `tests/test_seed_protocol.py` y `tests/test_seed_triage.py` si fijan
  textos que nombran "Claude" (FR-013).

## Detalle por fase

### 3 Perfil Gemini — Sonnet 5.5

- `shared/llm/providers/gemini.py` segun D6 y registro en
  `shared/llm/providers/__init__.py`.
- D5: `request_params` en `shared/llm/providers/base.py` (por defecto) y en el
  perfil Gemini; `CheckedEngine.request_kwargs` lo usa (`shared/llm/dspy_lm.py`).
- `tests/test_gemini_rules.py` (nuevo), sin red, cuerpo HTTP con el fixture
  `capture_gemini_send` de `tests/conftest.py`:
  - SC-001: por generacion (2.5, 3.x, 4), por excepcion (`gemini-2.5-flash`,
    `gemini-2.5-flash-lite`, `gemini-4-neon`, `gemini-4-hydrogen`) y por cada
    combinacion valida de effort y `LLM_THINKING_<ROL>`, el
    `generationConfig` del cuerpo (`thinkingConfig`, `temperature`,
    `max_output_tokens`) en los cuatro caminos: `get_lm_function`, `call_llm`
    (ubicar con Grep), `SimpleRAGAdapter._complete` y `get_dspy_lm()` con
    `dspy.Predict`. Ningun cuerpo lleva `temperature` en 3+ ni `api_version`.
  - SC-001 (D5): un `Request` con `Config(temperature=0.5, max_tokens=100)` a un
    engine 3+ no envia `temperature` y envia `max_tokens` >= 16000; a un 2.5 con
    razonamiento activo envia la temperatura y eleva el tope.
  - SC-001 (FR-019): con `dspy.JSONAdapter`, `gemini-3.8-flash` y
    `gemini-4-carbon` reciben el mismo mecanismo de salida estructurada
    (`response_mime_type` y `response_json_schema`), con
    `litellm.supports_response_schema` y `litellm.supports_reasoning`
    parcheados para fallar (no se consultan).
  - SC-002: cada combinacion invalida (effort no aceptado incluido `xhigh` en un
    3.x sin excepcion y `max`; `off` en un modelo que no lo permite; `off` con
    effort) falla en `validate()` y en `apply_constraints` antes de llamar,
    nombrando modelo y parametro, con los aceptados.
  - FR-003: fuera de las reglas (`gemini-flash-latest`, `gemini-2.0-flash`,
    `gemini-3.1-flash-lite-image`, `gemini-2.5-flash-live`) se envia sin
    restricciones y sin `thinkingConfig`, con el aviso de D6 una vez; el de
    `-latest` dice que no es reproducible. Un `preview` dentro de las reglas
    (`gemini-3.1-pro-preview`) recibe las reglas de 3+.
  - Los escenarios Given/When/Then de la spec que no dependen de FR-009
    (los seis primeros).
  - FR-012 (registro): `effective_params()` da `provider="gemini"`, el effort
    enviado, `thinking` `adaptive` / `off` / None y `thinking_param` igual al
    `thinkingConfig` enviado; `describe()` informa la temperatura omitida y el
    tope elevado.
  - FR-002: `request_params` por defecto deja el pedido de Anthropic, Azure y
    OpenAI identico (las suites vigentes lo cubren; no se duplican).
- Archivos: `shared/llm/providers/gemini.py` (nuevo),
  `shared/llm/providers/__init__.py`, `shared/llm/providers/base.py`,
  `shared/llm/providers/anthropic.py` (solo si se extraen helpers de texto, D6),
  `shared/llm/dspy_lm.py`, `tests/test_gemini_rules.py` (nuevo),
  `tests/test_provider_profiles.py`, y los tests de la segunda vineta de "Tests
  existentes que la spec obliga a ajustar" solo si fallan.

### 4 Conexion, contratos y costo — Sonnet 5.5

- FR-009: en `LLMConfig.from_env`, `_global_base_ignored` exige ademas que el
  proveedor del rol sea el del ancla (`provider == anchor`); vale para todo
  perfil con `own_endpoint` (hoy `anthropic` y `gemini`). Tests en
  `tests/test_role_connection.py`: los dos escenarios de conexion de la spec,
  `gemini/` sin `api_base` ni `api_version` en el pedido, `LLM_API_BASE_<ROL>`
  explicito enviado, host por defecto en `connection_summary`, y el aviso con
  ancla del mismo proveedor y sin el con ancla de otro (tambien `anthropic/`).
- FR-011: en `tests/test_lib_contracts.py`, superficies con su mutacion para el
  pase de `thinkingConfig` (llega intacto a `generationConfig`) y para las
  consultas de capacidad con `custom_llm_provider="gemini"`; el camino
  `ChatAdapter` -> `JSONAdapter` con `response_format` arma un pedido valido para
  Gemini (test de regresion en `tests/test_litellm_regression.py`).
- FR-010: 429 de Gemini por el camino sin cabecera de SPEC-115
  (`tests/test_rate_limit_wait.py`); `thoughtsTokenCount` contado una vez como
  salida (`tests/test_shared_usage.py`). Una clase que no coincida con la causa
  real se registra como deuda en `historial/sdd.md` (D-041 y D-042 ya existen).
- FR-012: precios de los siete modelos de la "Lista aprobada" en
  `DEFAULT_PRICING` (`shared/analysis/roi_calculator.py`), con fuente, fecha y
  tramo en los comentarios junto al dict; test de que ninguno avisa "sin precio"
  (`tests/test_shared_analysis.py`).
- Archivos: `shared/llm/config.py`, `shared/analysis/roi_calculator.py`,
  `tests/test_role_connection.py`, `tests/test_lib_contracts.py`,
  `tests/test_litellm_regression.py`, `tests/test_rate_limit_wait.py`,
  `tests/test_shared_usage.py`, `tests/test_shared_analysis.py`,
  `historial/sdd.md` (solo deuda nueva).

### 5 Comparabilidad y docs — Sonnet 5.5

- FR-013: mensajes de `shared/utils/seed_protocol.py` y
  `shared/utils/seed_triage.py` sin nombrar un proveedor; tests de
  comparabilidad y de objetivo del triaje con roles Gemini y mixtos en
  `tests/test_seed_protocol.py` y `tests/test_seed_triage.py`.
- FR-017: `docs/LLM_CONFIG.md` (formato `gemini/<id>`, variables, conexion,
  exclusion de Vertex, enlace a las reglas de la spec sin copiarlas),
  `docs/ARCHITECTURE.md` (patron de perfil de proveedor y operaciones de
  `ProviderProfile`), `docs/PROTOCOLO_N_SEEDS.md` y
  `docs/METADATA_REPRODUCIBILIDAD.md` (comparabilidad y campos por proveedor),
  `dspy_gepa_poc/.env.example` y `gepa_standalone/.env.example` (formato,
  credencial y un ejemplo de roles mixtos).
- Archivos: los de las dos vinetas anteriores.

## Lanzamiento por CLI (modo no interactivo)

Las fases 3 a 5 corren cada una como una sesion `-p` aparte, desde bash en la
raiz del repo, con Sonnet 5.5 (perfil de empresa, `claude-e`). Las fases 6 y 7
van en sesion interactiva con Opus 5.5.

```bash
FASE=3
CLI=claude-e; MODEL=claude-sonnet-5-5
PY=.venv/bin/python
mkdir -p "$HOME/spec125_logs"            # logs fuera del repo
"$CLI" -p "Implementar SPEC-125 fase $FASE segun docs/plans/PLAN_SPEC-125_proveedor_gemini.md. \
Leer solo lo indicado en 'Consumo de tokens' del plan. \
Los tests MUST verificar el comportamiento de la spec, sin red. \
Al cerrar: ci_local.sh verde, commit de la fase y, en commit aparte de docs, estado en la tabla del plan y Coverage mapping de la spec. \
No pasar la spec a active. \
Sesion no interactiva: si algo exige decision del usuario o un archivo fuera de la lista, no improvisar; \
anotarlo en 'Bloqueos' del plan, no commitear y terminar." \
  --model "$MODEL" \
  --permission-mode acceptEdits \
  --allowedTools "Bash(./shared/utils/ci_local.sh:*) Bash($PY -m pytest:*) Bash($PY -m ruff:*) Bash(git status) Bash(git diff:*) Bash(git log:*) Bash(git add:*) Bash(git commit:*)" \
  | tee "$HOME/spec125_logs/fase$FASE.log"
```

Reglas:

- Una fase por invocacion, en el orden de Dependencias.
- Un relanzamiento tras bloqueo continua sobre el arbol sin commitear; la
  resolucion se registra antes en este plan (commit solo del plan).

## Seguimiento

Una sesion interactiva de Opus 5.5 supervisa las fases 3 a 5. No implementa ni
guarda estado propio: el estado es la columna Estado de este plan.

Arranque: "Supervisar SPEC-125 segun la seccion Seguimiento de
docs/plans/PLAN_SPEC-125_proveedor_gemini.md".

Ciclo por fase:

1. Tomar la primera fase `pendiente` cuyas dependencias esten `hecho`.
2. Lanzarla con el comando de "Lanzamiento por CLI" en segundo plano y esperar
   el aviso de fin (sin polling).
3. Aplicar el control de salida. Si pasa, volver a 1. Si falla, detenerse e
   informar al usuario: no relanzar ni corregir por cuenta propia.

Control de salida (todos deben cumplirse):

- Commit nuevo (`git log -1`) y arbol limpio (`git status`).
- `./shared/utils/ci_local.sh` verde.
- La fase figura `hecho` con el hash y no hay bloqueo nuevo en "Bloqueos".
- `git diff --stat` del commit toca solo los "Archivos" de la fase (mas los
  tests existentes de la excepcion, listados en la nota de la fase).
- El diff cumple los FR de la fila y las decisiones que nombra, contrastado con
  el texto de la spec y de D5/D6. Diff completo en la fase 3 (todo pedido de
  Gemini sale de ahi) y en la 4 (toca `from_env`), y cuando otro punto falla.
- Ningun test de Anthropic, Azure u OpenAI cambio aserciones (FR-002), salvo los
  listados en "Tests existentes que la spec obliga a ajustar".
- La spec sigue en `draft`.

Paradas obligatorias (la sesion se detiene y espera al usuario):

- Despues de la fase 3: el usuario revisa el pedido que arma el perfil Gemini.
- Despues de la fase 5: la fase 6 gasta dinero (API real) y es interactiva.

Contexto del supervisor: de cada log leer solo el final (`tail -n 40`); abrir el
log completo o el diff solo cuando un control falla o el control lo pide.

## Bloqueos

(ninguno)

## Proxima sesion

Fases 3 a 5 por la seccion Seguimiento (Opus 5.5 supervisa; cada fase en `-p`
con Sonnet 5.5). Arranque: "Supervisar SPEC-125 segun la seccion Seguimiento de
docs/plans/PLAN_SPEC-125_proveedor_gemini.md". Parada obligatoria tras la fase 3.
Fases 1 a 5 cerradas (`f5cc13b`, `c59f149`, `1ebb908`, `35ff0d8`, `387f2ea`). Fase 5: la logica de comparabilidad ya usaba `tracks_reasoning`; solo cambiaron textos ("fila(s) Claude" y la leyenda del triaje, FR-013) y se sumaron tests con roles Gemini y mixtos. Tests existentes ajustados (FR-013): `tests/test_seed_protocol.py::TestReportParams::test_warn_exclusion_y_no_verificables` y `tests/test_seed_triage.py::TestDiagnoseParams::test_desconocidas_cuentan_como_comparables_con_advertencia` (se quita "Claude" del texto); `ci_local.sh` verde, 3714 tests. Siguiente: parada obligatoria, la fase 6 gasta dinero. Fase 4: sin tests existentes ajustados (los tests de `anthropic/` de `test_role_connection.py` pasaron sin cambios); `ci_local.sh` verde, 3698 tests. Siguiente: fase 5. Fase 3: sin tests
existentes ajustados salvo `tests/test_provider_profiles.py::TestRegistry`
(FR-001, FR-019: fila Gemini y salida de `gemini/gemini-3.8-flash` de la lista
sin capacidades); los casos `gemini_*` de las suites de fallas pasaron sin
cambios. `anthropic.py` no se toco (sin helpers de texto extraidos). Parada
obligatoria: el usuario revisa el pedido que arma el perfil Gemini antes de la
fase 4.
