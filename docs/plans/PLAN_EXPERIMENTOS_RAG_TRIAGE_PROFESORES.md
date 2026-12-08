# Plan de Experimentos — Profesores Gemini 4 (`4-neon` y `4-carbon`) en `RAG Optimization` y `Triage de Factibilidad`

> Este documento es el plan y registro operativo (trazabilidad de corridas,
> gates y costos) del programa `A0..A1` (`flujo_intents_triage_factibilidad`,
> `dspy_gepa_poc`) y `B0..B1` (`rag_optimization`, `gepa_standalone`).

Estado: **Pausa coherente de jornada (`43/45` corridas ejecutadas, `$22.53 USD` / `$25.00 USD`; Bloque A 100% completado `15/15`, Bloque B `28/30` — `5/6` brazos a `N=5` y `B1.3b` en `N=3`)**
Fecha de apertura: `2026-12-07`
Fecha de corte parcial: `2026-12-07 23:07` (`0` carpetas huerfanas, `0` `429`, `0` truncamientos `presupuesto.reflection`)
Presupuesto tope autorizado: **`$20.00 - $25.00 USD`** (tope duro `$25.00 USD`; gasto real acumulado: `$22.5312 USD` GEPA/DSPy + `~$0.03 USD` `A0` = **`~$22.56 USD`**, remanente **`~$2.44 USD`**)

Referencias SSOT:
- Analisis consolidado y matriz de decision de este programa: `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`
- Protocolo de senal vs ruido (`N` seeds): `docs/PROTOCOLO_N_SEEDS.md`
- Desacoplo de `max_tokens` por rol (`LLM_MAX_TOKENS_REFLECTION=65536`): `specs/SPEC-130-max-tokens-por-rol.md`
- Configuracion LLM multi-proveedor: `docs/LLM_CONFIG.md`
- Programa anterior en `Fast Gate rule_v1` (`F0..F3`): `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`
- Referencias RAG existentes (`Ref n=14`, `E3a.4`, `E4.3`, `G4.1..G4.5`): `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md` y `docs/plans/PLAN_EXPERIMENTOS_GEMINI.md`

---

## 1. Motivacion e hipotesis

Tras el programa `F0..F3` en `flujo_intents_fast_gate_rule_v1`, se observo que un
prompt inicial ya maduro (`5,896` chars) y un `test=4` dejan poco espacio para que
un profesor de gama alta (`gemini-4-carbon`, `gemini-4-neon`) marque diferencia
sobre profesores estandar. Este programa evalua los dos casos del repositorio con
mayor potencial estructural de sensibilidad al profesor:

1. **Bloque A — `dspy_gepa_poc/configs/flujo_intents_triage_factibilidad.yaml`:**
   - Dataset `36/24/24` balanceado (`8/8/8` entre `avanza_fast_gate`,
     `avanza_con_redisenio` y `no_avanza`), `6x` mas resolucion de test que
     `fast_gate_rule_v1`, `zero-shot`, prompt semilla de `1,232` chars,
     `max_metric_calls: 60` (`2-3` reflexiones/run).
   - **0 corridas** en stack congelado (`dspy==3.5.0`, `gepa==0.1.4`,
     `litellm==1.108.5`, `openai==3.57.0`).
   - Hipotesis A: en una frontera de 3 clases con evaluacion equilibrada (`test=24`),
     `gemini-4-neon` y `gemini-4-carbon` (`LLM_MAX_TOKENS_REFLECTION=65536`) pueden
     separar mejor los casos limítrofes que un profesor estandar (`claude-sonnet-5-5 med`
     o `gemini-4-hydrogen med`), sin sobreajuste ni truncamientos.
2. **Bloque B — `gepa_standalone/experiments/configs/rag_optimization.yaml`:**
   - Prompt semilla minimalista de `188` chars (`gepa_standalone/experiments/prompts/rag.json`)
     con defecto deliberado ("Usa tu conocimiento general"), `6-8` reflexiones/run y
     sensibilidad demostrada al profesor en `E3a.4` (`sonnet-5-5 high`: `+8.68 pp Opt`,
     `+4.64 pp Rob` sobre `sonnet-5-5 med`).
   - Evalua los **3 estudiantes chicos multimarca**:
     - `azure/gpt-4.1-mini` (ref `n=14`: `Opt 59.82%`, `Rob 62.86%`; `E3a.4`: `Opt 68.50%`, `Rob 67.50%`).
     - `gemini/gemini-3.5-flash-lite (low)` (ref `G4.1` con `R=4-hydrogen med`: `Opt 74.25%`, `Rob 77.50%`, `SD 5.00`).
     - `anthropic/claude-haiku-5-5 (low)` (ref `E4.3` con `R=sonnet-5-5 med`: `Opt 83.75%`, `Rob 82.50%`, `SD 6.89`).
   - Hipotesis B: redactando reglas de grounding, citas y abstencion desde un prompt
     espartano, `gemini-4-neon` y/o `gemini-4-carbon` pueden superar a `sonnet-5-5 high`
     en `gpt-4.1-mini`, acercar o igualar a `E4.3` sobre `3.5-flash-lite`, o quebrar el
     techo de `82.50%` en `haiku-5-5 low`.

---

## 2. Invariantes y reglas operativas (normativo)

- **Stack congelado:** `MUST` ejecutarse con el `.venv` actual (`dspy==3.5.0`,
  `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`) y `python -m` desde la raiz
  del repo.
- **No editar `.env`:** las credenciales y overrides por rol (`SPEC-106`, `SPEC-130`)
  `MUST` inyectarse por variables de entorno del proceso hijo sin modificar
  `dspy_gepa_poc/.env` ni `gepa_standalone/.env`.
- **Desbloqueo `SPEC-130`:** toda corrida con `gemini-4-neon` o `gemini-4-carbon`
  `MUST` fijar `LLM_MAX_TOKENS_REFLECTION=65536`. Las corridas con `gemini-4-carbon`
  en RAG `SHOULD` fijar `LLM_TIMEOUT=900` para evitar reintentos por timeout de `600s`
  en cadenas largas de reflexion.
- **Juez fijo en RAG:** toda corrida de `rag_optimization.yaml` `MUST` fijar
  `LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5` y `LLM_EFFORT_JUDGE=medium`
  (comparabilidad 1:1 con `Ref`, `E3a.4`, `E4.3`, `G4.1`; los jueces Gemini quedaron
  refutados en `G4.2..G4.5`).
- **Aislamiento de CSV y paralelismo:** `dspy_gepa_poc` y `gepa_standalone` escriben
  en CSVs independientes (`dspy_gepa_poc/results/experiments/metricas_optimizacion.csv`
  vs `gepa_standalone/results/experiments/metricas_optimizacion.csv`). `MAY` ejecutarse
  un brazo DSPy y un brazo GEPA en paralelo siempre que no compartan el bucket TPM de
  `azure/gpt-4.1-mini` al mismo tiempo; `MUST NOT` correrse dos procesos `seed_protocol`
  dentro del mismo subproyecto simultaneamente.
- **Tope duro de presupuesto (`$25.00 USD`):** antes de lanzar cada ola de expansion
  (`A1`, `B0.2`, `B1`), se `MUST` contabilizar el gasto acumulado real desde los
  archivos `run.json` y asegurar que el costo proyectado de la ola siguiente no cruce
  `$25.00 USD`.
- **Vigilancia:** `SHOULD` mantenerse una sonda cada 5 minutos durante las ejecuciones
  largas para anticipar bloqueos, `429`, truncamientos (`presupuesto`) o `filtro_salida`.

---

## 3. Fases y gates de decision

### Bloque A — `flujo_intents_triage_factibilidad.yaml` (`dspy_gepa_poc`)
- **Fase A0 (`baseline_only`, est. `~$0.05`):** evaluar `Base val` y `Base test` de
  los 3 estudiantes chicos:
  - `A0.1`: `azure/gpt-4.1-mini`
  - `A0.2`: `anthropic/claude-haiku-5-5` (`effort=low`)
  - `A0.3`: `gemini/gemini-3.5-flash-lite` (`effort=low`)
- **Gate A0 -> A1:** elegir el estudiante principal con mayor margen real de mejora
  (`Base val <= 85%`, idealmente sin `filtro_salida`). Si dos estudiantes tienen
  margen claro, priorizar el de mayor margen o menor costo en `A1` (`N=5`), dejando el
  segundo solo si el remanente presupuestario tras `B1` lo permite.
- **Fase A1 (`N=5` por brazo sobre el estudiante principal, 15 runs, est. `~$6-$8`):**
  - `A1.1` (control estandar): `R=anthropic/claude-sonnet-5-5 (medium)` (o
    `R=gemini/gemini-4-hydrogen (medium)` si el estudiante elegido es Gemini, para
    comparar intra-marca vs cross-marca limpiamente; se fija en el gate A0).
  - `A1.2`: `R=gemini/gemini-4-neon (medium, 65536)`.
  - `A1.3`: `R=gemini/gemini-4-carbon (medium, 65536)`.

### Bloque B — `rag_optimization.yaml` (`gepa_standalone`, `J=sonnet-5-5 med`)
- **Fase B0.1 (piloto `N=1` de costo y truncamiento sobre `gpt-4.1-mini`, 2 runs, est. `~$2.50-$4.00`):**
  - `B0.1a`: `T=azure/gpt-4.1-mini`, `R=gemini/gemini-4-neon (medium, 65536)`, `J=sonnet-5-5 (medium)`.
  - `B0.1b`: `T=azure/gpt-4.1-mini`, `R=gemini/gemini-4-carbon (medium, 65536)`, `J=sonnet-5-5 (medium)`.
- **Gate B0.1 -> B0.2 (control de costo en RAG con 6-8 reflexiones):**
  - Verificar `presupuesto.reflection == 0` y costo real por corrida de `4-carbon med` y `4-neon med`.
  - Si `4-carbon med` supera `$2.50/run`, los pilotos restantes (`B0.2`) de `4-carbon`
    `SHOULD` probar `effort=low` (o restringirse a los 2 estudiantes prioritarios) para
    proteger el tope de `$25.00 USD`.
- **Fase B0.2 (pilotos `N=1` en los otros 2 estudiantes, 4 runs, est. `~$4-$6`):**
  - `B0.2a`: `T=gemini/gemini-3.5-flash-lite (low)`, `R=gemini/gemini-4-neon (medium, 65536)`, `J=sonnet-5-5 (medium)`.
  - `B0.2b`: `T=gemini/gemini-3.5-flash-lite (low)`, `R=gemini/gemini-4-carbon (medium/low, 65536)`, `J=sonnet-5-5 (medium)`.
  - `B0.2c`: `T=anthropic/claude-haiku-5-5 (low)`, `R=gemini/gemini-4-neon (medium, 65536)`, `J=sonnet-5-5 (medium)`.
  - `B0.2d`: `T=anthropic/claude-haiku-5-5 (low)`, `R=gemini/gemini-4-carbon (medium/low, 65536)`, `J=sonnet-5-5 (medium)`.
- **Gate B0 -> B1 (asignacion del remanente hasta `$25.00 USD`):**
  - Se reutiliza el seed 1 de `B0` (`+4` corridas para completar `N=5`, o `+2` para `N=3`
    en brazos caros de `4-carbon`).
  - Criterio de prioridad para expandir en `B1`:
    1. Brazos con `0` truncamientos (`presupuesto.reflection == 0`) y `0` `filtro_salida`.
    2. Mayor senal de mejora en `Opt (val=4)` y `Rob (test=2)` frente a la referencia del
       mismo estudiante (`E3a.4` / `Ref` en `gpt-4.1-mini`, `G4.1` en `3.5-flash-lite`,
       `E4.3` en `haiku-5-5`).
    3. Mejor relacion senal/costo para maximizar brazos a `N=5` dentro del tope `$25.00 USD`.

---

## 4. Registro de ejecucion y resultados

*(Se completara progresivamente tras cada fase con Run IDs, ventanas horarias,
metricas exactas, `filtro_salida` / `presupuesto` y costos reales.)*

### 4.1 Fase A0 (`baseline_only` en `flujo_intents_triage_factibilidad.yaml`)
- Estado: **completado (`2026-12-07`, `19:05..19:09`, costo `~$0.03 USD`)**.

| Brazo | Estudiante (`T`) | Base Val (24) | Base Test (24) | Fallas (`filtro_salida`) | Decision Gate `A0 -> A1` |
|---|---|---:|---:|---|---|
| **A0.1** | `azure/gpt-4.1-mini` | **79.17%** (19/24) | **75.00%** (18/24) | `0` | **SELECCIONADO para `A1`** (unico con headroom `+21..25 pp`) |
| **A0.2** | `anthropic/claude-haiku-5-5 (low)` | abortado (8/20) | - | **`7/20` (35%)** | **DESCARTADO** (`filtro_salida` en baseline, igual que `E6.1`) |
| **A0.3** | `gemini/gemini-3.5-flash-lite (low)` | **95.83%** (23/24) | **100.00%** (24/24) | `0` | **TECHO sin GEPA** (resuelve 24/24 en test sin optimizacion) |

> **Decision Gate `A0 -> A1`:** se ejecuta `A1` (`N=5` por brazo, 15 runs) sobre
> `T=azure/gpt-4.1-mini` comparando `A1.1` control (`R=anthropic/claude-sonnet-5-5 med`),
> `A1.2` (`R=gemini/gemini-4-neon med`, `65536`) y `A1.3` (`R=gemini/gemini-4-carbon med`, `65536`).
> Hallazgo temprano: en `triage_factibilidad`, `gemini-3.5-flash-lite (low)` ya alcanza
> `100%` en `test=24` en zero-shot puro, por lo que sirve ademas como techo de referencia
> para ver si los profesores de gama alta logran acercar a `gpt-4.1-mini` a ese nivel.

### 4.2 Fase B0 (`N=1` pilotos en `rag_optimization.yaml`)
- Estado: **completado (`2026-12-07`, `19:05..19:56`, `6/6` pilotos, `$3.9609 USD`, `0` truncamientos, `0` `filtro_salida`, `0` `429`)**.

| Brazo | Perfil (`T / R / J`) | Run ID | Base | Opt | Rob | Gap | R calls / R out | chg (plen) | $/run | Fallas / 429 | Gate |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|
| **B0.1a** | `gpt-4.1-mini / 4-neon med (65536) / sonnet-5-5 med` | `ad9d006c` | 31.25 | 50.00 | **75.00** | -25.00 | 8 / 2,483 | Si (1,537) | **$0.590** | `0` / `0` | **PASS -> B1.1a** |
| **B0.1b** | `gpt-4.1-mini / 4-carbon med (65536) / sonnet-5-5 med` | `3f8166fe` | 31.25 | **75.00** | **70.00** | +5.00 | 7 / 4,437 | Si (5,559) | **$0.952** | `0` / `0` | **PASS -> B1.1b** |
| **B0.2a** | `3.5-flash-lite low / 4-neon med (65536) / sonnet-5-5 med` | `f25f9636` | 56.25 | 56.25 | 62.50 | -6.25 | 8 / 2,300 | Si (1,836) | **$0.601** | `0` / `0` | **PASS -> B1.2a** |
| **B0.2b** | `3.5-flash-lite low / 4-carbon med (65536) / sonnet-5-5 med` | `3235c08f` | 43.75 | 56.25 | 62.50 | -6.25 | 8 / 2,381 | Si (3,291) | **$0.694** | `0` / `0` | **PASS -> B1.2b** |
| **B0.2c** | `haiku-5-5 low / 4-neon med (65536) / sonnet-5-5 med` | `218de578` | 81.25 | 75.00 | 62.50 | +12.50 | 7 / 2,146 | Si (2,412) | **$0.533** | `0` / `0` | **PASS -> B1.3a** |
| **B0.2d** | `haiku-5-5 low / 4-carbon med (65536) / sonnet-5-5 med` | `06954593` | 68.75 | 68.75 | 62.50 | +6.25 | 8 / 1,690 | No (160) | **$0.591** | `0` / `0` | **PASS -> B1.3b** |

> **Decision Gate `B0 -> B1`:** todos los pilotos pasaron holgadamente el control de
> costo (`$0.533-$0.952/run`, muy por debajo de `$2.50/run`), con `0` truncamientos
> (`presupuesto.reflection=0`) y `0` `filtro_salida` (incluso en `haiku-5-5 low`).
> Con `A1` proyectado en `~$3.20 USD` totales y `B0` en `$3.96 USD`, el presupuesto
> restante (`~$17.80 USD`) permite expandir la matriz completa `3x2` a `N=5` (`+4`
> corridas por brazo, est. `~$16.20 USD`, total programa `~$23.3 USD <= $25.00 USD`).
> Orden de ejecucion para evitar colision de Azure TPM con `A1` y proteger el tope:
> 1) `B1.2` (`3.5-flash-lite low`, `+4` x 2, en paralelo con el cierre de `A1`);
> 2) `B1.1` (`gpt-4.1-mini`, `+4` x 2, maxima senal, al cerrar `A1`);
> 3) `B1.3` (`haiku-5-5 low`, `+4` x 2, ajustando `N` solo si hiciera falta para no
> superar `$25.00 USD`).

### 4.3 Fase A1 (`N=5` en `flujo_intents_triage_factibilidad.yaml`)
- Estado: **completado (`2026-12-07`, `19:25..20:20`, `15/15` corridas, `$2.5246 USD`, `0` fallas, `0` truncamientos, `0` `429`)**.

| Brazo | Profesor (`R`) sobre `T=azure/gpt-4.1-mini` | N | Base | Opt (val=24) | Rob (test=24) `[min..max]` | SD | Gap | chg | R calls / R out | $/run (sum) | Prod / 1k | Fallas / 429 |
|---|---|---:|---:|---:|---|---:|---:|---|---|---|---:|---|
| `A0.1` | *(baseline `gpt-4.1-mini`)* | 1 | 79.17 | - | 75.00 | - | +4.17 | - | - | - | - | `0` / `0` |
| `A0.3` | *(techo `3.5-flash-lite low`)* | 1 | 95.83 | - | 100.00 | - | -4.17 | - | - | - | - | `0` / `0` |
| **A1.1** | `anthropic/claude-sonnet-5-5 (med)` | 5 | 77.50 | 87.50 | **90.00** `[70.83..95.83]` | 9.72 | -2.50 | `4Y/1N` | 1.6 / 1,657 | `$0.141` (`$0.703`) | `$0.702` | `0` / `0` |
| **A1.2** | `gemini/gemini-4-neon (med, 65536)` | 5 | 76.67 | **90.00** | **92.50** `[83.33..95.83]` | **4.86** | -2.50 | `4Y/1N` | 1.0 / 4,105 | `$0.159` (`$0.794`) | **`$0.699`** | `0` / `0` |
| **A1.3** | `gemini/gemini-4-carbon (med, 65536)` | 5 | 82.50 | **95.00** | **94.16** `[87.50..95.83]` | **3.33** | **+0.83** | **`5Y/0N`** | 1.0 / 4,098 | `$0.206` (`$1.028`) | `$0.887` | `0` / `0` |

> **Trazabilidad `A1` (`2026-12-07`, `SD` poblacional `pstdev` alineado a `seed_protocol.py`):**
> - `A1.1` (`19:28:48..19:42:26`, `4Y/1N`, `$0.7029`): `081f0dd0`, `acb046c4`, `46b748c2`, `800902f7`, `b52b0d0c`.
> - `A1.2` (`19:45:58..20:00:52`, `4Y/1N`, `$0.7937`): `f61ebfe9`, `f026a3cb`, `25b390fc`, `aaeba73c`, `2708ce74`.
> - `A1.3` (`20:04:39..20:20:08`, `5Y/0N`, `$1.0280`): `96524f47`, `6d670a6a`, `7ac6d570`, `75bc9cfe`, `8ad98fa0`.
> **Hallazgo clave Bloque A:** progresion monotona y clara a favor de los profesores
> Gemini 4 en `triage_factibilidad` (`test=24`): `4-carbon med` sube `Opt +7.50 pp`
> (`95.00%` vs `87.50%`, dos corridas en `100%` val), `Rob +4.16 pp` (`94.16%` vs `90.00%`,
> `+19.16 pp` sobre el baseline `75.00%`), eleva el piso en `+16.67 pp` (`87.50%` vs `70.83%`),
> recorta el `SD` en **`-66%`** (`3.33` vs `9.72`), cierra el gap (`+0.83`) y optimiza
> **`5/5`** corridas por solo `+$0.065/run`. `4-neon med` logra la mitad del `SD` de
> `sonnet-5-5` (`4.86` vs `9.72`), `Rob 92.50%` y el menor costo de produccion (`$0.699/1k`,
> prompts `~3.2k` chars vs `~6.6k` chars de `4-carbon`).

### 4.4 Fase B1 (expansion `N=5` en `rag_optimization.yaml`, reutilizando `B0` como seed 1)
- Estado: **corte limpio de jornada (`28/30` corridas completadas, `$20.0066 USD`, `0` fallas, `0` truncamientos, `0` `filtro_salida`, `0` `429`). `B1.1a`, `B1.1b`, `B1.2a`, `B1.2b` y `B1.3a` cerrados a `N=5`; `B1.3b` en `N=3` (restan `+2` seeds para manana, est. `~$1.40 USD`).**

| Brazo | Perfil (`T / R / J=sonnet-5-5 med`) | Estado | N | Base | Opt | Rob `[min..max]` | SD | Gap | chg | R calls / R out | $/run (sum) | Prod / 1k | Fallas / 429 | Ref mismo estudiante |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---:|---|---|
| Ref `n=14` | `gpt-4.1-mini / sonnet-5-5 med` | medido | 14 | 35.71 | 59.82 | 62.86 `[50.00..92.50]` | 10.43 | -3.04 | - | - | `$0.449` | `$0.413` | `0` / `0` | *(ancla `gpt-4.1-mini`)* |
| Ref `E3a.4` | `gpt-4.1-mini / sonnet-5-5 high` | medido | 5 | 35.75 | 68.50 | 67.50 `[50.00..87.50]` | 12.75 | +1.00 | `5Y/0N` | 8.2 / 1,865 | `$0.502` (`$2.510`) | - | `0` / `0` | `+4.64 pp` Rob vs Ref |
| **B1.1a** | `gpt-4.1-mini / 4-neon med (65536)` | **completado** | 5 | 33.25 | 57.50 | **70.00** `[62.50..75.00]` | **6.12** | -12.50 | `5Y/0N` | 7.6 / 2,361 | `$0.567` (`$2.836`) | **`$0.299`** | `0` / `0` | **`+7.14 pp` Rob vs Ref, `SD -41%`, piso `+12.5 pp`** |
| **B1.1b** | `gpt-4.1-mini / 4-carbon med (65536)` | **completado** | 5 | 36.25 | **67.00** | **69.00** `[62.50..87.50]` | 9.70 | **-2.00** | `5Y/0N` | 7.6 / 4,111 | `$0.956` (`$4.778`) | `$0.453` | `0` / `0` | **`+6.14 pp` Rob vs Ref, piso `+12.5 pp`** |
| Ref `G4.1` | `3.5-flash-lite low / 4-hydrogen med` | medido | 5 | 47.50 | 74.25 | **77.50** `[75.00..87.50]` | **5.00** | -3.25 | `5Y/0N` | 7.2 / 1,991 | **$0.389** (`$1.943`) | `$0.365` | `0` / `0` | *(ancla Gemini)* |
| **B1.2a** | `3.5-flash-lite low / 4-neon med (65536)` | **completado** | 5 | 45.50 | 69.25 | **72.50** `[62.50..87.50]` | 9.35 | -3.25 | `5Y/0N` | 8.0 / 2,403 | `$0.599` (`$2.993`) | `$0.381` | `0` / `0` | `-5.00 pp` Rob vs `G4.1`, `SD 1.87x` |
| **B1.2b** | `3.5-flash-lite low / 4-carbon med (65536)` | **completado** | 5 | 42.50 | 60.00 | **65.00** `[37.50..87.50]` | 16.58 | -5.00 | `4Y/1N` | 8.2 / 3,621 | `$0.935` (`$4.673`) | `$0.494` | `0` / `0` | `-12.50 pp` Rob vs `G4.1`, `SD 3.32x` |
| Ref `E4.3` | `haiku-5-5 low / sonnet-5-5 med` | medido | 5 | 74.75 | 83.75 | **82.50** `[75.00..92.50]` | **6.89** | +1.25 | `5Y/0N` | - | **$0.422** (`$2.110`) | `$0.255` | `0` / `0` | *(ancla Anthropic)* |
| **B1.3a** | `haiku-5-5 low / 4-neon med (65536)` | **completado** | 5 | 77.50 | 80.00 | **72.50** `[62.50..87.50]` | 9.35 | +7.50 | `5Y/0N` | 8.0 / 2,102 | `$0.549` (`$2.745`) | **`$0.171`** | `0` / `0` | `-10.00 pp` Rob vs `E4.3`, `gap +7.50` |
| **B1.3b** | `haiku-5-5 low / 4-carbon med (65536)` | **parcial (3/5)** | 3 | 70.00 | 80.42 | **66.67** `[62.50..75.00]` | 5.89 | +13.75 | `1Y/2N` | 8.3 / 2,031 | `$0.660` (`$1.981`) | `$0.215` | `0` / `0` | `-15.83 pp` Rob vs `E4.3` (`+2` seeds manana) |

> **Trazabilidad completa Bloque B (`28/30` runs, `2026-12-07`, `SD` poblacional `pstdev`, incluye seed 1 de `B0`):**
> - `B1.1a` (`19:12:26` + `21:13:20..21:34:24`, `$2.8360`): `ad9d006c`, `89ca8be1`, `4178e529`, `ccfa135b`, `94037745`.
> - `B1.1b` (`19:24:09` + `21:44:25..22:15:12`, `$4.7784`): `3f8166fe`, `2d05e198`, `6c94aa5f`, `95db0b9c`, `54eff220`.
> - `B1.2a` (`19:32:32` + `20:03:53..20:25:05`, `$2.9927`): `f25f9636`, `7b7afbbc`, `f67638c8`, `2870d7d6`, `6d29b2a3`.
> - `B1.2b` (`19:40:16` + `20:35:29..21:05:36`, `$4.6732`): `3235c08f`, `84e3f04e`, `2b25fa78`, `2c97c08d`, `20a11972`.
> - `B1.3a` (`19:47:53` + `22:24:48..22:48:01`, `$2.7453`): `218de578`, `e3afc415`, `02f4ea20`, `617de416`, `797ebfeb`.
> - `B1.3b` (`19:56:06`, `22:56:53`, `23:06:56`, `$1.9810`, `3/5`): `06954593`, `ea96da24`, `059d5792`.

---

## 5. Instrucciones para continuar manana

### 5.1 Paso unico obligatorio para cerrar el programa (`45/45`, est. `~$1.40 USD`, ~15 min)

Completar los **`+2` seeds restantes de `B1.3b`** (`T=anthropic/claude-haiku-5-5 low`,
`R=gemini/gemini-4-carbon med 65536`, `J=anthropic/claude-sonnet-5-5 med`) para
cerrar el sexto y ultimo brazo de `RAG` en `N=5` (total proyectado del programa:
`~$23.95 USD <= $25.00 USD`):

1. **Opcion recomendada (usando el script auxiliar sin tocar `.env`):**
   ```bash
   .venv/bin/python /home/fer/.gemini/antigravity-cli/brain/2487790e-6f94-42de-b3ee-de29206eac6f/scratch/run_arm.py \
     --mode seed_protocol \
     --config gepa_standalone/experiments/configs/rag_optimization.yaml \
     --task-model anthropic/claude-haiku-5-5 --effort-task low \
     --refl-model gemini/gemini-4-carbon --effort-refl medium --max-tokens-refl 65536 \
     --judge-model anthropic/claude-sonnet-5-5 --effort-judge medium \
     --timeout 900 --seeds 2
   ```
   *(Alternativa directa desde la raiz del repo exportando variables por rol segun
   `docs/LLM_CONFIG.md` y `specs/SPEC-130-max-tokens-por-rol.md`, sin editar
   `gepa_standalone/.env`:)*
   ```bash
   LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
   LLM_EFFORT_TASK=low \
   LLM_MODEL_REFLECTION=gemini/gemini-4-carbon \
   LLM_EFFORT_REFLECTION=medium \
   LLM_MAX_TOKENS_REFLECTION=65536 \
   LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5 \
   LLM_EFFORT_JUDGE=medium \
   LLM_TIMEOUT=900 \
   BATCH_COOLDOWN=5 \
   .venv/bin/python -m shared.utils.seed_protocol \
     --config gepa_standalone/experiments/configs/rag_optimization.yaml \
     --seeds 2
   ```
   *(Asegurar que `LLM_API_KEY` sea la de Anthropic y `LLM_API_KEY_REFLECTION` la de
   Gemini, con `LLM_API_BASE=""` y `LLM_API_VERSION=""`.)*

2. **Re-agregar los 45 runs y verificar totales:**
   ```bash
   python3 /home/fer/.gemini/antigravity-cli/brain/2487790e-6f94-42de-b3ee-de29206eac6f/scratch/analyze_ab_program.py
   ```
   *(O en una sesion nueva: filtrar ambos `metricas_optimizacion.csv` desde `Fecha >= 2026-12-07 19:00:00`.)*

3. **Actualizar y versionar el cierre definitivo `45/45`:**
   - Actualizar la fila `B1.3b` (`3 -> 5` seeds) y los 2 nuevos `Run IDs` en este plan
     y en `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`.
   - Cambiar el estado de ambos docs de cierre parcial a **100% completado (`45/45`)**.
   - Commitear el cierre en `main`.

### 5.2 Extensiones opcionales para evaluar manana (fuera del presupuesto `$25 USD`)

Si tras cerrar `B1.3b` se quisiera profundizar en las dos hipotesis mas fuertes que
emergieron hoy:

1. **Contraste de control `R=azure/gpt-5.4` en `triage_factibilidad` (`N=5`, est. `~$1.00 USD`):**
   en `A1`, `gemini-4-carbon med` (`94.16%`, `SD 3.33`) y `gemini-4-neon med` (`92.50%`,
   `SD 4.86`) superaron a `claude-sonnet-5-5 med` (`90.00%`, `SD 9.72`). Un brazo
   `A1.4` con `R=azure/gpt-5.4` sobre `T=azure/gpt-4.1-mini` cerraria el tri-proveedor
   de profesores en `triage_factibilidad` por apenas `~$1 USD`.
2. **Contraste `effort=low` en `4-carbon` sobre `RAG` (`gpt-4.1-mini` o `3.5-flash-lite`):**
   en `RAG`, `4-carbon med` produjo prompts muy largos (`4k-6.7k` chars) que degradaron
   a `3.5-flash-lite` (`65.0%` vs `77.5%` de `4-hydrogen`) y costaron `$0.94/run`.
   Probar `LLM_EFFORT_REFLECTION=low` en `4-carbon` responderia si la causa es el
   exceso de verbosidad/reglamentacion o el estilo del modelo.
3. **Evaluacion con `eval_repeats=3` o dataset RAG ampliado:** en `rag_optimization.yaml`
   el cuello metodologico principal sigue siendo `test=2` (`12.5 pp` por paso parcial del
   juez), que vuelve casi imposible separar mejoras de `+5..+7 pp` con criterio estricto de
   no solapamiento (`SPEC-100`). Ampliar `rag_qa.csv` a `test>=10-15` seria el paso de
   mayor retorno antes de seguir iterando profesores en RAG.
