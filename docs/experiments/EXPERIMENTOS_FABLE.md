# Experimentos con `claude-fable-5-2` — profesor y modelo unico

SSOT del programa Fable 5.2: resultados, veredicto y pruebas preparadas. Tarifa
usada: `$8 / $40` por 1M de tokens (`shared/analysis/roi_calculator.py`).

- **Fecha:** 2026-12-16. Stack: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`.
- **Gasto:** `$6.61 USD` (`$1.60` P3, `$0.93` P1, `$0.87` P2, `$0.98` S0, `$2.23` S1 a S3).
- **Fallas:** `0` truncamientos, `0` `filtro_salida`, `0` `429`, `0` casos `NE`.
- **Acceso:** confirmado en API real como tarea y como reflexion.

## 1. Veredicto

1. **Como profesor en triage de factibilidad** da el mejor promedio medido
   (`97.50%`), pero el veredicto de `SPEC-100` es `RUIDO`: los rangos se solapan y la
   ventaja sobre `4-carbon` es menor a una ficha de 24.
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
2. Ampliar el test de triage de factibilidad con fichas dificiles y reevaluar los
   prompts ya guardados de los cuatro profesores, sin reoptimizar.
3. ~~Volver a medir RAG con las condiciones de `D-045`.~~ **Cerrado (2026-12-18):**
   re-medido en `v2`..`v5_rag` (incluido Fable `cefd5629` en `v4`) y consolidado en
   `docs/experiments/EXPERIMENTOS_RAG_V2_V5.md`; deuda `D-045` cerrada en
   `historial/deuda_resuelta.md`.
