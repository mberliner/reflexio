# SPEC-125-proveedor-gemini — Gemini como proveedor verificado sobre perfiles de proveedor

Estado: active
Iteracion: 7 (rev. 2026-12-24: tokens por llamada en `FR-020`; 2026-12-19: cierre enmienda modelos nombrados `_NAMED_MODELS` para `gemini-helium` y telemetria aditiva `FR-020`)
Depende de: [[SPEC-103-proveedor-anthropic]] (matriz de soporte y parametros efectivos), [[SPEC-104-fallas-tecnicas-justas]] (taxonomia de fallas), [[SPEC-105-punto-llamada-desacoplado]] (punto de llamada unico y contratos de libreria), [[SPEC-106-roles-intercambiables]] (conexion por rol)
Enmienda: [[SPEC-103-proveedor-anthropic]] FR-002, FR-007 y FR-011 (FR-014 de esta spec), [[SPEC-106-roles-intercambiables]] FR-003 (FR-015), [[SPEC-111-parametros-efectivos-registrados]] FR-002 a FR-006 y FR-008 (FR-016)
Relacionada con: [[SPEC-115-limite-de-tasa-proveedor]], [[SPEC-120-costo-real-por-resolucion]], [[SPEC-100-veredicto-senal-ruido]], docs/ARCHITECTURE.md, docs/configuracion/LLM_CONFIG.md
Plan de implementacion: specs/plans/PLAN_SPEC-125_proveedor_gemini.md

## User Story (prioridad)

Como persona que experimenta con DSPy y GEPA, quiero declarar un modelo Gemini
como estudiante, profesor o juez en cualquiera de los dos subproyectos solo
cambiando el `.env`, y combinarlo con roles de otros proveedores, para comparar
su rendimiento real contra los modelos actuales sin tocar codigo ni recibir
errores de la API. Para que el proximo proveedor no repita el trabajo, lo que hoy
es especifico de cada proveedor en `shared/` pasa a vivir en un perfil de
proveedor intercambiable.
Prioridad: P1 (FR-001, FR-002: refactor sin cambio de conducta) y P2 (resto).

## Hechos de las librerias en que se apoyan los FR

Verificados en LiteLLM 1.108.5 y dspy 3.5.0 sin red, sobre el cuerpo HTTP
interceptado (fase 1, 2026-12-05), y con la API real de Google AI Studio en las
corridas de SC-003 (fase 6, 2026-12-05).

- Pensamiento (FR-007). Un `thinkingConfig` pasado como parametro de la llamada
  llega intacto a `generationConfig.thinkingConfig`, con `drop_params` en `True`
  o en `False`, sin pasar por la deteccion de generacion de LiteLLM ni por sus
  globales: `{"thinkingBudget": 4096, "includeThoughts": false}` en 2.5,
  `{"thinkingLevel": "medium", "includeThoughts": false}` en 3+,
  `{"thinkingBudget": 0, "includeThoughts": false}` para apagar. La API real
  acepto `thinkingLevel: "medium"` en todos los modelos 3.x y 4 de SC-003.
- Alternativas descartadas (FR-007). `reasoning_effort` usa presupuestos de
  LiteLLM que el entorno puede sobreescribir, en 3+ traduce `disable`/`none` a
  `minimal`/`low` sin apagar, y pide resumenes de pensamiento por el global
  `litellm.gemini_include_thoughts_default = True`. `thinking={"type":
  "enabled"}` no fija `thinkingLevel` en 3+.
- Parametros (FR-004, FR-008, FR-009, FR-011). `temperature` se envia tal cual
  (en 3+ LiteLLM la marca como deprecada y recomienda `1.0`; en `gemini-helium`
  enviar `temperature=0.1` apago el pensamiento en API real `S1b`, 2026-12-19);
  `max_tokens` sale como `max_output_tokens`; `api_version` se descarta; la
  clave va en el header `x-goog-api-key`; `response_format` se traduce a
  `response_json_schema` en modelos con digito de generacion (`>= 2`), y para
  modelos nombrados sin digito como `gemini-helium` LiteLLM 1.108.5
  (`supports_response_json_schema`) envia `response_mime_type: application/json`
  e inyecta el esquema en `contents` (D-049).
- Pedido de DSPy (FR-004, FR-008). `dspy.Predict` con `n > 1` fija
  `temperature=0.7` por llamada, y los campos del `Request` pisan a los `params`
  de la config en `CheckedEngine.request_kwargs`. Por eso el perfil reaplica sus
  reglas sobre el pedido final (`request_params`).
- Mapa de modelos (FR-018, FR-019). Al importarse, LiteLLM descarga el mapa
  remoto salvo que `LITELLM_LOCAL_MODEL_COST_MAP=True`. El mapa que trae el
  paquete conoce 2.5 y 3.x (`supports_reasoning` y `supports_response_schema` en
  `True`) pero no la generacion 4. Sin capacidades propias, `JSONAdapter` le
  mandaria a un modelo 4 JSON sin esquema con el mapa incluido y con esquema con
  el remoto. Para los modelos de Anthropic, Azure y OpenAI en uso, ambos mapas
  dan lo mismo.
- `finish_reason` (FR-010). `MAX_TOKENS` -> `length`; `SAFETY`, `RECITATION`,
  `PROHIBITED_CONTENT`, `BLOCKLIST`, `SPII`, `LANGUAGE` y `OTHER` ->
  `content_filter`; `STOP` -> `stop`.
- Errores (FR-010; payloads armados con el formato de error de Google, no
  capturados de la API real). Un 200 bloqueado con `promptFeedback.blockReason`
  y con `usageMetadata` sale bien (`filtro_salida`); sin `usageMetadata`, el
  parser falla (`KeyError`) y sale como `APIConnectionError` (D-042). Un 400 de
  seguridad sale como `BadRequestError` (D-041). Una clave invalida sale como
  `AuthenticationError` y un contexto excedido como
  `ContextWindowExceededError`. Ni D-041 ni D-042 aparecieron en SC-003.
- Uso (FR-010). `thoughtsTokenCount` se suma a `completion_tokens` cuando el
  conteo de candidatos no lo incluye.
- 429 (FR-010). La espera viene en el cuerpo (`RetryInfo.retryDelay`), no en un
  header, y LiteLLM no la interpreta (D-040).

## Alcance

Incluye: el refactor a perfiles de proveedor, con Anthropic, Azure y OpenAI sin
cambio de conducta; la API de Google AI Studio (`gemini/<id>`) via LiteLLM, en
ambos subproyectos, para los roles tarea, reflexion y juez, con proveedores
mezclados entre roles.

Excluye: Vertex AI (`vertex_ai/`); SDK nativo de Google (`google-genai`); Gemini
1.x y 2.0, Gemma, deep research, computer use, live, audio, imagen y robotica
(quedan fuera de las reglas, FR-003); context caching, grounding, tools y
structured outputs nativos; leer `retryDelay` del cuerpo del 429 (D-040); parchear
el mapeo de errores de LiteLLM; configurar effort o razonamiento desde el YAML
(misma decision que SPEC-103).

## Reglas de soporte

Contrato de la capacidad. El codigo lo implementa solo en el perfil Gemini
(FR-001) y `docs/configuracion/LLM_CONFIG.md` lo referencia sin copiarlo. A diferencia de
Anthropic, Gemini se define por generacion: un modelo nuevo de una generacion
conocida recibe sus reglas sin cambiar codigo, y la tabla de excepciones solo
registra lo que difiere dentro de una generacion.

Generacion y modelos nombrados: primero se descartan los alias moviles
(`*-latest`) y las variantes excluidas (terminan en `-live`, `-image`, `-tts` o
`-audio`, o contienen `-live-`), que quedan siempre fuera de las reglas aunque
su prefijo coincida (son capacidades excluidas del Alcance y Google les asigna
otros niveles; p. ej. `gemini-3.1-flash-lite-image` acepta solo `minimal` y
`high`). Despues se consulta el registro explicito de **modelos nombrados**
(modelos sin numero de generacion en su ID, como `gemini-helium`). Si no figura
ahi, se lee la generacion del ID sin prefijo: `gemini-2.5-<variante>` es 2.5;
`gemini-<N>[.<m>]-<variante>` con `N >= 3` es "3+" (incluye la generacion 4), y
la tabla de excepciones corrige solo desviaciones dentro de una generacion
numerada. Todo otro ID `gemini/` queda fuera de las reglas.

| Generacion | `temperature` | Effort aceptado | Traduccion del effort | Razonamiento si no se configura | Apagar razonamiento |
|---|---|---|---|---|---|
| 2.5 | se envia | low, medium, high | `thinkingBudget`: low 1024, medium 4096, high 8192 | activo, se envia `medium` | no permitido |
| 3+ | no se envia | low, medium, high | `thinkingLevel` con el mismo nombre | activo, se envia `medium` | no permitido |

Modelos nombrados (sin numero de generacion, registro `_NAMED_MODELS`):

| Modelo | `temperature` | Effort aceptado | Traduccion del effort | Razonamiento si no se configura | Apagar razonamiento | Verificacion |
|---|---|---|---|---|---|---|
| `gemini-helium` | no se envia | low, medium, high, xhigh | `thinkingLevel` con el mismo nombre | activo, se envia `medium` | no permitido | API real (`docs/experiments/evidencia/smoke_helium_2026-12-19.json`) y `ai.google.dev/gemini-api/docs/pricing` (2026-12-19). `temperature=0.1` apago el pensamiento en `S1b` (0 vs 106 tokens); `max` no esta documentado (se rechaza en validacion aunque el servidor lo acepte sin especificar traduccion); `thinkingBudget: 0` funciona hoy en `/v1alpha` pero esta deprecado por Google y queda fuera (`off=None`). |

Excepciones (desviaciones dentro de una generacion numerada, `_EXCEPTIONS`):

| Modelo | Difiere en | Valor | Verificacion |
|---|---|---|---|
| `gemini-2.5-flash` | apagar razonamiento | `thinkingBudget: 0` | no verificado (fuera de la lista de SC-003) |
| `gemini-2.5-flash-lite` | razonamiento si no se configura; apagar | apagado, no se envia nada; apagar es no-op | default apagado: documentacion de Google, 2026-12-05; presupuestos: solo sin red (la API real responde 404 a cuentas nuevas, 2026-12-05) |
| `gemini-4-neon`, `gemini-4-hydrogen` | effort aceptado | low, medium, high, xhigh (`thinkingLevel: "xhigh"`) | documentacion de Google, 2026-12-05 |

Verificacion de las reglas por generacion (2026-12-05, documentacion de Google
AI Studio y LiteLLM 1.108.5 sin red): todos los modelos 3.x y 4 de la lista de
SC-003 usan `thinkingLevel`, aceptan low, medium y high y no permiten apagar el
razonamiento; Google ignora `temperature` desde 3.6 y anuncia 400 en
generaciones futuras (neon e hydrogen ya devuelven 400 fuera de rango); enviar
`thinkingLevel` a un modelo 2.5 es un error. Ningun Pro vigente rechaza `medium`
(el unico, `gemini-3-pro-preview`, fue retirado en marzo de 2026).

Notas:

- El repo siempre envia el nivel o el presupuesto: nunca deja al modelo en el modo
  dinamico de Google (`thinkingBudget: -1` o sin `thinkingConfig`), para que el
  experimento no dependa del default del proveedor.
- "no-op" = `LLM_THINKING_<ROL>=off` es valido y no envia nada.
- Los valores de las reglas se verifican contra la documentacion de Google y sin
  red antes de implementar el perfil; con API real solo los modelos que se usen
  en las corridas de SC-003.

## Requisitos funcionales

Refactor (P1):

- FR-001 Perfil de proveedor. Lo que depende del proveedor MUST resolverse en un
  perfil registrado en `shared/llm/providers/`, elegido por `provider_of(model)`,
  que pasa a vivir ahi (reexportado desde `shared/llm/config.py`). La interfaz
  del perfil MUST resolver, sin exponer sus tablas: si el rol hereda
  `LLM_API_BASE` y `LLM_API_VERSION` globales y si envia `api_version` (la
  herencia de `LLM_API_KEY` sigue SPEC-106 FR-003); si `api_base` es
  obligatorio; host por defecto; validacion de effort y thinking; armado de los
  parametros restringidos y de los parametros efectivos en un solo paso; avisos
  de arranque y mensajes que nombran al proveedor; si el modelo es un reasoning
  model (lo que hoy informa `LLMConfig.is_reasoning_model` y `describe()`); el
  nombre del parametro de tope de tokens en el LM de DSPy; si el modelo acepta
  effort; y si el proveedor registra effort/thinking para la comparabilidad. La
  normalizacion de IDs para precios MUST ser una funcion del registro que
  tambien resuelve IDs sin prefijo que un perfil reconozca (snapshots de
  Anthropic). `azure` y `openai` MUST tener perfiles propios, y un proveedor no
  registrado (p. ej. `bedrock/`) MUST resolverse a un perfil por defecto sin
  host ni restricciones. Los nombres publicos que las suites vigentes importan
  desde `shared.llm.config` (`provider_of`, `resolve_anthropic_family`,
  `strip_snapshot_suffix`, `ANTHROPIC_FAMILIES`) MUST seguir importables desde
  ahi. Fuera de `shared/llm/providers/`, ningun modulo de `shared/` MUST
  comparar contra un nombre de proveedor ni leer claves que solo existen en el
  pedido de un proveedor (`output_config`, `thinkingConfig`,
  `reasoning_effort`, y `thinking` como clave de kwargs de LiteLLM), con una
  excepcion declarada: `shared/utils/check_deployments.py` (solo Azure). La
  clave `thinking` del esquema comun de `effective_params()` y de
  `run.json["models"][rol]` no es clave de pedido. Los nombres de paquetes
  Python (`openai`, `litellm`) en `shared/llm/failures.py` y
  `shared/logging/metadata.py` (`FRAMEWORK_PACKAGES`) no son proveedores.
- FR-002 Sin regresion. Tras el refactor, los parametros enviados, los avisos, los
  errores de validacion, `effective_params()`, `describe()`, los costos, las
  claves de comparabilidad y los mensajes de `azure/`, `openai/`, sin prefijo y
  `anthropic/` MUST ser identicos a los de antes. Solo dos cambios de conducta
  posteriores al refactor quedan fuera de esta regla: el aviso de FR-009 y los
  mensajes de FR-013.

Gemini (P2):

- FR-003 El sistema MUST aceptar `gemini/<id>` en cualquier `LLM_MODEL_<ROL>`, en
  todos los caminos de llamada (incluido el juez RAG, `SimpleRAGAdapter._complete`)
  y MUST aplicar las reglas de su modelo nombrado (`_NAMED_MODELS`) o de su
  generacion y sus excepciones (`_EXCEPTIONS`). Los alias moviles (`*-latest`) y
  las variantes excluidas (`-live`, `-image`, `-tts`, `-audio`, `-live-`) MUST
  quedar fuera de las reglas incluso si comparten prefijo con un modelo nombrado
  o una generacion conocida. Un ID fuera de las reglas MUST enviarse sin
  restricciones y sin `thinkingConfig`, con un aviso al arrancar que lo nombre.
  El aviso de un alias movil (`*-latest`) MUST decir que no es reproducible.
- FR-004 `temperature` MUST omitirse (quitando la clave) en la generacion 3+,
  venga de donde venga, igual que SPEC-103 FR-003.
- FR-005 Effort por rol con `LLM_EFFORT_<ROL>` (valores y parseo de SPEC-103
  FR-008). MUST enviarse la traduccion de las reglas. Sin configurar, y con
  `LLM_THINKING_<ROL>` distinto de `off`, MUST enviarse `medium` a los modelos con
  razonamiento activo por defecto, y nada a los que lo tienen apagado. Un valor
  no aceptado (`xhigh` salvo excepcion que lo admita, `max`, o el que una
  excepcion excluya) MUST producir un
  error de configuracion al validar que liste los aceptados.
- FR-006 Razonamiento por rol con `LLM_THINKING_<ROL>` (`default` | `off`). Con
  `off`, MUST enviarse el mecanismo de apagado (nada en no-op) o fallar al validar
  si el modelo no lo permite; MUST NOT enviarse effort, y un `LLM_EFFORT_<ROL>`
  configurado MUST producir un error de configuracion.
- FR-007 El nivel o presupuesto MUST enviarse como `thinkingConfig` de la llamada,
  con `includeThoughts: false`, y solo cuando haya algo que enviar. MUST NOT
  usarse `reasoning_effort` ni `thinking`, ni fijarse globales de LiteLLM. Un
  resumen de pensamiento MUST NOT llegar como texto de la respuesta.
- FR-008 Con razonamiento activo (por defecto, o por un effort configurado en un
  modelo apagado por defecto), `max_tokens` MUST elevarse a un minimo de 16000,
  porque en Gemini el limite de salida incluye el pensamiento.
- FR-009 Conexion. Para `gemini/`, `validate()` MUST NOT exigir `LLM_API_BASE` ni
  `LLM_API_VERSION`, `api_version` MUST NOT enviarse, el `LLM_API_BASE` global MUST
  NOT heredarse y un `LLM_API_BASE_<ROL>` explicito MUST enviarse. La credencial
  MUST seguir SPEC-106 FR-003. El host por defecto MUST ser
  `generativelanguage.googleapis.com`. El aviso de `LLM_API_BASE` global no
  heredado MUST emitirse solo si el rol es del mismo proveedor que el ancla (el
  global era para el); con un ancla de otro proveedor MUST NOT emitirse. Esta regla
  rige para todo perfil que no hereda la conexion global (hoy `anthropic` y
  `gemini`) y corrige la conducta previa al refactor, que avisaba en todo rol
  `anthropic/` sin base propia aunque el ancla fuera de otro proveedor
  (contradecia el Escenario 1 de SPEC-106).
- FR-010 Fallas y uso. Las respuestas y errores de Gemini MUST clasificarse con la
  taxonomia y el tratamiento por rol de SPEC-104, sin logica nueva en el punto de
  llamada. Los payloads de Gemini (corte por tokens, bloqueo por seguridad con y
  sin `usageMetadata`, 400 de seguridad, clave invalida, contexto excedido, 429,
  5xx) MUST quedar fijados por test con su clase resultante. Una clase que no
  coincida con la causa real por un mapeo de LiteLLM MUST registrarse como deuda,
  como D-023. Un 429 MUST seguir el camino sin header de SPEC-115. Los tokens de
  pensamiento MUST contarse como salida, sin doble conteo.
- FR-011 Contratos de libreria. Toda superficie publica de LiteLLM que se empiece
  a usar (el pase de `thinkingConfig`; las consultas de capacidad del engine de
  DSPy con proveedor `gemini`) MUST entrar al inventario de contratos de
  `tests/test_lib_contracts.py` con su mutacion. El camino de DSPy con
  `response_format` (reintento de `ChatAdapter` a `JSONAdapter`) MUST armar un
  pedido valido para Gemini.
- FR-012 Costo y registro. Todo modelo Gemini usado en una corrida registrada MUST
  tener precio en `DEFAULT_PRICING`, tomado de la pagina oficial de Google (tarifa
  estandar, sin cache ni batch), con fuente, fecha y tramo de largo de prompt en
  los comentarios junto al dict (SSOT de precios, D-009). `run.json` MUST
  registrar por rol `provider=gemini`, el effort enviado, `thinking` = `adaptive`
  con razonamiento activo, `off` sin el o None (no se sabe) en un ID fuera de las
  reglas, y `thinking_param` = el `thinkingConfig` enviado o None.
- FR-013 Comparabilidad. La comparabilidad y el objetivo del triaje por
  effort/thinking (SPEC-111) MUST aplicar a todo rol cuyo proveedor los registra
  (hoy `anthropic` y `gemini`), y sus mensajes MUST NOT nombrar a un proveedor
  ("Claude").

Capacidades reproducibles (descubierto en la verificacion, 2026-12-05):

- FR-018 Mapa de modelos fijo. Las consultas de capacidad y de modelos de LiteLLM
  MUST usar el mapa que trae la version fijada de la libreria, sin descargarlo al
  importar: `LITELLM_LOCAL_MODEL_COST_MAP=True` MUST quedar fijado antes del
  primer import de `litellm` en produccion (`shared/`) y en tests. Con red,
  LiteLLM 1.108.5 descarga hoy el mapa remoto y las capacidades de un modelo
  posterior a la libreria (p. ej. `gemini-4-carbon`) cambian segun haya red o no;
  para los modelos de Anthropic, Azure y OpenAI en uso las respuestas son las
  mismas con ambos mapas (verificado), asi que FR-002 se mantiene.
- FR-019 Capacidades desde el perfil. Las pistas de capacidad que `CheckedEngine`
  da a DSPy (`supports_response_schema`, `supports_reasoning`, `supported_params`)
  MUST resolverse primero en el perfil del proveedor y, solo si el perfil no las
  define para ese modelo, en LiteLLM. El perfil Gemini MUST definirlas para todo
  ID dentro de las reglas (esquema de respuesta y razonamiento soportados), de
  modo que `JSONAdapter` arme el mismo pedido para 3.x, 4 y modelos nombrados
  con o sin red. Los perfiles `anthropic`, `azure`, `openai` y por defecto MUST
  NOT definirlas (FR-002).
- FR-020 Telemetria aditiva de pensamiento y latencia por llamada (enmienda
  2026-12-19). `UsageTracker.snapshot()` MUST mantener intactos sus campos
  (`calls`, `prompt_tokens`, `completion_tokens`, `total_tokens`; FR-002). Un
  metodo aditivo (`telemetry_snapshot()`) MUST registrar por rol: (i)
  `reasoning_tokens` (suma de `usage.completion_tokens_details.reasoning_tokens`
  cuando la respuesta lo expone) y `reasoning_zero_calls` (llamadas donde llego
  `0` o `None`, para detectar supresion silenciosa del pensamiento); (ii)
  `latencies_s` de cada intento HTTP exitoso medido alrededor de
  `_raw_completion` (excluyendo `BATCH_COOLDOWN`, backoffs y tiempo de intentos
  fallidos), junto con `latency_mean_s`, `latency_p50_s` y `latency_p95_s`;
  (iii) `retries` (reintentos ocurridos antes de obtener respuesta, separados de
  la latencia); y (iv) desde la iteracion 7, `reasoning_tokens_per_call` (`null`
  si la respuesta no lo expone) y `completion_tokens_per_call`, con una entrada
  por llamada en el mismo orden que `latencies_s` (D-051). Los scripts
  `baseline_only.py` de ambos subproyectos y `run.json`
  (`MetadataManager.create_run`) MUST incluir esa clave aditiva (`telemetry`) sin
  modificar `usage` ni `cost_usd`.

Enmiendas (aplicadas al cierre, 2026-12-05):

- FR-014 SPEC-103 MUST enmendarse: FR-002 resuelve las restricciones en el perfil
  del proveedor y nombra `SimpleRAGAdapter._complete`; FR-007 condiciona el aviso
  de `LLM_API_BASE` a la regla de FR-009 (solo si el ancla es del mismo
  proveedor); FR-011 normaliza IDs con la funcion del registro (cualquier prefijo
  registrado).
- FR-015 SPEC-106 FR-003 MUST enmendarse: lista `gemini` entre los proveedores
  distintos y fija la regla de no herencia y del aviso de FR-009 para todo perfil
  que no hereda la conexion global.
- FR-016 SPEC-111 FR-002 a FR-006 y FR-008 MUST enmendarse segun FR-013 (en lugar
  de `anthropic/`, los roles cuyo proveedor registra effort/thinking; FR-005 nombra
  el perfil en lugar de `resolve_anthropic_family`).
- FR-017 Docs: `docs/configuracion/LLM_CONFIG.md` (formato, variables, conexion, exclusion de
  Vertex, enlace a las reglas sin copiarlas), `docs/ARCHITECTURE.md` (patron de
  perfil de proveedor), `docs/PROTOCOLO_N_SEEDS.md` y
  `docs/analisis/METADATA_REPRODUCIBILIDAD.md` (comparabilidad y campos por proveedor),
  `dspy_gepa_poc/.env.example` y `gepa_standalone/.env.example` (formato
  `gemini/<id>`, credencial y un ejemplo de roles mixtos) MUST actualizarse.

## Decisiones

- Solo AI Studio: autentica con API key, no agrega dependencias y basta para
  comparar modelos. Vertex queda fuera como Bedrock en SPEC-103.
- Se reusan `LLM_EFFORT_<ROL>` y `LLM_THINKING_<ROL>`: comparar modelos sigue
  siendo cambiar el `.env`, y SPEC-111 compara los mismos nombres.
- Reglas por generacion y no por modelo: Gemini cambia de comportamiento por
  generacion (como los reasoning models de OpenAI, que el repo ya trata por
  patron); una tabla por modelo obligaria a tocar codigo por cada lanzamiento.
- `thinkingConfig` directo: el repo fija el pedido exacto (presupuestos, niveles,
  sin resumenes) sin depender de defaults ni de la deteccion de generacion de la
  libreria (`docs/ARCHITECTURE.md`); es el analogo de `output_config` en
  Anthropic.
- En 3+ `temperature` se omite (default `1.0` del proveedor): mismo tratamiento
  que Anthropic "no se envia", sin usar un parametro deprecado.
- `thinking` registra solo `adaptive`/`off`: la comparabilidad de SPEC-111 compara
  dentro del mismo modelo, y el detalle exacto queda en `thinking_param`.
- Perfiles en modulo propio y no en `config.py` (decision del usuario,
  2026-12-04): agregar un proveedor no agrega ramas al codigo comun.
- Corridas reales solo con modelos estables (decision del usuario, 2026-12-05): un
  `preview` puede cambiar o retirarse a mitad de un experimento y rompe la
  comparacion. Los `preview` siguen admitidos por las reglas (la generacion se
  lee del ID) y pueden usarse en tests sin red.
- `medium` como nivel por defecto para todo modelo con razonamiento activo
  (decision del usuario, 2026-12-05), aunque el default de Google varie (`high`
  en `gemini-4-neon` y `gemini-4-hydrogen`, `minimal` en los flash-lite de 3.x):
  las comparaciones entre modelos parten del mismo nivel.
- `xhigh` solo donde Google lo acepta, como excepcion (decision del usuario,
  2026-12-05): el vocabulario de effort ya lo incluye (SPEC-103 FR-008).
- Generacion 2.5 sin API real en SC-003 (decision del usuario, 2026-12-05): el
  unico 2.5 estable de la lista, `gemini-2.5-flash-lite`, responde 404 a la clave
  del usuario ("no longer available to new users"). La generacion 2.5 queda
  cubierta por SC-001 (cuerpo HTTP sin red) y sus reglas siguen vigentes para
  quien tenga acceso; la corrida A usa `gemini-3.6-flash` como estudiante.
- Precio de 2027 para modelos con cambio de tarifa anunciado (decision del
  usuario, 2026-12-05): `DEFAULT_PRICING` registra la tarifa desde 2027-01-01, que
  es la que rige la mayor parte de la vida de los experimentos; una corrida de
  diciembre de 2026 sobreestima su costo.

## Criterios de exito (medibles, agnosticos a tecnologia)

- SC-001 Para cada generacion, cada excepcion y cada combinacion valida de effort
  y razonamiento, el cuerpo HTTP interceptado (sin llamar a la API) de todos los
  caminos de llamada coincide con las reglas y no contiene parametros que el
  modelo rechace; con `JSONAdapter`, un modelo 3.x y uno 4 reciben el mismo
  mecanismo de salida estructurada.
- SC-002 El 100% de las combinaciones invalidas falla al validar, antes de la
  primera llamada, nombrando modelo y parametro.
- SC-003 El caso Email Urgency corre de punta a punta con API real en ambos
  subproyectos con dos estudiantes 3+ distintos (uno lite y uno flash) y uno de
  3+ de generacion 4 como profesor, mas una corrida mixta (Gemini estudiante, otro proveedor
  profesor), con 0 errores 4xx, en Paid Tier. Los modelos MUST ser estables segun Google (ni `preview` ni
  `experimental` ni alias movil) y salir de la lista aprobada por el usuario.
  Gasto total MUST NOT superar USD 5, estimado antes de lanzar.
- SC-004 En esas corridas, menos del 1% de las predicciones terminan sin texto o
  cortadas, y todas aparecen en el log con su clase y causa.
- SC-005 El costo de cada corrida de SC-003 sale del uso medido y de la tabla de
  precios, sin aviso de modelo sin precio.
- SC-006 Las suites vigentes de Anthropic, Azure y OpenAI (incluidas las de cuerpo
  HTTP y precios) pasan tras el refactor, antes de FR-009 y FR-013, sin cambiar
  aserciones; solo MAY cambiar la ruta de importacion de un simbolo movido.
- SC-007 Un test verifica FR-001 sobre `shared/`: ninguna comparacion contra
  nombres de proveedor ni lectura de claves que solo existen en el pedido de un
  proveedor fuera de `shared/llm/providers/`, salvo
  `shared/utils/check_deployments.py`; el test MUST NOT fallar con el codigo
  legitimo que lee la clave `thinking` de `effective_params()` o de `run.json`.

## Escenarios (Given/When/Then)

- Given `LLM_MODEL_TASK=gemini/gemini-3.5-flash` y `models.temperature: 0.1`, When
  se construyen los parametros, Then no se envia `temperature`, se envia
  `thinkingConfig={"thinkingLevel": "medium", "includeThoughts": false}`,
  `max_tokens` es al menos 16000 y `describe()` informa lo omitido y lo elevado.
- Given `LLM_MODEL_TASK=gemini/gemini-2.5-flash` y `LLM_THINKING_TASK=off` sin
  `LLM_EFFORT_TASK`, When se construyen los parametros, Then se envia
  `thinkingConfig={"thinkingBudget": 0, "includeThoughts": false}`, se envia
  `temperature`, no se eleva `max_tokens` y el effort registrado es None.
- Given `LLM_MODEL_TASK=gemini/gemini-2.5-flash-lite` y `LLM_EFFORT_TASK=low`, When
  se construyen los parametros, Then se envia `thinkingBudget: 1024`, `max_tokens`
  se eleva y `run.json` registra `thinking=adaptive`.
- Given `LLM_MODEL_TASK=gemini/gemini-2.5-pro` y `LLM_THINKING_TASK=off`, When
  arranca la corrida, Then la validacion falla indicando que el modelo no permite
  apagar el razonamiento.
- Given `LLM_MODEL_REFLECTION=gemini/gemini-3.1-pro-preview` y
  `LLM_EFFORT_REFLECTION=max`, When arranca la corrida, Then la validacion falla
  listando los valores aceptados.
- Given `LLM_MODEL_TASK=gemini/gemini-flash-latest`, When arranca la corrida, Then
  se avisa que el ID esta fuera de las reglas y no es reproducible, y no se envia
  `thinkingConfig`.
- Given `LLM_MODEL_TASK=azure/gpt-4.1-mini` con `LLM_API_BASE` global y
  `LLM_MODEL_REFLECTION=gemini/gemini-2.5-flash` con `LLM_API_KEY_REFLECTION`,
  When arranca, Then el profesor no envia `api_base` ni `api_version` y no hay
  aviso de `LLM_API_BASE` ignorado (igual con `anthropic/` como profesor).
- Given `LLM_MODEL_TASK=gemini/gemini-2.5-flash` con `LLM_API_BASE` global y sin
  `LLM_API_BASE_TASK`, When arranca, Then no se envia `api_base` y hay un aviso
  que nombra el rol.
- Given el modelo de tarea Gemini bloquea un caso por seguridad, When se evalua,
  Then el caso queda NE con clase `filtro_salida` y su causa en el log, y la
  corrida sigue (SPEC-104).
- Given un `.env` existente con modelos Azure y Anthropic, When se corre tras el
  refactor, Then los parametros enviados son identicos a los de antes.

## Riesgos

- Los modelos `preview` cambian o se retiran con poco aviso (por eso SC-003 usa
  solo estables, pero un usuario MAY configurarlos); una generacion nueva
  (por ejemplo una 4 con otro mecanismo) puede no seguir las reglas de 3+: lo
  detecta SC-001 al agregar su caso, y se registra como excepcion o generacion.
- La generacion 4 rota rapido (`gemini-4-argon`: lanzado en octubre de 2026,
  retirado el 15 de diciembre de 2026, redirige a `gemini-4-carbon`): revisar la
  pagina de deprecaciones de Google antes de cada corrida de SC-003.
- Si LiteLLM deja de pasar `thinkingConfig` intacto, el pedido cambia en
  silencio: lo detectan SC-001 y el contrato de FR-011.
- La temperatura fija de 3+ hace mas ruidosas las comparaciones: medir con N
  seeds (`docs/PROTOCOLO_N_SEEDS.md`).
- Sin `retryDelay`, el backoff puede esperar mas o menos de lo que pide Google
  (D-040).

## Coverage mapping (requisito -> derivado)

| Requisito | Derivado (codigo/test/config) |
|---|---|
| FR-001 | `shared/llm/providers/` (`base.py`, `default.py`, `anthropic.py`, registro en `__init__.py`), `shared/llm/config.py`, `shared/display/formatting.py`, `shared/analysis/roi_calculator.py`, `shared/utils/seed_protocol.py`, `shared/utils/seed_triage.py` (fase 2, `c59f149`); `tests/test_provider_profiles.py::TestRegistry`; perfil Gemini `shared/llm/providers/gemini.py` (fase 3, `1ebb908`) |
| FR-002 | suites vigentes, ver SC-006 (fase 2, `c59f149`) |
| FR-003 | `shared/llm/providers/gemini.py` (`_NAMED_MODELS`, `_GENERATION`, `_EXCEPTIONS`); `tests/test_gemini_rules.py::TestOutsideRules`, `TestGeminiHeliumNamedModel` (fase 3, `1ebb908`; iter 6, 2026-12-19) |
| FR-004 | idem FR-003; `tests/test_gemini_rules.py` (`TestGetLmFunction`, `TestEngineRequest`, `TestDspyPredict`; fase 3, `1ebb908`) |
| FR-005 | idem FR-003; `tests/test_gemini_rules.py::TestGetLmFunction`, `TestInvalidCombinations` (fase 3, `1ebb908`) |
| FR-006 | idem FR-003; `tests/test_gemini_rules.py::TestGetLmFunction`, `TestInvalidCombinations` (fase 3, `1ebb908`) |
| FR-007 | `shared/llm/providers/gemini.py` (fase 3, `1ebb908`); `tests/test_gemini_rules.py::TestGetLmFunction`; `tests/test_litellm_regression.py::TestGeminiWireContract` (nivel LiteLLM, fase 1) |
| FR-008 | idem FR-003; `request_params` en `shared/llm/providers/base.py` y `gemini.py`, `shared/llm/dspy_lm.py` (`CheckedEngine.request_kwargs`); `tests/test_gemini_rules.py::TestEngineRequest` (fase 3, `1ebb908`) |
| FR-009 | perfiles con conexion propia, `LLMConfig.from_env` (`_global_base_ignored` exige `provider == anchor`); `tests/test_role_connection.py::TestGeminiConnection`, `TestGlobalBaseWarningNeedsSameProviderAnchor` (fase 4, `35ff0d8`) |
| FR-010 | `tests/litellm_failure_payloads.py` (casos `gemini_*`, fase 1) recorridos por `tests/test_litellm_failure_mapping.py` y los demas consumidores; deuda D-041 y D-042 en `historial/sdd.md`; `tests/test_rate_limit_wait.py::TestSc003PersistentWithoutHeader::test_gemini_429_without_header_follows_the_headerless_path`, `tests/test_shared_usage.py::TestGeminiThinkingTokens` (fase 4, `35ff0d8`) |
| FR-011 | `tests/test_litellm_regression.py::TestGeminiModelMapAndDSPyPath` (fase 1); `tests/test_lib_contracts.py` (superficie `litellm.gemini_thinking_config`, contratos y mutaciones de `litellm.capabilities` con `gemini`), `tests/test_litellm_regression.py::TestGeminiModelMapAndDSPyPath::test_chat_adapter_fallback_to_json_adapter_builds_a_valid_gemini_request` (fase 4, `35ff0d8`) |
| FR-012 | `shared/analysis/roi_calculator.py` (`DEFAULT_PRICING`); `tests/test_gemini_rules.py::TestEffectiveParams` (registro por rol, fase 3, `1ebb908`); precios de la lista aprobada en `DEFAULT_PRICING` y `tests/test_shared_analysis.py::test_gemini_models_have_a_price_and_never_warn` (fase 4, `35ff0d8`) |
| FR-013 | `shared/utils/seed_protocol.py`, `shared/utils/seed_triage.py`; `tests/test_seed_protocol.py`, `tests/test_seed_triage.py` (fase 5, `387f2ea`) |
| FR-014 | `specs/SPEC-103-proveedor-anthropic.md` iteracion 6 (FR-002, FR-007, FR-011 y Coverage mapping; cierre) |
| FR-015 | `specs/SPEC-106-roles-intercambiables.md` iteracion 4 (FR-003 y Coverage mapping; cierre) |
| FR-016 | `specs/SPEC-111-parametros-efectivos-registrados.md` iteracion 3 (FR-002 a FR-006, FR-008 y Coverage mapping; cierre) |
| FR-017 | `docs/configuracion/LLM_CONFIG.md`, `docs/ARCHITECTURE.md`, `docs/PROTOCOLO_N_SEEDS.md`, `docs/analisis/METADATA_REPRODUCIBILIDAD.md`, `dspy_gepa_poc/.env.example`, `gepa_standalone/.env.example` (fase 5, `387f2ea`) |
| FR-018 | `shared/__init__.py` (fijacion previa al import de `litellm`), `tests/conftest.py`; `tests/test_lib_contracts.py::TestLocalModelMapContracts` y superficie `litellm.local_model_map` con su mutacion (fase 2, `c59f149`) |
| FR-019 | gancho: `shared/llm/providers/base.py` (`engine_capabilities`), `shared/llm/dspy_lm.py` (`CheckedEngine`); `tests/test_dspy_engine.py::TestEngineCapabilitiesFromProfile`, `tests/test_provider_profiles.py::TestRegistry` (fase 2, `c59f149`); `shared/llm/providers/gemini.py` (`engine_capabilities`); `tests/test_gemini_rules.py::TestStructuredOutput` (fase 3, `1ebb908`) |
| FR-020 | `shared/llm/usage.py` (`extract_reasoning_tokens`, `record_telemetry`, `telemetry_snapshot`), `shared/llm/call.py` (`checked_response`), `shared/logging/metadata.py` (`create_run`), `dspy_gepa_poc/reflexio_declarativa.py`, `gepa_standalone/universal_optimizer.py`, `dspy_gepa_poc/scripts/baseline_only.py`, `gepa_standalone/scripts/baseline_only.py`; `tests/test_shared_usage.py::TestAdditiveTelemetry`, `tests/test_dspy_baseline_only.py`, `tests/test_gepa_baseline_only.py`, `tests/test_sc005_logs_vs_run_json.py`, `tests/test_sc006_no_failure_regression.py` (iter 6, 2026-12-19) |
| SC-001 | `tests/test_gemini_rules.py`, `tests/test_litellm_regression.py` (fase 3, `1ebb908`) |
| SC-002 | `tests/test_gemini_rules.py::TestInvalidCombinations` (fase 3, `1ebb908`) |
| SC-003 | seis corridas con API real (A, B, C en ambos subproyectos), USD 1.09, registradas en `historial/sdd.md` (2026-12-05) |
| SC-004 | logs de las corridas de SC-003: 0 fallas, 0 NE, 0 esperas (`historial/sdd.md`, 2026-12-05) |
| SC-005 | `run.json` de las corridas de SC-003: costo del uso medido, sin aviso de modelo sin precio (`historial/sdd.md`, 2026-12-05) |
| SC-006 | suites vigentes sin cambio de aserciones ni de rutas de importacion (fase 2, `c59f149`; 3570 tests) |
| SC-007 | `tests/test_provider_profiles.py::TestNoProviderLogicOutsideProfiles` (fase 2, `c59f149`) |
