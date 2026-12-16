# Plan de implementacion — SPEC-111 parametros efectivos registrados

Fuente del plan de ejecucion de [[SPEC-111-parametros-efectivos-registrados]].
La spec define que debe cumplirse (FR/SC); este documento define en que orden se
implementa, con que modelo de agente, que decisiones de diseno ya estan tomadas
y en que estado esta cada subfase. Si cambia un requisito, se edita la spec y
aca solo se ajusta la referencia.

Creado: 2026-11-29. Base: `3c55a86`. Dependencias cumplidas: SPEC-103 y
SPEC-106 `active`. Cierra D-028, D-029 y D-030.

## Criterio de modelo

"Modelo" es el modelo del agente de codigo que ejecuta cada subfase.

- Opus 5.5 (`claude`, interactiva): spec, plan, enmiendas normativas a specs
  `active`, revision integral y cierre.
- Sonnet 5.5 (`claude-e -p`): implementacion guiada por la spec y por las
  decisiones D1 a D10 de este plan. Ninguna subfase toca el punto de llamada
  (`shared/llm/call.py`) ni la clasificacion de fallas: no hace falta Opus para
  implementar.

Las decisiones se fijaron al escribir el plan, leyendo el codigo al `3c55a86`.
Si una choca con el codigo, la sesion lo anota como bloqueo y no improvisa.

## Reglas de ejecucion

- La spec queda en `draft` hasta el Cierre. Ninguna subfase la pasa a `active`
  ni toca su fila en `specs/SPECS_REGISTRY.md`.
- TDD en la misma sesion: primero los tests, verificar que fallan por la razon
  correcta (no por import roto), despues implementar. Sin `xfail`.
- Los tests verifican la spec, no el codigo actual. Sin red: ningun test llama a
  una API. `run.json` y CSV sinteticos en `tmp_path`.
- Excepcion (decision del usuario, 2026-11-27, heredada de SPEC-106): un test
  existente cuya asercion fija una conducta que la spec cambia MAY ajustarse,
  listandolo en el resumen y en la nota de la subfase con el FR que lo motiva.
- Cada subfase cierra con `./shared/utils/ci_local.sh` verde y un commit
  `feat(spec-111): <subfase> <resumen>`. Commits sin trailer `Co-Authored-By`.
  No mezclar `-n`/`-q` con `git commit` en el mismo comando.
- Al cerrar: marcar la subfase `hecho (<hash>)` en la tabla y llenar las filas
  del Coverage mapping de la spec que correspondan, en un commit aparte
  `docs(spec-111): estado de <subfase>`.
- "Archivos" del Detalle es lista cerrada: el diff MUST NOT tocar otros (este
  plan siempre se puede editar). Si hace falta otro, se anota en "Bloqueos" y no
  se commitea.
- Arquitectura (`docs/ARCHITECTURE.md`): `shared/` no importa `dspy_gepa_poc` ni
  `gepa_standalone`; en `shared/` solo `dspy_lm.py` importa `dspy`. Sin
  emoticones. Un doc, un proposito.

## Consumo de tokens (aplica a toda sesion `-p`)

- Leer solo: la spec, de este plan "Reglas de ejecucion", "Consumo de tokens",
  las decisiones que nombra la fila y el "Detalle" de la subfase. `AGENTS.md`
  ya llega por `CLAUDE.md`. No leer otros planes, ni `historial/sdd.md`.
- Archivos de mas de 300 lineas: ubicar con Grep y leer solo el rango.
- Durante el trabajo, pytest dirigido (`-q -x` sobre los tests de la subfase).
  `ci_local.sh` una vez al final, con `| tail -n 40`; se repite solo si fallo.
- No explorar librerias instaladas: ninguna subfase lo necesita.
- Resumen final: maximo 15 lineas (subfase, commit, tests nuevos, desvios o
  bloqueos). El detalle va al plan.

## Fases

| Fase | Subfase | Requisitos | Decisiones | Modelo | Estado |
|---|---|---|---|---|---|
| 0 Spec y plan (interactiva) | SPEC-111, registro, este plan, indice | todos | todas | Opus 5.5 | hecho (ver `historial/sdd.md` 2026-11-29) |
| 1 Comparabilidad | 1a Helpers de `run.json` en `metadata`, `migrate_metrics_csv` sobre ellos, `effective_reasoning` | FR-001, FR-005 (funcion), SC-003 | D1, D4 | Sonnet 5.5 | hecho (0bfa475) |
| | 1b Clave de parametros, filtro y `[WARN]` en `seed_protocol`; objetivo, `diagnose` y `print_targets` en `seed_triage` | FR-002 a FR-008, SC-001, SC-002 | D2, D3, D5, D6 | Sonnet 5.5 | hecho (7e80f36) |
| 2 Inferencia | 2 `models_overrides`, `compare_role_params`, verificacion y `--strict` en los tres entry points | FR-009 a FR-012, SC-004, SC-005 | D7, D8, D9, D10 | Sonnet 5.5 | hecho (144efd3) |
| 2 (correcciones) | 4-fix-1 Hallazgos R1 a R7 y R9 de la revision tras 2 (codigo y tests) | FR-005, FR-006, FR-010, FR-011, SC-002, SC-003 | D11 | Sonnet 5.5 | hecho (a8ac941) |
| 3 Docs | 3 Docs operativos | FR-013 (docs) | todas | Sonnet 5.5 | hecho (4c7898f) |
| 4 Revision y cierre (interactiva) | Diff `3c55a86..HEAD` contra la spec, enmiendas a SPEC-100/101/103, `[SDD-Check]`, D-028/D-029/D-030 cerradas, spec a `active` | todos, SC-006 | todas | Opus 5.5 | hecho (2026-11-29; ver `historial/sdd.md`) |

## Dependencias

- 1a -> 1b. 1a -> 2 (usa `load_run_json`, `resolve_run_dir` no). 2 no requiere 1b.
- 4-fix-1 requiere 2. 3 requiere 4-fix-1. 4 requiere 3.

Orden lineal: 1a, 1b, 2, 4-fix-1, 3, 4.

## Decisiones de diseno

D1. Helpers de `run.json` (FR-001), en `shared/logging/metadata.py`:

```python
def resolve_run_dir(results_dir: Path, run_dir_value: str | None) -> Path | None: ...
def load_run_json(run_dir: Path | None) -> dict | None: ...
```

Se mueve la logica de `migrate_metrics_csv._run_json` (`migrate_metrics_csv.py:44-56`)
y se parte en dos. `migrate_metrics_csv` reemplaza cada uso de `_run_json(results_dir,
v)` por `load_run_json(resolve_run_dir(results_dir, v))`; su comportamiento no
cambia (los tests de `tests/test_migrate_metrics_csv.py` siguen verdes sin
tocarlos).

D2. Clave de parametros (FR-002), en `shared/utils/seed_protocol.py`:

```python
ParamKey = tuple[
    tuple[str, str | None, str | None], ...
]  # ((rol, effort, thinking), ...) ordenado por rol
ROLE_COLUMNS = (
    ("task", COL_MODELO_TASK),
    ("reflection", COL_MODELO_PROF),
    ("judge", COL_MODELO_JUEZ),
)


def param_key(row: dict[str, str], run_json: dict | None) -> ParamKey | None:
    """Pura. None = desconocida. () = sin roles anthropic/."""
```

- Recorre `ROLE_COLUMNS`; salta columnas vacias y modelos con
  `provider_of(model) != "anthropic"` (modelo de la fila, cadena cruda).
- Para cada rol restante: si `run_json` es None, o `run_json.get("models")` no es
  dict, o falta `models[rol]`, o `"effort" not in d` o `"thinking" not in d`,
  devuelve None. Si no, agrega `(rol, d["effort"], d["thinking"])`.
- Resolvedor con I/O: `make_param_resolver(results_dir: Path) ->
  Callable[[dict[str, str]], ParamKey | None]` que lee `Run Directory`
  (constante nueva `COL_RUN_DIR = "Run Directory"`) con D1 y cachea por valor de
  la columna.

D3. Filtro y reporte en `seed_protocol` (FR-003, FR-004, FR-007):

```python
@dataclass
class ParamFilter:
    rows: list[dict[str, str]]
    excluded: int = 0
    unknown: int = 0


def filter_reference_by_params(before, new_rows, resolver=None) -> ParamFilter: ...
def _describe_key(
    key: ParamKey,
) -> str: ...  # "reflection effort=medium thinking=adaptive"; "" si ()
```

- `resolver=None` -> `ParamFilter(rows=list(before))` (compatibilidad, FR-007).
- Claves conocidas del lote nuevo: `{resolver(r) for r in new_rows} - {None}`.
  Vacio -> no filtra.
- `report(info, before, after, cross_versions=False, resolver=None)`: orden
  modelos -> parametros -> versiones. `main()` pasa
  `make_param_resolver(info.results_dir)`. `ConfigInfo.__init__` agrega
  `self.results_dir = paths.results`. Los dobles `_Info` de
  `tests/test_seed_protocol.py` no necesitan `results_dir`: `report()` no lo lee
  (lo lee `main()`).
- Textos (literales para los tests):
  - exclusion: `[WARN] referencia previa: {n} fila(s) excluidas: misma terna de
    modelos pero otro effort/thinking (lote nuevo: {desc}); no son comparables.`
  - no verificables: `[WARN] referencia previa: {n} fila(s) Claude sin effort/thinking
    verificable (sin run.json o anterior a SPEC-103); se conservan.`
  - sin lote nuevo (FR-004): agrupar `before` por `_models`; si algun grupo tiene
    dos o mas claves conocidas distintas y no vacias: `[WARN] la referencia previa
    mezcla effort/thinking distintos con la misma terna; sin lote nuevo no se
    filtra.` El calculo es una funcion pura `mixed_param_keys(before, resolver) -> bool`.

D4. `effective_reasoning` (FR-005), en `shared/llm/config.py`, junto a
`provider_of`:

```python
def effective_reasoning(model, effort, thinking, role) -> tuple[str | None, str | None]:
    cfg = LLMConfig(
        model=model,
        role=role.lower(),
        effort=(effort or "").strip().lower() or None,
        thinking=(thinking or "").strip().lower() or "default",
    )
    p = cfg.effective_params()
    return p["effort"], p["thinking"]
```

- Misma normalizacion que `from_env` (`config.py:619-620`). `effective_params`
  llama a `apply_constraints` -> `_check_params`, que lanza `LLMConfigError`
  ante valores invalidos: se propaga. No necesita `api_key` ni `api_base`
  (`_effective_host` cae al host por defecto del proveedor).
- Exportarla en `shared/llm/__init__.py` junto a `provider_of` (import y
  `__all__`).
- SC-003: test parametrizado sobre la matriz de `tests/test_anthropic_matrix.py`
  (reusar su lista de modelos si es importable; si no, una lista local con un
  alias y un snapshot por familia), comparando contra
  `LLMConfig(...).effective_params()` construido igual.

D5. Objetivo del triaje (FR-005, FR-006), en `shared/utils/seed_triage.py`:

```python
@dataclass
class ParamTarget:
    key: dict[str, tuple[str | None, str | None] | None]  # rol anthropic -> par; None = desconocido
    warnings: list[str]


def target_params(framework: str, adapter_type: str = "") -> ParamTarget: ...
```

- Extraer de `target_models` un helper `_env_lookup(framework) ->
  Callable[[str], str]` (entorno > `dotenv_values` del subproyecto, `strip()`,
  '' si falta) y usarlo en ambas: `target_models` no cambia de salida.
- Roles: `task` (`LLM_MODEL_TASK`), `reflection` (`LLM_MODEL_REFLECTION`) y, solo
  si `adapter_type == "rag"`, `judge`: con `LLM_MODEL_JUDGE` usa
  `LLM_EFFORT_JUDGE`/`LLM_THINKING_JUDGE`; sin el, modelo y variables del
  profesor (SPEC-106 D13). Solo roles con modelo `anthropic/`.
- `LLMConfigError` -> `key[rol] = None` y warning
  `objetivo {rol}: {mensaje del error}; effort/thinking no se filtra para ese rol`.
- `Diagnosis` gana `target_params: dict = field(default_factory=dict)`.
- `diagnose(..., target_params: ParamTarget | None = None, row_key=None)`:
  `row_key: Callable[[dict], ParamKey | None] | None`. Con cualquiera de los dos
  en None, el comportamiento es el previo (los tests existentes no cambian).
- Coincidencia de una fila con terna comparable: `row_key(row)` None ->
  comparable y cuenta en `n_unknown`. Si no, para cada rol con objetivo no None
  en `target_params.key`, el par de la fila para ese rol MUST ser igual; un rol
  objetivo ausente en la clave de la fila (comodin de modelo) no se exige.
- Conteos: `n_other_model` (terna distinta), `n_other_params` (misma terna,
  otro par). Textos:
  - razon sin referencia: `sin referencia comparable: {a} fila(s) con otro modelo
    y {b} con el mismo modelo pero otro effort/thinking (objetivo ...)`; si
    `b == 0` se conserva el texto vigente.
  - advertencias: `{a} fila(s) previa(s) de otro modelo se ignoran` (vigente) y
    `{b} fila(s) previa(s) con otro effort/thinking se ignoran`;
    `{n_unknown} fila(s) Claude sin effort/thinking verificable se cuentan como
    comparables`.
  - `target_params.warnings` se agregan a `warnings`.
- `collect_diagnoses()` arma `target_params(info.framework, info.adapter_type)`
  y `make_param_resolver(info.results_dir)` (importado de `seed_protocol`).

D6. `print_targets` (FR-008): agrupa por engine los pares distintos
`(target, target_params.key)` en orden de aparicion e imprime una linea por par.
A la linea vigente se le agrega, por rol con objetivo,
` | {rol}: effort={e} thinking={t}` o ` | {rol}: (desconocido)`. Sin roles
`anthropic/` la linea queda igual que hoy.

D7. `models_overrides` (FR-009), en `dspy_gepa_poc/config.py`:

```python
MODEL_OVERRIDE_KEYS = ("temperature", "max_tokens", "cache")


def models_overrides(raw_config: dict) -> dict: ...
```

- Devuelve un dict nuevo con las claves presentes de `raw_config.get("models") or {}`.
- `ReflexioDeclarativa.setup_models` (`reflexio_declarativa.py:209-216`) y
  `diagnose_rule_baseline._run_pilot` (`diagnose_rule_baseline.py:178-184`) la
  usan con `setattr` sobre la config (mismo efecto que hoy). Los entry points
  nuevos la pasan como `LLMConfig.from_env("task", **models_overrides(raw))`
  (`from_env` acepta overrides que no son de conexion).

D8. `compare_role_params` (FR-010), en `shared/logging/metadata.py`:

```python
COMPARED_PARAM_FIELDS = (
    "model",
    "provider",
    "endpoint_host",
    "temperature",
    "effort",
    "thinking",
    "max_tokens",
)


@dataclass(frozen=True)
class ParamDiff:
    missing: bool
    differences: tuple[tuple[str, Any, Any], ...]  # (campo, registrado, vigente)
    unverifiable: tuple[str, ...]

    @property
    def clean(self) -> bool: ...


def compare_role_params(current: dict, recorded: dict | None) -> ParamDiff: ...
def format_param_diff(diff: ParamDiff, role: str = "task") -> list[str]: ...  # lineas [WARN]
```

- `recorded` None o no dict -> `missing=True`, resto vacio.
- `max_tokens` se compara contra `effective_params()` sin argumento: en DSPy
  `collect_model_info` no pasa `task_max_tokens` (`reflexio_declarativa.py:179`
  y `:813`), asi que el registrado es el de config.
- Textos: `[WARN] {role}.{campo}: run={registrado!r} vigente={vigente!r}`;
  `[WARN] {role}: campos no verificables en run.json (anterior a SPEC-103/106): {lista}`;
  `[WARN] {role}: run.json sin models.{role}; configuracion no verificable`.

D9. Verificacion comun de los entry points (FR-011, FR-012), en
`dspy_gepa_poc/config.py`:

```python
def verify_task_config(task_config, run_dir: Path, strict: bool) -> bool:
    """validate(), connection_summary(), comparacion y [WARN]. False = abortar."""
```

- Orden: `task_config.validate()` (deja propagar `LLMConfigError`; el entry
  point la imprime y sale con 1), imprime `Conexion: {connection_summary()}`,
  `load_run_json(run_dir)`, `compare_role_params(task_config.effective_params(),
  (run_json or {}).get("models", {}).get("task") if run_json else None)`; si
  falta `run.json`, la misma linea de `missing` con el texto
  `run.json ausente en {run_dir}`. Imprime `format_param_diff`.
- Devuelve False si `strict` y no `diff.clean`, imprimiendo
  `[ERROR] --strict: la configuracion vigente no coincide o no se puede verificar
  contra {run_dir}/run.json`.
- Cada entry point: si devuelve False, `sys.exit(2)` (o `return 2` donde el
  flujo ya devuelve codigo) antes de `configure_dspy`.

D10. Entry points:
- `run_inference.py`: `run_production_inference(run_dir_path, strict=False) -> int`
  (0 ok, 1 error de artefactos o de config, 2 `--strict`); `__main__` con
  `raise SystemExit(...)`. Reemplaza `from_env("task")` por D7 + D9. Los
  mensajes de error existentes conservan su texto.
- `per_field_accuracy.py`: `evaluate(run_dir, show_all=False, strict=False)`; D7
  con `raw_config` del snapshot, D9 antes de `configure_dspy`.
- `diagnose_fast_gate_rule.py`: `run(run_dir=None, split="test", strict=False)`;
  D7 con el `cfg` que carga; D9 solo si `run_dir`. En `main`, `--strict` sin
  `--run-dir` -> `parser.error(...)`.

## Hallazgos de la revision (tras la subfase 2, 2026-11-29)

Revision del diff `70bf004..dfe9474` (supervisor Opus 5.5 y revision externa
aportada por el usuario), verificados contra el codigo. La spec paso a iteracion
2 con las enmiendas de R1 a R4 y R8. Se corrigen en 4-fix-1, salvo R8 (ya
corregido en la spec).

- R1 (FR-010) `run.json` anterior a SPEC-103 guarda temperatura y `max_tokens`
  pedidos: con `azure/gpt-5-mini` y `.env` sin cambios, `compare_role_params` da
  `temperature: run=0.1 vigente=1.0` y `max_tokens: run=4000 vigente=16000`
  (verificado con `Fast_Gate_v1_20260523_181519/run.json`).
- R2 (FR-005, SPEC-106 FR-004) Juez RAG heredado con valor invalido: el warning
  nombra `LLM_EFFORT_JUDGE` porque `target_params` llama a
  `effective_reasoning(..., role="judge")` y `_param_names` usa el rol.
- R3 (FR-011) `verify_task_config` lanza `AttributeError` si `run.json` tiene
  `models` o `models.task` que no es un objeto (`{"models": "x"}`).
- R4 (FR-006) Con clave objetivo vacia (ningun rol `anthropic/`, p. ej. profesor
  comodin) y una fila Claude sin `run.json`, `diagnose` emite "fila(s) Claude
  sin effort/thinking verificable" sin filtrar nada.
- R5 (tests) Huecos: SC-003 cubre 7 de 14 alias, sin snapshot `-YYYYMMDD` ni
  `thinking="off"`; SC-002 sin test de paridad en `seed_triage`; sin test de
  FR-003 que lleve a `SIN REFERENCIA`; `diagnose_fast_gate_rule` sin test de
  `run_dir=None`; `run_inference` sin test del caso limpio (0 `[WARN]`, LM con
  `models:` del snapshot); el test de valor invalido no aserta el nombre de la
  variable.
- R6 (FR-001, menor) `resolve_run_dir` no aplica `strip()` al valor que
  concatena; `migrate_metrics_csv._is_rag_run` arma a mano la ruta a
  `config_snapshot.yaml`.
- R7 (menor) `make_param_resolver` lee `run.json` aunque la fila no tenga roles
  `anthropic/`; `collect_diagnoses` crea un resolvedor por YAML.
- R8 (spec) Alcance citaba "helper de FR-007" en lugar de FR-009. Corregido.
- R9 (menor) `print_legend` describe la columna N solo por la terna.

D11. Correcciones de 4-fix-1:
- R1: en `compare_role_params`, si `"temperature_requested" not in recorded`,
  comparar `recorded["temperature"]` contra `current["temperature_requested"]` y
  `recorded["max_tokens"]` contra `current["max_tokens_requested"]` (el resto
  igual). El valor vigente que muestra el `[WARN]` es el pedido.
- R2: en `target_params`, pasar `suffix.lower()` como `role` a
  `effective_reasoning` (el juez heredado usa `"reflection"`); la clave del
  objetivo sigue siendo `"judge"`.
- R3: en `verify_task_config`, `models = run_json.get("models") if run_json else
  None`; `recorded = models.get("task") if isinstance(models, dict) else None`.
  `compare_role_params` ya trata un `recorded` que no es dict como `missing`.
- R4: en `diagnose`, `use_params = target_params is not None and row_key is not
  None and bool(target_params.key)`.
- R6: `resolve_run_dir` usa `run_dir_value.strip()` antes de normalizar;
  `_is_rag_run` toma el directorio de `resolve_run_dir` (si es None, devuelve
  None como hoy).
- R7: `make_param_resolver` devuelve `()` sin leer disco si la fila no tiene
  ningun rol `anthropic/` (misma salida que `param_key`); `collect_diagnoses`
  reusa un resolvedor por `results_dir` (dict local).
- R9: `print_legend` agrega que N cuenta filas con la misma terna y, en roles
  Claude, el mismo effort/thinking.

## Riesgos del plan

- `effective_params()` en `effective_reasoning` emite avisos de `_warn_once`
  solo desde `validate()`; si apareciera un aviso en el triaje, es bloqueo
  (FR-005 no lo pide).
- `tests/test_run_inference.py` hoy solo cubre `build_inference_module`; los
  tests de `run_production_inference` son nuevos y MUST mockear `configure_dspy`
  y `LLMConfig.get_dspy_lm` (nada de red).
- Filas DSPy con `Run Directory` relativo a `dspy_gepa_poc/results` y filas
  GEPA a `gepa_standalone/results`: `results_dir` sale de `ConfigInfo`, que ya
  sabe el engine.

## Detalle por subfase

### 1a Helpers y `effective_reasoning` — Sonnet 5.5

- Implementa D1 y D4.
- Tests: `resolve_run_dir` (vacio, espacios, `N/A`, `\`, relativo);
  `load_run_json` (None, falta, JSON roto, lista en vez de objeto, ok);
  `migrate_metrics_csv` sin `_run_json` (test que verifique que no existe el
  atributo); SC-003 de ida y vuelta; valor invalido propaga `LLMConfigError`;
  la funcion no lee el entorno (con `monkeypatch.setenv("LLM_EFFORT_TASK", "high")`
  el resultado no cambia).
- Archivos: `shared/logging/metadata.py`, `shared/utils/migrate_metrics_csv.py`,
  `shared/llm/config.py`, `shared/llm/__init__.py`, `tests/test_shared_metadata.py`,
  `tests/test_migrate_metrics_csv.py`, `tests/test_shared_llm.py`.

### 1b Comparabilidad — Sonnet 5.5

- Implementa D2, D3, D5 y D6.
- Tests `seed_protocol`: `param_key` (sin anthropic -> `()`, clave ausente vs
  `null`, `run_json` None, `models` no dict, juez vacio ignorado);
  `filter_reference_by_params` (SC-001; resolvedor None no filtra; desconocida
  conservada; lote sin claves no filtra); `report()` con los tres textos de D3;
  SC-002 (referencia solo Azure con y sin `run.json`: salida identica con y sin
  resolvedor); `make_param_resolver` lee `Run Directory` con `\` desde
  `tmp_path` y cachea.
- Tests `seed_triage`: `target_params` con y sin `LLM_EFFORT_*`, juez heredado y
  propio en RAG, valor invalido -> desconocido con warning (escenarios de la
  spec); `diagnose` con misma terna y otro par -> `DUDOSO` con el texto nuevo;
  desconocidas cuentan; sin `target_params` igual que hoy; `print_targets` con
  dos objetivos distintos en `gepa` (D-030) y con roles Claude.
- Archivos: `shared/utils/seed_protocol.py`, `shared/utils/seed_triage.py`,
  `tests/test_seed_protocol.py`, `tests/test_seed_triage.py`.

### 2 Inferencia — Sonnet 5.5

- Implementa D7, D8, D9 y D10.
- Tests: `models_overrides` (solo presentes, dict nuevo, sin `models`);
  `setup_models` conserva su efecto (test existente o uno nuevo con
  `models: {temperature: 0.1}`); `compare_role_params` (clean, cada campo de
  `COMPARED_PARAM_FIELDS` por separado, clave ausente -> unverifiable, `null`
  igual a `null`, `recorded` None); `format_param_diff`; SC-004 de ida y vuelta
  con `collect_model_info`; `verify_task_config` con `strict` en los tres casos
  de SC-005 y sin `strict`; `run_inference` con `--strict` y modelo distinto
  devuelve 2 sin llamar a `configure_dspy` (mock que falla si se llama);
  `diagnose_fast_gate_rule --strict` sin `--run-dir` es error de argumentos;
  `per_field_accuracy` llama a la verificacion antes de `configure_dspy`.
- Archivos: `dspy_gepa_poc/config.py`, `dspy_gepa_poc/reflexio_declarativa.py`,
  `dspy_gepa_poc/run_inference.py`, `dspy_gepa_poc/scripts/per_field_accuracy.py`,
  `dspy_gepa_poc/scripts/diagnose_fast_gate_rule.py`,
  `dspy_gepa_poc/scripts/diagnose_rule_baseline.py`, `shared/logging/metadata.py`,
  `tests/test_run_inference.py`, `tests/test_shared_metadata.py`,
  `tests/test_inference_run_check.py` (nuevo: `verify_task_config`, scripts).

### 4-fix-1 Hallazgos de la revision — Sonnet 5.5

- Implementa D11 (R1 a R4, R6, R7, R9) y cierra los huecos de R5.
- Tests: R1 con un `run.json` sintetico igual a
  `Fast_Gate_v1_20260523_181519/run.json` (`azure/gpt-5-mini`, 0.1, 4000) da
  solo el `[WARN]` de no verificables; R2 aserta `LLM_EFFORT_REFLECTION` en el
  warning del juez heredado y `LLM_EFFORT_JUDGE` con `LLM_MODEL_JUDGE` propio; R3
  con `models` lista y string y `models.task` string; R4 sin warning con clave
  objetivo vacia; R5: SC-003 parametrizado sobre todos los alias de
  `ANTHROPIC_FAMILIES` mas un snapshot `-20260101` por familia, con (effort, thinking)
  en (`None`, `None`), (un effort aceptado, `None`) y (`None`, `"off"`); donde
  la familia no admite `"off"`, aserta `LLMConfigError` igual que
  `effective_params()`; paridad SC-002 en `seed_triage` (filas
  solo Azure, con y sin `run.json`, igual resultado con y sin `target_params` y
  resolvedor); `report()` con referencia que queda vacia por effort ->
  `SIN REFERENCIA`; `diagnose_fast_gate_rule.run(run_dir=None)` no llama a
  `verify_task_config` y aplica `models_overrides`; `run_production_inference`
  limpio: 0 `[WARN]` y `configure_dspy` recibe un LM con los `models:` del
  snapshot; R6 con espacios laterales; R7 sin lectura de disco para filas Azure
  (resolvedor con `results_dir` inexistente y `load_run_json` espiado).
- Archivos: `shared/logging/metadata.py`, `shared/utils/migrate_metrics_csv.py`,
  `shared/utils/seed_protocol.py`, `shared/utils/seed_triage.py`,
  `dspy_gepa_poc/config.py`, `tests/test_shared_metadata.py`,
  `tests/test_migrate_metrics_csv.py`, `tests/test_shared_llm.py`,
  `tests/test_seed_protocol.py`, `tests/test_seed_triage.py`,
  `tests/test_inference_run_check.py`.

### 3 Docs operativos — Sonnet 5.5

- `docs/PROTOCOLO_N_SEEDS.md`: quitar la limitacion de D-028; describir el
  filtro (solo roles `anthropic/`, desconocidas se conservan, sin
  `--cross-params`) y los `[WARN]` nuevos; en el triaje, la terna objetivo con
  effort/thinking.
- `docs/frameworks/GEPA_STANDALONE_EN_DSPY_ANALISIS.md` seccion 8: `models:` aplicado,
  validacion, linea de conexion, `[WARN]`, `--strict` y codigos de salida.
- `docs/analisis/METADATA_REPRODUCIBILIDAD.md`: consumidores de `run.json`
  (`migrate_metrics_csv`, `seed_protocol`, `seed_triage`, entry points de
  inferencia) y los helpers de D1; la nota de portabilidad remite a
  `resolve_run_dir`.
- `docs/configuracion/LLM_CONFIG.md`: una linea que enlace a la comparabilidad de effort y
  thinking en `docs/PROTOCOLO_N_SEEDS.md`, sin copiarla.
- Archivos: esos cuatro docs.

### 4 Revision y cierre — sesion interactiva, Opus 5.5

- Diff `3c55a86..HEAD` contrastado con el texto de cada FR (no con los
  resumenes). Hallazgos a este plan; correcciones como subfases `4-fix-N`.
- Enmiendas: SPEC-100 FR-008 (la referencia iguala ademas effort/thinking por
  rol `anthropic/`, ver SPEC-111 FR-003), SPEC-101 FR-002 (idem, FR-006),
  SPEC-103 FR-012 (quitar "Mientras D-028 este abierta...") y Decisiones (D-029
  resuelta por SPEC-111).
- `[SDD-Check]` en `historial/sdd.md`; D-028, D-029 y D-030 cerradas; spec y
  registro a `active`.

## Lanzamiento por CLI (modo no interactivo)

Las subfases 1a, 1b, 2 y 3 corren como sesion `-p` aparte desde la raiz del
repo (Linux). La fase 4 va en sesion interactiva.

```bash
SUB=1a
mkdir -p "$HOME/spec111_logs"
claude-e -p "Implementar SPEC-111 subfase $SUB segun specs/plans/PLAN_SPEC-111_parametros_efectivos.md. \
Leer solo lo indicado en 'Consumo de tokens' del plan. \
Los tests MUST verificar el comportamiento de la spec, sin red. \
Al cerrar: ci_local.sh verde, commit de la subfase y, en commit aparte de docs, estado en la tabla del plan y Coverage mapping de la spec. \
No pasar la spec a active. \
Sesion no interactiva: si algo exige decision del usuario o un archivo fuera de la lista, no improvisar; \
anotarlo en 'Bloqueos' del plan, no commitear y terminar." \
  --model claude-sonnet-5-5 \
  --permission-mode acceptEdits \
  --add-dir /datum1/dev/venvs/reflexio \
  --allowedTools "Bash(./shared/utils/ci_local.sh:*) Bash(.venv/bin/python -m pytest:*) Bash(.venv/bin/python -m ruff:*) Bash(git status) Bash(git diff:*) Bash(git log:*) Bash(git add:*) Bash(git commit:*)" \
  > "$HOME/spec111_logs/$SUB.log" 2>&1
```

Reglas: una subfase por invocacion, en el orden de Dependencias. Un
relanzamiento tras bloqueo continua sobre el arbol sin commitear; la resolucion
se registra antes en este plan (commit solo del plan).

## Seguimiento

La sesion interactiva de Opus 5.5 que escribio el plan supervisa 1a a 3. No
implementa ni guarda estado propio: el estado es la columna Estado.

Arranque en otra sesion: "Supervisar SPEC-111 segun la seccion Seguimiento de
specs/plans/PLAN_SPEC-111_parametros_efectivos.md".

Ciclo por subfase:

1. Tomar la primera subfase `pendiente` cuyas dependencias esten `hecho`.
2. Lanzarla en segundo plano y esperar el aviso de fin (sin polling).
3. Control de salida. Si pasa, volver a 1. Si falla, detenerse e informar al
   usuario: no relanzar ni corregir por cuenta propia.

Control de salida (todos):

- Commit nuevo y arbol limpio.
- `./shared/utils/ci_local.sh` verde.
- La subfase figura `hecho` con hash y no hay bloqueo nuevo.
- `git diff --stat` toca solo los "Archivos" de la subfase (mas este plan y la
  spec en el commit de estado).
- El diff cumple los FR de la fila contra el texto de la spec (diff completo en
  1b, 2 y 4-fix-1).
- La spec sigue en `draft`.

Paradas obligatorias:

- Despues de la fase 0: el usuario aprueba spec y plan.
- Despues de 2: el usuario revisa el codigo antes de los docs (hecho
  2026-11-29: hallazgos R1 a R9, corregidos en 4-fix-1).
- Fase 4 (cierre) es interactiva.

Contexto del supervisor: de cada log leer solo `tail -n 40`; el log completo o
el diff solo cuando un control falla.

## Bloqueos

(ninguno)

## Proxima sesion

Plan CERRADO el 2026-11-29: SPEC-111 `active`; D-028, D-029 y D-030 resueltas.

Fases 0, 1a, 1b, 2, 4-fix-1 y 3 hechas. Siguiente: 4 (revision y cierre, interactiva).

Notas de 3: sin desvios ni bloqueos; solo se tocaron los cuatro docs de la lista.
Las enmiendas a SPEC-100/101/103 quedan para la fase 4.

Notas de 4-fix-1: ningun test existente se ajusto; sin bloqueos. R1 a R4, R6, R7 y R9
segun D11; R5 con tests nuevos (SC-003 sobre todos los alias y snapshots, paridad
SC-002 en `seed_triage`, FR-003 a `SIN REFERENCIA`, `run_dir=None` en
`diagnose_fast_gate_rule`, caso limpio de `run_production_inference`). Desvio
menor: en el test de R1, el `run.json` sintetico solo trae `model`, `temperature`
y `max_tokens`; el unico `[WARN]` es el de campos no verificables.

Notas de 2: ningun test existente se ajusto; sin bloqueos. Desvios menores:
`verify_task_config` imprime la linea `run.json ausente en {run_dir}` (texto de
D9) solo cuando falta el archivo; si existe sin `models.task` usa la linea de D8.
Los tres entry points capturan `LLMConnectionError`/`LLMConfigError` y devuelven
1 (en `diagnose_fast_gate_rule`, solo con `--run-dir`). `ParamDiff.differences`
y `unverifiable` tienen default vacio. El test de `setup_models` mockea
`validate_connection` y `configure_dspy` (sin red). Los tests de scripts y
`verify_task_config` viven en `tests/test_inference_run_check.py`;
`tests/test_run_inference.py` no se toco.

Notas de 1b: ningun test existente se ajusto. Desvios menores respecto a D2-D6:
`LLMConfigError` se importa de `shared.llm.errors` (no esta en `config.py`); el
warning de objetivo invalido usa `exc.message` (una linea) en vez del formato
multilinea de `str(exc)`; `diagnose` copia `target_params.key` a
`Diagnosis.target_params`. `ParamResolver` es alias nuevo en `seed_protocol`.

Notas de 1a: sin desvios ni bloqueos. Ningun test existente se ajusto. Se
aplico `ruff format` a los bloques de codigo de este plan (solo espacios), porque
el paso `ruff format` de `ci_local.sh` fallaba en HEAD por ellos.
