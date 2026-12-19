# Plan de Experimentos — Caracterizacion de `gemini-helium`

> Plan operativo y registro de trazabilidad del programa de caracterizacion de
> **Gemini Helium (`gemini/gemini-helium`)** en `dspy_gepa_poc` y
> `gepa_standalone`.
>
> **Objetivo:** caracterizar `gemini-helium` tal como viene — no optimizar ni
> maximizar accuracy de un caso particular. Se miden distribuciones de
> rendimiento, varianza entre corridas, consumo de tokens (entrada, salida y
> pensamiento), latencia y costo real tanto en rol de ejecucion (`TASK`) como
> en rol de profesor (`REFLECTION`) sobre un modelo menor (`azure/gpt-4.1-mini`).

Estado: **Fase previa (`$0.0569 USD`) y Fase 0 (`SPEC-125` iter 6 + `ci_local.sh`) completadas; listo para Fase 1 (pilotos)**
Fecha de apertura: `2026-12-19`
Stack congelado objetivo: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`
Tarifa oficial verificada (`https://ai.google.dev/gemini-api/docs/pricing`, `2026-12-19`): Standard Paid Tier **`$1.50` input / `$7.50` output** por 1M tokens (thinking incluido; sin tramo por largo de prompt)
Presupuesto estimado del nucleo (`Fase previa` + `Fase 1` + `Fase 2` sin `H3`): **`~$8–$12 USD`** (referencia `S4`: `~15s` y `~$0.031` por reflexion con `medium`)

Referencias SSOT:
- Reglas de proveedor Gemini y enmienda prevista (`FR-003`, `D4`): `specs/SPEC-125-proveedor-gemini.md` y `specs/plans/PLAN_SPEC-125_proveedor_gemini.md`
- Registro de specs: `specs/SPECS_REGISTRY.md`
- Configuracion LLM unificada y roles intercambiables: `docs/configuracion/LLM_CONFIG.md` y `specs/SPEC-106-roles-intercambiables.md`
- Tope de salida por rol (`LLM_MAX_TOKENS_<ROL>`): `specs/SPEC-130-max-tokens-por-rol.md`
- Protocolo de N seeds y comparabilidad (`SPEC-100`, `SPEC-111`): `docs/PROTOCOLO_N_SEEDS.md`
- Precios vigentes (`DEFAULT_PRICING`): `shared/analysis/roi_calculator.py`
- Referencias historicas de contexto:
  - `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` (`G1`..`G6` + `G3d`)
  - `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` (`flujo_intents` Etapa 4 `zs_predict_v1`)
  - `docs/experiments/EXPERIMENTOS_FABLE.md` (`triage_factibilidad` `blind_v1` y `cv_triage_v3` `D-048`)
  - `docs/experiments/EXPERIMENTOS_RAG_V2_V5.md` (motivo de exclusion de `H7` RAG)

---

## 1. Decisiones de diseno cerradas

1. **Encuadre de caracterizacion, no de optimizacion:**
   - La mayor parte del lote `TASK` corre en `baseline_only` con **prompts fijos** (semilla y/o prompts optimizados congelados), evitando mezclar la varianza del modelo con el azar del optimizador GEPA o la calidad del profesor.
   - El analisis es **descriptivo** (distribuciones + IC 95% por bootstrap). Las referencias historicas se reportan solo como contexto (se descartan Mann-Whitney y Holm contra corridas de otras semanas). La unica comparacion con inferencia formal es el **control simultaneo de tokens** frente a `gemini-4-hydrogen` ejecutado en la misma ventana de tiempo.
2. **Esfuerzos evaluados y exclusion de `minimal`:**
   - `EFFORTS` en `shared/llm/providers/base.py` (`low`, `medium`, `high`, `xhigh`, `max`) permanece intacto: no se agrega `minimal` (evita enmendar `SPEC-103` y tocar todos los proveedores por una pregunta de latencia fuera del alcance de esta campana).
   - En `TASK` se miden **`low`** (referencia comparable con el historial del proyecto) y **`high`** (nivel por defecto anunciado por Google para `gemini-helium`, es decir, "tal cual viene").
   - En `REFLECTION` se parte de **`medium`** (`LLM_MAX_TOKENS_REFLECTION=32000`), sujeto al resultado de la llamada larga de la Fase previa.
3. **Alcance y exclusiones explicitas:**
   - **Incluidos:** `H1`, `H2`, `H5`, `H6`, `H4`, `Control de tokens` y `H3` (opcional, primer recorte si hay que ajustar presupuesto).
   - **Excluidos:** `minimal`, `H7` (RAG; `EXPERIMENTOS_RAG_V2_V5.md` mostro que los profesores no superan al control manual en `test`), `rag_optimization.yaml` v1 (`D-045`), `text_to_sql` (`test=6`, varianza excesiva) y `cv_profile_v3` (saturado en `~99.6%`).
4. **Confirmacion empirica antes de escribir codigo (`Fase previa`):**
   - Los datos externos de lanzamiento (`gemini-helium`, `$1.50/$7.50` Paid Tier, niveles de `thinkingLevel`, rechazo `400` al apagar razonamiento y `temperature` ignorada/omitida) MUST confirmarse primero contra la API real en la Fase previa antes de enmendar `SPEC-125` o modificar `shared/llm/providers/gemini.py`.

---

## 2. Fase previa — Prueba de humo directa (`< $0.50 USD`)

Llamadas directas via `litellm==1.108.5` (del `.venv` congelado) **sin pasar por `shared/`** (antes de Fase 0, `_rules_for("gemini/gemini-helium")` devuelve `None` y el pipeline no aplicaria reglas).

| # | Prueba | Parametros clave | Que confirma |
|---|---|---|---|
| S1 | Llamada `TASK` corta | `model="gemini/gemini-helium"`, `thinkingConfig={"thinkingLevel": "low", "includeThoughts": False}` | Que el ID resuelve en `litellm==1.108.5`, formato de respuesta, extraccion de `usage` y si expone `usage.completion_tokens_details.reasoning_tokens` |
| S2 | Negativos esperados (`off` y `max`) | `thinkingConfig={"thinkingBudget": 0, ...}` y `thinkingConfig={"thinkingLevel": "max", ...}` | Que devuelven el `400` anunciado (confirma `off=None` y exclusion de `max`) |
| S3 | Nivel `xhigh` | `thinkingConfig={"thinkingLevel": "xhigh", "includeThoughts": False}`, `max_tokens=16000` | Que `xhigh` es aceptado por la API |
| S4 | Llamada tamano reflexion | Prompt largo tomado de una traza GEPA real del historial, `thinkingLevel="medium"`, `max_tokens=32000` | Tokens de entrada, salida y pensamiento (`usage.completion_tokens_details.reasoning_tokens`, si LiteLLM 1.108.5 lo expone), latencia de la llamada, `finish_reason` (sin truncamiento) y `usage` correcto para costeo |
| S5 | Credenciales duales (Azure + Gemini) | Verificacion directa de conectividad con la credencial Azure (`azure/gpt-4.1-mini`) y la credencial Gemini (`gemini/gemini-helium`) por separado | Que ambas cuentas responden antes de la Fase 0; la separacion por rol via `LLMConfig.from_env` (`SPEC-106`) se verifica en Fase 0 (tests) y en el piloto de profesor de Fase 1 |

**Resultados y decisiones cerradas tras la Fase previa (`2026-12-19`, evidencia versionada en `docs/experiments/evidencia/smoke_helium_2026-12-19.json`, costo total `$0.0569 USD`):**
- **Blindaje critico de `temperature` (`S1b`):** con `temperature=0.1` y `thinkingLevel="low"`, `gemini-helium` devolvio **`0` (`None`) tokens de pensamiento** frente a `106` sin `temperature` (`S1`), sin ningun error HTTP. Dado que DSPy envia `temperature` por defecto, el perfil MUST omitir `temperature` en todos los caminos HTTP (DSPy, GEPA standalone, `JSONAdapter`), y **todo piloto y lote en `low`/`medium`/`high` MUST mostrar `reasoning_tokens > 0` en el 100% de las llamadas (`reasoning_zero_calls == 0`)**; cualquier corrida con ceros o `None` se invalida y MUST NOT promediarse.
- **Rechazo de `max` (`S2b`, `D5`):** la API acepta `thinkingLevel="max"` en su enum protobuf (`D6` con valor inventado si dio `400`), pero `"max"` no figura en los niveles documentados por Google y el servidor no especifica a que lo traduce. En la muestra unica `D5` (`n=1`) dio `500` tokens de pensamiento frente a `675` (`high`) y `1,485` (`xhigh`) — pista, no prueba estadistica, dada la varianza entre llamadas. Contrato cerrado: `efforts=("low", "medium", "high", "xhigh")` y **`max` rechazado en `validate_params`**.
- **Apagado de pensamiento (`S2a`, `D1`):** `thinkingBudget: 0` funciona hoy en `/v1alpha` y dejo `reasoning_tokens=None` (`4` tokens totales), pero es un parametro deprecado por Google para esta familia. Contrato cerrado: **`off=None`** (conservador; el hallazgo queda anotado en `docs/IDEAS.md` como `I-004` para un eventual brazo futuro de latencia minima).
- **Telemetria `(b)` confirmada:** `litellm==1.108.5` expone `usage.completion_tokens_details.reasoning_tokens` y `text_tokens` (suman exactamente `completion_tokens`).
- **Profesor `medium/32k` validado (`S4`):** `0` truncamientos, `15.32s`, `in=1,785`, `out=3,802` (`2,782` pensamiento + `1,020` texto), bloque ```` ``` ```` valido y **`$0.0312` por reflexion** (referencia directa para proyectar `H4`).
- **Tarifa oficial reconfirmada (`2026-12-19`):** verificada directamente en `https://ai.google.dev/gemini-api/docs/pricing` (`Standard Paid Tier`: `$1.50` input / `$7.50` output por 1M tokens, thinking incluido).

---

## 3. Fase 0 — Habilitacion como enmienda a `SPEC-125`

`gemini-helium` es el primer modelo Gemini identificado por nombre en lugar de numero de generacion.

1. **Enmienda de arquitectura en `shared/llm/providers/gemini.py`:**
   - Introducir un registro explicito separado `_NAMED_MODELS: dict[str, _Rules]` (consultado en `_rules_for()` despues de descartar `-latest` y sufijos excluidos `-live`/`-image`/`-tts`/`-audio`, y **antes** de exigir `_GENERATION`), manteniendo `_EXCEPTIONS` estrictamente para desviaciones dentro de una generacion numerada.
   - Registrar `"gemini-helium"` con las reglas confirmadas en la Fase previa (esperado: `_Rules(thinking_level=True, sends_temperature=False, efforts=_EFFORTS_WITH_XHIGH, default_on=True, off=None)`).
2. **Enmienda documental de `SPEC-125`:**
   - Actualizar `specs/SPEC-125-proveedor-gemini.md` (`FR-003`, seccion Reglas de soporte y Coverage mapping), `specs/plans/PLAN_SPEC-125_proveedor_gemini.md` (`D4`) y `specs/SPECS_REGISTRY.md` (incrementar `Iter` de `SPEC-125` al cerrar, registrando el cierre en `historial/sdd.md`).
3. **Precios (`SPEC-125 FR-012`):**
   - Registrar `"gemini-helium"` en `DEFAULT_PRICING` (`shared/analysis/roi_calculator.py`) con fuente oficial y fecha de verificacion.
4. **Telemetria aditiva (opcion b, confirmada por S1/S4; `SPEC-125 FR-020`):**
   - **Solo agregar, sin romper `usage`:** `UsageTracker.snapshot()` conserva intactos `calls`, `prompt_tokens`, `completion_tokens` y `total_tokens` (mantiene 100% compatibles las aserciones exactas de `tests/test_shared_usage.py` y el costeo contra corridas historicas). Se agrega un snapshot separado (`telemetry_snapshot()`) y una clave aditiva (`telemetry`) en el JSON de `dspy_gepa_poc/scripts/baseline_only.py` y `gepa_standalone/scripts/baseline_only.py`.
   - **Latencia de la llamada pura:** medir `time.perf_counter()` alrededor de `_raw_completion()` dentro de `checked_response()` (`shared/llm/call.py`), registrando solo la duracion del intento HTTP exitoso (`latencies_s`, `latency_mean_s`, `latency_p50_s`, `latency_p95_s`) y contando reintentos aparte (`retries`), de modo que ni `BATCH_COOLDOWN` ni backoffs/429 contaminen el `p95`.
   - **Desglose de pensamiento y control de invalidez:** registrar `reasoning_tokens` (de `usage.completion_tokens_details.reasoning_tokens`) y `reasoning_zero_calls` (llamadas donde llego `0` o `None`) por rol en `telemetry_snapshot()`.
5. **Suite de tests (sin red):**
   - `tests/test_gemini_rules.py`: los cuatro caminos HTTP sin red con `gemini-helium` verificando que **`temperature` nunca aparece en el cuerpo enviado** incluso cuando la config o DSPy (`Request` / `n>1` / `JSONAdapter`) la fijan; `JSONAdapter` (`FR-019`), `thinking=off` rechazado, `xhigh` aceptado, **`max` rechazado en `validate_params` aunque el servidor lo acepte**, y test explicito de que `-latest` (`gemini-helium-latest`) y variantes excluidas (`-live`, `-image`, `-tts`, `-audio`) siguen quedando fuera de las reglas.
   - `tests/test_shared_analysis.py`: agregar `gemini-helium` a `test_gemini_models_have_a_price_and_never_warn`.
   - `tests/test_shared_usage.py`: tests de la telemetria aditiva (`reasoning_tokens`, `reasoning_zero_calls`, `latencies_s`, `p50`/`p95`, reintentos separados), sin alterar los tests vigentes de `snapshot()`.
6. **Gate obligatorio:** `./shared/utils/ci_local.sh` MUST pasar en verde antes de cualquier llamada por el pipeline.

---

## 4. Fase 1 — Pilotos por el pipeline

Dos frentes de piloto completos a traves de los entry points reales (siempre `python -m` desde `.venv`, **tras commitear la Fase 0** para que cada corrida quede asociada a un commit trazable):

1. **Piloto TASK (`baseline_only`, `3` corridas en `H1`):**
   - `2` repeticiones consecutivas de `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`--split test`, `test=30`) con `LLM_MODEL_TASK=gemini/gemini-helium`, `LLM_EFFORT_TASK=low`, `LLM_MAX_TOKENS_TASK=65536`. Verifican juntos: (i) **pensamiento activo en todas las llamadas** (`reasoning_zero_calls == 0`, blindaje contra `temperature`), (ii) **ausencia de cache** (latencias reales no cercanas a cero y variacion en respuestas/tokens entre ambas corridas), y (iii) si se activa fallback a `JSONAdapter` (`calls > 30` / aviso en log, `D-049`).
   - `1` corrida adicional de la misma config con **`LLM_EFFORT_TASK=high`** (`LLM_MAX_TOKENS_TASK=65536`), el nivel por defecto de Google que tambien usan `H1` y `H2`, para verificar ausencia de truncamientos, `reasoning_zero_calls == 0`, latencia `p95`, tasa de fallback `JSONAdapter` y costo real antes de abrir los lotes.
2. **Piloto REFLECTION (`GEPA` dentro de DSPy, config fija de `H4`):**
   - `1` corrida de `dspy_gepa_poc/configs/flujo_intents_triage_factibilidad.yaml` (`max_metric_calls: 60`, minimo operativo para `val=24`; misma ruta exacta que `H4`) con `LLM_MODEL_TASK=azure/gpt-4.1-mini`, `LLM_MODEL_REFLECTION=gemini/gemini-helium`, `LLM_EFFORT_REFLECTION=medium` y `LLM_MAX_TOKENS_REFLECTION=32000` (referencia `S4`: `~15s` y `~$0.031` por reflexion; costo estimado de la corrida `~$0.15–$0.20 USD`). Verifica en API real la separacion de credenciales Azure+Gemini (`SPEC-106`), `0` truncamientos, `reasoning_zero_calls == 0` en `reflection` y activacion o no de fallback `JSONAdapter`.

**Criterios Go / No-Go para pasar a Fase 2:**
- `0` errores `4xx`.
- `0` casos `NE`.
- Fallos de parseo DSPy / tasa de fallback a `JSONAdapter` (`D-049`) `< 5%` (y reportada aparte).
- `0` truncamientos (`presupuesto.task` y `presupuesto.reflection`, tanto en `low` como en `high` y `medium`).
- **Control de pensamiento (`S1b`):** `reasoning_tokens > 0` en el 100% de las llamadas de `low`/`medium`/`high` (`reasoning_zero_calls == 0`). Una corrida con ceros o `None` se invalida y MUST NOT promediarse.
- **Control de cache:** desactivada en codigo (`shared/llm/dspy_lm.py:331` fija `cache=False` y `num_retries=0`, `SPEC-105 FR-009` rechaza `LLM_CACHE=true` / `models.cache: true`; `gepa_standalone` pasa por `shared.llm.call.checked_response`, sin cache) y corroborada empiricamente en el piloto TASK.
- Proyeccion de costo de la Fase 2 recalculada con tokens reales medidos (incluyendo `high`) dentro del rango aprobado.

---

## 5. Fase 2 — Nucleo experimental

### 5.1 Matriz de brazos

| Brazo | Subproyecto / Config / Dataset | Modo y prompts | Rol / `effort` | N | Que responde |
|---|---|---|---|---:|---|
| **H1** | `dspy_gepa_poc` / `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`test=30`) | `baseline_only` (prompt semilla) | `TASK`: `low` y `high` (`LLM_MAX_TOKENS_TASK=65536`) | `5` por nivel (`10` total) | Nivel, varianza, fugas `Negro->Rojo`, tokens, latencia y `Prod / 1k` frente a `4-hydrogen` y `4-neon` |
| **H2** | `dspy_gepa_poc` / `flujo_intents_triage_factibilidad.yaml` sobre `flujo_intents_triage_factibilidad_blind_v1.csv` (`36+1` casos ciegos) | `baseline_only` (prompt semilla) | `TASK`: `low` y `high` (`LLM_MAX_TOKENS_TASK=65536`) | `5–10` por nivel | Caso mas dificil sin optimizar: rendimiento por subgrupo (`core` vs `frontera`), Macro-F1 y si supera `83.5%` en frontera |
| **H5** | `dspy_gepa_poc` / `dynamic_cv_extraction_v3.yaml` (`test`) | `baseline_only`: (a) prompt semilla, (b) `optimized_program.json` congelado de `T=3.8-flash / R=4-hydrogen`, (c) `optimized_program.json` congelado de `T=3.5-flash-lite / R=4-hydrogen` | `TASK`: `low` | `3–5` por prompt | Control de regresion en extraccion estructurada y transferencia de prompts ya optimizados por `4-hydrogen` |
| **H6** | `gepa_standalone` / `cv_triage_v3.yaml` (`test=24`) | `baseline_only`: (a) prompt semilla, (b) `final_prompt.txt` congelado de `T=3.5-flash-lite / R=4-hydrogen`, (c) `final_prompt.txt` congelado de `T=4.1-mini / R=4-neon` | `TASK`: `low` | `3–5` por prompt | Control de regresion y transferencia de prompts (`test=24` saturado por `D-048`, no se usa para rankear modelos) |
| **Control de tokens** | Mismos prompts y splits de `H1` y `H2` con `gemini/gemini-4-hydrogen` en la **misma ventana de tiempo** | `baseline_only` | `TASK`: `low` | `2–3` por caso | Control simultaneo sin drift temporal para verificar la reduccion anunciada de `~40%` en tokens de salida |
| **H4** | `dspy_gepa_poc` / `flujo_intents_triage_factibilidad.yaml` + evaluacion ciega de los prompts en `flujo_intents_triage_factibilidad_blind_v1.csv` | `seed_protocol` + `baseline_only --program` | `REFLECTION`: `medium` (`LLM_MAX_TOKENS_REFLECTION=32000`), `TASK`: `azure/gpt-4.1-mini` | `5` | Calidad como profesor de un modelo menor en set ciego (comparable en encuadre con `sonnet`, `4-neon`, `4-carbon` y `fable`) |
| **H3** *(opcional)* | `gepa_standalone` / `fast_gate_v1.yaml` | `seed_protocol` | `REFLECTION`: `medium` (`LLM_MAX_TOKENS_REFLECTION=32000`), `TASK`: `azure/gpt-4.1-mini` | `3` | Segundo punto como profesor; primer brazo en recortarse si el gasto se acerca al tope |

> **Precision sobre artefactos congelados en `H5` y `H6`:** en `dspy_gepa_poc/results/runs/cv_extraction_v3_*` no existen corridas con `T=gemini-4-hydrogen` (`4-hydrogen` actuo como profesor); los programas congelados Gemini disponibles en disco son `5` runs de `T=3.8-flash + R=4-hydrogen` (p. ej. `cv_extraction_v3_20261205_194944/optimized_program.json`) y `5` runs de `T=3.5-flash-lite + R=4-hydrogen` (p. ej. `cv_extraction_v3_20261205_180651/optimized_program.json`). En `gepa_standalone/results/runs/cv_triage_v3/` existen `5` runs de `T=3.5-flash-lite + R=4-hydrogen` (p. ej. `2026-12-05_182046_fb46774d/final_prompt.txt`) y `5` runs de `T=4.1-mini + R=4-neon` (p. ej. `2026-12-18_200920_5600a50f/final_prompt.txt`). Al iniciar `H5`/`H6` se fija el Run ID mediano de cada grupo y se registra en la tabla de trazabilidad.

### 5.2 Invariantes operativos

- **Invocacion:** siempre `python -m` usando el `.venv` del repo (`dspy_gepa_poc.scripts.baseline_only`, `gepa_standalone.scripts.baseline_only`, `shared.utils.seed_protocol`).
- **Control de tasa (`SPEC-115`):** `BATCH_COOLDOWN=5` y `--jobs 1`.
- **Credenciales por entorno (`SPEC-106`):** en `H4` y `H3` (`T=azure/gpt-4.1-mini`, ancla Azure), inyectar `LLM_API_KEY=<azure>` y `LLM_API_KEY_REFLECTION=<gemini>` por entorno sin modificar los `.env` permanentes.
- **Orden de ejecucion de Fase 2:** primero lotes `TASK` en `baseline_only` (`H1`, `H2`, `H5`, `H6`) intercalados con el `Control de tokens` (`4-hydrogen` en la misma ventana), despues `H4` (+ evaluacion ciega) y por ultimo `H3` solo si hay margen presupuestario.
- **Telemetria (`reasoning_tokens` y latencia `p95`):** se habilita en Fase 0 de forma estrictamente aditiva (`telemetry_snapshot()` en `shared/llm/usage.py` + medicion de intento HTTP exitoso en `shared/llm/call.py` + clave `telemetry` en el JSON de `baseline_only`), manteniendo intactos `calls`, `prompt_tokens` y `completion_tokens` en `usage`. Si S1/S4 muestran que `litellm==1.108.5` no expone `completion_tokens_details.reasoning_tokens`, se instrumentan solo latencia por llamada (`mean`/`p50`/`p95`) y conteo de reintentos.
- **Cache de LM:** desactivada por construccion en ambos motores (`shared/llm/dspy_lm.py:331` fija `cache=False`, `SPEC-105 FR-009` rechaza `cache=true`; `gepa_standalone` pasa por `shared.llm.call.checked_response`, sin cache) y verificada empiricamente en el piloto TASK de Fase 1.

---

## 6. Fase 3 — Analisis descriptivo y cierre documental

1. **Metricas principales con IC 95% por bootstrap (`10,000` replicas):**
   - Exactitud (`Rob`) y desvio estandar entre corridas (`SD`).
   - Tokens de entrada, salida (y pensamiento, segun telemetria habilitada) por llamada.
   - Latencia media (y `p95` si se captura por llamada).
   - Costo por `1,000` llamadas (`Prod / 1k`) y costo por corrida de optimizacion (`Opt $/run`).
   - Tasas de error (`4xx`, `429`), truncamientos (`presupuesto.*`), casos `NE` y **tasa de fallback a `JSONAdapter` por separado (`D-049`)** (en `gemini-helium` el fallback envia el esquema como texto en `contents` y no como `response_json_schema` nativo, por lo que una tasa alta podria sesgar la comparacion contra referencias numeradas).
2. **Analisis especifico de `H2` y `H4` (set ciego `blind_v1`):**
   - `python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind --bootstrap-reps 10000 --seed 42` (exactitud, Macro-F1, recall `A/B/C`, `core` vs `frontera`, pares minimos y regimen estricto vs indulgente).
3. **Verificacion `SPEC-100` / `SPEC-111` para `H4` (y `H3`):**
   - `python -m shared.utils.seed_protocol --report-only` sobre los configs corridos.
4. **Comparacion inferencial unica (control simultaneo de tokens):**
   - Bootstrap del ratio y diferencia de `completion_tokens/call` (y latencia) entre `gemini-helium (low)` y `gemini-4-hydrogen (low)` medidos en la misma ventana de tiempo en `H1` y `H2`.
   - Todas las referencias historicas de otros modelos (`4-hydrogen` previo, `4-neon`, `3.8-flash`, `3.5-flash-lite`, `haiku-5-5`, `sonnet-5-5`, `fable-5-2`) se reportan exclusivamente como contexto descriptivo.
5. **Cierre documental:**
   - Completar la trazabilidad de `Run IDs` y costos reales en este documento.
   - Crear `docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md` e indexarlo en `00-INDEX.md`.
   - Actualizar `specs/SPECS_REGISTRY.md` y `historial/sdd.md` por la enmienda de `SPEC-125`, cerrando con `[SDD-Check]`.

---

## 7. Registro de trazabilidad (a completar durante la ejecucion)

| Fase / Brazo | Fecha | Config / Script | Modelo y `effort` | N | Run IDs / JSONs | Costo real USD | Notas |
|---|---|---|---|---:|---|---:|---|
| Fase previa (`S1`..`S5` + desambig.) | 2026-12-19 | prueba directa `litellm==1.108.5` | `gemini/gemini-helium` (`low`, `medium`, `high`, `xhigh`, `max`, `budget=0`) + `azure/gpt-4.1-mini` | 14 calls | `docs/experiments/evidencia/smoke_helium_2026-12-19.json` | `$0.0569` | `reasoning_tokens` y `text_tokens` confirmados en `usage.completion_tokens_details`; `S4` reflexion `medium/32k` OK (`15.32s`, `in=1785`, `out=3802` = `2782` reason + `1020` text, `finish=stop`, `$0.0312`); `S1b` `temperature=0.1` apago el pensamiento (`0` vs `106` tok); `S2a`/`D1` `thinkingBudget=0` apaga reasoning (deprecado -> `off=None`, ver `I-004`); `S2b`/`D5` `max` aceptado por enum sin traduccion documentada (se rechaza en `validate_params`); tarifa `$1.50/$7.50` confirmada en `ai.google.dev/gemini-api/docs/pricing` |
| Fase 1 (pilotos) | pendiente | `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`baseline_only`) + `flujo_intents_triage_factibilidad.yaml` (`reflexio_declarativa`) | `TASK` (`low` x2, `high` x1) + `REFLECTION` (`medium` x1) | 4 | - | - | - |
| `H1` | pendiente | `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` | `low`, `high` | 5+5 | - | - | - |
| `H2` | pendiente | `flujo_intents_triage_factibilidad.yaml` (`blind_v1`) | `low`, `high` | 5-10 x2 | - | - | - |
| `H5` | pendiente | `dynamic_cv_extraction_v3.yaml` | `low` (3 prompts) | 3-5 x3 | - | - | - |
| `H6` | pendiente | `cv_triage_v3.yaml` | `low` (3 prompts) | 3-5 x3 | - | - | - |
| Control tokens | pendiente | `H1` + `H2` (`gemini-4-hydrogen`) | `low` | 2-3 x2 | - | - | - |
| `H4` | pendiente | `flujo_intents_triage_factibilidad.yaml` + `blind_v1` | `R=medium`, `T=4.1-mini` | 5 | - | - | - |
| `H3` *(opcional)* | pendiente | `fast_gate_v1.yaml` | `R=medium`, `T=4.1-mini` | 3 | - | - | - |
