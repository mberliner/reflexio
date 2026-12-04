# Plan de implementacion — SPEC-125 proveedor Gemini

Fuente del plan de ejecucion de [[SPEC-125-proveedor-gemini]]. La spec define
que debe cumplirse (FR/SC, reglas de soporte, valores); este documento define en
que orden se implementa, con que modelo de agente, que decisiones de diseno ya
estan tomadas y en que estado esta cada subfase. No repite requisitos: si cambia
uno, se edita la spec y aca solo se ajusta la referencia.

Creado: 2026-12-04 (rev. 2026-12-04, spec iteracion 2). Base: `ba4e515`.
Dependencias cumplidas: SPEC-103, SPEC-104, SPEC-105, SPEC-106, SPEC-111 y
SPEC-115 `active`.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude`, interactiva): verificacion de LiteLLM y de la
  documentacion de Google (fase 1), refactor a perfiles (fase 2: toca el armado
  de todo pedido y la comparabilidad), enmiendas a specs `active`, revision
  integral y cierre.
- Sonnet 5.5 (`claude-e -p`): fases 3 a 6, guiadas por la spec y por las
  decisiones de este plan.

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
  contratos, punto de llamada unico, `dspy` solo en `dspy_lm.py`).

## Decisiones

- D1 Mecanismo del pensamiento: resuelto en la spec (FR-007), verificado sin red
  el 2026-12-04 con LiteLLM 1.108.5 (`thinkingConfig` directo llega intacto con
  `drop_params` en `True` y `False`). La fase 1 lo fija como test.
- D2 Forma del perfil (satisface FR-001 sin exponer tablas):
  `shared/llm/providers/` con `base.py` (`ProviderProfile`, dataclass congelada;
  `ConstrainedParams`), `default.py` (`AZURE`, `OPENAI` y el fallback sin
  prefijo, con la regla de reasoning models de OpenAI), `anthropic.py` (tabla
  privada movida desde `config.py`), `gemini.py` (reglas privadas) y
  `__init__.py` (`provider_of`, `profile_for`, `normalize_model_id`).
  - Datos: `name` (el prefijo es `name + "/"`), `default_host`,
    `requires_api_base`, `own_endpoint` (no hereda base ni version globales y no
    envia `api_version`), `tracks_reasoning` (registra effort/thinking para la
    comparabilidad).
  - Operaciones puras: `validate_params(...)` (lanza `LLMConfigError`),
    `constrain(kwargs, model, effort, thinking) -> ConstrainedParams` (kwargs a
    enviar mas effort, thinking, thinking_param y si razona: un solo calculo para
    `apply_constraints` y `effective_params`), `startup_warnings(...) -> tuple[str,
    ...]` (`config` solo los loguea), `accepts_effort(model)`,
    `dspy_max_tokens_param(model)`, `normalize_id(bare) -> str | None`.
  - `config.py` reexporta `provider_of` y `resolve_anthropic_family` para no
    romper importaciones (SC-006).
- D3 Test de SC-007 (`tests/test_provider_profiles.py`): recorre con `ast` los
  modulos de `shared/` fuera de `shared/llm/providers/` y falla ante
  comparaciones con literales de proveedor (`"anthropic"`, `"gemini"`, `"azure"`,
  `"openai"`) o subscripts/`get` con claves de pedido por proveedor. Lista blanca:
  `shared/utils/check_deployments.py`; los nombres de paquete de
  `shared/llm/failures.py` se excluyen por forma (`__module__`), no por archivo.
- D4 Regla de generacion: una sola expresion regular privada en `gemini.py`; las
  excepciones de la spec son un dict privado por ID exacto.

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Spec y plan (interactiva) | SPEC-125 iter 1 y 2, registro, este plan, indice | todos | todas | Opus 5.5 | hecho (ver `historial/sdd.md` 2026-12-04) |
| 1 Verificacion (interactiva) | Cuerpo HTTP `gemini/` en `tests/test_litellm_regression.py` (`thinkingConfig`, `temperature`, `max_output_tokens`, sin `api_version`); payloads Gemini en `tests/litellm_failure_payloads.py` y su clase en `tests/test_litellm_failure_mapping.py`; confirmar las reglas y excepciones contra la documentacion de Google y actualizar la columna Verificacion | FR-007, FR-010 (payloads), SC-001 (nivel LiteLLM) | D1 | Opus 5.5 | pendiente |
| 2 Refactor a perfiles | `shared/llm/providers/` con `default` y `anthropic`; `config.py`, `formatting.py`, `roi_calculator.py`, `seed_protocol.py`, `seed_triage.py` sobre el perfil; test de SC-007 | FR-001, FR-002, SC-006, SC-007 | D2, D3 | Opus 5.5 | pendiente |
| 3 Perfil Gemini | `gemini.py`; `tests/test_gemini_rules.py` sobre todos los caminos | FR-003 a FR-008, FR-012 (registro), SC-001, SC-002 | D2, D4 | Sonnet 5.5 | pendiente |
| 4 Conexion, contratos y costo | Regla del aviso (afecta tambien `anthropic`); contratos en `tests/test_lib_contracts.py`; `response_format` con Gemini; uso sin doble conteo; precios | FR-009, FR-010 (uso, 429), FR-011, FR-012 (precios) | D2 | Sonnet 5.5 | pendiente |
| 5 Comparabilidad y docs | Mensajes neutrales en `seed_protocol`/`seed_triage` y tests de comparabilidad con roles Gemini; docs de FR-017 | FR-013, FR-017 | - | Sonnet 5.5 | pendiente |
| 6 Verificacion real (usuario, paga) | Smoke por adapter con un modelo Gemini; despues SC-003 con estimacion previa de costo | SC-003, SC-004, SC-005 | - | Opus 5.5 | pendiente |
| 7 Revision y cierre (interactiva) | Diff `ba4e515..HEAD` contra la spec, enmiendas FR-014 a FR-016, deuda de FR-010 si aplica, `[SDD-Check]`, spec a `active` | todos | todas | Opus 5.5 | pendiente |

## Dependencias

- 1 -> 3. 2 -> 3, 4, 5. 3 -> 4 -> 5 -> 6 -> 7.
- 2 es independiente de 1 y MAY ir primero: no cambia conducta.

Orden lineal: 1, 2, 3, 4, 5, 6, 7.

## Bloqueos

(ninguno)
