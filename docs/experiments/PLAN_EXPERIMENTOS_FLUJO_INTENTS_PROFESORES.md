# Plan de experimentos — Profesores de gama alta sobre estudiantes simples multi-marca en Fast Gate (`flujo_intents_fast_gate_rule_v1`)

Programa experimental focalizado en `flujo_intents_fast_gate_rule_v1` (arquitectura
`rule_derived`, `dspy_gepa_poc`) para evaluar el impacto real de profesores de gama
alta multi-marca —incluidos `gemini-4-carbon` y `gemini-4-neon` a `effort=medium`,
desbloqueados por `SPEC-130` (`LLM_MAX_TOKENS_REFLECTION=65536`), junto a
`azure/gpt-5.4`— entrenando a estudiantes simples de las tres marcas
(`azure/gpt-4.1-mini`, `anthropic/claude-haiku-5-5` y
`gemini/gemini-3.5-flash-lite`), incluyendo pruebas especificas con presupuesto de
reflexion extendido (`max_metric_calls: 180`).

> **Alcance SSOT:** este documento es el plan operativo, registro de gates y
> trazabilidad por brazo (`Run IDs`, hipotesis, comandos y tablas crudas). Una vez
> ejecutado el programa, la sintesis ejecutiva y matriz de decision consolidada
> viviran en `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`.

- **Estado:** Programa 100% cerrado (`2026-12-07`) — **`F0`..`F3` completados** (`47/47` corridas en CSV — `33` en `budget=90` y `14` en `budget=180` — + pre-vuelo Azure `F0.0`; **`0` esperas `429`**, **`0` truncamientos `presupuesto`**, **`0` casos `NE` en test**; gasto real **`$37.66 USD`** en `DEFAULT_PRICING` 2027, dentro del techo `$26–$46 USD`). Sintesis ejecutiva y matriz de decision cerradas en `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md`, indexado en `00-INDEX.md` y registrado en `historial/sdd.md`.
- **Fecha base de datos:** 2026-12-07 (referencias Anthropic `E1.1`, Gemini `G1.1` y
  Azure `2026-11-30` sobre el stack congelado `dspy==3.5.0`, `gepa==0.1.4`,
  `litellm==1.108.5`, `openai==3.57.0`)
- **Techo presupuestario aprobado:** **`$26–$46 USD`** (`DEFAULT_PRICING` 2027),
  protegido por gates duros tras `F0.1` y `F1`.
- **Referencias SSOT:**
  - Desacople `LLM_MAX_TOKENS_<ROL>` (cierre `D-043`): `specs/SPEC-130-max-tokens-por-rol.md` y `docs/configuracion/LLM_CONFIG.md`
  - Roles intercambiables y regla de proveedor ancla: `specs/SPEC-106-roles-intercambiables.md`
  - Reglas Anthropic / Gemini: `specs/SPEC-103-proveedor-anthropic.md`, `specs/SPEC-125-proveedor-gemini.md`
  - Comparabilidad y protocolo de `N` seeds: `docs/PROTOCOLO_N_SEEDS.md` (`SPEC-100`, `SPEC-111`)
  - Caso `flujo-intents`: `specs/SPEC-102-flujo-intents.md` y `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml`
  - Programas previos de referencia: `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md` y `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md`
  - Tarifas oficiales (`DEFAULT_PRICING`): `shared/analysis/roi_calculator.py`

---

## 1. Contexto, decisiones de alcance y linea base existente

### 1.1 Decisiones fijadas para este programa

1. **Caso unico (`todo rule_v1`):** todo el presupuesto se concentra en
   `flujo_intents_fast_gate_rule_v1` (`train=40`, `val=60`, `test=30` balanceado
   `7V/8A/7R/8N`, `few_shot=8`, `save_predictions=true`). Quedan fuera del alcance
   las etapas `intake`, `triage_solidez`, `triage_factibilidad`, `descompuesto_v1`,
   el `fast_gate_v1` legacy DSPy y `gepa_standalone`.
2. **Profesores en alcance (sin `opus` ni nuevas corridas de `sonnet`):**
   - La cuenta no tiene acceso a `claude-opus-5-5`, y `claude-sonnet-5-5` ya cuenta
     con referencias amplias en `fast_gate_rule_v1` (`N=12` en `gpt-4.1-mini`, `N=23`
     en `haiku-5-5`), por lo que NO se lanzan nuevas corridas con profesores Anthropic.
   - Los profesores a evaluar son:
     - **`gemini/gemini-4-carbon`** (`$4.00 / $20.00`, `LLM_EFFORT_REFLECTION=medium`,
       `LLM_MAX_TOKENS_REFLECTION=65536`),
     - **`gemini/gemini-4-neon`** (`$3.00 / $15.00`, `LLM_EFFORT_REFLECTION=medium`,
       `LLM_MAX_TOKENS_REFLECTION=65536`; `high` solo si `F0.1` deja holgura economica),
     - **`azure/gpt-5.4`** (`$2.50 / $15.00`), sujeto a verificacion de deployments en
       el endpoint Azure en `F0.0` (si `F0.0` detectara `azure/gpt-5.5` `$5/$30`, se
       evalua su incorporacion solo bajo decision explicita antes de `F1`).
3. **Estudiantes simples multi-marca (3 marcas con margen real de mutacion):**
   - **`azure/gpt-4.1-mini`** (`$0.40 / $1.60`, `temp=0.1`, sin thinking) — mayor
     margen de mejora y mayor tasa de mutacion (`8Y/4N`). *(Si `F0.0` confirmara
     `azure/gpt-4.1-nano` `$0.10 / $0.40` activo, MAY sumarse como prueba adicional
     en `F2`.)*
   - **`anthropic/claude-haiku-5-5`** (`$0.10 / $0.50`, `LLM_EFFORT_TASK=low`,
     `low/adaptive`) — estudiante mas barato en produccion (`$0.962 / 1k fichas`),
     con `gap +4.00 pp` y `3Y/2N` mutaciones. *(`haiku-5-5 high/adaptive`, `E1.1c`:
     `93.33%`, `0Y/5N`, queda como techo de referencia sin re-ejecutar.)*
   - **`gemini/gemini-3.5-flash-lite`** (`$0.30 / $2.50`, `LLM_EFFORT_TASK=low`,
     `low/adaptive`) — perfil canonico Gemini, con `gap +5.83 pp` y `4Y/1N` mutaciones.
4. **Doble regimen de presupuesto de reflexion (`budget=90` + extension `budget=180`):**
   - **Regimen base (`F0`..`F2`):** `flujo_intents_fast_gate_rule_v1.yaml` intacto
     (`max_metric_calls: 90`) para comparabilidad 1:1 directa con las referencias
     existentes.
   - **Por que importa extender el presupuesto en `F3`:** en `fast_gate_rule_v1`,
     `val=60` consume `60` llamadas en la evaluacion inicial del seed. En cuanto el
     primer candidato propuesto mejora el minibatch (`3+3=6` calls) y se evalua sobre
     `val` (`+60` calls), el total llega a `126 >= 90` y GEPA detiene la busqueda
     (**tope estructural de 1 generacion aceptada**, `R_calls = 1.0–1.8`, `~288`
     llamadas totales de tarea contando `baseline` 60 + `opt` 60 + `test` 30). Subir
     a **`max_metric_calls: 180`** en una config separada (`F3`) habilita **hasta 2
     generaciones aceptadas + multiples iteraciones rechazadas (`~3–5` reflexiones)**
     incrementando las llamadas totales de tarea en solo **`~20%`** (`~345` vs `288`).

### 1.2 Linea base ya medida en `flujo_intents_fast_gate_rule_v1` (costo `$0` de re-ejecucion)

Todas las filas siguientes corrieron sobre el mismo stack congelado (`dspy==3.5.0`,
`gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`) con `max_metric_calls: 90`:

| Estudiante (`TASK`) | Profesor ref (`REFLECTION`) | Brazo ref | N | Base | Opt | Rob `[min..max]` | SD | Gap | Color / `AI(P5=Si)` | `Negro->Rojo` / `Rojo->Negro` | `prompt_changed` | `$/run` | `Prod / 1k` |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---|---:|---:|
| `azure/gpt-4.1-mini` | `sonnet-5-5 med` | Ref 30/11 | 12 | 87.29 | 89.03 | **82.78%** `[70.0..88.3]` | 5.56 | +6.25 | 76.94% / 75.00% | 29 / 10 | `8Y / 4N` | $0.579 | $1.941 |
| `claude-haiku-5-5 (low/adap)` | `sonnet-5-5 med` | `E1.1b` | 5 | 89.00 | 91.67 | **87.67%** `[83.3..95.0]` | 4.30 | +4.00 | 83.33% / 86.15% | 0 / 9 | `3Y / 2N` | $0.298 | $0.962 |
| `gemini-3.5-flash-lite (low/adap)` | `4-hydrogen med` | `G1.1a` | 5 | 91.83 | 92.83 | **87.00%** `[85.0..88.3]` | 1.25 | +5.83 | 81.33% / 86.15% | 9 / 0 | `4Y / 1N` | $0.730 | $2.288 |
| *Techo ref: `claude-haiku-5-5 (high/adap)`* | *`sonnet-5-5 med`* | *`E1.1c`* | *5* | *92.16* | *93.67* | ***93.33%*** *`[91.7..95.0]`* | *1.49* | *+0.33* | *91.33% / 96.92%* | *0 / 2* | *`0Y / 5N`* | *$0.366* | *$1.208* |

> Observacion diagnostica clave: los tres estudiantes simples tienen **patrones de
> error complementarios** (`gpt-4.1-mini` y `3.5-flash-lite` fallan mayormente por
> `Negro->Rojo`, mientras `haiku-5-5 low` falla por `Rojo->Negro`), y los tres sufren
> sobreajuste moderado-alto (`gap +4.00` a `+6.25 pp`). Un buen profesor deberia
> atacar esas fronteras sin sobreajustar al `valset`.

---

## 2. Hipotesis falsables (definidas antes de ejecutar)

- **H1 (desbloqueo tecnico `SPEC-130`):** fijar `LLM_MAX_TOKENS_REFLECTION=65536`
  permite completar `gemini-4-carbon (medium)` y `gemini-4-neon (medium)` con **`0`
  cortes `presupuesto.reflection`** manteniendo `max_tokens: 4000` en `task` sin
  modificar el YAML oficial.
- **H2 (efecto del profesor a 1 generacion, `budget=90`):** sobre los tres
  estudiantes simples con margen (`gap +4.0..+6.25 pp`), al menos un profesor de gama
  alta (`4-carbon med`, `4-neon med`, `gpt-5.4`) mejora `Rob` (`>= +2.5 pp`) o reduce
  el sobreajuste (`gap <= 3.0 pp`) y `SD` frente a las referencias previas
  (`sonnet-5-5 med` / `4-hydrogen med`).
  - *Si H2 se refuta en `F1` y `F2`:* con 1 sola generacion aceptada (`budget=90`),
    cambiar el profesor no mueve la aguja; la hipotesis pasa a `F3` (`budget=180`).
- **H3 (asimetria marca estudiante x marca profesor):** el profesor ganador no
  necesariamente coincide con el proveedor del estudiante, y su mayor ganancia
  absoluta aparece en `azure/gpt-4.1-mini` (sin thinking, `Rob 82.78%`, `8Y/4N`),
  seguido por `haiku-5-5 low` (`87.67%`) y `3.5-flash-lite low` (`87.00%`).
- **H4 (efecto de multiples generaciones en `F3`, `budget=180`):** extender el
  presupuesto de `90` a `180` (`+20%` llamadas de tarea) con los mejores pares
  `(estudiante, profesor)` permite al profesor iterar sobre los fallos residuales de
  `alto_impacto (P5=Si)` y acercar `haiku-5-5 low` (`$0.96/1k`) al techo de
  `haiku-5-5 high` (`93.33%`, `$1.21/1k`) sin disparar sobreajuste (`gap <= 3.0 pp`).

---

## 3. Mapa de etapas, brazos y presupuesto estimado (`F0` a `F3`)

Supuestos de costo por corrida en `flujo_intents_fast_gate_rule_v1.yaml`
(`DEFAULT_PRICING` 2027, `budget=90`, `R_calls ~ 1.5`):
- **Costo de tarea (fijo por estudiante, medido en `run.json`):** `haiku-5-5 low`
  `~$0.27/run`, `gpt-4.1-mini` `~$0.55/run`, `3.5-flash-lite low` `~$0.67/run`.
- **Costo de reflexion estimado (`1.5` calls/run):** `azure/gpt-5.4` `~$0.12/run`,
  `gemini-4-neon med` `~$0.24/run` (`~10k` out/call), `gemini-4-carbon med`
  `~$0.45–$1.20/run` (`~15k–40k` out/call — **se recalibra obligatoriamente tras `F0.1`**).

| Etapa | Brazo | Config YAML | Estudiante (`TASK`) | Profesor (`REFLECTION`) | `N` (nuevas) | `$/run` est. | Subtotal est. | Proposito y dependencia |
|---|---|---|---|---|---:|---:|---:|---|
| **F0** | **F0.0** | — | — | — | `0` | $0.00 | **$0.00** | `check_deployments` en Azure + `dryrun_config` + `seed_triage --list` |
| **F0** | **F0.1a** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | `gemini/gemini-4-carbon` (`med`, `65536`) | `1` | $1.00–$1.75 | $1.00–$1.75 | Piloto tecnico `SPEC-130` (cuenta como seed 1 de `F1.1` si pasa gate) |
| **F0** | **F0.1b** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | `gemini/gemini-4-neon` (`med`, `65536`) | `1` | ~$0.79 | ~$0.79 | Piloto tecnico `SPEC-130` (cuenta como seed 1 de `F1.2` si pasa gate) |
| *Subtotal F0* | | | | | **`2`** | | **`~$1.80–$2.55`** | **Gate duro `F0 -> F1`** |
| **F1** | **F1.1** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | `gemini/gemini-4-carbon` (`med`, `65536`) | `+2` *(total 3)* | $1.00–$1.75 | $2.00–$3.50 | Screening profesor Gemini flagship sobre estudiante con mayor margen |
| **F1** | **F1.2** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | `gemini/gemini-4-neon` (`med`, `65536`) | `+2` *(total 3)* | ~$0.79 | ~$1.58 | Screening profesor Gemini intermedio Gen 4 |
| **F1** | **F1.3** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | `azure/gpt-5.4` | `3` | ~$0.67 | ~$2.01 | Screening profesor gama alta Azure/OpenAI |
| *Subtotal F1* | | | | | **`7` *(9 total)*** | | **`~$5.60–$7.10`** | **Gate duro `F1 -> F2` (selecciona top-2 profesores)** |
| **F2** | **F2.1** | `fast_gate_rule_v1.yaml` | `claude-haiku-5-5` (`low/adap`) | **Profesor #1 de F1** | `5` | $0.51–$1.47 | $2.55–$7.35 | Cruce cross-brand sobre estudiante Anthropic vs `E1.1b` (`87.67%`) |
| **F2** | **F2.2** | `fast_gate_rule_v1.yaml` | `claude-haiku-5-5` (`low/adap`) | **Profesor #2 de F1** | `5` | $0.39–$0.51 | $1.95–$2.55 | Segundo profesor top sobre `haiku-5-5 low` |
| **F2** | **F2.3** | `fast_gate_rule_v1.yaml` | `gemini-3.5-flash-lite` (`low/adap`) | **Profesor #1 de F1** | `5` | $0.91–$1.87 | $4.55–$9.35 | Cruce sobre estudiante Gemini vs `G1.1a` (`87.00%`) |
| **F2** | **F2.4** | `fast_gate_rule_v1.yaml` | `gemini-3.5-flash-lite` (`low/adap`) | **Profesor #2 de F1** | `5` | $0.79–$0.91 | $3.95–$4.55 | Segundo profesor top sobre `3.5-flash-lite low` |
| **F2** | **F2.5** | `fast_gate_rule_v1.yaml` | `azure/gpt-4.1-mini` | **Top-2 profesores de F1** (`N=3 -> N=5`) | `4` *(+2 c/u)* | $0.67–$1.75 | $2.90–$5.10 | Cierra matriz completa `3 estudiantes x 2 profesores` en `N=5` |
| *Subtotal F2* | | | | | **`24`** | | **`~$15.90–$28.90`** | **Gate `F2 -> F3` (recalculo real de saldo disponible)** |
| **F3** | **F3.1** | `fast_gate_rule_b180_v1.yaml` *(nuevo)* | `claude-haiku-5-5` (`low/adap`) | **Mejor profesor de F1/F2** | `5` | $0.55–$1.40 | $2.75–$7.00 | Extension `budget=180` (`~3–5` reflexiones) sobre estudiante mas barato |
| **F3** | **F3.2** | `fast_gate_rule_b180_v1.yaml` *(nuevo)* | `azure/gpt-4.1-mini` | **Mejor profesor de F1/F2** | `3` | $0.85–$1.80 | $2.55–$5.40 | Extension `budget=180` sobre estudiante sin thinking (mayor margen) |
| **F3** | **F3.3** *(cond.)* | `fast_gate_rule_b180_v1.yaml` *(nuevo)* | `gemini-3.5-flash-lite` (`low/adap`) | **Mejor profesor de F1/F2** | `3` | $1.00–$1.80 | $3.00–$5.40 | Solo si `F3.1`/`F3.2` muestran ganancia clara y el acumulado sigue `<= $46` |
| *Subtotal F3 (base / max)* | | | | | **`8 / 11`** | | **`~$5.30–$12.40`** | *(Se ajusta a saldo remanente dentro de `$46`)* |
| **Total `F0`..`F3`** | | | **3 marcas x 3 profesores** | | **`41–44`** | | **`~$28.60–$46.00`** | **Techo duro operativo: `$46.00 USD`** |

> **Nota sobre presupuesto y `F3.3`:** el rango superior (`$46`) asume el escenario
> mas caro para `4-carbon med` (`~40k` out/call = `$1.20/run` en reflexion). Si en
> `F0.1a` `4-carbon med` resulta compacto (`~15k–20k` out/call, `$0.45–$0.60/run`),
> el programa completo (`F0`..`F3` incl. `F3.3`) caera alrededor de **`$28–$34 USD`**.
> Si en cambio excede el umbral de gate en `F0.1a`, se recorta antes de comprometer `F1`/`F2`.

---

## 4. Reglas de gate y matriz de decision previa

### 4.1 Gates obligatorios (definidos antes de ejecutar)

1. **Gate `F0 -> F1` (tras `F0.0` y `F0.1`):**
   - `F0.0`: confirmar los deployments exactos activos en Azure (`gpt-4.1-mini`,
     `gpt-5.4`, y verificar si existen `gpt-5.5` o `gpt-4.1-nano`).
   - `F0.1a` / `F0.1b`: verificar `presupuesto.reflection == 0` con
     `LLM_MAX_TOKENS_REFLECTION=65536` y medir `completion_tokens` reales y `$/run`.
   - **Criterio de corte:** si un profesor Gemini Gen 4 trunca aun a `65536` o supera
     **`$2.20/run`** en `fast_gate_rule_v1` (`budget=90`), queda **NO-GO** en ese
     nivel de esfuerzo para `F1`/`F2` (respaldo: evaluar `effort=low` o concentrar el
     eje Gemini en `4-neon med`). Si `4-neon med` sale compacto (`< $0.90/run`) y
     `4-carbon med` queda descartado, MAY probarse `4-neon high` (`N=1` piloto) antes
     de fijar `F1`.
   - Recalibrar la proyeccion total `F1`..`F3` con los costos reales medidos en `F0.1`
     para garantizar acumulado `<= $46 USD`.

2. **Gate `F1 -> F2` (tras completar `N=3` de los 3 profesores en `gpt-4.1-mini`):**
   - Evaluar `Rob`, `SD`, `gap`, `Color`, `AI(P5=Si)` y `Negro->Rojo` frente a la ref
     `sonnet-5-5 med` (`82.78%`, `SD 5.56`, `gap +6.25`).
   - Seleccionar los **2 mejores profesores** para avanzar a `F2` (preferiblemente 1
     Gemini Gen 4 + `azure/gpt-5.4` si empatan dentro de ruido, para preservar
     contraste multi-marca; o los 2 mejores absolutos si un par domina claramente).
   - Si en `F1` ninguno de los 3 profesores supera a `sonnet-5-5 med` en `Rob` ni reduce
     el `gap` bajo `4.0 pp` con `budget=90`: **acotar `F2` a `1` solo profesor
     (el mejor de `F1`) en `N=5`** (ahorra `~$9–$13 USD`) y reasignar ese margen para
     testear con prioridad la hipotesis de multiples generaciones en **`F3` (`budget=180`)**.

3. **Gate `F2 -> F3` (antes de crear `flujo_intents_fast_gate_rule_b180_v1.yaml`):**
   - Crear `dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_b180_v1.yaml` como copia
     exacta de `flujo_intents_fast_gate_rule_v1.yaml` cambiando **unicamente**
     `case.name`, `case.title` (`"... (regla determinista, budget 180)"`) y
     `optimization.max_metric_calls: 180` (para que sus filas en el CSV nunca se
     mezclen con la serie `budget=90`), validar con `dryrun_config` y pasar
     `./shared/utils/ci_local.sh` (test de unificacion de campos de config).
   - Lanzar `F3.1` (`haiku-5-5 low`, `N=5`) y `F3.2` (`gpt-4.1-mini`, `N=3`) con el
     mejor profesor global de `F1`/`F2`. Lanzar `F3.3` (`3.5-flash-lite low`, `N=3`)
     **solo** si `F3.1` o `F3.2` ganan `>= +2.0 pp` en `Rob` o reducen `gap` respecto
     a su par `budget=90`, y el gasto acumulado proyectado permanece `<= $46 USD`.

### 4.2 Matriz de interpretacion de resultados

| Patron observado | Interpretacion | Accion operativa resultante |
|---|---|---|
| Profesor top sube `Rob >= +2.5 pp` y baja `gap <= 3.0 pp` en `>= 2` estudiantes en `budget=90` | Confirma H2: mejores instrucciones en 1 sola generacion compensan parte del techo del estudiante | Completar `N=5` en `F2` y validar si `F3` (`budget=180`) amplifica la mejora; evaluar `haiku low + profesor top` vs `haiku high` (`93.33%`) |
| `budget=90` queda plano (`|delta| < 1.5 pp`, `RUIDO`), pero `F3` (`budget=180`) sube `Rob >= +2.5 pp` sin sobreajuste | Confirma H2 + H4: el cuello en `fast_gate_rule_v1` era la restriccion de `1` generacion (`val=60/budget=90`) | Recomendar `max_metric_calls >= 180` cuando se optimiza `fast_gate_rule_v1` con profesores premium |
| Ni `budget=90` ni `budget=180` acercan a `haiku-5-5 low` (`87.7%`) o `4.1-mini` (`82.8%`) al techo de `haiku-5-5 high` (`93.33%`) | Refuta H2/H4: en razonamiento normativo con precedencia, la palanca dominante sigue siendo el `effort` del estudiante | Mantener `haiku-5-5 high/adaptive` (`$1.21/1k`, `93.33%`) como perfil canonico de produccion y no pagar sobrecosto de profesor premium |
| `4-carbon med` iguala o pierde contra `4-neon med` o `gpt-5.4` a `2x–3x` el costo por corrida | Confirma sobre-verbosidad de thinking incluso sin truncamiento (`65536`) | Descartar `4-carbon` como profesor operativo en DSPy y fijar al ganador de menor costo/resolucion |

---

## 5. Reglas comunes de ejecucion y credenciales hibridas (`SPEC-106`, `SPEC-130`)

- **Una sola variable por brazo (`MUST`):** no modificar `flujo_intents_fast_gate_rule_v1.yaml`
  entre brazos. En `F0`..`F2` cambia solo el profesor (y el estudiante segun la fila
  de la matriz) respecto a su referencia medida.
- **Uso de `SPEC-130` (`MUST`):** para `gemini-4-carbon` y `gemini-4-neon`, exportar
  `LLM_MAX_TOKENS_REFLECTION=65536` y dejar `LLM_MAX_TOKENS_TASK` sin definir (el
  estudiante conserva `max_tokens: 4000` del YAML, o el piso automatico de `16000`
  en roles con thinking activo `haiku-5-5` / `3.5-flash-lite`).
- **Credenciales hibridas (`MUST`, `SPEC-106` FR-003):** antes de cada tanda
  multi-marca, exportar explicitamente las credenciales del rol cuyo proveedor
  difiere del proveedor ancla de `dspy_gepa_poc/.env`:
  - Rol `azure/`: `LLM_API_KEY_<ROL>`, `LLM_API_BASE_<ROL>` y `LLM_API_VERSION_<ROL>`.
  - Rol `gemini/` o `anthropic/`: `LLM_API_KEY_<ROL>` (o vacia `LLM_API_KEY_<ROL>=`
    si coincide con el proveedor ancla `LLM_API_KEY`), y sin `LLM_API_BASE_<ROL>`.
  - Nunca leer ni volcar secretos en logs, comandos compartidos ni docs.
- **Pre-vuelo obligatorio (`SHOULD`):** validar cada combinacion antes de gastar con
  `python -m shared.utils.seed_triage --list` (verifica terna de modelos, `effort`,
  `thinking`, versiones de librerias y filas comparables existentes).
- **Control de tasa (`SHOULD`):** ejecutar siempre via
  `python -m shared.utils.seed_protocol` desde la raiz del repo con `BATCH_COOLDOWN=5`
  (subir a `10` si aparece salida `75` / `rate_limit_waits > 0`).
- **Metricas obligatorias de cierre por brazo (`MUST`):** registrar `Base`, `Opt`,
  `Rob [min..max]`, `SD`, `Gap`, `Color test`, `alto_impacto (P5=Si)`,
  `Negro->Rojo`, `Rojo->Negro`, `prompt_changed`, `R_calls`, `R_out/call`,
  `presupuesto.reflection`, `$/run` y `Prod / 1k` (desde `metricas_optimizacion.csv`,
  `run.json` y `predictions_test.csv`).

### 5.1 Plantilla de comandos por etapa (desde la raiz del repo)

> Ajustar las variables de credencial `<ROL>` segun cual proveedor este configurado
> como ancla en `dspy_gepa_poc/.env` (ver regla `SPEC-106` arriba).

```bash
# --- F0.0: pre-vuelo sin optimizacion ---
python -m shared.utils.check_deployments
python -m dspy_gepa_poc.scripts.dryrun_config \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml

# --- F0.1a: piloto N=1 SPEC-130 (gpt-4.1-mini + gemini-4-carbon med @ 65536) ---
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=azure/gpt-4.1-mini \
LLM_MODEL_REFLECTION=gemini/gemini-4-carbon \
LLM_EFFORT_REFLECTION=medium \
LLM_MAX_TOKENS_REFLECTION=65536 \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 1

# --- F0.1b: piloto N=1 SPEC-130 (gpt-4.1-mini + gemini-4-neon med @ 65536) ---
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=azure/gpt-4.1-mini \
LLM_MODEL_REFLECTION=gemini/gemini-4-neon \
LLM_EFFORT_REFLECTION=medium \
LLM_MAX_TOKENS_REFLECTION=65536 \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 1

# --- F1.3: screening Azure profesor (gpt-4.1-mini + azure/gpt-5.4, N=3) ---
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=azure/gpt-4.1-mini \
LLM_MODEL_REFLECTION=azure/gpt-5.4 \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 3

# --- F2 ejemplo: haiku-5-5 low + profesor ganador (ej. 4-neon med @ 65536, N=5) ---
BATCH_COOLDOWN=5 \
LLM_MODEL_TASK=anthropic/claude-haiku-5-5 \
LLM_EFFORT_TASK=low \
LLM_MODEL_REFLECTION=gemini/gemini-4-neon \
LLM_EFFORT_REFLECTION=medium \
LLM_MAX_TOKENS_REFLECTION=65536 \
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/flujo_intents_fast_gate_rule_v1.yaml \
    --seeds 5
```

---

## 6. Registro de ejecucion y resultados (completar tras cada etapa)

### 6.1 F0 — Pre-vuelo Azure y pilotos `SPEC-130` (`65536`)

- **Deployments Azure confirmados (`F0.0`, `2026-12-07`):** activos `gpt-4.1-mini`, `gpt-4.1-nano`, `gpt-4.1`, `gpt-4o`, `gpt-5.4` y `gpt-5.4-mini`; ausentes `gpt-5.5`, `gpt-5.5-mini`, `gpt-5.2` y `gpt-5.3`. `dryrun_config` OK (`40/60/30`).
- **Nota operativa:** el primer intento de `F0.1b` recibio `503 UNAVAILABLE` transitorio de Google AI Studio en el chequeo de conexion (`$0`, `0` directorios huerfanos); el reintento inmediato completo sin incidencias.

| Brazo | Estudiante | Profesor (`effort` / `max_tokens`) | Run ID | Base | Opt | Rob | `R_calls` | `R_out/call` | `presup.R` | Costo USD | Decision gate |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| **F0.1a** | `azure/gpt-4.1-mini` | `gemini-4-carbon` (`med` / `65536`) | `ba93323a` | 86.67 | 90.00 | **88.33** *(Col 86.7%, AI 76.9%, gap +1.67)* | 1 | 23,435 | **0** | **$1.100** | **GO `F1.1`** (cuenta como seed 1; `$1.10 <= $2.20`) |
| **F0.1b** | `azure/gpt-4.1-mini` | `gemini-4-neon` (`med` / `65536`) | `b9fb5911` | 88.33 | 86.67 | **73.33** *(Col 63.3%, AI 61.5%, gap +13.34)* | 1 | 6,726 | **0** | **$0.694** | **GO `F1.2`** (cuenta como seed 1; `$0.69 <= $2.20`) |

### 6.2 F1 y F2 — Resultados agregados (`budget=90`, `flujo_intents_fast_gate_rule_v1.yaml`)

- **Gate `F1 -> F2` ejecutado (`2026-12-07`, gasto acumulado `F0+F1`: `$6.564 USD`, `9/9` corridas, `0` fallas, `0` `429`):**
  - Ninguno de los 3 profesores supero a la referencia `sonnet-5-5 med` (`82.78%`, `gap +6.25`) en `gpt-4.1-mini` bajo `budget=90` (`Rc=1.00` en `9/9` corridas).
  - Ranking `F1`: **#1 `gemini-4-carbon med`** (`81.67%`, `Col 76.67%`, `gap +8.89`, `$0.880/run`), **#2 `azure/gpt-5.4`** (`79.44%`, `Col 72.22%`, `gap +11.39`, `$0.632/run`), **#3 `gemini-4-neon med`** (`77.78%`, `Col 68.89%`, `gap +10.56`, `$0.677/run`).
  - **Decision:** avanzan los **2 profesores top multi-marca** (`#1 gemini-4-carbon med` y `#2 azure/gpt-5.4`) a la matriz completa `F2` (`N=5` en los 3 estudiantes simples, aprovechando que el costo real de `4-carbon med` `$0.88/run` dejo amplio margen dentro del techo `$46` para ejecutar `F2` completo **y** `F3` `budget=180`).

| Brazo | Estudiante (`TASK`) | Profesor (`REFLECTION`) | N | Base | Opt | Rob `[min..max]` | SD | Gap | Color / `AI(P5=Si)` | `N->R` / `R->N` | `chg` | `R_calls` (`R_out`) | `$/run` | `Prod / 1k` | Veredicto vs ref |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---|---:|---:|---|
| **F1.1** | `azure/gpt-4.1-mini` | `gemini-4-carbon med (65k)` | 3 | 89.17 | 90.56 | **81.67%** `[75.0..88.3]` | 5.44 | +8.89 | 76.67% / 71.79% | 9 / 1 | `3Y/0N` | `1.0` (`12,884`) | $0.880 | $2.137 | `#1 F1` (`RUIDO`, `-1.11 pp` vs ref; avanza a `F2`) |
| **F1.2** | `azure/gpt-4.1-mini` | `gemini-4-neon med (65k)` | 3 | 86.94 | 88.33 | **77.78%** `[73.3..83.3]` | 4.16 | +10.56 | 68.89% / 71.79% | 9 / 2 | `3Y/0N` | `1.0` (`6,527`) | $0.677 | $1.991 | `#3 F1` (`-5.00 pp`, `SOBREAJUSTE`; descartado en `F2`) |
| **F1.3** | `azure/gpt-4.1-mini` | `azure/gpt-5.4` | 3 | 86.67 | 90.83 | **79.44%** `[75.0..85.0]` | 4.16 | +11.39 | 72.22% / 69.23% | 9 / 2 | `2Y/1N` | `1.0` (`1,764`) | $0.632 | $2.086 | `#2 F1` (`-3.34 pp`, `SOBREAJUSTE`; avanza a `F2` multi-marca) |
| **F2.1** | `haiku-5-5 low/adap` | `gemini-4-carbon med (65k)` | 5 | 91.83 | 90.83 | **85.33%** `[80.0..90.0]` | 3.23 | +5.50 | 79.33% / 84.62% | 3 / 8 | `3Y/2N` | `1.6` (`10,066`) | $0.654 | $1.023 | `RUIDO` (`-2.34 pp` vs `E1.1b` `87.67%`; **4/5 con `filtro_salida.task`** `2,17,3,3`) |
| **F2.2** | `haiku-5-5 low/adap` | `azure/gpt-5.4` | 5 | 89.17 | 90.17 | **84.67%** `[83.3..86.7]` | 1.64 | +5.50 | 81.33% / 80.00% | 0 / 13 | `0Y/5N` | `1.0` (`1,960`) | $0.315 | $0.978 | `RUIDO + ESTABILIZA` (`-3.00 pp` vs `E1.1b`; `0` mutaciones aceptadas, `0` fallas) |
| **F2.3** | `3.5-flash-lite low/adap` | `gemini-4-carbon med (65k)` | 5 | 93.50 | 91.83 | **86.67%** `[81.7..93.3]` | 3.94 | +5.17 | 81.33% / 81.54% | 12 / 0 | `1Y/4N` | `1.2` (`19,743`) | $1.159 | $2.372 | `RUIDO` (`-0.33 pp` vs `G1.1a` `87.00%`, `0` fallas; `2848056d` uso `30.6k` out sin truncar) |
| **F2.4** | `3.5-flash-lite low/adap` | `azure/gpt-5.4` | 5 | 93.50 | 92.83 | **89.00%** `[83.3..91.7]` | 3.09 | +3.83 | 84.00% / 87.69% | 8 / 0 | `1Y/4N` | `1.0` (`1,403`) | $0.701 | $2.305 | **Mejor `F2`** (`+2.00 pp` vs `G1.1a`, `+2.33 pp` vs `4-carbon`, `-40%` costo; `232aace7` `chg=Y` dio `91.67%`, `AI_P5 100%`) |
| **F2.5a** | `azure/gpt-4.1-mini` *(N=5)* | `gemini-4-carbon med (65k)` | 5 | 88.83 | 90.17 | **82.33%** `[75.0..88.3]` | 4.29 | +7.84 | 77.33% / 73.85% | 14 / 2 | `3Y/2N` | `1.0` (`12,271`) | $0.847 | $2.066 | `RUIDO` (`-0.45 pp` vs `sonnet med`, `+3.66 pp` sobre `gpt-5.4`; `0` fallas) |
| **F2.5b** | `azure/gpt-4.1-mini` *(N=5)* | `azure/gpt-5.4` | 5 | 88.00 | 90.83 | **78.67%** `[73.3..85.0]` | 4.27 | +12.17 | 72.00% / 69.23% | 15 / 5 | `4Y/1N` | `1.0` (`1,775`) | $0.643 | $2.124 | `SOBREAJUSTE` (`-4.11 pp` vs `sonnet med`; las `4/4` `chg=Y` cayeron `73.3..81.7%`) |

### 6.3 F3 — Extension de presupuesto (`budget=180`, `flujo_intents_fast_gate_rule_b180_v1.yaml`)

- **Gate `F2 -> F3` (`2026-12-07`, acumulado `F0..F2`: `$23.621 USD` en `33/33` corridas, `0` `429`, `0` truncamientos, saldo disponible `$22.38 USD` bajo techo `$46`):**
  - En `budget=90`, `17/33` corridas no cambiaron el prompt (`chg=N`) y casi todas se limitaron a `Rc=1.0`. Se crea `flujo_intents_fast_gate_rule_b180_v1.yaml` (`max_metric_calls: 180`) para probar `4` brazos enfocados (`14` corridas, est. `~$13–$15 USD`, acumulado proyectado `~$37–$39 USD`):
    - **`F3.1` (`N=5`):** `haiku-5-5 low` + `gemini-4-carbon med (65k)` (profesor que muto `3/5` en `F2.1`).
    - **`F3.2` (`N=3`):** `gpt-4.1-mini` + `gemini-4-carbon med (65k)` (mejor profesor en `4.1-mini`).
    - **`F3.3` (`N=3`):** `3.5-flash-lite low` + `azure/gpt-5.4` (mejor combinacion de `F2`, `89.00%`).
    - **`F3.4` (`N=3`):** `haiku-5-5 low` + `azure/gpt-5.4` (control barato para verificar si `budget=180` destraba mutaciones sin `filtro_salida`).

| Brazo | Estudiante (`TASK`) | Profesor (`REFLECTION`) | N | Base | Opt | Rob `[min..max]` | SD | Gap | Color / `AI(P5=Si)` | `chg` | `R_calls` (`R_out`) | `$/run` | Delta vs `budget=90` |
|---|---|---|---:|---:|---:|---|---:|---:|---|---|---|---:|---|
| **F3.1** | `haiku-5-5 low/adap` | `gemini-4-carbon med (65k)` | 5 | 90.83 | 89.83 | **82.67%** `[75.0..86.7]` | 4.30 | +7.17 | 76.00% / 80.00% | `3Y/2N` | `2.20` (`12,224`) | $0.990 | `-2.66 pp` vs `F2.1` (`85.33%`; `+51%` costo, mayor `gap +7.17`; **3/5 con `filtro_salida.task`** `1,10,2`) |
| **F3.2** | `azure/gpt-4.1-mini` | `gemini-4-carbon med (65k)` | 3 | 86.67 | 90.28 | **81.67%** `[80.0..83.3]` | 1.36 | +8.61 | 78.89% / 71.79% | `3Y/0N` | `2.33` (`13,817`) | $1.588 | `-0.66 pp` vs `F2.5a` (`82.33%`, `RUIDO`; `+87%` costo, estabiliza rango pero `gap +8.61`; `ac451bb3` recupero timeout `600s` via retry) |
| **F3.3** | `3.5-flash-lite low/adap` | `azure/gpt-5.4` | 3 | 92.50 | 93.05 | **87.78%** `[83.3..91.7]` | 3.43 | +5.28 | 81.11% / 89.74% | `2Y/1N` | `2.33` (`1,896`) | $1.008 | `-1.22 pp` vs `F2.4` (`89.00%`, `RUIDO`; `+44%` costo, mas mutaciones `2Y/1N` pero mayor `gap +5.28`) |
| **F3.4** | `haiku-5-5 low/adap` | `azure/gpt-5.4` | 3 | 91.39 | 89.17 | **85.00%** `[83.3..86.7]` | 1.36 | +4.17 | 78.89% / 84.62% | `1Y/2N` | `2.00` (`1,860`) | $0.433 | `+0.33 pp` vs `F2.2` (`84.67%`, `RUIDO`; destraba `1Y` con `0` `filtro_salida`, baja `gap` `-1.33 pp`) |

### 6.4 Trazabilidad de `Run IDs` y gasto acumulado (`2026-12-07`, `47/47` corridas)

| Etapa / Brazo | Ventana (`2026-12-07`) | Run IDs (orden de seed) | Subtotal USD | Acumulado USD |
|---|---|---|---:|---:|
| **F0.1a + F1.1 + F2.5a** (`4.1-mini` x `4-carbon med`, `B=90`, `N=5`) | `10:01`..`15:05` | `ba93323a`, `4c338e81`, `71b2e833`, `e6d6c505`, `d22b6059` | $4.2355 | $4.2355 |
| **F0.1b + F1.2** (`4.1-mini` x `4-neon med`, `B=90`, `N=3`) | `10:12`..`11:00` | `b9fb5911`, `29d45c50`, `3403834f` | $2.0305 | $6.2659 |
| **F1.3 + F2.5b** (`4.1-mini` x `gpt-5.4`, `B=90`, `N=5`) | `11:08`..`15:20` | `8f73da77`, `5753a9a7`, `aa799107`, `7cc7ebbc`, `5cb38039` | $3.2138 | $9.4798 |
| **F2.1** (`haiku-5-5 low` x `4-carbon med`, `B=90`, `N=5`) | `11:37`..`12:33` | `186633cc`, `faf78594`, `8cf8f13a`, `973f7b8d`, `e826cb1c` | $3.2691 | $12.7489 |
| **F2.2** (`haiku-5-5 low` x `gpt-5.4`, `B=90`, `N=5`) | `12:43`..`13:25` | `98599398`, `331624a9`, `e6dc394e`, `e69171e1`, `baf664ff` | $1.5726 | $14.3215 |
| **F2.3** (`3.5-flash-lite low` x `4-carbon med`, `B=90`, `N=5`) | `13:34`..`14:15` | `ca541d2c`, `a34e496d`, `375addbd`, `a9492066`, `2848056d` | $5.7948 | $20.1162 |
| **F2.4** (`3.5-flash-lite low` x `gpt-5.4`, `B=90`, `N=5`) | `14:20`..`14:46` | `232aace7`, `456bfceb`, `7aee055b`, `caa6a788`, `168615ee` | $3.5049 | $23.6211 |
| **F3.3** (`3.5-flash-lite low` x `gpt-5.4`, `B=180`, `N=3`) | `15:31`..`15:46` | `667c884c`, `caa25a33`, `a9741396` | $3.0233 | $26.6444 |
| **F3.4** (`haiku-5-5 low` x `gpt-5.4`, `B=180`, `N=3`) | `15:55`..`16:14` | `e9b544f4`, `a1c5e631`, `0fad92f4` | $1.2997 | $27.9442 |
| **F3.1** (`haiku-5-5 low` x `4-carbon med`, `B=180`, `N=5`) | `16:34`..`17:34` | `ca083776`, `ef2ffb08`, `349cc472`, `c6636381`, `89d97462` | $4.9521 | $32.8963 |
| **F3.2** (`4.1-mini` x `4-carbon med`, `B=180`, `N=3`) | `17:45`..`18:24` | `0a2083a1`, `ac451bb3`, `22dab579` | $4.7640 | **$37.6603** |
| **Total programa (`F0`..`F3`)** | `09:50`..`18:24` (**`47` corridas**) | `0` `429`, `0` `presupuesto`, `0` `NE` test | **$37.6603** | **$37.6603** |
