# 00-INDEX — Navegacion del proyecto

Reflexio Dicta: laboratorio de experimentacion para optimizar sistemas que usan
LLM mediante DSPy y GEPA.

## Ruta recomendada

Orden de lectura para ponerse al dia. Empieza por el entry file del agente, no
por el README (que es la puerta para humanos).

1. [AGENTS.md](AGENTS.md) — PUNTO DE PARTIDA del agente: entry file central y unico con reglas-gatillo y protocolo de navegacion hacia los SSOTs (`CLAUDE.md` lo referencia via `@AGENTS.md`)
2. [docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md](docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md) — arquitectura de integracion y metodologia de 3 conjuntos
3. [docs/configuracion/LLM_CONFIG.md](docs/configuracion/LLM_CONFIG.md) — configuracion LLM unificada antes de correr nada
4. [docs/configuracion/YAML_CONFIG_REFERENCE.md](docs/configuracion/YAML_CONFIG_REFERENCE.md) — campos de configuracion YAML de ambos proyectos
5. [docs/LECCIONES_APRENDIDAS.md](docs/LECCIONES_APRENDIDAS.md) — hallazgos criticos y errores comunes
6. [docs/PROTOCOLO_N_SEEDS.md](docs/PROTOCOLO_N_SEEDS.md) — como medir senal vs ruido al evaluar cambios
7. [README.md](README.md) — orientado a humanos: overview y setup (referencia secundaria)

## Estructura del proyecto

| Directorio / archivo | Contenido |
|---|---|
| `analyze` | CLI unificado para analisis (leaderboard, ROI, estadisticas) |
| `shared/llm/` | Configuracion LLM unificada (LiteLLM) |
| `shared/paths/` | Gestion centralizada de rutas (BasePaths, GEPAPaths, DSPyPaths) |
| `shared/display/` | Formateo consistente para terminal |
| `shared/logging/` | Logger CSV compartido (BaseCSVLogger) y MetadataManager |
| `shared/validation/` | Validacion de configuracion y datasets |
| `shared/analysis/` | Utilidades de analisis compartidas |
| `shared/utils/` | Utilidades operativas: `ci_local.sh` (replica local del CI: lint, security, tests), `check_deployments.py`, `seed_protocol.py`, `analyze_helium_campaign.py` (analisis reproducible de la campana `gemini-helium`), `build_cv_v2_datasets.py` (generador de datasets), `keep_awake.sh`/`keep_awake.ps1` (anti-suspension), `python_env.sh` (python del `.venv` + chequeo de entorno para los runners), `batch_control.sh` (codigo 75 y pausa `BATCH_COOLDOWN` de los runners) |
| `shared/cv_synth/` | Generador modular y reproducible de CVs sinteticos extensos. `reference_modelos_cv.txt` es el corpus de referencia estilistico |
| `dspy_gepa_poc/` | Integracion DSPy + GEPA (configs, datasets, entry points) |
| `gepa_standalone/` | GEPA puro sin DSPy (configs, datasets, prompts) |
| `docs/` | Documentacion detallada (un archivo = un SSOT). En la raiz, los documentos basicos; el resto, por funcion: `configuracion/`, `analisis/`, `frameworks/`, `guias/`, `experiments/` |
| `specs/` | Specs de capacidad (`SPEC-NNN-*.md`), su registro central (`SPECS_REGISTRY.md`) y sus planes de implementacion (`plans/`) |
| `historial/` | Deuda abierta y log en curso (`sdd.md`), deuda cerrada (`deuda_resuelta.md`) y log cerrado por mes (`archivo/`) |
| `tests/` | Suite de tests (pytest) |
| `**/results/` | Salidas de ejecuciones — gitignored, regenerables |

Cada subproyecto (`dspy_gepa_poc/`, `gepa_standalone/`) tiene su propio `.env`.

## Mapa de SSOTs

Cada archivo de `docs/` y sus subcarpetas actua como SSOT (single source of truth) para su dominio.

### Basicos (`docs/`)

| Tema | SSOT |
|---|---|
| Setup, comandos, pipeline local, invocacion de entry points | `docs/DEVELOPMENT.md` |
| Patrones de arquitectura (Factory, Adapter, BasePaths...), agnosticismo de framework (DSPy/GEPA) e invariantes | `docs/ARCHITECTURE.md` |
| Convenciones de codigo/docs y workflow (incl. resumen SDD) | `docs/CONTRIBUTING.md` |
| Hallazgos criticos y errores comunes (metrica exacta, efecto techo) | `docs/LECCIONES_APRENDIDAS.md` |
| Protocolo de N seeds, configs/datasets `_v2`, `gold_verificado` | `docs/PROTOCOLO_N_SEEDS.md` |
| Protocolo SDD (adopcion por tramos): `[SDD-Check]`, `[NEEDS CLARIFICATION]`, lenguaje normativo | `docs/SDD_PROTOCOLO.md` |
| Ideas sin compromiso y su promocion a spec o experimento | `docs/IDEAS.md` |

### Configuracion (`docs/configuracion/`)

| Tema | SSOT |
|---|---|
| Configuracion LLM unificada (variables, formatos, uso) | `docs/configuracion/LLM_CONFIG.md` |
| Campos de configuracion YAML de ambos proyectos | `docs/configuracion/YAML_CONFIG_REFERENCE.md` |

### Analisis y reproducibilidad (`docs/analisis/`)

| Tema | SSOT |
|---|---|
| Utilidades de analisis (CLI, leaderboard, ROI, estadisticas) | `docs/analisis/ANALISIS_UTILIDADES.md` |
| Metadata de reproducibilidad en 3 niveles (environment, experiment, run) | `docs/analisis/METADATA_REPRODUCIBILIDAD.md` |

### Frameworks DSPy y GEPA (`docs/frameworks/`)

| Tema | SSOT |
|---|---|
| Arquitectura de integracion y metodologia de 3 conjuntos | `docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md` |
| Vision general, arquitectura, conceptos core y flujo | `docs/frameworks/DSPY_DOCUMENTACION.md` |
| Guia de diseno (componentes, patrones, metricas) | `docs/frameworks/DSPY_GUIA_DISENO.md` |
| Artefactos de salida (Prediction, JSON, Pickle, persistencia) | `docs/frameworks/DSPY_ARTEFACTOS_SALIDA.md` |
| Predictores avanzados (CoT, ReAct, BestOfN, Refine) | `docs/frameworks/DSPY_PREDICTORES_AVANZADOS.md` |
| Vision general, algoritmo reflexivo y configuracion | `docs/frameworks/GEPA_DOCUMENTACION.md` |
| Manejo de errores tecnicos (descarte vs score 0) | `docs/frameworks/GEPA_MANEJO_ERRORES.md` |

### Guias y casos de uso (`docs/guias/`)

| Tema | SSOT |
|---|---|
| Segmentacion del intake en `triage_v1` + `fast_gate_v1` | `docs/guias/FAST_GATE_SEGMENTACION.md` |
| Cuando aplicar el enfoque y casos de uso reales (criterio de aplicabilidad) | `docs/guias/CUANDO_APLICAR_Y_CASOS_DE_USO.md` |
| Optimizar prompts con base de conocimiento (archivo de reglas) | `docs/guias/GUIA_CASO_USO_BASE_CONOCIMIENTO.md` |

### Experimentos (`docs/experiments/`)

Cada programa tiene un plan (diseno y `Run IDs`) y un analisis (resultados y decision).

| Tema | SSOT |
|---|---|
| Plan: extraccion de requerimientos desde transcripciones | `docs/experiments/plan_implementacion_toma_requerimientos.md` |
| Plan: experimentos con modelos exclusivos de Anthropic (diseno E1 a E6, trazabilidad `Run IDs`) | `docs/experiments/PLAN_EXPERIMENTOS_ANTHROPIC.md` |
| Analisis: resultados consolidados y matriz de decision Anthropic (`E1` a `E6.1`, opt vs prod) | `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md` |
| Plan: experimentos con modelos Gemini (`gemini/`, diseno G1 a G6 + G3d, gates y trazabilidad `Run IDs`) | `docs/experiments/PLAN_EXPERIMENTOS_GEMINI.md` |
| Analisis: resultados consolidados y matriz de decision Gemini (`G1` a `G6` + `G3d`, tri-proveedor opt vs prod) | `docs/experiments/ANALISIS_EXPERIMENTOS_GEMINI.md` |
| Plan: experimentos de profesores de gama alta sobre estudiantes simples multi-marca en Fast Gate (`rule_v1`, `F0`..`F3`, trazabilidad `Run IDs`) | `docs/experiments/PLAN_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md` |
| Analisis: resultados consolidados y matriz de decision de profesores gama alta en Fast Gate (`F0`..`F3`, `budget=90` vs `180`) | `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_PROFESORES.md` |
| Plan: experimentos de profesores Gemini 4 (`4-neon`, `4-carbon`) en Triage de Factibilidad y RAG (`A0..A1`, `B0..B1`, trazabilidad `Run IDs` y cierre `45/45`) | `docs/experiments/PLAN_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md` |
| Analisis: resultados consolidados y matriz de decision de profesores Gemini 4 en Triage de Factibilidad y RAG (`A0..A1`, `B0..B1`) | `docs/experiments/ANALISIS_EXPERIMENTOS_RAG_TRIAGE_PROFESORES.md` |
| Plan: experimentos Flujo de Intents 100% Gemini (`3.8-flash` y Gen 4 `4-hydrogen`/`4-neon`/`4-carbon`, Fase 1 + Fase 2 + Fase 3 cerradas, `32` corridas + auditoria + ablacion YAML) | `docs/experiments/PLAN_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` |
| Analisis: blueprint 100% Gemini de las 4 etapas de `flujo_intents` (sin Anthropic, config `rule_zs_predict_v1`, estabilidad `N=3` y matriz de decision) | `docs/experiments/ANALISIS_EXPERIMENTOS_FLUJO_INTENTS_GEMINI_ONLY.md` |
| Plan y analisis: `claude-fable-5-2` como profesor (`P1`..`P3`) y como modelo unico en `flujo_intents` (`S0`..`S3`) | `docs/experiments/EXPERIMENTOS_FABLE.md` |
| Plan y analisis: campana RAG `v2`..`v5_rag` tras el fix `D-045` (sets ciegos `blind_v1`/`blind_v2`, diagnostico causal de pasos, 5 profesores en `v4`, plazos y `rag.json` en `v5`) | `docs/experiments/EXPERIMENTOS_RAG_V2_V5.md` |
| Plan: caracterizacion de `gemini-helium` como `TASK` (`baseline_only`, `low`/`high`) y profesor (`H1`..`H6` + control simultaneo de tokens vs `4-hydrogen`, cerrado `$11.31 USD`) | `docs/experiments/PLAN_EXPERIMENTOS_HELIUM.md` |
| Analisis: resultados descriptivos, desglose pensamiento/latencia (`FR-020`), control simultaneo vs `4-hydrogen` y recomendaciones de `gemini-helium` | `docs/experiments/ANALISIS_EXPERIMENTOS_HELIUM.md` |

### Specs e historial

| Tema | SSOT |
|---|---|
| Specs de capacidad (estado de cada capacidad, formato hibrido) | `specs/SPECS_REGISTRY.md` |
| Planes de implementacion de specs | `specs/plans/`, enlazados en la columna Plan de `specs/SPECS_REGISTRY.md` |
| Deuda abierta, log en curso y acceso al archivo | `historial/sdd.md` |
