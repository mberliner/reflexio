# Analisis de Experimentos Anthropic (`E1` a `E6.1`) — Hallazgos y Matriz de Decision

> **AVISO (2026-12-16) — resultados de RAG invalidos (`D-045`, `historial/sdd.md`):** el estudiante
> no recibia el contexto y el juez no recibia la respuesta ideal. MUST NOT usarse para decidir:
> `E3a.4` y `E4.1`..`E4.4`, con sus filas en las matrices y las recomendaciones de RAG y de juez.
> Los numeros se conservan como registro historico.

SSOT de analisis consolidado, comparativa de calidad/estabilidad/costos
(optimizacion vs produccion) y guia prescriptiva de configuracion para modelos
`anthropic/` en `dspy_gepa_poc` y `gepa_standalone`.

- **Fecha de corte:** 2026-12-08 (`109` corridas de optimizacion + `2`
  evaluaciones diagnosticas en `E1`..`E6.1` = **`$26.91 USD`** recalculados el
  `2026-12-06` + Extension `E5.4` del `2026-12-08` con `8` evaluaciones
  `baseline` en Fast Gate = **`$3.18 USD`** -> acumulado **`$30.09 USD`**;
  stack congelado `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`).
- **Separacion de SSOTs (sin duplicacion):**
  - Diseno de brazos, hipotesis, comandos, tablas crudas por brazo y
    trazabilidad de `Run IDs`: `docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md`.
  - Matriz tecnica de `effort`, `thinking` y `max_tokens`:
    `specs/SPEC-103-proveedor-anthropic.md` y `docs/configuracion/LLM_CONFIG.md`.
  - Comparabilidad `SPEC-100`/`SPEC-111` y protocolo de `N` seeds:
    `docs/PROTOCOLO_N_SEEDS.md`.
  - Tarifas oficiales usadas para costo de produccion:
    `shared/analysis/roi_calculator.py` (`DEFAULT_PRICING`, verificado
    `2026-12-06`: `claude-haiku-5-5` `$0.10/$0.50`, `claude-haiku-4-5`
    `$1.00/$5.00`, `claude-sonnet-5-5` `$2.00/$10.00`, `gpt-4.1-mini`
    `$0.40/$1.60`, `gpt-5.4-mini` `$0.75/$4.50` por 1M tokens).
  - Deuda preventiva y log SDD: `historial/sdd.md` (`D-039`).

---

## 1. Resumen ejecutivo

Siete conclusiones transversales con evidencia estadistica (`N=5` por brazo,
`N=3` en gate diagnostico `E6.1`, `N=1` en verificacion `E4.2`, `0` esperas
`429` y `0` casos `NE` en test en las `109` corridas):

1. **`claude-haiku-5-5` con razonamiento adaptativo rompe los techos de dominio
   mas dificiles del repo — e incluso supera a `claude-sonnet-5-5 medium` en
   `Fast Gate`:**
   - En `flujo_intents_fast_gate_rule_v1` (`E1.1c`), `haiku-5-5 high/adaptive`
     alcanza **`93.33%`** de robustez (`Color 91.33%`, `alto_impacto P5=Si
     96.92%`, `SD 1.49`, `gap +0.33`), **`+10.55 pp`** sobre `gpt-4.1-mini`
     (`82.78%`) con rangos totalmente disjuntos y **`+5.00 pp` sobre el piloto
     `claude-sonnet-5-5 medium/adaptive`** (`E5.2`: `88.33%`, `Color 83.33%`,
     `AI P5=Si 84.62%`) costando **`15.2x` menos en produccion** (`$1.208` vs
     `$18.378 / 1k fichas`).
   - En `RAG Optimization` (`E4.3`), `haiku-5-5 low/adaptive` alcanza
     **`82.50%`** (`+19.64 pp` sobre `gpt-4.1-mini` `62.86%`, piso `75.00%`),
     costando menos optimizar (`$0.422` vs `$0.449/run`) y `-38%` menos en
     produccion (`$0.255` vs `$0.413 / 1k`).
   - En `Sentiment Hard ES` (`E2.5`), `haiku-5-5 low/adaptive` alcanza
     **`96.00%`** (`+5.33 pp` sobre `gpt-5.4-mini` `90.67%`) con **`-62%`** de
     costo de optimizacion y **`-74%`** de costo en produccion.
2. **La palanca dominante es el estudiante (`modelo + effort/thinking`), no
   subir al profesor ni descomponer en sub-hechos rigidos:**
   - Cambiar el estudiante mueve `+10` a `+20 pp` y colapsa la varianza; subir
     el profesor `sonnet-5-5` de `medium` a `high` (`E3a`) solo aporta en
     reglas/rubricas complejas (`fast_gate_v1` GEPA `+3.81 pp`, RAG `+4.64 pp`)
     y no mueve casos de techo o dataset chico (`cv_triage_v3`, `text_to_sql`).
3. **El `effort` optimo depende del tipo de tarea:**
   - En razonamiento normativo con precedencia (`Fast Gate rule`), la curva
     `off -> low -> medium -> high` es estrictamente monotona (`84.67% -> 87.67%
     -> 90.00% -> 93.33%`): el salto proviene del thinking adaptativo, no del
     modelo base sin thinking.
   - En clasificacion, extraccion estructurada, sentimiento y RAG, el punto
     optimo es **`low/adaptive`**: conserva o mejora calidad, evita el
     sobre-razonamiento visto en `medium` y recorta costo y latencia.
4. **La descomposicion en 8 sub-hechos (`descompuesto_v1`) pierde frente a
   `rule_v1` cuando el modelo tiene thinking adaptativo (`E5.1` vs `E1.1c`):**
   - Sobre las mismas `30` fichas de test y el mismo `haiku-5-5 high/adaptive`,
     `fast_gate_rule_v1` gana por **`+10.66 pp` con rangos disjuntos**
     (`93.33% [91.67..95.00]` vs `82.67% [78.33..86.67]`), elimina el
     sobreajuste (`gap +0.33` vs `+7.64`) y cuesta **`-39%`** menos en
     produccion (`$1.208` vs `$1.985 / 1k fichas`).
5. **Densidad del tokenizador y costo real (`haiku-5-5` vs `gpt-4.1-mini` y vs
   `haiku-4-5`, `E5.3`):**
   - `haiku-5-5` (`$0.10/$0.50`) tokeniza el espanol ~`1.7x-1.84x` mas denso
     que `gpt-4.1-mini` (`$0.40/$1.60`) y **`1.43x` (+42.6%) mas denso que
     `haiku-4-5`** (`$1.00/$5.00`; `2,175` vs `1,525` in/call en
     `cv_extraction_v3`), ademas de generar mas tokens de salida por thinking.
   - Consecuencia practica frente a **`haiku-4-5`** (`E5.3`): `haiku-5-5`
     iguala calidad (`98.33%` vs `99.00%`, `RUIDO`) ahorrando **`-80.5%`** en
     optimizacion (`$0.062` vs `$0.315/run`) y **`-86.2%`** en produccion
     (`$0.422` vs `$3.057 / 1k CVs`, ratio real **`7.24x`**, no el `10.0x` de
     lista).
   - Consecuencia practica frente a **`gpt-4.1-mini`**: la ventaja de tarifa de
     lista (`4x` input / `3.2x` output) compensa con holgura el tokenizador mas
     denso y el thinking. **`haiku-5-5` es mas barato en produccion en los 8
     casos medidos (`-23%` a `-51%`) y en optimizacion en `7/8`** (unica
     excepcion: `text_to_sql`, `$0.105` vs `$0.094/run`). Nota metodologica: la
     correccion `2.67x` de `gpt-4.1-mini` (`$0.15/$0.60 -> $0.40/$1.60`) afecta
     solo al rol `task` (produccion); en optimizacion el multiplicador real
     depende del peso del profesor/juez (`1.04x` en RAG, `1.16x` en SQL,
     `1.23x-1.28x` en `fast_gate` GEPA, `1.62x-1.77x` en CV GEPA y `1.99x-2.67x`
     en DSPy). En calidad, `haiku-5-5` mejora con claridad en `Fast Gate`, `RAG`
     y `Sentiment`, mientras que donde `gpt-4.1-mini` marca un score mayor
     (`CV Triage v3` DSPy `100.00%` vs `98.33%`; `text_to_sql` `83.34%` vs
     `76.67%` con solo `n=2`, muestra insuficiente segun
     `docs/PROTOCOLO_N_SEEDS.md`) la brecha queda dentro del ruido o pide mas
     corridas y exige pagar un sobrecosto en produccion (`+67%` a `+69%`).
6. **Economia asimetrica del juez en RAG (`E4.1`..`E4.4`) — patron de dos
   etapas demostrado:**
   - El juez `sonnet-5-5` representa `~60-64%` del costo de optimizacion
     (`$0.26-$0.27/run`), pero **no corre en produccion**. Bajar `effort`
     (`E4.1`) ahorra apenas `-2.0%` y apagar `thinking` (`E4.2` post-fix `N=1`
     con `between_tools` + `judge_max_tokens=600`, cerrando `D-039b`) completa
     `70/70` llamadas sin truncar pero **no ahorra** (`$0.282` juez, `258` out/call).
   - Cambiar el **modelo juez a `claude-haiku-5-5`** (`E4.4`) recorto el juez
     **`-92.9%`** (`$0.019` vs `$0.272/run`), las reflexiones `-49.4%` y el
     costo total **`-75.2%`** (`$0.105` vs `$0.422/run`). Validados a ciegas
     bajo el juez estricto `sonnet-5-5 med`, los `5` prompts de `E4.4` empatan
     a `E4.3` en test (**`82.00%` `[75.0..92.5]`** vs **`82.50%` `[75.0..92.5]`**,
     `SD 6.60` vs `6.89`), revelando ademas que la escala cruda de `haiku-5-5`
     es `+15.5` a `+20.5 pp` mas benevola (`97.50%` vs `82.00%`).
7. **Falsos positivos `filtro_salida` en `fast_gate_v1` DSPy (`E6.1`) resueltos
   por arquitectura (`rule_derived`):**
   - Apagar thinking (`haiku-5-5 medium/off`) redujo `filtro_salida.task`
     **`-59%`** (`3` en `1/3` corridas, `0` `NE`, vs `22+1` en `9/9` y `6/9` con
     `NE` en `medium/adaptive`), pero no los elimino (salto sobre casos benignos
     tras mutaciones GEPA) y degrado `Rob` `-6.01 pp` (`77.78%`, `gap +10.61`).
   - En contraste, `flujo_intents_fast_gate_rule_v1` (donde Python deriva el
     color `"Negro"` a partir de `P1..P5 + alto_impacto`) mantiene **`0`
     rechazos en `28/28` corridas** con `93.33%` de robustez.

---

## 2. Matriz maestra comparativa por caso (optimizacion vs produccion)

Comparativa directa del mejor perfil medido con palancas Anthropic frente a la
referencia OpenAI previa en cada caso. El costo de produccion (`Prod / 1k`)
modela **solo inferencia de tarea** (sin profesor ni juez) usando el consumo
real promedio de tokens por llamada registrado en `run.json` y `DEFAULT_PRICING`.

| Caso (Motor) | Mejor perfil Anthropic (Brazo) | Rob Anthropic `[min..max]` (SD / Gap) | Rob Ref OpenAI `[min..max]` (SD / Gap) | Delta Rob | Opt $/run (Anth vs Ref) | Prod / 1k llamadas (Anth vs Ref) | Veredicto operativo |
|---|---|---|---|---:|---|---|---|
| `fast_gate_rule_v1` (DSPy) | `haiku-5-5 high/adap` (`E1.1c`) *(piloto `sonnet-5-5 med` `E5.2`: `88.33%`, `$18.38/1k`)* | **93.33%** `[91.7..95.0]` (`1.49` / `+0.33`) | `gpt-4.1-mini` (n=12): 82.78% `[70.0..88.3]` (`5.33` / `+6.25`) | **`+10.55 pp`** | **`$0.366`** vs `$0.579` (`-37%`) | **`$1.208`** vs `$1.941` (`-38%`) | **Ganador indiscutido** (`+10.55 pp` y `-38%` prod vs `4.1-mini`; supera a `sonnet-5-5 med` por `+5 pp` a `1/15` costo) |
| `fast_gate_descompuesto_v1` (DSPy) | `haiku-5-5 high/adap` (`E5.1`) | 82.67% `[78.3..86.7]` (`2.91` / `+7.64`) | `gpt-5.4-mini` (n=3): 84.44% `[80.0..93.3]` (`6.28` / `+1.39`) | `-1.77 pp` | `$0.627` vs `$1.663` | `$1.985` vs `$5.844` (`-66%`) | **Descartar frente a `rule_v1`** (`E1.1c` le gana `+10.66 pp` y `-39%` prod) |
| `rag_optimization` (GEPA) | `haiku-5-5 low/adap` + `J=haiku-5-5 med` (`E4.4` validado con `J=sonnet`) / `E4.3` | **82.00%** `[75.0..92.5]` (`6.60` / `-3.75`) *(E4.3: **82.50%**)* | `gpt-4.1-mini` (n=14): 62.86% `[50.0..92.5]` (`10.43` / `-3.04`) | **`+19.14..+19.64 pp`** | **`$0.105`** (+`$0.008` audit) vs `$0.449` | **`$0.260`** vs `$0.413` (`-37%`) | **Ganador claro** (`-77%` opt y `-37%` prod vs `4.1-mini`, mismo rango `[75..92.5]` bajo `J=sonnet`) |
| `fast_gate_v1` (DSPy, legacy) | `haiku-5-5 med/adap` (Ref) vs `med/off` (`E6.1`) | 83.79% `[75.0..87.5]` (`E6.1 off`: 77.78% `[70.8..83.3]`) | `gpt-5.4-mini` (n=5): 81.67% `[66.7..87.5]` | `+2.12 pp` (`off`: `-3.89`) | `$0.238` (`off`: `$0.247`) | `$0.649` (`off`: `$0.620`) | **Reemplazar por `fast_gate_rule_v1`** (`E6.1` no elimina `filtro_salida`; `rule_v1` da `93.33%` y `0` rechazos) |
| `sentiment_hard_es` (DSPy) | `haiku-5-5 low/adap` (`E2.5`) | **96.00%** `[93.3..100.0]` (`3.27` / `-10.29`) | `gpt-5.4-mini` (n=5): 90.67% `[80.0..100.0]` (`6.80` / `-17.81`) | **`+5.33 pp`** | **`$0.029`** vs `$0.076` | **`$0.201`** vs `$0.788` (`-74%`) | **Dominancia total** (calidad, estabilidad 2x y costo `-74%`) |
| `fast_gate_v1` (GEPA) | `gpt-4.1-mini` + `R=sonnet high` (`E3a.3`) | **88.33%** `[83.3..91.7]` (`3.12` / `+1.97`) | `R=sonnet med` (n=28): 84.52% `[66.7..95.8]` (`6.76` / `+6.44`) | **`+3.81 pp`** | `$0.330` vs `$0.245` | `$0.800` vs `$0.695` (mismo `T`) | **Ganador en GEPA** (SD `-54%`, cierra sobreajuste; en prod sigue `4.1-mini`) |
| `cv_extraction_v3` (GEPA) | `haiku-5-5 low/adap` (`E2.2`) | **98.34%** `[96.7..99.2]` (`1.05` / `-1.27`) | `gpt-4.1-mini` (n=29): 97.84% `[87.5..99.2]` (`2.10` / `-0.51`) | `+0.50 pp` | **`$0.057`** vs `$0.099` (`-42%`) | **`$0.372`** vs `$0.565` (`-34%`) | **Mas estable y mas barato** (SD 2x menor, `-42%` opt y `-34%` prod) |
| `cv_extraction_v3` (DSPy) | `haiku-5-5 low/adap` (`E2.1`) *(vs `haiku-4-5` `E5.3`: `99.00%`, `$3.057/1k`)* | **98.33%** `[97.5..99.2]` (`0.75` / `+0.34`) | `gpt-4.1-mini` (n=12): 98.47% `[95.8..99.2]` (`0.95` / `-0.47`) | `-0.14 pp` *(vs `4-5`: `-0.67` ruido)* | **`$0.062`** *(vs `$0.315` `4-5`)* vs `$0.104` | **`$0.422`** *(vs `$3.057` `4-5`)* vs `$0.858` | **Paridad de calidad a mitad de costo** (`-51%` prod vs `4.1-mini`, `-86%` vs `haiku-4-5`) |
| `cv_triage_v3` (GEPA) | `haiku-5-5 low/adap` (`E2.3`) | **90.84%** `[87.5..91.7]` (`1.67` / `+9.16`) | `gpt-4.1-mini` (n=29): 87.50% `[70.8..100.0]` (`7.58` / `+9.28`) | **`+3.34 pp`** | **`$0.072`** vs `$0.087` (`-17%`) | **`$0.401`** vs `$0.523` (`-23%`) | **Mas estable y mas barato** (`+3.34 pp`, SD 4.5x menor, `-23%` prod; gap por techo en val=15 `0Y/5N`) |
| `cv_triage_v3` (DSPy) | `haiku-5-5 low/adap` (`E1.2b`) | 98.33% `[95.8..100.0]` (`2.04` / `-1.00`) | `gpt-4.1-mini` (n=12): **100.00%** `[100..100]` (`0.00` / `0.00`) | `-1.67 pp` | **`$0.101`** vs `$0.162` (`-38%`) | **`$0.840`** vs `$1.418` (`-41%`) | **Compromiso calidad/costo** (`haiku-5-5` ahorra `-41%` prod; `4.1-mini` da `+1.67 pp` pagando `+69%`) |
| `cv_profile_v3` (DSPy) | `haiku-5-5 low/adap` (`E1.3b`) | 99.56% `[98.7..100.0]` (`0.56` / `+0.22`) | `gpt-4.1-mini` (n=12): **99.70%** `[98.7..100.0]` (`0.48` / `+0.21`) | `-0.14 pp` | **`$0.150`** vs `$0.229` (`-35%`) | **`$0.904`** vs `$1.742` (`-48%`) | **Empate en techo a mitad de costo** (`haiku-5-5 low` ahorra `-48%` prod y `-35%` opt) |
| `text_to_sql` (GEPA) | `haiku-5-5 low/adap` (`E2.4`) | 76.67% `[66.7..83.3]` (`8.16` / `-26.67`) | `gpt-4.1-mini` (n=2): 83.34% `[66.7..100.0]` (`16.66`) | `-6.67 pp` *(n=2, insuficiente)* | `$0.105` vs `$0.094` | **`$0.140`** vs `$0.233` (`-40%`) | **No concluyente en calidad** (`test=6`, ref `n=2` fuera de `PROTOCOLO_N_SEEDS`; `-40%` prod con `haiku-5-5`) |

> Nota sobre el profesor: en todos los brazos Anthropic puros se utilizo
> `anthropic/claude-sonnet-5-5` (`medium/adaptive`), salvo en `E3a` (`high/adaptive`).
> Tope de acceso de cuenta confirmado el 2026-12-01: `claude-sonnet-5-5`.

---

## 3. Matriz de decision operativa (perfiles recomendados)

Reglas practicas derivadas de la evidencia `E1`-`E6.1` para configurar corridas
nuevas con modelos Anthropic:

| Tipo de tarea / escenario | Estudiante (`TASK`) | Profesor (`REFLECTION`) | Juez (`JUDGE`, si aplica) | Criterio y justificacion |
|---|---|---|---|---|
| **Razonamiento normativo con reglas y precedencia** (ej. `Fast Gate rule`) | `claude-haiku-5-5`, `LLM_EFFORT_TASK=high` (`high/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | - | SHOULD usarse `haiku-5-5 high/adaptive` sobre arquitectura `rule_v1`: `+8.66 pp` sobre `off`, `+10.66 pp` sobre `descompuesto_v1`, `+5.00 pp` sobre `sonnet-5-5 med` (`E5.2`), `SD 1.49`, `0` `filtro_salida` en `28/28` corridas, `$1.21 / 1k fichas` (MUST NOT escalarse a `sonnet-5-5` como estudiante: `15x` costo sin ganancia). |
| **Clasificacion compleja, sentimiento dificil o extraccion con margen** | `claude-haiku-5-5`, `LLM_EFFORT_TASK=low` (`low/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | - | SHOULD arrancar en `low/adaptive`: mejor equilibrio calidad/varianza/latencia; evita el sobre-razonamiento de `medium` y la degradacion de `off`. |
| **Extraccion/clasificacion ya saturada (`99-100%`) con presupuesto acotado** | `claude-haiku-5-5`, `LLM_EFFORT_TASK=low` (`low/adaptive`) *(o `gpt-4.1-mini` solo si exige Azure/OpenAI o `100%` en `CV Triage v3` DSPy)* | `claude-sonnet-5-5`, `medium/adaptive` | - | SHOULD preferirse `haiku-5-5 low/adaptive`: ahorra `34-51%` en produccion frente a `gpt-4.1-mini` (`$0.904` vs `$1.742/1k` en `CV Profile`, `$0.422` vs `$0.858/1k` en `CV Extraction` DSPy) con calidad equivalente dentro del ruido. En `CV Triage v3` DSPy, `gpt-4.1-mini` aporta `+1.67 pp` (`100.0%` vs `98.33%`) a cambio de `+69%` de costo en produccion. |
| **Optimizacion de prompts con reglas complejas en `gepa_standalone`** (sin `CoT` DSPy, ej. `fast_gate_v1` GEPA) | `claude-haiku-5-5` o `gpt-4.1-mini` | `claude-sonnet-5-5`, **`LLM_EFFORT_REFLECTION=high`** | - | SHOULD activarse `R=high` solo en tareas de reglas/rubricas abiertas (`+3.81 pp`, SD `-54%`, cierra gap). MUST NOT activarse por defecto en casos simples (`+28%` a `+34%` costo sin mejora). |
| **RAG — optimizacion recomendada (patron 2 etapas, `E4.4`)** | `claude-haiku-5-5`, `LLM_EFFORT_TASK=low` (`low/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | **`claude-haiku-5-5` (`medium/adaptive`)** en optimizacion + **`claude-sonnet-5-5` (`medium/adaptive`)** en auditoria final de test | SHOULD optimizarse con `J=haiku-5-5` (`$0.105/run`, `-75.2%` vs `E4.3`, juez `-92.9%`) y certificar el candidato final con `J=sonnet-5-5` (`+$0.008/run`): iguala `E4.3` (`82.00%` vs `82.50%`, `[75..92.5]`). MUST NOT compararse scores crudos de `J=haiku-5-5` contra `J=sonnet-5-5` (sesgo `+15.5..+20.5 pp`). |
| **RAG — referencia estricta de juez unico (`E4.3`)** | `claude-haiku-5-5`, `low/adaptive` | `claude-sonnet-5-5`, `medium/adaptive` | `claude-sonnet-5-5`, `medium/adaptive` | MAY usarse cuando se requiere trazabilidad directa por iteracion bajo el mismo juez estricto (`$0.422/run`, `82.50%`). En produccion el estudiante cuesta lo mismo (`$0.255-$0.260 / 1k` consultas). |

---

## 4. Analisis por palanca experimental

### 4.1 Efecto de `thinking` y `effort` en `claude-haiku-5-5` (`E1`, `E2`)

- **Causalidad probada del thinking adaptativo:** en `fast_gate_rule_v1`,
  `off -> low -> medium -> high` produce una mejora monotona en las tres
  metricas: `Rob` (`84.67% -> 87.67% -> 90.00% -> 93.33%`), `Color`
  (`81.33% -> 83.33% -> 87.08% -> 91.33%`) y `alto_impacto P5=Si`
  (`76.92% -> 86.15% -> 90.38% -> 96.92%`). Sin thinking (`off`), `haiku-5-5`
  retrocede al mismo piso de `alto_impacto` y sobreajuste que `gpt-4.1-mini`.
- **Limite del ahorro de `thinking=off` en DSPy `ChainOfThought`:** apagar el
  thinking en `dspy_gepa_poc` NO reduce los output tokens al nivel de OpenAI
  (`431-626` vs `131-308`) porque `ChainOfThought` obliga a redactar el campo
  `reasoning` explicito y el input en espanol (`5,600-7,300` tok/call) domina
  `55-70%` del gasto. En `gepa_standalone` (sin `CoT` forzado), los outputs son
  mucho menores (`64` tok/call en `text_to_sql`, `334` en RAG).
- **Computo de razonamiento vs tamano del modelo (`E1.1c` vs piloto `E5.2`):**
  en `fast_gate_rule_v1`, `claude-sonnet-5-5 medium/adaptive` (`$1.65` piloto
  `baseline_only`, `val=60+test=30`) saturo `val` en `94.17%` pero obtuvo
  **`88.33%`** en test (`Color 83.33%`, `AI P5=Si 84.62%`, `2` `Negro->Rojo`,
  `463` out tok/call, **`$18.38 / 1k fichas`**), por debajo del piso de
  `haiku-5-5 high/adaptive` (`93.33% [91.67..95.00]`, `1,008` out tok/call,
  **`$1.21 / 1k fichas`**). Mas presupuesto de razonamiento en inferencia
  (`effort=high`) sobre `haiku-5-5` supera a un modelo `20x` mas caro en
  `effort=medium` y cierra el gate de `E5.2` como **NO-GO para GEPA `N=3`**
  (ahorro `~$16.50-$19.50 USD`).
- **Contraste generacional `haiku-5-5` vs `haiku-4-5` (`E2.1` vs `E5.3`):**
  sobre `cv_extraction_v3` DSPy (`96` calls tarea + `1` reflexion en ambos),
  `haiku-4-5` parte `20 pp` abajo (`47.73%` vs `67.73%`), iguala `Opt` en
  `98.67%` (`SD 0.00`) y empata en `Rob` (`99.00% [98.33..99.17]` vs `98.33%
  [97.50..99.17]`, `RUIDO`), pero cuesta `5.1x` mas optimizar (`$0.315` vs
  `$0.062/run`) y `7.24x` mas en produccion (`$3.057` vs `$0.422 / 1k CVs`).
  El ratio real (`7.24x`) diverge ~`38%` del ratio de lista (`10.0x`) porque
  `haiku-5-5` tokeniza el espanol `1.43x` mas denso (`2,175` vs `1,525` in/call),
  evidencia directa de que `SPEC-120` MUST calcular costos con tokens reales
  medidos y nunca solo con tarifas de lista.
- **Paralelismo seguro por subproyecto:** `E2` y la tanda `E6.1 + E4.4`
  ejecutaron `dspy_gepa_poc` y `gepa_standalone` en simultaneo (`BATCH_COOLDOWN=5`)
  con `0` esperas `429` y `0` fallas de red.

### 4.2 Arquitectura: razonamiento adaptativo vs descomposicion determinista (`E1.1c` vs `E5.1`)

- La descomposicion `rule_derived_alto` (`fast_gate_descompuesto_v1`: `5`
  preguntas + `8` sub-hechos binarios + `derive_alto_impacto`) habia empatado a
  `rule_v1` bajo modelos OpenAI sin thinking (`~83-84%`) ofreciendo
  auditabilidad por sub-hecho.
- Al pasar a `haiku-5-5 high/adaptive`, esa ventaja se invierte por completo:
  `descompuesto_v1` queda anclado en **`82.67%`** (`gap +7.64 pp`, `4Y/1N`,
  `11,645` in / `1,641` out, `$1.985 / 1k fichas`), mientras `rule_v1` sube a
  **`93.33%`** (`gap +0.33 pp`, `0Y/5N`, `7,035` in / `1,008` out,
  `$1.208 / 1k fichas`).
- Causa tecnica: exigir `8` juicios binarios rigidos + `11` few-shots acumula
  errores en casos frontera (`acotado`, `reversible`, `exposicion_regulatoria`)
  que la regla determinista amplifica, y genera gradiente artificial en el
  valset que lleva a GEPA a sobreajustar.

### 4.3 Profundidad del profesor (`E3a` y omision de `E3b xhigh`)

- Subir `LLM_EFFORT_REFLECTION` de `medium` a `high` en `sonnet-5-5` cuesta
  `+$0.02` a `+$0.08/run` y tiene efecto estrictamente selectivo:
  - **Aporta:** `fast_gate_v1` GEPA (`Rob +3.81 pp`, `SD -54%`, cierra gap de
    `+6.44` a `+1.97 pp`) y `rag_optimization` (`Opt +8.68 pp`, `Rob +4.64 pp`).
  - **No aporta:** `cv_triage_v3` GEPA (`0.00 pp`, empeora gap a `+11.17`,
    `+28%` costo) y `text_to_sql` (`-6.67 pp`, ruido de `val=6/test=6`).
- Por ese motivo `E3b` (`xhigh`) se descarto en bloque y `medium` permanece como
  default del profesor.

### 4.4 Costo de 3 roles en RAG, juez proxy y hallazgo de ingenieria (`E4`)

- **Dinamica de costo en `E4.3`:** pasar el estudiante a `haiku-5-5 low` redujo
  tanto el gasto en tarea (`$0.030 -> $0.019`, `-36%`) como el del profesor
  (`$0.155 -> $0.132`, al partir de un `Base` de `74.75%` en vez de `35.71%`),
  compensando con creces el leve aumento del juez (`$0.264 -> $0.272`, por
  respuestas mas completas). Resultado neto: **`+19.64 pp` de calidad por
  `-5.9%` menos costo de optimizacion (`$0.422` vs `$0.449/run`) y `-38%` menos
  en produccion (`$0.255` vs `$0.413/1k`)**.
- **Juez proxy `haiku-5-5` + validacion cruzada (`E4.4`):** sustituir el juez a
  `haiku-5-5 medium/adaptive` recorto el gasto del juez **`-92.9%`** (`$0.272 ->
  $0.019/run`), redujo las reflexiones de `8.2` a `3.6/run` (`$0.132 ->
  $0.067/run`, `-49.4%`) y llevo el costo total a **`$0.105/run`** (**`-75.2%`**
  vs `E4.3`). Aunque su escala cruda es `+15.5` a `+20.5 pp` mas benevola
  (`Opt 98.75%`, `Rob 97.50%`), la evaluacion cruzada a ciegas de los `5`
  prompts bajo `J=sonnet-5-5 med` confirmo **`82.00% [75.0..92.5]` (`SD 6.60`)**
  en test — paridad practicamente identica a `E4.3` (`82.50% [75.0..92.5]`,
  `SD 6.89`) por `1/4` del costo.
- **Bug de origen detectado, reparado y verificado en vivo (`E4.2`, cierre
  `D-039b`):** `SimpleRAGAdapter` tenia `judge_max_tokens = 200` hardcodeado.
  Quedaba enmascarado bajo `thinking=adaptive` (por la elevacion a `16000` de
  `SPEC-103` FR-006) pero truncaba el 100% de las llamadas JSON en espanol
  (`~210-218` tok Claude) con `LLM_THINKING_JUDGE=off`. Reparado en commit
  `9388c30` elevando el default a `600` y exponiendo `adapter.judge_max_tokens`
  en YAML/Config (`docs/configuracion/YAML_CONFIG_REFERENCE.md`). El piloto `E4.2` post-fix
  (`N=1`, `$0.479`) verifico en API real `70/70` llamadas de `sonnet-5-5` con
  `thinking={"type": "between_tools"}` y `max_tokens=600` con `0` cortes
  `presupuesto` (cerrando `D-039b`), y confirmo que apagar thinking no recorta
  costo (`258` out/call, `$0.282` juez vs `$0.264` en `Ref`).

### 4.5 Rechazos `filtro_salida` en `fast_gate_v1` DSPy (`E6.1`)

- **Thinking amplifica, pero no es causa unica:** en `fast_gate_v1.yaml` (firma
  directa), pasar `haiku-5-5` de `medium/adaptive` (`Ref n=9`) a `medium/off`
  (`E6.1 n=3`) bajo la tasa de `filtro_salida.task` **`-59%`** (`2.02%` ->
  `0.82%` de llamadas, `0/3` `NE` en val/test vs `6/9` con `NE`), pero dejo `3`
  rechazos (`finish_reason=content_filter`) en `1/3` corridas sobre casos
  corporativos benignos (`TC-AS-01`, `TC-PP-01`, `TC-V-01`) tras mutaciones
  GEPA, y degrado `Rob` `-6.01 pp` (`77.78%`, `gap +10.61 pp`) sin ahorro de
  costo (`$0.247` vs `$0.238/run`).
- **Solucion por arquitectura:** el mismo dominio ejecutado mediante
  `flujo_intents_fast_gate_rule_v1.yaml` (`rule_derived`, donde el LLM responde
  `P1..P5 + alto_impacto` y Python deriva `"Negro"`) acumula **`0` rechazos en
  `28/28` corridas** con `haiku-5-5` y alcanza `93.33%` (`E1.1c`). Esto vuelve
  innecesario invertir `~$9.90-$10.80` en `E6.2`/`E6.3` salvo requerimiento
  explicito de mantener la firma directa legacy.

### 4.6 Extension `E5.4` (`2026-12-08`): `sonnet-5-5 (xhigh)` en `rule_zs_predict_v1` como nuevo techo multi-proveedor (`95.00%`, `SD = 0.00`)

Al evaluar `claude-sonnet-5-5` (`high` y `xhigh`) y `claude-haiku-5-5 (high)`
sobre la nueva config promovida `flujo_intents_fast_gate_rule_zs_predict_v1.yaml`
vs `rule_v1` (trazabilidad completa en `docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md`,
`$3.18 USD`, `0` fallbacks, `0` `filtro_salida`), emergieron tres hallazgos clave:

- **Umbral de activacion de thinking en `sonnet-5-5` (`high` vs `xhigh`):**
  igual que en `medium` (`E5.2`: `88.33%`, `463` out/c), en `high` el modelo
  casi no activa thinking adaptativo (`326` out/c en `zs_predict_v1` ->
  `88.33%`; `574` out/c en `rule_v1` -> `86.67%`) y falla `2-3` casos `Negro`.
  Al subir a **`xhigh`**, el output se duplica (`743` out/c en `zs_predict_v1`,
  `1,243` en `rule_v1`) y resuelve todos los `Negro`.
- **Interferencia de few-shots en frontera vs calibracion en modelo liviano:**
  - **`claude-sonnet-5-5 (xhigh)` + `rule_zs_predict_v1` (`N=3`):** alcanza
    **`95.00% [95.00..95.00]` (`SD = 0.00`)**, **`Color 93.33% (28/30 en 3/3)`**,
    **`AI P5=Si = 100.00% (39/39)`**, **`0/3` `Negro->Rojo`** por
    **`$12.21 / 1k fichas`** (`89s`). Supera en **`+5.00 pp`** y **`-53.6%` de
    costo** al mismo `sonnet-5-5 (xhigh)` en `rule_v1` (`90.00%`, `1 N->R`,
    `$26.34/1k`, `160s`), y se convierte en el **nuevo campeon multi-proveedor
    en el techo estructural `95.00% SD=0.00`** (`-22.8%` mas barato y `1.5x` mas
    rapido que `gemini-4-neon low` en `zs_predict_v1`: `$15.82/1k`, `133s`).
  - **`claude-haiku-5-5 (high)` + `rule_zs_predict_v1` (`N=1`):** cae **`-8.33 pp`**
    (`85.00%`, `$0.83/1k`, `2 Rojo->Negro`) frente a `rule_v1` (`E1.1c`:
    `93.33%`, `$1.21/1k`): a diferencia de los modelos razonadores de frontera
    (`sonnet-5-5 xhigh` y Gemini Gen 4), `haiku-5-5` necesita las demos `k=8` +
    `cot` de `rule_v1` para calibrar severidad.
- **Gate GEPA `T=sonnet-5-5 (high)` + `R=gemini-4-neon (high)` cerrado como
  `NO-GO`:** el chequeo `S3` sobre `Val=60` en `rule_zs_predict_v1` dio
  **`97.50%` (`Color 95.0%`, `AI P5=Si = 28/28 = 100%`)**, dejando cero
  gradiente `Negro` para GEPA y haciendo innecesario optimizar cuando
  `sonnet-5-5 (xhigh)` zero-shot ya clava `95.00% SD=0.00`.
- **Regla operativa actualizada en Etapa 4 (`Fast Gate`, multi-proveedor):**
  - **Costo minimo (`$1.21/1k`, `93.33%`):** `claude-haiku-5-5 (high)` + `flujo_intents_fast_gate_rule_v1.yaml`.
  - **Techo absoluto `95.00% SD=0.00` (`0` fuga `Negro`, `$12.21/1k`):** **`claude-sonnet-5-5 (xhigh)` + `flujo_intents_fast_gate_rule_zs_predict_v1.yaml`** (sin GEPA).
  - **Despliegue 100% Gemini (sin Anthropic):** ver `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` (`4-hydrogen low` `$7.52/1k` `93.89%` `0 N->R` / `4-neon low` `$15.82/1k` `95.00% SD=0.00`).

---

## 5. Limites metodologicos y frentes abiertos

- **Tamano de splits test pequenos:** `rag_qa.csv` (`test=2`, saltos discretos
  de `12.5 pp`), `fast_gate_v1.csv` (`test=4`) y `text_to_sql.csv` (`val=6`,
  `test=6`) introducen ruido alto en comparaciones finas. En `E4.3`/`E4.4` el
  salto (`+19 pp`, piso `75%` > media Ref `62.86%`) supera ampliamente esa
  granularidad, pero futuros ajustes finos de RAG o SQL SHOULD ampliar el split
  test primero.
- **Comparabilidad entre jueces distintos (`E4.4`):** los puntajes crudos de
  `J=haiku-5-5` y `J=sonnet-5-5` NO viven en la misma escala (`+15.5..+20.5 pp`
  de desfase). Toda comparativa entre variantes RAG que cambien el juez MUST
  normalizarse evaluando los candidatos finales bajo el mismo juez de
  referencia (`sonnet-5-5`).
- **Estado de brazos en `docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md` (programa
  100% cerrado):**
  1. **Verificacion `E4.2` post-fix completada (`N=1`, `$0.479`):** `D-039b`
     cerrada empiricamente en API real (`0` cortes `presupuesto`, `70/70` juez).
  2. **Cerrados por gate / descartados:** `E5.2` GEPA `N=3` (`~$16.50-$19.50`,
     cerrado NO-GO por piloto `baseline_only`), `E3b` (`xhigh`, descartado tras
     `E3a`) y `E6.2`/`E6.3` (`~$9.90-$10.80`, resueltos por arquitectura
     `rule_derived`).
  3. **Siguiente paso de ingenieria:** capitalizar esta evidencia (`109`
     corridas + `2` auditorias, `$26.91 USD`) implementando
     `specs/SPEC-120-costo-real-por-resolucion.md`.
