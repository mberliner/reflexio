# SPEC-100-veredicto-senal-ruido — Veredicto senal-vs-ruido del protocolo de N seeds

Estado: active
Iteracion: 4 (rev. 2026-11-29)
Relacionada con: docs/PROTOCOLO_N_SEEDS.md (SSOT del protocolo y sus umbrales); [[SPEC-111-parametros-efectivos-registrados]] (FR-008: effort/thinking);
D-018 de `historial/sdd.md` (upgrade DSPy/GEPA: origen de FR-009)

## User Story (prioridad)

Como persona que evalua una intervencion de optimizacion, quiero que el protocolo
de N seeds dictamine automaticamente si el lote nuevo es una mejora real, ruido o
techo, para decidir "funciono o no" sin interpretar los numeros a mano cada vez.
Prioridad: P1

## Requisitos funcionales

- FR-001 El protocolo MUST emitir, por cada caso con lote nuevo, un veredicto
  primario unico en `{MEJORA, REGRESION, RUIDO, SIN REFERENCIA}`.
- FR-002 El primario MUST derivarse del solapamiento del rango de Robustez del
  lote nuevo contra la referencia previa: rangos disjuntos con el nuevo por
  encima -> `MEJORA`; disjuntos con el nuevo por debajo -> `REGRESION`; rangos
  solapados -> `RUIDO`; sin filas previas del caso -> `SIN REFERENCIA`.
- FR-003 El protocolo MUST emitir flags independientes, que MAY coexistir con
  cualquier primario:
  - `SOBREAJUSTE` cuando el gap val-test `(media Opt - media Rob) > GAP_OVERFIT_PTS`.
  - `TECHO` cuando `media Baseline >= CEILING_BASELINE_PTS` Y
    `(media Opt - media Baseline) <= NOISE_EPS_PTS` (condicion conjunta).
  - `ESTABILIZA` cuando el rango de Robustez del lote nuevo es menor que el de la
    referencia previa.
- FR-004 Cada veredicto y flag emitido MUST citar los numeros que lo dispararon
  (rangos, delta, gap), no solo la etiqueta.
- FR-005 La logica del veredicto MUST vivir en una funcion pura sin I/O,
  verificable de forma aislada (sin LLM ni subprocess).
- FR-006 Los umbrales MUST ser constantes nombradas (no literales en linea) y su
  semantica MUST documentarse en `docs/PROTOCOLO_N_SEEDS.md`.
- FR-007 El veredicto MUST ser salida adicional; MUST NOT alterar la ejecucion de
  corridas, el scoring ni el formato del CSV (retrocompatibilidad).
  Enmendado por [[SPEC-106-roles-intercambiables]] FR-006 (2026-11-27): segunda
  excepcion al formato congelado, la columna `Modelo Juez`, agregada por el
  logger y no por el veredicto.
  Enmendado por [[SPEC-120-costo-real-por-resolucion]] FR-006 (2026-12-24): tercera
  excepcion, las columnas de costo medido, tambien agregadas por el logger.
- FR-008 La referencia previa MUST igualar los modelos (`Modelo Tarea` y
  `Modelo Profesor`; desde [[SPEC-106-roles-intercambiables]] FR-006, la terna con
  `Modelo Juez` y por la cadena cruda del modelo) del lote nuevo: las filas previas con un par de modelos
  distinto MUST excluirse antes de computar el veredicto (comparar robustez entre
  modelos invalida la conclusion: baseline confound, leccion 10). Cuando se
  excluyan filas, el protocolo MUST advertirlo (`[WARN]`) indicando cuantas. Si
  no queda ninguna fila comparable, el primario MUST ser `SIN REFERENCIA`.
  Enmendado por [[SPEC-111-parametros-efectivos-registrados]] FR-002 a FR-004 (2026-11-29): con la misma terna, en los
  roles `anthropic/` la referencia iguala ademas effort y thinking leidos del
  `run.json`.
- FR-009 Cada corrida completada MUST registrar las versiones instaladas de las
  librerias que deciden la comparabilidad (`dspy`, `gepa`, `litellm`, `openai`)
  en su `run.json` (clave `frameworks`) y en la columna `Versiones Librerias` del
  CSV, en forma canonica (`pkg=version` ordenado, separado por espacios). La
  referencia previa MUST igualar ademas esas versiones: las filas previas con
  versiones distintas MUST excluirse con `[WARN]` indicando cuantas, salvo que se
  pida explicitamente comparar entre versiones (`--cross-versions`, regresion de
  un upgrade), en cuyo caso MUST conservarse y advertirse que el veredicto mide
  el cambio de librerias. Las filas sin versiones registradas (anteriores a
  FR-009) MUST conservarse con `[WARN]` (comparabilidad no verificable), nunca
  completarse con un valor inferido. Esta columna es una excepcion a FR-007 (las
  otras: `Modelo Juez`, SPEC-106 FR-006, y los costos, SPEC-120 FR-006): la agrega el logger del CSV, no el veredicto.

## Criterios de exito (medibles, agnosticos a tecnologia)

- SC-001 El 100% de los casos con lote nuevo produce exactamente un primario.
- SC-002 Un caso con `media Baseline >= 85` pero `media Opt - media Baseline > 0.5`
  NO recibe flag `TECHO` (la condicion conjunta evita falsos techos cuando hay
  gradiente).
- SC-003 El veredicto produce el mismo dictamen sobre datos GEPA (escala 0-1) y
  DSPy (escala 0-100), normalizando ambos a 0-100 antes de decidir.
- SC-004 Existe al menos un test unitario por cada primario y por cada flag.
- SC-005 Dada una referencia previa con N filas de un modelo y M de otro, al
  correr seeds con el primer modelo la referencia efectiva tiene exactamente N
  filas y se reportan M exclusiones.
- SC-006 Dada una referencia previa con N filas de las mismas versiones, M de
  otras versiones y L sin versiones, la referencia efectiva tiene N + L filas y
  se reportan M exclusiones y L desconocidas; con `--cross-versions` tiene
  N + M + L filas y se advierten las M.

## Escenarios (Given/When/Then)

- Given un lote con rango de Robustez disjunto y por encima de la referencia
  previa, When se ejecuta el protocolo, Then el primario es `MEJORA`.
- Given un lote con rango de Robustez que se solapa con la referencia previa,
  When se ejecuta el protocolo, Then el primario es `RUIDO`.
- Given `media Baseline = 91` y `media Opt - media Baseline = +0.1`, When se
  evalua el lote, Then se agrega el flag `TECHO`.
- Given `media Opt - media Rob = 15`, When se evalua el lote, Then se agrega el
  flag `SOBREAJUSTE`.
- Given no hay filas previas del caso en el CSV, When se ejecuta el protocolo,
  Then el primario es `SIN REFERENCIA` y solo aplican flags internos.
- Given una referencia previa con filas de `gpt-5-mini` y de `gpt-4.1-mini`, When
  se corren seeds con `gpt-5-mini`, Then las filas de `gpt-4.1-mini` se excluyen,
  se emite `[WARN]` con la cuenta y el veredicto solo usa las filas de `gpt-5-mini`.
- Given una referencia previa corrida con `dspy=3.2.1` y un lote nuevo con
  `dspy=3.5.0`, When se ejecuta el protocolo sin opciones, Then esas filas se
  excluyen con `[WARN]` y el primario es `SIN REFERENCIA`; When se ejecuta con
  `--cross-versions`, Then se conservan, se advierte que el veredicto mide el
  cambio de librerias y el primario se calcula contra ellas.

## Coverage mapping (requisito -> derivado)

| Requisito | Derivado (codigo/test/config) |
|---|---|
| FR-001 | `shared/utils/seed_protocol.py::verdict` (primario unico); `tests/test_seed_protocol.py::TestPrimario` |
| FR-002 | `verdict` (logica de solapamiento); `TestPrimario::test_mejora_*`, `test_regresion_*`, `test_ruido_*`, `test_sin_referencia_*` |
| FR-003 | `verdict` (flags); `tests/test_seed_protocol.py::TestFlags` |
| FR-004 | `Verdict.reasons` + `Verdict.tag`; `TestEscalaYRender::test_reasons_no_vacio` |
| FR-005 | `verdict` es funcion pura; toda `TestPrimario`/`TestFlags` corre sin LLM ni subprocess |
| FR-006 | `GAP_OVERFIT_PTS`/`CEILING_BASELINE_PTS`/`NOISE_EPS_PTS` en `seed_protocol.py`; tabla en `docs/PROTOCOLO_N_SEEDS.md` (seccion "Veredicto automatico") |
| FR-007 | `report()` solo agrega salida; `run_seeds`/CSV intactos (entrada de fase 2026-06-03 en `historial/sdd.md`) |
| FR-008 | `filter_reference_by_models` + WARN en `report()`; `tests/test_seed_protocol.py::TestComparabilidadModelos`; effort/thinking: `filter_reference_by_params` (SPEC-111) |
| SC-001 | `report()` llama a `verdict` una vez por caso con lote nuevo |
| SC-002 | `TestFlags::test_no_techo_si_hay_gradiente` |
| SC-003 | `TestEscalaYRender::test_scale_lleva_gepa_0_1_a_0_100` |
| SC-004 | `TestPrimario` (4) + `TestFlags` (4) cubren cada etiqueta |
| FR-009 | `shared/logging/metadata.py::collect_framework_versions`/`format_framework_versions` + `create_run` (`frameworks`); `ExperimentLogger.log_run` (columna `Versiones Librerias`); `seed_protocol.py::filter_reference_by_versions` + WARN en `report()` + `--cross-versions`; backfill en `migrate_metrics_csv.py`; `tests/test_seed_protocol.py::TestComparabilidadVersiones`, `tests/test_shared_metadata.py::TestFrameworkVersions`, `tests/test_migrate_metrics_csv.py` |
| SC-005 | `TestComparabilidadModelos::test_conserva_solo_filas_con_mismos_modelos` |
| SC-006 | `TestComparabilidadVersiones` (exclusion, desconocidas, `cross_versions`, `report`) |
