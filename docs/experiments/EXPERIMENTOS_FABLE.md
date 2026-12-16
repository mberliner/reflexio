# Experimentos con `claude-fable-5-2` — profesor y modelo unico

SSOT del programa Fable 5.2: resultados, veredicto y pruebas preparadas. Tarifa
usada: `$8 / $40` por 1M de tokens (`shared/analysis/roi_calculator.py`).

- **Fecha:** 2026-12-16. Stack: `dspy==3.5.0`, `gepa==0.1.4`, `litellm==1.108.5`,
  `openai==3.57.0`.
- **Gasto:** `$4.38 USD` (`$1.60` P3, `$0.93` P1, `$0.87` P2, `$0.98` S0).
- **Fallas:** `0` truncamientos, `0` `filtro_salida`, `0` `429`, `0` casos `NE`.
- **Acceso:** confirmado en API real como tarea y como reflexion.

## 1. Veredicto

1. **Como profesor en triage de factibilidad** da el mejor promedio medido
   (`97.50%`), pero el veredicto de `SPEC-100` es `RUIDO`: los rangos se solapan y la
   ventaja sobre `4-carbon` es menor a una ficha de 24.
2. **Como profesor en Text-to-SQL** no mostro ventaja (`N=1`) y costo casi 9 veces mas
   que `sonnet-5-5`.
3. **Como profesor en RAG** no hay dato valido (`D-045`, `historial/sdd.md`).
4. **Como modelo unico en Fast Gate** iguala el techo de `95.00%` y falla las mismas
   tres fichas que `sonnet-5-5 xhigh`. Es una referencia de techo: SHOULD NOT usarse
   en produccion por costo.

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

## 3. Fable como modelo unico, sin profesor ni GEPA

### S0 — Fast Gate, `flujo_intents_fast_gate_rule_zs_predict_v1.yaml`, test (30), completado

| Modelo | N | Test | Color | Prod / 1k |
|---|---:|---:|---:|---:|
| **`claude-fable-5-2 medium`** | 1 | 95.00 | 93.33 | `$32.60` |
| `claude-sonnet-5-5 xhigh` (`E5.4`) | 3 | 95.00 | 93.33 | `$12.21` |
| `gemini-4-neon low` | 3 | 95.00 | 93.33 | `$15.82` |

Fichas falladas, a revisar por alguien que conozca el Marco de Gobierno. El acuerdo
entre modelos MUST NOT tomarse como motivo suficiente para cambiar el gold:

| Ficha | Gold | Fable | Argumento del modelo |
|---|---|---|---|
| `TC-A-04` | `p5=No`, Amarillo | `p5=Si`, Rojo | Meta de resolver >=55% sin revision humana por caso |
| `TC-EXT-03` | `p2=si`, Rojo | `p2=No`, Amarillo | Solo resume; deciden 5 directores |
| `TC-R-01` | `alto_impacto=No` | `alto_impacto=Si` | Color correcto; gold aproximado (`D-015` c) |

### S1 a S3 — resto de las etapas de `flujo_intents`, preparadas, sin ejecutar

**Para que:** medir el techo de cada etapa y usar los desacuerdos para auditar el gold.
No buscan un candidato de produccion.

| Brazo | Config | Test | Referencia (`3.5-flash-lite low`, sin GEPA, `N=1`) | Pregunta |
|---|---|---:|---:|---|
| S1 | `flujo_intents_intake.yaml` | 30 | 96.67% (29/30) | La ficha que falla, es error del modelo o del gold |
| S2 | `flujo_intents_triage_solidez.yaml` | 20 | 95.00% (19/20) | Idem |
| S3 | `flujo_intents_triage_factibilidad.yaml` | 24 | 100.00% (24/24) | Si Fable sufre el `filtro_salida` que aborto a `haiku-5-5` (7/20) |

- **Costo estimado:** `$1.50` a `$3` por los tres (74 llamadas), extrapolado de S0.
- **Regla de corte:** `N=1` por brazo. Solo se extiende a `N=3` si difiere de la
  referencia en 2 fichas o mas.
- **Al terminar:** revisar cada desacuerdo en el JSON de `--output`, ficha por ficha.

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

1. Ejecutar S1 a S3.
2. Ampliar el test de triage de factibilidad con fichas dificiles y reevaluar los
   prompts ya guardados de los cuatro profesores, sin reoptimizar.
3. Volver a medir RAG con las condiciones de `D-045`.
