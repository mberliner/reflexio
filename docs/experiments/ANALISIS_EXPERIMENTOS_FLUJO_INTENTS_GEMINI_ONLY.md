# Analisis Consolidado — Blueprint 100% Gemini para `flujo_intents` (4 etapas sin Anthropic)

> SSOT de resultados, matriz de decision operativa por etapa y comparativa
> calidad/estabilidad/costo del programa **100% Gemini (`gemini/`)** sobre
> `flujo_intents` (`SPEC-102`).
> Trazabilidad operativa completa (`P1.1..P1.6`, `P2.1..P2.5`, `S1_intake`,
> `S2_solidez`, auditoria ficha por ficha y costos):
> `docs/plans/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`.

Fecha de cierre: `2026-12-08 14:10`
Estado: **100% cerrado (`16` corridas de calibracion/estabilidad + auditoria de fichas; `$25.5164 USD` en `DEFAULT_PRICING` 2027 / `$24.6796 USD` dic-2026; `0` `429`, `0` truncamientos `presupuesto.task`, `0` `filtro_salida`, `0` carpetas huerfanas).**
Stack congelado: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0` (`SPEC-125`, `SPEC-130` `LLM_MAX_TOKENS_TASK=65536`).

---

## 1. Sintesis ejecutiva

Para proyectos restringidos a **Google AI Studio (`100% gemini/`, sin acceso a Anthropic `haiku-5-5 + sonnet-5-5`)**, el pipeline completo de 4 etapas LLM de `flujo_intents` queda resuelto **sin necesidad de ejecutar GEPA** en ninguna etapa, superando incluso la media de `haiku-5-5 high` (`93.33%`) en Etapa 4 cuando se usa `gemini-4-neon`:

1. **Etapas 1, 2 y 3 quedan resueltas con `gemini-3.5-flash-lite (low)` en zero-shot puro (sin GEPA) entre `95%` y `100%` por `~$0.45-$0.53 / 1k fichas`:**
   - **Etapa 1 (`intake`):** `Val 100.0%`, **`Test 96.67% (29/30)`**, `$0.531 / 1k`.
   - **Etapa 2 (`triage_solidez`, balanceado `10/10`):** `Val 95.0%`, **`Test 95.00% (19/20)`** (`10/10` rechazos detectados), `$0.462 / 1k`.
   - **Etapa 3 (`triage_factibilidad`, balanceado `8/8/8`, `A0.3`):** `Val 95.8%`, **`Test 100.00% (24/24)`**, `~$0.45 / 1k`.
2. **En Etapa 4 (`flujo_intents_fast_gate_rule_v1.yaml`), `gemini-4-neon` en `low` y `medium` alcanza el techo practico del dataset SIN profesor (`95.0%–95.6%`) y domina estrictamente a `xhigh` y a `4-carbon high`:**
   - **`gemini-4-neon (low)` (`N=3`):** **`95.56%` `[93.33..96.67]`** (`SD 1.57`, `Color 92.22%`, `AI P5=Si 97.44% [38/39]`, **`Prod $24.25 / 1k`**) — **`7.2x` mas barato** que `4-neon xhigh` (`$175.22/1k`) y **`10.4x` mas barato** que `4-carbon high` (`$251.23/1k`), con rango completo estrictamente disjunto arriba de `4-hydrogen medium` (`+3.89 pp`).
   - **`gemini-4-neon (medium)` (`N=3`):** **`95.00%` `[95.00..95.00]` (`SD = 0.00`)**, **`Color 93.33% (28/30 en 3/3)`**, **`AI P5=Si = 100.00% (39/39 en 3/3)`**, **`0` confusiones `Negro<->Rojo`**, **`Prod $34.94 / 1k`** (`5.0x` mas barato y `4.8x` mas rapido que `4-neon xhigh`, con identico resultado ficha por ficha).
   - **`gemini-4-hydrogen (medium)` (`N=3`):** **`91.67%` `[91.67..91.67]` (`SD = 0.00`)**, `Color 90.00%`, `AI P5=Si 92.31%`, **`Prod $14.92 / 1k`** (`+3.67 pp` sobre `3.5-flash-lite med` `88.00%`, `+3.34 pp` sobre `sonnet-5-5 med` `88.33%` a menor costo, y `0` fallbacks DSPy).
3. **Tres descartes definitivos en Etapa 4 (`MUST NOT`):**
   - **`gemini-3.8-flash` (`low` y `medium`):** cae a `85.0%–86.7%` con fallbacks masivos de parseo DSPy (`28/30` en `low`, `24/90` en `medium`) que duplican costo (`$18.02–$18.45/1k`).
   - **`gemini-4-hydrogen (xhigh)`:** empata exactamente las mismas 4 fichas de `medium` (`91.67%`) con `10.7x` tokens de salida (`$87.79/1k`).
   - **`gemini-4-neon (xhigh)` y `gemini-4-carbon (high)`:** ambos igualan `95.00%` (`Color 93.33%`, `AI P5=Si 100%`) pero quedan estrictamente dominados por `4-neon medium` (`$34.94/1k` vs `$175.22/1k` y `$251.23/1k`, con `4-carbon` tokenizando el espanol `1.57x` mas denso).
4. **No se requiere GEPA en Etapa 4 sobre Gen 4 (`NO-GO`):** `4-hydrogen` ya satura `Val` en `97.5%–98.3%` en baseline puro (`AI P5=Si 28/28 = 100%`); sin gradiente en `Val`, correr GEPA con profesores `4-neon`/`4-carbon` gastaria `$15–$30 USD` sin mejora real.

---

## 2. Comparativa consolidada — Etapa 4 (`flujo_intents_fast_gate_rule_v1.yaml`)

| Perfil (`TASK`, sin profesor salvo refs GEPA) | N | Test `[min..max]` | SD | Color | `AI(P5=Si)` | `N->R` / `R->N` | Fallbacks | `in / out` | `Prod / 1k` | Rol recomendado |
|---|---:|---|---:|---:|---:|---|---:|---|---:|---|
| *Multi-proveedor: `haiku-5-5 high` (`E1.1c`)* | *5* | *93.33% `[91.7..95.0]`* | *1.49* | *91.33%* | *96.92%* | *`0` / `0.4`* | *0* | *7,035 / 1,008* | ***`$1.21`*** | *Optimo global si hay Anthropic* |
| **`gemini-4-neon (medium)`** | **3** | **`95.00%` `[95.0..95.0]`** | **0.00** | **93.33%** | **100.00%** | **`0` / `0`** | **0** | 4,311 / 1,467 | `$34.94` | **Techo 100% Gemini (`SD=0`, `0` fuga `Negro`)** |
| **`gemini-4-neon (low)`** | **3** | **`95.56%` `[93.3..96.7]`** | 1.57 | 92.22% | 97.44% | `0.3` / `0` | **0** | 4,311 / 755 | **`$24.25`** | **Mejor ROI 100% Gemini gama alta** |
| **`gemini-4-hydrogen (medium)`** | **3** | **`91.67%` `[91.7..91.7]`** | **0.00** | **90.00%** | 92.31% | `1.0` / `0` | **0** | 4,259 / 1,138 | **`$14.92`** | **Equilibrio 100% Gemini (`-39%` vs `4-neon low`)** |
| `gemini-4-hydrogen (low)` | 1 | `91.67%` | - | 86.67% | 92.31% | `1` / `0` | 0 | 4,198 / 460 | `$9.75` | Alternativa economica Gen 4 |
| `gemini-3.5-flash-lite (med)` *(GEPA `G1.1b`)* | 5 | `88.00%` `[86.7..90.0]` | 1.63 | 83.33% | 83.08% | `2.2` / `0` | 0 | 4,229 / 1,036 | **`$3.86`** | Tier ultra-barato (`low`: `87.0%`, `$2.29/1k`) |
| `gemini-4-neon (xhigh)` | 1 | `95.00%` | - | 93.33% | 100.00% | `0` / `0` | 0 | 4,311 / 10,819 | `$175.22` | *Dominado por `4-neon med` (`5.0x` $)* |
| `gemini-4-carbon (high)` | 1 | `95.00%` | - | 93.33% | 100.00% | `0` / `0` | 0 | 6,780 / 11,205 | `$251.23` | *Dominado por `4-neon med` (`7.2x` $)* |
| `gemini-4-hydrogen (xhigh)` | 1 | `91.67%` | - | 90.00% | 92.31% | `1` / `0` | 0 | 4,311 / 10,843 | `$87.79` | *Dominado por `4-hyd med` (`5.9x` $)* |
| `gemini-3.8-flash (low)` / `(med)` | 1 / 1 | `86.67%` / `85.00%` | - | 80.0% | 84.6% / 76.9% | `2` / `3` | **28/30** / **24/90** | 4,074 / 458 | `$18.45` (`$9.23` dic26) | *Descartado (fallbacks + baja calidad)* |

---

## 3. Techo real del holdout `test=30` (hallazgo de auditoria)

La convergencia `SD=0.00` entre `4-neon medium` (`N=3`), `4-neon xhigh` y `4-carbon high` aislo el limite exacto del dataset actual:
- **`TC-N-06` (`Cancelacion Automatica de Reservas`)** es el unico caso donde la capacidad del modelo separa niveles: `4-neon medium` (`3/3`) y `4-neon low` (`2/3`) detectan el override de denegacion de acceso del Paso 1 (`Negro`), mientras `4-hydrogen` (`0/5` en `low/med/xhigh`) cae en la clausula de reversibilidad (`Rojo`).
- **`TC-R-01` (`Motor de Scoring Crediticio`)** acierta `Color=Rojo` en `4-neon med` y `4-hyd med`, perdiendo `0.5` solo por la deuda documentada **`D-015c`** (`gold alto_impacto=No` aproximado para casos `P5=No`). Descontando `D-015c`, **`4-neon medium` rinde `96.67%` (`29/30`) con `SD=0.00`**.
- **`TC-A-04`** (conflicto entre *"resolucion automatizada >= 55%"* y la regla estricta de `P5`) y **`TC-EXT-03`** (ambiguedad `confidenciales` / `5 directores` en `P1`/`P2`) fallan de forma identica en **todos los modelos Gemini medidos (`12/12` corridas Gen 4)**, senalando que el techo practico sin curar el gold/regla es **`28/30` en color (`93.33%`)**.

---

## 4. Blueprint operativo — Flujo completo de 4 etapas (100% Gemini)

| Etapa `flujo_intents` | Config YAML | Modelo y `effort` recomendados (`100% gemini/`) | GEPA | Calidad medida (`Test`) | Costo `Prod / 1k` |
|---|---|---|---|---:|---:|
| **Etapa 1: Intake** | `flujo_intents_intake.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `96.67%` (29/30) | `$0.53` |
| **Etapa 2: Solidez** | `flujo_intents_triage_solidez.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `95.00%` (19/20) | `$0.46` |
| **Etapa 3: Factibilidad** | `flujo_intents_triage_factibilidad.yaml` | `gemini/gemini-3.5-flash-lite` (`low`) | No | `100.00%` (24/24) | `~$0.45` |
| **Etapa 4: Fast Gate (critico / cero fuga `Negro`)** | `flujo_intents_fast_gate_rule_v1.yaml` | **`gemini/gemini-4-neon` (`medium`)** *(o `low` para `-31%` costo)* | No | **`95.00%` `SD 0.00`** (`Color 93.3%`, `AI 100%`) / `95.56%` (`low`) | `$34.94` / `$24.25` |
| **Etapa 4: Fast Gate (equilibrado)** | `flujo_intents_fast_gate_rule_v1.yaml` | **`gemini/gemini-4-hydrogen` (`medium`)** | No | **`91.67%` `SD 0.00`** (`Color 90.0%`) | `$14.92` |
| **Etapa 4: Fast Gate (volumen / bajo costo)** | `flujo_intents_fast_gate_rule_v1.yaml` | `gemini/gemini-3.5-flash-lite` (`low` o `medium`) | Si (`G1.1`) | `87.0%–88.0%` | `$2.29–$3.86` |

> **Regla de despliegue:** en un flujo completo 100% Gemini, las 3 primeras etapas juntas cuestan solo **`~$1.44 / 1k fichas`** (`3.5-flash-lite low`, sin GEPA) y filtran los intents que no avanzan antes de llegar a Etapa 4, por lo que concentrar el modelo Gen 4 (`4-hydrogen medium`, `4-neon low` o `4-neon medium`) exclusivamente en las fichas que alcanzan **Etapa 4 (`Fast Gate`)** maximiza calidad manteniendo acotado el costo total por intent.
