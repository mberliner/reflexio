# Analisis Consolidado — Profesores Gemini 4 (`4-neon` y `4-carbon`) en `Triage de Factibilidad` y `RAG Optimization`

> **AVISO (2026-12-16) — resultados de RAG invalidos (`D-045`, `historial/sdd.md`):** el estudiante
> no recibia el contexto y el juez no recibia la respuesta ideal. MUST NOT usarse para decidir:
> todo el Bloque B (`B0`, `B1`) y la regla de interaccion estudiante x profesor en lo que se apoya en RAG; el Bloque A (triage de factibilidad) no esta afectado.
> Los numeros se conservan como registro historico.

> SSOT de resultados, hallazgos y matriz de decision del programa `A0..A1`
> (`dspy_gepa_poc`, `flujo_intents_triage_factibilidad.yaml`) y `B0..B1`
> (`gepa_standalone`, `rag_optimization.yaml`).
> Trazabilidad operativa completa (`Run IDs`, ventanas horarias, gates y
> registro de cierre `45/45`): `docs/experiments/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`.

Fecha de cierre: `2026-12-08 08:23`
Estado: **100% cerrado (`45/45` corridas + `A0`; Bloque A `15/15`, Bloque B `30/30` — `6/6` brazos a `N=5`).**
Stack congelado: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0` (`SPEC-130` `LLM_MAX_TOKENS_REFLECTION=65536`).
Gasto real acumulado: **`$23.9256 USD`** (`$2.5246` Bloque A + `$21.4009` Bloque B; mas `~$0.03` de `A0` = `~$23.96 USD`, dentro del tope `$25.00 USD`).
Incidentes tecnicos en las 45 corridas GEPA/DSPy: **`0` `429`, `0` truncamientos `presupuesto.reflection`, `0` `filtro_salida`, `0` carpetas huerfanas.**

---

## 1. Sintesis ejecutiva (la regla de interaccion estudiante x profesor)

El resultado mas valioso de la jornada es una **interaccion limpia y asimetrica
entre la capacidad de razonamiento del estudiante y la potencia del profesor**:

1. **Cuando el estudiante NO razona (`azure/gpt-4.1-mini`), los profesores Gemini 4
   aportan valor real y medible en ambos casos:**
   - **En `triage_factibilidad` (`test=24` balanceado `8/8/8`):** progresion estrictamente
     monotona `4-carbon med > 4-neon med > sonnet-5-5 med` en `Opt`, `Rob`, piso minimo,
     `SD` y tasa de optimizacion. `gemini-4-carbon (medium, 65536)` eleva `gpt-4.1-mini`
     desde `75.00%` baseline hasta **`94.16% [87.50..95.83]`** (`+4.16 pp` vs `sonnet-5-5`,
     **`SD -66%` (`3.33` vs `9.72`)**, piso **`+16.67 pp`**, `5/5` corridas optimizadas,
     `gap +0.83`), por apenas **`$0.206/run`**.
   - **En `rag_optimization` (`J=sonnet-5-5 med` fijo):** tanto `4-neon med` (**`70.00%`**,
     `SD 6.12`, piso `62.50%`) como `4-carbon med` (**`69.00%`**, `SD 9.70`, piso `62.50%`)
     superan a `sonnet-5-5 med` (`62.86%`, `SD 10.43`, piso `50.00%`) y a `sonnet-5-5 high`
     (`E3a.4`: `67.50%`, `SD 12.75`, piso `50.00%`). **`4-neon med`** gana por
     eficiencia total: mejor `Rob` (`+7.14 pp` vs Ref), **`SD -41%`**, piso `+12.50 pp`,
     y **`Prod $0.299/1k`** (`-28%` vs Ref `$0.413/1k`, `-34%` vs `4-carbon` `$0.453/1k`).
2. **Cuando el estudiante YA razona (`3.5-flash-lite low` o `claude-haiku-5-5 low`),
   un profesor mas pesado NO mejora y tiende a degradar en `RAG`:**
   - En **`3.5-flash-lite low` (`RAG`)**: orden estrictamente invertido respecto a
     `triage_factibilidad` — `4-hydrogen med` (`G4.1`: **`77.50%`**, `SD 5.00`, `$0.389/run`)
     > `4-neon med` (`72.50%`, `SD 9.35`, `$0.599/run`) > `4-carbon med` (`65.00%`,
     `SD 16.58`, `$0.935/run`). Los prompts extensos y sobre-reglamentarios de `4-carbon`
     (`3.3k-6.7k` chars) perjudican a `3.5-flash-lite` en generacion abierta bajo juez
     estricto y elevan `Prod/1k` en `+35%` (`$0.494` vs `$0.365`).
   - En **`claude-haiku-5-5 low` (`RAG`)**: `E4.3` (`sonnet-5-5 med`: **`82.50%`**,
     `SD 6.89`, `gap +1.25`, `$0.422/run`) sigue siendo imbatible. Tanto `4-neon med`
     (`72.50%`, `SD 9.35`, `gap +7.50`, `N=5`) como `4-carbon med` (`70.00%`, `SD 6.12`,
     `gap +6.50`, `2Y/3N`, `N=5`) sufren sobreajuste sobre `val=4` o no logran superar
     el baseline alto de `haiku` (`68.8-81.3%`), aunque ambos operan con **`0`
     `filtro_salida`** en RAG (y `4-neon` produjo el menor `Prod/1k` medido: `$0.171/1k`).
3. **Dos hallazgos operativos clave de `A0` (`triage_factibilidad`):**
   - `gemini/gemini-3.5-flash-lite (low)` alcanza **`Val 95.83% (23/24)` y `Test 100.00% (24/24)`
     en zero-shot sin GEPA** (`~$0.01` de `baseline_only`), lo que en produccion lo vuelve
     directamente desplegable sin necesidad de optimizar prompts.
   - `anthropic/claude-haiku-5-5 (low)` **aborta en baseline por `filtro_salida` (`7/20 = 35%`)**,
     confirmando que la sensibilidad del clasificador de salida de Anthropic en textos
     normativos de riesgo (`baja laboral, corte de servicio esencial...`) afecta a toda la
     familia `flujo_intents` (mismo patron que `E6.1` en `fast_gate_v1`).

---

## 2. Resultados consolidados — Bloque A (`flujo_intents_triage_factibilidad.yaml`)

Dataset: `36/24/24` balanceado (`8/8/8` por clase), `max_metric_calls: 60`, `zero-shot`,
`SD` poblacional (`pstdev`).

### 2.1 Calibracion `A0` (`baseline_only`, 3 estudiantes)

| Estudiante (`T`) | Base Val (24) | Base Test (24) | Fallas (`filtro_salida`) | Lectura |
|---|---:|---:|---|---|
| `gemini/gemini-3.5-flash-lite (low)` | **95.83%** (23/24) | **100.00%** (24/24) | `0` | **Ganador directo sin GEPA** (techo absoluto) |
| `azure/gpt-4.1-mini` | 79.17% (19/24) | 75.00% (18/24) | `0` | Margen real (`+21..25 pp`) -> evaluado en `A1` |
| `anthropic/claude-haiku-5-5 (low)` | abortado (8/20) | - | **`7/20` (35%)** | **NO-GO** por `filtro_salida` en baseline |

### 2.2 Comparacion de profesores `A1` sobre `T=azure/gpt-4.1-mini` (`15/15` runs, `$2.5246 USD`)

| Brazo | Profesor (`R`) | N | Base | Opt (val) | Rob (test) `[min..max]` | SD | Gap | chg | plen medio | $/run | Prod / 1k | Delta vs `A1.1` |
|---|---|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---|
| **A1.1** | `claude-sonnet-5-5 (med)` | 5 | 77.50 | 87.50 | 90.00 `[70.83..95.83]` | 9.72 | -2.50 | `4Y/1N` | 3,450 | `$0.141` | `$0.702` | *(control)* |
| **A1.2** | `gemini-4-neon (med, 65536)` | 5 | 76.67 | **90.00** | **92.50** `[83.33..95.83]` | **4.86** | -2.50 | `4Y/1N` | 3,189 | `$0.159` | **`$0.699`** | `+2.50 pp`, `SD -50%`, piso `+12.5 pp` |
| **A1.3** | `gemini-4-carbon (med, 65536)` | 5 | 82.50 | **95.00** | **94.16** `[87.50..95.83]` | **3.33** | **+0.83** | **`5Y/0N`** | 6,589 | `$0.206` | `$0.887` | **`+4.16 pp`, `SD -66%`, piso `+16.7 pp`, `5/5`** |

- **Mecanismo observado:** con `budget=60`, `gemini-4-neon` y `gemini-4-carbon` realizan
  **`1.0` sola reflexion** (`~4,100` out tokens incluyendo thinking), logrando en esa unica
  mutacion llevar a `gpt-4.1-mini` de `75%` a **`95.83% (23/24)`** en `7/10` corridas
  combinadas (`4/5` en `4-carbon`, `3/5` en `4-neon`).
- **Trade-off `4-carbon` vs `4-neon` sobre `gpt-4.1-mini`:** `4-carbon` maximiza
  fiabilidad de optimizacion (`5/5` optimizadas, `Rob 94.16%`, `SD 3.33`) pero produce
  prompts el doble de largos (`~6.6k` vs `~3.2k` chars), encareciendo produccion un
  `+27%` (`$0.887/1k` vs `$0.699/1k`). Como `3.5-flash-lite (low)` ya obtiene `100%` en
  zero-shot sin prompt largo, solo conviene usar `gpt-4.1-mini + 4-carbon/4-neon` si se
  exige permanecer en Azure.

---

## 3. Resultados consolidados — Bloque B (`rag_optimization.yaml`, `J=sonnet-5-5 med`)

Dataset: `rag_qa.csv` (`9/4/2`), `max_metric_calls: 60`, prompt semilla `188` chars,
`J=anthropic/claude-sonnet-5-5 (medium)` fijo en todos los brazos, `SD` poblacional
(`pstdev`). Total ejecutado: **`30/30` runs (`$21.4009 USD`)**.

| Estudiante (`T`) | Brazo / Ref | Profesor (`R`) | N | Base | Opt | Rob `[min..max]` | SD | Gap | chg | $/run | Prod / 1k | Veredicto vs ancla mismo `T` |
|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---:|---|
| **`gpt-4.1-mini`** | Ref `n=14` | `sonnet-5-5 med` | 14 | 35.71 | 59.82 | 62.86 `[50.00..92.50]` | 10.43 | -3.04 | - | `$0.449` | `$0.413` | *(ancla)* |
| `gpt-4.1-mini` | `E3a.4` | `sonnet-5-5 high` | 5 | 35.75 | 68.50 | 67.50 `[50.00..87.50]` | 12.75 | +1.00 | `5Y/0N` | `$0.502` | - | `+4.64 pp`, `SD +22%` |
| `gpt-4.1-mini` | **`B1.1a`** | **`4-neon med (65536)`** | **5** | 33.25 | 57.50 | **70.00** `[62.50..75.00]` | **6.12** | -12.50 | `5Y/0N` | `$0.567` | **`$0.299`** | **MEJOR en `4.1-mini`: `+7.14 pp`, `SD -41%`, `Prod -28%`** |
| `gpt-4.1-mini` | **`B1.1b`** | `4-carbon med (65536)` | **5** | 36.25 | **67.00** | **69.00** `[62.50..87.50]` | 9.70 | **-2.00** | `5Y/0N` | `$0.956` | `$0.453` | `+6.14 pp`, piso `+12.5 pp`, costo `2.1x` Ref |
| **`3.5-flash-lite low`** | **`G4.1`** | **`4-hydrogen med`** | **5** | 47.50 | **74.25** | **77.50** `[75.00..87.50]` | **5.00** | -3.25 | `5Y/0N` | **`$0.389`** | **`$0.365`** | **MEJOR en `3.5-flash-lite`** *(ancla Gemini)* |
| `3.5-flash-lite low` | `B1.2a` | `4-neon med (65536)` | **5** | 45.50 | 69.25 | 72.50 `[62.50..87.50]` | 9.35 | -3.25 | `5Y/0N` | `$0.599` | `$0.381` | Peor que `G4.1` (`-5.00 pp`, `SD 1.87x`, `+54%` $) |
| `3.5-flash-lite low` | `B1.2b` | `4-carbon med (65536)` | **5** | 42.50 | 60.00 | 65.00 `[37.50..87.50]` | 16.58 | -5.00 | `4Y/1N` | `$0.935` | `$0.494` | Peor que `G4.1` (`-12.50 pp`, `SD 3.32x`, `2.4x` $) |
| **`haiku-5-5 low`** | **`E4.3`** | **`sonnet-5-5 med`** | **5** | 74.75 | **83.75** | **82.50** `[75.00..92.50]` | **6.89** | **+1.25** | `5Y/0N` | **`$0.422`** | `$0.255` | **GANADOR GLOBAL RAG** *(ancla Anthropic)* |
| `haiku-5-5 low` | `B1.3a` | `4-neon med (65536)` | **5** | 77.50 | 80.00 | 72.50 `[62.50..87.50]` | 9.35 | +7.50 | `5Y/0N` | `$0.549` | **`$0.171`** | Peor que `E4.3` (`-10.00 pp`, `gap +7.50`, `0` filt.) |
| `haiku-5-5 low` | `B1.3b` | `4-carbon med (65536)` | **5** | 72.00 | 76.50 | 70.00 `[62.50..75.00]` | 6.12 | +6.50 | `2Y/3N` | `$0.675` | `$0.215` | Peor que `E4.3` (`-12.50 pp`, `3/5` sin cambio, `gap +6.50`) |

---

## 4. Validacion de `SPEC-130` (`LLM_MAX_TOKENS_REFLECTION=65536`) y seguridad

- **`0` truncamientos `presupuesto.reflection` en `40/40` corridas con profesores Gemini 4**
  (`10` en `triage_factibilidad` + `30` en `rag_optimization`, con hasta `9` llamadas de
  reflexion por corrida en RAG).
- **Costo real de `4-neon`/`4-carbon` mucho menor en prompts cortos que en `Fast Gate`:**
  en `RAG` (prompt semilla `188` chars), `4-neon med` promedia `2,100-2,400` out/call
  (`$0.55-$0.60/run` incluyendo juez Sonnet `$0.25`) y `4-carbon med` `2,100-4,100` out/call
  (`$0.68-$0.96/run`), sin ningun timeout a `LLM_TIMEOUT=900`.
- **Seguridad (`filtro_salida`):** en `RAG` (politicas de RR. HH. neutras), `haiku-5-5 low`
  registro **`0` rechazos en `10/10` corridas** con `4-neon` y `4-carbon`. En contraste, en
  `triage_factibilidad` (fichas de riesgo regulatorio), `haiku-5-5 low` aborto en baseline
  (`7/20 = 35%`), confirmando que el gatillo de `filtro_salida` de Anthropic es el dominio
  sensible de las fichas/instrucciones de `flujo_intents`, no el hecho de usar un profesor
  Gemini.

---

## 5. Matriz de decision operativa

| Escenario | Recomendacion | Motivo |
|---|---|---|
| **`Triage de factibilidad` (libre de proveedor)** | **`gemini/gemini-3.5-flash-lite (low)` sin GEPA** | `Test 100.00% (24/24)` y `Val 95.83%` en zero-shot puro (`0` costo de optimizacion, `0` `filtro_salida`). |
| **`Triage de factibilidad` (restringido a Azure `gpt-4.1-mini`)** | **Optimizar con `gemini-4-carbon (med, 65536)`** (o **`4-neon med`** si importa `Prod/1k`) | `4-carbon` logra `Rob 94.16%`, `SD 3.33`, `5/5` optimizadas por `$0.206/run`; `4-neon` logra `92.50%`, `SD 4.86` con `Prod $0.699/1k` (`-21%` vs `4-carbon`). |
| **`RAG Optimization` (mejor combinacion global)** | **`haiku-5-5 (low)` + `sonnet-5-5 (med)` (`E4.3`, `J=haiku/sonnet`)** | `Rob 82.50%`, `SD 6.89`, `gap +1.25`, `$0.422/run`, `Prod $0.255/1k`. Ningun profesor Gemini 4 lo supera sobre `haiku-5-5`. |
| **`RAG Optimization` (estudiante Gemini)** | **`3.5-flash-lite (low)` + `4-hydrogen (med)` (`G4.1`, `J=Anthropic`)** | `Rob 77.50%`, `SD 5.00`, `$0.389/run`, `Prod $0.365/1k`. Subir profesor a `4-neon` o `4-carbon` empeora media, `SD` y costo. |
| **`RAG Optimization` (restringido a Azure `gpt-4.1-mini`)** | **`gpt-4.1-mini` + `gemini-4-neon (med, 65536)` (`B1.1a`)** | `Rob 70.00%`, `SD 6.12` (`-41%` vs `sonnet med`, `-52%` vs `sonnet high`), piso `+12.5 pp`, **`Prod $0.299/1k` (`-28%` vs Ref)**. |

---

## 6. Estado de cierre (`45/45`) y extensiones opcionales

El programa quedo **100% cerrado el `2026-12-08`** al completar los `+2` seeds de `B1.3b`
(`31c3acdc`, `a34467ba`, `+$1.3943 USD`, total `$23.9256 USD <= $25.00 USD`). El cierre de
`B1.3b` en `N=5` (`Rob 70.00%`, `SD 6.12`, `2Y/3N`) mantiene intactas todas las
conclusiones y la matriz de decision de la seccion 5. Las extensiones opcionales fuera de
este presupuesto (`A1.4` con `gpt-5.4` en `triage_factibilidad`, `4-carbon effort=low` en
`RAG` y ampliacion de `rag_qa.csv`) quedan registradas en la seccion 5.2 de
`docs/experiments/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`.
