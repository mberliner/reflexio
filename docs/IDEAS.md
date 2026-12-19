# IDEAS — Ideas sin compromiso

SSOT de las ideas nuevas del proyecto: opciones que todavia no se decidio hacer.
Cada fila resume la idea en una linea y enlaza su origen; el desarrollo vive en el
documento enlazado.

## Que va aca y que no

| Tipo | Que es | Donde |
|---|---|---|
| Idea (`I-NNN`) | Opcion sin compromiso | Este archivo |
| Deuda (`D-NNN`) | Pendiente que dejo una entrega | `historial/sdd.md` |
| Capacidad decidida | Spec en `draft` | `specs/SPECS_REGISTRY.md` |
| Experimento decidido | Plan de experimentos | `docs/experiments/` |

Reglas:

- Estados: `nueva`, `en evaluacion`, `promovida`, `descartada`.
- Una idea que se decide hacer MUST promoverse a spec o a plan de experimentos.
  Su fila queda como `promovida` con el enlace al destino.
- Una idea descartada conserva su fila con el motivo, para no reevaluarla de cero.
- Los IDs no se reutilizan.

## Ideas

| ID | Idea | Origen | Destino posible | Estado |
|---|---|---|---|---|
| I-001 | Extraer requerimientos desde transcripciones de reuniones con DSPy | `docs/experiments/plan_implementacion_toma_requerimientos.md` | Plan de experimentos; spec si el MVP pasa su Go/No-Go | nueva |
| I-002 | Optimizar `gemini-3.5-flash-lite low` con GEPA sobre `flujo_intents_triage_factibilidad.yaml` y medir en `blind_v1`, para verificar si suma sobre su baseline `91.11%` (`SD 1.24`), en especial en `frontera` (`83.53%`) y `C-b-frontera` (`50.0%`) | `docs/experiments/EXPERIMENTOS_FABLE.md` (P3-blind, 2026-12-18) | Ejecutada en `docs/experiments/EXPERIMENTOS_FABLE.md` (P3-flashlite): GEPA nativo no medible con este `train`/`val` (`5/6` sin cambio); transferencia `fable` `93.52%` (`RUIDO`, `p=0.468`) | promovida |
| I-003 | Construir `flujo_intents_triage_factibilidad_blind_v2.csv` (~24 casos no mirados) para confirmar cualquier configuracion elegida mirando `blind_v1` (p. ej. transferencia `fable` + `flash-lite`, `93.52%`) antes de adoptarla en produccion, evitando optimismo por seleccion tras ~13 brazos evaluados en `blind_v1` | `docs/experiments/EXPERIMENTOS_FABLE.md` (P3-flashlite, 2026-12-18) | Plan de experimentos si se decide adoptar un ganador en produccion | nueva |
| I-004 | Evaluar un brazo de latencia minima para `gemini-helium` (incorporando `minimal` a `EFFORTS` con enmienda a `SPEC-103`/`SPEC-125`, o comparandolo contra `thinkingBudget: 0` que hoy apaga el razonamiento en `/v1alpha` aunque esta deprecado por Google) | `docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md` (Fase previa `S2a`/`D1`, 2026-12-19) | Enmienda a `SPEC-103`/`SPEC-125` + brazo de latencia si interesa optimizar latencia/costo minimo | nueva |
| I-005 | Evaluar sistematicamente (en multiples prompts y tareas) la hipotesis de transferencia negativa cuando se reutilizan prompts optimizados por GEPA para estudiantes no razonadores (como `gpt-4.1-mini` en `H6`, donde un unico prompt `5d68bf9c` cayo `-16.67 pp` sobre `gemini-helium` por 4/24 casos sistematicos) | `docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md` (`H6`, 2026-12-19) | Plan de experimentos de transferencia cruzada si se busca generalizar una regla de reutilizacion de prompts | nueva |
