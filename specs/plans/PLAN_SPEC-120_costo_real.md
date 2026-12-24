# Plan de implementacion — SPEC-120 costo real por resolucion

Fuente del plan de ejecucion de [[SPEC-120-costo-real-por-resolucion]]. La spec
define que debe cumplirse (FR/SC); este documento define en que orden se
implementa, que decisiones de diseno se proponen y en que estado esta cada fase.

Creado: 2026-12-24. Base: `918ed8e`. Estado: aprobado por el usuario y completado el 2026-12-24.
Dependencias cumplidas: SPEC-104 y SPEC-106 `active`.

## Decisiones del usuario (2026-12-24)

| ID | Pregunta | Decision |
|---|---|---|
| Q1 | Persistencia (FR-006): columnas nuevas en el CSV maestro o lectura de `run.json` | Columnas en el CSV; el detalle por fase queda en `run.json` |
| Q2 | ROI de produccion medido (FR-007) | Fuera de esta iteracion. Queda habilitado sin codigo nuevo: `baseline_only.py --split test --output` con el profesor como `LLM_MODEL_TASK` ya mide su uso, costo y scores |
| Q3 | Agrupacion del leaderboard y del ROI: hoy es (caso, tarea, profesor) y FR-008 exige la terna con juez | Agrupar por terna. Cambia la salida: grupos RAG con jueces distintos se separan |
| Q4 | La terna no distingue effort ni thinking, que cambian el costo (en `cv_triage_v3`, `claude-sonnet-5-5`: `$0.087/run` en `medium` y `$0.111/run` en `high`) | No separar grupos; marcar `mixto` cuando las corridas medidas difieran en esos parametros segun su `run.json` (SPEC-111) |

## Hallazgos sobre el codigo actual

- H1 `MetricSummary.per_case` guarda el promedio por caso, no la suma. Con
  repeticiones NE parciales, S no se puede reconstruir desde ahi: `summarize`
  debe exponer la suma (`shared/scoring/aggregation.py`).
- H2 `get_model_pricing` usa el precio de `gpt-4o-mini` si no conoce el modelo.
  FR-004 exige `N/A`: hace falta una consulta sin sustituto. `Costo Real USD`
  conserva el comportamiento actual (FR-005).
- H3 `Costo Real USD` se escribe con 6 decimales. Un caso de clasificacion puede
  costar menos de `0,0001` USD y perderia precision.
- H4 `BaseCSVLogger` ya agrega solo las columnas que faltan en un CSV existente
  (vacias en filas previas). No hace falta migracion nueva; si revisar el texto
  del `[WARN]`, que hoy solo habla de `Modelo Juez`.
- H5 Las corridas previas no se pueden recalcular: su `run.json` no separa fases.
  Hoy son 1644 filas entre ambos CSV, 747 con `Costo Real USD`.
- H6 El ROI ya usa `Costo Real USD` como costo de optimizacion. Ese valor incluye
  la evaluacion de test y el juez, asi que es algo mayor que `costo_optimizacion`.
- H7 El probe de atribucion corre en el mismo hilo que la llamada que lo dispara,
  en ambos subproyectos.
- H8 Ningun orquestador evalua hoy el baseline sobre test: la fase `referencia`
  queda definida y en cero.

## Decisiones de diseno propuestas

- D1 Fase en `UsageTracker`: estado de instancia bajo el lock existente, que fija
  el orquestador desde el hilo principal (`set_phase`). Los workers la ven porque
  no es estado de hilo (FR-001). `reset()` vuelve a `optimizacion`.
- D2 Los probes sobrescriben la fase con un `ContextVar` dentro de
  `BaselineProbe.outcome` (H7). `shared/llm/call.py` no se toca.
- D3 `snapshot()` no cambia de forma (SPEC-125 FR-020). El uso por fase sale de un
  metodo aditivo, `phase_snapshot()`.
- D4 Calculo en un modulo nuevo y puro, `shared/analysis/run_costs.py`: recibe uso
  por fase, modelos, S, casos y k; devuelve los costos o `N/A` con motivo. Los dos
  orquestadores llaman a la misma funcion.
- D5 `run.json` suma la clave `costs`: los tres costos, los de medicion (FR-003),
  uso por fase y bucket, S, casos, k, motivos de `N/A` y el precio aplicado a cada
  bucket, para poder recalcular si cambia la tabla. `usage` no cambia.
- D6 CSV (Q1): `Costo Optimizacion USD`, `Costo Caso Test USD` y
  `Costo Resolucion USD`, despues de `Costo Real USD`, con 10 decimales (H3).
  Vacio = sin medicion; `N/A` = medido pero no calculable.
- D7 Los reportes muestran los costos por caso y por resolucion cada 1000, con
  `medidas/total` de cada grupo.
- D8 El ROI conserva sus numeros: sigue usando `Costo Real USD` (H6) y la marca de
  estimado. Los costos medidos van en columnas propias (FR-007).

- D9 (revision, 2026-12-24) `mixto` exige dos o mas claves effort/thinking conocidas
  y distintas entre las corridas medidas del grupo; las que no tienen `run.json`
  legible se informan aparte. `param_key` y `make_param_resolver` se mueven de
  `seed_protocol.py` a `shared/logging/metadata.py` y se reexportan; `load_metrics`
  conserva el `results_dir` de cada fila.
- D10 Los reportes distinguen tres estados por costo: sin medicion, `N/A` y numero,
  con un parser propio (no `parse_real_cost`). El conteo del promedio es por costo:
  con 3 corridas medidas y una `N/A` se muestra `2/3`.
- D11 Moneda con decimales adaptables: un costo distinto de 0 nunca se ve `$0.00`. Las
  cifras de ROI, ahorro y break-even se rotulan `(estimado)`.
- D12 El comando ROI lista los grupos con Tarea == Profesor, con ROI `N/A` y sus
  costos medidos.
- D13 El orquestador DSPy crea el logger del CSV al guardar, no al construirse: los
  entry points que no registran corridas no deben reescribirlo.

## Fases

Cada fase cierra con el pipeline local en verde y un commit
`feat(spec-120): <fase> <resumen>`. Tests primero, sin red. La spec sigue en
`draft` hasta la fase 6.

| Fase | Contenido | Archivos | FR / SC | Estado |
|---|---|---|---|---|
| 0 | Resolver Q1 a Q4 en la spec y actualizar su Contexto; enmendar SPEC-100 FR-007 (tercera excepcion) | `specs/` | - | hecho |
| 1 | Uso por fase, con hilos y probes | `shared/llm/usage.py`, `shared/llm/attribution.py` | FR-001, SC-004 | hecho |
| 2 | Suma S, precio sin sustituto y calculo puro | `shared/scoring/aggregation.py`, `shared/analysis/roi_calculator.py`, `shared/analysis/run_costs.py` | FR-002 a FR-005; SC-002, SC-003, SC-005 | hecho |
| 3 | Fases en ambos orquestadores y `run.json`, incluidas las corridas abortadas | `gepa_standalone/universal_optimizer.py`, `dspy_gepa_poc/reflexio_declarativa.py`, `shared/logging/metadata.py` | FR-001, FR-004, FR-006; SC-001 | hecho |
| 4 | Columnas del CSV | `shared/logging/csv_writer.py`, loggers de ambos subproyectos | FR-006 | hecho |
| 5 | Leaderboard y ROI: columnas medidas, terna y marca `mixto` | `shared/analysis/measured_costs.py`, `shared/analysis/leaderboard.py`, `shared/analysis/roi_calculator.py`, `shared/analysis/base.py`, `shared/logging/metadata.py` | FR-007, FR-008 | hecho |
| 6 | Docs, corrida real y cierre | `docs/analisis/`, `specs/`, `historial/` | FR-009; SC-001, SC-002, SC-006 | hecho |

Las fases 1 y 2 son independientes entre si. La 3 necesita ambas; la 4 y la 5 van
en orden despues de la 3.

## Tests clave

- Un worker creado antes o despues de `set_phase` registra en la fase vigente.
- Un probe disparado durante test suma en `atribucion` y no mueve
  `costo_por_caso_test` ni `costo_por_resolucion` (SC-004).
- k=1 y k=3 con igual comportamiento dan el mismo `costo_por_resolucion` (SC-003),
  tambien con una repeticion NE (H1).
- La suma por fases coincide con `Costo Real USD` (SC-005).
- S = 0, test vacio, sin casos evaluados y modelo sin precio dan `N/A` con motivo.
- Una fila anterior figura como "sin medicion", nunca como costo 0.

## Verificacion real (fase 6)

Una corrida DSPy, una GEPA sin juez y una RAG, con configs existentes y chicas. En
cada una se recalcula `costo_por_resolucion` a mano (SC-002). Son llamadas pagas:
MUST pedirse autorizacion al usuario, con el costo estimado, antes de lanzarlas.

### Resultado de la verificacion real (2026-12-24)

Tarea `azure/gpt-4.1-mini`, profesor y juez `anthropic/claude-sonnet-5-5`. Gasto total:
`$0.7639`. Costos en USD.

| Corrida | k | Optimizacion | Por caso | Por resolucion | S | Juez en test | `Costo Real USD` |
|---|---|---|---|---|---|---|---|
| DSPy `sentiment_hard` | 1 | 0.025477 | 0.00022269 | 0.00025695 | 13.0 | - | 0.028818 |
| GEPA `cv_extraction_v3` | 1 | 0.058545 | 0.00059967 | 0.00060471 | 23.8 | - | 0.072937 |
| RAG `rag_optimization_v3` | 3 | 0.459330 | 0.00035943 | 0.00038857 | 55.5 | 0.181260 | 0.662156 |

- Recalculo independiente, con los precios escritos a mano: los tres costos coinciden en
  las tres corridas, y la suma por fases con `Costo Real USD` (diferencia menor a 1e-6,
  por su redondeo a 6 decimales).
- S se recalculo desde `Robustez Score` x casos x k; en `cv_extraction_v3`, ademas, caso
  por caso desde el log. Las corridas no persisten el score de cada caso de test.
- Ninguna corrida disparo probes de atribucion ni tuvo llamadas sin tokens: SC-004 y esos
  casos limite quedan verificados solo con tests.
- Las filas previas de ambos CSV quedaron identicas, con las columnas nuevas vacias.

## Riesgos

- `costo_por_resolucion` depende de la metrica: solo es comparable dentro del mismo
  caso y metrica. El reporte lo aclara.
- El promedio de un grupo excluye las corridas `N/A` (p. ej. S = 0) y puede verse
  mejor de lo real; por eso se muestra `medidas/total`.
- Un proveedor que no informa tokens en algunas llamadas subestima los costos:
  `costs.llamadas_sin_tokens` las cuenta y la corrida avisa.
- Para Q2, `baseline_only.py` de DSPy evalua siempre con k=1; el de GEPA respeta
  `eval_repeats`.
- Agrupar por terna (Q3) cambia filas del leaderboard que hoy se comparan a mano.

## Bloqueos

Ninguno.
