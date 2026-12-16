# Analisis de Experimentos — Profesores de gama alta sobre estudiantes simples multi-marca en Fast Gate (`F0`..`F3`)

SSOT de analisis consolidado, veredicto sobre hipotesis (`H1`..`H4`), hallazgos de
generalizacion y seguridad cross-brand, y matriz de decision operativa para la
etapa Fast Gate (`flujo_intents_fast_gate_rule_v1`) combinando profesores de gama
alta (`gemini/gemini-4-carbon`, `gemini/gemini-4-neon`, `azure/gpt-5.4`) con
estudiantes simples de las tres marcas (`azure/gpt-4.1-mini`,
`anthropic/claude-haiku-5-5`, `gemini/gemini-3.5-flash-lite`).

- **Fecha de corte:** 2026-12-07 (`47` corridas de optimizacion registradas en
  CSV — `33` en `budget=90` y `14` en `budget=180` — + pre-vuelo de deployments
  Azure `F0.0`; **`0` esperas `429`**, **`0` truncamientos `presupuesto`**, **`0`
  casos `NE` en test**; stack congelado `dspy==3.5.0`, `gepa==0.1.4`,
  `litellm==1.108.5`, `openai==3.57.0`).
- **Gasto real acumulado:** **`$37.66 USD`** (`$37.6603` en `DEFAULT_PRICING` 2027,
  dentro del techo aprobado de `$26–$46 USD`: `$23.62` en `F0..F2` `budget=90` +
  `$14.04` en `F3` `budget=180`).
- **Separacion de SSOTs (sin duplicacion):**
  - Diseno de brazos, gates, comandos, tablas crudas y trazabilidad completa de
    `Run IDs`: `docs/experiments/PLAN_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`.
  - Programas hermanos de referencia (`E1.1` y `G1.1` en `fast_gate_rule_v1`):
    `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md` y
    `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`.
  - Desacople `LLM_MAX_TOKENS_<ROL>` (cierre `D-043`):
    `specs/SPEC-130-max-tokens-por-rol.md` y `docs/configuracion/LLM_CONFIG.md`.
  - Roles intercambiables y comparabilidad: `specs/SPEC-106-roles-intercambiables.md`
    y `docs/PROTOCOLO_N_SEEDS.md` (`SPEC-100`, `SPEC-111`).
  - Tarifas vigentes (`DEFAULT_PRICING`): `shared/analysis/roi_calculator.py`.

---

## 1. Resumen ejecutivo

Cinco conclusiones con evidencia estadistica (`N=5` en los `6` brazos principales de
`F2`, `N=3..5` en `F1` y `F3`, `47/47` corridas cerradas con exit code `0`):

1. **`SPEC-130` (`LLM_MAX_TOKENS_REFLECTION=65536`) desbloqueo al 100% a
   `gemini-4-carbon` y `gemini-4-neon` en `effort=medium` (`H1` confirmada):**
   - En las **`26/26` corridas con profesores Gemini Gen 4** (`23` con `4-carbon
     med` y `3` con `4-neon med`), se registraron **`0` cortes `presupuesto.reflection`**
     manteniendo `max_tokens: 4000` en `task` sin modificar los YAML. El tope de
     `65536` absorbio llamadas reales de hasta **`31,482` tokens de salida** por
     reflexion (`ca083776`) y **`64,555` tokens** acumulados en `3` reflexiones
     (`ac451bb3`) que habrian truncado bajo los `16k`–`32k` previos (`G3d`).
   - Incidencias operativas menores absorbidas sin perdida de datos: `1` error
     transitorio `503 UNAVAILABLE` de Google AI Studio al inicio de `F0.1b`
     (resuelto en reintento inmediato, `$0`) y `1` timeout HTTP `600s` en una
     reflexion de 2da generacion de `4-carbon` (`ac451bb3`) recuperado
     automaticamente por `call_with_infra_retry`.
2. **Los profesores de gama alta NO rompen el techo del estudiante simple en
   `fast_gate_rule_v1` — ni a `budget=90` ni al duplicar a `budget=180` (`H2` y
   `H4` refutadas):**
   - En `budget=90` (`F1`..`F2`), ningun profesor supero a las referencias previas
     de forma separable del ruido ni acerco a ningun estudiante simple al techo de
     **`claude-haiku-5-5 high/adaptive` (`93.33%`, `SD 1.49`, `gap +0.33`,
     `$1.208 / 1k` en `E1.1c`)**. El mejor promedio multi-marca fue
     `gemini-3.5-flash-lite (low)` + `azure/gpt-5.4` (**`89.00%`**, `SD 3.09`,
     `gap +3.83`, `$2.305 / 1k`), aun `-4.33 pp` debajo de `haiku-5-5 high` y casi
     al doble de costo de produccion.
   - Duplicar el presupuesto a `max_metric_calls: 180` (`F3`, `Rc = 2.00–2.33`
     reflexiones/corrida, 2da generacion activa en los 4 brazos) efectivamente
     destrabo mas mutaciones (`chg=Y` subio de `0/5 -> 1/3` en `haiku+gpt-5.4`,
     `1/5 -> 2/3` en `3.5-lite+gpt-5.4` y `3/5 -> 3/3` en `4.1-mini+4-carbon`),
     **pero no mejoro `Rob` en ningun brazo** (`-2.66 pp` en `haiku+4-carbon`,
     `-1.22 pp` en `3.5-lite+gpt-5.4`, `-0.66 pp` en `4.1-mini+4-carbon`, `+0.33 pp`
     ruido en `haiku+gpt-5.4`), elevando el costo de optimizacion entre **`+37%` y
     `+87%`** y ampliando el `gap` de sobreajuste en `3/4` brazos.
3. **Causa raiz probada por desagregacion `chg=Y` vs `chg=N`: sobreajuste por
   expansion de instrucciones sobre un prompt base ya curado:**
   - En `fast_gate_rule_v1`, la firma inicial (`4,634` caracteres + `8` few-shots)
     ya describe en dos pasos el cuello `alto_impacto` y las reglas de `p3`/`p5`.
     Al mutarlo, `4-carbon` (`6,692–7,660` chars, hasta `10,624`) y `gpt-5.4`
     (`6,654–6,831` chars) especializan el prompt al `valset` (`Opt` sube o se
     sostiene en `90–94%`) **degradando sistematicamente `Rob` y disparando el
     `gap` en test** respecto de las corridas donde el prompt no muto (`chg=N`).
   - Ejemplo mas nitido: en `gpt-4.1-mini` + `gpt-5.4` (`B=90`), las `4/4` corridas
     mutadas (`chg=Y`) cayeron a `Rob 77.08%` (`gap +14.59 pp`), mientras la unica
     sin mutacion (`chg=N`) obtuvo `Rob 85.00%` (`gap +2.50 pp`). Patron analogo en
     `4.1-mini + 4-carbon` (`81.67%` vs `83.33%`), `haiku low + 4-carbon B=180`
     (`81.67%` vs `84.17%`) y `3.5-lite + 4-carbon` (`81.67%` vs `87.91%`).
4. **Asimetria cross-brand real entre profesores (`H3` matizada):**
   - No existe un profesor ganador universal: sobre el estudiante no-razonador
     (`gpt-4.1-mini`), **`gemini-4-carbon med`** supero a `azure/gpt-5.4` por
     **`+3.66 pp`** (`82.33%` vs `78.67%`, menor sobreajuste `+7.84` vs `+12.17`);
     en cambio, sobre el estudiante Gemini (`3.5-flash-lite low`), **`azure/gpt-5.4`**
     supero a `4-carbon med` por **`+2.33 pp`** (`89.00%` vs `86.67%`, `SD 3.09` vs
     `3.94`) a **`-40%` de costo** (`$0.701` vs `$1.159/run`), logrando ademas el
     unico caso `AI(P5=Si) = 100.0%` con mutacion (`232aace7`, `Rob 91.67%`).
   - `gemini-4-neon med` quedo ultimo en `F1` (`77.78%`, `gap +10.56`) y no mostro
     ventaja sobre `4-carbon`, `gpt-5.4` ni `sonnet-5-5 med`.
5. **Hallazgo inedito de seguridad cross-brand (`gemini-4-carbon` -> `claude-haiku-5-5`):**
   - Mientras `haiku-5-5` en `fast_gate_rule_v1` acumulaba **`0` rechazos
     `filtro_salida` en `28/28` corridas** con profesor Anthropic (`E1`/`E5`) y
     **`0/8` corridas** con `azure/gpt-5.4` (`F2.2` + `F3.4`), al ser entrenado por
     **`gemini-4-carbon`** registro **`filtro_salida.task` en `7/10` corridas**
     (`4/5` en `F2.1` + `3/5` en `F3.1`, **`38` rechazos totales**, picos de `17` en
     `faf78594` y `10` en `ef2ffb08`).
   - Auditoria de `candidates.json`: las instrucciones extensas (`10.8k–12.7k` chars)
     redactadas por `4-carbon` introducen enumeraciones explicitas de danos
     ("discriminacion", "baja laboral", restricciones severas) que disparan el
     clasificador de salida de Anthropic en `haiku-5-5`. `SPEC-104` absorbio el
     100% de los rechazos durante la busqueda con **`0` casos `NE` en test**.

---

## 2. Matriz consolidada de resultados (`F0`..`F3` vs referencias)

### 2.1 Comparativa `budget=90` (`flujo_intents_fast_gate_rule_v1.yaml`)

| Estudiante (`TASK`) | Profesor (`REFLECTION`) | Brazo | N | Base | Opt | Rob `[min..max]` | SD | Gap | Color / `AI(P5=Si)` | `chg` | `R_calls` (`R_out/c`) | `$/run` | `Prod / 1k` | Fallas `filtro.T` |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---:|---:|---:|
| *Techo: `haiku-5-5 (high)`* | *`sonnet-5-5 med`* | *`E1.1c`* | *5* | *92.16* | *93.67* | ***93.33%*** *`[91.7..95.0]`* | *1.49* | *+0.33* | *91.3% / 96.9%* | *`0Y/5N`* | *1.1 (1.5k)* | *$0.366* | ***$1.208*** | *0* |
| `3.5-flash-lite (low)` | **`azure/gpt-5.4`** | **`F2.4`** | 5 | 93.50 | 92.83 | **89.00%** `[83.3..91.7]` | 3.09 | **+3.83** | 84.0% / 87.7% | `1Y/4N` | 1.0 (`1,403`) | $0.701 | $2.305 | 0 |
| `3.5-flash-lite (low)` | `4-hydrogen med` *(ref)* | `G1.1a` | 5 | 91.83 | 92.83 | 87.00% `[85.0..88.3]` | 1.25 | +5.83 | 81.3% / 86.2% | `4Y/1N` | 1.8 (`3.8k`) | $0.730 | $2.288 | 0 |
| `3.5-flash-lite (low)` | `gemini-4-carbon med` | **`F2.3`** | 5 | 93.50 | 91.83 | 86.67% `[81.7..93.3]` | 3.94 | +5.17 | 81.3% / 81.5% | `1Y/4N` | 1.2 (`19,743`) | $1.159 | $2.372 | 0 |
| `haiku-5-5 (low)` | `sonnet-5-5 med` *(ref)* | `E1.1b` | 5 | 89.00 | 91.67 | **87.67%** `[83.3..95.0]` | 4.30 | **+4.00** | 83.3% / 86.2% | `3Y/2N` | 1.1 (`1.5k`) | **$0.298** | **$0.962** | 0 |
| `haiku-5-5 (low)` | `gemini-4-carbon med` | **`F2.1`** | 5 | 91.83 | 90.83 | 85.33% `[80.0..90.0]` | 3.23 | +5.50 | 79.3% / 84.6% | `3Y/2N` | 1.6 (`10,066`) | $0.654 | $1.023 | **25** *(4/5)* |
| `haiku-5-5 (low)` | `azure/gpt-5.4` | **`F2.2`** | 5 | 89.17 | 90.17 | 84.67% `[83.3..86.7]` | **1.64** | +5.50 | 81.3% / 80.0% | `0Y/5N` | 1.0 (`1,960`) | $0.315 | $0.978 | 0 |
| `azure/gpt-4.1-mini` | `sonnet-5-5 med` *(ref)* | Ref 30/11 | 12 | 87.29 | 89.03 | **82.78%** `[70.0..88.3]` | 5.56 | **+6.25** | 76.9% / 75.0% | `8Y/4N` | ~1.2 | **$0.579** | **$1.941** | 0 |
| `azure/gpt-4.1-mini` | **`gemini-4-carbon med`** | **`F1.1+F2.5a`** | 5 | 88.83 | 90.17 | **82.33%** `[75.0..88.3]` | 4.29 | +7.84 | 77.3% / 73.9% | `3Y/2N` | 1.0 (`12,271`) | $0.847 | $2.066 | 0 |
| `azure/gpt-4.1-mini` | `azure/gpt-5.4` | **`F1.3+F2.5b`** | 5 | 88.00 | 90.83 | 78.67% `[73.3..85.0]` | 4.27 | +12.17 | 72.0% / 69.2% | `4Y/1N` | 1.0 (`1,775`) | $0.643 | $2.124 | 0 |
| `azure/gpt-4.1-mini` | `gemini-4-neon med` | **`F1.2`** | 3 | 86.94 | 88.33 | 77.78% `[73.3..83.3]` | 4.16 | +10.56 | 68.9% / 71.8% | `3Y/0N` | 1.0 (`6,527`) | $0.677 | $1.991 | 0 |

### 2.2 Efecto de extender presupuesto `budget=90 -> 180` (`F3`, `flujo_intents_fast_gate_rule_b180_v1.yaml`)

| Par `(Estudiante + Profesor)` | Brazo `B=180` | N | `Rob` `B=90 -> B=180` (Delta) | `Gap` `B=90 -> B=180` | `chg` `B=90 -> B=180` | `R_calls` `B=90 -> B=180` | `$/run` `B=90 -> B=180` (`+%`) | Fallas `filtro.T` |
|---|---|---:|---|---|---|---|---|---:|
| `3.5-flash-lite low` + `gpt-5.4` | **`F3.3`** | 3 | `89.00% -> 87.78%` (`-1.22 pp`) | `+3.83 -> +5.28` | `1Y/4N -> 2Y/1N` | `1.00 -> 2.33` | `$0.701 -> $1.008` (`+44%`) | 0 |
| `haiku-5-5 low` + `gpt-5.4` | **`F3.4`** | 3 | `84.67% -> 85.00%` (`+0.33 pp`) | `+5.50 -> +4.17` | `0Y/5N -> 1Y/2N` | `1.00 -> 2.00` | `$0.315 -> $0.433` (`+37%`) | 0 |
| `haiku-5-5 low` + `4-carbon med` | **`F3.1`** | 5 | `85.33% -> 82.67%` (`-2.66 pp`) | `+5.50 -> +7.17` | `3Y/2N -> 3Y/2N` | `1.60 -> 2.20` | `$0.654 -> $0.990` (`+51%`) | **13** *(3/5)* |
| `gpt-4.1-mini` + `4-carbon med` | **`F3.2`** | 3 | `82.33% -> 81.67%` (`-0.66 pp`) | `+7.84 -> +8.61` | `3Y/2N -> 3Y/0N` | `1.00 -> 2.33` | `$0.847 -> $1.588` (`+87%`) | 0 |

---

## 3. Desagregacion diagnostica: mutacion (`chg=Y`) vs conservacion (`chg=N`)

Agrupar las `47` corridas segun si el prompt final muto (`prompt_changed=yes`) o
conservo el prompt inicial (`prompt_changed=no`) aclara por que mas capacidad de
profesor o mas generaciones no movieron el techo en test:

| Presupuesto | Estudiante | Profesor | `chg=Y` (`n`, `Opt -> Rob`, `gap`) | `chg=N` (`n`, `Opt -> Rob`, `gap`) | Delta `Rob` (`Y - N`) |
|---|---|---|---|---|---:|
| `B=90` | `gpt-4.1-mini` | `azure/gpt-5.4` | `n=4`: `91.67 -> 77.08` (`+14.59`) | `n=1`: `87.50 -> 85.00` (`+2.50`) | **`-7.92 pp`** |
| `B=90` | `gpt-4.1-mini` | `gemini-4-carbon med` | `n=3`: `90.56 -> 81.67` (`+8.89`) | `n=2`: `89.59 -> 83.33` (`+6.26`) | `-1.66 pp` |
| `B=90` | `3.5-flash-lite low` | `gemini-4-carbon med` | `n=1`: `91.67 -> 81.67` (`+10.00`) | `n=4`: `91.87 -> 87.91` (`+3.96`) | **`-6.24 pp`** |
| `B=90` | `3.5-flash-lite low` | `azure/gpt-5.4` | `n=1`: `94.17 -> 91.67` (`+2.50`) | `n=4`: `92.50 -> 88.33` (`+4.17`) | `+3.34 pp` |
| `B=90` | `haiku-5-5 low` | `gemini-4-carbon med` | `n=3`: `91.39 -> 86.67` (`+4.72`) | `n=2`: `90.00 -> 83.34` (`+6.66`) | `+3.33 pp` |
| `B=180` | `haiku-5-5 low` | `gemini-4-carbon med` | `n=3`: `90.28 -> 81.67` (`+8.61`) | `n=2`: `89.16 -> 84.17` (`+4.99`) | `-2.50 pp` |
| `B=180` | `haiku-5-5 low` | `azure/gpt-5.4` | `n=1`: `89.17 -> 83.33` (`+5.84`) | `n=2`: `89.16 -> 85.84` (`+3.33`) | `-2.51 pp` |
| `B=180` | `3.5-flash-lite low` | `azure/gpt-5.4` | `n=2`: `92.08 -> 87.50` (`+4.58`) | `n=1`: `95.00 -> 88.33` (`+6.67`) | `-0.83 pp` |

Lectura tecnica: en `6/8` pares con ambas clases observadas, **las mutaciones
aceptadas en `val` generalizan peor a `test` que el prompt curado original**, y
cuando los profesores redactan reglas muy extensas (`6.7k–10.6k` chars vs `4.6k`
base), ademas suben ligeramente el costo de produccion (`Prod / 1k`: `+$0.06` a
`+$0.35 / 1k fichas` por mayor longitud de prompt) sin recompensa en test.

---

## 4. Matriz de decision operativa para `flujo_intents_fast_gate_rule_v1`

| Escenario / restriccion | Estudiante (`TASK`) | Profesor (`REFLECTION`) | Presupuesto GEPA | Criterio y justificacion |
|---|---|---|---|---|
| **Optimo global (produccion multi-proveedor libre)** | **`anthropic/claude-haiku-5-5` (`LLM_EFFORT_TASK=high`)** | `anthropic/claude-sonnet-5-5` (`medium`) | `max_metric_calls: 90` | **MUST mantenerse como perfil canonico (`E1.1c`):** **`93.33%`** (`SD 1.49`, `gap +0.33`, `0` `filtro_salida`), **`$1.208 / 1k fichas`** en produccion y `$0.366/run` en optimizacion. Ningun estudiante simple entrenado por profesor de gama alta (`4-carbon`, `4-neon`, `gpt-5.4`) se acerco a ese techo. |
| **Entorno sin Anthropic (solo Gemini + Azure)** | **`gemini/gemini-3.5-flash-lite` (`LLM_EFFORT_TASK=low`)** | **`azure/gpt-5.4`** | `max_metric_calls: 90` | SHOULD elegirse esta combinacion hibrida (`F2.4`: **`89.00%`**, `SD 3.09`, `gap +3.83`, `$0.701/run` opt, `$2.305/1k` prod): supera a `4-carbon med` (`+2.33 pp`, `-40%` costo) y a `4-hydrogen med` (`+2.00 pp`). |
| **Entorno 100% Azure (sin thinking)** | `azure/gpt-4.1-mini` | `gemini-4-carbon med (65k)` *(si hibrido)* o conservar prompt base | `max_metric_calls: 90` | **MUST NOT optimizarse `gpt-4.1-mini` con `azure/gpt-5.4`** en `fast_gate_rule_v1` (`78.67%`, `gap +12.17`, sobreajuste severo). `4-carbon med` mitiga el dano (`82.33%`) pero sigue `-11.0 pp` abajo de `haiku-5-5 high`. |
| **Combinacion contraindicada (seguridad + costo)** | `anthropic/claude-haiku-5-5` | **`gemini/gemini-4-carbon` (`medium`)** | Cualquiera | **SHOULD NOT emparejarse:** `7/10` corridas dispararon `filtro_salida.task` (`38` rechazos durante GEPA por instrucciones de `10.8k–12.7k` chars con lenguaje sensible), cuesta `2.1x–3.3x` mas optimizar que `sonnet-5-5`/`gpt-5.4` y rinde `-2.3` a `-5.0 pp` menos que `E1.1b`. |
| **Extension `budget=180` (`flujo_intents_fast_gate_rule_b180_v1.yaml`)** | Cualquier estudiante | Cualquier profesor | `max_metric_calls: 180` | **MUST NOT adoptarse por defecto en `rule_v1`:** aumenta el costo de optimizacion `+37%` a `+87%` y empeora el sobreajuste en `3/4` brazos sin mejora de `Rob`. Conservar la config solo como referencia metodologica de `F3`. |

---

## 5. Implicaciones tecnicas y frentes abiertos

- **Validacion en vivo de `SPEC-130`:** `LLM_MAX_TOKENS_REFLECTION=65536` demostro
  en `26/26` corridas que el desacople por rol resuelve definitivamente `D-043`.
  Como nota operativa para futuras corridas con `gemini-4-carbon`, las llamadas de
  reflexion de 2da generacion pueden acercarse al timeout por defecto (`LLM_TIMEOUT=600s`,
  observado en `ac451bb3` tras `~10 min` y recuperado por `call_with_infra_retry`);
  si en otro caso se usa `4-carbon` con prompts extensos, `MAY` elevarse
  `LLM_TIMEOUT=900`.
- **Cuando si invertir en profesores de gama alta:** los resultados de `F0..F3`
  acotan el valor del profesor en casos con **prompt inicial ya altamente curado y
  few-shots** (`fast_gate_rule_v1`, `4.6k` chars + `k=8`). Por contraste, en
  `gepa_standalone` con prompts iniciales minimos (`fast_gate_v1` GEPA en `E3a.3`),
  subir el profesor si aporto `+3.81 pp`. El criterio prescriptivo resultante es:
  invertir primero en **`modelo + effort` del estudiante** y en la **arquitectura
  del flujo** (`rule_derived`); escalar el profesor solo cuando el prompt inicial es
  espartano y el estudiante ya tiene capacidad para ejecutar reglas mas finas.
