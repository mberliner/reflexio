# Reflexio Dicta - Centro de Experimentacion DSPy + GEPA

Laboratorio de experimentacion para optimizar sistemas que usan LLM mediante
DSPy y GEPA.

> Este archivo es el entry file central y unico del agente (SSOT). `CLAUDE.md`
> apunta aqui mediante `@AGENTS.md`.

## Reglas-gatillo (siempre activas)

- MUST: tras cualquier modificacion de codigo, pasar el pipeline local
  `./shared/utils/ci_local.sh` antes de cerrar (replica el CI: lint + security +
  tests, cobertura 85%). No basta con `pytest`/`ruff check` sueltos.
- MUST: invocar los entry points con `python -m` desde la raiz del repo; nunca el
  script directo (rompe `import shared`).
- MUST NOT usar emoticones en codigo, comentarios ni documentacion.
- MUST: un doc, un proposito (SSOT). No duplicar informacion entre docs; enlazar.
- SDD activo (tramos 0-2): usar lenguaje normativo `MUST`/`SHOULD`/`MAY`, dejar
  `[NEEDS CLARIFICATION: ...]` ante ambiguedad, cerrar entregas no triviales con
  el bloque `[SDD-Check]`, y registrar capacidades nuevas en
  `specs/SPECS_REGISTRY.md`.

## A donde ir a buscar (protocolo de navegacion)

Leer el SSOT correspondiente ANTES de actuar sobre su dominio. No asumir lo que
un SSOT ya define.

| Cuando necesites... | Lee |
|---|---|
| Orientarte: estructura del repo y mapa completo de SSOTs | `00-INDEX.md` |
| Correr el proyecto, comandos, pipeline local, entry points, setup `.venv` | `docs/DEVELOPMENT.md` |
| Patrones de arquitectura (Factory, Adapter, BasePaths, ...), agnosticismo de framework (DSPy/GEPA) e invariantes | `docs/ARCHITECTURE.md` |
| Convenciones de codigo/docs y workflow (incl. protocolo SDD) | `docs/CONTRIBUTING.md` |
| Detalle y plantilla del protocolo SDD, `[SDD-Check]`, deuda arrastrada | `docs/SDD_PROTOCOLO.md` |
| Configuracion LLM unificada (variables, formatos) | `docs/configuracion/LLM_CONFIG.md` |
| Campos de configuracion YAML de ambos subproyectos | `docs/configuracion/YAML_CONFIG_REFERENCE.md` |
| Hallazgos criticos y errores comunes | `docs/LECCIONES_APRENDIDAS.md` |
| Medir senal vs ruido al evaluar cambios (N seeds) | `docs/PROTOCOLO_N_SEEDS.md` |
| Estado de cada capacidad / specs vigentes y sus planes | `specs/SPECS_REGISTRY.md` |
| Deuda abierta y entregas en curso | `historial/sdd.md` |
| Antecedentes ya cerrados (`D-NNN`, entradas viejas) | `grep -rn` en `historial/`; SHOULD NOT leer `historial/archivo/` completo |
| Ideas sin compromiso; donde anotar una nueva | `docs/IDEAS.md` |

El mapa completo de SSOTs por dominio (DSPy, GEPA, analisis, metadata, etc.) esta
en `00-INDEX.md`. El `README.md` es la puerta para humanos (referencia secundaria).
