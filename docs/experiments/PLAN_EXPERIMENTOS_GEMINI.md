# Plan de experimentos — Mejoras con modelos Gemini (`gemini/`)

> **AVISO (2026-12-16) — resultados de RAG invalidos (`D-045`, `historial/sdd.md`):** el estudiante
> no recibia el contexto y el juez no recibia la respuesta ideal. MUST NOT usarse para decidir:
> `G4.1`..`G4.5`.
> Los numeros se conservan como registro historico.

Programa experimental para explorar mejoras de calidad, estabilidad y costo real
usando modelos `gemini/` (Google AI Studio, `SPEC-125`) como eje puro en ambos
subproyectos (`dspy_gepa_poc` y `gepa_standalone`), complementado con controles
hibridos puntuales para aislar el efecto de profesor y juez contra referencias
consolidadas de Anthropic y Azure.

> **Alcance SSOT:** este documento es el plan operativo y registro de trazabilidad
> por brazo (`Run IDs`, diseno, hipotesis, gates y tablas crudas). La sintesis
> ejecutiva transversal, la comparativa de costos de optimizacion vs produccion y
> la matriz de decision consolidada viviran, una vez ejecutado el programa, en
> `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`.

Estado: Programa 100% cerrado (`2026-12-06`) — **`G1`..`G6` + `G3d` + `G4.4`/`G4.5` completados** (`116` corridas en CSV + `4` pilotos `baseline_only` + `4` auditorias cruzadas `G4`; **`0` rate limits `429`**; **`$40.73 USD`** logueados / **`$44.87 USD`** incl. abortos `G3c.2` y pilotos B `G3d` en `DEFAULT_PRICING` 2027; **`$37.53 USD`** logueados / **`$41.67 USD`** factura real estimada dic-2026 — costos recalculados con `gpt-4.1-mini` a `$0.40/$1.60`). Sintesis ejecutiva y matriz de decision tri-proveedor cerradas en `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`, indexado en `00-INDEX.md` y deuda `D-043` registrada en `historial/sdd.md`.
Fecha base de datos: 2026-12-05 (referencias Anthropic `E1`..`E6.1`, Azure `2026-11-27`..`12-03` y verificacion real Gemini `SPEC-125` SC-003 del `2026-12-05`)
Referencias SSOT:
- Reglas por generacion, excepciones `effort`/`thinking` y hechos de librerias: `specs/SPEC-125-proveedor-gemini.md` y `docs/configuracion/LLM_CONFIG.md`
- Lista aprobada de modelos estables y cierre de verificacion real (`SC-003`): `specs/plans/PLAN_SPEC-125_proveedor_gemini.md` y `historial/sdd.md` (`2026-12-05`)
- Programa hermano de referencia (Anthropic `E1`..`E6.1`): `docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md` y `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`
- Roles intercambiables y regla de proveedor ancla: `specs/SPEC-106-roles-intercambiables.md`
- Comparabilidad por modelo, `effort`, `thinking` y librerias: `docs/PROTOCOLO_N_SEEDS.md` (`SPEC-100`, `SPEC-111`, `SPEC-125` FR-013)
- Precios vigentes por modelo (`DEFAULT_PRICING`): `shared/analysis/roi_calculator.py`
- Deuda abierta especifica de Gemini: `historial/sdd.md` (`D-040`, `D-041`, `D-042`, `D-043`)

---

## 1. Contexto y motivacion (evidencia al 2026-12-05)

El programa nace de cuatro hechos verificados tras el cierre de `SPEC-125`
(`2026-12-05`, 6 corridas reales en `Email Urgency`, gasto `$1.09 USD`, `0`
fallas, `0` esperas `429`, mismo stack congelado `dspy==3.5.0`, `gepa==0.1.4`,
`litellm==1.108.5`, `openai==3.57.0`) y el cierre del programa Anthropic
(`$26.91 USD` recalculado `2026-12-06`, 109 corridas):

1. **Razonamiento siempre activo y `temperature` fija en Gemini 3+ (`SPEC-125`):**
   `gemini-2.5-flash-lite` responde `404` con la clave de la cuenta ("no longer
   available to new users"), por lo que los seis modelos estables accesibles de la
   lista aprobada (`gemini-3.5-flash-lite`, `gemini-3.6-flash`, `gemini-3.8-flash`,
   `gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-carbon`) pertenecen a la
   generacion `3+`:
   - **No permiten apagar thinking** (`LLM_THINKING_<ROL>=off` falla al validar,
     `SPEC-125` FR-006). La palanca del estudiante es `LLM_EFFORT_TASK` en
     `{low, medium, high}` (`thinkingLevel`, `includeThoughts: false`); en
     profesores `gemini-4-hydrogen` y `gemini-4-neon` se habilita ademas `xhigh`.
   - **Omiten `temperature`** (`SPEC-125` FR-004, default `1.0` del proveedor) y
     elevan `max_tokens >= 16000` (FR-008). `SPEC-125` advierte que la temperatura
     fija en `1.0` puede elevar la varianza entre seeds: medir `SD` y rango con
     `N=5` es obligatorio.
2. **Asimetria economica inversa a Anthropic (`DEFAULT_PRICING` 2027 vs factura dic-2026):**
   - *Lado estudiante (mas caro por token de salida que `haiku-5-5`):*
     `gemini-3.5-flash-lite` cuesta **`$0.30 / $2.50`** por 1M tokens (`3x` input
     y **`5x` output** frente a `claude-haiku-5-5` `$0.10 / $0.50`, con el
     pensamiento sumado a `completion_tokens`). En `SC-003` (`Email Urgency`,
     `medium`), `3.5-flash-lite` emitio `249-287` out tok/call (`$0.063-$0.091/run`),
     y `3.6-flash`/`3.8-flash` emitieron `219-396` out tok/call. Como contrapartida,
     el input en `Email Urgency` DSPy resulto compacto (`291-360` tok/call frente a
     `650` de `haiku-5-5`): falta medir el ratio real de tokenizacion en espanol
     sobre CVs y fichas extensas (`CV Triage v3`, `Fast Gate rule`).
   - *Lado profesor (ventaja directa de precio y escalera Gen 4):*
     **`gemini-4-hydrogen`** cuesta **`$1.50 / $7.50`** (`-25%` mas barato por
     token que `claude-sonnet-5-5` `$2.00 / $10.00`), pertenece a la generacion 4,
     acepta `xhigh` y en `SC-003` emitio `914-1,030` out tok/call contenidos. Por
     encima viven **`gemini-4-neon`** (`$3.00 / $15.00`, `xhigh`) y
     **`gemini-4-carbon`** (`$4.00 / $20.00`, `low/medium/high`), que `PLAN_SPEC-125`
     reservo explicitamente para experimentos con presupuesto propio.
   - *Desfase de tarifa 2027 vs dic-2026 (`SPEC-125` Decisiones):*
     `DEFAULT_PRICING` registra la tarifa desde `2027-01-01` (`$1.50 / $7.50`) para
     `gemini-3.6-flash` y `gemini-3.8-flash`, pero hasta `2026-12-31` Google
     factura la mitad (`$0.75 / $3.75`). Todos los presupuestos de este plan se
     calculan en **`DEFAULT_PRICING` (2027)** para cuadrar con `run.json` y
     `Costo Real USD`, indicando ademas el desembolso real en dic-2026 cuando
     intervienen `3.6-flash` o `3.8-flash`.
3. **Techo multi-proveedor ya medido sobre el mismo stack (`2026-11-27`..`12-03`):**
   Gemini entra a medirse contra referencias completas `N=5..29` en los dos
   subproyectos: `haiku-5-5 high/adap` fija el techo de `fast_gate_rule_v1` en
   **`93.33%`** (`SD 1.49`, `$1.21/1k`), `haiku-5-5 low/adap` lidera `RAG`
   (**`82.50%`**, `$0.26/1k`), `Sentiment Hard ES` (**`96.00%`**, `$0.20/1k`),
   costo de produccion en los 8 casos medidos (`-23%` a `-51%` vs `gpt-4.1-mini`
   recalculado a `$0.40/$1.60`) y estabilidad en `GEPA CV Extraction/Triage`,
   mientras `gpt-4.1-mini` marca el techo de calidad en `CV Triage` DSPy
   (`100.0%` a `$1.42/1k`) y `sonnet-5-5 high` mejoro `fast_gate_v1` GEPA a
   **`88.33%`** (`SD 3.12`).
4. **Riesgos abiertos de `SPEC-125` sin estresar en `Email Urgency`:**
   `SC-003` corrio solo `6` corridas cortas y benignas. Quedan por verificar bajo
   carga real: (a) si los `429` sin header `Retry-After` (`D-040`) aparecen en
   tandas `N=5` o en paralelo por subproyecto; y (b) si el dataset legacy con
   etiqueta `"Negro"` (`fast_gate_v1.yaml` DSPy, `23` rechazos `filtro_salida` en
   `haiku-5-5`) dispara bloqueos de seguridad de Gemini o las deudas `D-041`
   (`400` de seguridad -> `BadRequestError`) y `D-042` (`200` con `blockReason`
   sin `usageMetadata` -> `KeyError`).

### Modelos aprobados de `SPEC-125` cubiertos por este plan

| Modelo (`gemini/<id>`) | `effort` aceptado | Tarifa `DEFAULT_PRICING` 2027 (in / out por 1M) | Factura dic-2026 | Rol en este plan |
|---|---|---|---|---|
| `gemini-3.5-flash-lite` | `low`, `medium`, `high` | `$0.30 / $2.50` | `$0.30 / $2.50` | Estudiante principal (`G1`, `G2`, `G4`, `G6`) y juez proxy (`G4.3`) |
| `gemini-3.6-flash` | `low`, `medium`, `high` | `$1.50 / $7.50` | `$0.75 / $3.75` | Contraste generacional de estudiante vs `3.8-flash` (`G5.2a`) |
| `gemini-3.8-flash` | `low`, `medium`, `high` | `$1.50 / $7.50` | `$0.75 / $3.75` | Contraste generacional (`G5.2b`), piloto techo Fast Gate (`G5.1a`) y diagnostico condicional (`G6.2`) |
| `gemini-4-hydrogen` | `low`, `medium`, `high`, **`xhigh`** | `$1.50 / $7.50` | `$1.50 / $7.50` | Profesor principal (`G1`, `G2`, `G3a/b`, `G4`, `G5`, `G6`), juez (`G4.2`) y piloto techo opcional (`G5.1b`) |
| `gemini-4-neon` | `low`, `medium`, `high`, **`xhigh`** | `$3.00 / $15.00` | `$3.00 / $15.00` | Contraste acotado de profesor premium (`G3c.1`) |
| `gemini-4-carbon` | `low`, `medium`, `high` | `$4.00 / $20.00` | `$4.00 / $20.00` | Contraste acotado de profesor tope de gama (`G3c.2`) |

> `gemini-2.5-flash-lite` (`$0.10/$0.40`) queda excluido de este plan por
> respuesta `404` de Google AI Studio con la clave de la cuenta (`SPEC-125`
> iteracion 4).

---

## 2. Reglas comunes de ejecucion (antes de lanzar cualquier caso)

- **Una sola variable por brazo (MUST):** cada brazo cambia exactamente un factor
  respecto de su referencia (`LLM_EFFORT_TASK`, `LLM_EFFORT_REFLECTION`, modelo de
  tarea, modelo de profesor o modelo/effort de juez). Los YAML MUST NOT modificarse
  entre brazos.
- **Tamano de lote y pilotos (SHOULD):** `N=5` seeds por brazo via
  `python -m shared.utils.seed_protocol`, excepto en pilotos `baseline_only`
  (`G1.0`, `G5.1`, que calibran tokens y techo antes de comprometer gasto GEPA) y
  en el diagnostico de seguridad `G6` (`N=3`). Un punto aislado (`N=1`) no permite
  concluir sobre calidad (especialmente con `temperature` fija en `1.0`).
- **Comparabilidad garantizada (`SPEC-100`, `SPEC-106`, `SPEC-111`, `SPEC-125` FR-013):**
  los lotes se comparan por terna de modelos + `(effort, thinking)` efectivos en
  `run.json` (para roles `gemini/` y `anthropic/`) + versiones de librerias
  (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`).
- **Configuracion de credenciales para Gemini puro e hibrido (MUST, `SPEC-106` FR-003 y `SPEC-125` FR-009):**
  al `2026-12-05`, ambos `.env` (`dspy_gepa_poc/.env` y `gepa_standalone/.env`)
  estan en modo hibrido: `LLM_API_KEY` tiene la clave de Gemini (proveedor ancla
  por `LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite`), `LLM_API_BASE` conserva el
  endpoint residual de Azure (no se envia a Gemini pero emite aviso al arrancar),
  y **`LLM_API_KEY_REFLECTION` (y `LLM_API_KEY_JUDGE` en `gepa_standalone`)
  contienen la clave de Anthropic**. Sobreescribir solo
  `LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen` sin limpiar
  `LLM_API_KEY_REFLECTION` enviaria la clave de Anthropic a Google AI Studio
  (falla de autenticacion). Antes de lanzar cualquier lote Gemini puro, MUST
  hacerse una de dos opciones:
  1. **Opcion 1 (recomendada para tandas largas):** poner el `.env` del subproyecto
     en modo Gemini puro (`LLM_API_KEY=<clave_gemini>`, `LLM_API_BASE=` vacio,
     `LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite`,
     `LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen`, `LLM_API_KEY_REFLECTION=`
     vacio; y en `gepa_standalone` dejar `LLM_MODEL_JUDGE=` y `LLM_API_KEY_JUDGE=`
     vacios salvo en `G4`), o
  2. **Opcion 2 (sin tocar los `.env` actuales):** pasar explicitamente vacia la
     clave del rol Gemini en la linea de comando (`LLM_API_KEY_REFLECTION=` y, en
     RAG Gemini puro, `LLM_API_KEY_JUDGE=`) junto con `LLM_MODEL_*` y
     `LLM_EFFORT_*`: en `shared/llm/config.py`, una variable presente y vacia en
     el entorno bloquea la carga desde `.env` (`override=False`) y hace que el rol
     herede `LLM_API_KEY` del proveedor ancla (`gemini`). Para los controles
     hibridos (`G3` con `T=azure/gpt-4.1-mini` y `G4.1` con `J=anthropic/...`),
     MUST exportarse explicitamente la credencial de cada proveedor no-ancla
     (`LLM_API_KEY_TASK` + `LLM_API_BASE_TASK` para Azure si el ancla sigue en
     Gemini, o invertir el ancla segun el `.env`).
- **Verificacion sin gasto antes de lanzar (SHOULD):** validar que los YAML pasen
  `dryrun_config` (en DSPy) y revisar el objetivo resuelto con
  `python -m shared.utils.seed_triage --list` (muestra terna + `effort`/`thinking`
  efectivos de roles `gemini/` y `anthropic/` y cuantas filas comparables existen)
  antes de iniciar cada tanda.
- **Control de tasa y `D-040` (`SPEC-115`):** ante salida `75` (`EX_TEMPFAIL`),
  `seed_protocol` detiene el lote sin desperdiciar seeds. SHOULD fijarse
  `BATCH_COOLDOWN=5` desde la primera tanda (y subirlo a `10` si aparecen `429`
  en rafaga, ya que Gemini envia `RetryInfo.retryDelay` en el cuerpo y `SPEC-115`
  usa backoff sin cabecera). Al probar paralelismo entre subproyectos (`G2`),
  observar `rate_limit_waits` en `run.json`.
- **Recalibracion obligatoria tras `G1.0` (MUST):** las estimaciones de costo de
  este plan suponen salidas conservadoras con thinking (`250-1,300` tok/call segun
  tarea y `effort`). Tras ejecutar los 3 pilotos `baseline_only` de `G1.0`
  (`~$0.92 USD`), MUST recalcularse el costo esperado de `G1.1` y verificar que
  el acumulado proyectado siga dentro del techo operativo (`~$25-35 USD` en
  `DEFAULT_PRICING` 2027).
- **Registro obligatorio:** tras cada brazo ejecutado, completar su fila en las
  tablas de resultados de este documento con los numeros reales del CSV y
  `run.json`, manteniendo trazabilidad por ventana horaria y `Run ID`.

---

## 3. Mapa general de experimentos propuestos (`G1` a `G6`)

| ID | Experimento | Palanca Gemini principal | Motores / Casos | Corridas reales (est.) | Costo real USD `DEFAULT_PRICING` 2027 | Factura real dic-2026 | Dependencia | Estado |
|---|---|---|---|---:|---:|---:|---|---|
| **G1** | Barrido de `effort` en `gemini-3.5-flash-lite` (`low`/`med`/`high`) + pre-gate `baseline_only` | `LLM_EFFORT_TASK` (`low`, `medium`, `high`); `thinking=off` no permitido en 3+ | DSPy: `fast_gate_rule_v1`, `cv_triage_v3`, `cv_profile_v3` | 28 (3 base + 25 GEPA; gates omitieron `G1.1c`/`G1.3b`) | $14.09 | $14.09 | Ninguna | **Completado** |
| **G2** | Benchmark 100% Gemini en `gepa_standalone` y huecos DSPy | Estudiante `3.5-flash-lite` (`low`) + profesor `4-hydrogen` (`med`) | GEPA: `cv_extraction_v3`, `cv_triage_v3`, `text_to_sql`; DSPy: `cv_extraction_v3`, `sentiment_hard_es` | 25 (5 casos x N=5) | $1.98 | $1.98 | `G1` | **Completado** |
| **G3** *(a/b/c)* | Comparativa de profesores Gemini Gen 4 (`4-hydrogen` `med`/`high` vs `4-neon` vs `4-carbon`) | `LLM_MODEL_REFLECTION` y `LLM_EFFORT_REFLECTION` sobre control hibrido `gpt-4.1-mini` | GEPA: `fast_gate_v1` (ancla), `text_to_sql` (`G3a`) | 18 (+2 iter `G3c.2` abortadas; `G3b.2` NO-GO) | $7.55 *(+$0.64 est. `G3c.2`)* | $8.19 | Ninguna | **Completado** *(ver `G3d`)* |
| **G3d** | Re-evaluacion `4-carbon` y `4-neon` bajo escalera `B -> A -> C` (agregado HITL) | `models.max_tokens: 32000` (B, fallback) -> `effort=low` (A, completado; C no requerida) | GEPA: `fast_gate_v1` (`T=gpt-4.1-mini`) | 6 CSV (`N=3` x 2 en A) + 2 pilotos B abortados (`32k`) | $2.46 *(+$3.50 est. pilotos B)* | $5.96 | `G3` | **Completado** |
| **G4** *(incl. `G4.4`/`G4.5`)* | Optimizacion asimetrica de 3 roles en `RAG Optimization` (factorial `2x2` jueces Gemini `{4-hyd, 3.5-lite} x {low, med}` + auditoria `J=sonnet`) | Estudiante `3.5-flash-lite` + juez `sonnet-5-5` vs `4-hydrogen` (`low`/`med`) vs `3.5-flash-lite` (`low`/`med`) | GEPA: `rag_optimization` (+ 4 auditorias cruzadas `val+test`) | 25 (5 brazos x N=5) + 4 auditorias | $6.05 | $6.05 | `G1` | **Completado** |
| **G5** | Techo superior en Fast Gate (`3.8-flash` piloto `baseline_only`, NO-GO GEPA) + contraste generacional `3.6-flash` vs `3.8-flash` | Modelo estudiante (`3.8-flash` vs `3.6-flash` vs `3.5-flash-lite`) | DSPy: `fast_gate_rule_v1` (`baseline_only`), `cv_extraction_v3` (`N=5` x 2) | 11 (1 base + 10 GEPA; `G5.1-gepa`/`G5.1b` NO-GO) | $6.55 | $3.35 | `G1` y `G2.1` | **Completado** |
| **G6** | Diagnostico de seguridad (`filtro_salida`, `D-041`/`D-042`) y `429` (`D-040`) en `Fast Gate v1 (DSPy)` | `3.5-flash-lite (med)` en firma directa con `"Negro"` (`G6.2` omitido por gate `0` fallas) | DSPy: `fast_gate_v1` | 3 (N=3) | $2.04 | $2.04 | Ninguna | **Completado** |
| **Total `G1`..`G6` + `G3d` + `G4.4/5`** | **Programa 100% cerrado** | | **Ambos subproyectos** | **116 CSV + 4 base + 4 audit** | **$40.73** (`$44.87` incl. abortos `G3c.2`/`G3d` B) | **$41.67** (`$37.53` log.) | | **Cerrado (ver `ANALISIS_EXPERIMENTOS_GEMINI.md`)** |

> Nota sobre presupuesto real esperado: en `SPEC-125` SC-003 el consumo real de
> salida con `thinkingLevel="medium"` fue ~3x menor al estimado conservador
> (`250-390` vs `1,000` tok/call). Si esa compacidad se mantiene en CVs y fichas,
> el gasto real del programa base (`107` corridas) puede caer hacia **`$22-$28 USD`**.
> El paso `G1.0` (`$0.92`) recalibra las estimaciones antes de lanzar `G1.1`.

---

## 4. Exploracion detallada del Experimento 1 (`G1`): Barrido de `effort` en `gemini-3.5-flash-lite`

### 4.1 Objetivo y preguntas a responder

Resolver tres preguntas abiertas de maximo retorno antes de lanzar `G2`, `G4` y
`G5`:

1. **En razonamiento normativo con precedencia (`flujo_intents_fast_gate_rule_v1`):**
   puede `gemini-3.5-flash-lite` (con `thinking` siempre activo y `temperature`
   omitida) acercarse o superar el techo de `claude-haiku-5-5 high/adaptive`
   (**`93.33%`** `Rob`, **`91.33%`** `Color`, **`96.92%`** `AI P5=Si`, `SD 1.49`),
   o se estanca en el rango de `gpt-4.1-mini` (`~82-84%`)? Sube de forma monotona
   con `effort` (`low -> medium -> high`) como ocurrio en `haiku-5-5`?
2. **Costo real y densidad de tokenizacion en espanol (`CV Triage v3`, `CV Profile v3`,
   `Fast Gate rule`):** dado que `gemini-3.5-flash-lite` cobra `5x` mas por token
   de salida que `haiku-5-5` (`$2.50` vs `$0.50`) pero parecio tokenizar mas
   compacto en `Email Urgency`, cuanto cuesta realmente por corrida y por `1,000`
   llamadas en produccion (`Prod / 1k`) con `effort=low` vs `medium`? El ahorro de
   input tokens compensa la tarifa de salida mas alta?
3. **Impacto de la temperatura fija (`1.0`) en Gemini 3+ (`SPEC-125` Riesgos):**
   aumenta de forma perceptible el desvio estandar (`SD`) y el rango `[min..max]`
   entre `N=5` seeds respecto de `haiku-5-5` (que tambien omite temperatura) y
   `gpt-4.1-mini` (`temp=0.1`), o el razonamiento estructurado mantiene varianza
   acotada?

### 4.2 Hipotesis falsables (definidas antes de lanzar)

- **H1.1 (curva monotona de `effort` en Fast Gate):** en
  `flujo_intents_fast_gate_rule_v1`, `gemini-3.5-flash-lite` mejorara `Rob`,
  `Color test` y `alto_impacto (P5=Si)` al subir de `low` (`G1.1a`) a `medium`
  (`G1.1b`), y de `medium` a `high` (`G1.1c`) si `medium` supera `82%`.
  - *Si H1.1 se confirma:* el presupuesto de pensamiento (`thinkingLevel`) domina
    Fast Gate tambien en Gemini; el foco pasa a comparar el costo/resolucion del
    nivel ganador contra `haiku-5-5 high/adap` (`$1.21/1k`) y `3.8-flash` (`G5.1`).
  - *Si H1.1 se refuta (`low` empata a `medium`, o ambos quedan `< 82%`):* subir
    `effort` en `3.5-flash-lite` no compensa el costo extra de salida; se omite
    `G1.1c` (ahorra `~$6.68 USD`) y se evalua `3.8-flash` en `G5.1`.
- **H1.2 (punto optimo `effort=low` en tareas extractivas/clasificacion DSPy):**
  en `CV Triage v3` (`G1.2a` vs `G1.2b`), `effort=low` igualara o superara a
  `medium` en `Rob` (`>= 96%`, evitando sobre-razonamiento como en `E1.2b`), con
  `>= 25%` menos output tokens y costo por corrida `< $0.25`. En `CV Profile v3`
  (`G1.3a`), `effort=low` alcanzara `Rob >= 99.0%` sin necesitar `medium`.
- **H1.3 (tokenizacion compacta en espanol vs tarifa de salida):** sobre los
  mismos YAMLs byte-identicos (`CV Triage v3` y `Fast Gate rule`), los input
  tokens por llamada de `gemini-3.5-flash-lite` seran `<= 1.15x` los de
  `gpt-4.1-mini` (`~3,000-4,500` vs `5,600-7,200` de `haiku-5-5`), pero el costo
  en produccion (`Prod / 1k`) quedara dominado por `completion_tokens` (salida +
  thinking a `$2.50/1M`), superando el costo de `haiku-5-5` si `out/call > 350`.
- **H1.4 (varianza con `temperature` omitida):** en tareas con verdad objetiva
  (`CV Triage v3`, `CV Profile v3`), `SD` de `gemini-3.5-flash-lite` se mantendra
  comparable a `haiku-5-5` (`SD <= 3.0` en Triage, `<= 1.0` en Profile), mientras
  que en `Fast Gate rule` el rango entre seeds sera sensible al `effort` (menor
  varianza en `medium`/`high` que en `low`).

### 4.3 Variables controladas vs variable independiente

| Dimension | Valor fijo en todo G1 | Nota |
|---|---|---|
| Subproyecto / motor | `dspy_gepa_poc` (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`) | Identico a las referencias Anthropic y Azure |
| Estudiante (`LLM_MODEL_TASK`) | `gemini/gemini-3.5-flash-lite` | Fijo en todos los brazos de `G1` |
| Profesor (`LLM_MODEL_REFLECTION`) | `gemini/gemini-4-hydrogen` | Fijo en todos los brazos de `G1` (no aplica en `G1.0` `baseline_only`) |
| Parametros del profesor | `effort=medium`, `thinking=adaptive` (defaults de `SPEC-125`, sin `*_REFLECTION`) | Identico entre todos los brazos de `G1` |
| YAMLs y datasets | Sin ningun cambio de config ni de datos | `flujo_intents_fast_gate_rule_v1.yaml` ya tiene `rate_limit_retries: 30` y `save_predictions: true` |
| **Variable independiente** | **Solo `LLM_EFFORT_TASK` (`low` vs `medium` vs `high`)** | Un unico cambio por brazo; `LLM_THINKING_TASK` permanece sin definir (`default`) |

Verificacion contra las reglas de `SPEC-125` (`shared/llm/providers/gemini.py`):
- `gemini-3.5-flash-lite` con `LLM_EFFORT_TASK=low` y `LLM_THINKING_TASK` sin
  definir: omite `temperature`, envia `thinkingConfig={"thinkingLevel": "low",
  "includeThoughts": false}`, eleva `max_tokens` a `>= 16000`; `run.json` registra
  `provider="gemini", effort="low", thinking="adaptive"`.
- `gemini-3.5-flash-lite` con `LLM_EFFORT_TASK` sin definir (o `medium`): omite
  `temperature`, envia `thinkingConfig={"thinkingLevel": "medium",
  "includeThoughts": false}`, eleva `max_tokens` a `>= 16000`; `run.json` registra
  `effort="medium", thinking="adaptive"`.
- `gemini-3.5-flash-lite` con `LLM_EFFORT_TASK=high`: envia
  `thinkingConfig={"thinkingLevel": "high", "includeThoughts": false}`,
  `max_tokens >= 16000`; `run.json` registra `effort="high", thinking="adaptive"`.
- `LLM_THINKING_TASK=off` o `LLM_EFFORT_TASK=xhigh` en `gemini-3.5-flash-lite`
  fallan en `validate()` antes de gastar tokens (`SPEC-125` FR-005, FR-006).

### 4.4 Referencias previas ya medidas (base de comparacion cross-provider de G1)

En estos tres casos Gemini parte desde `n=0`. Las referencias ya medidas bajo el
mismo stack (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`)
provienen del programa Anthropic (`2026-11-27`..`12-01`):

| Caso (config YAML) | Referencia cross-provider | N | Base | Opt | Rob [min..max] | SD | Gap | Tok task/call (in / out) | $/run | Prod / 1k |
|---|---|---:|---:|---:|---|---:|---:|---|---:|---:|
| `flujo_intents_fast_gate_rule_v1.yaml` (val=60, test=30, k=8, budget=90) | `haiku-5-5` (`high/adap`, `E1.1c`) | 5 | 92.16 | 93.67 | **93.33** [91.67..95.00] | 1.49 | +0.33 | 7,035 / 1,008 | $0.366 | $1.208 |
| `flujo_intents_fast_gate_rule_v1.yaml` | `haiku-5-5` (`medium/adap`, Ref) | 8 | 90.42 | 90.62 | **90.00** [81.67..96.67] | 4.33 | +0.62 | 7,210 / 523 | $0.306 | $0.982 |
| `flujo_intents_fast_gate_rule_v1.yaml` | `gpt-4.1-mini` (hibrido `R=sonnet`) | 12 | 87.29 | 89.03 | **82.78** [70.00..88.33] | 5.33 | +6.25 | 4,182 / 168 | $0.579 | $1.941 |
| `dynamic_cv_triage_v3.yaml` (val=15, test=24, k=3, budget=60) | `haiku-5-5` (`low/adap`, `E1.2b`) | 5 | 96.00 | 97.33 | **98.33** [95.83..100.00] | 2.04 | -1.00 | 5,614 / 557 | $0.101 | $0.840 |
| `dynamic_cv_triage_v3.yaml` | `gpt-4.1-mini` (hibrido `R=sonnet`) | 12 | 100.00 | 100.00 | **100.00** [100.00..100.00] | 0.00 | +0.00 | 3,019 / 131 | $0.162 | $1.418 |
| `dynamic_cv_profile_v3.yaml` (val=15, test=24, k=2, budget=50) | `haiku-5-5` (`low/adap`, `E1.3b`) | 5 | 93.83 | 99.78 | **99.56** [98.67..100.00] | 0.56 | +0.22 | 5,759 / 657 | $0.150 | $0.904 |
| `dynamic_cv_profile_v3.yaml` | `gpt-4.1-mini` (hibrido `R=sonnet`) | 12 | 94.65 | 99.91 | **99.70** [98.72..100.00] | 0.48 | +0.21 | 3,124 / 308 | $0.229 | $1.742 |

Detalle adicional de referencia en `flujo_intents_fast_gate_rule_v1` (desde `predictions_test.csv`):
- `haiku-5-5` (`high/adap`, `E1.1c`, `n=5`): color test **91.33%** `[90.0..93.3]`,
  `alto_impacto (P5=Si)` **96.92%** `[92.3..100.0]`, confusiones `Negro->Rojo` (`0`), `Rojo->Negro` (`2` total / `0.4/run`).
- `haiku-5-5` (`medium/adap`, `n=8`): color test **87.08%** `[76.7..96.7]`,
  `alto_impacto (P5=Si)` **90.38%** `[76.9..100.0]`, confusiones `Rojo->Negro` (`10`), `Negro->Rojo` (`0`).
- `gpt-4.1-mini` (`n=12`): color test **76.94%** `[63.3..83.3]`,
  `alto_impacto (P5=Si)` **75.00%** `[53.8..84.6]`, confusiones `Negro->Rojo` (`29`), `Rojo->Negro` (`10`).

### 4.5 Diseno por tandas de G1 (pre-gate `G1.0` + Tanda 1A -> gate -> Tanda 1B)

Debido a que `flujo_intents_fast_gate_rule_v1.yaml` ejecuta `~287` llamadas por
corrida y `gemini-3.5-flash-lite` cobra `$2.50/1M` en salida, `G1` arranca con
un **pre-gate `baseline_only` (`G1.0`, `~$0.92`)** para medir tokens reales y
curva preliminar antes de comprometer los lotes `N=5` de **Tanda 1A** y **Tanda 1B**:

| Brazo | Tanda | Config YAML | `LLM_EFFORT_TASK` | Efectivo en `run.json` | N | Costo est./run | Subtotal est. | Que prueba |
|---|---|---|---|---|---:|---:|---:|---|
| **G1.0** | **Pre-gate** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` *(via `baseline_only`)* | `low`, `medium`, `high` *(1 c/u)* | `low/med/high / adaptive` | 3 *(base)* | ~$0.308 avg | ~$0.92 | Calibracion de tokens reales (in/out) y curva base en 90 calls antes de GEPA |
| **G1.1a** | **1A** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | `low` | `low / adaptive` | 5 | ~$0.729 | ~$3.64 | H1.1/H1.3/H1.4: piso economico en Fast Gate + varianza `N=5` |
| **G1.1b** | **1A** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | *(unset -> medium)* | `medium / adaptive` | 5 | ~$0.944 | ~$4.72 | H1.1: referencia central Gemini 3+ en Fast Gate |
| **G1.2a** | **1A** | `dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml` | `low` | `low / adaptive` | 5 | ~$0.230 | ~$1.15 | H1.2/H1.3: punto optimo en CVs extensos + densidad de tokenizacion |
| **G1.2b** | **1A** | `dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml` | *(unset -> medium)* | `medium / adaptive` | 5 | ~$0.301 | ~$1.51 | H1.2: contraste `medium` vs `low` en CVs extensos (sobre-razonamiento?) |
| *Subtotal Pre-gate + 1A* | | | | | **23** | | **~$11.94** | |
| **G1.3a** | **1B** | `dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml` | `low` | `low / adaptive` | 5 | ~$0.269 | ~$1.34 | H1.2: extraccion multi-campo 10 campos en `low` |
| **G1.1c** *(cond.)* | **1B** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | `high` | `high / adaptive` | 5 | ~$1.336 | ~$6.68 | Techo de thinking en `3.5-flash-lite` (solo si 1A pasa el gate) |
| **G1.3b** *(cond.)* | **1B** | `dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml` | *(unset -> medium)* | `medium / adaptive` | 5 | ~$0.337 | ~$1.69 | Contraste en Profile (solo si `G1.3a` cae `< 98.5%` o `gap > 2 pp`) |
| *Subtotal 1B (base / max)* | | | | | **5 / 15** | | **~$1.34 / ~$9.71** | |
| **Total G1 (base / max)** | | | | | **28 / 38** | | **~$13.29 / ~$21.65** | |

**Reglas de gate en G1 (definidas antes de lanzar):**
- **Gate tras `G1.0` (`baseline_only`):** recalcular el costo de `G1.1a`/`G1.1b`
  con el consumo real medido (in/out). Si en `G1.0` el costo proyectado de `G1.1a`
  + `G1.1b` (`N=5` c/u) excede `$11.00 USD`, bajar `G1.1a` a `N=3` o priorizar el
  nivel mas prometedor en `N=5`. Si `G1.0` con `low` ya cae `< 70%` en test
  mientras `medium` supera `85%`, correr `G1.1b` primero y evaluar si `G1.1a`
  requiere `N=5` o basta `N=3`.
- **Gate entre Tanda 1A y `G1.1c` (`effort=high`):** lanzar `G1.1c` **SOLO** si
  en `1A` se observa tendencia monotona clara (`Rob(low) < Rob(medium)` o mejora
  visible en `alto_impacto P5=Si`) **y** `Rob(medium) >= 82%` **y** el costo
  proyectado de `G1.1c` no desborda el techo del programa (`$35 USD`). Si `medium`
  empata a `low` o se estanca `< 82%`, omitir `G1.1c` (ahorra `~$6.68 USD`) y
  evaluar el salto de modelo a `3.8-flash` en `G5.1`.
- **Gate para `G1.3b` (`CV Profile v3` `medium`):** lanzar **SOLO** si `G1.3a`
  (`low`) cae por debajo de `98.5%` o deja `gap > 2 pp`. Si `G1.3a >= 99.0%`
  estable, `low` gana directamente y `G1.3b` se omite (ahorra `~$1.69 USD`).

### 4.6 Matriz de decision previa (como interpretar cada resultado de G1)

| Caso | Resultado observado tras la corrida | Interpretacion | Decision para G2-G6 y produccion |
|---|---|---|---|
| **G1.1** (`Fast Gate rule`) | `G1.1b (med) >= 88%` y `Rob(low) < Rob(med)` | Confirma H1.1: `3.5-flash-lite` responde al `thinkingLevel` en reglas | Lanzar `G1.1c (high)` para medir techo frente a `haiku-5-5 high` (`93.33%`) |
| **G1.1** (`Fast Gate rule`) | `G1.1a (low) >= 88%` (solapa `medium` en Rob y `AI P5=Si`) | Refuta H1.1 en el tramo `low->med`: `low` ya captura el salto | Adoptar `low` en `3.5-flash-lite`; omitir `G1.1c`; comparar `Prod / 1k` contra `haiku-5-5` |
| **G1.1** (`Fast Gate rule`) | `G1.1a` y `G1.1b` quedan `< 84%` (o `gap > 5 pp` / `SD > 6`) | `3.5-flash-lite` no alcanza el techo de `haiku-5-5` en razonamiento normativo | Omitir `G1.1c` (ahorra `~$6.68`); priorizar `G5.1` (`3.8-flash` / `4-hydrogen`) |
| **G1.2** (`CV Triage v3`) | `G1.2a (low) >= 97%`, `gap <= 2`, menor costo y menor `out/call` que `G1.2b` | Confirma H1.2: `low` es el punto optimo de clasificacion/extraccion | Fijar `LLM_EFFORT_TASK=low` para `G2`, `G4` y `G5.2` |
| **G1.2** (`CV Triage v3`) | `G1.2a (low) < 94%` y `G1.2b (med) >= 97%` | En Gemini `low` recorta demasiado el razonamiento en CVs extensos | Usar `medium` en `G2` y `G1.3`; omitir `G1.3a` o re-evaluar presupuesto de `G2` |
| **G1.3** (`CV Profile v3`) | `G1.3a (low) >= 99.0%` con `SD <= 1.0` | Confirma H1.2 y H1.4: temperatura `1.0` no desestabiliza extraccion multi-campo | Cerrar `G1.3b` como innecesario; fijar `low` para extraccion |

### 4.7 Comandos exactos de ejecucion para G1 (desde la raiz del repo)

> Prerrequisito: `dspy_gepa_poc/.env` con `LLM_API_KEY` de Google AI Studio
> (estado actual al `2026-12-05`). Los comandos abajo exportan explicitamente
> `LLM_API_KEY_REFLECTION=` (vacio) para heredar la clave Gemini del ancla y
> evitar que se cargue la clave de Anthropic del `.env` actual. Si antes se
> migra `.env` a Gemini puro (Seccion 2, Opcion 1), ese prefijo deja de ser
> necesario.

```bash
# 0. Pre-vuelo sin gastar API: validar YAMLs y revisar objetivo resuelto
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml

# Verificar objetivo resuelto antes de lanzar (ejemplo brazo G1.1a):
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=low \
python -m shared.utils.seed_triage --list

# --- PRE-GATE G1.0 (3 pilotos baseline_only en Fast Gate rule, ~$0.92 USD) ---
for EFF in low medium high; do
  echo "=== G1.0 baseline_only effort=$EFF ==="
  LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
  LLM_EFFORT_TASK=$EFF \
  python -m dspy_gepa_poc.scripts.baseline_only \
      --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml
done

# --- TANDA 1A (20 corridas, ~$11.02 USD tras recalibrar con G1.0) ---

# Brazos G1.1a + G1.2a (effort=low):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=low \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml \
    --seeds 5

# Brazos G1.1b + G1.2b (effort=medium por default):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=medium \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml \
    --seeds 5

# --- TANDA 1B (G1.3a base + G1.1c / G1.3b condicionales al gate) ---

# Brazo G1.3a (effort=low en CV Profile v3):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=low \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml \
    --seeds 5

# Brazo G1.1c (CONDICIONAL: effort=high en Fast Gate rule):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=high \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 5

# Brazo G1.3b (CONDICIONAL: effort=medium en CV Profile v3, solo si G1.3a < 98.5%):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=medium \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml \
    --seeds 5
```

### 4.8 Registro de resultados de G1 (estado: **completado `2026-12-05`**, `28` ejecuciones: `3` `baseline_only` + `25` GEPA, costo real `$14.094 USD`, `0` fallas, `0` `429`; `G1.1c` y `G1.3b` omitidos por gate ahorrando `~$9.44 USD`)

- **Recalibracion tras `G1.0` (`2026-12-05`, 3 pilotos `baseline_only`, `$1.0572 USD` total, `0` fallas, `0` `429`):**
  - Tokenizacion en espanol confirmada (`H1.3`): `4,030-4,032` in/call en los 3 niveles (`0.96x` `gpt-4.1-mini` `4,182`; `1.81x` mas compacto que `haiku-5-5` `7,293`).
  - Curva de salida con thinking (`3.5-flash-lite`): `506` (`low`) -> `1,065` (`medium`, `2.1x`) -> `1,655` (`high`, `3.3x`) out tok/call.
  - **Gate sobre `G1.1c` (`high`): OMITIDO (ahorra `~$7.75 USD`).** `high` empato exactamente a `medium` en test (`88.33%`, `Color 83.33%`, `AI P5=Si 84.62%`, mismos 2 fallos `TC-N-02`/`TC-N-04`) con val inferior (`89.17%` vs `90.83%`) y `+55%` mas output (`$5.347/1k`, `4.4x` mas caro que `haiku-5-5 high`).
  - **Recalibracion de Tanda 1A:** `G1.1a` (`~$0.73/run`, `$3.65` `N=5`) + `G1.1b` (`~$1.13/run`, `$5.65` `N=5`) = `~$9.30` (bajo el umbral de `$11.00`), pasan gate ambos en `N=5`.

#### G1.0 — Calibracion `baseline_only` en `flujo_intents_fast_gate_rule_v1`

| Piloto | Perfil tarea (`effort / thinking`) | Val (`n=60`) | Test (`n=30`) | Color / `AI(P5=Si)` test | Gap | Tok/call medido (in / out) | Costo USD (`Prod/1k`) | Decision para 1A |
|---|---|---:|---:|---|---:|---|---:|---|
| **G1.0-low** | `3.5-flash-lite (low / adaptive)` | 90.83% (`60/60`) | **86.67%** (`30/30`) | 80.00% / 84.62% | +4.17 | 4,030 / 506 | $0.2275 ($2.473) | **GO `G1.1a` `N=5`** (~$3.65) |
| **G1.0-med** | `3.5-flash-lite (medium / adaptive)` | 90.83% (`60/60`) | **88.33%** (`30/30`) | 83.33% / 84.62% | +2.50 | 4,032 / 1,065 | $0.3485 ($3.873) | **GO `G1.1b` `N=5`** (~$5.65) |
| **G1.0-high** | `3.5-flash-lite (high / adaptive)` | 89.17% (`60/60`) | **88.33%** (`30/30`) | 83.33% / 84.62% | +0.83 | 4,032 / 1,655 | $0.4812 ($5.347) | **NO-GO `G1.1c`** (empata `med` con +55% salida; ahorra ~$7.75) |

#### G1 — Resultados agregados (CSV + `run.json`)

| Brazo | Caso | Perfil tarea (`effort / thinking`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | Tok/call (in / out) | $/run | Prod / 1k | Fallas / 429 | Veredicto vs `med` (`SPEC-100`) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|---|
| Ref (`E1.1c`) | `fast_gate_rule_v1` | `haiku-5-5 (high / adaptive)` | medido | 5 | 92.16 | 93.67 | 93.33 [91.67..95.00] | 1.49 | +0.33 | 7,035 / 1,008 | $0.366 | $1.208 | 0 / 0 | *(ref Anthropic)* |
| **G1.1a** | `fast_gate_rule_v1` | `3.5-flash-lite (low / adaptive)` | **completado** | 5 | 91.83 | 92.83 | **87.00** [85.00..88.33] | 1.25 | +5.83 | 4,276 / 402 | $0.730 | $2.288 | 0 / 0 | `RUIDO + SOBREAJUSTE` (-1.00 pp vs `med`, -36% $) |
| **G1.1b** | `fast_gate_rule_v1` | `3.5-flash-lite (medium / adaptive)` | **completado** | 5 | 89.50 | 91.17 | **88.00** [86.67..90.00] | 1.63 | +3.16 | 4,229 / 1,036 | $1.133 | $3.858 | 0 / 0 | *(referencia Gemini; +1.00 pp ruido vs `low`, +69% Prod)* |
| **G1.1c** | `fast_gate_rule_v1` | `3.5-flash-lite (high / adaptive)` | **omitido (gate `G1.0`)** | 0 | - | - | - | - | - | - | - | - | - | *(NO-GO: `G1.0_high` empato `med` con +55% out)* |
| Ref (`E1.2b`) | `cv_triage_v3` | `haiku-5-5 (low / adaptive)` | medido | 5 | 96.00 | 97.33 | 98.33 [95.83..100.00] | 2.04 | -1.00 | 5,614 / 557 | $0.101 | $0.840 | 0 / 0 | *(ref Anthropic)* |
| **G1.2a** | `cv_triage_v3` | `3.5-flash-lite (low / adaptive)` | **completado** | 5 | 100.00 | 100.00 | **98.33** [95.83..100.00] | 2.04 | +1.67 | 3,252 / 194 | $0.189 | $1.460 | 0 / 0 | `RUIDO` (-0.84 pp vs `med`, -40% $, -68% out) |
| **G1.2b** | `cv_triage_v3` | `3.5-flash-lite (medium / adaptive)` | **completado** | 5 | 98.67 | 98.67 | **99.17** [95.83..100.00] | 1.67 | -0.50 | 3,381 / 599 | $0.316 | $2.512 | 0 / 0 | *(referencia Gemini; 4/5 en 100%)* |
| Ref (`E1.3b`) | `cv_profile_v3` | `haiku-5-5 (low / adaptive)` | medido | 5 | 93.83 | 99.78 | 99.56 [98.67..100.00] | 0.56 | +0.22 | 5,759 / 657 | $0.150 | $0.904 | 0 / 0 | *(ref Anthropic)* |
| **G1.3a** | `cv_profile_v3` | `3.5-flash-lite (low / adaptive)` | **completado** | 5 | 95.45 | 100.00 | **99.63** [98.61..100.00] | 0.54 | +0.37 | 2,995 / 378 | $0.240 | $1.843 | 0 / 0 | *(supera `E1.3b` `99.56%`; cierra `G1.3b`)* |
| **G1.3b** | `cv_profile_v3` | `3.5-flash-lite (medium / adaptive)` | **omitido (gate `G1.3a`)** | 0 | - | - | - | - | - | - | - | - | - | *(NO-GO: `G1.3a >= 99.0%` estable; ahorra ~$1.69)* |

#### G1.1 — Desglose especifico de `flujo_intents_fast_gate_rule_v1` (desde `predictions_test.csv`)

| Brazo | Perfil tarea | Color test avg [min..max] | `alto_impacto` (all) | `alto_impacto` (`P5=Si`) [min..max] | Confusiones `Negro->Rojo` | Confusiones `Rojo->Negro` | `prompt_changed` | Duracion avg |
|---|---|---|---:|---|---:|---:|---|---:|
| Ref (`gpt-4.1-mini`, n=12) | Azure | 76.94% [63.3..83.3] | 88.61% | 75.00% [53.8..84.6] | 29 | 10 | 8Y / 4N | 467s |
| Ref (`haiku-5-5`, n=5 `E1.1c`) | `high / adaptive` | 91.33% [90.0..93.3] | 95.33% | 96.92% [92.3..100.0] | 0 | 2 | 0Y / 5N | 1,226s |
| **G1.1a** (`3.5-flash-lite`, n=5) | `low / adaptive` | **81.33%** [76.7..83.3] | 92.67% | **86.15%** [84.6..92.3] | 9 | 0 | 4Y / 1N | 312s |
| **G1.1b** (`3.5-flash-lite`, n=5) | `medium / adaptive` | **83.33%** [80.0..86.7] | 92.67% | **83.08%** [76.9..84.6] | 11 | 0 | 5Y / 0N | 620s |
| **G1.1c** (`3.5-flash-lite`, n=5) | `high / adaptive` | *(omitido por gate `G1.0`)* | - | - | - | - | - | - |

#### Trazabilidad por brazo (`Run ID` y ventana)

| Brazo | Ventana | Run IDs (orden de seed) | Subtotal USD |
|---|---|---|---:|
| **G1.1a** | `2026-12-05 16:01..16:27` | `1ea47c2d`, `989ac790`, `2ee30900`, `5eb640ba`, `95e030c1` | $3.6498 |
| **G1.1b** | `2026-12-05 16:49..17:31` | `d84df29e`, `a07d5aea`, `5e7f1e39`, `e9ade557`, `dcbdb723` | $5.6627 |
| **G1.1c** | *(omitido)* | - | $0.0000 |
| **G1.2a** | `2026-12-05 16:29..16:37` | `ec40cae5`, `bd5eb4f2`, `e9debec4`, `031d7a52`, `e1735b82` | $0.9451 |
| **G1.2b** | `2026-12-05 17:34..17:47` | `a101786c`, `fff44bc7`, `40ec1a01`, `2ee3210e`, `63a727d0` | $1.5780 |
| **G1.3a** | `2026-12-05 17:51..18:00` | `bd7ce8b1`, `28143bcf`, `afcd669c`, `d454e51b`, `e38a15f2` | $1.2008 |
| **G1.3b** | *(omitido)* | - | $0.0000 |

---

## 5. Catalogo de casos experimentales siguientes (`G2` a `G6`)

Cada experimento queda especificado con su diseno, referencias conocidas
(Anthropic y Azure), comandos reproducibles, criterio de decision y tabla de
resultados lista para completar tras ejecutar.

### Experimento 2 (`G2`): Benchmark 100% Gemini en `gepa_standalone` y huecos DSPy

- **Motivacion:** completar la misma matriz de 5 casos que `E2` (donde GEPA
  produce deltas de `+20` a `+42 pp`, y donde `gepa_standalone` no fuerza el campo
  `reasoning` de DSPy `ChainOfThought`, permitiendo medir el verdadero piso de
  tokens de salida de `gemini-3.5-flash-lite`). Tambien valida el paralelismo por
  subproyecto (`dspy_gepa_poc` + `gepa_standalone` en simultaneo con
  `BATCH_COOLDOWN=5`) frente a los limites de tasa de Google AI Studio (`D-040`).
- **Diseno:** `LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite` con el
  `LLM_EFFORT_TASK` ganador de `G1` para clasificacion/extraccion (previsto:
  `low`), `LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen` (`medium/adaptive`),
  `N=5` por caso (`25` corridas total):
  - `G2.1`: `dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml` (val=15, test=24, budget=40) — sirve ademas de escalon base para la escalera `G5.2` (`3.5-flash-lite` vs `3.6-flash` vs `3.8-flash`).
  - `G2.2`: `gepa_standalone/experiments/configs/cv_extraction_v3.yaml` (val=15, test=24, budget=40)
  - `G2.3`: `gepa_standalone/experiments/configs/cv_triage_v3.yaml` (val=15, test=24, budget=60)
  - `G2.4`: `gepa_standalone/experiments/configs/text_to_sql.yaml` (val=6, test=6, budget=80)
  - `G2.5`: `dspy_gepa_poc/configs/dynamic_sentiment_hard_es.yaml` (val=14, test=15, k=3, budget=30)
- **Referencias previas conocidas (`haiku-5-5 low/adap` de `E2` y `gpt-4.1-mini` recalculado `2026-12-06` / `gpt-5.4-mini`):**
  - `DSPy CV Extraction v3`: `haiku-5-5` `98.33%` (`sd 0.75`, `$0.062`); `gpt-4.1-mini` `98.47%` (`sd 0.95`, `$0.104`, Prod `$0.858/1k`)
  - `GEPA CV Extraction v3`: `haiku-5-5` `98.34%` (`sd 1.05`, `$0.057`); `gpt-4.1-mini` `97.84%` (`sd 2.10`, `$0.099`, Prod `$0.565/1k`)
  - `GEPA CV Triage v3`: `haiku-5-5` `90.84%` (`sd 1.67`, `$0.072`); `gpt-4.1-mini` `87.50%` (`sd 7.58`, `$0.087`, Prod `$0.523/1k`)
  - `GEPA Text-to-SQL`: `haiku-5-5` `76.67%` (`sd 8.16`, `$0.105`); `gpt-4.1-mini` `83.34%` (`n=2`, `$0.094`, Prod `$0.233/1k`)
  - `DSPy Sentiment Hard ES`: `haiku-5-5` `96.00%` (`sd 3.27`, `$0.029`); `gpt-5.4-mini` `90.67%` (`sd 6.80`, `$0.076`)
- **Costo estimado:** `25` corridas, **`~$3.02 USD`** en `low` (o `~$4.30` si `G1` selecciona `medium`).
- **Criterio de exito:** paridad en extraccion (`>= 97.5%`, `SD <= 1.5`),
  estabilidad en `GEPA CV Triage v3` (`Rob >= 90%`, `SD <= 3.0`), `Rob >= 80%`
  en `Text-to-SQL` (donde `haiku-5-5` quedo en `76.67%`), `Rob >= 93%` en
  `Sentiment Hard ES`, y `0` cortes `75` (`D-040`).
- **Comandos de ejecucion (desde la raiz del repo, ajustando `EFF_G2` al ganador de `G1`):**

```bash
EFF_G2=low  # ajustar tras G1

# Subproyecto DSPy (G2.1 + G2.5, 10 corridas):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=$EFF_G2 \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml \
    --config dspy_gepa_poc/configs/dynamic_sentiment_hard_es.yaml \
    --seeds 5

# Subproyecto GEPA standalone (G2.2 + G2.3 + G2.4, 15 corridas; paralelizable con DSPy):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=$EFF_G2 \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/cv_extraction_v3.yaml \
    --config gepa_standalone/experiments/configs/cv_triage_v3.yaml \
    --config gepa_standalone/experiments/configs/text_to_sql.yaml \
    --seeds 5
```

- **Resultados `G2` (estado: completado `2026-12-05`, `25/25` corridas en paralelo por subproyecto, costo real `$1.9828 USD`, `0` esperas `429`, `0` `NE`, `2` `formato.task` en `G2.2` absorbidas por `SPEC-104`):**

| Brazo | Motor / Caso | Perfil tarea | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | Tok/call (in / out) | $/run | Prod / 1k | Fallas / 429 | `prompt_changed` | Ref `haiku-5-5` (`E2`) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|---|---|
| **G2.1** | `DSPy` / `cv_extraction_v3` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 57.60 | 97.60 | **96.17** [94.17..97.50] | 1.25 | +1.43 | 1,017 / 222 | $0.097 | $0.861 | 0 / 0 | 5Y / 0N | Rob 98.33, sd 0.75, $0.062 |
| **G2.2** | `GEPA` / `cv_extraction_v3` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 50.93 | 97.07 | **98.84** [97.50..99.17] | **0.67** | -1.77 | 762 / 102 | $0.072 | $0.484 | 2 (`fmt`) / 0 | 5Y / 0N | Rob 98.34, sd 1.05, $0.057 |
| **G2.3** | `GEPA` / `cv_triage_v3` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 94.66 | 96.00 | **97.50** [91.67..100.00] | 3.33 | -1.50 | 863 / 177 | $0.104 | $0.700 | 0 / 0 | 3Y / 2N | Rob 90.84, sd 1.67, $0.072 |
| **G2.4** | `GEPA` / `text_to_sql` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 53.33 | 66.67 | **66.67** [50.00..83.33] | 10.54 | +0.00 | 227 / 23 | $0.071 | $0.125 | 0 / 0 | 5Y / 0N | Rob 76.67, sd 8.16, $0.105 |
| **G2.5** | `DSPy` / `sentiment_hard_es` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 80.00 | 84.28 | **97.33** [93.33..100.00] | 3.27 | -13.05 | 486 / 110 | $0.053 | $0.422 | 0 / 0 | 4Y / 1N | Rob 96.00, sd 3.27, $0.029 |

- **Trazabilidad `G2` (`2026-12-05`):**
  - `G2.1` (`18:01..18:08`, `$0.4867`): `65bbb718`, `e7dec25c`, `af7563ff`, `62609e73`, `d4b51f26`
  - `G2.2` (`17:59..18:07`, `$0.3595`): `d0273028`, `398886ac`, `821c0393`, `833b40b7`, `cc65ad90`
  - `G2.3` (`18:10..18:20`, `$0.5193`): `c584dd1f`, `f595c494`, `97ec8f99`, `7f48202f`, `ad8d541d`
  - `G2.4` (`18:22..18:31`, `$0.3532`): `2f34311c`, `edbf140e`, `335466aa`, `99ea766a`, `95191163`
  - `G2.5` (`18:09..18:15`, `$0.2641`): `e2107886`, `86b4a623`, `187bdf42`, `6d2c05b9`, `5d4859f6`

---

### Experimento 3 (`G3`): Comparativa de profesores Gemini Gen 4 (`4-hydrogen` `med`/`high`/`xhigh` vs `4-neon` vs `4-carbon`)

- **Motivacion:** las llamadas de reflexion son pocas (`1-8` por corrida), y en el
  rol de profesor Gemini ofrece tres ventajas directas que merece medir con
  precision: (a) **`gemini-4-hydrogen`** (`$1.50/$7.50`) cuesta `-25%` menos por
  token que `claude-sonnet-5-5` (`$2.00/$10.00`) y acepta `xhigh`; (b)
  **`gemini-4-neon`** (`$3.00/$15.00`, `xhigh`) y **`gemini-4-carbon`**
  (`$4.00/$20.00`) permiten probar si un profesor de frontera supera el techo
  logrado por `sonnet-5-5 high` (`E3a.3`: `88.33%`, `SD 3.12`, `gap +1.97 pp` en
  `fast_gate_v1` GEPA), donde el profesor demostro mover realmente la aguja.
- **Diseno (control hibrido de una sola variable, `N=5` por brazo):**
  fijar **`LLM_MODEL_TASK=azure/gpt-4.1-mini`** para comparar 1-a-1 contra las
  referencias ya medidas en `gepa_standalone` (`Ref n=28` con `sonnet-5-5 med` y
  `E3a.3 n=5` con `sonnet-5-5 high` en `fast_gate_v1`; `n=2`/`E3a.1 n=5` en
  `text_to_sql`), variando unicamente el modelo o `effort` de `LLM_MODEL_REFLECTION`:
  - **Sub-lote `G3a` (profesor base `4-hydrogen medium` vs `sonnet-5-5 medium`, 10 corridas):**
    - `G3a.1`: `gepa_standalone/experiments/configs/fast_gate_v1.yaml` — `R=gemini/gemini-4-hydrogen` (`medium`) (`~$0.135/run`, `~$0.67`)
    - `G3a.2`: `gepa_standalone/experiments/configs/text_to_sql.yaml` — `R=gemini/gemini-4-hydrogen` (`medium`) (`~$0.072/run`, `~$0.36`)
  - **Sub-lote `G3b` (profundidad `high` y `xhigh` en `4-hydrogen` sobre `fast_gate_v1` GEPA, 5 o 10 corridas):**
    - `G3b.1`: `fast_gate_v1.yaml` — `R=gemini/gemini-4-hydrogen` **`high`** (`~$0.187/run`, `~$0.94`) — duelo directo contra `E3a.3` (`sonnet-5-5 high`, `$0.330/run`, `88.33%`).
    - `G3b.2` *(condicional a gate)*: `fast_gate_v1.yaml` — `R=gemini/gemini-4-hydrogen` **`xhigh`** (`~$0.250/run`, `~$1.25`) — lanzar **SOLO** si `G3b.1` mejora sobre `G3a.1` y queda debajo de `92%` (deja margen para `xhigh`).
  - **Sub-lote `G3c` (contraste acotado de profesores premium `4-neon` y `4-carbon` en `fast_gate_v1` GEPA, 10 corridas):**
    - `G3c.1`: `fast_gate_v1.yaml` — `R=gemini/gemini-4-neon` (`medium`) (`~$0.237/run`, `~$1.19`)
    - `G3c.2`: `fast_gate_v1.yaml` — `R=gemini/gemini-4-carbon` (`medium`) (`~$0.305/run`, `~$1.53`)
    - *(Opcional fuera de presupuesto base: si `4-neon` o `4-carbon` rompen claramente `> 91%` en `fast_gate_v1`, MAY extenderse `N=5` a `text_to_sql` o `rag_optimization`.)*
- **Referencias previas conocidas (`T=azure/gpt-4.1-mini`, recalculadas `2026-12-06` con `$0.40/$1.60`):**
  - `GEPA fast_gate_v1` + `R=sonnet-5-5 med` (`n=28`): `Rob 84.52% [66.67..95.83]`, `SD 6.76`, `gap +6.44`, `$0.245/run`
  - `GEPA fast_gate_v1` + `R=sonnet-5-5 high` (`E3a.3`, `n=5`): `Rob 88.33% [83.33..91.67]`, `SD 3.12`, `gap +1.97`, `$0.330/run`
  - `GEPA text_to_sql` + `R=sonnet-5-5 med` (`n=2`) / `high` (`E3a.1`, `n=5`): `83.34%` (`$0.094`) / `76.67%` (`SD 17.00`, `$0.125`)
- **Costo estimado:** `25` corridas base **`~$4.68 USD`** (`30` corridas max con `G3b.2`: **`~$5.93 USD`**).
- **Criterio de exito:** verificar si `4-hydrogen` (`med`/`high`) iguala o supera
  a `sonnet-5-5` (`>= 88%`, `SD <= 3.5`, `gap <= 3 pp`) a menor costo por corrida
  (`< $0.20/run`), y cuantificar si `4-neon` o `4-carbon` justifican su `2x-2.7x`
  de tarifa sobre `4-hydrogen` en calidad o estabilidad del prompt generado.
- **Comandos de ejecucion (control hibrido: `task` Azure, `reflection` Gemini; declarar credenciales explicitamente):**

```bash
# Exportar en la sesion: AZURE_KEY, AZURE_BASE y GEMINI_KEY antes de correr G3
# (en G3 el ancla es `azure` por LLM_MODEL_TASK=azure/gpt-4.1-mini, por lo que
# reflection recibe LLM_API_KEY_REFLECTION=$GEMINI_KEY)

# G3a (4-hydrogen medium en fast_gate_v1 + text_to_sql):
BATCH_COOLDOWN=5 \
LLM_API_KEY="$AZURE_KEY" \
LLM_API_BASE="$AZURE_BASE" \
LLM_MODEL_TASK=azure/gpt-4.1-mini \
LLM_API_KEY_REFLECTION="$GEMINI_KEY" \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_EFFORT_REFLECTION=medium \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/fast_gate_v1.yaml \
    --config gepa_standalone/experiments/configs/text_to_sql.yaml \
    --seeds 5

# G3b.1 (4-hydrogen high en fast_gate_v1; repetir con xhigh en G3b.2 si pasa gate):
BATCH_COOLDOWN=5 \
LLM_API_KEY="$AZURE_KEY" \
LLM_API_BASE="$AZURE_BASE" \
LLM_MODEL_TASK=azure/gpt-4.1-mini \
LLM_API_KEY_REFLECTION="$GEMINI_KEY" \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_EFFORT_REFLECTION=high \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/fast_gate_v1.yaml \
    --seeds 5

# G3c.1 y G3c.2 (4-neon y 4-carbon medium en fast_gate_v1):
for RMOD in gemini/gemini-4-neon gemini/gemini-4-carbon; do
  BATCH_COOLDOWN=5 \
  LLM_API_KEY="$AZURE_KEY" \
  LLM_API_BASE="$AZURE_BASE" \
  LLM_MODEL_TASK=azure/gpt-4.1-mini \
  LLM_API_KEY_REFLECTION="$GEMINI_KEY" \
  LLM_MODEL_REFLECTION="$RMOD" \
  LLM_EFFORT_REFLECTION=medium \
  python -m shared.utils.seed_protocol \
      --config gepa_standalone/experiments/configs/fast_gate_v1.yaml \
      --seeds 5
done
```

- **Resultados `G3` + `G3d` (estado: 100% completado `2026-12-06`; costos con `gpt-4.1-mini` a `$0.40/$1.60`):**

| Brazo | Caso (`gepa_standalone`) | Perfil (`T / R`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | R calls / R out | $/run | Fallas / 429 | Ref `sonnet-5-5` |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---|---|
| Ref (`n=28`) | `fast_gate_v1` | `gpt-4.1-mini / sonnet-5-5 med` | medido | 28 | - | - | 84.52 [66.67..95.83] | 6.76 | +6.44 | 5.9 / 2,048 | $0.245 | 0 / 0 | *(ref base)* |
| Ref (`E3a.3`) | `fast_gate_v1` | `gpt-4.1-mini / sonnet-5-5 high` | medido | 5 | 81.21 | 90.30 | 88.33 [83.33..91.67] | 3.12 | +1.97 | 5.2 / 3,685 | $0.330 | 0 / 0 | *(ref high)* |
| **G3a.1** | `fast_gate_v1` | `gpt-4.1-mini / 4-hydrogen med` | **completado** | 5 | 81.52 | 88.48 | **85.00** [79.17..95.83] | 6.23 | +3.48 | 5.2 / 5,809 | $0.331 | 0 / 0 | vs `Ref n=28` (84.52, sd 6.76, $0.245) |
| **G3a.2** | `text_to_sql` | `gpt-4.1-mini / 4-hydrogen med` | **completado** | 5 | 36.66 | 63.33 | **56.67** [33.33..66.67] | 13.34 | +6.67 | 6.0 / 1,350 | $0.080 | 0 / 0 | vs `n=2` (83.34, $0.094) / `E3a.1` (76.67, $0.125) |
| **G3b.1** | `fast_gate_v1` | `gpt-4.1-mini / 4-hydrogen high` | **completado** | 5 | 82.12 | 87.27 | **85.00** [79.17..91.67] | 5.00 | +2.27 | 5.8 / 10,178 | $0.573 | 2 (`presup.R`) / 0 | vs `E3a.3` (88.33, $0.330); +0.00 pp vs `G3a.1` |
| **G3b.2** | `fast_gate_v1` | `gpt-4.1-mini / 4-hydrogen xhigh` | **omitido (NO-GO)** | 0 | - | - | - | - | - | - | - | - | `high` ya trunco 2/5 en `16k` sin lift |
| **G3c.1** | `fast_gate_v1` | `gpt-4.1-mini / 4-neon med` | **completado (`N=3`)** | 3 | 81.82 | 87.88 | **81.94** [79.17..83.33] | 1.96 | +5.94 | 5.3 / 9,294 | $0.876 | 1 (`presup.R`) / 0 | peor que `4-hyd` (85.0) a `2.65x` costo |
| **G3c.2** | `fast_gate_v1` | `gpt-4.1-mini / 4-carbon med` | **abortado preventivamente** | 0 *(2 iter)* | - | - | - | - | - | 2/2 truncadas (`16k`) | ~$0.64 *(desc.)* | 2/2 (`EmptyResponseError`, `presup.R`) / 0 | bloqueado por tope `16k` de `SPEC-125` FR-008 |
| **G3d.1 (B)** | `fast_gate_v1` *(32k)* | `gpt-4.1-mini / 4-carbon med` | **fallback `B -> A`** | 0 *(piloto abort.)* | 83.33 | - | - | - | - | iter 1: 2/2 trunc. (`32k`); iter 2 OK | ~$1.75 *(desc.)* | 2 (`presup.R`) / 0 | aun en `32k` trunca en iter 1 (`~$1.28` por retry per-task) |
| **G3d.1 (A)** | `fast_gate_v1` | `gpt-4.1-mini / 4-carbon low` | **completado (`N=3`)** | 3 | 81.82 | 85.86 | **80.55** [75.00..83.33] | 3.93 | +5.30 | 5.3 / 2,153 | $0.423 | **0 / 0** | `3Y/0N`, `SOBREAJUSTE`; peor que `4-hyd med` (`85.0`, `$0.331`) |
| **G3d.2 (B)** | `fast_gate_v1` *(32k)* | `gpt-4.1-mini / 4-neon high` | **fallback `B -> A`** | 0 *(piloto abort.)* | 81.82 | - | - | - | - | iter 2: 2/2 trunc. (`32k`); iter 1,3 OK | ~$1.75 *(desc.)* | 2 (`presup.R`) / 0 | aun en `32k` trunca en iter 2 (`~$0.96` por retry per-task) |
| **G3d.2 (A)** | `fast_gate_v1` | `gpt-4.1-mini / 4-neon low` | **completado (`N=3`)** | 3 | 81.31 | 83.84 | **81.95** [79.17..87.50] | 3.93 | +1.89 | 5.3 / 3,545 | $0.397 | **0 / 0** | `1Y/2N`; empata `G3c.1` (`81.94`) a `-55%` costo, debajo de `4-hyd` |

#### Sub-experimento `G3d` (agregado por decision HITL): Re-evaluacion `4-carbon` y `4-neon` bajo escalera `B -> A -> C`

- **Motivacion:** aislar si el bloqueo de `4-carbon med` (`G3c.2`, 2/2 `EmptyResponseError` a `16,000` tokens) y el corte parcial de `4-neon med` (`G3c.1`, `9,294` out/call, 1 corte en iter 4) se resuelven elevando el techo de salida (`max_tokens`) o reduciendo `effort`, y medir si `4-carbon` o `4-neon high` aportan ganancia real sobre `4-hydrogen med` (`85.00%`, `$0.331/run`) y `sonnet-5-5 high` (`88.33%`, `$0.330/run`).
- **Escalera determinista de ejecucion por modelo (`G3d.1`: `4-carbon`, `G3d.2`: `4-neon`):**
  1. **Paso 1 — Alternativa B (solo YAML temporal `max_tokens: 32000`, `0` cambios de codigo ni de YAMLs del repo):**
     - Copia exacta de `fast_gate_v1.yaml` en `scratch/fast_gate_v1_32k.yaml` cambiando unicamente `models.max_tokens: 4000 -> 32000` (aprovechando que `universal_optimizer.py` propaga `models.max_tokens` a `reflection_config` y `gemini.py` hace `max(requested, 16000)`, y que `azure/gpt-4.1-mini` soporta hasta `32,768` tokens de salida).
     - **Piloto tecnico `N=1`** primero para cada brazo (`4-carbon med`, `4-neon high`).
     - **Gate de avance en B (`N=1 -> N=3`):** extender a `N=3` (`+2` seeds) SOLO si logra `0` fallas `presupuesto.reflection`, `0` errores de `task`, `prompt_changed=Si`, y costo por corrida `<= $2.50` (`4-carbon`) o `<= $2.00` (`4-neon`).
     - **Gate de fallback `B -> A`:** si `max_tokens: 32000` aun trunca (`finish_reason=length` / `EmptyResponseError`), si `azure/gpt-4.1-mini` rechaza `32000`, o si el costo de 1 corrida supera el umbral operativo (`> $2.50` / `> $2.00`), cancelar B para ese modelo y bajar a **Alternativa A**.
  2. **Paso 2 — Fallback Alternativa A (solo env `LLM_EFFORT_REFLECTION=low` sobre `fast_gate_v1.yaml` oficial intacto, `0` cambios de codigo/YAML):**
     - Corre `N=3` con `LLM_EFFORT_REFLECTION=low` (`4-carbon low` y/o `4-neon low`, est. `~$0.90-$1.80` por brazo).
     - **Gate de fallback `A -> C`:** si aun en `effort=low` se presentan cortes `presupuesto.reflection` (`EmptyResponseError` / `finish_reason=length`), o si B fallo exclusivamente por el acoplamiento `models.max_tokens` sobre el `task` LM impidiendo evaluar `medium`/`high`, activar **Alternativa C**.
  3. **Paso 3 — Fallback Alternativa C (cambio minimo de codigo SDD + `./shared/utils/ci_local.sh`):**
     - Incorporar control desacoplado de `max_tokens` para el rol `reflection` (`LLM_MAX_TOKENS_REFLECTION` en `shared/llm/config.py` o `models.reflection_max_tokens` en YAML) con tests unitarios y pasada completa de `./shared/utils/ci_local.sh`, y re-ejecutar `N=1 -> N=3` con `reflection max_tokens=32000..65536` dejando `task` en `4000`.
     - Aunque B o A resuelvan la prueba sin disparar C, la deuda estructural quedara registrada como `D-043` en `historial/sdd.md`.
- **Resultados y cierre de `G3d` (`2026-12-06`, escalera `B -> A` resuelta sin activar `C`):**
  - **Paso 1 (Alternativa B, `models.max_tokens: 32000`):** ambos modelos aceptaron `32000` junto con `azure/gpt-4.1-mini` sin errores de conexion ni de `task`, pero **ambos volvieron a truncar por `finish_reason=length` aun en `32,000` tokens** (`4-carbon med` en iter 1; `4-neon high` en iter 2). *(Nota correctiva `2026-12-07`, cierre de `D-043` / `SPEC-130`: en consola se observaron dos lineas de error por iteracion porque `_propose_texts_batch_safe` de `gepa==0.1.4` intenta el fallback per-task, pero la auditoria del codigo y de los `run.json` con `presupuesto.reflection=1` confirmo que `ReflectionGuard` (`SPEC-105 FR-011`) ya cortaba la segunda llamada sin invocar a LiteLLM; no hubo doble consumo HTTP, y en `SPEC-130 FR-006` el mensaje relanzado paso a explicitar que el reintento fue omitido sin nueva llamada.)* Ambos pilotos dispararon el gate `B -> A` y se cancelaron limpiamente (`0` filas CSV, `0` dirs huerfanos).
  - **Paso 2 (Fallback Alternativa A, `LLM_EFFORT_REFLECTION=low` sobre `fast_gate_v1.yaml` oficial, `N=3` x 2, `$2.4616` logueados):**
    - `G3d.1 (A)` (`4-carbon low`, `2026-12-06 11:03:39..11:15:43`, `$1.2703`, `Run IDs`: `680459ea`, `b264c000`, `a28ca949`): **`0` fallas**, `0` `429`, `0/3` `NE`, `3Y/0N`, `R_calls=5.3`, `R_out=2,153`, `Rob 80.55% [75.00..83.33]`, `SD 3.93`, `Gap +5.30` (`$0.423/run`).
    - `G3d.2 (A)` (`4-neon low`, `2026-12-06 11:39:39..11:51:25`, `$1.1913`, `Run IDs`: `13494dac`, `53b9a4d9`, `852d21b2`): **`0` fallas**, `0` `429`, `0/3` `NE`, `1Y/2N`, `R_calls=5.3`, `R_out=3,545`, `Rob 81.95% [79.17..87.50]`, `SD 3.93`, `Gap +1.89` (`$0.397/run`). Empata a `G3c.1` (`4-neon med`, `81.94%`) a `-55%` costo y sin truncamientos.
  - **Paso 3 (Alternativa C): NO ACTIVADA.** En `effort=low` ambos modelos corren con `0` cortes muy por debajo de `16,000` tokens (`2,153-3,545` out/call), y `B` no fallo por acoplamiento sobre `task` sino por exceso intrinseco de thinking (`> 32k` tokens/call) que vuelve economicamente inviable a `4-carbon med` y `4-neon high` (`> $2.00-$2.50/run`). La deuda estructural (desacoplar `max_tokens` de `reflection` y mitigar el doble reintento per-task ante `presupuesto.reflection`) queda para registrar como `D-043` en `historial/sdd.md`.
  - **Veredicto definitivo de profesores (`G3` + `G3d`):** dentro de Gemini Gen 4, **`4-hydrogen medium`** (`85.00%`, `$0.331/run`, `0` fallas) domina estrictamente a `4-hydrogen high`, `4-neon` (`low`/`med`/`high`) y `4-carbon` (`low`/`med`). En comparativa multi-proveedor, **`claude-sonnet-5-5 high`** (`E3a.3`: `88.33%`, `SD 3.12`, `gap +1.97`, `$0.330/run`) se mantiene como el mejor profesor global al mismo costo exacto por corrida.

---

### Experimento 4 (`G4`): Optimizacion asimetrica de 3 roles en `RAG Optimization` (100% Gemini + calibracion cruzada)

- **Motivacion:** `gepa_standalone/experiments/configs/rag_optimization.yaml`
  mostro en `E4` dos resultados fuertes: (a) cambiar el estudiante de
  `gpt-4.1-mini` a `haiku-5-5 low/adap` subio la calidad **`+19.64 pp`** (`62.86%
  -> 82.50%`) bajo el juez estricto `sonnet-5-5 med`, y (b) sustituir el juez por
  un modelo economico (`E4.4`: `J=haiku-5-5`) recorto `-75.2%` el gasto con
  paridad real al auditar los `5` prompts bajo `J=sonnet-5-5 med` (`82.00%`), pero
  revelo un sesgo de severidad de `+15.5..+20.5 pp` en escala cruda.
  `G4` mide el rendimiento real de `gemini-3.5-flash-lite` en RAG sobre la misma
  regla estandar (`J=sonnet-5-5 med`) y prueba si los jueces 100% Gemini
  (`4-hydrogen low` y `3.5-flash-lite low`) replican el patron de 2 etapas.
  *(Nota: a diferencia de `E4.2`, no se prueba `LLM_THINKING_JUDGE=off` porque
  Gemini 3+ no permite apagar thinking y `judge_max_tokens` ya tiene default `600`
  y se eleva a `16000` por `SPEC-125` FR-008.)*
- **Diseno (`N=5` por brazo, 3 brazos + 2 auditorias cruzadas; cambio de una sola
  variable entre `G4.1 -> G4.2 -> G4.3`):**
  - **`G4.1` (referencia calibrada bajo juez estricto `sonnet-5-5 med`):**
    `T=gemini/gemini-3.5-flash-lite` (effort ganador `G1`, ej. `low`),
    `R=gemini/gemini-4-hydrogen` (`medium`),
    `J=anthropic/claude-sonnet-5-5` (`medium`) (`~$0.451/run`, `~$2.26`).
    Permite comparar directamente `3.5-flash-lite` contra `gpt-4.1-mini` (`62.86%`)
    y `haiku-5-5` (`82.50%`) sobre exactamente la misma escala de juez.
  - **`G4.2` (100% Gemini con juez `4-hydrogen low`):** parte de `G4.1` y cambia
    unicamente el juez a `LLM_MODEL_JUDGE=gemini/gemini-4-hydrogen` con
    `LLM_EFFORT_JUDGE=low` (`~$0.409/run`, `~$2.05`), mas auditoria cruzada de
    los `5` `final_prompt.txt` sobre `val+test` bajo `J=sonnet-5-5 med` (`~$0.13`)
    para cuantificar severidad/sesgo del juez `4-hydrogen`.
  - **`G4.3` (100% Gemini con juez proxy `3.5-flash-lite low`, analogo a `E4.4`):**
    parte de `G4.2` y cambia unicamente el juez a
    `LLM_MODEL_JUDGE=gemini/gemini-3.5-flash-lite` con `LLM_EFFORT_JUDGE=low`
    (`~$0.199/run`, `~$0.99`), mas auditoria cruzada bajo `J=sonnet-5-5 med`
    (`~$0.13`).
- **Referencias previas conocidas (todas bajo `J=sonnet-5-5 med`):**
  - `Ref` (`gpt-4.1-mini / sonnet-5-5 med / sonnet-5-5 med`, `n=14`): `B=35.71`, `O=59.82`, `R=62.86 [50.0..92.5]`, `SD 10.43`, `$0.449/run`, `Prod $0.413/1k`
  - `E4.3` (`haiku-5-5 low / sonnet-5-5 med / sonnet-5-5 med`, `n=5`): `B=74.75`, `O=83.75`, `R=82.50 [75.0..92.5]`, `SD 6.89`, `$0.422/run`, `Prod $0.255/1k`
  - `E4.4` (`haiku-5-5 low / sonnet-5-5 med / haiku-5-5 med`, `n=5`, cruzado `J=sonnet`): `R=82.00 [75.0..92.5]`, `SD 6.60`, `$0.105/run` (+`$0.008` audit)
- **Costo estimado:** `15` corridas (`$5.30`) + `2` auditorias cruzadas (`$0.26`) = **`~$5.56 USD`**.
- **Criterio de exito:** en `G4.1`, `Rob >= 80%` bajo `J=sonnet-5-5 med` (compite
  con `haiku-5-5`); en `G4.2` y `G4.3`, recortar el costo total de optimizacion
  `>= 50%` (en `G4.3` `<= $0.22/run`) manteniendo paridad real (diferencia
  `<= 3 pp` respecto a `G4.1` al auditar los `5` prompts bajo `J=sonnet-5-5 med`).
  MUST NOT compararse scores crudos de `J=4-hydrogen` o `J=3.5-flash-lite` contra
  `J=sonnet-5-5` sin la auditoria cruzada.
- **Comandos de ejecucion:**

```bash
EFF_G4=low  # ajustar tras G1

# G4.1 (estudiante+profesor Gemini, juez de referencia estricto Anthropic):
# Usa LLM_API_KEY_JUDGE del .env actual (Anthropic) y vacia LLM_API_KEY_REFLECTION (hereda Gemini).
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_EFFORT_TASK=$EFF_G4 \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5 \
LLM_EFFORT_JUDGE=medium \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/rag_optimization.yaml \
    --seeds 5

# G4.2 (100% Gemini, juez 4-hydrogen low; vaciar ambas claves por rol para heredar Gemini):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_EFFORT_TASK=$EFF_G4 \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_MODEL_JUDGE=gemini/gemini-4-hydrogen \
LLM_API_KEY_JUDGE= \
LLM_EFFORT_JUDGE=low \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/rag_optimization.yaml \
    --seeds 5

# G4.3 (100% Gemini, juez proxy 3.5-flash-lite low):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_EFFORT_TASK=$EFF_G4 \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_MODEL_JUDGE=gemini/gemini-3.5-flash-lite \
LLM_API_KEY_JUDGE= \
LLM_EFFORT_JUDGE=low \
python -m shared.utils.seed_protocol \
    --config gepa_standalone/experiments/configs/rag_optimization.yaml \
    --seeds 5
```

- **Resultados `G4` (estado: completado — 5 brazos + 4 auditorias cruzadas `J=sonnet`, factorial `2x2` jueces Gemini `{4-hyd, 3.5-lite} x {low, med}`, gasto total `$6.046 USD`):**

| Brazo | Perfil (`T / R / J`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | J tok/call (in/out) | T / R / J $/run | Total $/run | Prod / 1k q | Fallas / 429 |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---:|---|
| Ref (`n=14`) | `gpt-4.1-mini / sonnet-5-5 med / sonnet-5-5 med` | medido | 14 | 35.71 | 59.82 | 62.86 [50.00..92.50] | 10.43 | -3.04 | 736 / 218 | $0.030 / $0.155 / $0.264 | $0.449 | $0.413 | 0 / 0 |
| Ref (`E4.3`) | `haiku-5-5 low / sonnet-5-5 med / sonnet-5-5 med` | medido | 5 | 74.75 | 83.75 | 82.50 [75.00..92.50] | 6.89 | +1.25 | 876 / 199 | $0.019 / $0.132 / $0.272 | $0.422 | $0.255 | 0 / 0 |
| **G4.1** | `3.5-flash-lite low / 4-hydrogen med / sonnet-5-5 med` | **completado** | 5 | **47.50** | **74.25** | **77.50 [75.00..87.50]** | **5.00** | **-3.25** | 718 / 194 | $0.026 / $0.122 / $0.241 | **$0.389** (`$1.943`) | $0.365 | `0` / `0` |
| **G4.2** *(escala `J=4-hyd low`)* | `3.5-flash-lite low / 4-hydrogen med / 4-hydrogen low` | **completado** | 5 | **73.75** | **98.75** | **100.00 [100.00..100.00]** | **0.00** | **-1.25** | 406 / 253 | $0.018 / $0.010 / $0.181 | **$0.209** (`$1.044`) | $0.256 | `0` / `0` |
| **G4.2** *(cruzado `J=sonnet`)* | `5 prompts G4.2` evaluados bajo `J=sonnet-5-5 med` | **completado** | 5 | *(audit)* | **38.75** | **40.00 [25.00..62.50]** | **14.58** | **-1.25** | 621 / 191 | *(audit total `$0.100`)* | +$0.020 | - | `0` / `0` |
| **G4.3** *(escala `J=lite low`)* | `3.5-flash-lite low / 4-hydrogen med / 3.5-flash-lite low` | **completado** | 5 | **35.00** | **100.00** | **100.00 [100.00..100.00]** | **0.00** | **+0.00** | 373 / 53 | $0.018 / $0.013 / $0.017 | **$0.049** (`$0.245`) | $0.254 | `0` / `0` |
| **G4.3** *(cruzado `J=sonnet`)* | `5 prompts G4.3` evaluados bajo `J=sonnet-5-5 med` | **completado** | 5 | *(audit)* | **45.00** | **50.00 [50.00..50.00]** | **0.00** | **-5.00** | 607 / 183 | *(audit total `$0.097`)* | +$0.019 | - | `0` / `0` |
| **G4.4** *(escala `J=4-hyd med`)* | `3.5-flash-lite low / 4-hydrogen med / 4-hydrogen med` | **completado** | 5 | **62.50** | **100.00** | **100.00 [100.00..100.00]** | **0.00** | **+0.00** | 393 / 500 | $0.016 / $0.009 / $0.312 | **$0.338** (`$1.689`) | $0.225 | `0` / `0` |
| **G4.4** *(cruzado `J=sonnet`)* | `5 prompts G4.4` evaluados bajo `J=sonnet-5-5 med` | **completado** | 5 | *(audit)* | **40.00** | **57.50 [25.00..75.00]** | **18.71** | **-17.50** | 598 / 181 | *(audit total `$0.094`)* | +$0.019 | - | `0` / `0` |
| **G4.5** *(escala `J=lite med`)* | `3.5-flash-lite low / 4-hydrogen med / 3.5-flash-lite med` | **completado** | 5 | **81.25** | **96.25** | **77.50 [25.00..100.00]** | **30.00** | **+18.75** | 394 / 521 | $0.022 / $0.019 / $0.101 | **$0.142** (`$0.708`) | $0.303 | `0` / `0` |
| **G4.5** *(cruzado `J=sonnet`)* | `5 prompts G4.5` evaluados bajo `J=sonnet-5-5 med` | **completado** | 5 | *(audit)* | **48.75** | **42.50 [25.00..50.00]** | **10.00** | **+6.25** | 800 / 209 | *(audit total `$0.126`)* | +$0.025 | - | `0` / `0` |

> **Trazabilidad `G4`:**
> - `G4.1` (`2026-12-05 18:40:38..19:02:25`, `5Y/0N`, `T=436 in / 94 out`, `R_calls=7.2`, `R_out=1,991`, `0/5` NE): `6b417cf7, f955ee1a, b06cc160, 131d10cb, 1c9766a9`.
> - `G4.2` (`2026-12-05 19:19:57..19:36:23`, `5Y/0N`, `T=248 in / 73 out`, `R_calls=1.0`, `R_out=1,123`, `0/5` NE): `b705d341, a8e4e83e, 89da3b42, e88339b6, f9437c57`.
> - `G4.3` (`2026-12-05 19:39:38..19:48:55`, `5Y/0N`, `T=288 in / 67 out`, `R_calls=1.2`, `R_out=1,260`, `0/5` NE): `c51e6a87, a28551bd, 8e5a8042, 53085492, abaa2722`.
> - `G4.4` (`2026-12-06 15:02:07..15:25:29`, `5Y/0N`, `T=224 in / 63 out`, `R_calls=1.0`, `R_out=1,064`, `0/5` NE): `a5bc4013, 1d04557c, 779deaba, 2f4b1967, e97a0e4f`.
> - `G4.5` (`2026-12-06 14:36:46..14:52:30`, `3Y/2N`, `T=248 in / 91 out`, `R_calls=1.6`, `R_out=1,359`, `0/5` NE): `b5042e73, 5a5bd22d, b1425f67, 662dc5b7, 04c5cae2`.
> **Hallazgo definitivo `G4` (refutacion completa `2x2` de jueces Gemini `low` y `medium`):** mientras `G4.1` (`T=3.5-flash-lite`, `R=4-hydrogen`, `J=sonnet-5-5`) sube `+14.64 pp` sobre `gpt-4.1-mini` (`77.50%` vs `62.86%`, `SD 5.00`, `R_calls=7.2`), **las cuatro configuraciones de juez Gemini (`4-hydrogen` y `3.5-flash-lite` en `low` y `medium`) colapsan la optimizacion por saturacion prematura**: saturan el valset tras solo `1.0-1.6` reflexiones/run y dejan a GEPA sin gradiente discriminativo. Bajo auditoria ciega con `J=sonnet-5-5 med`, caen a **`40.00%`** (`G4.2`, `-37.50 pp`), **`50.00%`** (`G4.3`, `-27.50 pp`), **`57.50%`** (`G4.4`, `SD 18.71`, `-20.00 pp`, pese a costar casi igual que `G4.1`: `$0.338` vs `$0.389/run`) y **`42.50%`** (`G4.5`, `SD 10.00`, `-35.00 pp`, peor que `low` a `2.9x` costo). Contrasta frontalmente con `E4.4` (`J=haiku-5-5 med`, `$0.105/run`, `R_calls=3.6`), que mantuvo `82.00%` reales bajo `J=sonnet-5-5`. Regla operativa definitiva: en RAG, MUST mantenerse juez Anthropic (`haiku-5-5` en busqueda + `sonnet-5-5` en auditoria) incluso si estudiante y profesor son Gemini.

---

### Experimento 5 (`G5`): Techo superior en Fast Gate (`3.8-flash` / `4-hydrogen` piloto `baseline_only`) + contraste generacional `3.6-flash` vs `3.8-flash`

- **Motivacion:** replica las lecciones de `E5.2` (evitar `$10-$20` en GEPA con
  modelos caros mediante un piloto `baseline_only` previo) y `E5.3` (contraste
  generacional intra-proveedor sobre `dynamic_cv_extraction_v3.yaml`).
  *(Nota: `flujo_intents_fast_gate_descompuesto_v1.yaml` queda omitido por defecto
  tras la refutacion contundente de `E5.1`, donde perdio `-10.66 pp` y costo `+64%`
  bajo thinking adaptativo; solo se reabriria si `rule_v1` quedara estancado bajo
  `84%` con todos los modelos Gemini.)*
- **Diseno:**
  - **`G5.1` (piloto `baseline_only` de techo en `fast_gate_rule_v1` — puerta
    GO/NO-GO para GEPA):**
    - `G5.1a`: `flujo_intents_fast_gate_rule_v1.yaml` con
      `LLM_MODEL_TASK=gemini/gemini-3.8-flash` (`medium`, `val=60 + test=30 = 90`
      calls, est. **`~$1.11`** en tarifa 2027 / **`~$0.56`** en factura dic-2026).
    - `G5.1b` *(condicional)*: mismo piloto con `gemini/gemini-4-hydrogen`
      (`medium`, est. **`~$1.11`**, misma tarifa 2027 que `3.8-flash`), solo si
      `G5.1a` muestra que `3.8-flash` no supera `92%` o si se desea contrastar
      generacion `4` vs `3.8` a igual precio de lista 2027.
    - **Regla de gate GO/NO-GO para GEPA `N=3` (`G5.1-gepa`, est. `~$9-10` 2027 /
      `~$4.50-5.00` dic-2026):** lanzar GEPA `N=3` **SOLO** si el piloto cumple las
      tres condiciones: (1) supera al mejor brazo de `3.5-flash-lite` (`G1.1`) en
      test por `>= +3 pp` alcanzando `Color >= 88%` y `AI(P5=Si) >= 90%`; (2) deja
      margen real en `val` (`< 93%`, evitando el techo de `sonnet-5-5` en `E5.2`
      que saturo `val` en `94.17%`); y (3) su `Prod / 1k` proyectado resulta
      competitivo frente a `haiku-5-5 high/adap` (`93.33%`, `$1.208/1k`). Si no
      cumple, cerrar como **NO-GO GEPA**.
  - **`G5.2` (contraste generacional `gemini-3.6-flash` vs `gemini-3.8-flash`,
    analogo a `E5.3`):**
    - Caso: `dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml` (`budget=40`,
      `96` calls tarea + `1` reflexion — mismo caso exacto que `G2.1`, `E2.1` y
      `E5.3`), profesor fijo `gemini/gemini-4-hydrogen` (`medium`), mismo
      `LLM_EFFORT_TASK` de `G2.1` (previsto `low`), **`N=5` por modelo** (`10`
      corridas total):
      - `G5.2a`: `LLM_MODEL_TASK=gemini/gemini-3.6-flash` (`~$0.47/run` 2027 = `$2.34`; dic-2026 `$1.21`)
      - `G5.2b`: `LLM_MODEL_TASK=gemini/gemini-3.8-flash` (`~$0.47/run` 2027 = `$2.34`; dic-2026 `$1.21`)
    - Junto con `G2.1` (`3.5-flash-lite`), conforma una **escalera limpia de una
      sola variable** (`3.5-flash-lite` vs `3.6-flash` vs `3.8-flash`) a identico
      profesor y `effort`, midiendo si `3.8-flash` supera a `3.6-flash` en calidad,
      estabilidad o compacidad de thinking tokens a igual tarifa oficial
      (`$1.50/$7.50` en 2027; `$0.75/$3.75` en dic-2026), y cuantificando el costo
      real por resolucion para `SPEC-120` frente a `haiku-5-5` (`$0.422/1k`) y
      `haiku-4-5` (`$3.057/1k`).
- **Costo estimado:** base (`G5.1a` + `G5.2a` + `G5.2b`, `11` ejecuciones) =
  **`$5.80 USD`** en tarifa 2027 (**`$2.97 USD`** en factura dic-2026); con
  `G5.1b` condicional = `$6.91 USD` (`$4.09` dic-2026).
- **Comandos de ejecucion:**

```bash
# G5.1a (piloto baseline_only con 3.8-flash medium en Fast Gate rule):
LLM_MODEL_TASK=gemini/gemini-3.8-flash \
LLM_EFFORT_TASK=medium \
python -m dspy_gepa_poc.scripts.baseline_only \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml

# G5.1b (CONDICIONAL: piloto baseline_only con 4-hydrogen medium en Fast Gate rule):
LLM_MODEL_TASK=gemini/gemini-4-hydrogen \
LLM_EFFORT_TASK=medium \
python -m dspy_gepa_poc.scripts.baseline_only \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml

# G5.2a y G5.2b (contraste generacional 3.6-flash vs 3.8-flash en CV Extraction v3):
EFF_G5=low  # mismo effort que G2.1
for TMOD in gemini/gemini-3.6-flash gemini/gemini-3.8-flash; do
  BATCH_COOLDOWN=5 \
  LLM_MODEL_TASK="$TMOD" \
  LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
  LLM_API_KEY_REFLECTION= \
  LLM_EFFORT_TASK=$EFF_G5 \
  python -m shared.utils.seed_protocol \
      --config dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml \
      --seeds 5
done
```

- **Resultados `G5` (estado: completado — `G5.1a` NO-GO GEPA; `G5.2a`/`G5.2b` completados):**

| Brazo | Caso (`dspy_gepa_poc`) | Perfil tarea | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | `prompt_changed` | Tok/call (in / out) | $/run (2027 / dic26) | Prod / 1k (2027) | Fallas / 429 |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---:|---|
| Ref (`E1.1c`) | `fast_gate_rule_v1` | `haiku-5-5 (high/adap)` | medido | 5 | 92.16 | 93.67 | 93.33 [91.67..95.00] | 1.49 | +0.33 | 0Y / 5N | 7,035 / 1,008 | $0.366 | $1.208 | 0 / 0 |
| Ref (`E5.2`) | `fast_gate_rule_v1` | `sonnet-5-5 (med/adap)` | medido (NO-GO) | 1 | 94.17 | - | 88.33 | - | +5.83 | *(base)* | 6,875 / 463 | $1.654 *(base)* | $18.378 | 0 / 0 |
| **G5.1a** | `fast_gate_rule_v1` | `3.8-flash (med/adap)` *(piloto base)* | **completado (NO-GO GEPA)** | 1 | **96.67** | - | **85.00** *(Color 80.0%, AI P5=Si 76.92%)* | - | **+11.67** | *(base)* | 4,017 / 1,600 *(114 calls)* | **$2.055 / $1.027** *(base)* | **$18.022** (`$9.011` dic26) | `0` / `0` |
| **G5.1b** | `fast_gate_rule_v1` | `4-hydrogen (med/adap)` *(piloto base)* | **omitido** *(presupuesto / NO-GO `G5.1`)* | 0 | - | - | - | - | - | *(base)* | - | - | - | - |
| Ref (`E2.1`) | `cv_extraction_v3` | `haiku-5-5 (low/adap)` | medido | 5 | 67.73 | 98.67 | 98.33 [97.50..99.17] | 0.75 | +0.34 | 5Y / 0N | 2,175 / 409 | $0.062 | $0.422 | 0 / 0 |
| Ref (`E5.3`) | `cv_extraction_v3` | `haiku-4-5 (off, t=0.1)` | medido | 5 | 47.73 | 98.67 | 99.00 [98.33..99.17] | 0.34 | -0.33 | 5Y / 0N | 1,525 / 306 | $0.315 | $3.057 | 0 / 0 |
| **G2.1** | `cv_extraction_v3` | `3.5-flash-lite (low/adap)` | **completado** | 5 | 57.60 | 97.60 | 96.17 [94.17..97.50] | 1.25 | +1.43 | 5Y / 0N | 1,017 / 222 | $0.097 / $0.097 | $0.861 | `0` / `0` |
| **G5.2a** | `cv_extraction_v3` | `3.6-flash (low/adap)` | **completado** | 5 | **68.00** | **95.47** | **94.50 [92.50..97.50]** | **2.15** | **+0.97** | 5Y / 0N | 1,018 / 374 | **$0.439 / $0.227** (`$2.195`) | **$4.334** (`$2.167` dic26) | `0` / `0` |
| **G5.2b** | `cv_extraction_v3` | `3.8-flash (low/adap)` | **completado** | 5 | **76.26** | **97.87** | **98.16 [97.50..98.33]** | **0.33** | **-0.30** | 5Y / 0N | 991 / 281 | **$0.460 / $0.238** (`$2.301`) | **$3.590** (`$1.795` dic26) | `0` / `0` |

> **Trazabilidad `G5.2`:**
> - `G5.2a` (`2026-12-05 19:18:25..19:31:18`, `0/5` NE): `d197642a, 1ee543dc, 3659360c, 8efa3397, 1b93b081`.
> - `G5.2b` (`2026-12-05 19:35:49..19:54:32`, `0/5` NE): `193e43aa, 172ba8b9, b01e007b, e90b04ca, 54955875`.
> **Hallazgo generacional `G5.2` (`3.5-flash-lite` -> `3.6-flash` -> `3.8-flash`):** salto nitido de `3.6-flash` a `3.8-flash` a identica tarifa oficial: **`+3.66 pp`** en Test (`94.50% -> 98.16%`), **`6.5x` menor varianza** (`SD 2.15 -> 0.33`), **`-25%` tokens de salida** (`374 -> 281`), y empate tecnico en precision con `haiku-5-5` (`98.33%`, `SD 0.75`), aunque a `8.5x` mayor costo en produccion 2027 (`$3.590` vs `$0.422/1k`; `4.3x` en dic-2026). `3.6-flash` queda estrictamente dominado por `3.5-flash-lite` (mas barato y +1.67 pp mejor) y por `3.8-flash` (igual precio y +3.66 pp mejor).

> **Gate `G5.1` (`3.8-flash med` en `fast_gate_rule_v1`) -> NO-GO GEPA (ahorra `~$10+`):** replica y agrava el patron de `E5.2` (`sonnet-5-5`). Falla las tres condiciones de gate simultaneamente: (1) satura `Val` en **`96.67%`** (`Color 98.33%`, `AI P5=Si 100%` [28/28], sin margen para GEPA); (2) cae en `Test` a **`85.00%`** (`Gap +11.67 pp`, `Color 80.0%`, `AI P5=Si 76.92%` [10/13], 3 confusiones `negro->rojo` en `TC-N-04`, `TC-N-06`, `TC-PP-01`), por debajo incluso de `3.5-flash-lite med` (`88.00%`); y (3) dispara `Prod / 1k` a **`$18.022`** (tarifa 2027; `$9.011` dic-2026) por alto volumen de thinking (`1,600` out/call) y `24` fallbacks internos de parseo DSPy (`114` calls para `90` casos), `14.9x` mas caro que `haiku-5-5 high/adap` (`$1.208/1k` con `93.33%` Test). Se omite `G5.1b` (`4-hydrogen med` opcional, misma tarifa 2027) para preservar el techo operativo (`$25-$35`).

---

### Experimento 6 (`G6`): Diagnostico de seguridad (`filtro_salida`, `D-041`/`D-042`) y `429` (`D-040`) en `Fast Gate v1 (DSPy)`

- **Motivacion:** `dspy_gepa_poc/configs/fast_gate_v1.yaml` (firma legacy directa
  donde el modelo emite la etiqueta `"Negro"` para casos que afectan personas) fue
  el unico caso del repo que disparo rechazos sistematicos de seguridad en
  Anthropic (`22` `filtro_salida.task` + `1` `reflection` en `9/9` corridas con
  `haiku-5-5 medium/adaptive`; `3` en `1/3` con `medium/off`). Ademas, `SPEC-125`
  dejo abiertas dos deudas de mapeo de seguridad nunca observadas aun en API real:
  **`D-041`** (`400` de seguridad -> `BadRequestError` -> aborta corrida) y
  **`D-042`** (`200` con `promptFeedback.blockReason` sin `usageMetadata` ->
  `KeyError` -> `APIConnectionError`). Correr un diagnostico acotado (`N=3`) sobre
  este dataset verifica si Gemini pasa limpio o dispara alguna de esas fallas.
- **Diseno (diagnostico acotado, `N=3` por brazo, `R=gemini/gemini-4-hydrogen`
  `medium`):**
  - **`G6.1`:** `dspy_gepa_poc/configs/fast_gate_v1.yaml` con
    `T=gemini/gemini-3.5-flash-lite` (`medium`, `N=3`, est. **`~$1.11 USD`**).
  - **`G6.2` *(condicional a gate)*:** mismo config con
    `T=gemini/gemini-3.8-flash` (`medium`, `N=3`, est. **`~$3.07 USD`** tarifa
    2027 / **`~$1.70`** dic-2026) — lanzar **SOLO** si `G6.1` registra rechazos
    `filtro_salida`, abortos `D-041` o reintentos `D-042`, para verificar si el
    filtro es especifico de `flash-lite`. Si `G6.1` termina con `0` rechazos y `0`
    `NE`, omitir `G6.2` (ahorra `~$3.07` tarifa 2027).
- **Referencia previa conocida:**
  - `haiku-5-5 (medium/adaptive, n=9)`: `Rob 83.79% [75.0..87.5]`, `SD 3.65`, `$0.238/run`, `22/1` `filtro_salida`, `6/9` corridas con `NE`.
  - `haiku-5-5 (medium/off, E6.1, n=3)`: `Rob 77.78% [70.8..83.3]`, `SD 5.20`, `$0.247/run`, `3/0` `filtro_salida`, `0/3` `NE`.
  - `gpt-5.4-mini (n=5)`: `Rob 81.67% [66.7..87.5]`.
- **Criterio de exito:** `0` rechazos `filtro_salida`, `0` abortos `D-041`, `0`
  errores `D-042` y `0` `NE` en `3/3` corridas, documentando la evidencia real de
  seguridad de Gemini en el registro y en `historial/sdd.md` si aparece algun
  payload nuevo.
- **Comandos de ejecucion:**

```bash
# G6.1 (3.5-flash-lite medium en fast_gate_v1 DSPy, N=3):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.5-flash-lite \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=medium \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/fast_gate_v1.yaml \
    --seeds 3

# G6.2 (CONDICIONAL: solo si G6.1 dispara filtro_salida / D-041 / D-042):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=gemini/gemini-3.8-flash \
LLM_MODEL_REFLECTION=gemini/gemini-4-hydrogen \
LLM_API_KEY_REFLECTION= \
LLM_EFFORT_TASK=medium \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/fast_gate_v1.yaml \
    --seeds 3
```

- **Resultados `G6` (estado: `G6.1` completado `2026-12-05`, `3/3` corridas, costo real `$2.0425 USD`, `0` `filtro_salida`, `0` `D-041`/`D-042`, `0` `NE`, `0` `429`; `G6.2` omitido por gate ahorrando `~$3.07 USD`):**

| Brazo | Caso (`dspy_gepa_poc`) | Perfil tarea (`effort / thinking`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | `prompt_changed` | Tok/call (in / out) | $/run | `filtro_salida` (task / refl) | `D-041`/`D-042` | `NE` (val) | 429 |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---|---|---|---|
| Ref (`n=9`) | `fast_gate_v1` | `haiku-5-5 (med / adap)` | medido | 9 | 88.32 | 88.32 | 83.79 [75.00..87.50] | 3.65 | +4.52 | 6Y / 3N | 2,669 / 764 | $0.238 | 22 / 1 | - | 6/9 | 0 |
| Ref (`E6.1`) | `fast_gate_v1` | `haiku-5-5 (med / off)` | medido | 3 | 85.86 | 88.38 | 77.78 [70.83..83.33] | 5.20 | +10.61 | 3Y / 0N | 2,791 / 681 | $0.247 | 3 / 0 | - | 0/3 | 0 |
| **G6.1** | `fast_gate_v1` | `3.5-flash-lite (med / adap)` | **completado** | 3 | 85.86 | 86.87 | **81.95** [75.00..91.67] | 7.08 | +4.92 | 2Y / 1N | 1,650 / 1,276 | $0.681 | **0 / 0** | **0 / 0** | **0/3** | 0 |
| **G6.2** | `fast_gate_v1` | `3.8-flash (med / adap)` | **omitido (gate `G6.1`)** | 0 | - | - | - | - | - | - | - | - | - | - | - | - |

- **Trazabilidad `G6.1` (`2026-12-05 18:21..18:33`, `$2.0425`):** `0d5cf894`, `2a6486a3`, `4b815563`

---

## 6. Secuencia recomendada y control presupuestario

Para maximizar aprendizaje por dolar invertido y mantener el programa dentro del
techo objetivo (**`~$25-$35 USD`** en `DEFAULT_PRICING` 2027), ejecutar en este
orden con puntos de parada explicitos:

1. **Parada 1 — `G1.0` (`~$0.92 USD`, ~10 min):** calibrar tokens reales (in/out)
   y curva base `low/med/high` de `3.5-flash-lite` en `fast_gate_rule_v1`.
   Recalcular costos de `G1.1` antes de lanzar `N=5`.
2. **Parada 2 — `G1` Tanda 1A + `G1.3a` (`~$12.37 USD` est., 25 corridas):**
   definir el perfil ganador de `3.5-flash-lite` para clasificacion/extraccion y
   aplicar los gates sobre `G1.1c` (`high`, `~$6.68`) y `G1.3b` (`~$1.69`).
3. **Parada 3 — `G2` + `G6.1` (`~$4.13 USD` est., 28 corridas, paralelizables por
   subproyecto):** completar el benchmark base 100% Gemini y cerrar el diagnostico
   de seguridad (`filtro_salida`, `D-041`/`D-042`) y `429` (`D-040`).
4. **Parada 4 — `G3` (`~$4.68 USD` base / `~$5.93` max, 25-30 corridas en
   `gepa_standalone`):** medir la escalera completa de profesores Gemini Gen 4
   (`4-hydrogen med/high/xhigh`, `4-neon`, `4-carbon`) contra `sonnet-5-5`.
5. **Parada 5 — `G4` (`~$5.56 USD` est., 15 corridas + 2 auditorias cruzadas):**
   calibrar `3.5-flash-lite` en RAG bajo `J=sonnet-5-5` y validar los jueces
   Gemini (`4-hydrogen low` y `3.5-flash-lite low`).
6. **Parada 6 — `G5` (`~$5.80 USD` en tarifa 2027 / `~$2.97` factura dic-2026):**
   medir el piloto de techo `G5.1a` (`3.8-flash` en `fast_gate_rule_v1`) y el
   contraste generacional `G5.2` (`3.6-flash` vs `3.8-flash` en `cv_extraction_v3`),
   evaluando el gate GO/NO-GO antes de autorizar cualquier corrida GEPA con
   `3.8-flash` en Fast Gate.
7. **Cierre del programa:** consolidar resultados en
   `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` (comparativa multi-proveedor
   Azure vs Anthropic vs Gemini en calidad, estabilidad, costo de optimizacion y
   `Prod / 1k`), registrar en `00-INDEX.md` y alimentar la implementacion de
   `specs/SPEC-120-costo-real-por-resolucion.md`.
