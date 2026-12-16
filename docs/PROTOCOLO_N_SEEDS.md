# Protocolo de N Seeds (senal vs ruido)

SSOT del protocolo para distinguir mejoras reales de ruido en los casos de
optimizacion. Cubre el script `shared/utils/seed_protocol.py`, los configs y
datasets `_v2`, la convencion `gold_verificado` y la interpretacion de resultados.

## Proposito

Una corrida unica no distingue una mejora real de la suerte: las llamadas LLM
(temperatura > 0) y la busqueda estocastica de GEPA hacen que el mismo config
de un resultado distinto cada vez. El protocolo ejecuta cada caso N veces (seed
distinto por corrida) y reporta media, rango y desvio del lote, mas el gap
val-test, para que la decision "funciono o no" se tome sobre una distribucion y
no sobre un punto.

## Invocacion

Siempre como modulo desde la raiz del repo (ver convencion en `AGENTS.md`):

```bash
python -m shared.utils.seed_protocol \
    --config dspy_gepa_poc/configs/dynamic_cv_profile_v2.yaml \
    --config dspy_gepa_poc/configs/dynamic_cv_triage_v2.yaml \
    --config gepa_standalone/experiments/configs/cv_extraction_v2.yaml \
    --seeds 5
```

Argumentos:

| Flag | Default | Descripcion |
|------|---------|-------------|
| `--config` | (requerido, repetible) | Ruta a config YAML. Una por caso. |
| `-n`, `--seeds` | 5 | Corridas por config. |
| `-j`, `--jobs` | 1 | Corridas en paralelo (1 = secuencial). |
| `--report-only` | off | No ejecuta; solo agrega filas ya presentes en el CSV. |

El framework (DSPy vs GEPA) y el CSV de metricas se infieren de la ruta del config.

## Que hace (flujo)

```
COMANDO: python -m shared.utils.seed_protocol --config ... --seeds 5
   |
   |  por CADA --config:
   v
1. ConfigInfo(yaml)
   - ruta "dspy_gepa_poc" -> entry dspy_gepa_poc.reflexio_declarativa
     ruta "gepa_standalone" -> entry gepa_standalone.universal_optimizer
   - case.name / title -> filtro del CSV
   - summary_csv del proyecto, dataset_path, eval_repeats
   v
2. FOTO PREVIA (read_rows): filas existentes del caso -> "referencia previa"
   v
   existe dataset?  --NO-->  [SKIP] (no gasta tokens)
   |  SI
   v
3. run_seeds(N): N subprocess (secuencial o -j en paralelo)
   seed 1 .. seed N:
      python -m <entry_point> --config <yaml>   (= corrida normal)
        self.seed = generate_seed()  (aleatorio, distinto cada vez)
        - eval baseline en val
        - GEPA optimiza (eval_repeats=k: cada medicion promedia k veces)
        - mide Optimizado en val
        - mide Robustez en test
      cada corrida ESCRIBE artefactos estandar:
        results/runs/<Caso>_<timestamp>/  (run.json, config_snapshot.yaml,
                                           optimized_program.json/final_prompt.txt)
        results/experiments/metricas_optimizacion.csv  (+1 fila)
        results/.metadata/  (environment.json, experiment.meta.json)
   v
4. FOTO POSTERIOR + report():
   nuevas = after - before  (por Run ID)
   COMPARABILIDAD: la referencia previa se filtra para conservar solo las filas
     con la misma terna (Modelo Tarea, Modelo Profesor, Modelo Juez) que el lote nuevo; las demas
     se excluyen con [WARN] (comparar robustez entre modelos invalida la
     conclusion -> baseline confound, leccion 10). Con la misma terna, en los
     roles cuyo proveedor registra effort/thinking (`anthropic/`, `gemini/`) iguala
     tambien effort y thinking (SPEC-111, SPEC-125 FR-013). Iguala las versiones
     de librerias (columna Versiones Librerias, SPEC-100 FR-009): otras
     versiones se excluyen con [WARN] salvo --cross-versions; filas sin
     versiones (legacy) se conservan con [WARN].
   agrega Base/Opt/Robustez: media, min, max, rango, desvio
   escala GEPA 0-1 -> 0-100
   gap val-test = media(Opt) - media(Rob)   (>3 pts -> marca posible sobreajuste)
   delta robustez vs referencia previa
   veredicto: primario (MEJORA/REGRESION/RUIDO/SIN REFERENCIA) + flags
              (SOBREAJUSTE/TECHO/ESTABILIZA), citando los numeros
   v
SALIDA por stdout (el protocolo NO escribe a disco).
```

### Limite del proveedor y pausa entre corridas (SPEC-115)

- Si una seed sale con el codigo 75 (limite de tasa del proveedor, ver
  `docs/DEVELOPMENT.md`), `run_seeds` corta de inmediato las seeds restantes
  informando "limite del proveedor"; `main` salta tambien los `--config`
  restantes, reporta lo medido hasta ahi y sale con 75. Cualquier otro codigo
  distinto de 0 sigue contando como falla y se sigue con las demas seeds.
- `BATCH_COOLDOWN=N` (segundos, entero >= 0, default 0) pausa entre seeds y entre
  `--config`, solo con `--jobs 1`; con `--jobs > 1` se ignora con un `[WARN]`. Un
  valor invalido se rechaza antes de lanzar nada.

### Que NO hace

- No calcula scores propios: solo dispara las corridas estandar y lee el CSV.
- No hace test de significancia formal (t-test, intervalos de confianza): el
  veredicto es heuristico, basado en solapamiento de rangos y umbrales fijos
  (ver "Criterio de exito"). Es el criterio conservador del proyecto para N
  chico, no una prueba estadistica.
- No calcula macro-F1: el CSV guarda accuracy agregada (ver Limitaciones).
- No modifica leaderboard ni `analyze`; es complementario.

## Artefactos y trazabilidad

Cada corrida deja la metadata de reproducibilidad de 3 niveles (SSOT en
`docs/analisis/METADATA_REPRODUCIBILIDAD.md`). La cadena para auditar un resultado:

```
fila CSV (Run ID + Run Directory) --> results/runs/.../run.json --> seed + models
```

Trazabilidad (auditar de que corrida vino un numero): SI, completa.

Reproducibilidad (re-correr un seed y obtener lo mismo): NO. El seed se
genera con `generate_seed()` y solo se registra en `run.json`; no siembra
`random`/`numpy` ni se pasa a GEPA/DSPy, y no es inyectable desde config/env.
Es una etiqueta de auditoria, no una palanca de determinismo. Para el protocolo
esto es lo deseado: se busca variacion aleatoria distinta en cada seed para
medir varianza.

## Configs y datasets v2

Cada config `_v2` = baseline congelado + `eval_repeats: 3` + UNA intervencion
(una sola variable por experimento):

| Config | Intervencion | Dataset |
|--------|--------------|---------|
| `dspy_gepa_poc/configs/dynamic_cv_profile_v2.yaml` | umbrales fuzzy `industria_previa` y `educacion_principal` 0.70/0.75 -> 0.85 | `cv_profile.csv` (sin cambios) |
| `dspy_gepa_poc/configs/dynamic_cv_triage_v2.yaml` | `metric_feedback: true` + dataset balanceado | `cv_triage_v2.csv` |
| `gepa_standalone/experiments/configs/cv_extraction_v2.yaml` | dataset ampliado | `cv_extraction_v2.csv` |

Los datasets `_v2` se regeneran con `python -m shared.utils.build_cv_v2_datasets`.
Contenido redactado por un modelo distinto a los que estan bajo prueba (evita
circularidad), con ruido de la vida real inyectado en los inputs (acentos
faltantes, typos, emails con formato roto, fechas en formatos mixtos, mezcla
ES/EN, abreviaturas, campos ausentes). Balance:

- `cv_triage_v2.csv`: train 10, val 12 (4/4/4), test 21 (7/7/7).
- `cv_extraction_v2.csv`: train 6, val 10, test 20.

### Convencion `gold_verificado`

Ambos CSV `_v2` llevan la columna `gold_verificado` con valor `no`. Indica que
el gold es un BORRADOR generado automaticamente y debe ser revisado por una
persona (poner `si`) antes de confiar en los datos como test. La columna NO la
usa el pipeline: no es output de signature ni `required_field`, por lo que queda
fuera de `eval_fields` y no afecta el score. Es una desviacion deliberada del
esquema estandar de dataset (`split` + inputs + outputs).

## Criterio de exito (como reconocer una mejora)

Comparar el lote `_v2` contra su referencia previa, no una corrida suelta:

1. El rango del lote nuevo NO se solapa con el de la referencia previa.
2. El gap val-test (Opt - Rob) es <= 3 pts (gaps mayores indican sobreajuste:
   el optimizado sube en val pero no generaliza a test).
3. Caer la varianza entre seeds (rango/desvio mas chico) tambien cuenta como
   exito: significa que la intervencion estabilizo la seleccion del prompt.

**Comparabilidad de modelos (prerequisito).** La referencia previa solo es valida
si usa los MISMOS modelos (`Modelo Tarea`, `Modelo Profesor` y `Modelo Juez`) que
el lote nuevo (SPEC-106 FR-006). La clave es la terna con la cadena cruda del CSV:
`azure/gpt-4o` y `openai/gpt-4o` cuentan como modelos distintos (pueden diferir en
version de despliegue y filtros), y cambiar solo el juez (RAG) separa las filas.
`Modelo Juez` esta vacia fuera de RAG. El protocolo lo garantiza automaticamente:
filtra las filas previas con una terna distinta y avisa con `[WARN]` cuantas
excluyo. Una fila RAG sin `Modelo Juez` (CSV sin migrar) no es comparable con una
corrida nueva: el aviso sugiere correr `shared/utils/migrate_metrics_csv.py`, que
completa el juez con el profesor en las filas RAG previas. Comparar robustez entre
modelos distintos mide el cambio de modelo, no la intervencion (baseline confound,
ver `LECCIONES_APRENDIDAS.md` seccion 10). El modelo lo fija el `.env`
(`LLM_MODEL_TASK`/`LLM_MODEL_REFLECTION`/`LLM_MODEL_JUDGE`, ver
`docs/configuracion/LLM_CONFIG.md`); para reproducir una referencia hay que correr con su misma
terna (se puede forzar por variable de entorno, que gana sobre el `.env`).

**Comparabilidad de effort y thinking (SPEC-111).** Con la misma terna, dos
corridas Claude pueden diferir en `LLM_EFFORT_<ROL>` o `LLM_THINKING_<ROL>`
(`docs/configuracion/LLM_CONFIG.md`), y eso cambia el resultado. Despues de igualar la terna y
antes de igualar versiones, el protocolo filtra la referencia previa por el par
(effort, thinking) que cada fila registro en `run.json["models"][<rol>]`:

- Solo cuentan los roles cuyo proveedor registra effort/thinking (hoy `anthropic/`
  y `gemini/`; task, reflection y judge si hay `Modelo Juez`). En los demas
  proveedores esos valores los fija el modelo y ya estan cubiertos por la terna;
  una fila sin esos roles es comparable con cualquier otra de su terna. Los roles
  mixtos (p. ej. estudiante `gemini/` y profesor `anthropic/`) aportan cada uno su
  par.
- El lote nuevo fija los valores de referencia. Sin claves conocidas en el lote
  nuevo no se filtra. Una fila previa con otro par conocido se excluye.
- Una fila cuyo par no se puede leer (sin `run.json`, sin `models.<rol>`, o
  anterior a SPEC-103 sin las claves `effort`/`thinking`) se conserva y se avisa:
  el protocolo no infiere valores ausentes. Una clave presente con `null` es un
  valor conocido.
- No hay `--cross-params`: effort y thinking son configuracion del modelo, igual
  que la terna, que tampoco tiene `--cross-models`. `temperature` y `max_tokens`
  no entran en este filtro: viven en el YAML y son intervenciones a medir.

Avisos nuevos de `report()`:

- `[WARN] referencia previa: N fila(s) excluidas: misma terna de modelos pero otro
  effort/thinking (lote nuevo: ...); no son comparables.` Nombra los valores del
  lote nuevo por rol, p. ej. `reflection effort=medium thinking=adaptive`.
- `[WARN] referencia previa: N fila(s) Claude sin effort/thinking verificable (sin
  run.json o anterior a SPEC-103); se conservan.`
- Sin lote nuevo (`--report-only` o `[SKIP]`): `[WARN] la referencia previa mezcla
  effort/thinking distintos con la misma terna; sin lote nuevo no se filtra.`

Si tras el filtro no queda referencia, el veredicto es `SIN REFERENCIA`.

**Comparabilidad de librerias (SPEC-100 FR-009).** Igual que los modelos, un
cambio de `dspy`, `gepa`, `litellm` u `openai` cambia el optimizador, la
evaluacion o el transporte. Cada corrida registra sus versiones (`run.json`
clave `frameworks` y columna `Versiones Librerias` del CSV) y el protocolo
excluye de la referencia las filas con otras versiones, avisando con `[WARN]`.
Para medir a proposito el efecto de un upgrade (regresion, D-018) se usa
`--cross-versions`: las conserva y advierte que el veredicto mide el cambio de
librerias. Las filas anteriores a FR-009 no tienen versiones: se conservan con
`[WARN]` (no se adivinan). Los CSV previos ganan la columna con
`python -m shared.utils.migrate_metrics_csv` (rellena desde `run.json` cuando
lo tiene; si no, la deja vacia).

### Veredicto automatico

Desde 2026-06-03 el protocolo emite un veredicto que codifica las tres reglas de
arriba (funcion pura `verdict` en `shared/utils/seed_protocol.py`, testeada en
`tests/test_seed_protocol.py`). Se compone de un **primario** (relacion de la
Robustez del lote nuevo con la referencia previa) y **flags** independientes que
pueden coexistir con cualquier primario:

| Etiqueta | Tipo | Condicion | Significado |
|---|---|---|---|
| `MEJORA` | primario | rangos de Rob disjuntos y el nuevo por encima | la intervencion supera el ruido entre seeds |
| `REGRESION` | primario | rangos disjuntos y el nuevo por debajo | empeoro de forma distinguible |
| `RUIDO` | primario | los rangos de Rob se solapan | delta indistinguible de la variacion entre seeds |
| `SIN REFERENCIA` | primario | no hay filas previas del caso en el CSV | no hay con que comparar el delta; solo aplican flags |
| `SOBREAJUSTE` | flag | gap val-test (Opt - Rob) > 3 pts | sube en val, no generaliza a test |
| `TECHO` | flag | baseline >= 85 Y (Opt - Base) <= 0.5 | baseline saturado y la optimizacion no mueve la aguja |
| `ESTABILIZA` | flag | rango de Rob del nuevo < rango de la referencia | la intervencion estabilizo la seleccion del prompt |

Umbrales (constantes nombradas en `seed_protocol.py`): `GAP_OVERFIT_PTS=3.0`,
`CEILING_BASELINE_PTS=85.0`, `NOISE_EPS_PTS=0.5`. El `TECHO` exige baseline alto
**y** delta plano de forma conjunta: un baseline de 86 con una mejora real de
+5 pp NO se marca como techo. El veredicto es una ayuda; el numero y su contexto
siguen mandando.

Por caso:

- Triage: reportar macro-F1 (no accuracy global, dominada por la clase
  mayoritaria) y verificar que baje el rango entre seeds.
- Profile: cerrar el gap val-test y que no haya corridas con Opt < Baseline.
- Extraction: que el rango del test se colapse (medicion fiable).

## Triaje de casos: que vale la pena re-correr

Antes de gastar tokens, el triaje (`shared.utils.seed_triage`, wrapper
`shared/utils/run_nseeds_triage.sh`) mira los resultados previos y los
prerequisitos de TODOS los casos (ambos engines) y propone solo los que conviene
re-correr. No gasta API: solo lee el CSV (capacidad `SPEC-101-triaje-casos-nseeds`).

```bash
./shared/utils/run_nseeds_triage.sh            # tablero + seleccion + corrida
./shared/utils/run_nseeds_triage.sh --list      # solo tablero
python -m shared.utils.seed_triage --list        # equivalente sin wrapper
```

Clasifica cada caso usando solo la referencia COMPARABLE (mismo modelo que usaria
una corrida nueva; el modelo objetivo sale del `.env`, y una env var lo fuerza).
En los roles `anthropic/` y `gemini/`, el objetivo incluye ademas effort y thinking
(`LLM_EFFORT_<ROL>`, `LLM_THINKING_<ROL>`, con la misma precedencia: entorno
sobre `.env`), resueltos con la matriz de `effective_reasoning`; en RAG, un juez
sin `LLM_MODEL_JUDGE` hereda los del profesor. El tablero imprime una linea de
objetivo por cada valor distinto de cada engine, con ` | <rol>: effort=<e>
thinking=<t>` o `(desconocido)` si el valor del `.env` es invalido (el triaje
advierte la variable y no filtra ese rol). Una fila con la misma terna y otro par
cuenta aparte ("otro effort/thinking") de las de otro modelo, y las filas Claude
sin par verificable se cuentan como comparables con una advertencia (`!`):

| Estado | Cuando | Accion |
|---|---|---|
| `DUDOSO` | mejora sin confirmar (Rob < techo y Opt-Base > 0.5), alta varianza (rango Rob > 5), poca evidencia (n < 3) o sin referencia comparable | candidato a re-correr |
| `RESUELTO` | en techo (Rob >= 85) y estable | no re-correr |
| `SIN DATOS` | nunca corrido | curar/decidir antes |

Prerequisitos por caso: dataset ausente BLOQUEA la seleccion; `gold_verificado=no`
ADVIERTE (D-001) y exige confirmacion antes de lanzar. La seleccion ofrece solo
los `DUDOSO` seleccionables y delega la corrida en `seed_protocol` (que aplica el
veredicto de `SPEC-100`). Umbrales: `TRIAGE_VARIANCE_RANGE_PTS=5`,
`TRIAGE_MIN_REFERENCE_ROWS=3` (constantes en `seed_triage.py`).

`seed_triage.py` y `run_nseeds_triage.sh` propagan el codigo 75 de `seed_protocol`
sin cambio de codigo: el triaje tambien termina con 75 ante el limite del
proveedor.

## Limitaciones conocidas

- El triaje (`seed_triage`, SPEC-101) filtra por modelos y por effort/thinking,
  no por versiones de librerias: tras un upgrade puede dar por `RESUELTO` un caso medido con las
  versiones anteriores.
- El seed es trazable pero no reproducible (ver arriba).
- El val sigue chico (triage 12, extraction 10): la senal de optimizacion de
  GEPA es coarse aunque el test ya sea fiable. `eval_repeats: 3` lo mitiga
  parcialmente.
- macro-F1 requiere predicciones por ejemplo, que el CSV no guarda; el protocolo
  solo agrega los scores agregados existentes.

## Referencias

- `docs/analisis/METADATA_REPRODUCIBILIDAD.md`: metadata de 3 niveles (seed, modelos, hash).
- `docs/analisis/ANALISIS_UTILIDADES.md`: leaderboard, ROI y estadisticas complementarias.
- `docs/LECCIONES_APRENDIDAS.md`: efecto techo, metrica exacta, hallazgos previos.
- `docs/frameworks/GEPA_MANEJO_ERRORES.md`: descarte vs score 0 en GEPA.
