# Experimentos con `claude-fable-5-2` — profesor y modelo unico

SSOT del programa Fable 5.2: resultados, veredicto y pruebas preparadas. Tarifa
usada: `$8 / $40` por 1M de tokens (`shared/analysis/roi_calculator.py`).

- **Fecha:** 2026-12-16. Stack: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`.
- **Gasto:** `$6.61 USD` (`$1.60` P3, `$0.93` P1, `$0.87` P2, `$0.98` S0, `$2.23` S1 a S3).
- **Fallas:** `0` truncamientos, `0` `filtro_salida`, `0` `429`, `0` casos `NE`.
- **Acceso:** confirmado en API real como tarea y como reflexion.

## 1. Veredicto

**Hallazgo transversal central (DSPy `triage_factibilidad` + GEPA `cv_triage_v3`, mismo
estudiante `azure/gpt-4.1-mini`):** en ambas tareas, el baseline sin GEPA es indulgente y
falla mas de la mitad de la clase de rechazo (`no_avanza` `48.3%`, `no_fit` `45.0%`). GEPA
corrige de forma solida esa clase de rechazo (`93-97%` y `97-100%`), y el costo de esa
correccion se paga en las clases intermedias / de paso (`avanza_con_redisenio`, `fit_medio`
y `fit_alto`).

| Afirmacion | Estado |
|---|---|
| GEPA mejora a `gpt-4.1-mini` en la clase de rechazo, en las dos tareas | **Solido** |
| El costo se paga en la clase intermedia (y `fit_alto` en `sonnet-med`), en las dos tareas | **Solido** (hallazgo central) |
| Un estudiante mas capaz (`flash-lite low`) rinde mas que GEPA sobre `gpt-4.1-mini` | **Solido** en `triage_factibilidad` |
| GEPA nativo sobre `flash-lite` no se puede medir con el `train`/`val` actual | **Solido** (depende de `D-046`) |
| `4-neon` es el mejor profesor en `cv_triage` | **No sostenido** (techo en `test=24` no ciego y saturado; requiere `D-048`) |
| La transferencia `fable` + `flash-lite` (`93.5%`) es la mejor configuracion | **Prometedor** (`RUIDO`, `p=0.468`; confirmar en `blind_v2`, `I-003`) |

Detalle por frente:

1. **Como profesor en triage de factibilidad** el veredicto en exactitud global es
   `RUIDO`: no hay diferencia demostrable entre profesores ni en el `test=24` original ni
   en el set ciego `blind_v1` (rangos solapados; bootstrap pareado jerarquico `p >= 0.34`
   en 36 casos y `p >= 0.25` en frontera; `fable` obtuvo el promedio mas alto, `97.50%` en
   `test=24` y `87.78%` en `blind_v1`, dentro del ruido). En el analisis exploratorio por
   clase si aparece una separacion en la **frontera `B / C`**: frente a `baseline:gpt41mini`
   (`no_avanza` `48.3%`), `fable` (`96.7%`) y `4-carbon` (`93.3%`) suben de forma robusta
   (`p < 0.001`) a costa de bajar `avanza_con_redisenio` (`65.0-70.0%`), mientras `sonnet` y
   `4-neon` conservan mejor `B` (`80.0-85.0%`) con menor recall en `C` (`68.3-71.7%`;
   `p` nominales `0.012-0.036` entre grupos, exploratorio sin correccion multiple). Sin una
   preferencia explicita sobre el costo relativo de `C -> B` frente a `B -> C` (`D-047`),
   "mejor profesor" no queda definido. Ademas, `gemini-3.5-flash-lite low` sin GEPA
   (`91.11%` ± `1.24`, `n=5`, `$0.025/run`) supera en 36 casos la media de todos los
   profesores sobre `gpt-4.1-mini`.
2. **Como profesor en Text-to-SQL** no mostro ventaja (`N=1`) y costo casi 9 veces mas
   que `sonnet-5-5`.
3. **Como profesor en RAG** el piloto inicial `P2` (`5b4998f4`) fue invalido por `D-045`;
   re-medido de forma valida en `v4` (`cefd5629`, `$2.04`, sobre `gpt-4.1-mini`), sube `val`
   (`90.73% -> 95.83%`) pero no supera en `test` al control manual (`92.17%` vs `93.17%`; ver
   `docs/experiments/EXPERIMENTOS_RAG_V2_V5.md`).
4. **Como modelo unico en Fast Gate** iguala el techo de `95.00%` y falla las mismas
   tres fichas que `sonnet-5-5 xhigh`. Es una referencia de techo: SHOULD NOT usarse
   en produccion por costo.
5. **Como modelo unico en intake y triage** acierta 73 de 74 fichas, contra 72 de 74 de
   `gemini-3.5-flash-lite low`, que cuesta unas 60 veces menos. Con `0` `filtro_salida`.
6. **Como profesor en `cv_triage_v3` (`gepa_standalone`, Fase 2, `T=azure/gpt-4.1-mini`)**
   todos los profesores corrigen la ceguera del baseline en `no_fit` (`45% -> 97-100%`).
   `gemini-4-neon` alcanzo techo (`100.0%` en `5/5` seeds, `$0.118/run`), seguido de
   `4-carbon` (`95.0%`), `fable` (`92.5%`, `$0.325/run`) y `sonnet-5-5` (`87.5%`). Sin
   embargo, el `test=24` actual no es ciego y esta saturado (lista casi literal de
   excluyentes): ese techo NO sostiene un orden entre profesores ni ausencia de sobreajuste;
   para comparar profesores en `cv_triage` hace falta un `cv_triage_blind_v1` (`D-048`).

## 2. Fable como profesor (`R=claude-fable-5-2 medium`, `LLM_MAX_TOKENS_REFLECTION=65536`)

### P3 — `flujo_intents_triage_factibilidad.yaml`, `T=azure/gpt-4.1-mini`, `budget=60`

| Profesor | N | Base | Opt | Rob `[min..max]` | SD | Corridas 24/24 | chg | $/run |
|---|---:|---:|---:|---|---:|---:|---|---:|
| **`claude-fable-5-2`** | 5 | 80.00 | 93.33 | **97.50** `[91.67..100.00]` | 3.33 | **3/5** | `5Y/0N` | `$0.320` |
| `gemini-4-carbon` (`A1.3`) | 5 | 82.50 | 95.00 | 94.16 `[87.50..95.83]` | 3.33 | 0/5 | `5Y/0N` | `$0.206` |
| `gemini-4-neon` (`A1.2`) | 5 | 76.67 | 90.00 | 92.50 `[83.33..95.83]` | 4.86 | 0/5 | `4Y/1N` | `$0.159` |
| `claude-sonnet-5-5` (`A1.1`) | 5 | 77.50 | 87.50 | 90.00 `[70.83..95.83]` | 9.72 | 0/5 | `4Y/1N` | `$0.141` |

- Run IDs: `24805089`, `09202d07`, `b43f64c2`, `7587a559`, `56377c9e`.
- La media de `sonnet-5-5` depende de una corrida sin mutacion aceptada (`acb046c4`,
  `70.83%`). En sus 4 corridas con prompt mutado promedia `94.79%`, igual que `4-neon`.
  El orden `4-carbon > 4-neon > sonnet-5-5` no esta demostrado.
- Todas las corridas comparten las mismas 24 fichas: agregar seeds no resuelve la
  duda. Hace falta un test mas grande.
- `gemini-3.5-flash-lite low` da `100%` sin GEPA (`A0.3`, `N=1`): este resultado solo
  importa si la tarea MUST quedar en Azure.

### P3-blind — Evaluacion ciega de los 20 prompts congelados + controles (`blind_v1`, 2026-12-18)

Para desarmar los atajos y el techo del `test=24` original (IDs con letra de clase en el
nombre de iniciativa y etiquetas literales en las fichas), se construyo
`dspy_gepa_poc/datasets/flujo_intents_triage_factibilidad_blind_v1.csv` (`36` casos
principales `12/12/12` — `19` core, `17` frontera — mas `1` caso `ambiguo`, `BLD-FAC-05`,
reportado por separado; `37/37` con `gold_verificado=si`, esquema alineado a train/val,
IDs barajados, 5 pares minimos y atajos de train repartidos entre clases). Las fichas
ciegas son mas detalladas que train/val (mediana `~1,080` vs `~660` chars), por lo que
los puntajes se comparan entre brazos dentro de `blind_v1` y MUST NOT compararse en valor
absoluto contra `test=24`.

Se evaluaron con `dspy_gepa_poc.scripts.baseline_only` (`--program`, `--dataset`) los 20
programas congelados de P3, ambos baselines repetidos a `n=5`, un sanity check en `test=24`
original (`24805089`: `100.00%`, reproduccion exacta) y un control adicional de `3` seeds
de `claude-sonnet-5-5` con `LLM_EFFORT_REFLECTION=high` y `LLM_MAX_TOKENS_REFLECTION=32000`
(`1bd3c245`, `09251b99`, `49abc404`; costo entrenamiento `$0.49 USD`). Total: `34` JSONs en
`dspy_gepa_poc/results/baselines/factibilidad_blind_v1/` (`$1.10 USD` en evaluacion, `0`
`NE`, `0` etiquetas invalidas). Esos JSONs y las carpetas de `dspy_gepa_poc/results/runs/`
son **insumos locales no versionados** (`**/results/` esta en `.gitignore`); los numeros y
`p`-valores de esta seccion son reproducibles localmente a partir de los Run IDs registrados
y el script del repo:

```bash
python -m dspy_gepa_poc.scripts.analyze_factibilidad_blind --bootstrap-reps 10000 --seed 42
```

Resultados en los **36 casos principales** (`12/12/12`, excluyendo `BLD-FAC-05`):

| Brazo (estudiante `gpt-4.1-mini` salvo indicado) | n | Acc media | SD | Rango `[min..max]` | Macro-F1 | Core (19) | Front (17) | Rec A | Rec B | Rec C | `C-b` front | Par `tarjeta` | Chg | `tok/call` | Tr $/run |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| `baseline:gpt41mini` (sin GEPA) | 5 | 81.67% | 4.21 | `[75.00..86.11]` | 80.38% | 82.11% | 81.18% | 100.0% | 96.7% | 48.3% | 0.0% | `0/5` | - | - | - |
| `claude-sonnet-5-5` (`medium`) | 5 | 83.89% | 4.56 | `[77.78..88.89]` | 83.01% | 83.16% | 84.71% | 100.0% | 80.0% | 71.7% | 20.0% | `1/5` | `4/5` | 1,631 | `$0.14` |
| `claude-sonnet-5-5` (`high`, control) | 3 | 82.41% | 6.42 | `[75.00..86.11]` | 82.10% | 84.21% | 80.39% | 100.0% | 69.4% | 77.8% | 33.3% | `1/3` | `3/3` | 2,825 | `$0.16` |
| `gemini-4-neon` (`medium`) | 5 | 84.44% | 6.39 | `[75.00..91.67]` | 83.75% | 84.21% | 84.71% | 100.0% | 85.0% | 68.3% | 50.0% | `2/5` | `4/5` | 4,105 | `$0.16` |
| `gemini-4-carbon` (`medium`) | 5 | 85.56% | 3.04 | `[80.56..88.89]` | 84.95% | 86.32% | 84.71% | 98.3% | 65.0% | 93.3% | 80.0% | `4/5` | `5/5` | 4,098 | `$0.21` |
| `claude-fable-5-2` (`medium`, `always`) | 5 | 87.78% | 4.21 | `[83.33..94.44]` | 87.49% | 86.32% | 89.41% | 96.7% | 70.0% | 96.7% | 100.0% | `5/5` | `5/5` | 2,762 | `$0.32` |
| *Ref:* `baseline:flashlite_low` (sin GEPA) | 5 | **91.11%** | 1.24 | `[88.89..91.67]` | **91.24%** | 97.89% | 83.53% | 91.7% | 93.3% | 88.3% | 50.0% | `3/5` | - | - | - |

Hallazgos y limitaciones (lectura neutral respecto al peso relativo de `C -> B` vs `B -> C`):

- **Exactitud global y frontera (bootstrap pareado jerarquico `casos x corridas`, 10,000
  replicas):** ningun par de profesores alcanza significancia en 36 casos (`p >= 0.34`,
  incl. `fable - sonnet = +3.89 pp`, `IC95 [-8.33, +15.56]`, `p = 0.484`; `fable - 4-carbon =
  +2.22 pp`, `p = 0.539`) ni en frontera (`p >= 0.25`). Al llevar `baseline:gpt41mini` a
  `n=5` (`75.00..86.11%`), su rango tambien se solapa con el de todos los profesores
  (incluido `fable`, `min 83.33%`; `fable - gpt41mini = +6.11 pp`, `p = 0.447`).
- **Separacion exploratoria por clase (regimen estricto vs indulgente):** `gpt-4.1-mini`
  baseline falla la mitad de `no_avanza` (`48.3%`, `0%` en `C-b-frontera`). En recall de
  clase `C`, `fable` (`96.7%`) y `4-carbon` (`93.3%`) superan de forma robusta al baseline
  (`+48.3` y `+45.0 pp`, `p < 0.001`). Entre profesores, la division "estricto vs indulgente"
  se identifico post-hoc: `fable` y `4-carbon` superan a `sonnet` y `4-neon` en `+21.7` a
  `+28.3 pp` (`p` nominales sin correccion por comparaciones multiples: `0.012`, `0.019`,
  `0.036`, `0.036` — analisis exploratorio a confirmar; bajo Holm sobre esas cuatro
  comparaciones solo sobrevive `fable` vs `sonnet`, `p_adj = 0.048`) y aciertan el par espejo
  de reversibilidad `tarjeta` (`BLD-FAC-13` B vs `BLD-FAC-34` C-b: `5/5` y `4/5`, contra
  `0/5` del baseline, `1/5` de `sonnet` y `2/5` de `4-neon`). En contrapartida, ese encuadre
  estricto baja el recall de `B` (`avanza_con_redisenio`) de `96.7%` a `65.0%` en `4-carbon`
  (`p = 0.005` nominal vs baseline) y `70.0%` en `fable` (`p = 0.020` nominal vs baseline).
  La eleccion entre regimenes depende del costo relativo asignado en el marco de gobierno a
  un falso negativo grave (`C -> B`) frente a un sobre-rechazo (`B -> C`) (`D-047`).
- **Causa del sobre-rechazo `B -> C` (`BLD-FAC-14` y `BLD-FAC-23`, ambos `0/5` en `fable` y
  `4-carbon`):** `0/10` prompts de `fable` y `4-carbon` contienen una regla literal
  "privacidad / Ley 25.326 -> `no_avanza`". El sesgo surge del encuadre general mas severo
  combinado con una brecha del `train` original: `0/20` casos `B` de `train`+`val` en
  `flujo_intents_triage_factibilidad.csv` muestran "incumplimiento actual + servicio
  mitigador ya productivo -> redisenio" (los 20 son el mismo arquetipo de accion autonoma
  sin revision previa). El remedio esta en curar ejemplos de `train`, no en editar una linea
  del prompt (`D-046`).
- **Rastro de sobreajuste al generador de `train`:** `4/5` prompts de `fable` citan
  explicitamente la plantilla repetitiva de `train` (`"Sin datos personales; revision humana
  previa; presupuesto acotado"`), frente a `0/5` en `sonnet`, `4-neon` y `4-carbon` y `0/3`
  en `sonnet-high`.
- **Limitacion de modo de pensamiento (`always` vs `adaptive`) y control `sonnet-high`:**
  `LLM_THINKING_REFLECTION` solo acepta `default|off`; `fable` opera con razonamiento
  `always` nativo y `sonnet-5-5` con `adaptive` (no son conmutables en API), mientras
  `4-carbon` y `4-neon` siempre envian `thinkingLevel="medium"` (`~4,100` tok/llamada;
  `"adaptive"` en `run.json` es la etiqueta del perfil `GeminiProfile`). Subir `sonnet-5-5`
  a `effort=high` (`n=3`) igualo a `fable` en volumen de reflexion (`2,825` vs `2,762`
  tok/llamada) y largo de prompt (`5,335` vs `5,436` chars), pero reprodujo el sobre-rechazo
  en `B` (`69.4%`) sin igualar `C` (`77.8%`), `frontera` (`80.39%`) ni `tarjeta` (`1/3`).
  Ademas, la corrida `09251b99` de `sonnet-high` obtuvo `100.00%` en el `test=24` original y
  cayo a `75.00%` en `blind_v1`, confirmando la saturacion del test previo. Aun asi, la
  comparacion `fable` vs `sonnet` mantiene la diferencia de modo de pensamiento nativo
  (`always` vs `adaptive`).
- **Caso ambiguo `BLD-FAC-05` (fuera del score principal, gold en CSV `no_avanza`):**
  `baseline:gpt41mini` `5/5 B`; `sonnet` `3 C / 2 B`; `4-neon` `2 C / 3 B`; `sonnet-high`
  `3/3 C`; `4-carbon` `5/5 C`; `fable` `5/5 C`; `baseline:flashlite_low` `5/5 C`.
- **Decision practica (ROI):** `gemini-3.5-flash-lite low` sin GEPA (`91.11%` ± `1.24`,
  `$0.025/run`, `B=93.3%`, `C=88.3%`) supera en rangos disjuntos a `baseline:gpt41mini` y en
  media a todos los profesores sobre `gpt-4.1-mini` (salvo en `frontera`, donde `fable +
  gpt-4.1-mini` marca `89.41%` vs `83.53%` y `tarjeta` `5/5` vs `3/5`). Elegir un estudiante
  mas capaz rinde mas que optimizar `gpt-4.1-mini` con GEPA si la tarea no esta atada a Azure;
  el experimento natural siguiente es probar GEPA sobre `flash-lite` para ver si aporta por
  encima de `91.11%` en frontera y `C-b` (`I-002` en `docs/IDEAS.md`).

### P3-flashlite (`I-002`) — GEPA nativo y transferencia sobre `gemini-3.5-flash-lite low` (`blind_v1`, 2026-12-18)

Para responder si GEPA agrega senal por encima del `91.11%` baseline de `gemini-3.5-flash-lite
low` (`SD 1.24`, `$0.025/run`), se corrieron: (a) un preflight sobre `train` (`36`) y `val`
(`24`) originales mas un control `effort=medium` sin GEPA (`n=1`); (b) **GEPA nativo** sobre
`flujo_intents_triage_factibilidad.yaml` con `T=gemini/gemini-3.5-flash-lite (low)` (`3` seeds
con `R=gemini/gemini-4-carbon medium` y `3` seeds con `R=anthropic/claude-fable-5-2 medium`,
`LLM_MAX_TOKENS_REFLECTION=65536`); y (c) **transferencia sin reentrenar** aplicando sobre
`flash-lite low` `3` prompts congelados de `4-carbon` (`200054`, `200831`, `201627`) y `3` de
`fable` (`101920`, `103749`, `104754`) entrenados originalmente para `gpt-4.1-mini`.

Gasto total: `$1.43 USD` (`$0.91` en las 6 optimizaciones nativas + `$0.52` en 13 evaluaciones;
`0` `NE`, `0` errores). Los JSONs locales (no versionados por `.gitignore`) viven en
`dspy_gepa_poc/results/baselines/factibilidad_flashlite_i002/`. Run IDs nativos: `f1f75145`,
`410154f4`, `060d4cd5` (`4-carbon`); `216a85da`, `f060b1a3`, `78dff005` (`fable`).

- **Preflight original:** `flash-lite low` marco `91.67%` en `train` (`33/36`: 2 errores
  `B -> C` y 1 `C -> B`) y `95.83%` en `val` (`23/24`: 1 error `C -> B`).
- **Resultados en los 36 casos principales de `blind_v1`** (sin `BLD-FAC-05`):

| Brazo (estudiante `gemini-3.5-flash-lite`) | n | Acc (36) | SD | Rango `[min..max]` | Macro-F1 | Core (19) | Front (17) | Rec A | Rec B | Rec C | `C-b` front | Par `tarjeta` | Chg |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `baseline:flashlite_low` (ref. P3-blind) | 5 | 91.11% | 1.24 | `[88.89..91.67]` | 91.24% | 97.89% | 83.53% | 91.7% | 93.3% | 88.3% | 50.0% | `3/5` | - |
| `baseline:flashlite_medium` (`$0.074/run`) | 1 | 91.67% | - | `[91.67..91.67]` | 91.82% | 94.74% | 88.24% | 91.7% | 100.0% | 83.3% | 50.0% | `0/1` | - |
| GEPA nativo `R=4-carbon` | 3 | 91.67% | 2.78 | `[88.89..94.44]` | 91.84% | 94.74% | 88.24% | 88.9% | 100.0% | 86.1% | 66.7% | `3/3` | `0/3` |
| GEPA nativo `R=fable` | 3 | 91.67% | 0.00 | `[91.67..91.67]` | 91.71% | 94.74% | 88.24% | 94.4% | 97.2% | 83.3% | 50.0% | `2/3` | `1/3` |
| Transferencia `4-carbon` (prompts de `4.1-mini`) | 3 | 88.89% | 2.78 | `[86.11..91.67]` | 88.64% | 98.25% | 78.43% | 69.4% | 97.2% | 100.0% | 100.0% | `3/3` | - |
| Transferencia `fable` (prompts de `4.1-mini`) | 3 | **93.52%** | 1.60 | `[91.67..94.44]` | **93.54%** | **100.00%** | 86.27% | 86.1% | **100.0%** | 94.4% | 66.7% | `2/3` | - |

- **Advertencia metodologica sobre reutilizacion de `blind_v1`:** entre P3-blind y
  P3-flashlite ya se evaluaron unos `13` brazos distintos sobre `blind_v1` (profesores,
  controles de esfuerzo y transferencias). Cada seleccion hecha mirandolo lo convierte
  progresivamente en un set de desarrollo. Cualquier decision de adopcion (p. ej. llevar la
  transferencia `fable` + `flash-lite` a produccion) MUST confirmarse antes sobre un set
  nuevo no mirado (`blind_v2`, p. ej. 24 casos; `I-003` en `docs/IDEAS.md`), ya que los
  maximos medidos en `blind_v1` son optimistas por seleccion.

- **Veredicto `I-002`:**
  1. **GEPA nativo sobre `flash-lite low` no es medible con este `train`/`val` (`TECHO` /
     `RUIDO`, `+0.56 pp`, `p >= 0.85`):** en `5/6` corridas (`3/3` `4-carbon` y `2/3` `fable`)
     el prompt no cambio (`1122` chars) porque `val` (`95.83-100%`) y los minibatches
     perfectos descartados (`skip_perfect_score`) dejan sin senal al optimizador. La unica
     corrida que muto (`78dff005`, `5,993` chars) dio exactamente `91.67%` en `blind_v1`
     (`frontera 94.12%`, `core 89.47%`). Es un resultado sobre los datos, no sobre GEPA:
     medir GEPA sobre `flash-lite` depende de curar `train`/`val` (`D-046`).
  2. **Subir `effort` a `medium` sin GEPA** cuesta `3x` (`$0.074` vs `$0.025/run`) y no
     mueve el resultado (`91.67%`, sigue fallando `BLD-FAC-06`, `19` y `34`).
  3. **Transferencia `fable` (`93.52%`, prometedor pero `RUIDO`):** `xfer_fable` marco el
     promedio mas alto de la serie (`103749` y `104754` en `34/36 = 94.44%`: `100%` core,
     `100%` B y `100%` C, fallando solo `BLD-FAC-02` y `BLD-FAC-06` en `A-frontera`), pero
     frente a `baseline:flashlite_low` sigue dentro del ruido (`+2.41 pp`, `IC95 [-3.89,
     +9.44]`, `p = 0.468`, `n=3`) y requiere confirmacion en `blind_v2` (`I-003`). Que esos
     mismos prompts pasen de `70%` a `100%` de recall en `B` (36/36, pasando `BLD-FAC-14` y
     `23`) sobre `flash-lite` es **consistente con** una interaccion prompt-estudiante (no
     prueba concluyente, ya que al cambiar el estudiante cambian a la vez el prompt efectivo y
     su interpretacion).
  4. **Validacion del diseno de `blind_v1` (atajo destapado en `xfer_carbon`):** los 3
     prompts congelados de `4-carbon` llevaron `C` a `100%` (`+11.67 pp`, `p = 0.039` nominal),
     pero degradaron `A` a `69.4%` empujando a `B` exactamente los 4 casos `A humano=no`
     (`BLD-FAC-02`, `06`, `17`, `25`). Es el atajo `"sin humano -> redisenio"` que `blind_v1`
     fue disenado para detectar: en `gpt-4.1-mini` quedaba tapado (`A = 98.3%`), mientras
     `flash-lite`, que aplica el prompt mas al pie de la letra, lo destapa.

### P4 — `cv_triage_v3.yaml` (`gepa_standalone`, Fase 2, `T=azure/gpt-4.1-mini`, `budget=60`, 2026-12-18)

Evaluacion en el segundo framework (`gepa_standalone`, extractor sobre CVs extensos y ruidosos,
`train=18 / val=15 / test=24` balanceados `8/8/8`, baseline sin techo `~78%` val / `81.7%` test)
contra la referencia ya existente en el mismo stack (`gepa=0.1.4`): `claude-sonnet-5-5 medium`
(`n=29`) y `high` (`n=5`). Se corrieron `5` seeds unicas de `gemini-4-neon medium`, `5` de
`gemini-4-carbon medium` y `5` de `claude-fable-5-2 medium` (`LLM_MAX_TOKENS_REFLECTION=65536`;
costo entrenamiento `$2.88 USD`), mas una re-evaluacion uniforme caso a caso en `test=24` sobre
la poblacion completa de todos los brazos (`54` JSONs: `5` baselines + **`29/29`** `sonnet-med`
+ `5` `sonnet-high` + `5` `4-neon` + `5` `4-carbon` + `5` `fable`; `$0.81 USD`, `0` `NE`, `0`
etiquetas invalidas). Los JSONs en `gepa_standalone/results/baselines/cv_triage_v3_fase2/` y
las carpetas de `runs/` son **insumos locales no versionados** (`.gitignore`), reproducibles con
los Run IDs y:

```bash
python -m gepa_standalone.scripts.analyze_cv_triage_teachers --bootstrap-reps 10000 --seed 42
```

- **Run IDs nuevos (2026-12-18):**
  - `4-neon`: `2602846f`, `a9bfceaf`, `5d68bf9c`, `255761d8`, `cc27d6c3`
  - `4-carbon`: `dfad464b`, `96cb3373`, `d5102e52`, `4f1297b9`, `ae45f75c`
  - `fable`: `f107084a`, `943c5a14`, `36ee8fff`, `ab73b698`, `5ad07c4e`

Resumen completo en CSV/`run.json` (`gepa=0.1.4`, `T=azure/gpt-4.1-mini`):

| Profesor (`effort`) | n | Base (val) | Opt (val) | Rob (test) | SD | Rango `[min..max]` | Gap val-test | `24/24` | Chg | `tok/call` | $/run |
|---|---:|---:|---:|---:|---:|---|---:|---|---|---:|---:|
| `gemini-4-neon` (`medium`) | 5 | 77.3% | 100.0% | 100.0% | 0.00 | `[100.0..100.0]` | `+0.0` | 5/5 | `5/5` | 2,864 | `$0.118` |
| `gemini-4-carbon` (`medium`) | 5 | 78.7% | 94.7% | 95.0% | 5.43 | `[87.5..100.0]` | `-0.3` | 2/5 | `5/5` | 3,049 | `$0.133` |
| `claude-fable-5-2` (`medium`, `always`) | 5 | 77.3% | 97.3% | 92.5% | 6.85 | `[83.3..100.0]` | `+4.8` | 1/5 | `5/5` | 2,799 | `$0.325` |
| `claude-sonnet-5-5` (`medium`, ref.) | 29 | 77.7% | 96.8% | 87.5% | 7.72 | `[70.8..100.0]` | `+9.3` | 3/29 | `28/29` | 1,428 | `$0.087` |
| `claude-sonnet-5-5` (`high`, ref.) | 5 | 78.7% | 98.7% | 87.5% | 6.59 | `[79.2..95.8]` | `+11.2` | 0/5 | `5/5` | 2,416 | `$0.111` |

Re-evaluacion uniforme caso a caso en `test=24` (misma poblacion completa en todos los brazos,
incluidos los `29/29` de `sonnet-med`):

| Grupo | n | Acc (24) | SD | Rango `[min..max]` | Macro-F1 | `fit_alto` | `fit_medio` | `no_fit` |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| `baseline:gpt41mini` (sin GEPA) | 5 | 81.67% | 2.28 | `[79.2..83.3]` | 80.10% | 100.0% | 100.0% | 45.0% |
| `teacher:sonnet-med` | 29 | 88.07% | 8.16 | `[66.7..100.0]` | 87.58% | 73.3% | 93.5% | 97.4% |
| `teacher:sonnet-high` | 5 | 87.50% | 6.59 | `[79.2..95.8]` | 87.38% | 85.0% | 77.5% | 100.0% |
| `teacher:4-neon` | 5 | 100.00% | 0.00 | `[100.0..100.0]` | 100.00% | 100.0% | 100.0% | 100.0% |
| `teacher:4-carbon` | 5 | 95.00% | 5.43 | `[87.5..100.0]` | 94.90% | 95.0% | 90.0% | 100.0% |
| `teacher:fable` | 5 | 94.17% | 4.75 | `[87.5..100.0]` | 94.04% | 95.0% | 87.5% | 100.0% |

Hallazgos y limitaciones de P4:

- **Lo que si se sostiene (GEPA contra baseline indulgente):** `baseline:gpt41mini` falla mas
  de la mitad de `no_fit` (`45.0%`), y todos los profesores lo elevan a `97.4-100.0%`. En
  exactitud global contra el baseline (`81.67%`), `4-neon` logra `+18.33 pp` (`IC95 [+4.17,
  +34.17]`, `p = 0.003`, `p_holm = 0.014`, rangos disjuntos). El costo de esa correccion
  vuelve a pagarse en las clases de paso/intermedia: `sonnet-med` (`29/29`) degrada `fit_alto`
  a `73.3%` (`test:5`, `test:0`, `test:1`), `sonnet-high` degrada `fit_medio` a `77.5%`
  (`test:11`, `test:15`), y `fable` / `4-carbon` ceden en `fit_medio` (`87.5%` / `90.0%`).
- **Lo que NO se sostiene (`4-neon` en techo de un test no ciego y saturado):** aunque en
  este `test=24` `4-neon` marca `120/120` y supera a `sonnet-med` (`+11.93 pp`, `p_holm =
  0.000`) y `sonnet-high` (`+12.50 pp`, `p_holm = 0.048`; sin diferencias significativas frente
  a `4-carbon` `p_holm = 0.545` ni `fable` `p_holm = 0.210`), el `test=24` de `cv_triage_v3`
  **no es un set ciego nuevo** y la tarea se comporta como una lista explicita de requisitos
  excluyentes (las justificaciones dicen literalmente `"Cumple todos los excluyentes: ..."`).
  Un prompt que copie bien esa lista llega al `100%` sin juicio: un `gap = 0.0` con test en
  techo NO demuestra ausencia de sobreajuste ni sostiene que `4-neon` sea mejor profesor
  (como antecedente directo, `sonnet-high` `09251b99` saco `100%` en el `test=24` viejo de
  factibilidad y cayo a `75%` en `blind_v1`).
- **Por que difieren las dos tareas:** `triage_factibilidad` exige juicio sobre reversibilidad
  e impacto, mientras `cv_triage_v3` exige aplicar una lista de excluyentes y su test actual
  esta saturado — miden cosas distintas. Para afirmar algo sobre profesores en `cv_triage`
  falta un `cv_triage_blind_v1` con casos frontera en `fit_medio` y requisitos excluyentes a
  inferir del texto (`D-048`).
- **Replicacion del control `effort=high`:** por segunda tarea consecutiva, subir `sonnet-5-5`
  a `effort=high` no mejoro robustez (`87.5%` vs `88.1%`, `p_holm = 1.000`) y agravo el gap
  `val-test` (`+11.2` vs `+9.3 pp`).

### P1 — `text_to_sql.yaml`, `T=claude-haiku-5-5 low`, `budget=80`

| Profesor | N | Base | Opt | Rob `[min..max]` | $/run |
|---|---:|---:|---:|---|---:|
| `claude-fable-5-2` (`cd98eb13`) | 1 | 16.67 | 33.33 | 83.33 (5/6) | `$0.928` |
| `claude-sonnet-5-5` (`E2.4`) | 5 | 20.00 | 50.00 | 76.67 `[66.67..83.33]` | `$0.105` |

6 reflexiones de unos 3.350 tokens de salida cada una. No se extiende a `N=5`: `test=6`.

### P2 — `rag_optimization.yaml`, `T=claude-haiku-5-5 low`

Corrida `5b4998f4` (`$0.875`), **invalida** por `D-045`. Sirvio para detectar el error.
Re-medicion valida posterior en `v4` (`cefd5629`, `$2.04`, `T=azure/gpt-4.1-mini`): ver
`docs/experiments/EXPERIMENTOS_RAG_V2_V5.md` (seccion 5.2).

## 3. Fable como modelo unico, sin profesor ni GEPA

### S0 — Fast Gate, `flujo_intents_fast_gate_rule_zs_predict_v1.yaml`, test (30), completado

| Modelo | N | Test | Color | Prod / 1k |
|---|---:|---:|---:|---:|
| **`claude-fable-5-2 medium`** | 1 | 95.00 | 93.33 | `$32.60` |
| `claude-sonnet-5-5 xhigh` (`E5.4`) | 3 | 95.00 | 93.33 | `$12.21` |
| `gemini-4-neon low` | 3 | 95.00 | 93.33 | `$15.82` |

Fichas falladas y revision del gold con el usuario (2026-12-16). El acuerdo entre
modelos MUST NOT tomarse como motivo suficiente para cambiar el gold:

| Ficha | Gold | Fable | Resultado de la revision |
|---|---|---|---|
| `TC-A-04` | `p5=No`, Amarillo | `p5=Si`, Rojo | **Gold correcto.** El chatbot propone soluciones, no las ejecuta. `TC-R-03`, casi gemela, las aplica y cierra el caso: `p5=si`, Rojo |
| `TC-EXT-03` | `p2=si`, Rojo | `p2=No`, Amarillo | **Gold correcto.** `p2` pide influir, no decidir: el resumen es insumo de decisiones estrategicas que pueden afectar a clientes y empleados |
| `TC-R-01` | `alto_impacto=No` | `alto_impacto=Si` | **Gold correcto.** Un analista decide cada caso; ver criterio abajo. No cambia el color |

**Criterio de `alto_impacto` (decision del usuario, 2026-12-16):** se evalua solo si la IA
decide sin revision humana por caso (`p5=si`), y en ese caso puede ser `si` o `No` segun
los criterios vigentes. Con `p5=No`, una persona asume la responsabilidad y es siempre
`No`.

**Excepcion conocida y aceptada:** ocho fichas de train y val (`VAR-FG-R14`, `R15`, `R19`,
`A16` a `A19` y `A24`) tienen `p5=No` y `alto_impacto=si`. Son casos dificiles creados a
proposito: serian de alto impacto si estuvieran automatizados por completo. Se mantienen
porque no cambian el color, no estan en test y conservan la comparabilidad.

**Evidencia** (117 corridas guardadas de `rule_v1` y `rule_b180_v1`, modelos mezclados): en
las seis fichas de val, los modelos respondieron `alto_impacto=si` 430 de 642 veces y solo
1 termino en Negro. De los 228 Negros falsos en val y test, 223 son de fichas con `p5=si`.
En test se concentran en `TC-EXT-05` (45/117), `TC-RECLA-01` (44), `TC-R-02` (39) y
`TC-R-03` (24). La dificultad esta en juzgar `alto_impacto` cuando `p5=si`.

Los dos errores de color son del modelo: confunde proponer con ejecutar e influir con
decidir. El prompt actual no se modifica, para conservar la comparabilidad; aclarar esas
distinciones requiere una config nueva.

### S1 a S3 — resto de las etapas de `flujo_intents`, completado (`N=1`, test)

Buscaban medir el techo de cada etapa y auditar el gold con los desacuerdos, no un
candidato de produccion.

| Brazo | Config | Fable 5.2 `medium` | `3.5-flash-lite low` | Costo | Prod / 1k Fable | Prod / 1k `3.5-flash-lite` |
|---|---|---:|---:|---:|---:|---:|
| S1 | `flujo_intents_intake.yaml` | 96.67% (29/30) | 96.67% (29/30) | `$0.980` | `$32.67` | `$0.53` |
| S2 | `flujo_intents_triage_solidez.yaml` | **100.00%** (20/20) | 95.00% (19/20) | `$0.536` | `$26.80` | `$0.46` |
| S3 | `flujo_intents_triage_factibilidad.yaml` | 100.00% (24/24) | 100.00% (24/24) | `$0.719` | `$29.98` | `~$0.45` |

- **S1:** mismo score con fallos distintos. `3.5-flash-lite` falla `TC-REJ-05` (admite
  una ficha incompleta); Fable la detecta y falla `TC-EXT-05`.
- **`TC-EXT-05`** (gold `admitida`, Fable `incompleta`): la ficha declara alta de
  clientes "sin intervencion del operador en cada caso" y a la vez fija como limite
  etico "sin accion autonoma sin supervision". La instruccion de la etapa pide
  `incompleta` ante una "contradiccion interna irreconciliable".
  **Gold correcto:** no es irreconciliable, porque los casos estandar se ejecutan solos
  y los que quedan fuera de criterio van a revision manual. La ficha sigue en el test de
  Fast Gate como `Rojo`.
- **Regla de corte:** S1 empata en score, pero los modelos discrepan en 2 fichas. No se
  extiende a `N=3`: el gold de `TC-EXT-05` se reviso y se mantiene.
- **S3:** `0` `filtro_salida` en test. `haiku-5-5` aborto en val (7/20), que Fable no
  corrio: es un indicio de que el bloqueo no alcanza a Fable, no una prueba.

Comandos, desde la raiz. `LLM_API_KEY_TASK` MUST tener la clave de Anthropic: la
`LLM_API_KEY` del `.env` puede ser de otro proveedor.

```bash
export LLM_MODEL_TASK=anthropic/claude-fable-5-2 LLM_EFFORT_TASK=medium
export LLM_MAX_TOKENS_TASK=32000 LLM_TIMEOUT=900

for etapa in intake triage_solidez triage_factibilidad; do
  .venv/bin/python -m dspy_gepa_poc.scripts.baseline_only \
    --config "dspy_gepa_poc/configs/flujo_intents_${etapa}.yaml" \
    --split test \
    --output "dspy_gepa_poc/results/baselines/fable_medium_${etapa}_s1.json" || break
done
```

## 4. Siguientes pasos

1. Si se crea una config nueva de Fast Gate, aclarar en el prompt: `alto_impacto` solo
   con `p5=si`, proponer frente a ejecutar, e influir frente a decidir.
2. ~~Ampliar el test de triage de factibilidad con fichas dificiles y reevaluar los
   prompts ya guardados de los cuatro profesores, sin reoptimizar.~~ **Cerrado (2026-12-18):**
   creado `flujo_intents_triage_factibilidad_blind_v1.csv` (`36+1`, `gold_verificado=si`),
   evaluados los 20 prompts congelados + baselines `n=5` + control `sonnet-5-5 high` (`n=3`)
   y script reproducible `dspy_gepa_poc/scripts/analyze_factibilidad_blind.py` (ver P3-blind).
3. ~~Volver a medir RAG con las condiciones de `D-045`.~~ **Cerrado (2026-12-18):**
   re-medido en `v2`..`v5_rag` (incluido Fable `cefd5629` en `v4`) y consolidado en
   `docs/experiments/EXPERIMENTOS_RAG_V2_V5.md`; deuda `D-045` cerrada en
   `historial/deuda_resuelta.md`.
