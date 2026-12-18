# Experimentos RAG v2-v5 (`gepa_standalone`) — re-medicion valida tras `D-045`

SSOT de la campana de validacion de RAG tras corregir el bug de `SimpleRAGAdapter`
(`D-045`, cerrado en `historial/deuda_resuelta.md`): diseno progresivo de datasets
y prompts (`v2` a `v5_rag`), validacion ciega, diagnostico causal, comparacion de
profesores, trazabilidad de `Run IDs` y veredicto final.

- **Fechas:** 2026-12-16 a 2026-12-18.
- **Stack congelado:** `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`, `openai==3.57.0`.
- **Juez de referencia:** `anthropic/claude-sonnet-5-5` (`effort=medium`, `thinking=adaptive`),
  salvo la verificacion cruzada de `blind_v1` con `claude-haiku-5-5`.
- **Gasto verificado:** `$13.92 USD` en las 11 corridas GEPA (`v2` a `v5_rag`) + `$5.03 USD`
  en las 17 evaluaciones `baseline_only` guardadas en `gepa_standalone/results/baselines/`
  + `~$1.63 USD` en mediciones previas no versionadas (`blind_v1` `$1.45`, filtro train v3
  `$0.10`, pre-medicion de 6 casos v5 `$0.08`) = **`~$20.58 USD`**.
- **Nota de comparabilidad (`SPEC-100`):** todas las corridas usan `case.name`/`case.title`
  nuevos (`rag_optimization_v2`..`v5_rag`) para no mezclarse con las 136 filas historicas
  invalidas de `rag_optimization` (`D-045`).

---

## 1. Veredicto y matriz de decision

1. **Con un estudiante que no razona aparte (`azure/gpt-4.1-mini`), un prompt de control
   breve con pasos explicitos y restriccion estricta al contexto (`rag_v4_contexto.json`,
   408 caracteres) supera a GEPA en `test` (`93.17%`)** y cuesta menos en inferencia que
   los prompts largos generados por GEPA.
2. **GEPA sobre `gpt-4.1-mini` no demostro mejora generalizable sobre el control:**
   - Partiendo del control (`v4` con 5 profesores y `v5` con `sonnet` y `4-neon`), las
     7 corridas suben `val` (`+2.9` a `+6.0 pp`), pero en `test` quedan dentro del ruido
     del control (`89.92%` a `94.25%` frente a `93.17%`) y ninguna cumple el criterio de
     aprender la ventana de plazos en `test-09` (`0.25-0.33` frente a `>= 0.70`).
   - Partiendo del prompt original `rag.json` (`v5_rag`), `sonnet` no modifica el prompt
     (`90.58%` test) y `gemini-4-neon` eleva `val` a `97.29%` (`+11.88 pp`), pero en `test`
     queda empatado con `rag.json` (`90.50-91.50%` vs `90.58-90.92%`, `test-09 = 0.00`).
3. **Hallazgo causal confirmado en `blind_v2`:** un prompt optimizado por GEPA que exige
   empezar por la respuesta directa y ser conciso (`a494ac0f`) **degrada** a `gpt-4.1-mini`
   en problemas de calculo y condiciones combinadas (`16/20` -> `7/20`). Cambiar solo el
   orden (pasos primero, linea `Respuesta:` al final) recupera el desempeno (`7/20` ->
   `17/20`). Con un modelo que razona aparte (`claude-sonnet-5-5 medium`), esa caida no
   ocurre (`19/20` inicial, `18/20` GEPA; `20/20` aceptando autocorrecciones).
4. **Estudiantes que ya razonan (`claude-haiku-5-5 low`, `gemini-3.5-flash-lite low`):**
   parten altos sin GEPA en `v2` (`90.67%` y `85.42%` test); en `v3`, `flash-lite` obtiene
   `97.67%` en los 10 casos dificiles de train con el prompt inicial (no se corrio GEPA).
   El piloto `N=1` con `flash-lite` en `v2` (`7bd16010`) no mejora `val` (`87.67% -> 87.17%`).
5. **Reglas operativas derivadas para futuros casos RAG:**
   - Si el estudiante no razona aparte, el prompt inicial SHOULD pedir los pasos antes de
     la respuesta final y `adapter.task_max_tokens` MUST dimensionarse en consecuencia
     (`1000` en `v4`/`v5`, SPEC-130 FR-007; `400` corta respuestas con pasos).
   - El puntaje del juez LLM mide estilo ademas de acierto (en `blind_v1`, `sonnet` inicial
     acerto `20/20` y saco el peor puntaje de ambos jueces por agregar consejos fuera del
     contexto). Toda mejora afirmada sobre un `val`/`test` ya reutilizado MUST confirmarse
     en un set ciego nuevo.

---

## 2. Evolucion de datasets, prompts y configs

Todos los archivos viven en `gepa_standalone/experiments/`.

| Version | Config YAML | Dataset (train/val/test) | `gold_verificado` | Prompt inicial | `max_metric_calls` | `task_max_tokens` | Cambio respecto de la version previa |
|---|---|---|---|---|---:|---:|---|
| `v2` | `rag_optimization_v2.yaml` | `rag_qa_v2.csv` (9/10/20) | `si` (39/39) | `rag.json` | 60 | 400 | Primera medicion valida tras `D-045`; test ampliado a 20 casos con politicas nuevas |
| `v3` | `rag_optimization_v3.yaml` | `rag_qa_v3.csv` (23/10/20) | `si` (53/53) | `rag.json` | 60 | 400 | +10 casos dificiles en train + 4 de informacion ausente; `val-01` (bloqueado por Azure) reemplazado por `val-11` |
| `blind_v1` | — (`baseline_only`) | `rag_qa_blind_v1.csv` (0/0/20) | `si` (20/20) | — | — | 400 | Set ciego 1 (5 politicas nuevas); resulto facil ("sin margen") |
| `blind_v2` | — (`baseline_only`) | `rag_qa_blind_v2.csv` (0/0/20) | `si` (20/20) | — | — | 400 | Set ciego 2 (5 politicas nuevas, puntos debiles de v2/v3); MUST NOT usarse para optimizar |
| `v4` | `rag_optimization_v4.yaml` | `rag_qa_v4.csv` (31/16/20) | `si` (67/67) | `rag_v4_contexto.json` | 120 | 1000 | +8 train y +6 val de calculo en varios pasos (5 politicas nuevas); tope configurable (`SPEC-130` iter 3); gold `train-31` ajustado |
| `v5` | `rag_optimization_v5.yaml` | `rag_qa_v5.csv` (37/16/20) | `si` (73/73) | `rag_v4_contexto.json` | 120 | 1000 | +6 casos en train sobre plazos contados desde un hecho (3 politicas nuevas); val y test sin cambios |
| `v5_rag` | `rag_optimization_v5_rag.yaml` | `rag_qa_v5.csv` (37/16/20) | `si` (73/73) | `rag.json` | 120 | 1000 | Mismos datos y tope que `v5`, partiendo del prompt original sin pasos ni restriccion al contexto |

Prompts iniciales evaluados (`gepa_standalone/experiments/prompts/`):
- `rag.json` (160 chars): pide usar "conocimiento general y el contexto proporcionado", sin
  formato de pasos.
- `rag_v4.json` (297 chars): igual a `rag.json` mas la instruccion de escribir pasos antes
  de una linea `"Respuesta:"`.
- `rag_v4_contexto.json` (376 chars, control manual): reemplaza "conocimiento general" por
  usar solo el contexto y admitir cuando falta un dato o la politica no aclara, conservando
  los pasos previos a `"Respuesta:"`.

---

## 3. Baselines iniciales y seleccion de estudiante (`v2` y `v3`)

### 3.1 Baseline sin GEPA en `v2` (`rag.json`, `eval_repeats: 3`, juez `sonnet-5-5 medium`)

| Estudiante | Val (rango) | Test (rango) | Val sobre 9 casos sin `val-01` | Val `v3` con `val-11` | Costo tarea / 1k | Costo medicion |
|---|---:|---:|---:|---:|---:|---:|
| `claude-haiku-5-5 low` | 89.00% (2.5 pp) | 90.67% (2.2 pp) | 87.78% | 89.00% | `$0.21` | `$0.38` |
| `gemini-3.5-flash-lite low` | 87.50% (8.0 pp) | 85.42% (5.7 pp) | 86.11% | 87.50% | `$0.37` | `$0.36` |
| `azure/gpt-4.1-mini` | 77.04% (12.2 pp, 9/10) | 89.58% (3.0 pp) | 77.04% | 79.33% | `$0.17` | `$0.30` |

- Filtro de Azure: `val-01` (tope de cenas de equipo) disparo un falso positivo sistematico
  de `content_filter` (`sexual/high`) en `gpt-4.1-mini`, por lo que se reemplazo por
  `val-11` desde `v3` (`1.00` en los tres estudiantes).
- Fallo sistematico de `gpt-4.1-mini`: cuando el contexto no aclara algo, completa con una
  inferencia (`val-02`, `val-03`, `val-07`, `test-15`); tambien falla `test-09` (3/3).

### 3.2 Pilotos GEPA en `v2` y `v3` (`N=1`, profesor y juez `claude-sonnet-5-5 medium`)

| Version | Run | Estudiante | Val inicial -> final | Test GEPA (rango) | Costo | Lectura |
|---|---|---|---|---|---:|---|
| `v2` | `7bd16010` | `gemini-3.5-flash-lite low` | 87.67% -> 87.17% | 89.33% (5.5 pp) | `$0.76` | Sin mejora demostrada (`val` baja; train ya en 93-100%, profesor casi sin senal) |
| `v3` | — | `gemini-3.5-flash-lite low` | — | — | `$0.10` | Pre-filtro sobre 10 casos dificiles de train: `97.67%` (`0` bajo `0.75`); GEPA no corrido |
| `v3` | `a494ac0f` | `azure/gpt-4.1-mini` | 76.33% -> 89.67% | 91.75% (0.7 pp) | `$0.75` | Mejora `val` (rangos disjuntos) y `test-09` (`0.07 -> 1.00`), pero el prompt crece de 160 a 4717 chars (`~$0.60/1k` vs `$0.17/1k`) y empeora `test-07`, `test-12`, `test-16` |

---

## 4. Validacion ciega (`blind_v1`, `blind_v2`) y diagnostico causal

Regla fijada antes de medir: clasificacion manual a ciegas por conclusion correcta (un caso
cuenta correcto con al menos 2 de 3 repeticiones correctas); con `>= 18/20` en el prompt
inicial, "sin margen"; mejora confirmada si GEPA acierta al menos `+3` casos mas.

### 4.1 Set ciego 1 (`rag_qa_blind_v1.csv`, 20 casos x 3 repeticiones, `$1.45`)

| Estudiante y prompt | Casos correctos | Respuestas correctas | Juez `sonnet` | Juez `haiku` |
|---|---:|---:|---:|---:|
| `gpt-4.1-mini`, `rag.json` | 20/20 | 59/60 | 97.75% | 94.17% |
| `gpt-4.1-mini`, GEPA (`a494ac0f`) | 20/20 | 60/60 | 98.17% | 94.58% |
| `sonnet-5-5 medium`, `rag.json` | 20/20 | 60/60 | 87.50% | 75.92% |
| `sonnet-5-5 medium`, GEPA (`a494ac0f`) | 20/20 | 60/60 | 99.92% | 99.58% |

Veredicto: **sin margen**. Ambos jueces penalizaron los agregados fuera de contexto de
`sonnet` con prompt inicial pese a acertar 60/60 conclusiones.

### 4.2 Set ciego 2 (`rag_qa_blind_v2.csv`, 20 casos x 3 repeticiones, `$1.65`) y diagnostico causal (`$0.28`)

| Estudiante y prompt | Casos correctos | Respuestas correctas | Aceptando autocorrecciones | Juez `sonnet` | Tarea / 1k |
|---|---:|---:|---:|---:|---:|
| `gpt-4.1-mini`, `rag.json` | **16/20** | 49/60 | 16/20 | 81.58% | `$0.36` |
| `gpt-4.1-mini`, GEPA (`a494ac0f`) | **7/20** | 22/60 | 9/20 | 47.83% | `$0.64` |
| `sonnet-5-5 medium`, `rag.json` | 19/20 | 55/60 | 20/20 | 89.00% | `$5.09` |
| `sonnet-5-5 medium`, GEPA (`a494ac0f`) | 18/20 | 53/60 | 20/20 | 93.33% | `$5.56` |
| *Diagnostico:* `gpt-4.1-mini`, `a494ac0f` con pasos antes de `"Respuesta:"` | **17/20** | 50/60 | 17/20 | 84.42% | `$0.86` |

- **Veredicto en `blind_v2`:** mejora de GEPA (`a494ac0f`) **no confirmada**; con
  `gpt-4.1-mini` pierde 9 casos y MUST NOT usarse como reemplazo de `rag.json`.
- **Diagnostico causal confirmado:** manteniendo intacto el contenido de `a494ac0f` y
  cambiando solo las 4 reglas de orden/brevedad (pasos primero y limite de 1-2 frases solo
  para la linea final `"Respuesta:"`), `gpt-4.1-mini` pasa de **`7/20` a `17/20`**
  (criterio prefijado `>= 16/20`), recuperando los 9 casos rotos mas `blind2-09`.

---

## 5. Prompt de control manual y cinco profesores (`v4`)

Sobre `rag_qa_v4.csv` (`31/16/20`), al agregar pasos en `rag_v4.json` aparecio el primer
corte real por tokens (`val-13`, `finish_reason=length` con el default `400`). Se hizo
configurable `adapter.task_max_tokens` (`SPEC-130` FR-007) y se fijo en `1000` (`0` cortes).

### 5.1 Comparacion de prompts de control en `val` (`gpt-4.1-mini`, `k=3`, `task_max_tokens=1000`, `$0.39`)

| Prompt | Val (rango) | `val-02` | `val-03` | `val-07` | `val-10` | Promedio 4 casos |
|---|---:|---:|---:|---:|---:|---:|
| `rag_v4.json` (pasos + conocimiento general) | 87.08% (4.4 pp) | 0.38 | 0.55 | 0.42 | 0.70 | 0.51 |
| `rag_v4_contexto.json` (pasos + solo contexto) | **91.35%** (0.9 pp) | 0.57 | 0.50 | 0.60 | 0.98 | 0.66 |

El control en train dio `91.83%` (rango `0.8 pp`, `$0.35`) con senal clara en `train-21`,
`train-22` y `train-26`; en test dio **`93.17%`** (rango `1.8 pp`, `$0.22`). Solo 3 de 20
casos de test quedaron bajo `0.90`: `test-09` (`0.07`, 4.6 de los 6.8 pp faltantes),
`test-04` (`0.80`) y `test-08` (`0.85`).

### 5.2 Comparacion de cinco profesores en `v4` (`N=1`, `budget=120`, `LLM_EFFORT_REFLECTION=medium`, `0` fallas)

| Profesor | Run | Val inicial -> final (delta) | Test GEPA (rango) | Costo |
|---|---|---|---:|---:|
| *Control sin GEPA (`rag_v4_contexto.json`)* | — | 91.35% (0.9 pp) | **93.17%** (1.8 pp) | `$0.22` |
| `claude-sonnet-5-5` | `5cf28657` | 90.83% -> 93.75% (+2.9) | 92.58% (1.5 pp) | `$1.32` |
| `claude-fable-5-2` | `cefd5629` | 90.73% -> 95.83% (+5.1) | 92.17% (1.5 pp) | `$2.04` |
| `gemini-4-hydrogen` | `ca2dbe3d` | 91.77% -> 96.15% (+4.4) | 89.92% (4.0 pp) | `$1.29` |
| `gemini-4-neon` | `92f06bb9` | 91.25% -> 97.29% (+6.0) | 93.33% (0.5 pp) | `$1.47` |
| `azure/gpt-5.4` | `c38d8103` | 90.94% -> 94.48% (+3.5) | 92.33% (3.5 pp) | `$1.24` |

Ningun profesor mejoro `test` sobre el control (`-3.25` a `+0.16 pp`): la ganancia en `val`
fue seleccion sobre `val` y no generalizo a `test`. Nota operativa: `azure/gpt-5` no existe
en el recurso Azure (si `gpt-5.4` y `gpt-5.4-mini`); con tarea Azure y profesor Gemini,
`LLM_API_KEY_REFLECTION` MUST pasarse explicita.

---

## 6. Plazos en train (`v5`) y partida desde `rag.json` (`v5_rag`)

`rag_qa_v5.csv` agrego 6 casos en train (`train-32` a `train-37`, 3 politicas nuevas de
ventanas de plazo). Pre-medidos con el control (`$0.08`), `train-32` y `train-34` dieron
`0.00` (mismo error que `test-09`). Criterio prefijado para `v5`: `test-09 >= 0.70`.

### 6.1 `v5` — partiendo del control (`rag_v4_contexto.json`, `rag_optimization_v5.yaml`)

| Profesor | Run | Val inicial -> final (`k=3`) | Test GEPA (rango) | Test `baseline_only` | `test-09` | Costo |
|---|---|---|---:|---:|---:|---:|
| *Control sin GEPA* | — | 91.35% (0.9 pp) | — | **93.17%** (1.8 pp) | `0.07` | `$0.22` |
| `claude-sonnet-5-5` | `cf893b32` | 91.56% -> 94.90% (+3.3) | 92.50% (2.7 pp) | 91.50% (5.0 pp) | `0.25` | `$1.36 + $0.26` |
| `gemini-4-neon` | `7f74cfea` | 91.04% -> 96.25% (+5.2) | 93.50% (5.0 pp) | 94.25% (9.0 pp) | `0.33` | `$1.35 + $0.24` |

**No cumple el criterio:** `test-09` sube apenas a `0.25-0.33` (1 de 3 respuestas), lejos de
`0.70`, y `4-neon` queda `+0.3` a `+1.1 pp` del control con un rango entre repeticiones de
`5.0-9.0 pp` (dentro del ruido).

### 6.2 `v5_rag` — partiendo del prompt original (`rag.json`, `rag_optimization_v5_rag.yaml`)

| Profesor | Run | Prompt cambio | Val inicial -> final (`k=3`) | Test GEPA (rango) | Test `baseline_only` | `test-09` | Costo |
|---|---|---|---:|---:|---:|---:|---:|
| *Inicial sin GEPA (`rag.json`)* | — | — | 83.54% / 85.42% | — | **90.92%** (1.2 pp) | `0.10` | `$0.21` |
| `claude-sonnet-5-5` | `c02420f7` | No | 83.54% -> 88.23% (ruido) | 90.58% (1.0 pp) | *(identico: 90.92%)* | `0.10` | `$1.12` |
| `gemini-4-neon` | `ff813234` | Si | 85.42% -> **97.29%** (+11.9) | 91.50% (2.0 pp) | **90.50%** (2.8 pp) | `0.00` | `$1.22 + $0.20` |

- **`c02420f7` (`sonnet`, `0` fallas):** en `k=1` de busqueda la semilla saco un pico de
  `89.38%` y los 4 candidatos evaluados (`80.31-87.19%`) quedaron por debajo; todos pidieron
  responder primero de forma concisa sin pasos previos.
- **`ff813234` (`4-neon`):** `2` cortes `presupuesto` (`length`) en `val-15` con la semilla
  `rag.json`, `1` `filtro_salida` en `train-05` (iteracion 8 descartada) y `0` fallas con el
  prompt ganador (`idx=2`). El ganador aprende a restringirse al contexto y lleva `val` a
  `97.29%` (arreglando `test-02` `0.85 -> 1.00` y `test-15` `0.82 -> 1.00`), pero no incluye
  pasos ni calculos explicitos: deja `test-09` en `0.00` y degrada `test-16` (`1.00 -> 0.75`,
  no suma `$60000` ni aclara el franco), empatando a `rag.json` en test (`90.50-91.50%`) y
  quedando por debajo del control manual (`93.17%`).

---

## 7. Trazabilidad y limites metodologicos

- **Run IDs GEPA (11 corridas validas):** `7bd16010` (`v2`), `a494ac0f` (`v3`), `5cf28657`,
  `cefd5629`, `ca2dbe3d`, `92f06bb9`, `c38d8103` (`v4`), `cf893b32`, `7f74cfea` (`v5`),
  `c02420f7`, `ff813234` (`v5_rag`). Artefactos locales en `gepa_standalone/results/runs/` y
  `gepa_standalone/results/baselines/` (gitignored).
- **Limites:**
  1. Todas las corridas de `v2` a `v5_rag` son `N=1` por combinacion (no se escalaron a
     `N=5` porque ninguna mostro ventaja generalizable sobre el control manual ni cumplio los
     gates prefijados).
  2. Durante la busqueda GEPA evalua cada candidato en `val=16` con `k=1` (1 caso que varia
     `0.5` mueve `3.1 pp` el total), lo que amplifica el ruido de seleccion.
  3. El historial detallado dia a dia queda archivado en `historial/archivo/2026-12.md` y el
     cierre de deuda en `historial/deuda_resuelta.md` (`D-045`).
