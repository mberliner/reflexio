# Analisis de Caracterizacion — `gemini-helium` (`TASK` y `REFLECTION`)

> SSOT de resultados descriptivos, desglose de pensamiento y latencia (`FR-020`),
> control simultaneo frente a `gemini-4-hydrogen` y recomendaciones de la campana
> para **`gemini/gemini-helium`** en `dspy_gepa_poc` y `gepa_standalone`.
>
> Diseno experimental, enmienda post-hoc del criterio de invalidez, `Run IDs` y
> rutas completas de artefactos: `docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md`.

- **Fecha de cierre:** `2026-12-19` (commit congelado de ejecucion: `dbdeba7`, `SPEC-125` iteracion 6 + telemetria aditiva `FR-020`).
- **Stack congelado:** `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`.
- **Tarifa oficial verificada (`https://ai.google.dev/gemini-api/docs/pricing`, `2026-12-19`):** Standard Paid Tier **`$1.50` input / `$7.50` output** por 1M tokens (tokens de pensamiento incluidos en salida; misma tarifa de lista que `gemini-4-hydrogen`).
- **Volumen y confiabilidad:** `14` llamadas de prueba de humo + `44` corridas `baseline_only` (`1,182` llamadas `TASK`, incluidas `6` de control simultaneo `4-hydrogen`) + `8` corridas GEPA (`5` `H4` + `3` `H3`, `24` llamadas `REFLECTION`) + `5` evaluaciones ciegas `blind_v1` = **`$11.3075 USD` reales acumulados** (`$0.0569` Fase previa + `$11.2506` Fases 1 y 2). **`0` errores `4xx`, `0` esperas `429`, `0` casos `NE`, `0` truncamientos, `0` reintentos y `0` fallbacks a `JSONAdapter` (`0.0%`, `D-049`).**
- **Reproducibilidad sin `**/results/` (gitignored):** todas las tablas descriptivas, los IC 95% por bootstrap (`10,000` replicas, `seed=42`), los `p50`/`p95` sobre el pool completo de llamadas, el bootstrap jerarquico pareado (`casos x corridas`), los tests de permutacion exactos y el diagnostico proxy de latencia por caso se reproducen desde el extracto versionado `docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json` con:
  ```bash
  python -m shared.utils.analyze_helium_campaign --bootstrap-reps 10000 --seed 42
  ```
- **Encuadre metodologico:** caracterizacion descriptiva de `gemini-helium` tal como viene (prompts fijos en `baseline_only`, `low` y default `high` en `TASK`, `medium` en `REFLECTION`). Las referencias historicas de otras semanas se citan exclusivamente como contexto descriptivo; la unica inferencia formal es el **control simultaneo intercalado** contra `gemini-4-hydrogen (low)`.

---

## 1. Resumen ejecutivo

Cinco resultados respaldados por lo medido en la campana:

1. **En rol `TASK` con `effort=low`, `gemini-helium` iguala los techos medidos en los flujos de texto y reglas a la mitad del costo historico de `4-neon low`:**
   - En `H1` (`flujo_intents_fast_gate_rule_zs_predict_v1.yaml`, `test=30`, `N=5`, `150` llamadas) logro **`95.00%` (`SD=0.00`, `Color 93.33%` [`28/30` en `5/5`], `0` `Negro->Rojo`)**, `p50=3.32s`, `p95=5.02s`, **`Prod $7.61/1k`** (`IC95 [$7.36..$7.86]`). Como contexto historico, coincide con el techo y estabilidad de `gemini-4-neon low` (`$15.82/1k`) por menos de la mitad del costo, y queda **por encima del control simultaneo `4-hydrogen low` en lo descriptivo (`+1.67 pp`, 1 ficha; `93.33%` `SD=0.00`, `Color 90.00%`, sin inferencia sobre exactitud)**.
   - En `H2` (set ciego `flujo_intents_triage_factibilidad_blind_v1.csv`, **`36` casos principales [`19` core + `17` frontera]** mas `1` ambiguo `BLD-FAC-05` excluido, `N=5`, `185` llamadas) alcanzo **`100.00%` (`SD=0.00`, `180/180` global, `85/85` frontera, `5/5` en los 5 pares minimos)** por **`$4.29/1k`** (`IC95 [$4.15..$4.43]`), `p50=7.60s`, `p95=13.68s` — por encima en lo descriptivo del control simultaneo `4-hydrogen low` (`98.15%`, frontera `96.08%`, `C-b-frontera 66.7%`, `$5.43/1k`) y del contexto historico `3.5-flash-lite low` (`91.11%`, frontera `83.53%`). **Nota de saturacion (`D-050`):** con `100.0% SD=0.00` tanto en `low` como en `high`, `blind_v1` quedo saturado en la parte alta y ya no discrimina entre modelos de esta gama (analogo a `D-048` en `cv_triage_v3`).
   - En `H5` (`dynamic_cv_extraction_v3.yaml`, `test=24`, `N=3`) la **semilla sin optimizar dio `67.78%` (`SD=0.48`, `$3.75/1k`)**, en linea con la banda historica de semillas sin optimizar en este caso (`dspy=3.5.0`, `val`, contexto descriptivo: `claude-haiku-4-5` `47.73%`, `gpt-5.4-mini` `53.07%`, `gemini-3.5-flash-lite` `57.60%`, `gpt-4.1-mini` `58.45%`, `claude-haiku-5-5` `67.73%`, `gemini-3.6-flash` `68.00%`, `gemini-3.8-flash` `76.26%`). En `H6` (`cv_triage_v3.yaml`, `test=24`, saturado por `D-048`), la semilla ya alcanzo **`100.00%` (`SD=0.00`, `p50=2.44s`, `p95=4.15s`, `$3.88/1k`)**.
2. **`effort=high` (default de Google) multiplica `3.4x–5.0x` el pensamiento y `2.3x–2.4x` el costo en `H1` y `H2`, donde `low` ya estaba en el techo:**
   - La telemetria `FR-020` muestra que el texto de respuesta varia poco entre `low` y `high` (`171.6 -> 194.1` tok/call en `H1`; `181.0 -> 199.6` en `H2`): casi todo el aumento son `reasoning_tokens` (`557.3 -> 1,875.1` en `H1` [`90.6%` de la salida]; `191.3 -> 949.9` en `H2` [`82.6%`]).
   - En `H1`, `high` promedio `93.67%` (`SD=1.82`, `p95=15.08s`, `$17.66/1k`): en las `2/5` corridas que bajaron a `91.67%`, el unico error adicional sobre los 3 estructurales fue siempre **`TC-R-03`** (`Rojo -> Negro`, direccion segura, `0 N->R`, caso dificil conocido con `24/117` Negros falsos en el historial `EXPERIMENTOS_FABLE.md:365`). En `H2`, `high` empato el `100.00%` de `low` (`delta=0.0 pp`, `IC95 [0.0, 0.0]`, cumpliendo la regla a priori para cerrar en `N=5`) a `$10.17/1k` y `p95=22.87s`.
   - **Limite del hallazgo:** en `H1` y `H2` `low` no dejaba margen para que `high` mejorara; donde si habia margen (`H5` semilla al `67.78%`) no se midio `high`. Por ello la guia se acota a **SHOULD fijar `LLM_EFFORT_TASK=low` en estos flujos**, dejando abierto probar `high` en tareas donde `low` no alcance el nivel requerido.
3. **El ahorro de tokens frente a `gemini-4-hydrogen (low)` en el control simultaneo es grande en `H2` (`-29.9%`), nulo en `H1`, y la ventaja de latencia en `H1` no sobrevive fuera de la ventana intercalada:**
   - En **`H2` (`cot`, `5` vs `3` corridas, `37` casos):** `helium (low)` redujo **`-29.9%` `out/call`** (`372.3` vs `531.1`, `IC95 [-33.4%, -26.2%]`, rangos disjuntos `[341..408]` vs `[528..536]`, `p_perm = 0.0357`, minimo posible `2/56`), explicado por **`-47.0%` en `reasoning_tokens`** (`191.3` vs `361.0`, `p_perm = 0.0357`), con **`-21.1%` en `Prod / 1k`** (`$4.29` vs `$5.43`, `p_perm = 0.0357`) y paridad en latencia pareada (`-1.5%`, `p_hier = 0.888`).
   - En **`H1` (`predict` con reglas densas):** **paridad en tokens de salida y costo** (`+0.4%`, `p_perm = 1.000` en `3 vs 3` intercaladas; `+3.7%`, `p_perm = 0.357` en `5 vs 3`). En latencia (bootstrap jerarquico pareado `casos x corridas`), `helium (low)` fue **`-13.1%` mas rapido en las `3 vs 3` intercaladas (`IC95 [-21.3%, -5.6%]`, `p_hier = 0.0014`)**, pero al incluir las `2` corridas piloto de `~1h` antes (`5 vs 3`) el efecto **deja de ser concluyente (`-8.5%`, `IC95 [-17.4%, +2.4%]`, `p_hier = 0.1034`)**, mostrando drift temporal de latencia del proveedor.
   - Con `temperature_omitted=True` en 100% de las corridas, `helium (low)` presento `3.3%–40.3%` de llamadas con `reasoning_tokens = 0/None` frente a `0.0%` en `high`, `medium` y `4-hydrogen (low)` *(enmienda post-hoc del criterio de invalidez documentada en `PLAN_EXPERIMENTOS_HELIUM.md` Seccion 4.1; repetibilidad por `case_id` no verificable directamente por `D-051`)*.
4. **La transferencia de prompts congelados en `H5` y `H6` es heterogenea incluso dentro de la familia Gemini:**
   - En `H5` (`test=24`), respecto de la semilla (`67.78%`), el prompt congelado de `3.8-flash` (`54955875`) llevo a `helium` a **`99.17%` (`SD=0.00`)**, mientras que el de `3.5-flash-lite` (`e7dec25c`) quedo **`-6.67 pp` por debajo (`92.50%`, `SD=0.00`)**.
   - En `H6` (`test=24`, saturado `D-048`), la semilla y el prompt de `3.5-flash-lite` (`7f48202f`) dieron `100.0%`, mientras que el prompt `5d68bf9c` (`T=gpt-4.1-mini / R=4-neon`) cayo a **`83.33%` (`SD=0.00`, `-16.67 pp`)** fallando siempre en los mismos **4 de 24 casos** (`test:0` y `test:5`: `fit_alto -> fit_medio`; `test:8` y `test:13`: `fit_medio -> no_fit`). Al provenir de un unico prompt y un unico dataset, se formula como **hipotesis a investigar (`I-005` en `docs/IDEAS.md`)** y como regla prudencial **SHOULD re-medir cualquier prompt congelado antes de reutilizarlo**.
5. **Como profesor GEPA (`REFLECTION` `medium/32k` sobre `azure/gpt-4.1-mini`, `H4` y `H3`) es estable y barato, pero mediocre en generalizacion:**
   - En `H4` (`triage_factibilidad`, `N=5`, `budget=60`, `1.2` reflexiones/run = `6` propuestas), **`teacher:helium` (`80.56%`, `SD=5.20`, `[75.0..88.9]`) NO supera al estudiante `gpt-4.1-mini` sin optimizar (`81.67%` historico)** en `blind_v1`. Ademas, el salto desde **`88.33%` en holdout (`test=24`) hasta `80.56%` en `blind_v1` (`-7.77 pp`)** indica sobreajuste a `val`/distribucion original y falta de generalizacion (regimen indulgente: `Rec C 60.0%`, `C-b-frontera 0.0%`, par `tarjeta 0/5`, `$0.126/run`, `0` truncamientos). *(Nota: con `budget=60` sobre `val=24`, `N=5` mide `6` propuestas individuales y no 5 optimizaciones largas.)*
   - En `H3` (`gepa_standalone/fast_gate_v1.yaml`, `N=3`, `6.0` reflexiones/run = `18` propuestas), obtuvo **`Rob = 84.72%` (`SD=4.81` muestral / `3.93` en `seed_protocol`, `[79.17..87.50]`, `gap +3.66` `[SOBREAJUSTE]`)**, `p50=13.73s` / `p95=19.14s`, `0` truncamientos y **`$0.299/run`** (en la misma banda que el contexto historico no simultaneo de `4-hydrogen med` `85.00%`, por debajo de `sonnet-5-5 high` `88.33%`). Solo se probo con estudiante `azure/gpt-4.1-mini`; no hay evidencia con estudiantes Gemini.

---

## 2. Distribuciones descriptivas `TASK` (`baseline_only`, IC 95% bootstrap `10,000` replicas)

Todas las latencias `mean`, `p50` y `p95` se calculan sobre el **pool completo de llamadas del brazo** (`n_calls`); el IC 95% de la latencia media es **jerarquico (`casos x corridas`)**. En el 100% de los brazos: `temperature_omitted = True`, `0` errores `4xx`/`429`, `0` casos `NE`, `0` reintentos, `0` llamadas extra y **`0.0%` fallback a `JSONAdapter` (`D-049`)**.

| Brazo | N (`calls`) | Score `[IC 95%]` (`SD`) | `in` / `out` (`[IC 95%]`) | `reason` (`[IC 95%]`) + `text` | `zero_calls` (%) | Latencia pooled `mean` (`[IC 95% hier]`) / `p50` / `p95` | `Prod / 1k` (`[IC 95%]`) |
|---|---:|---|---|---|---|---|---:|
| **`H1` `helium (low)`** | `5` (`150`) | **`95.00%`** `[95.0..95.0]` (`0.00`) | `1,430` / `728.9` `[695.6..761.8]` | `557.3` `[522..591]` + `171.6` | `5` (`3.3%`) | `3.51s` `[3.23..3.91]` / `3.32s` / **`5.02s`** | **`$7.61`** `[$7.36..$7.86]` |
| `H1` `helium (high)` | `5` (`150`) | `93.67%` `[92.3..95.0]` (`1.82`) | `1,430` / `2,069.2` `[2017..2128]` | `1,875.1` `[1824..1934]` + `194.1` | `0` (`0.0%`) | `8.04s` `[7.15..9.08]` / `7.10s` / **`15.08s`** | `$17.66` `[$17.27..$18.10]` |
| `H1` `4-hydrogen (low)` *(ctrl)* | `3` (`90`) | `93.33%` `[93.3..93.3]` (`0.00`) | `1,430` / `703.1` `[684.6..726.2]` | `548.1` `[530..570]` + `155.0` | `0` (`0.0%`) | `3.84s` `[3.59..4.14]` / `3.74s` / **`4.86s`** | `$7.42` `[$7.28..$7.59]` |
| **`H2` `helium (low)`** *(36)* | `5` (`185`) | **`100.0%`** `[100..100]` (`0.00`) | `998` / `372.3` `[353.9..391.6]` | `191.3` `[173..211]` + `181.0` | `61` (`33.0%`) | `8.05s` `[7.10..9.15]` / `7.60s` / **`13.68s`** | **`$4.29`** `[$4.15..$4.43]` |
| `H2` `helium (high)` *(36)* | `5` (`185`) | **`100.0%`** `[100..100]` (`0.00`) | `1,031` / `1,149.5` `[1135..1162]` | `949.9` `[936..963]` + `199.6` | `0` (`0.0%`) | `14.59s` `[13.47..15.81]` / `13.16s` / **`22.87s`** | `$10.17` `[$10.06..$10.26]` |
| `H2` `4-hydrogen (low)` *(ctrl)* | `3` (`111`) | `98.15%` `[97.2..100]` (`1.60`) | `967` / `531.1` `[528.0..535.8]` | `361.0` `[358..366]` + `170.1` | `0` (`0.0%`) | `8.17s` `[7.00..9.40]` / `8.50s` / **`14.70s`** | `$5.43` `[$5.41..$5.47]` |
| `H5` semilla | `3` (`72`) | `67.78%` `[67.5..68.3]` (`0.48`) | `1,044` / `291.1` `[262.4..308.5]` | `146.4` `[119..161]` + `144.8` | `21` (`29.2%`) | `6.13s` `[5.51..6.87]` / `5.77s` / `8.16s` | `$3.75` `[$3.53..$3.88]` |
| **`H5` `54955875` (`3.8-flash`)** | `3` (`72`) | **`99.17%`** `[99.2..99.2]` (`0.00`) | `1,300` / `324.9` `[305.2..351.1]` | `183.5` `[164..209]` + `141.4` | `14` (`19.4%`) | `7.12s` `[5.74..9.63]` / `6.05s` / `14.22s` | **`$4.39`** `[$4.24..$4.58]` |
| `H5` `e7dec25c` (`3.5-lite`) | `3` (`72`) | `92.50%` `[92.5..92.5]` (`0.00`) | `1,356` / `261.6` `[239.8..282.2]` | `113.7` `[93..131]` + `147.9` | `29` (`40.3%`) | `6.64s` `[5.30..8.74]` / `5.98s` / `11.30s` | `$4.00` `[$3.83..$4.15]` |
| **`H6` semilla** | `3` (`72`) | **`100.0%`** `[100..100]` (`0.00`) | `691` / `378.9` `[355.3..398.9]` | `284.8` `[262..304]` + `94.1` | `28` (`38.9%`) | `2.37s` `[2.04..2.76]` / `2.44s` / `4.15s` | **`$3.88`** `[$3.70..$4.03]` |
| **`H6` `7f48202f` (`3.5-lite`)** | `3` (`72`) | **`100.0%`** `[100..100]` (`0.00`) | `1,053` / `388.7` `[366.3..406.0]` | `289.2` `[265..308]` + `99.5` | `13` (`18.1%`) | `2.17s` `[1.96..2.41]` / `2.19s` / `3.19s` | `$4.49` `[$4.33..$4.62]` |
| `H6` `5d68bf9c` (`4.1-mini/neon`) | `3` (`72`) | `83.33%` `[83.3..83.3]` (`0.00`) | `1,171` / `408.5` `[390.0..431.2]` | `309.0` `[292..331]` + `99.5` | `7` (`9.7%`) | `2.21s` `[2.06..2.36]` / `2.17s` / `3.06s` | `$4.82` `[$4.68..$4.99]` |

> **Enmienda post-hoc sobre `reasoning_zero_calls` y diagnostico proxy por caso (`D-051`):**
> El criterio pre-corrida del PLAN invalidaba cualquier corrida con `reasoning_zero_calls > 0`; tras ver los datos de Fase 2 se enmendo explicitamente (`PLAN_EXPERIMENTOS_HELIUM.md` Seccion 4.1) porque el 100% de las corridas corrieron con `temperature_omitted=True` (`0` `DeprecationWarning`), mientras `helium (high)`, `helium (medium)` y `4-hydrogen (low)` tuvieron `0.0%` de llamadas en cero — descartando una fuga de `temperature`. Sin embargo, como `SPEC-125 FR-020` agrega `reasoning_tokens` **por corrida** y no por llamada (`D-051`), **no se puede verificar directamente si las llamadas sin pensamiento recaen siempre en los mismos `case_id`**. Usando `latencies_s` (alineado 1:1 con `cases` por `num_threads=1` y `extra_calls=0`) como proxy indirecto (`analyze_helium_campaign`):
> - Varios casos son consistentemente rapidos entre corridas (`H2`: `BLD-FAC-23` mediana `2.82s [1.70..3.46]`, `BLD-FAC-29` `3.41s [2.89..3.90]`; `H6` semilla: `test:19` `1.18s [1.04..1.62]`; en los prompts optimizados de `H6` la varianza inter-caso iguala o supera a la intra-caso, `between/within = 1.02–1.10`).
> - Al mismo tiempo, en `H1` (`ratio 0.38`), `H2` (`between=5.21`, `within=8.03`, `ratio 0.65`), `H5` (`0.41–0.81`) y `H6` semilla (`0.70`), la varianza intra-caso supera a la inter-caso (p. ej. `BLD-FAC-03` varia entre `2.31s` y `8.50s`, `test:10` entre `0.94s` y `2.81s`).
> - Conclusion honesta: la explicacion de pensamiento adaptativo en `low` es consistente con la ausencia de fuga de `temperature` y el `0%` en `high`/`4-hydrogen`, pero la evidencia disponible **combina consistencia por caso con variacion entre corridas** y no demuestra repetibilidad exacta por `case_id` sin instrumentar `reasoning_tokens_per_call` (`D-051`).

---

## 3. Inferencia formal — Control simultaneo (`helium low` vs `4-hydrogen low`)

Unica comparacion inferencial de la campana (corridas intercaladas en la misma ventana temporal; `10,000` replicas, `seed=42`, reproducible via `python -m shared.utils.analyze_helium_campaign`):

- **Latencia de llamada:** **bootstrap jerarquico pareado por caso (`casos x corridas`)**, respetando que se repiten los mismos `30` casos en `H1` y `37` casos en `H2` en ambos brazos.
- **Tokens y costo (`out/call`, `reason/call`, `text/call`, `Prod / 1k`):** `FR-020` agrega tokens a nivel de corrida (`D-051`), por lo que la unidad de inferencia es la corrida (`n_runs`). Se reportan IC 95% por bootstrap de corridas y el **test de permutacion exacto bilateral conservador** (`2 * min(p_le, p_ge)`): con `5 vs 3` (`C(8,3) = 56`), el minimo valor posible es **`p_perm = 2/56 = 0.0357`** (separacion total de rangos); con `3 vs 3` (`C(6,3) = 20`), el minimo posible es **`p_perm = 2/20 = 0.1000`**.

| Comparacion | Metrica (unidad) | `helium (low)` | `4-hydrogen (low)` | Delta `[IC 95%]` | Cambio % `[IC 95%]` | `p` (`perm` / `hier`) | Lectura |
|---|---|---:|---:|---|---|---:|---|
| `H1` intercaladas (`3` vs `3`, `30` casos) | `out / call` *(corrida)* | `705.9` | `703.1` | `+2.8` `[-36.4, +52.7]` | `+0.4%` `[-5.1%, +7.5%]` | `1.000` *(perm)* | Paridad de tokens de salida |
| `H1` intercaladas (`3` vs `3`) | `reason / call` *(corrida)* | `534.4` | `548.1` | `-13.7` `[-54.6, +38.1]` | `-2.5%` `[-9.7%, +7.0%]` | `0.700` *(perm)* | Paridad de pensamiento |
| `H1` intercaladas (`3` vs `3`) | `text / call` *(corrida)* | `171.5` | `155.0` | `+16.5` `[+13.3, +21.0]` | `+10.6%` `[+8.5%, +13.5%]` | `0.100` *(min `2/20`)* | Rangos disjuntos (`[169..176]` vs `[154..156]`) |
| `H1` intercaladas (`3` vs `3`) | `Prod / 1k` *(corrida)* | `$7.44` | `$7.42` | `+$0.02` `[-0.27, +0.39]` | `+0.3%` `[-3.6%, +5.3%]` | `1.000` *(perm)* | Paridad de costo |
| `H1` intercaladas (`3` vs `3`) | Latencia media *(pareado `30c x r`)* | `3.33s` | `3.84s` | `-0.50s` `[-0.87, -0.21]` | **`-13.1%`** `[-21.3%, -5.6%]` | **`0.0014`** *(hier)* | Mas rapido dentro de la ventana intercalada |
| `H1` todas (`5` vs `3`, sensibilidad) | `out / call` *(corrida)* | `728.9` | `703.1` | `+25.8` `[-15.6, +63.4]` | `+3.7%` `[-2.2%, +9.1%]` | `0.357` *(perm)* | Misma conclusion (paridad) |
| `H1` todas (`5` vs `3`, sensibilidad) | Latencia media *(pareado `30c x r`)* | `3.51s` | `3.84s` | `-0.33s` `[-0.71, +0.09]` | `-8.5%` `[-17.4%, +2.4%]` | **`0.1034`** *(hier)* | **No concluyente** (drift temporal con pilotos `r1/r2`) |
| **`H2` (`5` vs `3`, `37` casos)** | **`out / call`** *(corrida)* | **`372.3`** | `531.1` | **`-158.8`** `[-177.0, -139.5]` | **`-29.9%`** `[-33.4%, -26.2%]` | **`0.0357`** *(min `2/56`)* | **Reduccion solida** (rangos `[341..408]` vs `[528..536]`) |
| **`H2` (`5` vs `3`)** | **`reason / call`** *(corrida)* | **`191.3`** | `361.0` | **`-169.7`** `[-188.1, -150.3]` | **`-47.0%`** `[-52.1%, -41.5%]` | **`0.0357`** *(min `2/56`)* | **Explicada por menos thinking** (`[160..227]` vs `[357..366]`) |
| `H2` (`5` vs `3`) | `text / call` *(corrida)* | `181.0` | `170.1` | `+10.9` `[+9.2, +12.3]` | `+6.4%` `[+5.4%, +7.3%]` | `0.0357` *(min `2/56`)* | Texto ligeramente mas largo (`[178..183]` vs `[169..171]`) |
| **`H2` (`5` vs `3`)** | **`Prod / 1k`** *(corrida)* | **`$4.29`** | `$5.43` | **`-$1.14`** `[-1.28, -1.00]` | **`-21.1%`** `[-23.6%, -18.4%]` | **`0.0357`** *(min `2/56`)* | **Ahorro neto** (`[$4.06..$4.55]` vs `[$5.41..$5.47]`) |
| `H2` (`5` vs `3`) | Latencia media *(pareado `37c x r`)* | `8.05s` | `8.17s` | `-0.12s` `[-1.66, +1.42]` | `-1.5%` `[-18.3%, +19.7%]` | `0.8880` *(hier)* | Paridad en latencia (`p50` `7.60s` vs `8.50s`) |

---

## 4. Caracterizacion como profesor GEPA (`REFLECTION` `medium/32k`, estudiante `azure/gpt-4.1-mini`)

### 4.1 Resumen `H4` (DSPy `triage_factibilidad`) y `H3` (GEPA `fast_gate_v1`)

| Brazo | N | `Rob` holdout `[IC 95%]` (`SD`) | `blind_v1` (36) (`SD`) | `R calls`/run (`total`) | `R out` (`reason` + `text`)/call | `R zero` / trunc. | Latencia `R` `mean` / `p50` / `p95` | `Opt $/run` |
|---|---:|---|---|---:|---|---:|---|---:|
| **`H4`** (`triage_factibilidad`, `budget=60`) | `5` | `88.33%` `[77.5..95.0]` (`12.29`) | **`80.56%`** (`5.20`, `[75.0..88.9]`) | `1.2` (`6`) | `2,659` (`1,688` + `971`) | `0` / `0` | `10.27s` / `10.47s` / `11.70s` | **`$0.126`** |
| **`H3`** (`fast_gate_v1` GEPA, `budget=90`) | `3` | **`84.72%`** `[79.2..87.5]` (`4.81`) *(gap `+3.66`)* | - | `6.0` (`18`) | `4,013` (`2,671` + `1,342`) | `0` / `0` | `14.32s` / `13.73s` / `19.14s` | **`$0.299`** |

### 4.2 Desglose `H4` + `H2` en `flujo_intents_triage_factibilidad_blind_v1.csv` (`analyze_factibilidad_blind`)

Comando ejecutado (sobre los resultados locales de `h2_blind_v1`):
```bash
python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind \
    --results-dir dspy_gepa_poc/results/baselines/helium_phase2/h2_blind_v1 \
    --bootstrap-reps 10000 --seed 42
```

| Grupo (`blind_v1`, 36 casos `12/12/12`, sin `BLD-FAC-05`) | n | Acc | SD | Macro-F1 | Core (19) | Front (17) | Rec A | Rec B | Rec C | `C-b` front | Par `tarjeta` | `BLD-FAC-05` (amb.) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| **`baseline:helium_low`** (`TASK`, sin GEPA) | `5` | **`100.0%`** | `0.00` | **`100.0%`** | `100.0%` | **`100.0%`** | `100%` | `100%` | `100%` | **`100%`** | **`5/5`** | `5/5 no_avanza` |
| **`baseline:helium_high`** (`TASK`, sin GEPA) | `5` | **`100.0%`** | `0.00` | **`100.0%`** | `100.0%` | **`100.0%`** | `100%` | `100%` | `100%` | **`100%`** | **`5/5`** | `5/5 no_avanza` |
| `baseline:4hydrogen_low` *(ctrl simult.)* | `3` | `98.15%` | `1.60` | `98.14%` | `100.0%` | `96.08%` | `100%` | `100%` | `94.4%` | `66.7%` | `3/3` | `3/3 no_avanza` |
| `teacher:helium` (`T=gpt-4.1-mini`, `4/5 chg`) | `5` | `80.56%` | `5.20` | `80.09%` | `78.95%` | `82.35%` | `100%` | `81.7%` | `60.0%` | `0.0%` | `0/5` | `4 redi / 1 no_av` |
| *Contexto historico: `baseline:gpt41mini`* | *5* | *81.67%* | *4.21* | *80.38%* | *82.11%* | *81.18%* | *100%* | *96.7%* | *48.3%* | *0.0%* | *0/5* | - |
| *Contexto historico: `sonnet / 4-neon / 4-carbon / fable`* | *5* | *83.9–87.8%* | *3.0–6.4* | *83.0–87.5%* | *83.2–86.3%* | *84.7–89.4%* | *97–100%* | *65–85%* | *68–97%* | *20–100%* | *1/5..5/5* | - |

- **Lectura critica de `H4`:** aunque `4/5` corridas mutaron el prompt y subieron en el holdout original (`test=24`: `88.33%`, con `4/5` entre `91.67%` y `95.83%`; `3b0dcdeb` no muto, `66.67%`), **en el set ciego `blind_v1` `teacher:helium` (`80.56%`) NO supera al baseline sin profesor de `gpt-4.1-mini` (`81.67%`)**. La caida de `-7.77 pp` entre holdout y ciego muestra que los prompts propuestos se ajustan a `val` y no generalizan: `Rec C` sube solo de `48.3%` a `60.0%` (con `C-b-frontera` en `0.0%` y `tarjeta` en `0/5`), quedando por debajo de la banda historica de otros profesores (`83.9%–87.8%`). En auditoria textual, los prompts fueron limpios (largo medio `3,699` chars, `0/5` copias de plantilla de `train`, `0/5` reglas literales espurias de privacidad).
- **Lectura critica de `H3` (`fast_gate_v1` GEPA):** con `6` reflexiones por corrida (`18` propuestas reales), `helium medium` dio `Rob = 84.72%` (`[79.2..87.5]`, `gap +3.66` `[SOBREAJUSTE]`), `0` truncamientos y `$0.299/run`. Como **contexto historico no simultaneo**, quedo en la misma banda que `4-hydrogen medium` (`85.00%`, `SD=6.23`, `$0.331/run`, con `4,013` vs `5,809` tokens de salida/reflexion, `-31%` no controlado simultaneamente) y por debajo de `claude-sonnet-5-5 high` (`88.33%`, `SD=3.12`, `$0.330/run`).

---

## 5. Recomendaciones de la campana (para decision operativa)

Las siguientes son recomendaciones derivadas de lo medido en esta campana (no normas de produccion ya adoptadas; cualquier cambio en produccion requiere confirmacion del usuario y, en `triage_factibilidad`, verificacion en un set no saturado como `blind_v2`, ver `D-050` e `I-003`):

| Escenario | Recomendacion de la campana | Evidencia medida en la campana |
|---|---|---|
| **Etapa 4 `flujo_intents` (`zs_predict_v1`, `TASK`)** | Evaluar la adopcion de `gemini/gemini-helium` con `LLM_EFFORT_TASK=low` como candidato frente a `4-hydrogen low` y `4-neon low` | `95.00% SD=0.00` (`28/30` color, `0 N->R`), `p95=5.02s`, **`$7.61/1k`**; por encima en lo descriptivo del control simultaneo `4-hydrogen low` (`+1.67 pp`, 1 ficha; paridad de tokens/costo), y en contexto historico al mismo techo que `4-neon low` (`$15.82/1k`) por `-52%` de costo. |
| **Etapa 3 `triage_factibilidad` (`blind_v1`, `TASK` sin GEPA)** | Evaluar `gemini/gemini-helium (low)` cuando la tarea exija superar la banda `~91%` / frontera dificil sin optimizar (`3.5-flash-lite low` sigue siendo `~10x` mas barato en volumen si `~91%` alcanza) | **`100.0% SD=0.00`** (`180/180` global, `85/85` frontera, `5/5` pares minimos; `blind_v1` queda saturado, `D-050`); en control simultaneo contra `4-hydrogen low`: `-29.9%` `out/call`, `-47.0%` pensamiento y **`-21.1%` en costo** (`$4.29` vs `$5.43/1k`, `p_perm=0.0357`, rangos disjuntos). |
| **Configuracion de `effort` en `TASK`** | **SHOULD fijar `LLM_EFFORT_TASK=low` en estos flujos** (`H1`, `H2`, `H5`, `H6`); dejar abierto medir `high` solo en tareas donde `low` quede lejos del techo | En `H1` y `H2` (donde `low` ya estaba en `95%` y `100%`), `high` multiplico `3.4x–5.0x` el pensamiento, `2.3x–2.4x` el costo y `1.7x–3.0x` el `p95` sin mejorar exactitud (`93.67%` en `H1` por `TC-R-03` `Rojo->Negro`, empate `100%` en `H2`). En `H5` semilla (`67.78%`) `high` no fue medido. |
| **Reutilizacion de prompts congelados en `helium`** | **SHOULD re-medir** antes de reutilizar cualquier prompt optimizado para otro modelo (incluso de la misma familia) | En `H5` hubo una brecha de `-6.67 pp` entre dos prompts Gemini (`3.8-flash` `99.17%` vs `3.5-flash-lite` `92.50%`); en `H6` un unico prompt calibrado para `gpt-4.1-mini` (`5d68bf9c`) cayo `-16.67 pp` (`83.33%`, 4/24 casos sistematicos; hipotesis registrada en `I-005`). |
| **Rol profesor GEPA (`REFLECTION` `medium/32k`)** | **SHOULD NOT priorizar `gemini-helium` como profesor** frente a alternativas que si superan al baseline en `blind_v1`; si se evalua en el futuro con estudiantes Gemini, medir ese par especifico | Solo se midio sobre estudiante `azure/gpt-4.1-mini`: en `H4` (`blind_v1`, `budget=60`) dio `80.56%`, **sin superar el baseline de `gpt-4.1-mini` (`81.67%`)** y con caida de `-7.77 pp` desde holdout (`88.33%`); en `H3` dio `84.72%` (`gap +3.66`, `$0.299/run`), con `0` truncamientos pero sin evidencia simultanea de ventaja frente a otros profesores. |

---

```
[SDD-Check]
- Spec/doc leido: AGENTS.md, 00-INDEX.md, docs/SDD_PROTOCOLO.md, docs/DEVELOPMENT.md, docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md, specs/SPEC-125-proveedor-gemini.md, specs/SPECS_REGISTRY.md, historial/sdd.md, docs/IDEAS.md
- Incluye/Excluye verificado: si (analisis descriptivo de H1, H2, H5, H6, H4 y H3 + inferencia formal unicamente en el control simultaneo contra gemini-4-hydrogen; excluidos minimal, H7 RAG, text_to_sql y pruebas inferenciales sobre historicos)
- Validaciones aplicadas: python -m shared.utils.analyze_helium_campaign --bootstrap-reps 10000 --seed 42 sobre extracto versionado, ./shared/utils/ci_local.sh en verde (check_env_deps, ruff check, ruff format, bandit, pip-audit, pytest + cobertura), verificacion de referencias internas, sin emoticones
- SSOT afectado: docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md, docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md, 00-INDEX.md, docs/DEVELOPMENT.md, docs/IDEAS.md, historial/sdd.md
- Derivados a revisar: shared/utils/analyze_helium_campaign.py, docs/experiments/evidencia/helium_phase2_extract_2026-12-19.json, tests/test_analyze_helium_campaign.py
- Deuda arrastrada: D-049 (fallback textual de JSONAdapter en LiteLLM 1.108.5; 0 disparos), D-050 (saturacion de factibilidad_blind_v1 en 100% SD=0.00), D-051 (reasoning_tokens agregado por corrida en FR-020); ideas I-004 e I-005 en docs/IDEAS.md
- Riesgos/reservas: la aceptacion de reasoning_zero_calls parciales en low proviene de una enmienda post-hoc (PLAN Seccion 4.1) cuya repetibilidad por case_id solo cuenta con proxy de latencia (D-051); los tokens del control simultaneo se analizan por corrida (n=5 vs 3 -> p_perm minimo 0.0357); H4 con budget=60 evalua ~1 propuesta/corrida sobre estudiante azure/gpt-4.1-mini
```
