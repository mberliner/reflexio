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

Estado: **100% cerrado (`Fase previa` + `Fase 0` [`dbdeba7`] + `Fase 1` + `Fase 2` completa incl. `H3` + `Fase 3`; `$11.3075 USD` reales; `0` errores/`429`/`NE`/truncamientos/retries/`JSONAdapter` fallbacks)**
Fecha de apertura: `2026-12-19`
Fecha de cierre: `2026-12-19`
Stack congelado objetivo: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`
Tarifa oficial verificada (`https://ai.google.dev/gemini-api/docs/pricing`, `2026-12-19`): Standard Paid Tier **`$1.50` input / `$7.50` output** por 1M tokens (thinking incluido; sin tramo por largo de prompt)
Gasto real total acumulado: **`$11.3075 USD`** *(suma exacta del extracto versionado; redondeado por tanda: `$0.0569` Fase previa + `$1.1207` Fase 1 + `$3.4572` Tanda 2A + `$3.2777` Tanda 2B + `$1.8234` Tanda 2C + `$0.6756` Tanda 2D + `$0.8961` Tanda 2E `H3`)*

Analisis consolidado de resultados y recomendaciones operativas: `docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md`.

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
- **Blindaje critico de `temperature` (`S1b`):** con `temperature=0.1` y `thinkingLevel="low"`, `gemini-helium` devolvio **`0` (`None`) tokens de pensamiento** frente a `106` sin `temperature` (`S1`), sin ningun error HTTP. Dado que DSPy envia `temperature` por defecto, el perfil MUST omitir `temperature` en todos los caminos HTTP (DSPy, GEPA standalone, `JSONAdapter`), y el criterio inicial fijo que todo piloto y lote en `low`/`medium`/`high` MUST mostrar `reasoning_tokens > 0` en el 100% de las llamadas (`reasoning_zero_calls == 0`), invalidando cualquier corrida con ceros *(enmendado post-hoc para `low` tras inspeccionar los datos de Fase 2; ver Seccion 4.1)*.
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
- **Control de pensamiento (`S1b`, criterio pre-corrida):** `reasoning_tokens > 0` en el 100% de las llamadas de `low`/`medium`/`high` (`reasoning_zero_calls == 0`). Una corrida con ceros o `None` se invalida y MUST NOT promediarse *(enmendado post-hoc para `low` en la Seccion 4.1 tras ver los datos de Fase 2)*.
- **Control de cache:** desactivada en codigo (`shared/llm/dspy_lm.py:331` fija `cache=False` y `num_retries=0`, `SPEC-105 FR-009` rechaza `LLM_CACHE=true` / `models.cache: true`; `gepa_standalone` pasa por `shared.llm.call.checked_response`, sin cache) y corroborada empiricamente en el piloto TASK.
- Proyeccion de costo de la Fase 2 recalculada con tokens reales medidos (incluyendo `high`) dentro del rango aprobado.

### 4.1 Enmienda post-hoc del criterio de invalidez (`2026-12-19`, con datos de Fase 2 a la vista)

El criterio pre-corrida de invalidar cualquier corrida con `reasoning_zero_calls > 0` **se enmendo despues de observar los datos de Fase 2**, por las siguientes razones verificadas:

- Con el criterio literal, casi todas las corridas en `low` de `H1` (`5/150`, `3.3%`), `H2` (`61/185`, `33.0%`), `H5` (`14–29/72`, `19.4%–40.3%`) y `H6` (`7–28/72`, `9.7%–38.9%`) habrian quedado descartadas.
- En el 100% de las corridas se verifico `temperature_omitted=True` (`0` `DeprecationWarning` en logs), mientras que con la misma ruta HTTP `gemini-helium (high)` tuvo `0/335` (`0.0%`), `gemini-helium (medium)` en `REFLECTION` tuvo `0/24` (`0.0%`) y `gemini-4-hydrogen (low)` tuvo `0/201` (`0.0%`). Esto descarta una fuga de `temperature` en el cliente y apunta a supresion adaptativa del pensamiento en `low` del lado del servidor.
- **Criterio enmendado aplicado al cierre:** una corrida se invalida si `temperature_omitted=False` (fuga de `temperature`) o si presenta supresion global del pensamiento en `high`/`medium` o en el 100% de las llamadas; las tasas parciales de `reasoning_zero_calls` en `low` se conservan y MUST reportarse explicitamente en cada brazo.
- **Limite de verificacion por caso (`D-051`):** `SPEC-125 FR-020` registro `reasoning_tokens` y `reasoning_zero_calls` **agregados por corrida** y no por llamada (`reasoning_tokens_per_call`), por lo que **no se puede verificar directamente si las llamadas sin pensamiento caen siempre en los mismos `case_id`**. Como proxy indirecto, usando `latencies_s` (alineado 1:1 con `cases` porque todos los configs corrieron con `num_threads=1` y `extra_calls=0`, reproducible con `shared.utils.analyze_helium_campaign`), se observa un patron mixto: varios casos son consistentemente rapidos entre corridas (p. ej. `H2` `BLD-FAC-23` mediana `2.82s [1.70..3.46]`, `BLD-FAC-29` `3.41s [2.89..3.90]`; `H6` `test:19` `1.18s [1.04..1.62]`, ratio `between/within` `1.02–1.10` en los prompts optimizados de `H6`), pero en `H1`, `H2`, `H5` y `H6` semilla la varianza intra-caso supera a la inter-caso (`between/within` `0.38–0.81`, p. ej. `BLD-FAC-03 [2.31..8.50s]`, `test:10 [0.94..2.81s]`). La hipotesis de pensamiento adaptativo es consistente con la telemetria, pero su repetibilidad exacta por caso queda abierta como deuda `D-051` en `historial/sdd.md`.

---

## 5. Fase 2 — Nucleo experimental

### 5.1 Matriz de brazos

| Brazo | Subproyecto / Config / Dataset | Modo y prompts | Rol / `effort` | N | Que responde |
|---|---|---|---|---:|---|
| **H1** | `dspy_gepa_poc` / `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`test=30`) | `baseline_only` (prompt semilla) | `TASK`: `low` y `high` (`LLM_MAX_TOKENS_TASK=65536`) | `5` por nivel (`10` total) | Nivel, varianza, fugas `Negro->Rojo`, tokens, latencia y `Prod / 1k` frente a `4-hydrogen` y `4-neon` |
| **H2** | `dspy_gepa_poc` / `flujo_intents_triage_factibilidad.yaml` sobre `flujo_intents_triage_factibilidad_blind_v1.csv` (`36+1` casos ciegos) | `baseline_only` (prompt semilla) | `TASK`: `low` y `high` (`LLM_MAX_TOKENS_TASK=65536`) | **`5` por nivel** *(regla a priori: subir a `10` solo si la semi-amplitud del IC 95% de `high - low` supera `±5 pp`)* | Caso mas dificil sin optimizar: rendimiento por subgrupo (`core` vs `frontera`), Macro-F1 y si supera `83.5%` en frontera |
| **H5** | `dspy_gepa_poc` / `dynamic_cv_extraction_v3.yaml` (`test`) | `baseline_only`: (a) prompt semilla, (b) `54955875` (`cv_extraction_v3_20261205_194944/optimized_program.json`, `T=3.8-flash / R=4-hydrogen`), (c) `e7dec25c` (`cv_extraction_v3_20261205_180200/optimized_program.json`, `T=3.5-flash-lite / R=4-hydrogen`) | `TASK`: `low` | `3` por prompt (`9` total) | Control de regresion en extraccion estructurada y transferencia de prompts optimizados para otro modelo |
| **H6** | `gepa_standalone` / `cv_triage_v3.yaml` (`test=24`) | `baseline_only`: (a) prompt semilla, (b) `7f48202f` (`cv_triage_v3/2026-12-05_181817_4d6ae41c/final_prompt.txt`, `T=3.5-flash-lite / R=4-hydrogen`), (c) `5d68bf9c` (`cv_triage_v3/2026-12-18_192603_0150858c/final_prompt.txt`, `T=4.1-mini / R=4-neon`) | `TASK`: `low` | `3` por prompt (`9` total) | Control de regresion y transferencia de prompts (`test=24` saturado por `D-048`, no se usa para rankear modelos) |
| **Control de tokens** | Mismos prompts y splits de `H1` y `H2` con `gemini/gemini-4-hydrogen` **intercalado corrida a corrida** con `gemini-helium` en la misma ventana de tiempo | `baseline_only` | `TASK`: `low` (`LLM_MAX_TOKENS_TASK=65536`) | `3` por caso (`6` total) | Control simultaneo real (absorbe drift del proveedor) para verificar la reduccion anunciada de `~40%` en tokens de salida |
| **H4** | `dspy_gepa_poc` / `flujo_intents_triage_factibilidad.yaml` (`max_metric_calls: 60`) + evaluacion ciega de los prompts en `flujo_intents_triage_factibilidad_blind_v1.csv` | `seed_protocol` + `baseline_only --program` | `REFLECTION`: `medium` (`LLM_MAX_TOKENS_REFLECTION=32000`), `TASK`: `azure/gpt-4.1-mini` | `5` *(incluye `03d84b21`)* | Calidad como profesor de un modelo menor en set ciego (comparable con `sonnet`, `4-neon`, `4-carbon` y `fable` bajo igual presupuesto; nota de lectura: con `budget=60` sobre `val=24`, cada semilla equivale a `~1` propuesta de prompt, por lo que `N=5` mide `~5` propuestas y no 5 optimizaciones largas) |
| **H3** *(opcional)* | `gepa_standalone` / `fast_gate_v1.yaml` | `seed_protocol` | `REFLECTION`: `medium` (`LLM_MAX_TOKENS_REFLECTION=32000`), `TASK`: `azure/gpt-4.1-mini` | `3` | Segundo punto como profesor; primer brazo en recortarse si el gasto se acerca al tope |

> **Precision sobre artefactos congelados en `H5` y `H6`:** en `dspy_gepa_poc/results/runs/cv_extraction_v3_*` no existen corridas con `T=gemini-4-hydrogen` (`4-hydrogen` actuo como profesor); los programas congelados Gemini disponibles en disco son `5` runs de `T=3.8-flash + R=4-hydrogen` (p. ej. `cv_extraction_v3_20261205_194944/optimized_program.json`) y `5` runs de `T=3.5-flash-lite + R=4-hydrogen` (p. ej. `cv_extraction_v3_20261205_180651/optimized_program.json`). En `gepa_standalone/results/runs/cv_triage_v3/` existen `5` runs de `T=3.5-flash-lite + R=4-hydrogen` (p. ej. `2026-12-05_182046_fb46774d/final_prompt.txt`) y `5` runs de `T=4.1-mini + R=4-neon` (p. ej. `2026-12-18_200920_5600a50f/final_prompt.txt`). Al iniciar `H5`/`H6` se fija el Run ID mediano de cada grupo y se registra en la tabla de trazabilidad.

### 5.2 Invariantes operativos

- **Invocacion:** siempre `python -m` usando el `.venv` del repo (`dspy_gepa_poc.scripts.baseline_only`, `gepa_standalone.scripts.baseline_only`, `shared.utils.seed_protocol`).
- **Control de tasa (`SPEC-115`):** `BATCH_COOLDOWN=5` y `--jobs 1`.
- **Credenciales por entorno (`SPEC-106`):** en `H4` y `H3` (`T=azure/gpt-4.1-mini`, ancla Azure), inyectar `LLM_API_KEY=<azure>` y `LLM_API_KEY_REFLECTION=<gemini>` por entorno sin modificar los `.env` permanentes.
- **Orden de ejecucion de Fase 2:** primero lotes `TASK` en `baseline_only` (`H1` y `H2`, **intercalando corrida a corrida** `gemini-helium` y el control `gemini-4-hydrogen`, despues `H5` y `H6`), luego `H4` (+ evaluacion ciega) y por ultimo `H3` solo si hay margen presupuestario.
- **Trazabilidad de artefactos:** toda corrida GEPA (`H4`, `H3`) MUST registrar tanto su `Run ID` como su **ruta de carpeta** (`dspy_gepa_poc/results/runs/...` o `gepa_standalone/results/runs/...`) para garantizar la localizacion directa de `optimized_program.json` / `final_prompt.txt`.
- **Telemetria (`reasoning_tokens` y latencia `p95`):** se habilita en Fase 0 de forma estrictamente aditiva (`telemetry_snapshot()` en `shared/llm/usage.py` + medicion de intento HTTP exitoso en `shared/llm/call.py` + clave `telemetry` en el JSON de `baseline_only`), manteniendo intactos `calls`, `prompt_tokens` y `completion_tokens` en `usage`. Si S1/S4 muestran que `litellm==1.108.5` no expone `completion_tokens_details.reasoning_tokens`, se instrumentan solo latencia por llamada (`mean`/`p50`/`p95`) y conteo de reintentos.
- **Cache de LM:** desactivada por construccion en ambos motores (`shared/llm/dspy_lm.py:331` fija `cache=False`, `SPEC-105 FR-009` rechaza `cache=true`; `gepa_standalone` pasa por `shared.llm.call.checked_response`, sin cache) y verificada empiricamente en el piloto TASK de Fase 1.

---

## 6. Fase 3 — Analisis descriptivo y cierre documental

1. **Metricas principales con IC 95% por bootstrap (`10,000` replicas):**
   - Exactitud (`Rob`) y desvio estandar entre corridas (`SD`).
   - Tokens de entrada, salida (y pensamiento, segun telemetria habilitada) por llamada.
   - Latencia media, `p50` y `p95` calculados sobre el **pool completo de todas las llamadas del brazo** (nunca promediando los `p95` individuales de corridas de 30 llamadas).
   - Costo por `1,000` llamadas (`Prod / 1k`) y costo por corrida de optimizacion (`Opt $/run`).
   - Tasas de error (`4xx`, `429`), truncamientos (`presupuesto.*`), casos `NE` y **tasa de fallback a `JSONAdapter` por separado (`D-049`)** (en `gemini-helium` el fallback envia el esquema como texto en `contents` y no como `response_json_schema` nativo, por lo que una tasa alta podria sesgar la comparacion contra referencias numeradas).
2. **Analisis especifico de `H2` y `H4` (set ciego `blind_v1`):**
   - `python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind --bootstrap-reps 10000 --seed 42` (exactitud, Macro-F1, recall `A/B/C`, `core` vs `frontera`, pares minimos y regimen estricto vs indulgente).
3. **Verificacion `SPEC-100` / `SPEC-111` para `H4` (y `H3`):**
   - `python -m shared.utils.seed_protocol --report-only` sobre los configs corridos.
4. **Comparacion inferencial unica (control simultaneo de tokens y latencia) y script reproducible:**
   - **Reproducibilidad sin `**/results/` (gitignored):** `python -m shared.utils.analyze_helium_campaign` analiza el extracto compacto versionado `docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json` (regenerable localmente en solo lectura con `--build-extract`).
   - **Latencia de llamada:** **bootstrap jerarquico pareado (`casos x corridas`, `10,000` replicas, `seed=42`)**, respetando el anidamiento de llamadas dentro de los mismos casos (`30` en `H1`, `37` en `H2`).
   - **Tokens y costo (`out/call`, `reason/call`, `text/call`, `Prod / 1k`):** dado que `FR-020` agrega tokens por corrida y no por caso (`D-051`), se reportan IC 95% por bootstrap a nivel de corrida + **test de permutacion exacto bilateral conservador** (`2 * min(p_le, p_ge)` sobre las `C(n_h + n_c, n_h)` particiones).
   - Todas las referencias historicas de otros modelos (`4-hydrogen` previo, `4-neon`, `3.8-flash`, `3.5-flash-lite`, `haiku-5-5`, `sonnet-5-5`, `fable-5-2`) se reportan exclusivamente como contexto descriptivo.
5. **Cierre documental:**
   - Completar la trazabilidad de `Run IDs` y costos reales en este documento.
   - Crear `docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md` e indexarlo en `00-INDEX.md`.
   - Actualizar `docs/DEVELOPMENT.md`, `docs/IDEAS.md`, `specs/SPECS_REGISTRY.md` y `historial/sdd.md`, cerrando con `[SDD-Check]`.

---

## 7. Registro de trazabilidad (a completar durante la ejecucion)

| Fase / Brazo | Fecha | Config / Script | Modelo y `effort` | N | Run IDs / JSONs | Costo real USD | Notas |
|---|---|---|---|---:|---|---:|---|
| Fase previa (`S1`..`S5` + desambig.) | 2026-12-19 | prueba directa `litellm==1.108.5` | `gemini/gemini-helium` (`low`, `medium`, `high`, `xhigh`, `max`, `budget=0`) + `azure/gpt-4.1-mini` | 14 calls | `docs/experiments/evidencia/smoke_helium_2026-12-19.json` | `$0.0569` | `reasoning_tokens` y `text_tokens` confirmados en `usage.completion_tokens_details`; `S4` reflexion `medium/32k` OK (`15.32s`, `in=1785`, `out=3802` = `2782` reason + `1020` text, `finish=stop`, `$0.0312`); `S1b` `temperature=0.1` apago el pensamiento (`0` vs `106` tok); `S2a`/`D1` `thinkingBudget=0` apaga reasoning (deprecado -> `off=None`, ver `I-004`); `S2b`/`D5` `max` aceptado por enum sin traduccion documentada (se rechaza en `validate_params`); tarifa `$1.50/$7.50` confirmada en `ai.google.dev/gemini-api/docs/pricing` |
| Fase 1 (pilotos) | 2026-12-19 | `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`baseline_only`) + `flujo_intents_triage_factibilidad.yaml` (`reflexio_declarativa`, commit `dbdeba7`) | `TASK` (`low` x2, `high` x1) + `REFLECTION` (`medium` x1) | 4 | `dspy_gepa_poc/results/baselines/helium_pilot/h1_{low_r1,low_r2,high_r1}.json`; `03d84b21` (`dspy_gepa_poc/results/runs/flujo_intents_triage_factibilidad_20261219_103758/`) | `$1.1207` | **GO:** `0` `4xx`/`429`/`NE`/truncamientos/retries/`JSONAdapter` fallbacks; `reasoning_zero_calls=0` en 100% de llamadas Gemini (`90/90` TASK + `1/1` REFLECTION); no-cache confirmada (`30/30` textos distintos entre `low_r1` y `low_r2`); `H1 low`: `95.00%` (2/2, `28/30` color, `0 N->R`, `592` reason + `171` text tok/call, `$7.87/1k`); `H1 high` (`n=1`, accuracy `91.67%` por `TC-R-03` `Rojo->Negro` a confirmar con `N=5`; costo/pensamiento ya medidos sobre 90 llamadas: `1,870` reason `90.5%` + `197` text, `~3.2x` pensamiento, `~2x` latencia y costo `$17.65/1k`); `Prof` (`03d84b21`): `79.17 -> 87.50 -> 91.67%`, `prompt_changed=yes`, `1` reflexion (`2,218` reason + `865` text, `11.80s`), `$0.1191` |
| `H1` | 2026-12-19 | `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`baseline_only`, `dbdeba7`) | `helium` (`low`, `high`) | 5+5 *(incl. 3 pilotos)* | `dspy_gepa_poc/results/baselines/helium_phase2/h1/h1_{low,high}_r{1..5}.json` | `$2.7896` *(nuevos; total brazo `$3.7912`)* | `low`: **`95.00% SD 0.00`** (`p50=3.32s`, `p95=5.02s`, `$7.61/1k`, `zero_calls=5/150`); `high`: `93.67% SD 1.82` (`p95=15.08s`, `$17.66/1k`, `zero=0/150`); `0` fallbacks `JSONAdapter` |
| `H2` | 2026-12-19 | `flujo_intents_triage_factibilidad.yaml` (`blind_v1`, `baseline_only`, `dbdeba7`) | `helium` (`low`, `high`) | 5+5 | `dspy_gepa_poc/results/baselines/helium_phase2/h2_blind_v1/baseline_helium_{low,high}_r{1..5}.json` | `$2.6745` | `low`: **`100.0% SD 0.00`** (`front17=100%`, `p50=7.60s`, `p95=13.68s`, `$4.29/1k`, `zero=61/185`); `high`: **`100.0% SD 0.00`** (`p95=22.87s`, `$10.17/1k`, `zero=0/185`); regla a priori `delta=0.0 [0,0]` -> cerrado en `N=5`; `0` fallbacks `JSONAdapter` |
| `H5` | 2026-12-19 | `dynamic_cv_extraction_v3.yaml` (`baseline_only`, `dbdeba7`) | `helium` (`low`, 3 prompts) | 3x3 (`9`) | `dspy_gepa_poc/results/baselines/helium_phase2/h5/h5_{seed,prog_38flash_54955875,prog_flashlite_e7dec25c}_r{1..3}.json` | `$0.8735` | `seed`: `67.78%` (`$3.75/1k`); `54955875`: **`99.17% SD 0.00`** (`$4.39/1k`); `e7dec25c`: `92.50% SD 0.00` (`$4.00/1k`); `0` fallbacks `JSONAdapter` |
| `H6` | 2026-12-19 | `cv_triage_v3.yaml` (`baseline_only`, `dbdeba7`) | `helium` (`low`, 3 prompts) | 3x3 (`9`) | `gepa_standalone/results/baselines/helium_phase2/h6/h6_{seed,prompt_flashlite_7f48202f,prompt_4neon_5d68bf9c}_r{1..3}.json` | `$0.9499` | `seed`: **`100.0% SD 0.00`** (`p50=2.44s`, `p95=4.15s`, `$3.88/1k`); `7f48202f`: **`100.0% SD 0.00`** (`$4.49/1k`); `5d68bf9c` (`4.1-mini/neon`): `83.33% SD 0.00` (`-16.67 pp`, transferencia negativa) |
| Control tokens | 2026-12-19 | `H1` + `H2` intercalado (`baseline_only`, `dbdeba7`) | `gemini-4-hydrogen` (`low`) | 3+3 (`6`) | `helium_phase2/h1/h1_ctrl_4hyd_r{1..3}.json`; `helium_phase2/h2_blind_v1/baseline_4hydrogen_low_r{1..3}.json` | `$1.2708` | `H1`: `93.33% SD 0.00`, `703.1` out/call (`$7.42/1k`, paridad `out/call` `+0.4%`, `p_perm=1.000`; latencia pareada `-13.1%`, `p_hier=0.0014` en `3 vs 3` intercaladas, no concluyente `-8.5%`, `p_hier=0.1034` en `5 vs 3`); `H2`: `98.15%`, `531.1` out/call (`$5.43/1k`, `helium` `-29.9%` out / `-47.0%` reason / `-21.1%` costo, `p_perm=0.0357` [minimo posible `2/56`, rangos disjuntos]; latencia pareada `p_hier=0.888`) |
| `H4` | 2026-12-19 | `flujo_intents_triage_factibilidad.yaml` (`seed_protocol` + `blind_v1`, `dbdeba7`) | `R=helium` (`medium/32k`), `T=gpt-4.1-mini` | 5 *(incl. `03d84b21`)* | `03d84b21` (`dspy_gepa_poc/results/runs/flujo_intents_triage_factibilidad_20261219_103758/`), `3b0dcdeb` (`.../flujo_intents_triage_factibilidad_20261219_141352/`), `5954ccae` (`.../flujo_intents_triage_factibilidad_20261219_141632/`), `84fe03cf` (`.../flujo_intents_triage_factibilidad_20261219_141945/`), `cfdd7299` (`.../flujo_intents_triage_factibilidad_20261219_142238/`); evals en `helium_phase2/h2_blind_v1/prog_helium_*.json` | `$0.6756` *(4 seeds + 5 evals; total 5 seeds + evals `$0.7948`)* | `test=24`: `88.33% [66.7..95.8]`; **`blind_v1`: `80.56% SD 5.20`** (`Macro-F1 80.09%`, `Rec B 81.7%`, `Rec C 60.0%`, `C-b-front 0%`, `tarjeta 0/5`, `4/5 chg`); no supera el baseline historico de `gpt-4.1-mini` (`81.67%`); `1.2` R calls/run, `0` truncamientos, `0` `zero_calls`, `$0.126/run` |
| `H3` *(opcional, ejecutado en margen)* | 2026-12-19 | `fast_gate_v1.yaml` (`seed_protocol`, `dbdeba7`) | `R=helium` (`medium/32k`), `T=gpt-4.1-mini` | 3 | `a68f16dd` (`gepa_standalone/results/runs/fast_gate_v1/2026-12-19_143740_9539e151/`), `bd066b4c` (`.../2026-12-19_144324_47e08672/`), `3c83a9a3` (`.../2026-12-19_144803_7d054bbb/`) | `$0.8961` | **`Rob 84.72% [79.2..87.5]`** (`SD 4.81` muestral / `3.93` `seed_protocol`, `gap +3.66`); `6.0` R calls/run (`18` total), `4,013` out (`2,671` reason + `1,342` text; `-31%` vs `4-hyd` como contexto historico no simultaneo), `p50=13.73s` / `p95=19.14s`, `0` truncamientos, `0` `zero_calls`, `$0.299/run` |

---

```
[SDD-Check]
- Spec/doc leido: AGENTS.md, 00-INDEX.md, docs/SDD_PROTOCOLO.md, docs/DEVELOPMENT.md, specs/SPEC-125-proveedor-gemini.md, specs/SPECS_REGISTRY.md, historial/sdd.md, docs/IDEAS.md
- Incluye/Excluye verificado: si (caracterizacion descriptiva TASK low/high + REFLECTION medium en H1, H2, H5, H6, H4, H3 y control simultaneo 4-hydrogen; excluidos minimal, H7 RAG, text_to_sql y cv_profile_v3; 0 llamadas API adicionales en el cierre)
- Validaciones aplicadas: python -m shared.utils.analyze_helium_campaign sobre extracto versionado, ./shared/utils/ci_local.sh en verde (check_env_deps, ruff check, ruff format, bandit, pip-audit, pytest + cobertura), sin emoticones
- SSOT afectado: docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md, docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md, 00-INDEX.md, docs/DEVELOPMENT.md, docs/IDEAS.md, historial/sdd.md (SPEC-125 iter 6 ya cerrada en dbdeba7)
- Derivados a revisar: shared/utils/analyze_helium_campaign.py, docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json, tests/test_analyze_helium_campaign.py
- Deuda arrastrada: D-049 (JSONAdapter fallback textual en LiteLLM 1.108.5; 0 disparos), D-050 (saturacion de factibilidad_blind_v1 en 100% SD=0.00), D-051 (reasoning_tokens agregado por corrida en FR-020, sin desglose por case_id); ideas I-004 e I-005 en docs/IDEAS.md
- Riesgos/reservas: el criterio de invalidez de reasoning_zero_calls en low fue enmendado post-hoc con los datos a la vista (Seccion 4.1) y su repetibilidad por caso solo cuenta con proxy de latencia (D-051); H4 con budget=60 mide ~1 reflexion/corrida (6 propuestas) y solo sobre estudiante azure/gpt-4.1-mini; las referencias de otros modelos (salvo el control simultaneo 4-hydrogen en H1/H2) son contexto historico no simultaneo
```
