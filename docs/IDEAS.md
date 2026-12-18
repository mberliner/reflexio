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
| I-002 | Optimizar `gemini-3.5-flash-lite low` con GEPA sobre `flujo_intents_triage_factibilidad.yaml` y medir en `blind_v1`, para verificar si suma sobre su baseline `91.11%` (`SD 1.24`), en especial en `frontera` (`83.53%`) y `C-b-frontera` (`50.0%`) | `docs/experiments/EXPERIMENTOS_FABLE.md` (P3-blind, 2026-12-18) | Plan de experimentos (antes o en paralelo a Fase 2 `cv_triage_v3`) | nueva |
