# Analisis de Experimentos Gemini (`G1` a `G6` + `G3d`) — Hallazgos y Matriz de Decision

> **AVISO (2026-12-16) — resultados de RAG invalidos (`D-045`, `historial/sdd.md`):** el estudiante
> no recibia el contexto y el juez no recibia la respuesta ideal. MUST NOT usarse para decidir:
> `G4.1`..`G4.5`, con sus filas en las matrices y la refutacion de jueces Gemini.
> Los numeros se conservan como registro historico.

SSOT de analisis consolidado, comparativa multi-proveedor de calidad,
estabilidad y costos (optimizacion vs produccion) y guia prescriptiva de
configuracion para modelos `gemini/` (Google AI Studio, `SPEC-125`) en
`dspy_gepa_poc` y `gepa_standalone`, contrastados contra las referencias
Anthropic (`E1`..`E6.1`) y OpenAI/Azure sobre el mismo stack congelado.

- **Fecha de corte:** 2026-12-06 (`116` corridas de optimizacion registradas en
  CSV — `48` DSPy + `68` GEPA — + `4` pilotos `baseline_only` + `4` auditorias
  cruzadas `G4` + `3` pilotos truncados abortados preventivamente en
  `G3c.2`/`G3d`; **`0` esperas `429`** y **`0` casos `NE`** en las `116`
  corridas; stack congelado `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`).
- **Gasto real acumulado:**
  - En `DEFAULT_PRICING` 2027 (cuadra con `run.json` y CSV, tras correccion de
    `gpt-4.1-mini` a `$0.40/$1.60`): **`$37.20 USD`** en `116` corridas CSV +
    **`$3.11 USD`** en `4` pilotos `baseline_only` (`$1.06` `G1.0` + `$2.05`
    `G5.1a`) + **`$0.42 USD`** en `4` auditorias cruzadas `G4` = **`$40.73 USD`
    logueados** (**`$44.87 USD`** incluyendo `~$4.14 USD` estimados en los
    abortos preventivos `G3c.2` `~$0.64` y `G3d` Paso 1 B `~$3.50`).
  - En factura real dic-2026 (`gemini-3.6-flash` y `gemini-3.8-flash` facturan
    mitad hasta `2026-12-31`, `-$3.20 USD` en `G5`): **`$37.53 USD` logueados**
    (**`$41.67 USD`** incluyendo abortos).
- **Separacion de SSOTs (sin duplicacion):**
  - Diseno de brazos, hipotesis, gates, comandos, tablas crudas y trazabilidad
    de `Run IDs`: `docs/experiments/PLAN_EXPERIMENTOS_GEMINI.md`.
  - Programa hermano de referencia Anthropic (`E1`..`E6.1`):
    `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`.
  - Reglas por generacion Gemini, restricciones de `effort`/`thinking`/
    `temperature` y `max_tokens >= 16000`: `specs/SPEC-125-proveedor-gemini.md`
    y `docs/configuracion/LLM_CONFIG.md`.
  - Roles intercambiables y comparabilidad `SPEC-100`/`SPEC-111`:
    `specs/SPEC-106-roles-intercambiables.md` y `docs/PROTOCOLO_N_SEEDS.md`.
  - Tarifas vigentes (`DEFAULT_PRICING`): `shared/analysis/roi_calculator.py`
    (verificado `2026-12-06`: `gemini-3.5-flash-lite` `$0.30/$2.50`,
    `gemini-3.6-flash` y `gemini-3.8-flash` `$1.50/$7.50` 2027 / `$0.75/$3.75`
    dic-2026, `gemini-4-hydrogen` `$1.50/$7.50`, `gemini-4-neon`
    `$3.00/$15.00`, `gemini-4-carbon` `$4.00/$20.00`; referencias
    `claude-haiku-5-5` `$0.10/$0.50`, `claude-sonnet-5-5` `$2.00/$10.00`,
    `gpt-4.1-mini` `$0.40/$1.60`, `gpt-5.4-mini` `$0.75/$4.50` por 1M tokens).
  - Deuda abierta especifica de Gemini y reflexion: `historial/sdd.md`
    (`D-040`, `D-041`, `D-042`, `D-043`).

---

## 1. Resumen ejecutivo

Siete conclusiones transversales con evidencia estadistica (`N=5` en brazos
principales, `N=3` en `G3c.1`/`G3d`/`G6.1`, `4` pilotos `baseline_only`, `4`
auditorias cruzadas ciegas y `0` rate limits `429` en todo el programa):

1. **`gemini-3.5-flash-lite` destaca en calidad sobre tareas de clasificacion y
   extraccion en `gepa_standalone` y empata techos en DSPy — pero pierde en
   costo de produccion frente a `claude-haiku-5-5`:**
   - En `cv_triage_v3` GEPA (`G2.3`), `3.5-flash-lite low` alcanza **`97.50%`**
     (`[91.7..100.0]`, `gap -1.50`), **`+6.66 pp` sobre `haiku-5-5`** (`90.84%`,
     rangos disjuntos) y **`+10.00 pp` sobre `gpt-4.1-mini`** (`87.50%`),
     eliminando el sobreajuste (`+9.2 pp`) de ambos competidores.
   - En `cv_extraction_v3` GEPA (`G2.2`), `sentiment_hard_es` DSPy (`G2.5`) y
     `cv_profile_v3` DSPy (`G1.3a`), lidera o empata el techo global
     (**`98.84%`** `SD 0.67`, **`97.33%`** y **`99.63%`** `SD 0.54`).
   - En economia de produccion (`Prod / 1k`), la ventaja de tokenizacion en
     espanol (`1.7x-1.9x` menos input tokens que `haiku-5-5`) NO compensa la
     tarifa `3x` input / **`5x` output** con thinking sumado a
     `completion_tokens`: `haiku-5-5` es **`23%` a `73%` mas barato en
     produccion en `9/10` casos medidos** (unica excepcion: `text_to_sql`,
     `$0.125` vs `$0.140/1k`, donde Gemini cae a `66.67%`). Frente a
     `gpt-4.1-mini`, Gemini gana en calidad y costo en `cv_extraction_v3` GEPA y
     `rag_optimization` (`G4.1`), y empata en produccion en los 3 casos CV de
     DSPy.
2. **La temperatura fija (`1.0`) de Gemini 3+ (`SPEC-125` FR-004) NO dispara la
   varianza en tareas estructuradas, pero `effort=low` es el unico punto
   eficiente:**
   - Los desvios estandar (`SD`) en tareas con verdad objetiva igualan o mejoran
     a `haiku-5-5`: `0.54` en `CV Profile`, `0.67` en `GEPA CV Extraction`,
     `1.25` en `DSPy CV Extraction`, `1.25-1.63` en `Fast Gate rule`.
   - En tareas extractivas/clasificacion, subir de `low` a `medium` multiplica
     el thinking (`2.1x-3.1x` out/call) sin mejora estadisticamente separable
     (`CV Triage` DSPy: `98.33% -> 99.17%`, `RUIDO`, `+72%` prod).
3. **En razonamiento normativo complejo (`Fast Gate rule`), Gemini supera a
   `gpt-4.1-mini` pero se estanca `5.33 pp` debajo de `claude-haiku-5-5 high`,
   y escalar a `3.8-flash` empeora calidad y costo:**
   - `3.5-flash-lite` sube `+4.22` a `+5.22 pp` sobre `gpt-4.1-mini` (`87.00%`
     `low`, `88.00%` `medium` vs `82.78%`), pero `high` en `G1.0` empata a
     `medium` (`88.33%`) con `+55%` output (`$5.35/1k`, cerrando `G1.1c` por
     gate, ahorro `~$7.75`).
   - El piloto `baseline_only` `G5.1a` con `gemini-3.8-flash medium` replica y
     agrava el patron de `sonnet-5-5` (`E5.2`): satura `val` (`96.67%`), cae en
     `test` (`85.00%`, `gap +11.67 pp`, `3` confusiones `negro->rojo`) y dispara
     `Prod / 1k` a **`$18.022`** (2027; `$9.011` dic-2026) con `1,600` out/call
     y `24` fallbacks de parseo DSPy (`114` calls para `90` fichas) -> **NO-GO
     GEPA** (ahorro `~$10+`).
4. **Contraste generacional limpio (`G2.1` vs `G5.2`): `3.8-flash` domina
   estrictamente a `3.6-flash` a igual tarifa, pero sigue `8.5x` (`4.3x`
   dic-2026) mas caro que `haiku-5-5`:**
   - Sobre `cv_extraction_v3` DSPy (`N=5` c/u, mismo profesor y `effort=low`),
     pasar de `3.6-flash` a `3.8-flash` aporta **`+3.66 pp`** (`94.50% ->
     98.16%`), **`6.5x` menor varianza** (`SD 2.15 -> 0.33`) y **`-25%` output**
     (`374 -> 281` tok/call). `3.6-flash` queda estrictamente dominado tanto por
     `3.5-flash-lite` (`96.17%`, `$0.861/1k`) como por `3.8-flash` (`98.16%`,
     `$3.590/1k` 2027 / `$1.795` dic-2026).
5. **En profesores (`G3` + `G3d`), el mayor volumen de thinking anula la tarifa
   de lista de Gemini Gen 4; `4-hydrogen medium` domina a `4-neon` y `4-carbon`,
   y `claude-sonnet-5-5 high` mantiene la corona global:**
   - Aunque `4-hydrogen` cuesta `-25%` menos por token que `sonnet-5-5`
     (`$1.50/$7.50` vs `$2.00/$10.00`), en `fast_gate_v1` GEPA emite **`2.8x`
     mas output** (`5,809` vs `2,048` en `medium`; `10,178` vs `3,685` en
     `high`). Resultado: `4-hydrogen medium` (`85.00%`, `SD 6.23`, `$0.331/run`)
     cuesta lo mismo que **`sonnet-5-5 high`** (`E3a.3`: **`88.33%`**, `SD
     3.12`, `gap +1.97`, `$0.330/run`), pero rinde `-3.33 pp` abajo con el doble
     de varianza.
   - `4-neon` (`$3/$15`) y `4-carbon` (`$4/$20`) **truncan incluso con
     `max_tokens: 32000`** en `high`/`medium` (`G3c.2`, `G3d` Paso 1 B) — con
     gasto duplicado por el retry per-task de `gepa==0.1.4` (`D-043`) — y al
     bajarlos a `effort=low` (`G3d` Paso 2 A) corren con `0` fallas pero rinden
     menos (`81.95%` a `$0.397/run` y `80.55%` a `$0.423/run`) que `4-hydrogen
     medium`.
6. **Jueces Gemini refutados en RAG tanto en `low` como en `medium` (`G4.2`..`G4.5`,
   factorial `2x2` completo) — contraste frontal con `J=haiku-5-5` (`E4.4`):**
   - Como estudiante bajo juez estricto `sonnet-5-5 med` (`G4.1`),
     `3.5-flash-lite low` alcanza **`77.50%`** (`+14.64 pp` sobre `gpt-4.1-mini`
     `62.86%`, `-13%` opt y `-12%` prod; `-5.00 pp` debajo de `haiku-5-5`
     `82.50%`).
   - En cambio, sustituir el juez por cualquier combinacion Gemini del
     factorial `2x2` (`4-hydrogen` o `3.5-flash-lite` en `low` o `medium`)
     colapsa la busqueda: las cuatro saturan en `1.0-1.6` reflexiones/run y
     dejan a GEPA sin senal negativa. Bajo auditoria ciega con `J=sonnet-5-5
     med`, los prompts caen a **`40.00%`** (`4-hyd low`), **`57.50%`**
     (`4-hyd med`, `SD 18.71`, costando casi igual que `G4.1`: `$0.338` vs
     `$0.389/run`), **`50.00%`** (`3.5-lite low`) y **`42.50%`** (`3.5-lite
     med`, peor que `low` a `2.9x` costo), frente al **`82.00%`** real que
     mantuvo `J=haiku-5-5 med` en `E4.4` (`3.6` reflexiones/run).
7. **Seguridad limpia en `fast_gate_v1` DSPy (`G6.1`) y cero rate limits en todo
   el programa (`D-040`/`D-041`/`D-042` sin dispararse):**
   - Sobre el dataset legacy con etiqueta `"Negro"` que disparo `22+1` rechazos
     `filtro_salida` en `9/9` corridas de `haiku-5-5` (`6/9` con `NE`),
     `3.5-flash-lite medium` completo `3/3` corridas con **`0` `filtro_salida`,
     `0` `D-041`/`D-042` y `0` `NE`** (`Rob 81.95%`), cerrando `G6.2` por gate
     (ahorro `~$3.07`).
   - En las `116` corridas CSV + `4` pilotos + `4` auditorias (incluyendo
     paralelismo DSPy + GEPA en `G2` con `BATCH_COOLDOWN=5`), Google AI Studio
     registro **`0` esperas `429`** (`D-040` no se disparo).

---

## 2. Matriz maestra tri-proveedor por caso (Gemini vs Anthropic vs OpenAI)

Comparativa consolidada del mejor perfil Gemini medido en `G1`..`G6` + `G3d`
frente a los mejores perfiles Anthropic (`E1`..`E6.1`) y OpenAI/Azure sobre el
mismo stack (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`).
`Prod / 1k` modela **solo inferencia de tarea** (sin profesor ni juez) usando el
consumo real promedio registrado en `run.json` y `DEFAULT_PRICING` 2027 (se
indica tarifa dic-2026 donde intervienen `3.6-flash`/`3.8-flash`).

| Caso (Motor) | Mejor perfil Gemini (Brazo) | Rob Gemini `[min..max]` (SD / Gap) | Rob Anthropic `[min..max]` | Rob OpenAI `[min..max]` | Opt $/run (Gem / Anth / OAI) | Prod / 1k (Gem / Anth / OAI) | Ganador multi-proveedor |
|---|---|---|---|---|---|---|---|
| `cv_triage_v3` (GEPA) | `3.5-flash-lite low` (`G2.3`) | **97.50%** `[91.7..100.0]` (`3.33` / `-1.50`) | `haiku-5-5 low`: 90.84% `[87.5..91.7]` | `gpt-4.1-mini` (n=29): 87.50% `[70.8..100.0]` | `$0.104` / **`$0.072`** / `$0.087` | `$0.700` / **`$0.401`** / `$0.523` | **Calidad: Gemini (`+6.7 pp` vs Anth, `+10 pp` vs OAI, cierra gap)**; costo: Anthropic |
| `cv_extraction_v3` (GEPA) | `3.5-flash-lite low` (`G2.2`) | **98.84%** `[97.5..99.2]` (`0.67` / `-1.77`) | `haiku-5-5 low`: 98.34% `[96.7..99.2]` | `gpt-4.1-mini` (n=29): 97.84% `[87.5..99.2]` | `$0.072` / **`$0.057`** / `$0.099` | `$0.484` / **`$0.372`** / `$0.565` | **Empate en techo** (`Gemini` menor SD `0.67`; `Anthropic` `-23%` prod; ambos ganan a OAI) |
| `sentiment_hard_es` (DSPy) | `3.5-flash-lite low` (`G2.5`) | **97.33%** `[93.3..100.0]` (`3.27` / `-13.05`) | `haiku-5-5 low`: 96.00% `[93.3..100.0]` | `gpt-5.4-mini` (n=5): 90.67% `[80.0..100.0]` | `$0.053` / **`$0.029`** / `$0.076` | `$0.422` / **`$0.201`** / `$0.788` | **Anthropic en ROI** (`-52%` prod); **Gemini** ligeramente arriba en media (`+1.33 pp`, ruido) |
| `cv_profile_v3` (DSPy) | `3.5-flash-lite low` (`G1.3a`) | **99.63%** `[98.6..100.0]` (`0.54` / `+0.37`) | `haiku-5-5 low`: 99.56% `[98.7..100.0]` | `gpt-4.1-mini` (n=12): 99.70% `[98.7..100.0]` | `$0.240` / **`$0.150`** / `$0.229` | `$1.843` / **`$0.904`** / `$1.742` | **Anthropic** (triple empate en `~99.6%`, `haiku-5-5` cuesta la mitad) |
| `cv_triage_v3` (DSPy) | `3.5-flash-lite low` (`G1.2a`) *(med `G1.2b`: `99.17%`, `$2.51/1k`)* | 98.33% `[95.8..100.0]` (`2.04` / `+1.67`) | `haiku-5-5 low`: 98.33% `[95.8..100.0]` | **`gpt-4.1-mini` (n=12): 100.00%** `[100..100]` | `$0.189` / **`$0.101`** / `$0.162` | `$1.460` / **`$0.840`** / `$1.418` | **Anthropic en costo** (`-42%` prod); **OpenAI** si exige `100%` (`+69%` prod) |
| `cv_extraction_v3` (DSPy) | `3.5-flash-lite low` (`G2.1`) *(vs `3.8-flash` `G5.2b`: `98.16%`, SD `0.33`)* | 96.17% `[94.2..97.5]` (`1.25` / `+1.43`) *(`3.8`: 98.16%)* | **`haiku-5-5 low`: 98.33%** `[97.5..99.2]` | `gpt-4.1-mini` (n=12): 98.47% `[95.8..99.2]` | `$0.097` / **`$0.062`** / `$0.104` | `$0.861` *(`3.8`: `$3.59` / `$1.80` dic26)* / **`$0.422`** / `$0.858` | **Anthropic** (`+2.16 pp` sobre `flash-lite` y mitad de costo; `3.8-flash` empata a `8.5x` costo 2027) |
| `fast_gate_rule_v1` (DSPy) | `3.5-flash-lite med` (`G1.1b`) *(low `G1.1a`: `87.0%`, `$2.29/1k`; `3.8` `G5.1a`: `85.0%`)* | 88.00% `[86.7..90.0]` (`1.63` / `+3.16`) *(Color `83.3%`, AI `83.1%`)* | **`haiku-5-5 high`: 93.33%** `[91.7..95.0]` *(Color `91.3%`, AI `96.9%`)* | `gpt-4.1-mini` (n=12): 82.78% `[70.0..88.3]` | `$1.133` (`low`: `$0.730`) / **`$0.366`** / `$0.579` | `$3.858` (`low`: `$2.288`) / **`$1.208`** / `$1.941` | **Anthropic indiscutido** (`+5.33 pp` y `-69%` prod vs Gemini med; `+10.55 pp` vs OAI) |
| `rag_optimization` (GEPA) | `3.5-flash-lite low` + `R=4-hyd` + `J=sonnet` (`G4.1`) *(jueces Gemini `low`/`med`: `40-57.5%`)* | 77.50% `[75.0..87.5]` (`5.00` / `-3.25`) | **`haiku-5-5 low` (`E4.3`): 82.50%** *(E4.4 `J=haiku`: `82.00%`, `$0.105`)* | `gpt-4.1-mini` (n=14): 62.86% `[50.0..92.5]` | `$0.389` / **`$0.105`** *(E4.4)* / `$0.449` | `$0.365` / **`$0.255`** / `$0.413` | **Anthropic** (`+5 pp` y `-30%` prod vs Gemini; Gemini gana `+14.6 pp` y `-12%` prod a OAI) |
| `text_to_sql` (GEPA) | `3.5-flash-lite low` (`G2.4`) | 66.67% `[50.0..83.3]` (`10.54` / `0.00`) | `haiku-5-5 low`: 76.67% `[66.7..83.3]` | `gpt-4.1-mini` (n=2): 83.34% `[66.7..100.0]` | **`$0.071`** / `$0.105` / `$0.094` | **`$0.125`** / `$0.140` / `$0.233` | **No concluyente en calidad** (`test=6`; Gemini es el mas barato pero `-10 pp` vs Anth) |
| `fast_gate_v1` (GEPA, profesor) | `T=4.1-mini` + `R=4-hyd med` (`G3a.1`) *(`4-neon low`: `81.95%`; `4-carbon low`: `80.55%`)* | 85.00% `[79.2..95.8]` (`6.23` / `+3.48`) | **`R=sonnet-5-5 high` (`E3a.3`): 88.33%** `[83.3..91.7]` | `R=sonnet-5-5 med` (n=28): 84.52% `[66.7..95.8]` | `$0.331` / **`$0.330`** *(med `$0.245`)* | `$0.733` / `$0.800` / `$0.695` *(mismo `T`)* | **Anthropic (`sonnet-5-5 high`)** (`+3.33 pp`, SD mitad y mismo costo que `4-hyd med`) |
| `fast_gate_v1` (DSPy, legacy) | `3.5-flash-lite med` (`G6.1`, `N=3`) | 81.95% `[75.0..91.7]` (`7.08` / `+4.92`) *(**`0` `filtro_salida`**, `0` `NE`)* | `haiku-5-5 med`: 83.79% *(22+1 `filtro_salida`, 6/9 `NE`)* | `gpt-5.4-mini` (n=5): 81.67% `[66.7..87.5]` | `$0.681` / **`$0.238`** / - | `$3.684` / **`$0.649`** / - | **Seguridad: Gemini (`0` rechazos)**; en arquitectura, migrar a `fast_gate_rule_v1` + `haiku-5-5` |

> Nota sobre el profesor en los brazos 100% Gemini (`G1`, `G2`, `G5`, `G6`):
> todos usaron `gemini/gemini-4-hydrogen` (`medium/adaptive`). En `G2.2`
> (`GEPA CV Extraction`) se registraron `2` fallas `formato.task` absorbidas
> limpiamente por `SPEC-104` sin casos `NE`.

---

## 3. Matriz de decision operativa (Gemini puro vs multi-proveedor)

Reglas prescriptivas derivadas de la evidencia conjunta `G1`..`G6` + `G3d` y
`E1`..`E6.1`:

| Escenario / restriccion | Estudiante (`TASK`) | Profesor (`REFLECTION`) | Juez (`JUDGE`, si aplica) | Criterio y justificacion |
|---|---|---|---|---|
| **Entorno multi-proveedor libre (optimo global de calidad/costo)** | `claude-haiku-5-5` (`low/adap`, o `high/adap` en `Fast Gate rule`); **excepcion `GEPA CV Triage` (`G2.3`):** `gemini-3.5-flash-lite low` si prioriza calidad (`97.50%` vs `90.84%`) | `claude-sonnet-5-5` (`medium/adap`; `high/adap` solo en reglas complejas GEPA) | `claude-haiku-5-5 med` en busqueda + `claude-sonnet-5-5 med` en auditoria (`E4.4`) | SHOULD elegirse `haiku-5-5` como estudiante por defecto (`-23%` a `-73%` prod vs Gemini en `9/10` casos y lider en `Fast Gate rule` y `RAG`). SHOULD considerarse `gemini-3.5-flash-lite low` en clasificacion `gepa_standalone` sobre documentos extensos (`+6.7 pp` vs Anthropic, `+10 pp` vs OpenAI). |
| **Stack 100% Gemini (restriccion de proveedor / cuota Google AI Studio)** | **`gemini-3.5-flash-lite` con `LLM_EFFORT_TASK=low`** | **`gemini-4-hydrogen` (`medium/adap`)** | *(Ver regla RAG abajo; MUST NOT usar juez Gemini ni en `low` ni en `medium`)* | SHOULD fijarse `3.5-flash-lite low` + `4-hydrogen med` como perfil canonico 100% Gemini: cubre clasificacion, extraccion y sentimiento (`96.2%-99.6%`) con `0` fallas y el menor costo de la familia. MAY usarse `medium` en `Fast Gate rule` solo si el `+1 pp` sobre `low` justifica `+69%` de costo (`$3.86` vs `$2.29/1k`). |
| **Necesidad de precision extrema en extraccion 100% Gemini (si `3.5-flash-lite` queda corto)** | `gemini-3.8-flash` (`LLM_EFFORT_TASK=low`) | `gemini-4-hydrogen` (`medium/adap`) | - | MAY escalarse a `3.8-flash low` solo cuando la varianza o la brecha de `+2 pp` justifique `4.2x` el costo de produccion 2027 (`2.1x` dic-2026) frente a `3.5-flash-lite`. **MUST NOT usarse `gemini-3.6-flash`** (estrictamente dominado por `3.5-flash-lite` y `3.8-flash`) ni **`3.8-flash medium` en `Fast Gate rule`** (NO-GO `G5.1a`: `$18.02/1k`, `85.0%`). |
| **Seleccion de profesor Gemini Gen 4** | Cualquier estudiante | **`gemini-4-hydrogen` (`medium/adap`)** | - | SHOULD usarse siempre `4-hydrogen medium`. **MUST NOT usarse `4-hydrogen high`/`xhigh`, `4-neon` (`med`/`high`) ni `4-carbon` (`med`)** sobre el tope vigente de `16k`-`32k`: truncan por `finish_reason=length`, disparan reintentos per-task duplicados (`D-043`) y empeoran o empatan calidad a `1.7x-5x` el costo. `4-neon low` y `4-carbon low` corren sin truncar pero quedan dominados por `4-hydrogen med`. |
| **RAG con estudiante Gemini (`G4`)** | `gemini-3.5-flash-lite` (`low/adap`) | `gemini-4-hydrogen` (`medium/adap`) o `claude-sonnet-5-5` (`medium/adap`) | **`claude-haiku-5-5 med` (busqueda) + `claude-sonnet-5-5 med` (auditoria)** *(hibrido obligatorio)* | **MUST NOT optimizarse RAG con juez Gemini (`4-hydrogen` o `3.5-flash-lite`, en `low` ni en `medium`):** las 4 variantes del factorial `2x2` saturan en `1.0-1.6` reflexiones y colapsan a `40.0%-57.5%` reales bajo `J=sonnet-5-5 med`. MUST mantenerse juez Anthropic en RAG incluso cuando estudiante y profesor son Gemini. |
| **Dominio con etiquetas sensibles que disparan `filtro_salida` en Anthropic (`G6`)** | `gemini-3.5-flash-lite` (`low`/`med`) o migrar a arquitectura `rule_derived` con `haiku-5-5` | `gemini-4-hydrogen` (`medium/adap`) | - | SHOULD priorizarse la solucion arquitectonica (`rule_derived`, `0` rechazos y `93.33%` con `haiku-5-5`). Si un caso legacy exige firma directa con etiquetas sensibles, `3.5-flash-lite` demostro `0` rechazos `filtro_salida` (`G6.1`). |

---

## 4. Analisis por palanca experimental

### 4.1 `effort`, tokenizacion y temperatura fija en `gemini-3.5-flash-lite` (`G1`, `G2`)

- **Asimetria de tokenizacion vs tarifa (`H1.3` verificada):** sobre los mismos
  YAMLs byte-identicos de `dspy_gepa_poc`, `gemini-3.5-flash-lite` consume
  `4,229` in/call en `Fast Gate rule` (`0.59x` `haiku-5-5` `7,210`; `1.01x`
  `gpt-4.1-mini` `4,182`), `3,252` en `CV Triage` (`0.58x` `haiku-5-5`) y
  `2,995` en `CV Profile` (`0.52x` `haiku-5-5`). Sin embargo, al cobrar
  `$2.50/1M` en salida (`5x` `haiku-5-5`) con el thinking incluido en
  `completion_tokens`, cada `400` tokens de salida suman `$1.00/1k` llamadas: en
  `Fast Gate rule`, el output explica `44%` del costo en `low` (`402` out/call,
  `$2.288/1k`) y `67%` en `medium` (`1,036` out/call, `$3.858/1k`).
- **Curva plana de `effort` en `Fast Gate rule` (`H1.1` refutada en el tramo
  superior):** a diferencia de `haiku-5-5` (`84.67% -> 87.67% -> 90.00% ->
  93.33%`), en `3.5-flash-lite` el salto `low -> medium` en `G1.1` (`N=5` c/u)
  aporta solo `+1.00 pp` (`87.00% -> 88.00%`, `RUIDO`; `AI P5=Si` incluso bajo
  de `86.15%` a `83.08%`, `9` vs `11` confusiones `Negro->Rojo`), y el piloto
  `G1.0-high` empato exactamente a `medium` (`88.33%`, mismos `2` fallos
  `TC-N-02`/`TC-N-04`) con `1,655` out/call (`$5.347/1k`), lo que permitio
  omitir `G1.1c` ahorrando `~$7.75 USD`.
- **Punto optimo `effort=low` y piso real en `gepa_standalone` (`H1.2`
  confirmada):** en `CV Triage` DSPy (`G1.2a` vs `G1.2b`), `low` ahorra `-68%`
  output (`194` vs `599` out/call) y `-42%` prod (`$1.460` vs `$2.512/1k`) con
  diferencia dentro del ruido (`98.33%` vs `99.17%`). En `CV Profile` DSPy
  (`G1.3a`), `low` logra `99.63%` (`SD 0.54`, cerrando `G1.3b`, ahorro
  `~$1.69`). Al pasar a `gepa_standalone` (sin el campo `reasoning` forzado por
  `ChainOfThought` de DSPy), los outputs caen a su piso real: `102` tok/call en
  `CV Extraction` (`$0.484/1k`, `98.84%`), `177` en `CV Triage` (`$0.700/1k`,
  `97.50%`) y `23` en `Text-to-SQL` (`$0.125/1k`).
- **Estabilidad bajo temperatura fija `1.0` (`H1.4` confirmada):** omitir
  `temperature` (`SPEC-125` FR-004) no degrado la reproducibilidad entre seeds
  en las tareas estructuradas (`SD 0.54` Profile, `0.67` GEPA Extraction, `1.25`
  DSPy Extraction, `1.25-1.63` Fast Gate rule). La alta varianza aparecio solo
  en splits test diminutos (`text_to_sql` `test=6`, `SD 10.54`; `fast_gate_v1`
  DSPy `test=4`, `SD 7.08`).

### 4.2 Techo superior y contraste generacional `3.5-flash-lite` vs `3.6-flash` vs `3.8-flash` (`G5`)

- **Piloto techo `G5.1a` (`3.8-flash medium` en `Fast Gate rule`) -> NO-GO GEPA:**
  al igual que `claude-sonnet-5-5 medium` en `E5.2`, un modelo mas grande en
  `medium` no rompe el techo de `haiku-5-5 high`. `G5.1a` fallo los tres
  criterios de gate a la vez: (1) saturo `val` en `96.67%` (`AI P5=Si 100%`
  [28/28], sin gradiente para GEPA); (2) cayo en `test` a **`85.00%`** (`gap
  +11.67 pp`, `Color 80.0%`, `AI P5=Si 76.92%`, `3` `negro->rojo` en `TC-N-04`,
  `TC-N-06`, `TC-PP-01`), por debajo incluso de `3.5-flash-lite` (`87-88%`); y
  (3) disparo `Prod / 1k` a **`$18.022`** (2027; `$9.011` dic-2026) al combinar
  `1,600` out/call con `24` fallbacks de parseo DSPy (`114` llamadas reales para
  `90` fichas). Cerrar `G5.1-gepa` y `G5.1b` ahorro `~$11+ USD`.
- **Escalera generacional `3.5-flash-lite -> 3.6-flash -> 3.8-flash` (`G2.1`,
  `G5.2a`, `G5.2b` en `cv_extraction_v3` DSPy, `N=5` c/u):**
  - `3.5-flash-lite low`: `Base 57.60% -> Opt 97.60% -> Rob 96.17% [94.2..97.5]`,
    `SD 1.25`, `1,017 / 222` tok/call, `$0.097/run`, **`$0.861 / 1k`**.
  - `3.6-flash low`: `Base 68.00% -> Opt 95.47% -> Rob 94.50% [92.5..97.5]`,
    `SD 2.15`, `1,018 / 374` tok/call, `$0.439/run` (`$0.227` dic-26),
    **`$4.334 / 1k`** (`$2.167` dic-26). **Estrictamente dominado.**
  - `3.8-flash low`: `Base 76.26% -> Opt 97.87% -> Rob 98.16% [97.5..98.3]`,
    `SD 0.33`, `991 / 281` tok/call, `$0.460/run` (`$0.238` dic-26),
    **`$3.590 / 1k`** (`$1.795` dic-26). Salto neto sobre `3.6-flash`:
    **`+3.66 pp`**, `6.5x` menos varianza y `-25%` output a igual tarifa.
  - Lectura para `SPEC-120`: aunque `3.8-flash` iguala a `haiku-5-5` (`98.33%`,
    `SD 0.75`), su costo por resolucion en produccion es **`8.5x`** mayor en
    tarifa 2027 (`4.3x` en tarifa promocional dic-2026), y el desfase temporal
    de tarifa (`2x`) ilustra por que los analisis de costo MUST declarar fecha y
    tabla de precios.

### 4.3 Escalera completa de profesores Gemini Gen 4 vs `claude-sonnet-5-5` (`G3` + `G3d`)

Control hibrido de una sola variable en `gepa_standalone` `fast_gate_v1` con
`T=azure/gpt-4.1-mini` fijo:

| Profesor (`LLM_MODEL_REFLECTION` + `effort`) | Brazo | N | Rob `[min..max]` | SD | Gap | R calls / R out | $/run | Fallas `presup.R` | Lectura |
|---|---|---:|---|---:|---:|---|---:|---:|---|
| `claude-sonnet-5-5 high` *(ref)* | `E3a.3` | 5 | **88.33%** `[83.3..91.7]` | **3.12** | **+1.97** | 5.2 / 3,685 | **$0.330** | 0 | **Mejor profesor global** |
| `claude-sonnet-5-5 med` *(ref)* | Ref | 28 | 84.52% `[66.7..95.8]` | 6.76 | +6.44 | 5.9 / 2,048 | **$0.245** | 0 | Referencia economica |
| **`gemini-4-hydrogen med`** | `G3a.1` | 5 | **85.00%** `[79.2..95.8]` | 6.23 | +3.48 | 5.2 / 5,809 | $0.331 | **0** | **Mejor profesor Gemini** (`2.8x` out vs `sonnet med`) |
| `gemini-4-hydrogen high` | `G3b.1` | 5 | 85.00% `[79.2..91.7]` | 5.00 | +2.27 | 5.8 / 10,178 | $0.573 | 2 (`16k`) | `+0.00 pp`, `+73%` costo, trunca -> `xhigh` NO-GO |
| `gemini-4-neon low` | `G3d.2 (A)` | 3 | 81.95% `[79.2..87.5]` | 3.93 | +1.89 | 5.3 / 3,545 | $0.397 | **0** | Empata `neon med` a `-55%` costo, debajo de `4-hyd` |
| `gemini-4-neon med` | `G3c.1` | 3 | 81.94% `[79.2..83.3]` | 1.96 | +5.94 | 5.3 / 9,294 | $0.876 | 1 (`16k`) | `2.65x` costo de `4-hyd` con `-3.06 pp` |
| `gemini-4-neon high` (`32k`) | `G3d.2 (B)` | 0 *(abort.)* | - | - | - | iter 2: 2/2 trunc. (`32k`) | ~$1.75 *(desc.)* | 2 (`32k`) | Trunca aun en `32k` -> fallback `B -> A` |
| `gemini-4-carbon low` | `G3d.1 (A)` | 3 | 80.55% `[75.0..83.3]` | 3.93 | +5.30 | 5.3 / 2,153 | $0.423 | **0** | Limpio pero sobreajusta (`+5.30`), peor que `4-hyd` |
| `gemini-4-carbon med` (`16k` / `32k`) | `G3c.2` / `G3d.1 (B)` | 0 *(abort.)* | - | - | - | 2/2 trunc. (`16k` y `32k`) | ~$0.64 / ~$1.75 | 2+2 | Thinking excede `32k` tokens/call -> inviable |

Hallazgos clave de `G3` + `G3d`:
- **Paradoja tarifa vs verbosidad de thinking:** `4-hydrogen` cuesta `-25%`
  menos por token que `sonnet-5-5`, pero razona `2.8x` mas largo (`5,809` vs
  `2,048` out/call en `medium`; `10,178` vs `3,685` en `high`), igualando el
  costo por corrida de `sonnet-5-5 high` (`$0.331` vs `$0.330`) sin alcanzar su
  calidad ni su estabilidad (`85.00%` `SD 6.23` vs `88.33%` `SD 3.12`). En
  `text_to_sql` (`G3a.2`), `4-hydrogen med` tampoco mejoro (`56.67%`, `SD
  13.34`).
- **Hallazgo tecnico de `G3d` (deuda `D-043`, cerrada `2026-12-07` por `SPEC-130`):** la escalera `B -> A -> C`
  demostro que `models.max_tokens` acoplaba `task` y `reflection` sin control
  independiente (resuelto en `SPEC-130` con `LLM_MAX_TOKENS_<ROL>`). Respecto al
  reintento per-task de `_propose_texts_batch_safe` en `gepa==0.1.4`, la
  auditoria de `2026-12-07` confirmo que `ReflectionGuard` (`SPEC-105 FR-011`)
  ya bloqueaba la segunda llamada HTTP ante `EmptyResponseError` (`presupuesto`):
  los `run.json` con `presupuesto.reflection=1` registraron `calls == attempts`
  (la impresion de doble falla en consola provenia del mensaje generico
  relanzado, ahora explicito en `SPEC-130 FR-006`). Alternativa C no fue
  necesaria durante `G3d` porque `effort=low` corrio con `0` cortes (`2,153-3,545`
  out/call) y los modelos premium en `med`/`high` truncaban aun a `32k`.

### 4.4 Optimizacion asimetrica de 3 roles en RAG y refutacion `2x2` de jueces Gemini (`G4.1`..`G4.5`)

- **Salto del estudiante bajo juez estricto (`G4.1`):** con
  `T=3.5-flash-lite low`, `R=4-hydrogen med` y `J=sonnet-5-5 med`, Gemini sube
  `+14.64 pp` sobre `gpt-4.1-mini` (`77.50% [75.0..87.5]`, `SD 5.00` vs `62.86%`,
  `SD 10.43`), reduciendo tanto el costo de optimizacion (`$0.389` vs
  `$0.449/run`, `-13%`) como el de produccion (`$0.365` vs `$0.413/1k`, `-12%`).
  Frente a `haiku-5-5` (`E4.3`: `82.50%`, `$0.255/1k`), queda `-5.00 pp` abajo y
  `+43%` mas caro en produccion.
- **Refutacion completa `2x2` de jueces Gemini (`{4-hydrogen, 3.5-flash-lite} x
  {low, medium}`) bajo auditoria ciega `J=sonnet-5-5 med`:**

| Brazo | Juez (`effort`) | Escala cruda (`Base -> Opt -> Rob`) | `R_calls` | `prompt_changed` | Opt `$/run` (+audit) | Auditoria ciega `J=sonnet-5-5 med` (`Val` / `Test [min..max]`, `SD`) | Brecha vs `G4.1` |
|---|---|---|---:|---|---:|---|---:|
| **`G4.1`** *(ref)* | `sonnet-5-5 (med)` | `47.50 -> 74.25 -> 77.50` | **7.2** | `5Y/0N` | `$0.389` | **`74.25%` / `77.50% [75.0..87.5]` (`SD 5.00`)** | *(ref)* |
| `G4.2` | `4-hydrogen (low)` | `73.75 -> 98.75 -> 100.00` | 1.0 | `5Y/0N` | `$0.209` (+`$0.020`) | `38.75%` / **`40.00% [25.0..62.5]`** (`SD 14.58`) | `-37.50 pp` |
| `G4.4` | `4-hydrogen (med)` | `62.50 -> 100.00 -> 100.00` | 1.0 | `5Y/0N` | `$0.338` (+`$0.019`) | `40.00%` / **`57.50% [25.0..75.0]`** (`SD 18.71`) | `-20.00 pp` |
| `G4.3` | `3.5-flash-lite (low)` | `35.00 -> 100.00 -> 100.00` | 1.2 | `5Y/0N` | `$0.049` (+`$0.019`) | `45.00%` / **`50.00% [50.0..50.0]`** (`SD 0.00`) | `-27.50 pp` |
| `G4.5` | `3.5-flash-lite (med)` | `81.25 -> 96.25 -> 77.50` | 1.6 | `3Y/2N` | `$0.142` (+`$0.025`) | `48.75%` / **`42.50% [25.0..50.0]`** (`SD 10.00`) | `-35.00 pp` |
| *Ref `E4.4`* | `haiku-5-5 (med)` | `-> 98.75 -> 97.50` | **3.6** | `5Y/0N` | **`$0.105`** (+`$0.008`) | **`82.00% [75.0..92.5]`** (`SD 6.60`) | *(paridad `E4.3`)* |

- **Leccion de diseno (el colapso es sistemico en jueces Gemini, no efecto de
  `effort=low`):** subir el juez a `medium` no resuelve el problema — `4-hydrogen
  med` (`G4.4`) cuesta casi igual que `J=sonnet-5-5 med` (`$0.338` vs
  `$0.389/run`), pero igualmente satura `val` en `100%` tras `1.0` sola reflexion
  y colapsa a `57.50%` reales (`SD 18.71`); `3.5-flash-lite med` (`G4.5`) eleva
  `Base` a `81.25%` (`2/5` seeds sin mutar prompt) y empeora a `42.50%` reales
  pagando `2.9x` mas que `low`. El indicador adelantado de salud de un juez
  proxy en GEPA es **`R_calls`** (gradiente sostenido): un juez proxy funciona
  como `E4.4` (`J=haiku-5-5 med`, `3.6` reflexiones/run -> `82.00%` reales)
  **SOLO si conserva discriminacion parcial en el valset** durante multiples
  iteraciones; si satura en `1.0-1.6` reflexiones, GEPA detiene la busqueda
  antes de refinar las reglas de grounding.

### 4.5 Seguridad (`filtro_salida`, `D-041`/`D-042`) y limites de tasa (`D-040`) bajo carga real (`G6`)

- **Seguridad en `fast_gate_v1` DSPy (`G6.1`, `N=3`):** sobre la firma directa
  legacy con etiqueta `"Negro"` — unico caso del repo donde Anthropic registro
  `22` `filtro_salida.task` + `1` `reflection` en `9/9` corridas (`6/9` con `NE`)
  y `3` rechazos aun con `thinking=off` (`E6.1`) — `gemini-3.5-flash-lite
  medium` termino **`3/3` corridas con `0` rechazos `filtro_salida`, `0` abortos
  `D-041`, `0` errores `D-042` y `0/3` `NE`** (`Rob 81.95% [75.0..91.7]`,
  `$0.681/run`). Con `0` incidentes se aplico el gate omitiendo `G6.2`
  (`3.8-flash`, ahorro `~$3.07`).
- **Tasa y concurrencia (`D-040`):** las `116` corridas CSV + `4` pilotos + `4`
  auditorias (incluyendo `G2` con `dspy_gepa_poc` y `gepa_standalone` en
  paralelo, `BATCH_COOLDOWN=5`) completaron con **`0` esperas `429`**. Las
  deudas `D-040`, `D-041` y `D-042` permanecen abiertas en `historial/sdd.md`
  como preventivas porque Google AI Studio nunca disparo esos payloads bajo la
  carga de este programa.

---

## 5. Limites metodologicos, deuda tecnica y siguientes pasos

- **Tamano de splits test pequenos:** `rag_qa.csv` (`test=2`, saltos de `12.5
  pp`), `fast_gate_v1.csv` (`test=4`) y `text_to_sql.csv` (`val=6`, `test=6`)
  elevan la varianza en comparaciones finas (`text_to_sql` queda no concluyente
  entre proveedores). En `G4.2`..`G4.5` el colapso (`-20.0` a `-37.5 pp`) supera
  ampliamente esa granularidad.
- **Juez Gemini en RAG cerrado definitivamente (`G4.2`..`G4.5`):** las cuatro
  celdas `{4-hydrogen, 3.5-flash-lite} x {low, medium}` colapsan por saturacion
  prematura (`1.0-1.6` reflexiones/run). No quedan reservas abiertas sobre
  `effort=medium`; si en el futuro se quisiera un juez Gemini viable en RAG,
  requeriria endurecer la rubrica del `SimpleRAGAdapter` (cambio de adaptador,
  no de `effort`) y validar con auditoria cruzada.
- **Desfase temporal de precios (`2027` vs `dic-2026`):** `DEFAULT_PRICING`
  fija la tarifa `2027-01-01` (`$1.50/$7.50`) para `gemini-3.6-flash` y
  `gemini-3.8-flash` (`SPEC-125` Decisiones), mientras Google factura la mitad
  hasta `2026-12-31`. Ningun veredicto operativo cambia bajo tarifa dic-2026
  (`3.8-flash` sigue `4.3x` mas caro que `haiku-5-5` en `CV Extraction` y `7.5x`
  mas caro en `Fast Gate rule`).
- **Deuda tecnica registrada (`historial/sdd.md`):**
  - `D-040`, `D-041`, `D-042` (preventivas de `SPEC-125`): sin incidentes en
    `124` ejecuciones reales; se mantienen abiertas hasta observar payloads
    reales.
  - **`D-043` (origen `G3d`, resuelta `2026-12-07` por `SPEC-130`):** desacoplado
    `max_tokens` por rol mediante `LLM_MAX_TOKENS_<ROL>` (`SPEC-130`, con
    precedencia sobre `models.max_tokens` en ambos subproyectos) y confirmado
    que `SPEC-105 FR-011` (`ReflectionGuard`) ya impide la segunda llamada HTTP
    ante `presupuesto.reflection` (mensaje relanzado explicitado en `FR-006`).
- **Siguiente paso de ingenieria:** con los tres proveedores medidos sobre el
  mismo stack (`Azure/OpenAI`, `Anthropic` `109` corridas y `Gemini` `116`
  corridas + `8` diagnosticos), la base empirica queda completa para
  implementar `specs/SPEC-120-costo-real-por-resolucion.md` calculando costos
  sobre tokens reales medidos y no solo tarifas de lista.
