# Metadata de Reproducibilidad

## Proposito

Sistema de metadata incremental en 3 niveles para rastrear:
- Versiones de frameworks (global)
- Datasets y configuraciones base (por experimento)
- Seeds, modelos y overrides (por run individual)

Permite comparar runs, detectar cambios de dataset, y documentar condiciones de ejecucion sin duplicar info en cada run.

## Arquitectura de 3 Niveles

```
results/
├── .metadata/
│   └── environment.json              # Nivel 1: Versiones de frameworks
├── experiments/
│   ├── email_urgency.meta.json       # Nivel 2: Hash dataset, contador runs
│   └── metricas_optimizacion.csv     # (CSV master, no metadata)
└── runs/
    └── email_urgency_20260208_143022/
        ├── run.json                  # Nivel 3: Seed, modelos, timestamp
        ├── config_snapshot.yaml      # (Snapshot YAML completo)
        └── optimized_program.json    # (Artefactos de salida)
```

### Nivel 1: Environment (Global)

**Ubicacion:** `results/.metadata/environment.json`

**Frecuencia:** Se actualiza solo cuando cambian versiones de frameworks.

**Contenido:**
```json
{
  "frameworks": {
    "dspy": "2.5.3",
    "litellm": "1.52.15",
    "gepa": "0.1.0"
  },
  "updated_at": "2026-02-08T14:30:22"
}
```

**Comportamiento idempotente:** Si las versiones actuales coinciden con el archivo existente, no se reescribe.

### Nivel 2: Experiment (Por Caso de Uso)

**Ubicacion:** `results/experiments/<experiment_name>.meta.json`

**Frecuencia:** Se actualiza en cada run del experimento.

**Contenido:**
```json
{
  "experiment_name": "email_urgency",
  "dataset_hash": "a3f9b2c1d4e5f6...",
  "dataset_path": "/path/to/email_urgency.csv",
  "base_config": {
    "module_type": "dynamic",
    "optimization": {
      "max_metric_calls": 50,
      "predictor_type": "cot"
    }
  },
  "total_runs": 12,
  "created_at": "2026-02-01T10:00:00",
  "last_run_at": "2026-02-08T14:30:22",
  "dataset_hash_changed": true,
  "previous_dataset_hash": "b4e8c7a2f1..."
}
```

**Deteccion de cambios:** Si el SHA-256 del dataset CSV cambia entre runs, se marca `dataset_hash_changed: true` y se guarda el hash anterior. En cada corrida tambien se refresca `dataset_path` (preservando `created_at` y `total_runs`) para evitar rutas obsoletas al correr en otra maquina.

### Nivel 3: Run (Individual)

**Ubicacion:** `results/runs/<run_dir>/run.json`

**Frecuencia:** Se crea una vez por run.

**Contenido:**
```json
{
  "experiment_name": "email_urgency",
  "seed": 1844674407,
  "models": {
    "task": {
      "model": "anthropic/claude-sonnet-5-5",
      "temperature": null,
      "temperature_requested": 0.0,
      "temperature_omitted": true,
      "effort": "medium",
      "thinking": "adaptive",
      "thinking_param": null,
      "max_tokens": 16000,
      "max_tokens_requested": 1000
    },
    "reflection": { "...": "mismas claves que task" },
    "judge": { "...": "solo en RAG; mismas claves" }
  },
  "frameworks": {"dspy": "3.2.1", "gepa": "0.0.27", "litellm": "1.108.5", "openai": "3.57.0"},
  "created_at": "2026-02-01T10:00:00",
  "last_run_at": "2026-02-08T14:30:22",
  "dataset_hash_changed": true,
  "previous_dataset_hash": "b4e8c7a2f1..."
}
```

**Deteccion de cambios:** Si el SHA-256 del dataset CSV cambia entre runs, se marca `dataset_hash_changed: true` y se guarda el hash anterior.

### Nivel 3: Run (Individual)

**Ubicacion:** `results/runs/<run_dir>/run.json`

**Frecuencia:** Se crea una vez por run.

**Contenido:**
```json
{
  "experiment_name": "email_urgency",
  "seed": 1844674407,
  "models": {
    "task": {
      "model": "azure/gpt-4o",
      "temperature": 0.0,
      "max_tokens": 1000
    },
    "reflection": {
      "model": "azure/gpt-4o-mini",
      "temperature": 0.7,
      "max_tokens": 2000
    }
  },
  "created_at": "2026-02-08T14:30:22"
}
```

**Parametros efectivos (SPEC-103 FR-012):** cada rol de `models` guarda lo que
realmente se envia, tomado de las configs usadas en la corrida (no recreadas al
guardar). Antes eran solo `model`, `temperature` y `max_tokens`.

| Clave | Significado |
|-------|-------------|
| `temperature` | Valor enviado; `null` si se omite |
| `temperature_requested` / `temperature_omitted` | Valor de config y si la familia no la acepta |
| `effort` | Anthropic: `output_config.effort` enviado; Gemini: el effort traducido a `thinkingConfig`; `null` si no se envia |
| `thinking` | `adaptive`, `always`, `off` o `null` (no se sabe; Gemini fuera de las reglas de SPEC-125) |
| `thinking_param` | Dict `thinking` (Anthropic) o `thinkingConfig` (Gemini) enviado, o `null` |
| `max_tokens` / `max_tokens_requested` | Valor final (tras el minimo de 16000) y el pedido |
| `provider` | Proveedor del rol (`azure`, `openai`, `anthropic`, `gemini`; SPEC-106 FR-006) |
| `endpoint_host` | Host del endpoint efectivo (nunca la credencial ni el `api_base` completo); `null` si no se conoce |

`provider` y `endpoint_host` permiten verificar que endpoint uso cada rol cuando
los roles son de proveedores distintos (`docs/configuracion/LLM_CONFIG.md`). El arranque imprime
la misma terna por rol (rol, proveedor, modelo, host). `run.json` anteriores no
las tienen.

**Consumidores de `run.json` (SPEC-111).** La lectura es comun, en
`shared/logging/metadata.py`: `resolve_run_dir(results_dir, run_dir_value)` arma
la ruta desde la columna `Run Directory` (None si esta vacia o es `N/A`) y
`load_run_json(run_dir)` devuelve el dict o None si falta, esta corrupto o no es
un objeto. Ninguno lanza por un archivo ausente. La usan:

- `shared/utils/migrate_metrics_csv.py`: completa columnas del CSV.
- `shared/utils/seed_protocol.py` y `shared/utils/seed_triage.py`: leen effort y
  thinking por rol `anthropic/` o `gemini/` para la comparabilidad (`docs/PROTOCOLO_N_SEEDS.md`).
  Una clave ausente es "desconocida", no `null`.
- `dspy_gepa_poc/run_inference.py`, `scripts/per_field_accuracy.py` y
  `scripts/diagnose_fast_gate_rule.py` (con `--run-dir`): comparan la
  configuracion vigente con `models.task` mediante `compare_role_params`
  (`docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md`, seccion 8). En `run.json`
  anteriores a SPEC-103, `temperature` y `max_tokens` son los valores pedidos y
  se comparan contra los pedidos vigentes.

**Uso por bucket (SPEC-106 FR-004):** `usage` separa `task`, `reflection` y
`judge`. El juez (solo RAG) tiene su propio bucket y se tarifa con el modelo del
juez; la columna `Tokens Reflection` del CSV sigue mostrando reflexion + juez.
Los casos sin juez no registran rol `judge` en `models`. La columna `Modelo Juez`
del CSV maestro guarda el modelo efectivo del juez en RAG y queda vacia en el
resto; forma parte de la clave de comparabilidad (`docs/PROTOCOLO_N_SEEDS.md`).

`judge` aparece solo con el adapter RAG. Los adapters que fijan su propio
`max_tokens` reportan el valor efectivo de sus llamadas. `run.json` de corridas
anteriores conserva el formato de 3 claves. `metricas_optimizacion.csv` no cambia.

**Telemetria aditiva por llamada (SPEC-125 FR-020):** `run.json` (y los JSON de
`baseline_only.py` en ambos subproyectos) incluyen la clave aditiva `telemetry`
por rol (`task`, `reflection`, `judge`) sin alterar `usage` ni `cost_usd`:
`calls`, `reasoning_tokens` (de `completion_tokens_details.reasoning_tokens` si
el proveedor/LiteLLM lo expone), `reasoning_zero_calls` (llamadas con `0` o
`null`), `retries` (reintentos separados de la latencia), `latencies_s`
(duracion de cada intento HTTP exitoso, excluyendo `BATCH_COOLDOWN` y backoffs),
`latency_mean_s`, `latency_p50_s` y `latency_p95_s`. Desde el 2026-12-24 suma
`reasoning_tokens_per_call` (`null` si no se informo) y
`completion_tokens_per_call`, una entrada por llamada en el orden en que
terminaron, el mismo de `latencies_s`. Ese orden solo coincide con el de los
casos en evaluaciones de un hilo y una llamada por caso. `run.json` anteriores
no la tienen.

**Costos medidos (SPEC-120 FR-006):** la clave `costs` guarda los costos de la
corrida y los datos para recalcularlos. Formulas y columnas del CSV:
[ANALISIS_UTILIDADES.md](ANALISIS_UTILIDADES.md), "Costos medidos". `usage` no cambia.
`run.json` anteriores no la tienen y no se pueden recalcular, porque no separan fases.

| Clave de `costs` | Significado |
|-------|-------------|
| `costo_optimizacion`, `costo_por_caso_test`, `costo_por_resolucion` | USD sin redondear; `null` si no es calculable |
| `medicion` | Costos ajenos a produccion, en USD: `juez_test`, `atribucion` (probes de SPEC-104) y `referencia` (baseline sobre test; hoy ninguna corrida lo evalua) |
| `motivos` | `{costo: motivo}` de cada `null` (p. ej. `ningun caso resuelto`, `modelo sin precio: ...`) |
| `test` | Datos de la formula: `costo_tarea`, `suma_scores`, `casos`, `repeticiones`, `respuestas` |
| `llamadas_sin_tokens` | Llamadas cuyo uso no informo el proveedor; si es mayor que 0, los costos estan subestimados |
| `precios` | Precio aplicado por rol (`modelo`, `input_usd_1m`, `output_usd_1m`), o `null` si el rol no se usa o no tiene precio |
| `uso_por_fase` | Llamadas y tokens por fase (`optimizacion`, `test`, `atribucion`, `referencia`) y rol |

La suma de los costos por fase coincide con `usage.cost_usd`, salvo que un modelo no
tenga precio: ahi `cost_usd` usa un precio sustituto y `costs` informa `null`. Una
corrida abortada guarda los costos de las fases que completo.

**Versiones de librerias (SPEC-100 FR-009):** `run.json` guarda en `frameworks`
las versiones de `dspy`, `gepa`, `litellm` y `openai` de esa corrida (Nivel 1 solo
guarda las actuales y se sobrescribe). La misma informacion va a la columna
`Versiones Librerias` del CSV, que usa el protocolo de N seeds para la
comparabilidad (`docs/PROTOCOLO_N_SEEDS.md`). `run.json` anteriores no la tienen.

**Estado y fallas (SPEC-104 FR-008):** `run.json` agrega las claves siguientes.
Una corrida abortada escribe `run.json` y NO escribe fila en
`metricas_optimizacion.csv`. Las corridas anteriores no las tienen. Significado
de las clases y roles: `docs/frameworks/GEPA_MANEJO_ERRORES.md`.

```json
{
  "status": "completed",
  "abort": null,
  "failures": {
    "counts": {"infraestructura": {"task": 2}, "formato": {"task": 1}},
    "attempts": {"task": 60, "judge": 0, "reflection": 8},
    "unique_cases": {"task": 20, "judge": 0, "reflection": 8},
    "entrada_dato": ["val:3"],
    "aborted": false,
    "abort": null,
    "retry_budget": {"infra_retries": 3, "rate_limit_retries": 6, "rate_limit_max_wait": 120.0}
  },
  "metrics": {
    "baseline": {"n_evaluados": 18, "n_total": 20},
    "optimized": {"n_evaluados": 19, "n_total": 20},
    "test": {"n_evaluados": 20, "n_total": 20}
  },
  "paired_delta": {
    "delta": 0.1111,
    "baseline_score": 0.7222,
    "optimized_score": 0.8333,
    "n_pareados": 18,
    "sin_casos_evaluados": false
  }
}
```

| Clave | Significado |
|-------|-------------|
| `status` | `completed` o `aborted` |
| `abort` | `null` si completada; si abortada, `{clase, rol, conteo, causa}` |
| `failures.counts` | `{clave: {rol: n}}`; claves: `configuracion`, `entrada_candidato`, `entrada_dato`, `entrada` (juez), `presupuesto_candidato`, `presupuesto`, `filtro_salida`, `sin_texto`, `infraestructura`, `formato`. Roles: `task`, `judge`, `reflection` |
| `failures.attempts` | Casos intentados por rol (una vez por caso y candidato, no por llamada HTTP) |
| `failures.unique_cases` | `case_id` unicos intentados por rol (denominador de `entrada_dato`) |
| `failures.entrada_dato` | Lista ordenada de `case_id` con entrada rechazada por causa externa |
| `failures.rate_limit_waits` | Esperas por limite de tasa del proveedor (SPEC-115), por rol: `{"waits": int, "seconds": float, "cortes": int}`. `waits` cuenta las esperas iniciadas (una por linea `INFO` de espera, incluidas cooldown y sonda), `seconds` los segundos efectivamente dormidos (tramos parciales incluidos; acumulado por hilo con `num_threads > 1`) y `cortes` las activaciones del corte por limite persistente. No toca `failures.counts` ni `usage` |
| `failures.retry_budget` | Presupuesto de reintentos vigente en la corrida: `infra_retries`, `rate_limit_retries` y `rate_limit_max_wait` (segundos). Corridas anteriores al 2026-12-24 no lo tienen; hoy no entra en la clave de comparabilidad (D-036) |
| `failures.abort` | Detalle completo del aborto: `clase`, `rol`, `conteo`, `intentos`, `causa`, `motivo` |
| `metrics` | `n_evaluados / n_total` por metrica reportada (los nombres dependen del subproyecto) |
| `paired_delta` | Delta pareado optimizado - baseline sobre la interseccion de casos evaluados en val (`delta`, `baseline_score`, `optimized_score`, `n_pareados`, `sin_casos_evaluados`); omitido en corridas abortadas |

`abort.conteo` es el conteo del momento del corte: en DSPy, tras un aborto por
umbral, `failures.counts` final puede superarlo (falla del caso en curso). El
conteo de las lineas WARNING del log por (clave, rol) coincide con
`failures.counts`. `baseline_only.py` no escribe `run.json`.

**Nota sobre seed:** El seed se registra para documentacion, pero **no se aplica** al LLM ni a GEPA internamente. La reproducibilidad depende de caches del LLM y condiciones de API.

## Uso de MetadataManager

### API Publica

```python
from shared.logging import MetadataManager, collect_model_info, generate_seed
from shared.paths import get_dspy_paths

# Inicializar
mgr = MetadataManager(get_dspy_paths().results)

# Generar seed (solo para registro)
seed = generate_seed()

# Nivel 1: Environment
mgr.ensure_environment()

# Nivel 2: Experiment
mgr.ensure_experiment(
    experiment_name="email_urgency",
    dataset_path=Path("datasets/email_urgency.csv"),
    base_config={"module_type": "dynamic", "optimization": {...}},
)

# Nivel 3: Run
mgr.create_run(
    run_dir=Path("results/runs/email_urgency_20260208_143022"),
    experiment_name="email_urgency",
    seed=seed,
    models=collect_model_info(task_config, reflection_config),
)
```

### Integracion Automatica

Los entry points principales (`reflexio_declarativa.py`, `universal_optimizer.py`) llaman automaticamente a `MetadataManager` en `save_results()`.

**No es necesario** llamar manualmente a menos que crees un nuevo entry point.

## Funciones Helper

### `generate_seed()`

```python
def generate_seed() -> int:
    """Genera un entero aleatorio para rastreo (no se aplica al LLM)."""
```

Rango: `0` a `2^31 - 1` (int32 maximo).

### `collect_model_info(task_config, reflection_config)`

```python
def collect_model_info(
    task_config, reflection_config, judge_config=None, task_max_tokens=None, judge_max_tokens=None
) -> dict:
    """Guarda effective_params() de cada LLMConfig (SPEC-103 FR-012)."""
```

Retorna dict con la clave `"task"` y, si se pasa su config, `"reflection"` y `"judge"`; cada una con las claves de `LLMConfig.effective_params()` (tabla de arriba).

## Relacion con Otros Artefactos

| Artefacto | Tipo | Proposito |
|-----------|------|-----------|
| `environment.json` | Metadata L1 | Versiones de frameworks |
| `<exp>.meta.json` | Metadata L2 | Hash dataset, contador |
| `run.json` | Metadata L3 | Seed, modelos, timestamp |
| `config_snapshot.yaml` | Config completo | YAML usado en el run |
| `metricas_optimizacion.csv` | Resultados | Scores, budget, modelo |
| `optimized_program.json` | Modelo DSPy | Prompt optimizado |

**Complementarios:** `run.json` **no reemplaza** `config_snapshot.yaml`. El YAML tiene configuracion completa, `run.json` tiene solo metadata de reproducibilidad.

## Limitaciones

1. **Seed no se aplica:** Solo se registra. LLMs pueden dar respuestas diferentes en runs consecutivos con mismo seed debido a caches, load balancing, y no-determinismo del servidor.

2. **Hash de dataset:** Detecta cambios binarios, no cambios semanticos (ej: reordenar filas da hash diferente aunque contenido sea equivalente).

3. **Versiones de frameworks:** Se lee via `importlib.metadata`. Si un framework no esta instalado, se marca `null`.

## Conciliacion historica (artefactos previos a la persistencia de run dirs)

Al conciliar `metricas_optimizacion.csv` contra los run dirs en disco
(2026-05-30) se detectaron filas cuyo `Run Directory` no existe. No es perdida
de datos: corresponden a corridas **anteriores a que existiera la persistencia
de artefactos por-run**. En esa etapa el sistema solo escribia la fila de scores
en el CSV; aun no se creaba el directorio de run con `results.json`/`run.json`.

**Corte temporal:**

- **GEPA:** 234 filas sin run dir, todas en el rango **2025-12-22 a 2026-01-12**
  (fase prototipo, anterior al primer commit del repo del 2026-02-07). Casos
  afectados: CV Extraction, Email Urgency, Text-to-SQL, RAG Optimization. Los
  scores sobreviven en el CSV; no hay prompts ni `results.json` por-run.
- **A partir de febrero 2026** (cuando ya existia git y, desde el `2026-05-17`
  con `save_run_artifacts`, la persistencia consolidada) **no falta ningun
  artefacto**: 100% de las filas tienen su run dir.
- **DSPy:** sin filas faltantes (rango 2026-02-06 en adelante).

**Implicancia:** las filas previas a ~2026-01-12 son legitimamente
**archivables** (conciliacion de scores: OK; auditoria de prompts: no disponible),
no candidatas a re-correr.

**Nota de portabilidad:** parte del CSV restaurado desde otra maquina guarda
`Run Directory` con separador Windows (`\`). Cualquier tooling que resuelva la
ruta de forma literal en Linux debe normalizar `\`->`/` o matchear por basename.
Usar `resolve_run_dir` de `shared/logging/metadata.py`, que ya lo hace.

## Casos de Uso

### Comparar dos runs del mismo experimento

```bash
# Ver metadata de run antiguo
cat results/runs/email_urgency_20260201_100000/run.json

# Ver metadata de run nuevo
cat results/runs/email_urgency_20260208_143022/run.json

# Comparar seeds, modelos, temperaturas
```

### Detectar si el dataset cambio

```bash
cat results/experiments/email_urgency.meta.json | jq '.dataset_hash_changed'
# true = dataset fue modificado entre runs
```

### Verificar versiones de frameworks

```bash
cat results/.metadata/environment.json
```

## Ver Tambien

- `docs/frameworks/DSPY_ARTEFACTOS_SALIDA.md` - Persistencia de modulos DSPy (Prediction, JSON, Pickle)
- `docs/configuracion/LLM_CONFIG.md` - Configuracion de modelos task/reflection
- `shared/logging/metadata.py` - Implementacion completa de `MetadataManager`
