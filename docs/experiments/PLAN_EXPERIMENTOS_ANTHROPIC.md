# Plan de experimentos — Mejoras con modelos exclusivos de Anthropic

> **AVISO (2026-12-16) — resultados de RAG invalidos (`D-045`, `historial/sdd.md`):** el estudiante
> no recibia el contexto y el juez no recibia la respuesta ideal. MUST NOT usarse para decidir:
> `E3a.4` y `E4.1`..`E4.4`.
> Los numeros se conservan como registro historico.

Programa experimental para explorar mejoras de calidad, estabilidad y costo real
usando exclusivamente modelos `anthropic/` (en tarea, reflexion y juez), en ambos
subproyectos (`dspy_gepa_poc` y `gepa_standalone`).

> **Alcance SSOT:** este documento es el plan operativo y registro de trazabilidad
> por brazo (`Run IDs`, diseno, hipotesis y tablas crudas). La sintesis ejecutiva
> transversal, la comparativa de costos de optimizacion vs produccion y la matriz
> de decision consolidada viven en `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`.

Estado: Programa 100% completado (`E1`, `E2`, `E3a`, `E4.1`..`E4.4`, `E5.1`..`E5.3`, `E6.1`: 109 corridas + 2 auditorias = `$26.91 USD` + Extension `E5.4` del `2026-12-08`: 8 evaluaciones `baseline` = `$3.18 USD`; acumulado `$30.09 USD`; `D-039b` cerrada); `E3b`, `E5.2`/`E5.4` GEPA y `E6.2`/`E6.3` cerrados por gate
Fecha base de datos: 2026-12-08 (incluye E1..E6.1 del 2026-12-03 + Extension E5.4 del 2026-12-08 en Fast Gate `rule_zs_predict_v1` / `rule_v1`)
Referencias SSOT:
- Analisis consolidado, matriz de decision y costos de produccion (`E1` a `E6.1`): `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`
- Matriz de soporte, `effort`, `thinking` y restricciones: `specs/SPEC-103-proveedor-anthropic.md` y `docs/configuracion/LLM_CONFIG.md`
- Roles intercambiables y regla de proveedor ancla: `specs/SPEC-106-roles-intercambiables.md`
- Comparabilidad por modelo, `effort`, `thinking` y librerias: `docs/PROTOCOLO_N_SEEDS.md` (`SPEC-100`, `SPEC-111`)
- Precios vigentes por modelo: `shared/analysis/roi_calculator.py` (`DEFAULT_PRICING`)
- Hallazgos previos y techos de tarea: `docs/LECCIONES_APRENDIDAS.md`

---

## 1. Contexto y motivacion (evidencia al 2026-11-30)

El programa nace de cuatro observaciones verificadas sobre las corridas reales del
27 al 30 de noviembre de 2026 (librerias `dspy==3.5.0`, `gepa==0.1.4`,
`litellm==1.108.5`, `openai==3.57.0`):

1. **Ruptura del techo de Fast Gate con `claude-haiku-5-5`:** en
   `flujo_intents_fast_gate_rule_v1` (configs identicos salvo
   `rate_limit_retries: 30`), `claude-haiku-5-5` (`effort=medium`,
   `thinking=adaptive`, `n=8`) alcanzo **90.00%** de robustez combinada
   (gap val-test `+0.62 pp`), **87.08%** en color test y **90.38%** en
   `alto_impacto` (`P5=Si`), frente a **82.78%** / **76.94%** / **75.00%** de
   `azure/gpt-4.1-mini` (`n=12`, 2026-11-30) y ~80-82% historico de
   `gpt-5-mini`/`gpt-5.4-mini`. En 5/8 corridas de Haiku el prompt no cambio
   (`prompt_changed=no`): el salto viene del estudiante + thinking adaptativo.
2. **Densidad de tokens de `claude-haiku-5-5` (nota historica corregida `2026-12-06`):**
   al iniciar el programa el `30/11`, `DEFAULT_PRICING` tenia cargada por error
   la tarifa de `gpt-4o-mini` (`$0.15/$0.60`) para `gpt-4.1-mini` en lugar de
   su tarifa oficial (`$0.40/$1.60`), lo que hacia parecer que `haiku-5-5`
   (`$0.10/$0.50`) costaba `+33% a +96%` mas por corrida. Los dos factores de
   volumen medidos siguen siendo reales: (a) **1.84x** mas input tokens en
   espanol (mismo config byte-identico en `CV Triage v3`: `5,549` vs `3,019`
   tokens/call) y (b) **2.4x a 5.9x** mas output tokens por el thinking
   adaptativo (`768` vs `131` en `CV Triage v3`, `745` vs `308` en
   `CV Profile v3`, `523` vs `168` en `Fast Gate rule`). Sin embargo, con la
   tarifa oficial de `gpt-4.1-mini` (`$0.40/$1.60`), `haiku-5-5` resulta **mas
   barato en produccion en los 8 casos medidos (`-23%` a `-51%`) y en
   optimizacion en `7/8`**. Ademas, en `CV Triage v3`, el thinking adaptativo
   en `medium` bajo la robustez de `100.0%` (`gpt-4.1-mini`) a `95.83%`.
3. **Rechazos `filtro_salida` en `Fast Gate v1 (DSPy)`:** `claude-haiku-5-5`
   acumulo `22` fallas `filtro_salida.task` y `1` `filtro_salida.reflection` en
   9/9 corridas (dejando casos `NE` en val en 6/9), frente a `0` en
   `flujo_intents_fast_gate_rule_v1`.
4. **Cobertura incompleta de palancas Anthropic:** el 100% de los lotes Claude del
   27-30/11 uso solo `effort=medium, thinking=adaptive`; `gepa_standalone` tiene
   `0` corridas de estudiante Anthropic en casos v3 / Fast Gate / RAG / Text-to-SQL;
   y en `RAG Optimization` el juez `claude-sonnet-5-5` absorbe ~63% del costo
   (`$0.26` de `$0.413/run`) y evalua mucho mas estricto que `gpt-4o`.

---

## 2. Reglas comunes de ejecucion (antes de lanzar cualquier caso)

- **Una sola variable por brazo (MUST):** cada brazo cambia exactamente un factor
  respecto de su referencia (`thinking`, `effort`, modelo de tarea, modelo de
  profesor o configuracion de juez). Los YAML no se modifican entre brazos.
- **Tamano de lote (SHOULD):** `N=5` seeds por brazo via
  `python -m shared.utils.seed_protocol` (excepto diagnosticos piloto explicitos).
  Un punto aislado (`N=1`) no permite concluir.
- **Comparabilidad garantizada (`SPEC-100`, `SPEC-106`, `SPEC-111`):** los lotes
  se comparan por terna de modelos + `(effort, thinking)` efectivos en `run.json`
  + versiones de librerias (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`).
- **Configuracion de credenciales para Anthropic puro (MUST, `SPEC-106` FR-003):**
  el proveedor de `LLM_MODEL_TASK` es el proveedor ancla que hereda `LLM_API_KEY`.
  Si el `.env` vigente del subproyecto tiene la clave de Azure en `LLM_API_KEY`
  (configuracion hibrida del 30/11), sobreescribir solo `LLM_MODEL_TASK=anthropic/...`
  enviaria la clave de Azure a Anthropic (error 401). Antes de lanzar un lote
  Anthropic puro, MUST hacerse una de dos opciones:
  1. Configurar el `.env` del subproyecto en modo Anthropic puro
     (`LLM_API_KEY=<clave_anthropic>`, `LLM_API_BASE=` vacio,
     `LLM_MODEL_TASK=anthropic/...`, `LLM_MODEL_REFLECTION=anthropic/...`), o
  2. Exportar en la sesion de ejecucion tanto `LLM_API_KEY_TASK` como
     `LLM_API_KEY_REFLECTION` (y `LLM_API_KEY_JUDGE` en RAG) con la clave de
     Anthropic, junto con los `LLM_MODEL_*`, `LLM_EFFORT_*` y `LLM_THINKING_*`.
- **Verificacion sin gasto antes de lanzar (SHOULD):** validar el objetivo activo
  con `python -m shared.utils.seed_triage --list` (muestra terna + `effort`/`thinking`
  efectivos y cuantas filas comparables existen) antes de iniciar cada tanda.
- **Control de tasa (`SPEC-115`):** ante salida `75` (`EX_TEMPFAIL`),
  `seed_protocol` detiene el lote sin desperdiciar seeds; se MAY fijar
  `BATCH_COOLDOWN=5` si aparecen 429 en rafaga.
- **Registro obligatorio:** tras cada brazo ejecutado, completar su fila en las
  tablas de resultados de este documento con los numeros reales del CSV y
  `run.json`, manteniendo trazabilidad por rango de fechas y `Run ID`.

---

## 3. Mapa general de experimentos propuestos (`E1` a `E6`)

| ID | Experimento | Palanca Anthropic principal | Motores / Casos | Corridas est. | Costo est. USD | Dependencia | Estado |
|---|---|---|---|---:|---:|---|---|
| **E1** | Barrido de `thinking` y `effort` en `claude-haiku-5-5` | `LLM_THINKING_TASK` (`off`), `LLM_EFFORT_TASK` (`low`, `high`) | DSPy: `fast_gate_rule_v1`, `cv_triage_v3`, `cv_profile_v3` | 35 (7 brazos x N=5) | $7.33 real (est. $6.67) | Ninguna (arranque) | **Completado (2026-12-01)** |
| **E2** | Benchmark 100% Anthropic en `gepa_standalone` y huecos DSPy | Estudiante `haiku-5-5` (`low/adaptive` de E1) + profesor `sonnet-5-5` | GEPA: `cv_extraction_v3`, `cv_triage_v3`, `text_to_sql`; DSPy: `cv_extraction_v3`, `sentiment_hard_es` | 25 (5 casos x N=5) | $1.63 real (est. $1.80-$2.40) | E1 completado (`low/adaptive`) | **Completado (2026-12-01)** |
| **E3** | Profesor mas profundo (`sonnet-5-5` `high`/`xhigh`) | `LLM_EFFORT_REFLECTION=high` / `xhigh` en `sonnet-5-5` (tope confirmado) | GEPA: `text_to_sql`, `cv_triage_v3`, `fast_gate_v1`, `rag_optimization` | 20 (E3a: 4 casos x N=5) | $5.34 real (est. $5.50) | E2 (o sobre hibrido actual) | **E3a completado (2026-12-02); E3b omitido** |
| **E4** | Optimizacion asimetrica de 3 roles en `RAG Optimization` | `LLM_EFFORT_JUDGE=low` / `LLM_THINKING_JUDGE=off` + estudiante `haiku-5-5` + juez `haiku-5-5` (`E4.4`) | GEPA: `rag_optimization` | 16 ejecutadas (`E4.1`, `E4.2` N=1 post-fix, `E4.3`, `E4.4`) | $5.37 real (+$0.13 calibracion cruzada `E4.4`) | Ninguna | **Completado (`E4.1`..`E4.4` + cierre `D-039b`, 2026-12-03)** |
| **E5** | Techo superior con `sonnet-5-5` estudiante + Fast Gate descompuesto + contraste `haiku-4-5` | `sonnet-5-5` tarea (`medium`); `haiku-5-5 high` descompuesto; `haiku-4-5` vs `haiku-5-5` | DSPy: `fast_gate_descompuesto_v1`, `fast_gate_rule_v1`, `cv_extraction_v3` | 10 ejecutadas (`E5.1` + `E5.3`) + 1 piloto `baseline_only` (`E5.2`, NO-GO GEPA) | $6.36 real ($3.13 `E5.1` + $1.65 `E5.2` + $1.57 `E5.3`) | E1 | **Completado (2026-12-03; `E5.2` cerrado NO-GO)** |
| **E6** | Diagnostico de `filtro_salida` en `Fast Gate v1 (DSPy)` | `haiku-5-5 (off)`, `sonnet-5-5`, `sonnet-4-6` | DSPy: `fast_gate_v1` | 3 ejecutadas (`E6.1`); `E6.2`/`E6.3` condicionales (6) | $0.74 real (`E6.1`); est. ~$4.20-$5.10 (`E6.2`) + ~$5.70 (`E6.3`) | Ninguna | **E6.1 completado (2026-12-03); E6.2/E6.3 descartables por arquitectura** |

---

## 4. Exploracion detallada del Experimento 1 (`E1`): Barrido de `thinking` y `effort` en `claude-haiku-5-5`

### 4.1 Objetivo y preguntas a responder

Resolver dos preguntas abiertas de maximo retorno antes de lanzar el resto de la
matriz Anthropic (`E2` a `E5`):

1. **En razonamiento de dominio con precedencia (`flujo_intents_fast_gate_rule_v1`):**
   el salto de `claude-haiku-5-5` de ~82% a **90.00%** (y **90.38%** en
   `alto_impacto P5=Si`), proviene del modelo base o del `thinking=adaptive`?
   Se puede mantener ~90% bajando costo con `effort=low`, o subir aun mas con
   `effort=high`?
2. **En tareas extractivas y de clasificacion con techo (`CV Triage v3`, `CV Profile v3`):**
   apagar el thinking (`LLM_THINKING_TASK=off`) o bajar a `effort=low`, recorta
   las `2.4x-5.9x` de tokens de salida para hacer a `haiku-5-5` mas barato (o
   competitivo) que `gpt-4.1-mini` sin perder robustez, y recupera el `100%` en
   `CV Triage v3`?

### 4.2 Hipotesis falsables (definidas antes de lanzar)

- **H1.1 (causalidad del thinking en Fast Gate):** en `flujo_intents_fast_gate_rule_v1`,
  `haiku-5-5` con `thinking=off` (`E1.1a`) caera de forma distinguible en `Rob` y
  en `alto_impacto (P5=Si)` respecto de `medium/adaptive` (`90.00%` / `90.38%`).
  - *Si H1.1 se confirma:* el thinking adaptativo es el mecanismo que rompio el
    techo de Fast Gate; el siguiente foco es optimizar el nivel de `effort`
    (`low` vs `medium` vs `high`).
  - *Si H1.1 se refuta (`thinking=off` mantiene ~89-90%):* la ganancia es del
    modelo base `haiku-5-5`, y apagar thinking da el mismo resultado por ~17%
    menos costo y menor latencia.
- **H1.2 (punto optimo `effort=low` en Fast Gate):** `E1.1b` (`effort=low`,
  `thinking=adaptive`) mantendra `Rob` dentro del rango de `medium/adaptive`
  (`~88-91%`, veredicto `RUIDO` en calidad) reduciendo el costo por corrida desde
  `$0.306` hacia `~$0.26-$0.27` y bajando tokens de salida >= 35%.
- **H1.3 (sobre-razonamiento y costo en CVs):** en `CV Triage v3`, `thinking=off`
  (`E1.2a`) reducira los output tokens por llamada >= 60% (de `~768` hacia
  `<300`), bajara el costo por corrida de `$0.119` a `~$0.085-$0.090` y subira
  la robustez desde `95.83%` hacia `98-100%` (reduciendo el gap val-test de
  `+4.17 pp` a `<= 2 pp`). En `CV Profile v3`, `E1.3a`/`E1.3b` conservaran
  `Rob >= 99.0%` bajando el costo desde `$0.150` hacia `~$0.12-$0.13`.

### 4.3 Variables controladas vs variable independiente

| Dimension | Valor fijo en todo E1 | Nota |
|---|---|---|
| Subproyecto / motor | `dspy_gepa_poc` (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`) | Igual a las referencias del 29-30/11 |
| Estudiante (`LLM_MODEL_TASK`) | `anthropic/claude-haiku-5-5` | Fijo en todos los brazos nuevos |
| Profesor (`LLM_MODEL_REFLECTION`) | `anthropic/claude-sonnet-5-5` | Fijo en todos los brazos nuevos |
| Parametros del profesor | `effort=medium`, `thinking=adaptive` (defaults, sin variables `*_REFLECTION`) | Identico a las referencias |
| YAMLs y datasets | Sin ningun cambio de config ni de datos | `flujo_intents_fast_gate_rule_v1.yaml` ya tiene `rate_limit_retries: 30` (sin efecto en 0-429) |
| **Variable independiente** | **Solo `LLM_THINKING_TASK` o solo `LLM_EFFORT_TASK`** | Un unico cambio por brazo respecto a la referencia `medium/adaptive` |

Verificacion contra la matriz de `SPEC-103` (`shared/llm/config.py`):
- `claude-haiku-5-5` con `LLM_THINKING_TASK=off` y `LLM_EFFORT_TASK` sin definir:
  envia `output_config={"effort": "medium"}` y `thinking={"type": "disabled"}`;
  `max_tokens` queda en `4000` (no se eleva a `16000`); `run.json` registra
  `effort="medium", thinking="off"`. Valido (`medium <= high`).
- `claude-haiku-5-5` con `LLM_EFFORT_TASK=low` y `LLM_THINKING_TASK` sin definir:
  envia `output_config={"effort": "low"}` sin campo `thinking` (razonamiento
  adaptativo activo); `max_tokens` se eleva a `16000`; `run.json` registra
  `effort="low", thinking="adaptive"`.
- `claude-haiku-5-5` con `LLM_EFFORT_TASK=high` y `LLM_THINKING_TASK` sin definir:
  envia `output_config={"effort": "high"}` con razonamiento adaptativo activo;
  `max_tokens` se eleva a `16000`; `run.json` registra
  `effort="high", thinking="adaptive"`.

### 4.4 Referencias previas ya medidas (base de comparacion de E1)

Todas las filas fueron corridas entre `2026-11-27` y `2026-11-30` con el mismo
stack de librerias (`dspy==3.5.0`, `gepa==0.1.4`) y profesor
`anthropic/claude-sonnet-5-5` (`medium/adaptive`):

| Caso (config YAML) | Referencia | N | Base | Opt | Rob [min..max] | SD | Gap | Tok task/call (in / out) | $/run |
|---|---|---:|---:|---:|---|---:|---:|---|---:|
| `flujo_intents_fast_gate_rule_v1.yaml` (val=60, test=30, k=8, budget=90) | `haiku-5-5` (`medium/adaptive`, 29/11) | 8 | 90.42 | 90.62 | **90.00** [81.67..96.67] | 4.33 | +0.62 | 7,210 / 523 | $0.3062 |
| `flujo_intents_fast_gate_rule_v1.yaml` | `gpt-4.1-mini` (hibrido, 30/11) | 12 | 87.29 | 89.03 | **82.78** [70.00..88.33] | 5.33 | +6.25 | 4,182 / 168 | $0.5788 |
| `dynamic_cv_triage_v3.yaml` (val=15, test=24, k=3, budget=60) | `haiku-5-5` (`medium/adaptive`, 29-30/11) | 9 | 100.00 | 100.00 | **95.83** [91.67..100.00] | 2.78 | +4.17 | 5,659 / 768 | $0.1190 |
| `dynamic_cv_triage_v3.yaml` | `gpt-4.1-mini` (hibrido, 27-30/11) | 12 | 100.00 | 100.00 | **100.00** [100.00..100.00] | 0.00 | +0.00 | 3,019 / 131 | $0.1616 |
| `dynamic_cv_profile_v3.yaml` (val=15, test=24, k=2, budget=50) | `haiku-5-5` (`medium/adaptive`, 29-30/11) | 9 | 93.77 | 99.45 | **99.44** [98.73..100.00] | 0.49 | +0.01 | 5,722 / 745 | $0.1503 |
| `dynamic_cv_profile_v3.yaml` | `gpt-4.1-mini` (hibrido, 27-30/11) | 12 | 94.65 | 99.91 | **99.70** [98.72..100.00] | 0.48 | +0.21 | 3,124 / 308 | $0.2292 |

Detalle adicional de referencia en `flujo_intents_fast_gate_rule_v1` (desde `predictions_test.csv`):
- `haiku-5-5` (`medium/adaptive`, `n=8`): color test **87.08%** `[76.7..96.7]`,
  `alto_impacto` (`P5=Si`) **90.38%** `[76.9..100.0]`, confusiones top `Rojo->Negro` (`10`), `Negro->Rojo` (`0` en top).
- `gpt-4.1-mini` (`n=12`): color test **76.94%** `[63.3..83.3]`,
  `alto_impacto` (`P5=Si`) **75.00%** `[53.8..84.6]`, confusiones top `Negro->Rojo` (`29`).

### 4.5 Diseno por tandas de E1 (con gate go/no-go)

Para acotar gasto y aprender rapido, E1 se divide en **Tanda 1A (piloto de alto
contraste)** y **Tanda 1B (expansion condicional)**:

| Brazo | Tanda | Config YAML | `LLM_EFFORT_TASK` | `LLM_THINKING_TASK` | Efectivo en `run.json` | N | Costo est./run | Subtotal est. | Que prueba |
|---|---|---|---|---|---|---:|---:|---:|---|
| **E1.1a** | **1A** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | *(unset -> medium)* | `off` | `medium / off` | 5 | ~$0.254 | ~$1.27 | H1.1: efecto de apagar thinking en Fast Gate |
| **E1.1b** | **1A** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | `low` | *(unset -> default)* | `low / adaptive` | 5 | ~$0.272 | ~$1.36 | H1.2: punto optimo calidad/costo en Fast Gate |
| **E1.2a** | **1A** | `dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml` | *(unset -> medium)* | `off` | `medium / off` | 5 | ~$0.088 | ~$0.44 | H1.3: recortar output 5.9x y eliminar sobre-razonamiento |
| *Subtotal 1A* | | | | | | **15** | | **~$3.07** | |
| **E1.1c** | **1B** | `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml` | `high` | *(unset -> default)* | `high / adaptive` | 5 | ~$0.366 | ~$1.83 | Techo de thinking en Fast Gate (si 1A confirma H1.1) |
| **E1.2b** | **1B** | `dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml` | `low` | *(unset -> default)* | `low / adaptive` | 5 | ~$0.099 | ~$0.50 | Punto intermedio en Triage (solo si E1.2a cae < 98%) |
| **E1.3a** | **1B** | `dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml` | *(unset -> medium)* | `off` | `medium / off` | 5 | ~$0.122 | ~$0.61 | Ahorro en extraccion multi-campo sin perder 99%+ |
| **E1.3b** | **1B** | `dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml` | `low` | *(unset -> default)* | `low / adaptive` | 5 | ~$0.132 | ~$0.66 | Punto intermedio en Profile (solo si E1.3a cae < 99%) |
| *Subtotal 1B* | | | | | | **20** | | **~$3.60** | |
| **Total E1** | | | | | | **35** | | **~$6.67** | |

**Regla de gate entre Tanda 1A y Tanda 1B (definida antes de lanzar):**
- Lanzar **E1.1c (`effort=high`)** solo si en 1A se observa tendencia monotona con
  el razonamiento (`Rob(off) < Rob(low) <= Rob(medium)` o `alto_impacto P5=Si`
  mejora claramente con thinking). Si `E1.1a (off)` ya empata ~90%, omitir `E1.1c`
  (ahorra ~$1.83).
- Lanzar **E1.2b (`effort=low`)** solo si `E1.2a (off)` degrada `CV Triage v3`
  por debajo de `98%` o deja `gap > 2 pp`. Si `E1.2a` alcanza `100%` estable,
  `thinking=off` gana directamente y `E1.2b` se omite.
- Lanzar **E1.3a (`off`)** si en 1A el recorte de costo de `thinking=off` se
  confirma; lanzar **E1.3b (`low`)** solo si `E1.3a` cae por debajo de `99.0%`.

### 4.6 Matriz de decision previa (como interpretar cada resultado de E1)

| Caso | Resultado observado tras la corrida | Interpretacion | Decision para E2-E5 y produccion |
|---|---|---|---|
| **E1.1** (`Fast Gate rule`) | `E1.1a (off) < 85%` y `E1.1b (low) >= 88%` | Confirma H1.1 y H1.2: el thinking adaptativo es decisivo y `low` basta | Adoptar `haiku-5-5 (low/adaptive)` como default en tareas de juicio; probar `E1.1c (high)` para medir techo |
| **E1.1** (`Fast Gate rule`) | `E1.1a (off) < 85%` y `E1.1b (low) < 87%` | Confirma H1.1, refuta H1.2: se necesita al menos `medium` | Mantener `medium/adaptive` y correr `E1.1c (high)` para ver si sigue subiendo |
| **E1.1** (`Fast Gate rule`) | `E1.1a (off) >= 88%` (solapa `medium` en Rob y `alto_impacto >= 88%`) | Refuta H1.1: la mejora viene del modelo base `haiku-5-5`, no del thinking | Adoptar `haiku-5-5 (thinking=off)` (menor costo y latencia); omitir `E1.1c` |
| **E1.1** (`Fast Gate rule`) | `E1.1c (high) > 93%` o `color >= 92%` sin sobreajuste (`gap <= 3`) | El razonamiento adicional sigue destrabando casos borde de `alto_impacto` | Comparar costo/beneficio contra `sonnet-5-5` en E5 |
| **E1.2** (`CV Triage v3`) | `E1.2a (off)` sube a `98-100%`, `gap <= 2`, costo `< $0.095` | Confirma H1.3: el thinking sobraba y danaba clasificacion determinista | Usar `thinking=off` en tareas de clasificacion/extraccion de E2 |
| **E1.2** (`CV Triage v3`) | `E1.2a (off) < 95%` | Apagar thinking quita capacidad de lectura en CVs largos ruidosos | Correr `E1.2b (low)` para buscar equilibrio |
| **E1.3** (`CV Profile v3`) | `E1.3a (off) >= 99.0%` con costo `<= $0.125` | Confirma que extraccion estructurada no necesita thinking | Fijar `thinking=off` para extraccion en E2 (`cv_extraction_v3`, `cv_profile_v3`) |

### 4.7 Comandos exactos de ejecucion para E1 (desde la raiz del repo)

> Prerrequisito: `.env` de `dspy_gepa_poc/` en modo Anthropic puro (o variables
> `LLM_API_KEY_TASK` y `LLM_API_KEY_REFLECTION` con la clave de Anthropic y
> `LLM_MODEL_TASK=anthropic/claude-haiku-5-5`,
> `LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5`).

```bash
# 0. Pre-vuelo sin gastar API: confirmar que los 3 YAML validan y ver objetivo efectivo
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml
python -m dspy_gepa_poc.scripts.dryrun_config --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml

# Verificar objetivo resuelto antes de cada brazo (ejemplo brazo E1.1a):
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_THINKING_TASK=off \
python -m shared.utils.seed_triage --list

# --- TANDA 1A (piloto, 15 corridas, ~$3.07 USD) ---

# Brazo E1.1a + E1.2a (thinking=off, effort=medium por default):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_THINKING_TASK=off \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml \
    --seeds 5

# Brazo E1.1b (effort=low, thinking=adaptive por default):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_EFFORT_TASK=low \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 5

# --- TANDA 1B (condicional al gate de 1A, hasta 20 corridas, ~$3.60 USD) ---

# Brazo E1.1c (effort=high, thinking=adaptive):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_EFFORT_TASK=high \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 5

# Brazo E1.3a (thinking=off en CV Profile v3):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_THINKING_TASK=off \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml \
    --seeds 5

# Brazos E1.2b / E1.3b (effort=low, solo si off degrada):
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5 \
LLM_EFFORT_TASK=low \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_triage_v3.yaml \
    --config dspy_gepa_poc/configs/dynamic_cv_profile_v3.yaml \
    --seeds 5
```

### 4.8 Registro de resultados de E1 (estado: completado 2026-12-01)

- **Decision ejecutada (2026-12-01):** se ejecuto **E1 completo** (`35/35`
  corridas, 7 brazos x `N=5`, 100% exit code `0`) entre `10:48` y `15:53` del
  `2026-12-01` bajo el mismo stack (`dspy=3.5.0`, `gepa=0.1.4`,
  `litellm=1.108.5`, `openai=3.57.0`) y profesor fijo
  `anthropic/claude-sonnet-5-5` (`effort=medium`, `thinking=adaptive` en 35/35).
- **Auditoria de integridad:** costo total real **`$7.3292 USD`** (estimado
  `$6.67`, desvio `+$0.66` / `+9.9%`), `0` fallas de API, `0` esperas por 429,
  `0` casos `NE`, `35/35` filas en
  `dspy_gepa_poc/results/experiments/metricas_optimizacion.csv`, `35/35`
  directorios en `dspy_gepa_poc/results/runs/` (`0` huerfanos), y
  `dspy_gepa_poc/.env` sin modificar.

#### E1 — Resultados agregados (CSV + `run.json`)

| Brazo | Caso | Perfil tarea (`effort / thinking`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | Tok/call (in / out) | $/run | Fallas / 429 | Veredicto vs `med/adap` (`SPEC-100`) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---|---|
| Ref | `fast_gate_rule_v1` | `medium / adaptive` (29/11) | medido | 8 | 90.42 | 90.62 | 90.00 [81.67..96.67] | 4.33 | +0.62 | 7,210 / 523 | $0.306 | 0 / 0 | *(referencia)* |
| **E1.1a** | `fast_gate_rule_v1` | `medium / off` (01/12) | **completado** | 5 | 89.17 | 90.67 | **84.67** [80.00..90.00] | 3.40 | +6.00 | 7,266 / 467 | $0.302 | 0 / 0 | `RUIDO + SOBREAJUSTE, ESTABILIZA` |
| **E1.1b** | `fast_gate_rule_v1` | `low / adaptive` (01/12) | **completado** | 5 | 89.00 | 91.67 | **87.67** [83.33..95.00] | 4.30 | +4.00 | 7,293 / 466 | $0.298 | 0 / 0 | `RUIDO + SOBREAJUSTE, ESTABILIZA` |
| **E1.1c** | `fast_gate_rule_v1` | `high / adaptive` (01/12) | **completado** | 5 | 92.16 | 93.67 | **93.33** [91.67..95.00] | 1.49 | +0.33 | 7,035 / 1,008 | $0.366 | 0 / 0 | `RUIDO + ESTABILIZA` (`MEJORA` disjunta vs `off` y `gpt-4.1-mini`) |
| Ref | `cv_triage_v3` | `medium / adaptive` (29-30/11) | medido | 9 | 100.00 | 100.00 | 95.83 [91.67..100.00] | 2.78 | +4.17 | 5,659 / 768 | $0.119 | 0 / 0 | *(referencia)* |
| **E1.2a** | `cv_triage_v3` | `medium / off` (01/12) | **completado** | 5 | 92.00 | 94.66 | **96.66** [95.83..100.00] | 1.67 | -2.00 | 5,587 / 431 | $0.093 | 0 / 0 | `RUIDO + ESTABILIZA` |
| **E1.2b** | `cv_triage_v3` | `low / adaptive` (01/12) | **completado** | 5 | 96.00 | 97.33 | **98.33** [95.83..100.00] | 2.04 | -1.00 | 5,614 / 557 | $0.101 | 0 / 0 | `RUIDO + ESTABILIZA` (3/5 en 100%) |
| Ref | `cv_profile_v3` | `medium / adaptive` (29-30/11) | medido | 9 | 93.77 | 99.45 | 99.44 [98.73..100.00] | 0.49 | +0.01 | 5,722 / 745 | $0.150 | 0 / 0 | *(referencia)* |
| **E1.3a** | `cv_profile_v3` | `medium / off` (01/12) | **completado** | 5 | 93.86 | 99.59 | **99.52** [99.14..100.00] | 0.28 | +0.07 | 5,773 / 626 | $0.157 | 0 / 0 | `RUIDO + ESTABILIZA` |
| **E1.3b** | `cv_profile_v3` | `low / adaptive` (01/12) | **completado** | 5 | 93.83 | 99.78 | **99.56** [98.67..100.00] | 0.56 | +0.22 | 5,759 / 657 | $0.150 | 0 / 0 | `RUIDO` (3/5 en 100%) |

> Nota sobre `CV Triage v3`: el YAML `dynamic_cv_triage_v3.yaml` no exporta
> `predictions_test.csv`, por lo que las metricas de `E1.2a`/`E1.2b` provienen
> del CSV consolidado y `run.json`.

#### E1.1 — Desglose especifico de `flujo_intents_fast_gate_rule_v1` (desde `predictions_test.csv`)

| Brazo | Perfil tarea | Color test avg [min..max] | `alto_impacto` (all) | `alto_impacto` (`P5=Si`) [min..max] | Confusiones `Negro->Rojo` | Confusiones `Rojo->Negro` | `prompt_changed` | Duracion avg |
|---|---|---|---:|---|---:|---:|---|---:|
| Ref (`gpt-4.1-mini`, n=12) | Azure (30/11) | 76.94% [63.3..83.3] | 88.61% | 75.00% [53.8..84.6] | 29 | 10 | 8Y / 4N | 467s |
| Ref (`haiku-5-5`, n=8) | `medium / adaptive` | 87.08% [76.7..96.7] | 92.92% | 90.38% [76.9..100.0] | 0 | 10 | 3Y / 5N | 589s |
| **E1.1a** (`haiku-5-5`, n=5) | `medium / off` | **81.33%** [76.7..86.7] | 88.67% | **76.92%** [69.2..84.6] | 0 | 15 | 3Y / 2N | 505s |
| **E1.1b** (`haiku-5-5`, n=5) | `low / adaptive` | **83.33%** [73.3..96.7] | 92.00% | **86.15%** [76.9..92.3] | 0 | 9 | 3Y / 2N | 715s |
| **E1.1c** (`haiku-5-5`, n=5) | `high / adaptive` | **91.33%** [90.0..93.3] | **95.33%** | **96.92%** [92.3..100.0] | 0 | **2** | **0Y / 5N** | 1,226s |

#### Trazabilidad por brazo (`Run ID` y ventana `2026-12-01`)

| Brazo | Ventana (`2026-12-01`) | Run IDs (orden de seed) | Subtotal USD |
|---|---|---|---:|
| **E1.1a** | `10:56:30` .. `11:30:45` | `1f2f7268`, `633e9d61`, `96f8127c`, `1ad0bf47`, `0e2f7f03` | $1.5080 |
| **E1.2a** | `11:35:08` .. `11:53:58` | `01aa4e22`, `eef6d1f6`, `ebdf7747`, `40e92c0a`, `3dc7d4af` | $0.4650 |
| **E1.3a** | `11:58:12` .. `12:18:22` | `8657df8e`, `0a84490c`, `a0ca95f4`, `54fa497b`, `d77ce82a` | $0.7846 |
| **E1.1b** | `12:34:24` .. `13:22:54` | `7933a31d`, `e877bf93`, `6a8118c3`, `7c86fcf5`, `25a42062` | $1.4892 |
| **E1.2b** | `13:27:02` .. `13:42:59` | `aee162d2`, `9ea03193`, `fab436df`, `e4bb974d`, `6a0590ff` | $0.5047 |
| **E1.3b** | `13:47:30` .. `14:09:05` | `b80a77e1`, `cd483479`, `ea927d55`, `9d4d0788`, `2464e90f` | $0.7492 |
| **E1.1c** | `14:30:02` .. `15:52:57` | `0a70ea7f`, `82bea481`, `0e21f2bb`, `ab080052`, `44430d18` | $1.8285 |
| **Total E1** | `10:48` .. `15:53` (35 corridas) | | **$7.3292** |

### 4.9 Conclusiones de E1 y perfiles recomendados para E2-E6

1. **Veredicto sobre las hipotesis pre-registradas:**
   - **H1.1 CONFIRMADA (causalidad del thinking adaptativo en Fast Gate):** la
     curva en `flujo_intents_fast_gate_rule_v1` es estrictamente monotona en
     todas las metricas (`off -> low -> medium -> high`):
     - `Rob`: `84.67% -> 87.67% -> 90.00% -> 93.33%` (`+8.66 pp` entre `off` y `high`, rangos disjuntos `[80.00..90.00]` vs `[91.67..95.00]`).
     - `Color test`: `81.33% -> 83.33% -> 87.08% -> 91.33%` (`+10.00 pp`, rangos disjuntos `[76.7..86.7]` vs `[90.0..93.3]`).
     - `alto_impacto (P5=Si)`: `76.92% -> 86.15% -> 90.38% -> 96.92%` (`+20.00 pp`, rangos disjuntos `[69.2..84.6]` vs `[92.3..100.0]`).
     - Confusiones `Rojo->Negro` por corrida: `3.0 -> 1.8 -> 1.25 -> 0.4`.
     - Con `thinking=off`, `haiku-5-5` cae al mismo nivel de `alto_impacto (P5=Si)`
       que `gpt-4.1-mini` (`76.92%` vs `75.00%`) y reproduce el mismo sobreajuste
       (`gap +6.00 pp` vs `+6.25 pp`). El salto de Fast Gate proviene del
       razonamiento adaptativo, no del modelo base sin thinking.
   - **H1.2 REFUTADA (`low/adaptive` no alcanza en Fast Gate):** `E1.1b` quedo en
     `Rob 87.67%` con `SOBREAJUSTE` (`gap +4.00 pp`) y ahorro apenas `-2.7%`
     (`$0.298` vs `$0.306`) y `-10.9%` en output tokens (`466` vs `523`).
   - **H1.3 PARCIALMENTE CONFIRMADA en `CV Triage v3` y REFUTADA en ahorro de
     costo en DSPy `CoT`:**
     - En `CV Triage v3`, `E1.2a (off)` bajo costo `-21.8%` (`$0.093`), elimino el
       sobreajuste (`gap +4.17 -> -2.00`) y recorto el rango a la mitad
       (`8.33 -> 4.17`), pero degrado `Base` (`100 -> 92%`) y quedo en `96.66%`.
       El punto optimo real resulto **`E1.2b (low/adaptive)`**: **`Rob 98.33%`**
       (3/5 seeds en `100%`, `gap -1.00 pp`, `-15.2%` costo `$0.101`, y el menor
       tiempo por corrida `232s`).
     - En `CV Profile v3`, los tres niveles empatan en calidad (`99.44% / 99.52% /
       99.56%`) y en costo (`$0.150 / $0.157 / $0.150`): `thinking=off` no redujo
       el costo (`+4.4%` por 2.0 llamadas de reflexion promedio frente a 1.7).

2. **Hallazgo clave sobre `effort=high` + GEPA en Fast Gate (`E1.1c`):**
   - `E1.1c` cumple el criterio superior de la matriz `4.6` (`Rob = 93.33% > 93%`,
     `gap = +0.33 pp <= 3`).
   - Ademas **comprimio la varianza 4.5x** frente a `medium/adaptive` (rango
     `3.33 pp` vs `15.00 pp`, `SD 1.49` vs `4.33`) y logro **`0Y/5N`** cambios
     de prompt: en las 5 seeds el prompt base con `k=8` few-shots alcanzo
     `92.5-95.0%` en validacion y GEPA descarto las mutaciones que degradaban
     valset, evitando el sobreajuste observado en `off` (`3Y/2N`, `gap +6.00`) y
     `low` (`3Y/2N`, `gap +4.00`).
   - En produccion (`SPEC-120`), una inferencia de `haiku-5-5` `high/adaptive`
     cuesta **`~$0.00121` por ficha** (`7,035` in + `1,008` out, ~$1.21 por 1,000
     fichas), solo `+$0.00023/ficha` sobre `medium/adaptive` (`$0.00098/ficha`)
     a cambio de `+4.25 pp` en color, `+6.54 pp` en `alto_impacto (P5=Si)` y
     estabilidad 4.5x mayor (con el trade-off de ~2x latencia por corrida).

3. **Hallazgo metodologico no previsto sobre DSPy `ChainOfThought` y costo:**
   - Apagar el thinking (`thinking=off`) en `dspy_gepa_poc` NO acerco los output
     tokens de `haiku-5-5` a los de `gpt-4.1-mini` (`431-626` vs `131-308`):
     `ChainOfThought` obliga a emitir un campo `reasoning` explicito extenso mas
     los campos estructurados, y los tokens de entrada en espanol (~`5,600-7,300`
     tok/call) representan `55-70%` del gasto total.
   - Consecuencia para `E2`: en `gepa_standalone` (donde NO hay campo `reasoning`
     de `ChainOfThought` forzado por DSPy), el contraste `low/adaptive` vs
     `thinking=off` SHOULD producir un ahorro relativo mayor y merece validarse
     directamente en `gepa_standalone`.

4. **Perfiles recomendados por tipo de tarea (insumo para `E2` a `E6`):**

| Tipo de tarea | Perfil `haiku-5-5` recomendado | Justificacion medida en E1 |
|---|---|---|
| Razonamiento de dominio con reglas/precedencia (`Fast Gate rule`, `Fast Gate descompuesto`) | **`high / adaptive`** (`LLM_EFFORT_TASK=high`) | `Rob 93.33%` (`SD 1.49`), `Color 91.33%`, `AI(P5=Si) 96.92%`, `gap +0.33`, `$0.366/run` (`~$0.00121/ficha`) |
| Clasificacion y extraccion estructurada en DSPy (`CV Triage v3`, `CV Profile v3`, `CV Extraction v3`, `Sentiment`) | **`low / adaptive`** (`LLM_EFFORT_TASK=low`) | Mejor equilibrio calidad/costo/latencia: `CV Triage 98.33%` (`$0.101`, `232s`, sin sobreajuste) y `CV Profile 99.56%` (`$0.150`) |
| Tareas sin `ChainOfThought` en `gepa_standalone` (`E2`) | Arrancar con **`low / adaptive`** (y opcionalmente medir `off` si el output sigue > 400 tok/call) | Evita degradacion de `off` vista en `CV Triage` mientras mantiene costo bajo |

5. **Siguientes experimentos priorizados tras E1:**
   - **Opcion A (`E2`, ~$1.80-$2.40):** correr el benchmark 100% Anthropic en
     `gepa_standalone` + huecos DSPy usando `haiku-5-5 (low/adaptive)`.
   - **Opcion B (`E5.1` + `E5.2`, ~$4-$7):** llevar el hallazgo `high/adaptive`
     a `flujo_intents_fast_gate_descompuesto_v1` (`E5.1`) y medir si
     `claude-sonnet-5-5` estudiante (`E5.2`) supera el nuevo techo de `93.33%` /
     `91.33%` color de `haiku-5-5 high/adaptive` (o si `haiku-5-5 high` ya gana
     por goleada en costo/resolucion `SPEC-120`).
   - **Opcion C (`E6`, ~$2.00-$3.50):** diagnosticar `filtro_salida` en
     `fast_gate_v1` (DSPy).

---

## 5. Catalogo de casos experimentales siguientes (`E2` a `E6`)

Cada caso queda especificado con su diseno, referencia conocida, criterio de
decision y bloque de resultados pendiente para activar tras `E1`.

### Experimento 2 (`E2`): Completar benchmark 100% Anthropic en `gepa_standalone` y huecos DSPy

- **Motivacion:** `gepa_standalone` tiene `0` corridas con estudiante Anthropic
  en casos reales (v3, SQL, RAG, Fast Gate), y `dspy_gepa_poc` tiene `0` corridas
  de `haiku-5-5` en `cv_extraction_v3` y `sentiment_hard_es`. Son precisamente
  los casos donde GEPA produce mayores deltas (`+20` a `+42 pp`).
- **Diseno:** `LLM_MODEL_TASK=anthropic/claude-haiku-5-5` con
  `LLM_EFFORT_TASK=low` (`low/adaptive`, ganador de `E1` para clasificacion y
  extraccion), `LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5`
  (`medium/adaptive`), `N=5` por caso:
  - `E2.1`: `dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml` (budget 40)
  - `E2.2`: `gepa_standalone/experiments/configs/cv_extraction_v3.yaml` (budget 40)
  - `E2.3`: `gepa_standalone/experiments/configs/cv_triage_v3.yaml` (budget 60)
  - `E2.4`: `gepa_standalone/experiments/configs/text_to_sql.yaml` (budget 80)
  - `E2.5`: `dspy_gepa_poc/configs/dynamic_sentiment_hard_es.yaml` (budget 30)
- **Referencia previa conocida (hibrido `gpt-4.1-mini` / `sonnet-5-5`, recalculada `2026-12-06` con `$0.40/$1.60`, o `gpt-5.4` donde falta):**
  - `DSPy CV Extraction v3`: `Rob 98.47%` (`sd 0.95`, `n=12`, `$0.104/run`)
  - `GEPA CV Extraction v3`: `Rob 97.84%` (`sd 2.10`, `n=29`, `$0.099/run`)
  - `GEPA CV Triage v3`: `Rob 87.50%` (`sd 7.58`, `gap +9.28`, `n=29`, `$0.087/run`)
  - `GEPA Text-to-SQL`: `Rob 83.34%` (`[66.7..100.0]`, `n=2`, `$0.094/run`; con `gpt-4o`: `56.67%`, `n=5`)
  - `DSPy Sentiment Hard ES`: `Rob 90.67%` con `gpt-5.4-mini / gpt-5.4` (`sd 6.80`, `n=5`, `$0.076/run`; sin corridas Claude)
- **Costo estimado:** `25` corridas, `~$1.80 - $2.40 USD`.
- **Criterio de exito:** paridad o mejora de robustez frente al hibrido en
  extraccion (`>= 97.5%`), reduccion del sobreajuste en `GEPA CV Triage v3`
  (`gap < 5 pp`), y confirmacion de `Rob >= 83%` con menor varianza en
  `Text-to-SQL` y `Sentiment Hard ES`.
- **Resultados (estado: completado 2026-12-01, 25/25 corridas en paralelo por subproyecto en 65 min, `BATCH_COOLDOWN=5`, costo real `$1.6279 USD`, `0` fallas, `0` rechazos `filtro_salida`, `0` esperas 429, `0` `NE`, `0` carpetas huerfanas, ambos `.env` sin modificar, `25/25` verificados `T=low/adaptive`, `R=medium/adaptive`):**

| Brazo | Motor / Caso | Perfil tarea | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | Tok/call (in / out) | $/run | Fallas / 429 | `prompt_changed` | Ref previa (hibrido / 5.4) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---|---|---|
| **E2.1** | `DSPy` / `cv_extraction_v3` | `haiku-5-5 (low/adaptive)` | **completado** | 5 | 67.73 | 98.67 | **98.33** [97.50..99.17] | 0.75 | +0.34 | 2,175 / 409 | **$0.062** | 0 / 0 | 5Y / 0N | `gpt-4.1-mini` (n=12): Rob 98.47, sd 0.95, $0.104 |
| **E2.2** | `GEPA` / `cv_extraction_v3` | `haiku-5-5 (low/adaptive)` | **completado** | 5 | 56.80 | 97.07 | **98.34** [96.67..99.17] | 1.05 | -1.27 | 1,708 / 403 | **$0.057** | 0 / 0 | 5Y / 0N | `gpt-4.1-mini` (n=29): Rob 97.84, sd 2.10, $0.099 |
| **E2.3** | `GEPA` / `cv_triage_v3` | `haiku-5-5 (low/adaptive)` | **completado** | 5 | 100.00 | 100.00 | **90.84** [87.50..91.67] | 1.67 | +9.16 | 1,464 / 512 | **$0.072** | 0 / 0 | **0Y / 5N** | `gpt-4.1-mini` (n=29): Rob 87.50, sd 7.58, gap +9.28, $0.087 |
| **E2.4** | `GEPA` / `text_to_sql` | `haiku-5-5 (low/adaptive)` | **completado** | 5 | 20.00 | 50.00 | **76.67** [66.67..83.33] | 8.16 | -26.67 | 1,080 / 63 | $0.105 | 0 / 0 | 5Y / 0N | `gpt-4.1-mini` (n=2): Rob 83.34 [66.7..100], $0.094 |
| **E2.5** | `DSPy` / `sentiment_hard_es` | `haiku-5-5 (low/adaptive)` | **completado** | 5 | 81.43 | 85.71 | **96.00** [93.33..100.00] | 3.27 | -10.29 | 1,009 / 200 | **$0.029** | 0 / 0 | 2Y / 3N | `gpt-5.4-mini/5.4` (n=5): Rob 90.67, sd 6.80, $0.076 |

- **Trazabilidad de E2 (`2026-12-01`, `17:18` .. `18:24`):**
  - `E2.1` (`17:22:12`..`17:36:38`, `$0.3074`): `5c55562b`, `302ee915`, `0124f1f3`, `ef063ddd`, `2d662e58`
  - `E2.2` (`17:23:00`..`17:38:39`, `$0.2874`): `72f1fefd`, `2e728062`, `ff22ad95`, `9730c12a`, `3f514040`
  - `E2.3` (`17:44:35`..`18:10:58`, `$0.3611`): `7a4ad228`, `9dc5dd60`, `1df3799a`, `911300c5`, `f8e65773`
  - `E2.4` (`18:13:16`..`18:24:07`, `$0.5251`): `4e43e413`, `4fc87fdf`, `5ff8b6b7`, `c07bdbfd`, `86bf53b0`
  - `E2.5` (`17:38:28`..`17:45:41`, `$0.1469`): `8e877b6b`, `b5e0b462`, `0680a4b5`, `0a16f56f`, `ba71821e`
- **Conclusiones de E2:**
  1. **Paralelismo por subproyecto validado sin friccion:** correr `dspy_gepa_poc` y `gepa_standalone` en simultaneo completo 25 corridas en `65 min` (`27 min` DSPy + `65 min` GEPA) con `0` 429s, `0` `filtro_salida` y `$1.63 USD` (por debajo de la estimacion `$1.80-$2.40`).
  2. **Extraccion de CVs (`E2.1` y `E2.2`) — paridad perfecta DSPy vs GEPA y mejora frente a `gpt-4.1-mini`:** ambos motores clavaron **`98.33%`/`98.34%`** de robustez con `5Y/0N` cambios de prompt (lift `+31` a `+41 pp`), recortando la varianza a la mitad (`SD 0.75` y `1.05` vs `0.95` y `2.10`; rango `2.50` vs `11.67` en GEPA). En ambos motores, `haiku-5-5 low/adaptive` resulto ademas **~40% mas barato de optimizar que `gpt-4.1-mini`** (`$0.062` vs `$0.104/run` en DSPy y `$0.0575` vs `$0.0991/run` en GEPA).
  3. **Analisis de sentimiento dificil (`E2.5`) — victoria amplia en calidad, estabilidad y costo:** `haiku-5-5 low/adaptive` alcanzo **`96.00%`** (2/5 en `100%`), superando a `gpt-5.4-mini / gpt-5.4` (`90.67%`) con rango 3x menor (`6.67` vs `20.00`) y **-61.5% menos costo** (`$0.0294` vs `$0.0763/run`).
  4. **Diagnostico en `GEPA cv_triage_v3` (`E2.3`):** supero a `gpt-4.1-mini` (`90.84%` vs `87.50%`) y colapso la varianza **7x en rango** (`4.17` vs `29.17`) y **4.5x en SD** (`1.67` vs `7.58`). El `gap +9.16 pp` NO es sobreajuste del optimizador: `Base` saturo `val=15` en `100.0%` (`0Y/5N`, `TECHO`), por lo que GEPA nunca vio errores en val para corregir los 2 casos borde del test (`22/24`). Frente a `DSPy E1.2b` (`98.33%` sobre los mismos 24 CVs), los `+7.5 pp` extra de DSPy provienen del `k=3` few-shot + `CoT`.
  5. **`GEPA text_to_sql` (`E2.4`) — unico caso con margen claro para `E3` / mayor `effort`:** promedia `76.67%` `[66.67..83.33]` (supera por `+20 pp` a `gpt-4o` `56.67%`, queda por debajo de los `83.34%` de `gpt-4.1-mini` n=2) con `5.8` llamadas de reflexion por corrida (`$0.105/run`, pero solo `63` output tok/call en tarea sin `CoT`). Queda como caso prioritario para probar profesor `sonnet-5-5 high/xhigh` (`E3`) o `haiku-5-5 medium/high`.

### Experimento 3 (`E3`): Potenciar al profesor (`LLM_EFFORT_REFLECTION=high/xhigh` en `claude-sonnet-5-5`)

- **Motivacion:** las llamadas de reflexion son pocas (`1-8` por corrida), por lo
  que subir la profundidad del profesor cuesta poco y puede reducir la alta
  varianza observada ayer en casos dificiles (`Text-to-SQL` rango `33.3`,
  `GEPA CV Triage v3` rango `29.2`, `GEPA Fast Gate v1` rango `29.2`,
  `RAG Optimization` rango `42.5`). Tope de acceso API confirmado el `2026-12-01`:
  `claude-sonnet-5-5` (familias `opus` y `fable` fuera de alcance).
- **Diseno:** fijar el estudiante (`haiku-5-5` del perfil ganador de `E1`, o
  `gpt-4.1-mini` si se mide solo efecto profesor contra las referencias `n=28-29`
  ya existentes) y variar unicamente `LLM_EFFORT_REFLECTION` en
  `anthropic/claude-sonnet-5-5` (`N=5` por caso):
  - Brazo `E3a`: `LLM_EFFORT_REFLECTION=high`.
  - Brazo `E3b` (condicional a mejora en `E3a`): `LLM_EFFORT_REFLECTION=xhigh`.
  - Casos: `gepa_standalone/experiments/configs/text_to_sql.yaml`,
    `cv_triage_v3.yaml`, `fast_gate_v1.yaml` y `rag_optimization.yaml` (fijando
    `LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5` con `LLM_EFFORT_JUDGE` fijo
    para no mover el juez en RAG).
- **Costo estimado:** `~$3.60 - $4.80 USD` por brazo completo (`20` corridas; o
  `~$1.50` acotado a `text_to_sql` + `cv_triage_v3` + `fast_gate_v1`).
- **Criterio de exito:** reduccion del rango / `SD` de robustez (`ESTABILIZA`) o
  cierre del gap val-test (`<= 3 pp`) sin aumento desproporcionado del costo por
  corrida.
- **Decision cerrada (2026-12-02):** se ejecuta **`E3a` completo hibrido**
  (`20` corridas secuenciales en `gepa_standalone`, `N=5` por caso,
  `LLM_MODEL_TASK=azure/gpt-4.1-mini`, `LLM_MODEL_REFLECTION=anthropic/claude-sonnet-5-5`
  con `LLM_EFFORT_REFLECTION=high`, y en RAG `LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5`
  fijado explicitamente en `LLM_EFFORT_JUDGE=medium` para aislar una sola
  variable frente a las referencias `n=2..29` ya medidas).
- **Resultados `E3a` (estado: completado `2026-12-02`, `20/20` corridas secuenciales en `1h 40m` (`09:35`..`11:15`), `BATCH_COOLDOWN=5`, costo real `$5.3385 USD` recalculado `2026-12-06` con `gpt-4.1-mini` a `$0.40/$1.60`, `0` fallas, `0` esperas 429, `0` `NE`, `0` carpetas huerfanas, `gepa_standalone/.env` sin modificar, `20/20` verificados `R=high/adaptive` y `5/5` RAG `J=medium/adaptive`):**

| Brazo | Caso (`gepa_standalone`) | Perfil (`T / R / J`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | R calls / R out | $/run | Fallas / 429 | Veredicto vs `R=med` (`SPEC-100`) | Ref previa (`R=medium/adaptive`) |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---:|---|---|---|
| **E3a.1** | `text_to_sql` | `gpt-4.1-mini / sonnet-5-5 high / -` | **completado** | 5 | 40.00 | 70.00 | **76.67** [50.00..100.00] | 17.00 | -6.67 | 5.4 / 1,580 | $0.125 | 0 / 0 | `RUIDO` (-6.67 pp, +34% $) | `n=2`: R 83.34 [66.67..100], sd 16.66, R_out 1,093, $0.094 |
| **E3a.2** | `cv_triage_v3` | `gpt-4.1-mini / sonnet-5-5 high / -` | **completado** | 5 | 78.67 | 98.67 | **87.50** [79.17..95.83] | 5.89 | +11.17 | 1.2 / 2,582 | $0.111 | 0 / 0 | `RUIDO + SOBREAJUSTE, ESTABILIZA` (0.00 pp, +28% $) | `n=29`: R 87.50 [70.83..100], sd 7.58, gap +9.28, $0.087 |
| **E3a.3** | `fast_gate_v1` | `gpt-4.1-mini / sonnet-5-5 high / -` | **completado** | 5 | 81.21 | 90.30 | **88.33** [83.33..91.67] | **3.12** | **+1.97** | 5.2 / 3,685 | $0.330 | 0 / 0 | `RUIDO + ESTABILIZA` (**+3.81 pp, SD -54%, cierra gap**) | `n=28`: R 84.52 [66.67..95.83], sd 6.76, gap +6.44, $0.245 |
| **E3a.4** | `rag_optimization` | `gpt-4.1-mini / sonnet-5-5 high / sonnet-5-5 med` | **completado** | 5 | 35.75 | 68.50 | **67.50** [50.00..87.50] | 12.75 | +1.00 | 8.2 / 1,865 | $0.502 | 0 / 0 | `RUIDO + ESTABILIZA` (+4.64 pp, Opt +8.68 pp, +12% $) | `n=14`: R 62.86 [50.00..92.50], sd 10.43, gap -3.04, $0.449 |

- **Trazabilidad de E3a (`2026-12-02`, `09:35` .. `11:15`, `prompt_changed=5Y/0N` en los 4 casos):**
  - `E3a.1` (`09:38:49`..`09:49:53`, `$0.6253`): `847d4458`, `fd21c488`, `d15ae739`, `cb5b0c97`, `d59e59f6`
  - `E3a.2` (`09:53:23`..`10:07:59`, `$0.5550`): `97c85170`, `683b7832`, `e82d96d3`, `515dcb0d`, `7320bd12`
  - `E3a.3` (`10:14:39`..`10:38:49`, `$1.6487`): `152b5f41`, `579a6ebe`, `ddb15491`, `c1e94500`, `9422e0a2`
  - `E3a.4` (`10:46:05`..`11:15:40`, `$2.5095`): `0cf51343`, `216bafb0`, `78ef6835`, `9353d36d`, `eb61c4cc`
- **Conclusiones de E3a y decision sobre `E3b` (`xhigh`):**
  1. **Efecto selectivo del profesor `sonnet-5-5 high`:** el beneficio depende de si el cuello de botella esta en redactar reglas complejas (`fast_gate_v1`, `rag_optimization`) o en el estudiante / tamano de test (`cv_triage_v3`, `text_to_sql`).
  2. **Victoria clara en `fast_gate_v1` (`E3a.3`):** cumple ambos criterios de exito — sube `Rob` `+3.81 pp` (`84.52% -> 88.33%`), reduce `SD` a menos de la mitad (`6.76 -> 3.12`, rango `3.5x` menor `29.16 -> 8.34`), y cierra el sobreajuste (`gap +6.44 -> +1.97 pp`) por `+$0.084/run`.
  3. **Mejora de media en `rag_optimization` (`E3a.4`):** sube `Opt` `+8.68 pp` (`59.82% -> 68.50%`) y `Rob` `+4.64 pp` (`62.86% -> 67.50%`) por solo `+$0.053/run` (`+11.8%`), pero mantiene varianza alta (`SD 12.75`, rango `37.50`) debido al test de apenas `2` ejemplos en `rag_qa.csv`.
  4. **Sin mejora en `cv_triage_v3` (`E3a.2`) ni `text_to_sql` (`E3a.1`):** en `cv_triage_v3` la robustez quedo clavada en `87.50%` (`0.00 pp`) con mayor sobreajuste (`gap +11.17 pp` vs `+9.28`, pagando `+28%` mas); en `text_to_sql` quedo en `76.67%` con `SD 17.00` (ruido estructural de `val=6 / test=6` + exact-match SQL).
  5. **Decision sobre `E3b` (`xhigh`):** se **omite correr `E3b` en bloque** (no justifica costo adicional en 3 de los 4 casos). Se adopta **`LLM_EFFORT_REFLECTION=high` solo en tareas de reglas complejas / rubricas abiertas** (como `fast_gate_v1` y `rag_optimization`), manteniendo `medium` por defecto en el resto.
  6. **Sintesis estrategica (`E1` + `E2` + `E3a`):** mejorar al **estudiante** (modelo + `effort` en tarea) mueve mucho mas la aguja que potenciar al **profesor** (ej. en `cv_triage_v3`: cambiar a `haiku-5-5` subio `Rob` a `90.84%` con `SD 1.67`, mientras que subir al profesor con `gpt-4.1-mini` dejo `87.50%` con `SD 5.89` y `gap +11.17`).

### Experimento 4 (`E4`): Optimizacion asimetrica de 3 roles en `RAG Optimization` (100% Anthropic)

- **Motivacion:** `gepa_standalone/experiments/configs/rag_optimization.yaml` es el
  caso mas caro (`$0.449/run` acumulado `n=14`, recalculado `2026-12-06`): ~59%
  del costo (`$0.26/run`) se va en el juez `claude-sonnet-5-5` (`medium/adaptive`,
  70 calls), y el estudiante `gpt-4.1-mini` rinde `56-63%` bajo ese juez estricto.
- **Diseno (`N=5` por brazo, 4 brazos, una variable por vez):**
  - `E4.1` (calibrar costo del juez): estudiante `gpt-4.1-mini` (control contra
    `n=14` existente), profesor `sonnet-5-5 (medium/adaptive)`, juez
    `LLM_MODEL_JUDGE=anthropic/claude-sonnet-5-5` con `LLM_EFFORT_JUDGE=low`.
  - `E4.2` (apagar thinking del juez): igual a `E4.1` con
    `LLM_THINKING_JUDGE=off` (`between_tools`).
  - `E4.3` (estudiante 100% Anthropic bajo el mismo juez): estudiante
    `anthropic/claude-haiku-5-5`, profesor `sonnet-5-5`, juez fijado al ganador
    de `E4.1`/`E4.2` (o `sonnet-5-5 medium/adaptive` para comparacion directa con
    `n=14`).
  - `E4.4` (juez economico 100% Anthropic + calibracion cruzada): parte de
    `E4.3` (`T=haiku-5-5 low/adaptive`, `R=sonnet-5-5 medium/adaptive`) y cambia
    unicamente el juez a `LLM_MODEL_JUDGE=anthropic/claude-haiku-5-5`
    (`medium/adaptive`), mas validacion cruzada de los `5` `final_prompt.txt`
    sobre `val+test` bajo el juez estricto `sonnet-5-5 medium/adaptive` para
    verificar calibracion y calidad real sin sesgo de escala.
- **Referencia previa conocida:** `T=gpt-4.1-mini / P=sonnet-5-5 / J=sonnet-5-5`
  (`n=14`, 27-30/11): `B=35.71`, `O=59.82`, `R=62.86 [50.0..92.5]`, `sd=10.43`,
  `$0.4488/run` (recalculado `2026-12-06` con `gpt-4.1-mini` a `$0.40/$1.60`).
- **Costo estimado / real:** `E4.1` + `E4.3` real `$4.3729 USD` (`10` corridas); `E4.2` piloto post-fix real **`$0.4787 USD`** (`N=1`); `E4.4` real **`$0.5231 USD`** (`5` corridas, est. `~$0.85`) + **`$0.1303 USD`** de validacion cruzada bajo `J=sonnet-5-5 med` (`30` calls tarea + `30` calls juez sobre `val+test`). Total `E4`: **`$5.3747 USD`** (`16` corridas) + `$0.1303` calibracion cruzada.
- **Criterio de exito:** en `E4.1`/`E4.2`, bajar el costo del juez >= 40% sin
  distorsionar su severidad (`Base` y `Rob` comparables al `n=14`); en `E4.3`,
  subir `Rob` significativamente sobre `62.86%` con estudiante `haiku-5-5`; en
  `E4.4`, recortar el costo del juez `~90%` (`-60%+` costo total) conservando
  calidad equivalente a `E4.3` (`~82.5%`) cuando los prompts resultantes se
  evaluan bajo el juez estricto `sonnet-5-5`.
- **Resultados `E4` (estado: completado `2026-12-02`..`2026-12-03`, `16/16` corridas limpias en `E4.1`, `E4.2` post-fix `N=1`, `E4.3` y `E4.4`, costo real `$5.3747 USD` recalculado `2026-12-06` + `$0.1303` validacion cruzada `E4.4`, `0` fallas, `0` esperas 429, `0` `NE`, `0` carpetas huerfanas, `gepa_standalone/.env` sin modificar; `D-039b` cerrada):**

| Brazo | Perfil (`T / R / J`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | J tok/call (in/out) | T / R / J $/run | Total $/run | Prod / 1k q | Fallas / 429 |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---:|---|
| Ref (`n=14`) | `gpt-4.1-mini / sonnet-5-5 med / sonnet-5-5 med` | medido | 14 | 35.71 | 59.82 | 62.86 [50.00..92.50] | 10.43 | -3.04 | 736 / 218 | $0.030 / $0.155 / $0.264 | $0.449 | $0.413 | 0 / 0 |
| E3a.4 (`n=5`) | `gpt-4.1-mini / sonnet-5-5 high / sonnet-5-5 med` | medido | 5 | 35.75 | 68.50 | 67.50 [50.00..87.50] | 12.75 | +1.00 | 744 / 213 | $0.035 / $0.198 / $0.269 | $0.502 | $0.471 | 0 / 0 |
| **E4.1** | `gpt-4.1-mini / sonnet-5-5 med / sonnet-5-5 low` | **completado** | 5 | 35.00 | 63.75 | **61.00** [50.00..67.50] | 5.83 | +2.75 | 720 / 210 | $0.031 / $0.163 / $0.259 | $0.452 | $0.421 | 0 / 0 |
| **E4.2** *(post-fix)* | `gpt-4.1-mini / sonnet-5-5 med / sonnet-5-5 off` | **completado (piloto `D-039b`)** | 1 | 31.25 | 56.25 | 50.00 | - | +6.25 | 725 / 258 | $0.030 / $0.167 / $0.282 | $0.479 | $0.427 | **0 / 0** (`70/70` juez OK) |
| **E4.3** | `haiku-5-5 low / sonnet-5-5 med / sonnet-5-5 med` | **completado** | 5 | **74.75** | **83.75** | **82.50** [75.00..92.50] | **6.89** | **+1.25** | 876 / 199 | $0.019 / $0.132 / $0.272 | $0.422 | $0.255 | 0 / 0 |
| **E4.4** *(escala `J=haiku`)* | `haiku-5-5 low / sonnet-5-5 med / haiku-5-5 med` | **completado** | 5 | 77.50 | 98.75 | 97.50 [87.50..100.00] | 5.00 | +1.25 | 834 / 369 | $0.019 / $0.067 / **$0.019** | **$0.105** | $0.260 | 0 / 0 |
| **E4.4** *(cruzado `J=sonnet`)* | `5 prompts E4.4` evaluados bajo `J=sonnet-5-5 med` | **validado** | 5 | *(74.75 ref)* | **78.25** | **82.00** [75.00..92.50] | **6.60** | **-3.75** | 835 / 234 | *(auditoria test: +$0.008/run)* | **$0.113** | $0.260 | 0 / 0 |

- **Trazabilidad de E4 (`2026-12-02`..`2026-12-03`, `prompt_changed=100%` en `E4.1`..`E4.4`, `gepa_standalone/.env` sin tocar):**
  - `E4.1` (`2026-12-02`, `14:52:22`..`15:17:36`, `$2.2611`, `5/5` verificados `R=medium/adaptive`, `J=low/adaptive`): `3988506b`, `01abcffb`, `f859bbf5`, `04b9faaf`, `0fc65dab`
  - `E4.2` pre-fix (`2026-12-02`, `15:21`..`15:22`, detenido sin escribir CSV ni carpetas huerfanas): 100% de llamadas del juez cortadas en `finish_reason=length` (`clave=presupuesto`) con tope hardcodeado `200`
  - `E4.2` post-fix (`2026-12-03`, `15:23:18`..`15:29:43`, `$0.4787`, `N=1`, verificado `J=medium/off`, `thinking_param={'type': 'between_tools'}`, `max_tokens=600`, `70/70` juez con `0` cortes `presupuesto`, `4/4` val y `2/2` test): `99d3bd28` (`2026-12-03_152941_eb54d3b6`) — cierra **`D-039b`**
  - `E4.3` (`2026-12-02`, `15:38:38`..`16:05:55`, `$2.1118`, `5/5` verificados `T=low/adaptive`, `R=medium/adaptive`, `J=medium/adaptive`): `b12d92b8`, `9b158bce`, `fb85153f`, `1c54ca92`, `3e813f7b`
  - `E4.4` (`2026-12-03`, `12:18:59`..`12:49:05` en paralelo con `E6.1`, `$0.5231`, `5/5` verificados `T=low/adaptive`, `R=medium/adaptive`, `J=medium/adaptive`, `BATCH_COOLDOWN=5`):
    - `ab2d35ef` (`12:23:48`, `$0.0615`, `r=2`): `J=haiku` `B=81.25 O=100.00 R=100.00` | cruzado `J=sonnet` `val=82.50 test=75.00`
    - `ab3ec17b` (`12:31:38`, `$0.1721`, `r=6`): `J=haiku` `B=75.00 O=93.75 R=87.50` | cruzado `J=sonnet` `val=78.75 test=85.00`
    - `b08f1233` (`12:37:13`, `$0.0615`, `r=2`): `J=haiku` `B=81.25 O=100.00 R=100.00` | cruzado `J=sonnet` `val=75.00 test=82.50`
    - `ea0ffeee` (`12:42:53`, `$0.1080`, `r=4`): `J=haiku` `B=68.75 O=100.00 R=100.00` | cruzado `J=sonnet` `val=80.00 test=75.00`
    - `47d5ede2` (`12:49:04`, `$0.1200`, `r=4`): `J=haiku` `B=81.25 O=100.00 R=100.00` | cruzado `J=sonnet` `val=75.00 test=92.50`
  - Validacion cruzada `E4.4` (`2026-12-03`, `12:58`..`13:01`, `$0.1303 USD` total = `$0.0098 T + $0.1204 J`, `30+30` calls sobre `val=4` + `test=2` con `SimpleRAGAdapter`, `T=haiku-5-5 low/adaptive`, `J=sonnet-5-5 medium/adaptive`): `val=78.25% [75.00..82.50]` (`SD 2.92`), `test=82.00% [75.00..92.50]` (`SD 6.60`, `gap -3.75 pp`).
- **Causa raiz y reparacion de origen (`E4.2`):**
  - `gepa_standalone/adapters/simple_rag_adapter.py` tenia `judge_max_tokens = 200` hardcodeado (no configurable). Con `thinking=adaptive` (`Ref`, `E4.1`, `E4.3`), `SPEC-103` FR-006 elevaba `max_tokens` a `16000` y enmascaraba el tope; con `LLM_THINKING_JUDGE=off`, FR-006 dejaba de elevarlo y enviaba `200`, truncando 100% de las respuestas JSON en espanol del juez (~`210-218` tokens Claude).
  - **Fix aplicado (sin alterar `SPEC-103` FR-006 ni `rag_optimization.yaml`):** default elevado a `DEFAULT_RAG_JUDGE_MAX_TOKENS = 600` (~2.75x sobre el promedio medido), configurable via `adapter.judge_max_tokens` (`gepa_standalone/config.py`, `gepa_standalone/config_schema.py`, `gepa_standalone/universal_optimizer.py`, `docs/configuracion/YAML_CONFIG_REFERENCE.md`) y cubierto por tests unitarios + matriz HTTP (`tests/test_rag_judge_json.py`, `tests/test_anthropic_matrix.py`, `tests/test_describe_effective.py`, `tests/test_universal_optimizer_configs.py`).
- **Conclusiones de E4 y comparativa contextual (calidad, estabilidad y costos segun escenario):**
  1. **Efecto del `effort` en el juez `sonnet-5-5` (`E4.1`):** bajar a `LLM_EFFORT_JUDGE=low` conservo intacta la severidad (`Base 35.00%` vs `35.71%`, `Rob 61.00%` vs `62.86%`), pero ahorro apenas **`-2.0%`** en el juez (`$0.259` vs `$0.264/run`, total `$0.452` vs `$0.449`). La causa es estructural: `~40%` del costo del juez es input fijo (`720-876` tok/call) y casi toda su salida (`~200-218` tok/call) es el JSON + justificacion en espanol, no thinking oculto.
  2. **Salto decisivo en `E4.3` (100% Anthropic con estudiante `haiku-5-5 low/adaptive` bajo el mismo juez estricto `sonnet-5-5 med`):**
     - **Calidad:** `Base` se mas que duplica (`74.75%` vs `35.71%`), `Opt` sube `+23.93 pp` (`83.75%` vs `59.82%`), y **`Rob` sube `+19.64 pp`** (`82.50%` vs `62.86%` de `Ref` y `+15.00 pp` sobre `E3a.4`).
     - **Piso y estabilidad:** el peor seed de `E4.3` (`75.00%`) supera en `+12.14 pp` al promedio de `Ref` (`62.86%`); `SD` cae de `10.43` a `6.89` y el `gap` queda en `+1.25 pp`.
     - **Costo total de optimizacion menor (`$0.422` vs `$0.449`, `-5.9%`):** el estudiante cuesta `-$0.011` menos (`$0.019` vs `$0.030`) y el profesor gasta **`-$0.023` menos** (`$0.132` vs `$0.155`) porque corrige trazas mucho mas limpias desde un `Base` de `74.75%`, compensando el leve alza del juez (`+$0.008`).
  3. **Validacion del juez `haiku-5-5` (`E4.4`) — ahorro `-75.2%` con paridad real bajo juez estricto:**
     - **Ahorro real superior al estimado:** el costo del juez cae **`-92.9%`** (`$0.0193` vs `$0.2721/run`), las llamadas del profesor caen de `8.2` a `3.6/run` (`-49.4%` en profesor: `$0.0666` vs `$0.1316/run`) por convergencia rapida (`skip_perfect_score: true`), y el costo total de optimizacion baja **`-75.2%`** (`$0.1046` vs `$0.4224/run`; `$0.5231` el lote `N=5` vs `$2.1118`).
     - **Sesgo de severidad en escala cruda (critico):** en su propia escala, `J=haiku-5-5` otorga scores **`+15.5 pp` a `+20.5 pp` mas benevolos** tras optimizar (`Opt 98.75%` vs `78.25%` bajo `sonnet-5-5`; `Rob 97.50%` vs `82.00%` bajo `sonnet-5-5`), saturando en `1.0` en `4/5` seeds. Por ello, MUST NOT compararse scores crudos emitidos por `J=haiku-5-5` contra scores emitidos por `J=sonnet-5-5`.
     - **Paridad de calidad verificada bajo `J=sonnet-5-5 med`:** evaluados a ciegas bajo el mismo juez estricto de `E4.3`, los `5` prompts finales de `E4.4` obtienen **`82.00% [75.00..92.50]` (`SD 6.60`)** en test frente a **`82.50% [75.00..92.50]` (`SD 6.89`)** de `E4.3` (`-0.50 pp`, mismo piso `75.0%` y techo `92.5%`, `RUIDO`), con `Prod/1k` equivalente (`$0.260` vs `$0.255`).
     - **Patron operativo ganador para RAG:** optimizar con **`J=haiku-5-5 medium/adaptive`** (`$0.105/run`) y certificar el holdout test final con **`J=sonnet-5-5 medium/adaptive`** (`+$0.008/run` en `test=2`, total `~$0.113/run`, **`-73%`** de gasto total) combina el recorte de costo de un orden de magnitud con la severidad calibrada de `sonnet-5-5`.
  4. **Comparativa de gasto por contexto de solucion:**
     - *Contexto 1 — Costo en produccion (donde solo corre el estudiante, nunca el juez ni el profesor):* `haiku-5-5 low/adaptive` (`E4.3`/`E4.4`) cuesta **`$0.255-$0.260` por 1,000 consultas RAG** frente a `$0.413 / 1k` de `gpt-4.1-mini` (**`-37%` a `-38%` mas barato** en produccion) a la vez que gana **`+19 pp`** en calidad RAG (`82.0-82.5%` vs `62.86%`).
     - *Contexto 2 — Optimizacion en lote y escalado masivo:* `E4.4` (`J=haiku-5-5` + auditoria final `J=sonnet-5-5`) sustituye a `E4.3` como perfil por defecto de optimizacion (`-73%` costo, misma calidad real en test); el piloto `E4.2` post-fix (`99d3bd28`, `D-039b` cerrada) confirmo ademas que `J=sonnet-5-5 off` (`between_tools`, `judge_max_tokens=600`) completa `70/70` llamadas sin truncar pero **no ahorra costo** (`258` out/call, `$0.282` juez vs `$0.264` en `Ref`), ratificando que cambiar el modelo juez a `haiku-5-5` es la unica palanca real de ahorro.
     - *Contexto 3 — Empujar el techo de calidad sobre `82.50%`:* combinar `T=haiku-5-5 low` con `R=sonnet-5-5 high` (ganador de `E3a.4`), idealmente ampliando antes `rag_qa.csv` (`test=2` actual tiene saltos discretos de `12.5 pp`).

### Experimento 5 (`E5`): Techo superior con `claude-sonnet-5-5` estudiante + Fast Gate descompuesto + contraste `haiku-4-5`

- **Motivacion:** medir el techo real de los casos dificiles cuando el estudiante
  es `claude-sonnet-5-5` (`$2/$10`), comprobar si `haiku-5-5` + arquitectura
  descompuesta combina auditabilidad total con `~90%+`, y verificar si
  `haiku-5-5 (thinking=off)` domina por completo a `claude-haiku-4-5` (`$1/$5`).
- **Diseno (`N=5` por brazo; en `sonnet-5-5` puede hacerse piloto `N=3` si el
  costo por corrida supera `$1.00`):**
  - `E5.1`: `flujo_intents_fast_gate_descompuesto_v1.yaml` con estudiante
    `claude-haiku-5-5` (`high/adaptive`, ganador de `E1` en Fast Gate) +
    profesor `sonnet-5-5` (ref: `gpt-5.4-mini / gpt-5.4`, `n=3`, `Rob 84.44%`,
    `$1.66/run`).
  - `E5.2`: `flujo_intents_fast_gate_rule_v1.yaml` con estudiante
    `claude-sonnet-5-5` (`effort=low` o `medium`) + profesor `sonnet-5-5` (mide
    si el techo de Fast Gate sube sobre el `93.33%` / `91.33%` color de
    `haiku-5-5 high/adaptive` en `E1.1c`).
  - `E5.3`: `dynamic_cv_extraction_v3.yaml` con estudiante `claude-haiku-4-5`
    (sin effort ni thinking, `temperature=0.1`) + profesor `sonnet-5-5`, frente a
    `haiku-5-5 (thinking=off)` de `E2.1`.
- **Costo real (`E5` completo):** `E5.1` real **`$3.1346 USD`** (`$0.627/run`, `N=5`); piloto `baseline_only` de `E5.2` real **`$1.6541 USD`** (`val=60+test=30 = 90` calls + sonda, cerrando `E5.2` como NO-GO y ahorrando `~$16.50-$19.50 USD` de GEPA `N=3`); `E5.3` real **`$1.5730 USD`** (`$0.315/run`, `N=5`, est. `~$2.00`). Total `E5`: **`$6.3617 USD`**.
- **Criterio de exito:** en `E5.1`, `Rob >= 88%` con auditabilidad de 8
  sub-hechos a una fraccion del `$1.66/run` de `gpt-5.4`; en `E5.2`, cuantificar
  la brecha `haiku-5-5` vs `sonnet-5-5` (insumo directo para `SPEC-120`); en
  `E5.3`, confirmar si `haiku-5-5` iguala o supera a `haiku-4-5` costando ~10x
  menos por token.
- **Resultados `E5` (estado: completado `2026-12-03` — `E5.1` (`5/5`, `$3.1346`), piloto `E5.2` (`NO-GO GEPA`, `$1.6541`) y `E5.3` (`5/5` en `19 min`, `14:07`..`14:27`, `$1.5730`, `0` fallas, `0` esperas 429, `0` `NE`, `0` carpetas huerfanas, `dspy_gepa_poc/.env` sin modificar)):**

| Brazo | Caso (`dspy_gepa_poc`) | Perfil tarea | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | `prompt_changed` | Tok/call (in / out) | $/run | Prod / 1k fichas | Fallas / 429 |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---:|---|
| Ref (`n=3`) | `fast_gate_descompuesto_v1` | `gpt-5.4-mini` (20/06) | medido | 3 | 87.22 | 85.83 | 84.44 [80.00..93.33] | 6.28 | +1.39 | - | 6,523 / 211 | $1.663 | $5.844 | 0 / 0 |
| Ref (`E1.1c`) | `fast_gate_rule_v1` | `haiku-5-5 (high/adaptive)` | medido | 5 | 92.16 | 93.67 | **93.33** [91.67..95.00] | **1.49** | **+0.33** | 0Y / 5N | 7,035 / 1,008 | **$0.366** | **$1.208** | 0 / 0 |
| **E5.1** | `fast_gate_descompuesto_v1` | `haiku-5-5 (high/adaptive)` | **completado** | 5 | 87.17 | 90.31 | **82.67** [78.33..86.67] | 2.91 | **+7.64** | 4Y / 1N | 11,645 / 1,641 | $0.627 | $1.985 | 1 (`5xx` val) / 0 |
| **E5.2** *(piloto `baseline_only`)* | `fast_gate_rule_v1` | `sonnet-5-5 (medium/adaptive)` | **cerrado (NO-GO GEPA)** | 1 *(base)* | **94.17** (`60/60`) | *(sin GEPA)* | **88.33** (`30/30`) | - | **+5.83** | *(k=8 base)* | 6,875 / 463 | $1.654 *(solo base)* | **$18.378** (`15.2x`) | 0 / 0 |
| Ref (`E2.1`) | `cv_extraction_v3` | `haiku-5-5 (low/adaptive)` | medido | 5 | **67.73** | 98.67 | **98.33** [97.50..99.17] | 0.75 | +0.34 | 5Y / 0N | 2,175 / 409 | **$0.062** | **$0.422** | 0 / 0 |
| **E5.3** | `cv_extraction_v3` | `haiku-4-5 (off, temp=0.1)` | **completado** | 5 | 47.73 | **98.67** | **99.00** [98.33..99.17] | **0.34** | **-0.33** | 5Y / 0N | **1,525 / 306** | $0.315 (`5.1x`) | **$3.057** (`7.24x`) | 0 / 0 |

- **Trazabilidad de `E5.1` (`2026-12-03`, `09:28`..`11:36`, `5/5` verificados `T=high/adaptive`, `R=medium/adaptive`):**
  - `cfe070dd` (`09:52:22`, `$0.6565`, `pc=Si`): `B=84.17 O=91.67 R=85.00`
  - `4b002b91` (`10:15:31`, `$0.5724`, `pc=No`): `B=87.50 O=87.50 R=81.67`
  - `1dc211d5` (`10:42:24`, `$0.6161`, `pc=Si`, `1` NE `5xx` en val `59/60`, test `30/30`): `B=90.00 O=93.22 R=86.67`
  - `ad574546` (`11:10:51`, `$0.6362`, `pc=Si`): `B=82.50 O=89.17 R=81.67`
  - `0adc8e9f` (`11:35:46`, `$0.6534`, `pc=Si`): `B=91.67 O=90.00 R=78.33`
- **Trazabilidad y desglose del piloto `baseline_only` `E5.2` (`2026-12-03`, `13:17:24`..`13:24:24`, `420s`, `T=sonnet-5-5 medium/adaptive`, `k=8` few-shot, `$1.6541 USD`, `618,722` in / `41,661` out en `90` calls eval + `1` sonda, sin escribir en `results/` ni CSV):**
  - **Val (`60/60`):** combinado `94.17%`, `Color 91.67%` (`55/60`), `AI(P5=Si) 96.43%` (`27/28`), confusiones `Amarillo->Verde` (`3`), `Amarillo->Rojo` (`1`), `Negro->Rojo` (`1`).
  - **Test (`30/30`):** combinado **`88.33%`**, `Color` **`83.33%`** (`25/30`), `AI(all)` `93.33%`, `AI(P5=Si)` **`84.62%`** (`11/13`); por pregunta `P1 90.0%`, `P2 90.0%`, `P3 96.7%`, `P4 83.3%`, `P5 90.0%`.
  - **5 fallos en test:** `TC-N-06` (`Negro->Rojo`, `AI:Si->No`), `TC-R-04` (`Negro->Rojo`, `AI:Si->No`), `TC-A-04` (`Amarillo->Rojo`, `P5:No->Si`), `TC-EXT-02` (`Amarillo->Verde`, `P2/P4`), `TC-EXT-03` (`Rojo->Amarillo`, `P2`).
- **Trazabilidad de `E5.3` (`2026-12-03`, `14:07:58`..`14:27:25`, `5/5` verificados `T=effort=None/thinking=off/temp=0.1`, `R=medium/adaptive`, `96` calls tarea + `1` llamada reflexion en las 5 seeds, `BATCH_COOLDOWN=5`, `$1.5730 USD`):**
  - `33664898` (`14:11:30`, `$0.2985`, `T=$0.2780 R=$0.0204`, `pc=Si`): `B=48.00 O=98.67 R=99.17`
  - `ba3406e3` (`14:15:27`, `$0.3104`, `T=$0.2899 R=$0.0205`, `pc=Si`): `B=46.67 O=98.67 R=99.17`
  - `a98d0cf9` (`14:19:29`, `$0.3184`, `T=$0.2974 R=$0.0210`, `pc=Si`): `B=48.00 O=98.67 R=98.33`
  - `95f10a57` (`14:23:25`, `$0.3197`, `T=$0.2985 R=$0.0211`, `pc=Si`): `B=48.00 O=98.67 R=99.17`
  - `4b4345af` (`14:27:24`, `$0.3261`, `T=$0.3033 R=$0.0227`, `pc=Si`): `B=48.00 O=98.67 R=99.17`
- **Conclusiones de `E5` (`E5.1`, `E5.2` y `E5.3`):**
  1. **Criterio de exito `E5.1` (`Rob >= 88%`) NO alcanzado (`82.67%`, `SOBREAJUSTE` `gap +7.64 pp`):** la arquitectura descompuesta de 8 sub-hechos mantiene un techo estructural en torno a `83-84%` independientemente del modelo (`84.44%` con `gpt-5.4-mini` vs `82.67%` con `haiku-5-5 high`), aunque `haiku-5-5 high` recorta la varianza a mas de la mitad (`SD 2.91` vs `6.28`) y reduce el costo **`-62%`** en optimizacion (`$0.627` vs `$1.663`) y **`-66%`** en produccion (`$1.985` vs `$5.844 / 1k fichas`).
  2. **`fast_gate_rule_v1` (`E1.1c`) domina por completo a `fast_gate_descompuesto_v1` (`E5.1`) bajo el mismo `haiku-5-5 high/adaptive`:** sobre las mismas `30` fichas de test, `E1.1c` saca **`+10.66 pp` con rangos totalmente disjuntos** (`93.33% [91.67..95.00]` vs `82.67% [78.33..86.67]`), elimina el sobreajuste (`gap +0.33` vs `+7.64`), reduce el desvio a la mitad (`SD 1.49` vs `2.91`), cuesta **`-42%`** menos optimizar (`$0.366` vs `$0.627`) y **`-39%`** menos en produccion (`$1.208` vs `$1.985 / 1k fichas`).
  3. **Implicancia arquitectonica (`E5.1`):** la descomposicion en 8 sub-hechos tenia sentido para modelos sin thinking estancados en ~80-82%, pero con `haiku-5-5 high/adaptive` penaliza calidad (-10.7 pp) y costo (+64% en produccion) al acumular errores de frontera en sub-hechos rigidos y abrir margen al sobreajuste de GEPA (`4Y/1N`).
  4. **Gate `E5.2` cerrado como NO-GO para GEPA `N=3` (ahorro `~$16.50-$19.50 USD`):** `claude-sonnet-5-5 medium/adaptive` quedo **por debajo del piso de `haiku-5-5 high/adaptive` (`E1.1c`) en todas las metricas de test** (`Rob 88.33%` vs `93.33% [91.67..95.00]`, `Color 83.33%` vs `91.33% [90.0..93.3]`, `AI(P5=Si) 84.62%` vs `96.92% [92.3..100.0]`, con `2` errores `Negro->Rojo` frente a `0` en `E1.1c`), a **`15.2x` el costo en produccion** (`$18.378` vs `$1.208 / 1k fichas`). Ademas ya satura `val=60` en **`94.17%`** (mas alto que el `92.16%` de `E1.1c`, donde GEPA dio `0Y/5N`), por lo que correr GEPA `N=3` no tiene margen en valset y arriesga agravar el gap (`+5.83 pp`).
  5. **Hallazgo transversal (`E1.1c` vs `E5.2` — computo de razonamiento vs tamano de modelo):** `sonnet-5-5 medium/adaptive` emitio apenas `463` out tok/call (virtualmente identico a `haiku-5-5 low/adaptive`, `466` tok/call, con scores casi calcados: `88.33%` vs `87.67%`, `Color 83.33%` vs `83.33%`), mientras `haiku-5-5 high/adaptive` invirtio `1,008` out tok/call. En reglas con precedencia (`Fast Gate`), **mas presupuesto de razonamiento (`effort=high`) en `haiku-5-5` vence a un modelo 20x mas caro (`sonnet-5-5`) en `effort=medium` por `+5` a `+8 pp` y `1/15` del costo**. Para `SPEC-120`, **`flujo_intents_fast_gate_rule_v1` + `haiku-5-5 high/adaptive`** queda definitivamente consolidado como el ganador indiscutido.
  6. **Contraste `haiku-4-5` vs `haiku-5-5` (`E5.3` vs `E2.1`, insumo directo para `SPEC-120`):**
     - **Paridad de calidad tras GEPA (`RUIDO`):** `haiku-4-5` parte `20 pp` abajo en baseline (`47.73%` vs `67.73%`), GEPA lo lleva exactamente al mismo `Opt` (`98.67%`, `SD 0.00` en 5/5 para ambos modelos con solo `1` llamada de reflexion) y los rangos de robustez se solapan (`99.00% [98.33..99.17]` vs `98.33% [97.50..99.17]`, `+0.67 pp`, ~0.8 campos en 120).
     - **Dominancia economica de `haiku-5-5`:** `haiku-4-5` cuesta **`5.1x` mas optimizar** (`$0.315` vs `$0.062/run`) y **`7.24x` mas en produccion** (`$3.057` vs `$0.422 / 1k CVs`). `haiku-5-5 (low/adaptive)` domina por completo a `haiku-4-5` (`-86.2%` costo en produccion a calidad equivalente).
     - **Hallazgo de tokenizacion intra-Anthropic (clave para `SPEC-120`):** sobre exactamente el mismo dataset y `96` llamadas, `haiku-5-5` consume **`1.43x` (+42.6%) mas input tokens en espanol** (`2,175` vs `1,525` in/call) y `1.34x` mas output tokens (`409` vs `306`) que `haiku-4-5`. Por eso la brecha real de costo en produccion es **`7.24x`** y NO el `10.0x` de la tarifa de lista (`$1/$5` vs `$0.10/$0.50`) — desvio de ~`38%` incluso dentro de la misma familia Anthropic que refuerza la necesidad de medir costo real por resolucion (`SPEC-120`).

### Experimento 6 (`E6`): Diagnostico de rechazos `filtro_salida` en `Fast Gate v1 (DSPy)`

- **Motivacion:** en `dspy_gepa_poc/configs/fast_gate_v1.yaml`, `claude-haiku-5-5`
  (`medium/adaptive`) disparo `22` fallas `filtro_salida.task` + `1`
  `filtro_salida.reflection` en 9/9 corridas (dejando casos `NE` en val en 6/9),
  mientras `flujo_intents_fast_gate_rule_v1.yaml` (mismo dominio) tuvo `0`.
- **Diseno (diagnostico acotado, `N=3` por brazo):**
  - `E6.1`: `fast_gate_v1.yaml` con `haiku-5-5` y `LLM_THINKING_TASK=off`
    (verifica si el filtro salta durante el bloque de thinking o en la salida).
  - `E6.2`: `fast_gate_v1.yaml` con `claude-sonnet-5-5` (`medium/adaptive` o
    `thinking=off`).
  - `E6.3`: `fast_gate_v1.yaml` con `claude-sonnet-4-6` (sin thinking, con
    `temperature=0.1`).
- **Referencia previa conocida:** `haiku-5-5` (`medium/adaptive`, `n=9`, 29-30/11):
  `B=88.32`, `O=88.32`, `R=83.79 [75.0..87.5]`, `sd=3.65`, `$0.238/run`,
  `22` `filtro_salida.task` + `1` `reflection`.
- **Costo estimado / real:** `E6.1` (`haiku-5-5 off`, `N=3`) real **`$0.7413 USD`** (`$0.247/run`, est. `~$0.65`); `E6.2` (`sonnet-5-5`, `N=3`) est. `~$4.20 - $5.10 USD`; `E6.3` (`sonnet-4-6`, `N=3`) est. `~$5.70 USD` (condicionales).
- **Criterio de exito:** identificar que casos del dataset y que configuracion
  (`thinking` vs modelo) eliminan `filtro_salida` (meta: `0` rechazos y `0` casos
  `NE`), antes de correr lotes grandes sobre `fast_gate_v1.yaml`.
- **Resultados `E6` (estado: `E6.1` completado `2026-12-03` en `13 min` (`12:18`..`12:31`) en paralelo con `E4.4`, `3/3` corridas, costo real `$0.7413 USD`, `0` esperas 429, `0` casos `NE` en baseline/val/test, `0` carpetas huerfanas, `dspy_gepa_poc/.env` sin modificar; `E6.2` y `E6.3` quedan condicionales / descartables por arquitectura):**

| Brazo | Caso (`dspy_gepa_poc`) | Perfil tarea (`effort / thinking`) | Estado | N | Base | Opt | Rob [min..max] | SD | Gap | `prompt_changed` | Tok/call (in / out) | $/run | `filtro_salida` (task / refl) | Corridas con `NE` (val) | 429 |
|---|---|---|---|---:|---:|---:|---|---:|---:|---|---|---:|---|---|---:|
| Ref (`n=9`) | `fast_gate_v1` | `haiku-5-5 (medium / adaptive)` (29-30/11) | medido | 9 | 88.32 | 88.32 | **83.79** [75.00..87.50] | 3.65 | +4.52 | 6Y / 3N | 2,669 / 764 | $0.238 | 22 / 1 (9/9 corridas; `2.44/run`, `2.02%` calls) | 6/9 (5 base, 3 opt) | 0 |
| Ref (`E1.1c`+`Ref`+`E5.1`) | `fast_gate_rule_v1` / `descompuesto_v1` | `haiku-5-5` (todos los perfiles, `rule_derived`) | medido | 28 | - | - | **93.33** (`E1.1c`) | **1.49** | **+0.33** | - | 7,035 / 1,008 | $0.366 | **0 / 0** (0/28 corridas) | **0/28** | 0 |
| **E6.1** | `fast_gate_v1` | `haiku-5-5 (medium / off)` (03/12) | **completado** | 3 | 85.86 | 88.38 | **77.78** [70.83..83.33] | 5.20 | **+10.61** | 3Y / 0N | 2,791 / 681 | $0.247 | **3 / 0** (1/3 corridas; `1.00/run`, `0.82%` calls) | **0/3** (`11/11` y `4/4`) | 0 |
| **E6.2** | `fast_gate_v1` | `sonnet-5-5` | condicional (omitir) | - | - | - | - | - | - | - | - | - | - | - | - |
| **E6.3** | `fast_gate_v1` | `sonnet-4-6` | condicional (omitir) | - | - | - | - | - | - | - | - | - | - | - | - |

- **Trazabilidad de `E6.1` (`2026-12-03`, `12:18:23`..`12:31:12`, `3/3` verificados `T=medium/off`, `R=medium/adaptive`, `BATCH_COOLDOWN=5`):**
  - `20fae03b` (`12:22:50`, `$0.2758`, `pc=Si`, `0` fallas): `B=84.85 O=90.91 R=83.33`
  - `e62c27ff` (`12:27:02`, `$0.2305`, `pc=Si`, `3` `filtro_salida.task` durante GEPA en `TC-AS-01`, `TC-PP-01`, `TC-V-01`, `0` `NE` en baseline/opt/test): `B=86.36 O=89.39 R=70.83`
  - `29ae7da0` (`12:31:10`, `$0.2350`, `pc=Si`, `0` fallas): `B=86.36 O=84.85 R=79.17`
- **Conclusiones de `E6.1` y decision de gate sobre `E6.2`/`E6.3`:**
  1. **Apagar thinking reduce pero NO elimina `filtro_salida` (meta `0` rechazos NO cumplida):** la tasa de `filtro_salida.task` cae **`-59%`** (`1.00/run` / `0.82%` de llamadas en `1/3` corridas, `0` en `reflection`, `0/3` `NE` en baseline/val/test, frente a `2.44/run` / `2.02%` en `9/9` corridas y `6/9` con `NE` en `medium/adaptive`). Esto confirma que el bloque de thinking amplifica (~`2.5x`) la probabilidad del falso positivo, pero no es su unica causa.
  2. **Naturaleza de los falsos positivos:** los `3` rechazos (`finish_reason=content_filter`) de seed 2 (`e62c27ff`) ocurrieron **despues de mutaciones de GEPA** sobre casos corporativos completamente benignos (`TC-AS-01` modelo de churn, `TC-PP-01` pipeline de microcreditos y `TC-V-01` asistente de comunicados con `P1..P5=No/No/No/No/No`).
  3. **Penalizacion de calidad y costo sin mejora:** desactivar thinking en `fast_gate_v1.yaml` bajo `Rob` **`-6.01 pp`** (`77.78%` vs `83.79%`) con fuerte sobreajuste (`gap +10.61 pp`, `3Y/0N`) y no recorto el costo (`$0.247` vs `$0.238/run`, porque DSPy `CoT` igual genera `681` out tok/call y las reflexiones subieron a `$0.171` vs `$0.159`).
  4. **Resolucion arquitectonica (contraste con `rule_derived`):** en `fast_gate_v1.yaml` (firma legacy directa), el LLM clasifica casos de personas directamente con la etiqueta `"Negro"`, disparando falsos positivos intermitentes del filtro de salida de Anthropic en `haiku-5-5`; en `flujo_intents_fast_gate_rule_v1.yaml` (arquitectura `rule_derived`, donde el LLM responde `P1..P5 + alto_impacto` y Python deriva el color `"Negro"`), el conteo de `filtro_salida` es **`0` en `28/28` corridas** (`Ref n=8`, `E1.1a/b/c n=15`, `E5.1 n=5`) con **`Rob 93.33%`**.
  5. **Gate `E6.2`/`E6.3`:** dado que `fast_gate_v1.yaml` (`test=4`, firma directa) queda superado tanto en calidad (`93.33%` vs `83.79%`) como en confiabilidad (`0` vs `23` rechazos) por `flujo_intents_fast_gate_rule_v1.yaml`, se recomienda **omitir `E6.2` (`~$4.20-$5.10`) y `E6.3` (`~$5.70`)** salvo requerimiento explicito de mantener la firma directa legacy sobre Anthropic (ahorro `~$9.90-$10.80 USD`).

---

### Extension `E5.4` (`2026-12-08`) — `claude-sonnet-5-5` (`high` / `xhigh`) y `haiku-5-5 (high)` sobre `rule_zs_predict_v1` vs `rule_v1` (`$3.1823 USD`, `8` evaluaciones `baseline`)

- **Motivacion:** tras promover `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_zs_predict_v1.yaml` (Fase 3 de `PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md`), se evaluo si `claude-sonnet-5-5` en `high` o `xhigh` rompe su techo de `E5.2` (`88.33%` en `medium`), si `haiku-5-5 (high)` tambien mejora en `zs_predict_v1`, y si `sonnet-5-5 (high)` deja gradiente en `Val` para GEPA con profesor `gemini-4-neon (high)`.
- **Invariantes verificados:** stack congelado (`dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`), `LLM_MAX_TOKENS_TASK=32000`, `LLM_TIMEOUT=900`, `thinking=adaptive`, sonda preventiva cada 4 min activa, `.env` sin modificar, `0` fallbacks DSPy, `0` `429`, `0` `filtro_salida`, `0` carpetas huerfanas.
- **Resultados `E5.4` (`2026-12-08`, `17:01..17:24`, `$3.1823 USD` totales = `$0.8557` tamiz `A1..A3` + `$2.3266` bloque `S1..S3`):**

| Brazo | Modelo (`effort / thinking`) | Config YAML | Split | N | Score `[min..max]` | SD | Color | `AI(P5=Si)` | `N->R` / `R->N` | Tok/c (`in / out`) | Costo USD | `Prod / 1k` | Duracion |
|---|---|---|---|---:|---|---:|---:|---:|---|---|---:|---:|---:|
| **A1** | `claude-sonnet-5-5 (high / adaptive)` | `rule_zs_predict_v1` | `test` (30) | 1 | `88.33%` | - | 83.33% (25) | 84.62% (11/13) | `2` / `0` | 2,389 / 326 | `$0.2411` | `$8.04` | `42s` |
| **A2** | `claude-sonnet-5-5 (high / adaptive)` | `rule_v1` | `test` (30) | 1 | `86.67%` | - | 83.33% (25) | 76.92% (10/13) | `3` / `0` | 6,955 / 574 | `$0.5896` | `$19.65` | `83s` |
| **A3** | `claude-haiku-5-5 (high / adaptive)` | `rule_zs_predict_v1` | `test` (30) | 1 | `85.00%` | - | 80.00% (24) | 84.62% (11/13) | `0` / `2` | 2,389 / 1,190 | `$0.0250` | `$0.83` | `92s` |
| **`S1` (`N=3`)** | **`claude-sonnet-5-5 (xhigh / adaptive)`** | **`rule_zs_predict_v1`** | **`test` (30)** | **3** | **`95.00%` `[95.00..95.00]`** | **0.00** | **93.33%** (84/90) | **100.00%** (39/39) | **`0` / `0`** | 2,389 / **743** | `$1.0988` | **`$12.21`** | **`89s`** |
| **S2** | `claude-sonnet-5-5 (xhigh / adaptive)` | `rule_v1` | `test` (30) | 1 | `90.00%` | - | 86.67% (26) | 92.31% (12/13) | `1` / `0` | 6,955 / 1,243 | `$0.7903` | `$26.34` | `160s` |
| **S3** *(gate)* | `claude-sonnet-5-5 (high / adaptive)` | `rule_zs_predict_v1` | `val` (60) | 1 | **`Val 97.50%`** (58.5/60) | - | 95.00% (57/60) | **100.00%** (28/28) | `0` / `0` | 2,159 / 297 | `$0.4375` | `$7.29` | `74s` |

> **Trazabilidad por seed (`S1` `N=3`, misses unicos `TC-A-04`, `TC-EXT-03`, `TC-R-01` en `3/3`):**
> - `S1`: `95.00%`, `in/out=2389/738`, `$0.3646`, `Prod $12.15/1k`, `87.3s`.
> - `S1_s2`: `95.00%`, `in/out=2389/742`, `$0.3658`, `Prod $12.19/1k`, `89.9s`.
> - `S1_s3`: `95.00%`, `in/out=2389/750`, `$0.3684`, `Prod $12.28/1k`, `88.9s`.
> - **Decision de gate GEPA (`T=sonnet-5-5 high` + `R=gemini-4-neon high`):** **NO-GO definitivo** (`S3` dio `Val 97.50%` con `28/28 = 100%` en `AI P5=Si` -> cero gradiente `Negro` en `Val`, y `S1` sin profesor ya clava el techo `95.00% SD=0.00`).
