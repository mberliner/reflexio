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
    `apply_constraints` y `effective_params`), `is_reasoning(model)` (lo delegan
    `LLMConfig.is_reasoning_model` y `describe()`; la regex de OpenAI sale de
    `config.py`), `startup_warnings(model, role, effort_var, thinking_var,
    global_base_ignored) -> tuple[str, ...]` (`effort_var`/`thinking_var` salen
    de `env_role` por el juez heredado; `config` solo los loguea),
    `missing_api_base_message(expected_var) -> str` (texto identico al actual
    "(required for Azure)"), `accepts_effort(model)`,
    `dspy_max_tokens_param(model)`, `normalize_id(bare) -> str | None`.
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

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Spec y plan (interactiva) | SPEC-125 iter 1 y 2, registro, este plan, indice | todos | todas | Opus 5.5 | hecho (ver `historial/sdd.md` 2026-12-04) |
| 1 Verificacion (interactiva) | Cuerpo HTTP `gemini/` en `tests/test_litellm_regression.py` (`thinkingConfig`, `temperature`, `max_output_tokens`, sin `api_version`); payloads Gemini en `tests/litellm_failure_payloads.py` y su clase en `tests/test_litellm_failure_mapping.py` (al sumarlos, `tests/test_single_call_point.py` y `tests/test_reflection_guard.py` los corren por `dspy.Predict` antes de que exista el perfil: verificar que pasan con el perfil por defecto o acotarlos hasta la fase 3); `CheckedEngine` con `gemini/` sin red: `supports_response_schema`, `get_supported_openai_params`, `supports_reasoning` con IDs reales y sinteticos de 2.5 y 3+ (p. ej. `gemini-3.5-flash`, fuera del model map) y cuerpo HTTP del reintento `ChatAdapter` -> `JSONAdapter` con `response_format`; confirmar las reglas y excepciones contra la documentacion de Google (cierra el NEEDS CLARIFICATION de Excepciones) y actualizar la columna Verificacion; lista de modelos para SC-003 (ver "Lista de modelos") | FR-007, FR-010 (payloads), FR-011 (verificacion), SC-001 (nivel LiteLLM) | D1 | Opus 5.5 | pendiente |
| 2 Refactor a perfiles | `shared/llm/providers/` con `default` y `anthropic`; `config.py`, `formatting.py`, `roi_calculator.py`, `seed_protocol.py`, `seed_triage.py` sobre el perfil; test de SC-007 | FR-001, FR-002, SC-006, SC-007 | D2, D3 | Opus 5.5 | pendiente |
| 3 Perfil Gemini | `gemini.py`; `tests/test_gemini_rules.py` sobre todos los caminos | FR-003 a FR-008, FR-012 (registro), SC-001, SC-002 | D2, D4 | Sonnet 5.5 | pendiente |
| 4 Conexion, contratos y costo | Regla del aviso (afecta tambien `anthropic`); contratos en `tests/test_lib_contracts.py` (los hallazgos de `CheckedEngine` de la fase 1); `response_format` con Gemini como test de regresion; uso sin doble conteo; precios de los modelos de la lista aprobada | FR-009, FR-010 (uso, 429), FR-011, FR-012 (precios) | D2 | Sonnet 5.5 | pendiente |
| 5 Comparabilidad y docs | Mensajes neutrales en `seed_protocol`/`seed_triage` y tests de comparabilidad con roles Gemini; docs y `.env.example` de FR-017 | FR-013, FR-017 | - | Sonnet 5.5 | pendiente |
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

- Generacion 4: la regla de la spec la clasifica como "3+" (`N >= 3`), pero el
  Riesgo de la spec preve que una 4 cambie de mecanismo. Verificar contra la
  documentacion que `gemini-4-*` acepta `thinkingLevel` low/medium/high y omite
  `temperature`; si no, la spec suma una generacion o excepciones. Verificar
  tambien como trata LiteLLM 1.108.5 esos IDs (fuera de su model map) en
  `CheckedEngine` y en el costo.
- Generacion 2.5: el unico 2.5 es `gemini-2.5-flash-lite` (razonamiento apagado
  por defecto, excepcion de la spec). SC-003 pide un modelo por generacion como
  estudiante y profesor: confirmar con el usuario si flash-lite como profesor es
  aceptable o si SC-003 se relaja para 2.5; y que la cuenta tiene acceso.
- Precio con fecha de cambio (`3.6-flash`, `3.8-flash`): `DEFAULT_PRICING` tiene un
  precio por modelo. Decidir si se registra el vigente al correr SC-003 (y se
  actualiza el 2027-01-01) o el de 2027.
- Tramo por largo de prompt: el listado no lo indica; confirmarlo en la pagina de
  precios (FR-012 exige registrarlo).
- `gemini-3.1-flash-lite` tiene retiro anunciado: preferir `gemini-3.5-flash-lite`.
- Free Tier: limites de tasa mas bajos (429, D-040) y otras condiciones de uso de
  datos; las corridas de SC-003 SHOULD usar Paid Tier.

## Pendiente antes de la fase 3

La fase 3 es la primera en `-p`. Antes de lanzarla, Opus agrega a este plan,
con el formato de `PLAN_SPEC-115_limite_de_tasa_proveedor.md`: Detalle por
subfase (con la lista cerrada de Archivos de cada una, para el control de
salida), Consumo de tokens, Lanzamiento por CLI, Seguimiento (con paradas
obligatorias) y Proxima sesion. Las fases 1 y 2 son interactivas y no las
necesitan.

## Bloqueos

(ninguno)
