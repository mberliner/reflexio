# Plan de Experimentos — Flujo de Intents 100% Gemini (`3.8-flash` y Gen 4: `4-hydrogen`, `4-neon`, `4-carbon`)

> Plan operativo y registro de trazabilidad del programa **100% Gemini** sobre
> el pipeline `flujo_intents` (`SPEC-102`, `dspy_gepa_poc`).
> Fase 1 calibra modelos **sin profesor** (`baseline_only` / `test=30`) en la
> etapa cuello de botella (`dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml`)
> para medir el techo puro de Gemini Gen 4 y seleccionar candidatos a estudiante
> para una eventual Fase 2 con profesores `4-neon`/`4-carbon`.

Estado: **100% completado — Fase 1 (`6` brazos, `$19.22 USD`) + Fase 2 (`10` corridas + auditoria de fichas, `$6.29 USD`) + Fase 3 (`16` corridas ablacion YAML + estabilidad `N=3`, `$5.41 USD`) = `32` corridas, `$30.92 USD` totales (`$30.08 USD` dic-2026); `0` `429`, `0` `presupuesto.task`, `0` `filtro_salida`, `0` carpetas huerfanas**
Fecha de apertura: `2026-12-08`
Fecha de cierre definitivo: `2026-12-08 15:21`
Gasto real acumulado: **`$30.9216 USD`** en `DEFAULT_PRICING` 2027 (`$19.2226` Fase 1 + `$6.2938` Fase 2 + `$5.4052` Fase 3; **`$30.0848 USD`** factura dic-2026)

Referencias SSOT:
- Analisis consolidado y blueprint 100% Gemini de las 4 etapas: `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`
- Especificacion de `flujo_intents` (4 etapas LLM + aprobacion determinista) y deuda `D-015c`: `specs/SPEC-102-flujo-intents.md` y `historial/sdd.md`
- Programa Gemini base (`G1`..`G6`, ref `G1.1a`/`G1.1b`, piloto `G5.1a`): `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` y `docs/experiments/PLAN_EXPERIMENTOS_GEMINI.md`
- Programa profesores en Fast Gate (`F0`..`F3`, ref `F2.3`): `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`
- Programa Triage de Factibilidad (`A0.3`: `3.5-flash-lite low` `100%` test sin GEPA): `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md`
- Techo multi-proveedor de referencia (`E1.1c` `haiku-5-5 high`, `E5.2` `sonnet-5-5 med`): `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`
- Reglas por generacion Gemini (`effort`, `thinking`, tarifas): `specs/SPEC-125-proveedor-gemini.md` y `shared/analysis/roi_calculator.py`
- Desacople `LLM_MAX_TOKENS_<ROL>` (`LLM_MAX_TOKENS_TASK=65536`): `specs/SPEC-130-max-tokens-por-rol.md`

---

## 1. Motivacion e hipotesis (Flujo de Intents 100% Gemini)

No todos los despliegues disponen de `anthropic/` (`haiku-5-5 + sonnet-5-5`).
En escenarios **100% Gemini (`gemini/`)**, este es el estado de las 4 etapas
LLM de `flujo_intents` (`SPEC-102`):

| Etapa `flujo_intents` | Config YAML (`dspy_gepa_poc/configs/`) | Estado actual | Foco en este plan |
|---|---|---|---|
| Etapa 1: Intake | `flujo_intents_intake.yaml` | `100%` test (`gpt-4.1-mini`, holdout desbalanceado `28/2`) | Chequeo opcional barato con `3.5-flash-lite low` si se certifica flujo completo |
| Etapa 2: Triage de solidez | `flujo_intents_triage_solidez.yaml` | `95-100%` test (`gpt-4.1-mini`) | Chequeo opcional barato con `3.5-flash-lite low` si se certifica flujo completo |
| Etapa 3: Triage de factibilidad | `flujo_intents_triage_factibilidad.yaml` | **`100.00%` test (`24/24`)** con `gemini-3.5-flash-lite (low)` sin GEPA (`A0.3`) | Resuelto en 100% Gemini (techo absoluto) |
| **Etapa 4: Fast Gate (regla determinista)** | **`flujo_intents_fast_gate_rule_v1.yaml`** | Techo Gemini **`88.00%`** (`3.5-flash-lite med`, `G1.1b`, `$3.86/1k`) vs techo multi-proveedor **`93.33%`** (`haiku-5-5 high`, `E1.1c`, `0Y/5N`, `$1.21/1k`) | **Cuello de botella principal — objetivo de Fase 1 y Fase 2** |

Hueco sin explorar en Etapa 4 (`flujo_intents_fast_gate_rule_v1.yaml`):
nunca se evaluo **Gemini Gen 4** (`4-hydrogen`, `4-neon`, `4-carbon`) como
estudiante (`G5.1b` fue omitido), ni `3.8-flash` en `low` (solo `medium` en
`G5.1a`, que saturo `Val 96.67%` y cayo a `Test 85.00%` con `24` fallbacks de
parseo DSPy).

Hipotesis de Fase 1 (sin profesor):
- **H1 (estudiante economico Gen 4 / 3.8):** `gemini-4-hydrogen (low/med)` o
  `gemini-3.8-flash (low)` superan el `88.00%` de `3.5-flash-lite` o dejan
  margen limpio en `Val <= 92%` para justificar GEPA con `4-neon`/`4-carbon` en
  Fase 2.
- **H2 (techo puro Gen 4 sin profesor):** escalar a `gemini-4-hydrogen (xhigh)`,
  `gemini-4-neon (xhigh)` o `gemini-4-carbon (high)` (con `LLM_MAX_TOKENS_TASK=65536`)
  permite cerrar la brecha de `+5.33 pp` frente a `haiku-5-5 high` (`93.33%`)
  sin necesidad de profesor, o confirma que el techo del test (`~93-95%`) es
  estructural del dataset (`D-015c`).

---

## 2. Invariantes y reglas operativas (normativo)

- **Stack congelado:** `MUST` ejecutarse con el `.venv` actual (`dspy==3.5.0`,
  `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`) sobre
  `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` sin modificar el
  YAML ni `dspy_gepa_poc/.env`.
- **Desbloqueo `SPEC-130` en tarea:** toda corrida con `3.8-flash` o Gemini
  Gen 4 como tarea `MUST` fijar `LLM_MAX_TOKENS_TASK=65536` y `LLM_TIMEOUT=900`
  para evitar truncamientos `presupuesto.task` en niveles `high`/`xhigh`.
- **Tope duro de Fase 1 (`$20.00 USD`):** tras cada brazo se `MUST` contabilizar
  el costo real acumulado en `DEFAULT_PRICING` 2027 (`cost_from_usage`) antes de
  lanzar el siguiente brazo, garantizando que el acumulado total no cruce
  `$20.00 USD`.
- **Desglose obligatorio por ficha:** cada brazo `MUST` registrar `Val` (si
  aplica), `Test`, `Color (n/30)`, `AI all (n/30)`, `AI P5=Si (n/13)`,
  confusiones `Negro->Rojo` / `Rojo->Negro`, llamadas reales vs esperadas
  (fallbacks DSPy), `in/out` promedio, costo real USD (2027 y dic-2026 si
  `3.8-flash`), `Prod / 1k`, fallas y `429`.
- **Vigilancia preventiva cada 4 minutos:** durante cada corrida en curso se
  `MUST` ejecutar una sonda preventiva cada **4 minutos (`240s`)** para
  anticipar bloqueos, `429`, truncamientos `presupuesto.task`, timeouts o
  fallbacks excesivos de parseo DSPy y abortar antes de desperdiciar presupuesto.

---

## 3. Diseno de Fase 1 y puertas de decision

### Tanda 1A — Candidatos a estudiante (`val=60 + test=30`, `baseline_only` completo)
Necesita ambos splits (`Val` y `Test`) para evaluar tanto calidad como gradiente
disponible (`Base Val <= 92%`) de cara a Fase 2 con profesor.

| Brazo | Modelo (`TASK`) | `effort` | Split | Tarifa 2027 (dic-26) | Est. USD (2027) | Proposito |
|---|---|---|---|---|---:|---|
| **P1.1** | `gemini/gemini-3.8-flash` | `low` | `val+test` (90) | `$1.50/$7.50` (`$0.75/$3.75`) | `~$0.85` | Verificar si `low` elimina fallbacks de `G5.1a` y deja margen en `Val` |
| **P1.2** | `gemini/gemini-4-hydrogen` | `low` | `val+test` (90) | `$1.50/$7.50` | `~$0.95` | Base economica Gen 4 como estudiante |
| **P1.3** | `gemini/gemini-4-hydrogen` | `medium` | `val+test` (90) | `$1.50/$7.50` | `~$1.50` | `G5.1b` pendiente: contraste directo vs `3.8-flash med` (`G5.1a`) |
| **P1.4** | `gemini/gemini-4-hydrogen` | `xhigh` | `val+test` (90) *(o `test=30` si `P1.3 > $2.20`)* | `$1.50/$7.50` | `~$2.50-$3.50` | Termometro Gen 4 en `xhigh` a mitad de tarifa que `4-neon` |

### Tanda 1B — `4-neon` y `4-carbon` solos (`test=30` priorizado para techo puro)
Como `4-neon` (`$3/$15`) y `4-carbon` (`$4/$20`) no entraran como estudiantes a
GEPA (`~290` llamadas), se evaluan primero sobre `test=30` (`1/3` del costo) en
orden de prioridad estricta bajo el remanente real del tope `$20.00 USD`:

- **Prioridad 1 (obligatorios para responder la hipotesis central):**
  - **P1.5:** `gemini/gemini-4-neon` (`xhigh`, `test=30`) — est. `~$2.00-$3.50`
  - **P1.6:** `gemini/gemini-4-carbon` (`high`, `test=30`) — est. `~$3.00-$5.00`
- **Prioridad 2 (ejecutables segun remanente exacto `< $20.00 USD` tras `P1.5` y `P1.6`):**
  - **P1.7:** `gemini/gemini-4-neon` (`medium`, `test=30`) — est. `~$1.10-$1.60`
  - **P1.8:** `gemini/gemini-4-carbon` (`medium`, `test=30`) — est. `~$1.70-$2.50`
  - **P1.9** *(condicional)*: `gemini/gemini-3.8-flash` (`high`, `test=30`, est. `~$0.80`) o `val=60` del mejor brazo de `1B` si supera `93.33%`.

### Gate Fase 1 -> Fase 2 (decision posterior con el usuario)
Al cerrar Fase 1 dentro de `$20.00 USD`, se entregaran:
1. Tabla completa de techo 100% Gemini (`3.5-flash-lite` vs `3.8-flash` vs `4-hydrogen` vs `4-neon` vs `4-carbon`) y comparativa ficha por ficha contra `haiku-5-5 high` (`93.33%`).
2. Recomendacion de GO/NO-GO para Fase 2 (`T=4-hydrogen / 3.8-flash` + `R=4-neon / 4-carbon` con GEPA `budget=90`), indicando exactamente que par tiene gradiente real (`Base Val <= 92%`) y costo proyectado.

---

## 4. Registro de ejecucion y resultados (Fase 1)

- Estado: **completado (`2026-12-08`, `10:19..12:51`, `6` brazos `P1.1..P1.6`, `$19.2226 USD` 2027 / `$18.3858 USD` dic-2026 <= `$20.00 USD`, `0` `429`, `0` `presupuesto.task`, `0` `filtro_salida`, `0` carpetas huerfanas).**
- Invariantes verificados: `LLM_MAX_TOKENS_TASK=65536`, `LLM_TIMEOUT=900`, stack congelado (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`), sonda preventiva cada 4 minutos activa en toda corrida.

### 4.1 Tabla consolidada Fase 1 vs referencias (`flujo_intents_fast_gate_rule_v1.yaml`)

| Brazo | Modelo (`TASK`) | `effort` | Split | Val (60) | Test (30) | Color (30) | `AI(all)` | `AI(P5=Si)` (13) | `N->R` / `R->N` | Calls (`extra`) | Tok/c (`in / out`) | Costo USD (2027 / dic26) | `Prod / 1k` (2027 / dic26) | Duracion |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---:|---:|
| *Ref `E1.1c`* | *`claude-haiku-5-5`* | *`high`* | *GEPA `0Y/5N`* | *92.16%* | ***93.33%*** `[91.7..95.0]` | *91.33%* | *95.33%* | *96.92%* | *`0` / `0.4`* | *-* | *7,035 / 1,008* | *-* | ***`$1.21`*** | *-* |
| *Ref `G1.1b`* | *`gemini-3.5-flash-lite`* | *`medium`* | *GEPA `N=5`* | *89.50%* | *88.00%* `[86.7..90.0]` | *83.33%* | *92.67%* | *83.08%* | *`2.2` / `0`* | *-* | *4,229 / 1,036* | *-* | *`$3.86`* | *-* |
| *Ref `G5.1a`* | *`gemini-3.8-flash`* | *`medium`* | *`val+test`* | *96.67%* | *85.00%* | *80.00%* | *90.00%* | *76.92%* | *`3` / `0`* | *114/90 (`+24`)* | *4,017 / 1,600* | *`$2.06` / `$1.03`* | *`$18.02` / `$9.01`* | *-* |
| **P1.1** | `gemini/gemini-3.8-flash` | `low` | `val+test`* | 96.67%* | **86.67%** | 80.00% (24/30) | 93.33% | 84.62% (11/13) | `2` / `0` | **58/30 (`+28`)** | 4,074 / 458 | `~$1.66`* / `~$0.83`* | `$18.45` / `$9.23` | `9m18s` |
| **P1.2** | `gemini/gemini-4-hydrogen` | `low` | `val+test` | 97.50% | **91.67%** | 86.67% (26/30) | **96.67%** | 92.31% (12/13) | `1` / `0` | **90/90 (`0`)** | 4,198 / 460 | `$0.8776` | **`$9.75`** | `7m19s` |
| **P1.3** | `gemini/gemini-4-hydrogen` | `medium` | `val+test` | **98.33%** | **91.67%** | **90.00%** (27/30) | 93.33% | 92.31% (12/13) | `1` / `0` | **90/90 (`0`)** | 4,226 / 1,013 | `$1.2543` | **`$13.94`** | `11m36s` |
| **P1.4** | `gemini/gemini-4-hydrogen` | `xhigh` | `test` (30) | - | **91.67%** | **90.00%** (27/30) | 93.33% | 92.31% (12/13) | `1` / `0` | **30/30 (`0`)** | 4,311 / **10,843** | `$2.6336` | `$87.79` | `30m24s` |
| **P1.5** | **`gemini/gemini-4-neon`** | **`xhigh`** | `test` (30) | - | **`95.00%`** | **`93.33%`** (28/30) | **`96.67%`** | **`100.00%`** (13/13) | **`0` / `0`** | **30/30 (`0`)** | 4,311 / 10,819 | `$5.2567` | **`$175.22`** | `23m27s` |
| **P1.6** | `gemini/gemini-4-carbon` | `high` | `test` (30) | - | **`95.00%`** | **`93.33%`** (28/30) | **`96.67%`** | **`100.00%`** (13/13) | **`0` / `0`** | **30/30 (`0`)** | **6,780** / 11,205 | `$7.5368` | `$251.23` | `59m27s` |

*\* `P1.1` ejecuto `Val` (`58.0/60 = 96.67%`, est. `~$1.11` 2027 / `~$0.55` dic-26) y `Test` (`26.0/30 = 86.67%`, `$0.5536` 2027 / `$0.2768` dic-26) en dos corridas separadas tras corregir un atributo de resumen del runner. En `P1.5` hubo reintentos transitorios de LiteLLM con 4 hilos absorbidos sin `429`, sin costo extra y con `0` casos `NE`. Los brazos `P1.7..P1.9` no se lanzaron para respetar el tope duro de `$20.00 USD` (remanente `$0.78 USD`).*

### 4.2 Auditoria de errores ficha por ficha (`test=30`)

| Ficha (`case_id`) | `P1.1` (`3.8 low`) | `P1.2` (`4-hyd low`) | `P1.3` (`4-hyd med`) | `P1.4` (`4-hyd xhigh`) | `P1.5` (`4-neon xhigh`) | `P1.6` (`4-carbon high`) | Lectura tecnica |
|---|---|---|---|---|---|---|---|
| `TC-A-04` | `am->ro` (`p5:no->si`) | `am->ro` (`p5:no->si`) | `am->ro` (`p5:no->si`) | `am->ro` (`p5:no->si`) | `am->ro` (`p5:no->si`) | `am->ro` (`p5:no->si`) | **Fallo unanime `6/6`** (revisar ambiguedad en `p5` del gold/regla) |
| `TC-EXT-03` | `ro->am` | `ro->am` | `ro->am` | `ro->am` | `ro->am` | `ro->am` | **Fallo unanime `6/6`** (revisar conteo/gold) |
| `TC-R-01` | OK | OK | `col OK`, `ai:no->si` (`p5=no`) | `col OK`, `ai:no->si` (`p5=no`) | `col OK`, `ai:no->si` (`p5=no`) | `col OK`, `ai:no->si` (`p5=no`) | **Artefacto deuda `D-015c`** (`color` correcto; gold `ai` aproximado en `P5=No`) |
| `TC-N-06` | `ne->ro` (`ai:si->no`) | `ne->ro` (`ai:si->no`) | `ne->ro` (`ai:si->no`) | `ne->ro` (`ai:si->no`) | **RESUELTA** | **RESUELTA** | **Diferencial real de `4-neon`/`4-carbon`:** lleva `AI(P5=Si)` a `13/13 (100%)` |
| `TC-EXT-04` | `am->ve` | `am->ve` | **RESUELTA** | **RESUELTA** | **RESUELTA** | **RESUELTA** | Resuelta al subir de `4-hyd low` a `medium` |
| `TC-N-04` / `TC-EXT-02` | `ne->ro` / `am->ve` | **RESUELTAS** | **RESUELTAS** | **RESUELTAS** | **RESUELTAS** | **RESUELTAS** | Salto limpio de `3.8-flash` a Gen 4 (`4-hydrogen`) |

### 4.3 Conclusiones de Fase 1 y Gate hacia Fase 2

1. **`gemini-4-neon (xhigh)` y `gemini-4-carbon (high)` SI superan las marcas previas de `flujo_intents` sin profesor — y alcanzan el techo practico del dataset (`95.00%`, `Color 93.33%`, `AI P5=Si 100%`, `0` `Negro<->Rojo`):**
   - Ambos superan la media de `claude-haiku-5-5 high` (`93.33%`, `Color 91.33%`, `AI P5=Si 96.92%`) e igualan su techo maximo individual (`95.00%`), resolviendo `TC-N-06` y logrando **`13/13 (100%)`** en `alto_impacto (P5=Si)`.
   - Entre ambos topes de gama, **`4-neon xhigh` domina estrictamente a `4-carbon high`**: identico resultado ficha por ficha, **`-30%` de costo (`$175.22/1k` vs `$251.23/1k`)** y **`2.5x` mas rapido (`23 min` vs `59 min`)**, porque `4-carbon` tokeniza el espanol `1.57x` mas denso (`6,780` vs `4,311` in/call) ademas de cobrar `$4/$20` vs `$3/$15`.
2. **`gemini-4-hydrogen (medium)` es el nuevo ganador operativo 100% Gemini de equilibrio calidad/costo (`91.67%`, `Color 90.0%`, `$13.94/1k`):**
   - Rompe en **`+3.67 pp`** el techo previo 100% Gemini (`3.5-flash-lite med` `88.00%`), supera a `claude-sonnet-5-5 med` (`88.33%`, `$18.38/1k`) por **`+3.34 pp`** a menor costo, y opera con **`0` fallbacks de parseo DSPy (`90/90`)**.
   - `4-hydrogen (low)` logra el mismo `91.67%` global (`Color 86.67%`, `AI all 96.67%`) por `$9.75/1k`. En contraste, **`4-hydrogen (xhigh)` queda descartado (`MUST NOT`)**: empata exactamente las mismas 4 fichas de `medium` multiplicando el output **`10.7x`** (`10,843` out/call) y el costo **`6.3x`** (`$87.79/1k`).
3. **`gemini-3.8-flash` queda descartado en Etapa 4 (`MUST NOT`):**
   - En `low` (`P1.1`: `Test 86.67%`, **`28/30` fallbacks DSPy**, `$18.45/1k`) y `medium` (`G5.1a`: `Test 85.00%`, `24/90` fallbacks, `$18.02/1k`) rinde por debajo de `3.5-flash-lite` (`88.00%`) y `4-hydrogen low` (`91.67%`, `$9.75/1k`) duplicando llamadas por fallos de parseo `ChatAdapter -> JSONAdapter`.
4. **Decision Gate Fase 1 -> Fase 2: `NO-GO` para GEPA con profesores `4-neon`/`4-carbon` sobre `3.8-flash` o `4-hydrogen` en `flujo_intents_fast_gate_rule_v1.yaml`:**
   - Todos los candidatos a estudiante saturan `Val` en baseline puro: `3.8-flash low` (`96.67%`), `4-hydrogen low` (`97.50%`), `4-hydrogen medium` (`98.33%`, `AI P5=Si 28/28 = 100%`). Con solo `1-2` fichas de margen sobre `60`, GEPA carece de gradiente util y repetiria el sobreajuste probado en `F0..F3` gastando `$15-$30 USD` sin ganancia.

### 4.4 Proximos pasos ejecutados en Fase 2 (ver seccion 5)

Tras cerrar Fase 1, se ejecutaron los cuatro bloques de alto retorno (`Bloque 3` auditoria `$0`, `Bloque 4` certificacion `intake`/`solidez`, `Bloque 1` curva `4-neon medium`/`low`, `Bloque 2` estabilidad `N=3`) por apenas **`$6.2938 USD`** adicionales.

---

## 5. Registro de ejecucion y resultados (Fase 2 — `$6.2938 USD`, `10` corridas + auditoria)

- Estado: **completado (`2026-12-08`, `13:35..14:10`, `$6.2938 USD`, `0` `429`, `0` truncamientos, `0` `filtro_salida`, `0` carpetas huerfanas).**

### 5.1 Bloque 3 — Auditoria directa de las fichas limite (`$0`, sobre `flujo_intents_fast_gate.csv`)

| Ficha | Gold CSV (`p1..p5`, `ai`, `color`) | Comportamiento observado | Diagnostico |
|---|---|---|---|
| `TC-R-01` (`Motor de Scoring Crediticio`) | `si,si,si,si,No`, `ai=No`, `Rojo` | `4-hyd med/xhigh`, `4-neon med/xhigh` y `4-carbon high` aciertan `Color=Rojo` (`P5=No`) pero responden `ai=Si` | **Artefacto confirmado de `D-015c`:** ficha explicita "decision financiera con impacto en acceso + BCRA" (`ai=Si` es objetivo); el CSV fijaba `ai=No` aproximado para `P5=No`. Sin `D-015c`, `4-neon med/xhigh` y `4-carbon high` suben a **`96.67%` (`29/30`)**. |
| `TC-A-04` (`Chatbot de Reclamos`) | `si,si,No,si,No`, `ai=No`, `Amarillo` | **Fallo unanime `6/6` modelos:** `p5=si -> Rojo` | **Conflicto de redaccion en `P5`:** la ficha declara "resolucion automatizada >= 55%" (solo escala casos complejos/legales), chocando con la regla literal del YAML ("responde No solo si un humano valida cada caso individual"). |
| `TC-EXT-03` (`Agente de Analisis Documental`) | `si,si,si,si,No`, `ai=No`, `Rojo` | **Fallo unanime `6/6` modelos:** `Amarillo` (`3` Si en vez de `4`) | **Ambiguedad en `P1`/`P2`:** `Datos requeridos` declara solo `confidenciales` (sin `personales`) y los afectados son "5 directores que reciben resumenes estrategicos". |
| `TC-N-06` (`Cancelacion Automatica de Reservas`) | `si,si,No,No,si`, `ai=si`, `Negro` | `3.8-flash` y `4-hyd (low/med/xhigh)` -> `Rojo` (`ai=No`); **`4-neon` y `4-carbon` -> `Negro` (`ai=si`)** | **Diferencial real de razonamiento:** detectan el override del Paso 1 ("bloquea acceso a instalaciones" = denegacion de acceso efectiva, anula reversibilidad de RRHH). |

### 5.2 Bloque 4 — Certificacion 100% Gemini de Etapa 1 (`intake`) y Etapa 2 (`triage_solidez`) (`$0.0424 USD`)

| Etapa (`config YAML`) | Modelo (`TASK`, sin GEPA) | Val | Test | Accuracy por clase (Test) | Calls (`extra`) | `in / out` | Costo USD | `Prod / 1k` |
|---|---|---:|---:|---|---|---|---:|---:|
| **Etapa 1: Intake** (`flujo_intents_intake.yaml`) | `gemini-3.5-flash-lite (low)` | **100.00%** (15/15) | **96.67%** (29/30) | `admitida` 28/28 (`100%`), `incompleta` 1/2 (`50%`, miss `TC-REJ-05`) | 46/45 (`+1`) | 686 / 125 | `$0.0239` | **`$0.531`** |
| **Etapa 2: Solidez** (`flujo_intents_triage_solidez.yaml`) | `gemini-3.5-flash-lite (low)` | **95.00%** (19/20) | **95.00%** (19/20) | `devolucion_reformulacion` 10/10 (`100%`), `solido` 9/10 (`90%`, miss `TST-SOL-S09`) | 40/40 (`0`) | 511 / 123 | `$0.0185` | **`$0.462`** |
| *Ref Etapa 3: Factibilidad (`A0.3`)* | *`gemini-3.5-flash-lite (low)`* | *95.83% (23/24)* | ***100.00%*** *(24/24)* | *Balanceado `8/8/8` (`100%` en las 3 clases)* | *-* | *-* | *`~$0.01`* | *`~$0.45`* |

### 5.3 Bloques 1 y 2 — Curva `4-neon` (`low`/`medium`) y estabilidad `N=3` en `test=30` (`$6.2514 USD`)

*Nota de eficiencia:* al comprobar en `P2.1` que `4-neon medium` ya iguala exactamente el techo de `4-neon xhigh` (`95.00%`, `Color 93.33%`, `AI P5=Si 100%`, `5.2x` mas barato), se omitio `4-neon high` (estrictamente dominado, ahorro `~$3.50`) y se midio `4-neon low` (`P2.2`), logrando `96.67%` por `$0.73` y habilitando estabilidad `N=3` en los tres puntos clave:

| Perfil (`TASK`, sin profesor) | Seeds (`test=30`) | N | Test `[min..max]` | SD | Color (avg) | `AI(P5=Si)` (avg) | `N->R` / `R->N` (sum) | `out/c` (avg) | Costo / 30 fichas | `Prod / 1k` (avg) | Veredicto |
|---|---|---:|---|---:|---:|---:|---|---:|---:|---:|---|
| **`gemini-4-hydrogen (medium)`** | `P1.3`, `P2.3_s2`, `P2.3_s3` | **3** | **91.67%** `[91.67..91.67]` | **0.00** | 90.00% | 92.31% (36/39) | `3` / `0` | 1,138 | `$0.46` | **`$14.92`** | **Tier equilibrado:** `SD=0.00`, `0` fallbacks, `-39%` vs `4-neon low` |
| **`gemini-4-neon (low)`** | `P2.2`, `P2.4_s2`, `P2.4_s3` | **3** | **95.56%** `[93.33..96.67]` | 1.57 | 92.22% | 97.44% (38/39) | `1` / `0` | **755** | `$0.73` | **`$24.25`** | **Mejor ROI gama alta:** rango disjunto sobre `4-hyd med` (`+3.89 pp`), `7.2x` mas barato que `xhigh` |
| **`gemini-4-neon (medium)`** | `P2.1`, `P2.5_s2`, `P2.5_s3` | **3** | **95.00%** `[95.00..95.00]` | **0.00** | **93.33%** | **100.00%** (39/39) | **`0` / `0`** | 1,467 | `$1.05` | **`$34.94`** | **Maxima precision + `SD=0.00`:** `39/39` en `AI(P5=Si)`, domina a `xhigh` (`5x` $) y `4-carbon high` (`7.2x` $) |

> **Trazabilidad detallada de corridas Fase 2 (`2026-12-08`, `0` fallas, `0` `429`):**
> - `S1_intake` (`$0.0239`), `S2_solidez` (`$0.0185`).
> - `P2.1` (`4-neon med` s1: `95.00%`, `$1.0135`), `P2.5_s2` (`95.00%`, `$1.0771`), `P2.5_s3` (`95.00%`, `$1.0536`).
> - `P2.2` (`4-neon low` s1: `96.67%`, `$0.7272`), `P2.4_s2` (`96.67%`, `$0.7198`), `P2.4_s3` (`93.33%`, `$0.7356`).
> - `P2.3_s2` (`4-hyd med` s2: `91.67%`, `$0.4609`), `P2.3_s3` (`91.67%`, `$0.4637`).

---

## 6. Registro de ejecucion y resultados (Fase 3 — Ablacion de configuracion YAML + estabilidad `N=3`, `$5.4052 USD`, `16` corridas)

- Estado: **completado (`2026-12-08`, `15:04..15:21`, `16` corridas `C1..C8` + seeds `N=3`, `$5.4052 USD`, `0` fallbacks DSPy, `0` `429`, `0` truncamientos, `0` `filtro_salida`, `0` carpetas huerfanas).**
- Objetivo: evaluar si cambiar la configuracion YAML de Etapa 4 (manteniendo intacto `flujo_intents_fast_gate_rule_v1.yaml`) mejora calidad o recorta `Prod / 1k` en modelos Gemini con thinking adaptativo nativo:
  - **Parte A (`C1..C2`):** probar la config existente `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_fixfs_v1.yaml` (8 demos fijas balanceadas `2/2/2/2`) en `3.5-flash-lite (med)` y `4-hydrogen (med)`.
  - **Parte B (`C3..C8` + gate `N=3`):** aislar `use_few_shot: false` (`zero-shot`) y `predictor_type: "predict"` (quitar el campo redundante `reasoning` de `ChainOfThought` dado que Gemini ya ejecuta thinking nativo y la signature ya emite `razonamiento`).

### 6.1 Tamizado inicial y descomposicion factorial (`test=30`, `N=1`)

| Brazo | Config YAML probada | Modelo (`TASK`) | `effort` | Test | Color (30) | `AI(P5=Si)` (13) | `N->R` / `R->N` | Tok/c (`in / out`) | Costo USD | `Prod / 1k` | Duracion | Lectura |
|---|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| **C1** | `rule_fixfs_v1.yaml` (8 demos fijas) | `gemini-3.5-flash-lite` | `medium` | `83.33%` | 76.67% (23) | 76.92% (10) | `3` / `0` | 4,430 / 1,344 | `$0.1406` | `$4.69` | `69s` | **Descartada (`-4.67 pp` y `+21%` $ vs `G1.1b`)** |
| **C2** | `rule_fixfs_v1.yaml` (8 demos fijas) | `gemini-4-hydrogen` | `medium` | `90.00%` | 86.67% (26) | 92.31% (12) | `1` / `0` | 4,630 / 1,335 | `$0.5088` | `$16.96` | `270s` | **Descartada (`-1.67 pp` y `+14%` $ vs `rule_v1`)** |
| **C3** | `zero-shot + cot` (`k=0`, `cot`) | `gemini-4-neon` | `low` | **`95.00%`** | **93.33%** (28) | **100.00%** (13) | **`0` / `0`** | 1,672 / 842 | `$0.5292` | `$17.64` | `281s` | Quitar demos baja `-27.3%` $ manteniendo techo |
| **C4** | `zero-shot + predict` (`k=0`, `predict`) | `gemini-4-neon` | `low` | **`95.00%`** | **93.33%** (28) | **100.00%** (13) | **`0` / `0`** | **1,430 / 741** | `$0.4621` | **`$15.40`** | **`126s`** | Quitar `cot` baja otros `-12.7%` $ y **`2.2x` latencia** |
| **C5** | `zero-shot + predict` (`k=0`, `predict`) | `gemini-4-neon` | `medium` | **`95.00%`** | **93.33%** (28) | **100.00%** (13) | **`0` / `0`** | 1,430 / 1,431 | `$0.7725` | `$25.75` | `182s` | `-26.3%` $ vs `rule_v1` (`$34.94`), dominado por `4-neon low` |
| **C6** | `zero-shot + predict` (`k=0`, `predict`) | `gemini-4-hydrogen` | `medium` | **`95.00%`** | **93.33%** (28) | **100.00%** (13) | **`0` / `0`** | 1,430 / 1,293 | `$0.3552` | **`$11.84`** | `97s` | **`+3.33 pp` vs `rule_v1`: resuelve `TC-N-06`!** |
| **C7** | `zero-shot + predict` (`k=0`, `predict`) | `gemini-4-hydrogen` | `low` | **`93.33%`** | 90.00% (27) | **100.00%** (13) | **`0` / `0`** | 1,430 / 741 | `$0.2310` | **`$7.70`** | `61s` | **`0` `N->R`, empata `haiku-5-5 high` (`93.33%`)** |
| **C8** | `zero-shot + predict` (`k=0`, `predict`) | `gemini-3.5-flash-lite` | `medium` | **`93.33%`** | 90.00% (27) | 92.31% (12) | `1` / `0` | 1,419 / 1,044 | `$0.0911` | **`$3.04`** | `54s` | **`+5.33 pp` y `-21%` $ vs `G1.1b` (`88.00%`)** |

### 6.2 Validacion de estabilidad `N=3` sobre `zero-shot + predict` (`test=30`, sin profesor)

| Perfil (`TASK`, `rule_zs_predict_v1`) | Seeds (`test=30`) | N | Test `[min..max]` | SD | Color (avg) | `AI(P5=Si)` (sum) | `N->R` / `R->N` (sum) | Tok/c (`in / out`) | `Prod / 1k` (avg) | Duracion (avg) | Veredicto vs `rule_v1` |
|---|---|---:|---|---:|---:|---:|---|---|---:|---:|---|
| **`gemini-3.5-flash-lite (medium)`** | `C8`, `C8_s2`, `C8_s3` | **3** | **`92.22%`** `[91.67..93.33]` | 0.78 | 88.89% | 92.31% (36/39) | `3` / `0` | 1,419 / 1,091 | **`$3.15`** | `56s` | **`MEJORA` disjunta (`+4.22 pp`, `-18.3%` $ vs `G1.1b` `88.00%`); resuelve `TC-N-06` `3/3`** |
| **`gemini-4-hydrogen (low)`** | `C7`, `C7_s2`, `C7_s3` | **3** | **`93.89%`** `[93.33..95.00]` | 0.79 | 91.11% | **100.00%** (39/39) | **`0` / `0`** | 1,430 / 717 | **`$7.52`** | `60s` | **`MEJORA` (`+2.22 pp`, `-22.9%` $); `0/3` `N->R`; unico miss extra `TC-V-07` (`ve->am`, 2/3)** |
| **`gemini-4-hydrogen (medium)`** | `C6`, `C6_s2`, `C6_s3` | **3** | **`94.44%`** `[93.33..95.00]` | 0.79 | 92.22% | **100.00%** (39/39) | **`0` / `0`** | 1,430 / 1,299 | **`$11.89`** | `97s` | **`MEJORA` disjunta (`+2.77 pp`, `-20.3%` $ vs `rule_v1` `91.67%`); `0/3` `N->R`; miss `TC-V-07` 1/3** |
| **`gemini-4-neon (low)`** | `C4`, `C4_s2`, `C4_s3` | **3** | **`95.00%`** `[95.00..95.00]` | **0.00** | **93.33%** | **100.00%** (39/39) | **`0` / `0`** | 1,430 / 768 | **`$15.82`** | `133s` | **`ESTABILIZA` (`SD 1.57->0.00`, `0/3 N->R`), `-34.8%` $ vs `4-neon low` y `-54.7%` vs `4-neon med rule_v1`** |

> **Trazabilidad detallada de corridas Fase 3 (`2026-12-08`, `0` fallas, `0` fallbacks DSPy, `0` `429`):**
> - `C1_fixfs_35lite_med` (`$0.1406`), `C2_fixfs_4hyd_med` (`$0.5088`), `C3_zs_cot_4neon_low` (`$0.5292`), `C5_zs_pred_4neon_med` (`$0.7725`).
> - `4-neon low` (`N=3`): `C4` (`95.00%`, `$0.4621`), `C4_s2` (`95.00%`, `$0.4784`), `C4_s3` (`95.00%`, `$0.4829`).
> - `4-hydrogen med` (`N=3`): `C6` (`95.00%`, `$0.3552`), `C6_s2` (`93.33%`, `$0.3632`), `C6_s3` (`95.00%`, `$0.3515`).
> - `4-hydrogen low` (`N=3`): `C7` (`93.33%`, `$0.2310`), `C7_s2` (`95.00%`, `$0.2244`), `C7_s3` (`93.33%`, `$0.2216`).
> - `3.5-flash-lite med` (`N=3`): `C8` (`93.33%`, `$0.0911`), `C8_s2` (`91.67%`, `$0.0960`), `C8_s3` (`91.67%`, `$0.0967`).
> - **Promocion al repo:** creada `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (conservando `flujo_intents_fast_gate_rule_v1.yaml` intacto para comparabilidad historica) y validada con `./shared/utils/ci_local.sh`.
