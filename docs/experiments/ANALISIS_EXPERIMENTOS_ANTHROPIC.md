# Analisis de Experimentos Anthropic (`E1` a `E5.1`) — Hallazgos y Matriz de Decision

SSOT de analisis consolidado, comparativa de calidad/estabilidad/costos
(optimizacion vs produccion) y guia prescriptiva de configuracion para modelos
`anthropic/` en `dspy_gepa_poc` y `gepa_standalone`.

- **Fecha de corte:** 2026-12-03 (`95` corridas ejecutadas en `E1`, `E2`, `E3a`,
  `E4.1`/`E4.3` y `E5.1`; gasto real acumulado **`$20.98 USD`**; stack
  congelado `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`).
- **Separacion de SSOTs (sin duplicacion):**
  - Diseno de brazos, hipotesis, comandos, tablas crudas por brazo y
    trazabilidad de `Run IDs`: `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md`.
  - Matriz tecnica de `effort`, `thinking` y `max_tokens`:
    `specs/SPEC-103-proveedor-anthropic.md` y `docs/LLM_CONFIG.md`.
  - Comparabilidad `SPEC-100`/`SPEC-111` y protocolo de `N` seeds:
    `docs/PROTOCOLO_N_SEEDS.md`.
  - Tarifas oficiales usadas para costo de produccion:
    `shared/analysis/roi_calculator.py` (`DEFAULT_PRICING`:
    `claude-haiku-5-5` `$0.10/$0.50`, `claude-sonnet-5-5` `$2.00/$10.00`,
    `gpt-4.1-mini` `$0.15/$0.60`, `gpt-5.4-mini` `$0.75/$4.50` por 1M tokens).
  - Deuda preventiva y log SDD: `historial/sdd.md` (`D-039`).

---

## 1. Resumen ejecutivo

Seis conclusiones transversales con evidencia estadistica (`N=5` por brazo, `0`
esperas `429` y `0` casos `NE` en test en las `95` corridas):

1. **`claude-haiku-5-5` con razonamiento adaptativo rompe los techos de dominio
   mas dificiles del repo:**
   - En `flujo_intents_fast_gate_rule_v1` (`E1.1c`), `haiku-5-5 high/adaptive`
     alcanza **`93.33%`** de robustez (`Color 91.33%`, `alto_impacto P5=Si
     96.92%`, `SD 1.49`, `gap +0.33`), **`+10.55 pp`** sobre `gpt-4.1-mini`
     (`82.78%`) con rangos totalmente disjuntos.
   - En `RAG Optimization` (`E4.3`), `haiku-5-5 low/adaptive` alcanza
     **`82.50%`** (`+19.64 pp` sobre `gpt-4.1-mini` `62.86%`, piso `75.00%`),
     costando menos optimizar (`$0.422` vs `$0.430/run`).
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
5. **Paradoja de costo real (`haiku-5-5` vs `gpt-4.1-mini`):**
   - Aunque `haiku-5-5` es mas barato por token de lista (`$0.10/$0.50` vs
     `$0.15/$0.60`), tokeniza el espanol ~`1.7x-1.84x` mas denso y genera mas
     tokens de salida por thinking (y `ChainOfThought` en DSPy).
   - Consecuencia practica: en tareas donde `gpt-4.1-mini` ya satura en
     `99-100%` (`CV Triage/Profile` DSPy), `gpt-4.1-mini` sigue siendo mas
     barato en produccion; donde existe brecha de calidad o estabilidad
     (`Fast Gate`, `RAG`, `Sentiment`, `GEPA CV Extraction/Triage`), `haiku-5-5`
     domina con un sobrecosto marginal de centavos cada `1,000` llamadas (o
     incluso menor costo).
6. **Economia asimetrica del juez en RAG (`E4`):**
   - El juez `sonnet-5-5` representa `~60-64%` del costo de optimizacion
     (`$0.26-$0.27/run`), pero **no corre en produccion**.
   - Bajar `effort` (`E4.1`) ahorra apenas **`-2.0%`** y apagar `thinking`
     (`E4.2`, destrabado con el fix `judge_max_tokens=600`) tiene un techo
     fisico de ahorro de `~5-15%` porque ~40% es input fijo y ~200 tokens son
     JSON visible en espanol. La unica palanca de ahorro de orden de magnitud en
     optimizaciones masivas es cambiar el **modelo juez a `haiku-5-5`** (`~-90%`
     en juez, validando calibracion).

---

## 2. Matriz maestra comparativa por caso (optimizacion vs produccion)

Comparativa directa del mejor perfil medido con palancas Anthropic frente a la
referencia OpenAI previa en cada caso. El costo de produccion (`Prod / 1k`)
modela **solo inferencia de tarea** (sin profesor ni juez) usando el consumo
real promedio de tokens por llamada registrado en `run.json` y `DEFAULT_PRICING`.

| Caso (Motor) | Mejor perfil Anthropic (Brazo) | Rob Anthropic `[min..max]` (SD / Gap) | Rob Ref OpenAI `[min..max]` (SD / Gap) | Delta Rob | Opt $/run (Anth vs Ref) | Prod / 1k llamadas (Anth vs Ref) | Veredicto operativo |
|---|---|---|---|---:|---|---|---|
| `fast_gate_rule_v1` (DSPy) | `haiku-5-5 high/adap` (`E1.1c`) | **93.33%** `[91.7..95.0]` (`1.49` / `+0.33`) | `gpt-4.1-mini` (n=12): 82.78% `[70.0..88.3]` (`5.33` / `+6.25`) | **`+10.55 pp`** | `$0.366` vs `$0.231` | `$1.208` vs `$0.728` (`+$0.48/1k`) | **Ganador claro** (rangos disjuntos, cierra gap, SD 3.6x menor) |
| `fast_gate_descompuesto_v1` (DSPy) | `haiku-5-5 high/adap` (`E5.1`) | 82.67% `[78.3..86.7]` (`2.91` / `+7.64`) | `gpt-5.4-mini` (n=3): 84.44% `[80.0..93.3]` (`6.28` / `+1.39`) | `-1.77 pp` | `$0.627` vs `$1.663` | `$1.985` vs `$5.844` (`-66%`) | **Descartar frente a `rule_v1`** (`E1.1c` le gana `+10.66 pp` y `-39%` prod) |
| `rag_optimization` (GEPA) | `haiku-5-5 low/adap` + `J=sonnet med` (`E4.3`) | **82.50%** `[75.0..92.5]` (`6.89` / `+1.25`) | `gpt-4.1-mini` (n=14): 62.86% `[50.0..92.5]` (`10.43` / `-3.04`) | **`+19.64 pp`** | **`$0.422`** vs `$0.430` | `$0.255` vs `$0.155` (`+$0.10/1k`) | **Ganador claro** (`+19.6 pp`, piso `75%` > media Ref, menor costo opt) |
| `sentiment_hard_es` (DSPy) | `haiku-5-5 low/adap` (`E2.5`) | **96.00%** `[93.3..100.0]` (`3.27` / `-10.29`) | `gpt-5.4-mini` (n=5): 90.67% `[80.0..100.0]` (`6.80` / `-17.81`) | **`+5.33 pp`** | **`$0.029`** vs `$0.076` | **`$0.201`** vs `$0.788` (`-74%`) | **Dominancia total** (calidad, estabilidad 2x y costo `-74%`) |
| `fast_gate_v1` (GEPA) | `gpt-4.1-mini` + `R=sonnet high` (`E3a.3`) | **88.33%** `[83.3..91.7]` (`3.12` / `+1.97`) | `R=sonnet med` (n=28): 84.52% `[66.7..95.8]` (`6.76` / `+6.44`) | **`+3.81 pp`** | `$0.268` vs `$0.192` | `$0.300` vs `$0.260` (mismo `T`) | **Ganador en GEPA** (SD `-54%`, cierra sobreajuste; en prod sigue `4.1-mini`) |
| `cv_extraction_v3` (GEPA) | `haiku-5-5 low/adap` (`E2.2`) | **98.34%** `[96.7..99.2]` (`1.05` / `-1.27`) | `gpt-4.1-mini` (n=29): 97.84% `[87.5..99.2]` (`2.10` / `-0.51`) | `+0.50 pp` | **`$0.057`** vs `$0.061` | `$0.372` vs `$0.212` | **Mas estable y mas barato optimizar** (SD 2x menor; `4.1-mini` mas barato en prod) |
| `cv_extraction_v3` (DSPy) | `haiku-5-5 low/adap` (`E2.1`) | **98.33%** `[97.5..99.2]` (`0.75` / `+0.34`) | `gpt-4.1-mini` (n=12): 98.47% `[95.8..99.2]` (`0.95` / `-0.47`) | `-0.14 pp` | `$0.061` vs `$0.052` | `$0.422` vs `$0.322` | **Empate en calidad** (rango 2x mas ajustado en `haiku-5-5`) |
| `cv_triage_v3` (GEPA) | `haiku-5-5 low/adap` (`E2.3`) | **90.84%** `[87.5..91.7]` (`1.67` / `+9.16`) | `gpt-4.1-mini` (n=29): 87.50% `[70.8..100.0]` (`7.58` / `+9.28`) | **`+3.34 pp`** | `$0.072` vs `$0.049` | `$0.401` vs `$0.196` | **Mucho mas estable** (SD 4.5x menor; gap por techo en val=15 `0Y/5N`) |
| `cv_triage_v3` (DSPy) | `haiku-5-5 low/adap` (`E1.2b`) | 98.33% `[95.8..100.0]` (`2.04` / `-1.00`) | `gpt-4.1-mini` (n=12): **100.00%** `[100..100]` (`0.00` / `0.00`) | `-1.67 pp` | `$0.101` vs `$0.061` | `$0.840` vs `$0.532` | **Mantener `gpt-4.1-mini`** si el objetivo es costo minimo en tarea saturada |
| `cv_profile_v3` (DSPy) | `haiku-5-5 low/adap` (`E1.3b`) | 99.56% `[98.7..100.0]` (`0.56` / `+0.22`) | `gpt-4.1-mini` (n=12): **99.70%** `[98.7..100.0]` (`0.48` / `+0.21`) | `-0.14 pp` | `$0.150` vs `$0.111` | `$0.904` vs `$0.653` | **Empate en techo** (`gpt-4.1-mini` `-28%` en prod; si es Anthropic puro, usar `low`) |
| `text_to_sql` (GEPA) | `haiku-5-5 low/adap` (`E2.4`) | 76.67% `[66.7..83.3]` (`8.16` / `-26.67`) | `gpt-4.1-mini` (n=2): 83.34% `[66.7..100.0]` (`16.66`) | `-6.67 pp` *(ruido)* | `$0.105` vs `$0.079` | `$0.140` vs `$0.087` | **No concluyente** (`test=6` con exact-match; no mejoro con `R=high` en `E3a.1`) |

> Nota sobre el profesor: en todos los brazos Anthropic puros se utilizo
> `anthropic/claude-sonnet-5-5` (`medium/adaptive`), salvo en `E3a` (`high/adaptive`).
> Tope de acceso de cuenta confirmado el 2026-12-01: `claude-sonnet-5-5`.

---

## 3. Matriz de decision operativa (perfiles recomendados)

Reglas practicas derivadas de la evidencia `E1`-`E5.1` para configurar corridas
nuevas con modelos Anthropic:

| Tipo de tarea / escenario | Estudiante (`TASK`) | Profesor (`REFLECTION`) | Juez (`JUDGE`, si aplica) | Criterio y justificacion |
|---|---|---|---|---|
| **Razonamiento normativo con reglas y precedencia** (ej. `Fast Gate rule`) | `claude-haiku-5-5`, `LLM_EFFORT_TASK=high` (`high/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | - | SHOULD usarse `high/adaptive` sobre arquitectura directa (`rule_v1`): `+8.66 pp` sobre `off`, `+10.66 pp` sobre `descompuesto_v1`, `SD 1.49`, `$1.21 / 1k fichas`. |
| **Clasificacion compleja, sentimiento dificil o extraccion con margen** | `claude-haiku-5-5`, `LLM_EFFORT_TASK=low` (`low/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | - | SHOULD arrancar en `low/adaptive`: mejor equilibrio calidad/varianza/latencia; evita el sobre-razonamiento de `medium` y la degradacion de `off`. |
| **Extraccion/clasificacion ya saturada (`99-100%`) con presupuesto acotado** | `gpt-4.1-mini` (hibrido) o `claude-haiku-5-5 low/adaptive` (Anthropic puro) | `claude-sonnet-5-5`, `medium/adaptive` | - | Si el cliente exige Anthropic puro, `low/adaptive` iguala techo; si admite hibrido, `gpt-4.1-mini` ahorra `25-45%` en produccion por menor densidad de tokens en espanol. |
| **Optimizacion de prompts con reglas complejas en `gepa_standalone`** (sin `CoT` DSPy, ej. `fast_gate_v1` GEPA) | `claude-haiku-5-5` o `gpt-4.1-mini` | `claude-sonnet-5-5`, **`LLM_EFFORT_REFLECTION=high`** | - | SHOULD activarse `R=high` solo en tareas de reglas/rubricas abiertas (`+3.81 pp`, SD `-54%`, cierra gap). MUST NOT activarse por defecto en casos simples (`+37%` costo sin mejora). |
| **RAG — produccion y optimizacion estandar (`budget ~60`)** | `claude-haiku-5-5`, `LLM_EFFORT_TASK=low` (`low/adaptive`) | `claude-sonnet-5-5`, `medium/adaptive` | `claude-sonnet-5-5`, `medium/adaptive` | `E4.3` gana `+19.64 pp` (`82.50%`) costando menos optimizar (`$0.422/run`) y solo `$0.255 / 1k` consultas en prod. MAY sumarse `R=high` (`+$0.04/run`) para buscar techo sobre `82.50%`. |
| **RAG — escalado masivo de optimizacion (datasets grandes / budgets altos)** | `claude-haiku-5-5`, `low/adaptive` | `claude-sonnet-5-5`, `medium/adaptive` | Evaluar **`claude-haiku-5-5`** (`medium`/`high`) validado en test contra `sonnet-5-5` | Bajar `effort`/`thinking` en `sonnet-5-5` ahorra solo `2-15%`; cambiar el modelo juez a `haiku-5-5` es la unica palanca que recorta el costo del juez `~90%` (`-60%` total de corrida). |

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
- **Paralelismo seguro por subproyecto:** `E2` ejecuto `dspy_gepa_poc` y
  `gepa_standalone` en simultaneo (`25` corridas en `65 min`, `BATCH_COOLDOWN=5`)
  con `0` esperas `429` y `0` fallas.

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
    `+37%` costo) y `text_to_sql` (`-6.67 pp`, ruido de `val=6/test=6`).
- Por ese motivo `E3b` (`xhigh`) se descarto en bloque y `medium` permanece como
  default del profesor.

### 4.4 Costo de 3 roles en RAG y hallazgo de ingenieria (`E4`)

- **Dinamica de costo en `E4.3`:** pasar el estudiante a `haiku-5-5 low` subio
  levemente el gasto en tarea (`$0.011 -> $0.019`) y en juez (`$0.264 ->
  $0.272`, por respuestas mas completas del estudiante), pero **redujo el gasto
  del profesor** (`$0.155 -> $0.132`) al partir de un `Base` de `74.75%` en vez
  de `35.71%`. Resultado neto: **`+19.64 pp` de calidad por `-1.8%` menos costo
  de optimizacion (`$0.422` vs `$0.430/run`)**.
- **Bug de origen detectado y reparado (`E4.2`):** `SimpleRAGAdapter` tenia
  `judge_max_tokens = 200` hardcodeado. Quedaba enmascarado bajo
  `thinking=adaptive` (por la elevacion a `16000` de `SPEC-103` FR-006) pero
  truncaba el 100% de las llamadas JSON en espanol (`~210-218` tok Claude) con
  `LLM_THINKING_JUDGE=off`. Reparado en commit `9388c30` elevando el default a
  `600` y exponiendo `adapter.judge_max_tokens` en YAML/Config (documentado en
  `docs/YAML_CONFIG_REFERENCE.md`, deuda preventiva `D-039` en
  `historial/sdd.md`).

---

## 5. Limites metodologicos y frentes abiertos

- **Tamano de splits test pequenos:** `rag_qa.csv` (`test=2`, saltos discretos
  de `12.5 pp`) y `text_to_sql.csv` (`val=6`, `test=6`) introducen ruido alto en
  comparaciones finas. En `E4.3` el salto (`+19.64 pp`, piso `75%` > media Ref
  `62.86%`) supera ampliamente esa granularidad, pero futuros ajustes finos de
  RAG o SQL SHOULD ampliar el split test primero.
- **Brazos pendientes en `docs/plans/PLAN_EXPERIMENTOS_ANTHROPIC.md` (priorizados
  por retorno sobre costo):**
  1. **`E6.1` (`~$0.65`, `N=3`):** aislar si los rechazos `filtro_salida` en
     `fast_gate_v1` (DSPy) se disparan en thinking (`haiku-5-5 off`) antes de
     evaluar `E6.2`/`E6.3` (`~$4.20-$5.70` cada uno).
  2. **Piloto `baseline_only` de `E5.2` (`~$0.60-$0.80`):** medir si
     `sonnet-5-5` supera el `93.33%` de `haiku-5-5 high` en `fast_gate_rule_v1`
     antes de comprometer `~$16.50-$19.50` de un lote GEPA `N=3`.
  3. **Opcional `E4.4` (`~$0.85`, `N=5`):** validar `claude-haiku-5-5` como juez
     RAG (unica via para `-60%` de costo total en optimizaciones RAG grandes).
  4. **`E5.3` (`~$2.00`, `N=5`):** contraste formal `claude-haiku-4-5` vs
     `claude-haiku-5-5` en `cv_extraction_v3` como insumo para `SPEC-120`.
  5. **Opcional `E4.2` post-fix (`~$0.40` piloto `N=1`):** verificacion empirica
     en API real de `between_tools` con `judge_max_tokens=600` (cierra `D-039b`).
