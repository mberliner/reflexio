# Analisis Consolidado — Blueprint 100% Gemini para `flujo_intents` (4 etapas sin Anthropic)

> SSOT de resultados, matriz de decision operativa por etapa y comparativa
> calidad/estabilidad/costo del programa **100% Gemini (`gemini/`)** sobre
> `flujo_intents` (`SPEC-102`).
> Trazabilidad operativa completa (`P1.1..P1.6`, `P2.1..P2.5`, `S1_intake`,
> `S2_solidez`, `C1..C8` + seeds `N=3`, auditoria ficha por ficha y costos):
> `docs/experiments/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`.

Fecha de cierre: `2026-12-08 15:21`
Estado: **100% cerrado (`32` corridas de calibracion/estabilidad/ablacion YAML + auditoria de fichas; `$30.9216 USD` en `DEFAULT_PRICING` 2027 / `$30.0848 USD` dic-2026; `0` `429`, `0` truncamientos `presupuesto.task`, `0` `filtro_salida`, `0` carpetas huerfanas).**
Stack congelado: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0` (`SPEC-125`, `SPEC-130` `LLM_MAX_TOKENS_TASK=65536`).

---

## 1. Sintesis ejecutiva

Para proyectos restringidos a **Google AI Studio (`100% gemini/`, sin acceso a Anthropic `haiku-5-5 + sonnet-5-5`)**, el pipeline completo de 4 etapas LLM de `flujo_intents` queda resuelto **sin necesidad de ejecutar GEPA** en ninguna etapa, superando incluso la media de `haiku-5-5 high` (`93.33%`) en Etapa 4 cuando se usa `gemini-4-neon`:

1. **Etapas 1, 2 y 3 quedan resueltas con `gemini-3.5-flash-lite (low)` en zero-shot puro (sin GEPA) entre `95%` y `100%` por `~$0.45-$0.53 / 1k fichas`:**
   - **Etapa 1 (`intake`):** `Val 100.0%`, **`Test 96.67% (29/30)`**, `$0.531 / 1k`.
   - **Etapa 2 (`triage_solidez`, balanceado `10/10`):** `Val 95.0%`, **`Test 95.00% (19/20)`** (`10/10` rechazos detectados), `$0.462 / 1k`.
   - **Etapa 3 (`triage_factibilidad`, balanceado `8/8/8`, `A0.3`):** `Val 95.8%`, **`Test 100.00% (24/24)`**, `~$0.45 / 1k`.
2. **En Etapa 4, promover `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (`use_few_shot: false`, `predictor_type: "predict"`) domina estrictamente a `rule_v1` y `fixfs_v1` en TODOS los niveles Gemini (`N=3`, sin GEPA):**
   - **Mecanismo probado (Fase 3):** en una signature con reglas explicitas densas (`P1..P5` + `alto_impacto` en 2 pasos) y modelos Gemini con thinking adaptativo nativo, inyectar 8 demos few-shot provoca **interferencia sobre las reglas** (confirmado en sentido opuesto por `fixfs_v1`, que empeora a `3.5-flash-lite` `83.33%` y a `4-hydrogen med` `90.00%`) y `predictor_type: "cot"` agrega un campo `reasoning` redundante con `razonamiento` (`+12.7%` costo y `2.2x` latencia en `C3` vs `C4`). Quitar ambos (`zs_predict_v1`) recorta **`-67%` tokens de entrada (`4,311 -> 1,430`)**, desbloquea el override del Paso 1 (`TC-N-06`) incluso en `4-hydrogen` y `3.5-flash-lite`, y mejora calidad y costo simultaneamente en los 4 niveles:
   - **`gemini-4-neon (low)` + `zs_predict_v1` (`N=3`):** **`95.00% [95.00..95.00]` (`SD = 0.00`)**, **`Color 93.33% (28/30 en 3/3)`**, **`AI P5=Si = 100.00% (39/39)`**, **`0` `Negro<->Rojo`**, **`Prod $15.82 / 1k`** (`133s`) — estabiliza `4-neon low` (`SD 1.57 -> 0.00`), domina estrictamente a `4-neon medium` (`$25.75/1k` en `zs_predict_v1`, `$34.94/1k` en `rule_v1`, ahorro **`-54.7%`**), a `4-neon xhigh` (`-91%`) y a `4-carbon high` (`-93.7%`).
   - **`gemini-4-hydrogen (medium)` + `zs_predict_v1` (`N=3`):** **`94.44% [93.33..95.00]` (`SD 0.79`)**, `Color 92.22%`, **`AI P5=Si = 100.00% (39/39)`**, **`0` `Negro<->Rojo`**, **`Prod $11.89 / 1k`** (`97s`) — mejora disjunta **`+2.77 pp`** y **`-20.3%`** costo sobre `rule_v1` (`91.67%`, `$14.92/1k`).
   - **`gemini-4-hydrogen (low)` + `zs_predict_v1` (`N=3`):** **`93.89% [93.33..95.00]` (`SD 0.79`)**, `Color 91.11%`, **`AI P5=Si = 100.00% (39/39)`**, **`0` `Negro<->Rojo`**, **`Prod $7.52 / 1k`** (`60s`) — supera la media de `haiku-5-5 high` (`93.33%`) sin profesor ni GEPA por menos de la mitad del costo de `4-neon low` (`-52.5%`).
   - **`gemini-3.5-flash-lite (medium)` + `zs_predict_v1` (`N=3`, sin GEPA):** **`92.22% [91.67..93.33]` (`SD 0.78`)**, `Color 88.89%`, `AI P5=Si 92.31% (36/39)`, `1.0` `N->R`, **`Prod $3.15 / 1k`** (`56s`) — mejora disjunta **`+4.22 pp`** y **`-18.3%`** costo frente a `G1.1b` con GEPA (`88.00%`, `$3.86/1k`), superando incluso al viejo `4-hydrogen med` en `rule_v1` (`91.67%`, `$14.92/1k`) a `4.7x` menor costo.
3. **Cuatro descartes definitivos en Etapa 4 (`MUST NOT`):**
   - **`flujo_intents_fast_gate_rule_fixfs_v1.yaml`:** empeora tanto `3.5-flash-lite med` (`83.33%`, `$4.69/1k`) como `4-hydrogen med` (`90.00%`, `$16.96/1k`) frente a `rule_v1` y queda ampliamente dominado por `zs_predict_v1`.
   - **`gemini-3.8-flash` (`low` y `medium`):** cae a `85.0%–86.7%` con fallbacks masivos de parseo DSPy (`28/30` en `low`, `24/90` en `medium`) que duplican costo (`$18.02–$18.45/1k`).
   - **`gemini-4-hydrogen (xhigh)`:** empata las mismas 4 fichas de `medium` en `rule_v1` (`91.67%`) con `10.7x` tokens de salida (`$87.79/1k`).
   - **`gemini-4-neon (medium/xhigh)` y `gemini-4-carbon (high)`:** igualan el techo `95.00%` (`Color 93.33%`, `AI P5=Si 100%`) pero quedan estrictamente dominados por **`4-neon (low)` + `zs_predict_v1`** (`$15.82/1k` con `SD=0.00` vs `$25.75–$251.23/1k`, con `4-carbon` tokenizando el espanol `1.57x` mas denso).
4. **No se requiere GEPA en Etapa 4 sobre Gemini (`NO-GO`):** `zs_predict_v1` sin profesor ni GEPA ya entrega `92.22%–95.00%` con `0` `Negro->Rojo` desde `4-hydrogen low` (`$7.52/1k`), y `4-hydrogen` ya saturaba `Val` en `97.5%–98.3%` en `rule_v1`.

---

## 2. Comparativa consolidada — Etapa 4 (`zs_predict_v1` vs `rule_v1` vs `fixfs_v1`)

### 2.1 Nueva frontera Pareto 100% Gemini (`flujo_intents_fast_gate_rule_zs_predict_v1.yaml`, sin profesor ni GEPA)

| Perfil (`TASK`, `zs_predict_v1`) | N | Test `[min..max]` | SD | Color | `AI(P5=Si)` | `N->R` / `R->N` | Fallbacks | `in / out` | `Prod / 1k` | Duracion | Rol recomendado |
|---|---:|---|---:|---:|---:|---|---:|---|---:|---:|---|
| *Ref multi-proveedor: `haiku-5-5 high` (`E1.1c`)* | *5* | *93.33% `[91.7..95.0]`* | *1.49* | *91.33%* | *96.92%* | *`0` / `0.4`* | *0* | *7,035 / 1,008* | ***`$1.21`*** | *-* | *Optimo global si hay Anthropic* |
| **`gemini-4-neon (low)`** | **3** | **`95.00%` `[95.0..95.0]`** | **0.00** | **93.33%** | **100.00%** | **`0` / `0`** | **0** | 1,430 / 768 | **`$15.82`** | `133s` | **Techo 100% Gemini (`SD=0`, `0` fuga `Negro`, `-54.7%` vs `4-neon med rule_v1`)** |
| **`gemini-4-hydrogen (medium)`** | **3** | **`94.44%` `[93.3..95.0]`** | 0.79 | 92.22% | **100.00%** | **`0` / `0`** | **0** | 1,430 / 1,299 | **`$11.89`** | `97s` | **Intermedio Gen 4 (`0` fuga `Negro`, unico desvio `TC-V-07` `ve->am` 1/3)** |
| **`gemini-4-hydrogen (low)`** | **3** | **`93.89%` `[93.3..95.0]`** | 0.79 | 91.11% | **100.00%** | **`0` / `0`** | **0** | 1,430 / 717 | **`$7.52`** | `60s` | **Mejor ROI 100% Gemini (`0` fuga `Negro`, supera media `haiku-5-5 high`)** |
| **`gemini-3.5-flash-lite (medium)`** | **3** | **`92.22%` `[91.7..93.3]`** | 0.78 | 88.89% | 92.31% | `1.0` / `0` | **0** | 1,419 / 1,091 | **`$3.15`** | `56s` | **Tier volumen / bajo costo (`+4.22 pp` y `-18.3%` $ vs GEPA `G1.1b`)** |
| `gemini-4-neon (medium)` | 1 | `95.00%` | - | 93.33% | 100.00% | `0` / `0` | 0 | 1,430 / 1,431 | `$25.75` | `182s` | *Dominado por `4-neon low` (`+63%` $ con igual `SD=0`)* |

### 2.2 Referencia historica en `flujo_intents_fast_gate_rule_v1.yaml` (`k=8 + cot`) y `fixfs_v1` (superados por `2.1`)

| Perfil (`TASK`, sin profesor salvo refs GEPA) | Config | N | Test `[min..max]` | SD | Color | `AI(P5=Si)` | `N->R` / `R->N` | Fallbacks | `in / out` | `Prod / 1k` | Estado vs `zs_predict_v1` |
|---|---|---:|---|---:|---:|---:|---|---:|---|---:|---|
| `gemini-4-neon (medium)` | `rule_v1` | 3 | `95.00% [95.0..95.0]` | 0.00 | 93.33% | 100.00% | `0` / `0` | 0 | 4,311 / 1,467 | `$34.94` | *Dominado (`2.2x` $ vs `4-neon low zs_predict_v1`)* |
| `gemini-4-neon (low)` | `rule_v1` | 3 | `95.56% [93.3..96.7]` | 1.57 | 92.22% | 97.44% | `0.3` / `0` | 0 | 4,311 / 755 | `$24.25` | *Inestable (`SD 1.57`, `1` `N->R`) y `+53%` mas caro* |
| `gemini-4-hydrogen (medium)` | `rule_v1` | 3 | `91.67% [91.7..91.7]` | 0.00 | 90.00% | 92.31% | `1.0` / `0` | 0 | 4,259 / 1,138 | `$14.92` | *Superado en calidad (`-2.77 pp`) y costo (`+25%` $)* |
| `gemini-4-hydrogen (low)` | `rule_v1` | 1 | `91.67%` | - | 86.67% | 92.31% | `1` / `0` | 0 | 4,198 / 460 | `$9.75` | *Superado en calidad (`-2.22 pp`) y costo (`+30%` $)* |
| `gemini-3.5-flash-lite (med)` *(GEPA `G1.1b`)* | `rule_v1` | 5 | `88.00% [86.7..90.0]` | 1.63 | 83.33% | 83.08% | `2.2` / `0` | 0 | 4,229 / 1,036 | `$3.86` | *Superado por `zs_predict_v1` sin GEPA (`+4.22 pp`, `-18%` $)* |
| `gemini-4-hydrogen (med)` / `3.5-flash-lite (med)` | `fixfs_v1` | 1 / 1 | `90.00%` / `83.33%` | - | 86.7% / 76.7% | 92.3% / 76.9% | `1` / `3` | 0 / 0 | ~4,530 / 1,340 | `$16.96` / `$4.69` | *Descartado (peor que `rule_v1` en ambos modelos)* |
| `gemini-4-neon (xhigh)` / `4-carbon (high)` | `rule_v1` | 1 / 1 | `95.00%` / `95.00%` | - | 93.33% | 100.00% | `0` / `0` | 0 / 0 | 4,311 / 10,819 (`6,780/11,205`) | `$175.22` / `$251.23` | *Dominados (`11.1x` / `15.9x` $ vs `4-neon low zs_predict_v1`)* |
| `gemini-4-hydrogen (xhigh)` | `rule_v1` | 1 | `91.67%` | - | 90.00% | 92.31% | `1` / `0` | 0 | 4,311 / 10,843 | `$87.79` | *Descartado (`7.4x` $ vs `4-hyd med zs_predict_v1`)* |
| `gemini-3.8-flash (low)` / `(med)` | `rule_v1` | 1 / 1 | `86.67%` / `85.00%` | - | 80.0% | 84.6% / 76.9% | `2` / `3` | **28/30** / **24/90** | 4,074 / 458 | `$18.45` (`$9.23` dic26) | *Descartado (fallbacks + baja calidad)* |

---

## 3. Techo real del holdout `test=30` (hallazgo de auditoria)

La convergencia `SD=0.00` entre `4-neon low (zs_predict_v1, N=3)`, `4-neon medium (rule_v1, N=3)`, `4-neon xhigh` y `4-carbon high` aislo el limite exacto del dataset actual:
- **`TC-N-06` (`Cancelacion Automatica de Reservas`)** paso de ser el separador de gama en `rule_v1` (`4-hydrogen` `0/5`, `4-neon low` `2/3`) a quedar **resuelto al `100%`** al quitar la interferencia de few-shots en `zs_predict_v1` (`4-neon low` `3/3`, `4-hydrogen med` `3/3`, `4-hydrogen low` `3/3`, e incluso `3.5-flash-lite med` `3/3`).
- **`TC-V-07`** (`verde -> amarillo`, sobre-prediccion conservadora de `P5=si` con `ai=no`) es el unico desvio menor que separa a `4-hydrogen low` (`2/3` seeds) y `4-hydrogen med` (`1/3` seeds) del `SD=0.00` perfecto de `4-neon low` (`0/3`), sin ninguna fuga de `Negro`.
- **`TC-R-01` (`Motor de Scoring Crediticio`)** acierta `Color=Rojo` en todos los modelos Gen 4, perdiendo `0.5` solo por la deuda documentada **`D-015c`** (`gold alto_impacto=No` aproximado para casos `P5=No`). Descontando `D-015c`, **`4-neon low (zs_predict_v1)` rinde `96.67%` (`29/30`) con `SD=0.00` por `$15.82/1k`**.
- **`TC-A-04`** (conflicto entre *"resolucion automatizada >= 55%"* y la regla estricta de `P5`) y **`TC-EXT-03`** (ambiguedad `confidenciales` / `5 directores` en `P1`/`P2`) fallan de forma identica en **todos los modelos Gemini medidos (`25/25` corridas Gen 4)**, senalando que el techo practico sin curar el gold/regla es **`28/30` en color (`93.33%`)**.

---

## 4. Blueprint operativo — Flujo completo de 4 etapas (100% Gemini)

| Etapa `flujo_intents` | Config YAML | Modelo y `effort` recomendados (`100% gemini/`) | GEPA | Calidad medida (`Test`) | Costo `Prod / 1k` |
|---|---|---|---|---:|---:|
| **Etapa 1: Intake** | `flujo_intents_intake.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `96.67%` (29/30) | `$0.53` |
| **Etapa 2: Solidez** | `flujo_intents_triage_solidez.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `95.00%` (19/20) | `$0.46` |
| **Etapa 3: Factibilidad** | `flujo_intents_triage_factibilidad.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `100.00%` (24/24) | `~$0.45` |
| **Etapa 4: Fast Gate (critico / `SD=0` absoluto)** | **`flujo_intents_fast_gate_rule_zs_predict_v1.yaml`** | **`gemini/gemini-4-neon` (`low`)** | No | **`95.00%` `SD 0.00`** (`Color 93.3%`, `AI 100%`, `0 N->R`) | **`$15.82`** |
| **Etapa 4: Fast Gate (mejor ROI / cero fuga `Negro`)** | **`flujo_intents_fast_gate_rule_zs_predict_v1.yaml`** | **`gemini/gemini-4-hydrogen` (`low`)** *(o `medium` para `94.44%`)* | No | **`93.89%`** (`AI 100%`, `0 N->R`) / `94.44%` (`med`) | **`$7.52`** / `$11.89` |
| **Etapa 4: Fast Gate (volumen / bajo costo)** | **`flujo_intents_fast_gate_rule_zs_predict_v1.yaml`** | **`gemini/gemini-3.5-flash-lite` (`medium`)** | No | **`92.22%`** (`Color 88.9%`, `1 N->R`) | **`$3.15`** |

> **Regla de despliegue:** en un flujo completo 100% Gemini, las 3 primeras etapas juntas cuestan solo **`~$1.44 / 1k fichas`** (`3.5-flash-lite low`, sin GEPA) y filtran los intents que no avanzan antes de llegar a Etapa 4. En **Etapa 4 (`Fast Gate`)**, usar `flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (zero-shot + `predict`, sin GEPA) permite elegir libremente entre `$3.15/1k` (`92.2%`, `3.5-flash-lite med`), **`$7.52/1k` (`93.9%`, `0` fuga `Negro`, `4-hydrogen low`)** y **`$15.82/1k` (`95.0%` `SD=0.00`, `4-neon low`)** segun criticidad y presupuesto.
