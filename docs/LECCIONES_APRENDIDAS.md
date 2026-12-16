# Lecciones Aprendidas y Hallazgos de Experimentación

Este documento recopila los hallazgos críticos, errores comunes y conocimientos teóricos adquiridos durante las pruebas de optimización con DSPy y GEPA.

## 1. Diseño de Métricas y Evaluación

### El Problema del "Reasoning" (CoT)
**Síntoma:** El modelo obtenía sistemáticamente un puntaje de 50% a pesar de razonar correctamente.
**Causa:** La métrica intentaba hacer una comparación exacta ("string match") del campo `reasoning` generado por el modelo contra el `reasoning` del dataset. Como el modelo genera texto libre, nunca coincidía.
**Lección:**
- **Nunca evalúes campos de texto libre (como "Explicación" o "Razonamiento") con coincidencia exacta.**
- Usa métricas semánticas (usando otro LLM para juzgar) o simplemente excluye el razonamiento de la métrica final, evaluando solo el resultado determinista (ej: la etiqueta de clasificación).
- DSPy genera "Chain of Thought" (CoT) automáticamente; no es necesario forzarlo como un output explícito en la `Signature` si solo se usa para pensar.

### Consistencia de Etiquetas (Multilingüe)
**Síntoma:** El modelo en español obtenía 16% de accuracy a pesar de generar respuestas correctas en español.
**Causa:** El Prompt pedía la salida en español ("positivo"), pero el Dataset tenía las etiquetas en inglés ("positive"). La métrica comparaba `"positivo" == "positive"` -> `False`.
**Lección:**
- **Sincronización:** Asegurar que el idioma de las etiquetas en el Dataset (`Ground Truth`) coincida exactamente con el idioma que el Prompt solicita al modelo.
- Si se trabaja en múltiples idiomas, se deben traducir tanto las instrucciones como las etiquetas de validación.

### Metrica Exacta en Extraction (Falsos Negativos por Formato)
**Sintoma:** Los casos de Order Extraction mostraban alta inestabilidad (Std hasta 27.70) y scores bajos a pesar de que el modelo extraia la informacion correctamente.
**Causa:** `create_dynamic_metric` comparaba strings con igualdad exacta. Diferencias triviales de formato causaban fallos:
- `"$2,999"` vs `"$2999"` = FALLO (coma en moneda)
- `"March 22, 2024"` vs `"March 22 2024"` = FALLO (coma en fecha)
- `"laptops"` vs `"laptop"` = FALLO (plural)

Con 5 ejemplos de test y 5 campos cada uno, un solo campo diferente cambia el score global un 4%.

**Solucion implementada:** Parametro `match_mode` en `create_dynamic_metric` (configurable via YAML):
- `exact`: Comportamiento original (default).
- `normalized`: Elimina puntuacion y normaliza espacios antes de comparar. Resuelve formato de moneda, fechas y puntuacion.
- `fuzzy`: Similitud por `SequenceMatcher` con umbral configurable (`fuzzy_threshold`). Captura near-misses como plurales.

Configuracion en YAML:
```yaml
optimization:
  match_mode: "normalized"    # o "fuzzy"
  fuzzy_threshold: 0.85       # solo aplica en modo fuzzy
```

**Leccion:** Para tareas de extraction con campos de formato variable (moneda, fechas, cantidades), usar `match_mode: "normalized"` como minimo. Reservar `exact` solo para clasificacion o campos con valores cerrados.

### Resumen: Métrica por Tipo de Adapter

La métrica define qué puede aprender GEPA. Cada adapter built-in elige una estrategia acorde a la naturaleza de su salida — esta tabla resume las decisiones tomadas en `gepa_standalone`:

| Adapter      | Métrica de scoring                          | Resuelve                                            | Riesgo si se usara match exacto |
|--------------|---------------------------------------------|-----------------------------------------------------|---------------------------------|
| `classifier` | Match exacto contra `valid_classes`         | Etiquetas de un set cerrado                         | Ninguno (es la opción correcta) |
| `extractor`  | Score parcial por campo correcto            | N campos con formato heterogéneo (monedas, fechas)  | Falsos negativos por puntuación/plurales (ver arriba) |
| `sql`        | Ejecutar SQL y comparar tablas resultado    | Queries equivalentes con sintaxis distinta          | Penalizar SQL semánticamente correcto |
| `rag`        | LLM-as-Judge (precisión + fundamentación)   | Texto libre, alucinación, fidelidad al contexto     | Imposible: ninguna respuesta libre matchea exacto |

**Lección general:** antes de elegir un adapter built-in o crear uno nuevo, identificá qué señal necesita ver el optimizador para mejorar. Si tu score solo da 0/1, GEPA tiene poco gradiente. Si tu score es continuo y refleja la calidad parcial, la optimización converge mucho más rápido.

### Contrato de retorno con feedback en `dspy.GEPA`: `dspy.Prediction` vs `dict` plano (D-024)

**Síntoma:** Las cinco métricas con feedback de `dspy_gepa_poc/metrics.py` devolvían un `dict` plano `{"score": ..., "feedback": ...}` cuando `pred_name` o `pred_trace` no eran `None`. En `dspy.GEPA` 3.2.1 (`dspy/teleprompt/gepa/gepa.py:537`), `feedback_fn` decide si hay feedback con `hasattr(o, "feedback")`. Como un `dict` no tiene ese atributo, GEPA caía al fallback `dict(score=o, feedback=f"This trajectory got a score of {o}.")`: el `score` interno quedaba siendo el `dict` entero (disparando además el warning `warn_on_score_mismatch` frente al `float` de módulo) y el Profesor (`reflection_lm`) recibía el diagnóstico escapado y embebido dentro del `repr` del diccionario en vez de como texto limpio bajo `## Feedback`.

**Solución implementada (D-024, 2026-11-24):** Devolver `dspy.Prediction(score=..., feedback=...)` cuando `pred_name` o `pred_trace` están presentes, manteniendo `float` en la ruta de `Evaluate` (sin `pred_name`). `dspy.Prediction` expone el atributo `.feedback` (`hasattr` verdadero), acceso por clave (`o["score"]`, `o["feedback"]`), conversión `float()`, sumas y comparaciones en DSPy 3.2.1.

**Lección y matiz sobre hallazgos previos:**
- **Verificar el contrato real del optimizador con un test end-to-end que inspeccione el prompt enviado al `reflection_lm`**, no solo el valor retornado por la función métrica en aislamiento (en DSPy 3.2.1 incluso el docstring de `GEPA` menciona un dict en un bloque y `dspy.Prediction` en el protocolo `GEPAFeedbackMetric`, mientras el código exige `hasattr(o, "feedback")`).
- **Matiz histórico (`CV Profile`, `fast_gate`) y medición `N=5` en `cv_extraction_v3` (2026-11-24):** hasta este fix, todas las corridas de `dspy_gepa_poc` con `metric_feedback: true` entregaban el feedback al Profesor envuelto en `"This trajectory got a score of {'score': ..., 'feedback': '...'}"`, lo que matiza los hallazgos previos de "feedback por campo" en las secciones 2, 8 y 11 (`CV Profile`, `fast_gate`). En `dynamic_cv_extraction_v3.yaml` (`azure/gpt-5.4-mini` tarea / `azure/gpt-5.4` profesor, `N=5` post-fix vs `N=8` pre-fix; `$0,99 USD`, `5/5` con `prompt_changed=yes`, `0` fallas y `0` warnings de `score mismatch`), corregir el formato del feedback no cambia la robustez de forma medible (**`RUIDO`**, `delta -0,54 pp`: `95,50% [90,83..99,17]` vs `96,04% [89,17..99,17]`; sin una ablación con `metric_feedback: false` no se distingue si `gpt-5.4` ya leía el `repr` o si el feedback por campo pesa poco en esta tarea). El flag `ESTABILIZA` (`rango 10,00 -> 8,34`) no es concluyente porque se compara `N=5` contra `N=8` (y en `val` el rango fue `6,67 -> 9,34`). Este resultado no se extrapola a `CV Profile` ni a `fast_gate` (`rule_derived`, otros modelos/métricas), ni a Profesores más chicos, donde el efecto podría ser mayor.

## 2. Datos y Complejidad de la Tarea

### Calibración de Urgencia en Modelos Reasoning (gpt-5-mini)

**Hallazgo:** gpt-5-mini no mejora con GEPA en la tarea de Email Urgency, a pesar de que gpt-4.1-mini alcanza 96-99% de robustez en la misma tarea y dataset. En el leaderboard GEPA standalone (14 runs, task `gpt-5-mini` / prof `gpt-5`) el caso da `Base 59,29 / Opt 59,29 / Rob 50,00 / Std 13,01 / delta -9,29` ("Atención"): la optimización **no aporta nada (Opt=Base) e incluso degrada la robustez**. La causa no es un bug de código ni de formato de respuesta.

**Diagnóstico:** Se verificó que el flujo técnico funciona correctamente — `apply_reasoning_constraints` eleva `max_tokens` a 16000 y temperatura a 1.0 (gpt-5 ignora la temperatura de todos modos), y el modelo devuelve respuestas de una sola palabra en el formato correcto. El problema es una **desalineación sistemática de criterios** entre los labels del dataset y el modelo: el gold etiqueta por pistas léxicas ("FYI", "recordatorio amable", "compartiendo ideas" -> `low`), mientras gpt-5-mini razona la **intención** del email (si te piden una acción, escala la urgencia).

El patrón es consistente en ambos splits: **gpt-5-mini escala la urgencia un nivel hacia arriba** en casos borderline (`low→normal`, `normal→urgent`).

Desacuerdos en `val` (análisis inicial):

| Label dataset | gpt-5-mini | Texto |
|---|---|---|
| `low` | `normal` | *Aviso: Nueva política efectiva el próximo mes* |
| `normal` | `urgent` | *FYI - Respaldo de datos falló anoche. TI investigando* |
| `low` | `normal` | *Solo revisando si tuviste tiempo de ver mi email anterior* |
| `normal` | `urgent` | *Queja de cliente escalada. Se espera respuesta en 24 horas* |

**Confirmación por dump de predicciones sobre `test` (2026-06-03).** Se corrió `gpt-5-mini` sobre los 5 emails de `test` con el prompt baseline y dos prompts ya optimizados (runs `120020` Opt=90 y `134143` Opt=60), 4 veces cada uno. Resultados:

1. **Los 3 emails con señal clara son 100% estables** (2 urgentes inequívocos + 1 normal con plazo): aciertan siempre, en todo prompt y toda corrida. El "techo" no está ahí.
2. **Todo el desacuerdo se concentra en 2 emails ambiguos, ambos con gold `low`:**

   | Email (test) | gold | gpt-5-mini razona |
   |---|---|---|
   | "Compartiendo ideas... **Avísame qué piensas**" | low | pide feedback -> acción -> `normal` |
   | "Recordatorio amable... **Confirma si asistes**" | low | pide confirmación con plazo -> `normal` |

3. **Inestabilidad de muestreo:** el mismo prompt, sobre el mismo email, **flipea entre corridas idénticas** (gpt-5 muestrea distinto aunque no exponga temperatura). La accuracy del baseline osciló 60/80/80/60 y la de cada prompt optimizado saltó entre 60 y 100 según la corrida. Esto explica directamente el `Std 13` y la `Rob 50` del leaderboard.
4. **La optimización es de suma cero:** ningún prompt acierta los 2 ambiguos a la vez de forma estable (arreglar uno tiende a romper el otro), por eso GEPA no halla mejora neta que generalice (`Opt = Base`) y el prompt sobre-especificado con reglas léxicas baja la robustez. Dato revelador: el prompt del run "Opt=60" rindió igual o mejor que el de "Opt=90" en el dump, evidenciando que esos scores históricos eran **ruido de muestreo, no calidad de prompt**.

**Contraste que cierra el diagnóstico:** el mismo `gpt-5-mini` mejora **+28 a +62 pp con Std bajo** en `CV Extraction` y `Text-to-SQL` (leaderboard GEPA), donde hay **verdad objetiva verificable** y su razonamiento se alinea. También el caso Fast Gate (extractor de dominio específico sin priors fuertes) mejora con GEPA y los mismos modelos. La diferencia no es el modelo: es la naturaleza de la tarea. `email_urgency` es la única que combina criterio subjetivo + gold definido por keywords, las dos condiciones que perjudican a un reasoning model.

**Lección:**
- Para tareas de clasificación con criterio **subjetivo/convencional** donde el modelo tiene priors fuertes (urgencia de email), GEPA no puede overridear la calibración interna del modelo vía prompt: el optimizador ve un baseline fijo e irreducible, y si los 2 casos ambiguos exigen criterios contradictorios, la optimización es de suma cero (Opt=Base, robustez a la baja).
- Este patrón no aparece en tareas con verdad objetiva (extracción estructurada, SQL, triage de dominio) donde el modelo depende del prompt y su razonamiento se alinea con un gold verificable.
- Ante delta bajo/negativo con un reasoning model, **hacer dump por ejemplo y separar casos con-señal vs ambiguos antes de culpar al modelo o al optimizador.** Si los fallos se concentran en items de gold heurístico-léxico y flipean entre corridas, es desacuerdo de criterio + inestabilidad de muestreo (no optimizable vía prompt), no incapacidad del modelo.
- Si hay desalineación, las opciones son: re-etiquetar los casos ambiguos según un criterio cerrado, preferir tareas con verdad verificable para reasoning models, o documentar la diferencia de calibración como resultado de la experimentación.

### Interacción modelo×datos: datos más representativos pueden BAJAR el accuracy (Fast Gate rule_derived)

**Contexto.** Fast Gate `rule_derived` (el LLM emite P1..P5 + `alto_impacto`; una función pura deriva el color). El train/val a mano (`make_variations._FG_PREGUNTAS`) tenía dos defectos *by-design* descubiertos al auditar la distribución conjunta features↔label:
1. **Conteo degenerado**: cada color vivía en un punto único del conteo de "Si" (Verde=0, Amarillo=3, Rojo=4); nunca los bordes (Verde con 1, Amarillo con 2, Rojo con 5) que el test SÍ tiene.
2. **Colinealidad espuria** `alto_impacto=Si` ⟺ `Negro` (19/19 en todo el dataset): el modelo aprendía el atajo "alto=Si cuando huele a Negro" en vez del concepto. Efecto secundario: `alto_impacto` saturaba el val (techo) y **GEPA quedaba sin gradiente**.

**Intervención.** Se enriqueció el train/val (13 casos): bordes de conteo + romper la colinealidad (Rojo/Amarillo con `alto_impacto=Si` y P5=No). El test NO se tocó (comparación válida).

**Resultado (baseline sin GEPA, color test, N=3) — el cuadro 2×2 es la lección:**

|                | datos viejos (degenerados) | datos nuevos (enriquecidos) |
|----------------|----------------------------|------------------------------|
| **gpt-4.1-mini** | 80,0% [73,3..86,7]        | 70,0% [63,3..73,3]          |
| **gpt-5-mini**   | 77,8% [73,3..83,3]        | **82,2% [80,0..86,7]**      |

**El gap se invierte según el modelo.** gpt-4.1-mini *baja* 10 pp con los datos realistas (los few-shot de borde lo hacen subcontar); gpt-5-mini *sube* y da el mejor número de toda la serie. Disjunto y sólido: gpt-5-mini nuevos [80..86,7] vs gpt-4.1-mini nuevos [63,3..73,3], +12 pp.

**Lección:**
- **Un descenso de accuracy con datos más representativos NO implica que los datos sean peores.** Puede significar que el modelo no tiene capacidad para captar esa realidad. La prueba que discrimina es la **interacción modelo×datos**: si un modelo más fuerte aprovecha el dataset y sube, el dataset es mejor y el cuello era el modelo (no revertir los datos).
- **Para modelos chicos, demos prototípicos (centro de cada banda) generalizan mejor que demos de borde ambiguos.** Lo contrario para modelos capaces. El "material de enseñanza" óptimo depende del modelo.
- **Auditar la distribución conjunta features↔label antes de optimizar.** Una colinealidad espuria en el gold (una feature que predice el label en el 100% de los casos) le enseña al modelo un atajo, satura el val (techo) y **tapa cualquier mejora** que la optimización pudiera medir. Romperla destraba el gradiente de GEPA.
- Coherente con [[gpt5mini_clasificacion_subjetiva]]: gpt-5-mini no luce cuando el gold trae atajos (con datos viejos quedaba por debajo de gpt-4.1-mini); brilla cuando el dataset es limpio.

### Feedback de métrica sobre campos DERIVADOS (no editables por el modelo)

**Síntoma.** En `rule_derived`, la métrica puntuaba `clasificacion` (color), que el predictor NO emite (lo calcula una regla pura). El feedback a GEPA decía "esperado Rojo, obtenido Negro" — inaccionable: el reflection_lm no puede corregir un campo que el modelo no produce.

**Lección.** Cuando un output es derivado por código, el feedback de la métrica debe **traducir el error del campo derivado al juicio controlable** que lo causó. Solución implementada: `create_rule_derived_metric_with_feedback` (`metrics.py`) muestra la traza de la regla (bits gold vs pred, conteo/override) y señala **qué juicio P1..P5/`alto_impacto` corregir** para que el color salga bien. El score no cambia (comparabilidad); solo el texto del feedback (devuelto vía `dspy.Prediction(score=..., feedback=...)`; ver matiz histórico D-024 en la sección 1). Generaliza [[gepa_metric_feedback_pattern]] al caso de outputs derivados.

### El Efecto Techo (Ceiling Effect)
**Síntoma:** El modelo base obtenía 100% de efectividad en la primera prueba ("Zero-Shot").
**Causa:** Los datos eran demasiado simples e inequívocos para un modelo potente como GPT-4o-mini.
**Implicación:** GEPA no puede optimizar lo que ya es perfecto.
**Lección:**
- Para probar la eficacia de un optimizador, el problema debe ser **suficientemente difícil**.
- Se requiere crear datasets "Hard Mode" que incluyan: sarcasmo, ironía, dobles negaciones, tautologías y expectativas fallidas.

## 3. Sesgo de Idioma en LLMs (Inglés vs. Español)

**Hallazgo:** En la misma tarea de "Hard Mode" (Sarcasmo y matices):
- **Inglés:** 100% Accuracy (Test).
- **Español:** 83.33% Accuracy (Test).

**Explicación Técnica:**
1.  **Datos de Entrenamiento:** La gran mayoría del pre-entrenamiento de los LLMs es en inglés. Tienen una "intuición estadística" superior para captar sutilezas en su lengua materna.
2.  **RLHF (Alineamiento):** El ajuste fino para seguir instrucciones complejas se realiza predominantemente en inglés.
3.  **Tokenización:** Los tokenizadores suelen ser más eficientes en inglés, permitiendo al modelo captar mejor las relaciones de larga distancia (contexto) en una oración.
4.  **Matices Culturales:** El sarcasmo y la ironía varían culturalmente. Los modelos suelen aprender un "español promedio" que a veces pierde la agudeza de modismos específicos.

**Estrategias de Mitigación:**
- Usar **Few-Shot Learning** (dar ejemplos resueltos en el prompt) es más crítico en español que en inglés.
- Considerar usar modelos más grandes (ej: GPT-4o en lugar de mini) para tareas de alta sutileza en español.

## 4. Arquitectura de Configuración (Infraestructura vs. Experimento)

**Hallazgo:** Mezclar parámetros de lógica de negocio (como longitudes de texto) en archivos `.env` rompe la reproducibilidad y dificulta la experimentación en paralelo.

**Mejores Prácticas Adoptadas:**
- **.env (Infraestructura):** Reservado exclusivamente para secretos (API Keys), Endpoints de Azure/OpenAI y alias de modelos (Task vs Reflection).
- **YAML (Experimento):** Contiene toda la lógica del caso de uso, incluyendo límites de truncamiento (`max_text_length`, efectivo solo en `gepa_standalone`), presupuesto de optimización (`max_metric_calls`) y configuración de adapters. Detalle por subproyecto en `docs/configuracion/YAML_CONFIG_REFERENCE.md`.

**Beneficio:** Un mismo código puede ejecutar múltiples experimentos simultáneos con parámetros lógicos distintos simplemente pasando diferentes archivos YAML, sin colisiones de variables de entorno globales.

### Campo `case` unificado entre subproyectos

**Hallazgo:** La columna `Caso` del CSV maestro y del leaderboard salía de campos distintos en cada engine: GEPA usaba `case.title` y DSPy usaba `case.name` (que además contenía el texto largo y ensuciaba los nombres de los run dirs). Esto rompía el SSOT y dificultaba comparar.

**Criterio adoptado (SSOT en `docs/configuracion/YAML_CONFIG_REFERENCE.md`):** en ambos subproyectos `case.name` es un slug corto (run dir / `experiment_name`) y `case.title` es el título semántico (columna `Caso`). Los títulos se mantienen distintos por engine para que el leaderboard combinado no mezcle ambos motores.

## 5. Cache de DSPy (Baseline = Optimized)

**Problema Detectado:** Las ejecuciones mostraban `baseline_score == optimized_score` consistentemente. DSPy tiene cache activo por defecto en `~/.dspy_cache`. Si el mismo prompt+input se envia al LLM, devuelve resultado cacheado sin llamar al modelo.

**Impacto:** La evaluacion baseline y optimizada usan los mismos ejemplos de validacion. El cache devuelve los mismos resultados, impidiendo ver diferencias reales.

**Solucion Implementada:**

Atributo `cache` en `LLMConfig` (`shared/llm/config.py`) con default `False`. Se inyecta solo en `get_dspy_lm()` (no en `litellm.completion()` que no soporta el parametro como bool).

Configuracion por prioridad (mayor a menor):

| Nivel | Ubicacion | Ejemplo |
|---|---|---|
| YAML (dspy_gepa_poc) | `models.cache` | `cache: true` |
| Variable de entorno | `.env` | `LLM_CACHE=true` |
| Default en codigo | `shared/llm/config.py` | `cache: bool = False` |

Ver `docs/configuracion/LLM_CONFIG.md` para referencia completa de variables de entorno.
Desde SPEC-105 (2026-11-25) `cache: true` se rechaza tambien con el engine de dspy 3.5
(D-018): una respuesta cacheada no pasa por el punto de llamada
(`specs/SPEC-105-punto-llamada-desacoplado.md`, FR-009).

## 6. Comparativa Directa: DSPy+GEPA vs GEPA Standalone (Email Urgency)

### Contexto

Comparacion controlada entre GEPA ejecutado via DSPy (`dspy_gepa_poc`) y GEPA puro (`gepa_standalone`) sobre la misma tarea de clasificacion de urgencia de emails. Se controlaron todas las variables para garantizar justicia en la comparacion.

**Variables controladas:**

| Variable | Standalone | DSPy |
|---|---|---|
| Modelo tarea | azure/gpt-4.1-mini | azure/gpt-4.1-mini |
| Modelo reflexion | azure/gpt-4o | azure/gpt-4o |
| Temperature | 0.1 | 0.1 |
| Budget | 50 llamadas | 50 llamadas |
| Instruccion | Identica | Identica |
| Scoring | Exact match binario | `match_mode: exact` |
| Chain-of-thought | No | No (`predictor_type: predict`) |
| Dataset | email_urgency.csv | Mismo archivo |

### Resultados (Feb 2026)

| Metrica | DSPy Zero-Shot (n=15) | DSPy Few-Shot (n=15) | Standalone (n=86) |
|---|---|---|---|
| **Baseline** | 60.0% | 80.0% | ~60.0% |
| **Optimized (media)** | **88.0%** | **87.3%** | **86.3%** |
| **Optimized (rango)** | 70-100% | 80-100% | 60-100% |
| **Optimized (SD)** | ~7.5 | ~6.8 | ~8.5 |
| **Robustness (media)** | **98.7%** | **100.0%** | **96.3%** |
| **Robustness (rango)** | 80-100% | 100% | 60-100% |
| **Mejora (pp)** | +28.0 | +7.3 | +26.3 |

### Hallazgos

**Equivalencia de rendimiento:** DSPy Zero-Shot y Standalone logran resultados practicamente identicos (88.0% vs 86.3%). La diferencia de ~1.7 pp no es estadisticamente significativa dada la variabilidad (SD ~7-8). GEPA produce los mismos resultados independientemente del framework.

**Temperature como variable critica:** Se descubrio que DSPy usaba temperature=0.7 (default de LLMConfig) mientras standalone usaba 0.1 (desde YAML). Se corrigio agregando override de temperatura en `reflexio_declarativa.py`. Sin este fix, la comparacion habria sido invalida.

**Few-shot infla baseline pero no mejora el techo:** Few-shot arranca en 80% (+20 pp sobre zero-shot) gracias a los 3 ejemplos inyectados por `LabeledFewShot`, pero el score optimizado final es el mismo (~87-88%). GEPA tiene menos margen de mejora (+7 pp vs +28 pp). Few-shot ahorra iteraciones de GEPA pero no sube el techo de rendimiento para esta tarea.

**Robustness superior en DSPy:** DSPy Few-Shot logra 100% en las 15 pruebas. DSPy Zero-Shot logra 98.7%. Standalone logra 96.3% con mas variabilidad. DSPy muestra mejor generalizacion en el test set held-out, posiblemente por la estandarizacion del formato de prompt via Signature + Adapter.

**Menor varianza en DSPy:** SD de DSPy (~7) es menor que Standalone (~8.5). DSPy produce resultados mas predecibles.

### Conclusion

La optimizacion reflexiva (GEPA) es el factor dominante en la mejora, no la infraestructura que la ejecuta. DSPy aporta ventajas operativas (configuracion YAML, modularidad, Signatures tipadas) sin sacrificar rendimiento, con una ligera ventaja en estabilidad y robustness.

## 7. Flujos Simples vs. Multietapa (Multi-stage)

**Hallazgo:** Pasar de un prompt único a un flujo de varias capas (ej: Clasificación -> Respuesta) cambia fundamentalmente la dinámica de optimización y el costo operativo.

### Comparativa Conceptual

| Característica | Capa Única (Single) | Multietapa (Multi-stage) | Condicional (Conditional) |
|---|---|---|---|
| **Estructura** | Un solo prompt | Cadena de prompts | Árbol de decisión |
| **Optimización** | Local (Mejora el texto) | Global (Optimiza la cadena) | Eficiente (Optimiza ramas) |
| **Costo Token** | Bajo (1 llamada) | Alto (N llamadas) | Variable (1 a N llamadas) |
| **Precisión** | Media (Riesgo de "olvido") | Alta (Enfoque específico) | Máxima (Especialización) |

### Lecciones sobre Flujos Complejos

1.  **Métrica Unificada:** Para comparar un flujo multietapa contra uno simple en las estadísticas globales, se debe definir una métrica de "éxito final" del flujo completo. Si una etapa intermedia falla, el flujo se considera fallido.
2.  **Propagación de Errores:** En un flujo multietapa, un error en la Capa 1 (ej: mala clasificación) se amplifica en la Capa 2. Por ello, la Capa 1 debe ser la más robusta (usar `ChainOfThought`).
3.  **Análisis de ROI Crítico:** Los flujos multietapa consumen significativamente más tokens. El Leaderboard debe usarse para verificar si el incremento en Accuracy justifica el múltiplo de costo (ej: ¿vale la pena pagar 3x tokens por un +5% de precisión?).
4.  **Lógica Condicional como Optimizador:** Implementar lógica condicional no solo mejora la calidad, sino que es una herramienta de ahorro de costos. Permite derivar casos simples a modelos baratos y reservar los flujos complejos para casos críticos.
5.  **Segmentar para optimizar honestamente:** Optimizar dos funciones con una sola métrica unificada hace que GEPA proponga prompts de compromiso y que el gate estructural contamine el baseline (los casos que no avanzan rellenan campos "gratis"). El caso unificado de intake se discontinuó por esto y se segmentó en `triage_v1` + `fast_gate_v1`. Ver `FAST_GATE_SEGMENTACION.md`.

### Archivos relacionados

- Configs: `dspy_gepa_poc/configs/dynamic_email_urgency.yaml`, `dynamic_email_urgency_fewshot.yaml`
- Dataset: `dspy_gepa_poc/datasets/email_urgency.csv`

## 8. CV Profile Extraction: historia completa de diagnóstico y techo

Caso de estudio longitudinal sobre `cv_profile` (45 CVs, 10 campos, español). Documentado en tres fases sucesivas; cada fase reveló una capa distinta de problemas.

**Modelo:** `gpt-4.1-mini` (task) + `gpt-4o` (reflection). Budget: 50 llamadas, `auto_budget: heavy`.

### Fase 1 — Métrica ciega: GEPA sin diagnóstico por campo

**Síntoma:** Delta ≈ 0 en 15+ corridas consecutivas con baseline ~80-82%.

**Causa:** `create_dynamic_metric` devolvía solo un float. GEPA recibía un número sin saber qué campos fallaban — las mutaciones de instrucción eran ciegas.

**Fix (commit `48492b3`, 2026-05-17; formato corregido en D-024, 2026-11-24):** Reemplazar por `create_dynamic_metric_with_feedback`, que devuelve `dspy.Prediction(score=float, feedback="diagnóstico campo a campo")` cuando GEPA lo solicita (en la versión original de `48492b3` devolvía un `dict` plano y el feedback llegaba al Profesor embebido en el `repr`; ver sección 1, D-024). Baseline subió a ~91%, pero el delta siguió siendo marginal — indicando que había un segundo problema.

### Fase 2 — Descripciones de campos ambiguas

**Síntoma:** Con métrica granular, GEPA recibía buen feedback pero las mutaciones de instrucción no mejoraban campos específicos. `per_field_accuracy.py` reveló:

| Campo | Val avg | Tipo de error |
|---|---|---|
| `industria_previa` | 41.7% | Inconsistencia de anotación val vs test (41% vs 87%) |
| `stack_principal` | 82.8% | Modelo filtraba solo tech, ignoraba habilidades funcionales |
| `ubicacion` | 100% val / 75% test | Modelo infería desde dominio de email u origen histórico |
| `nombre` | 100% val / 87% test | Modelo incluía honoríficos ("La Dra. Elena Petrov") |

**Causa raíz:** GEPA optimiza la instrucción general pero **no reescribe las descripciones de los campos individuales**. El modelo interpretaba razonablemente las descripciones vigentes — pero de forma distinta al ground truth.

**Fixes aplicados al YAML (2026-05-18):** Reescritura de las descripciones de `nombre`, `stack_principal` y `ubicacion`; `industria_previa` → `ignore_in_metric` (inconsistencia > 20pp entre splits); `educacion_principal` threshold 0.85 → 0.80.

**Resultado:** Baseline subió de ~90.5% a ~93.5% y el test pasó de 86-90% a **95-97%** (+7pp) solo con las descripciones corregidas.

**Señales de que el problema es la descripción (no el modelo ni el budget):**
- El error del campo es consistente y predecible (siempre el mismo tipo de fallo)
- Aumentar budget no mejora ese campo específico
- El modelo "tiene razón" según una lectura literal de la descripción actual

### Fase 3 — Re-habilitación de campos y techo estructural

**Contexto (2026-05-19):** Se re-habilitaron todos los campos en la métrica y se completaron los valores de `industria_previa` en el dataset. El baseline regresó a ~88% y 3+ corridas con GEPA no mejoraron la robustez (test). Nuevo ciclo de diagnóstico.

**Fuentes de variabilidad identificadas y resueltas:**

| Problema | Fix |
|---|---|
| Bug en `_tokenize_list`: tokens multi-palabra sin `:` truncados (`Vue.js` → `vue`, `Ruby on Rails` → `ruby`) | `metrics.py`: usar `norm` completo en lugar de `norm.split(" ")[0]` |
| 4 filas de train con `industria_previa` vacía vs val/test 100% completos | Completados los 4 valores en train |
| `seniority_declarado`: 48% completo en train vs 25% en val/test | Agregado a `ignore_in_metric` |
| GT incorrecto: `'Biotech'` (CV dice "Bioinformática"), `'Cloud Computing'` (CV dice "Arquitecto Cloud") | Corregidos en CSV |
| GT de `educacion_principal` incluía bootcamp que el modelo correctamente omitía | Eliminado bootcamp del GT |
| Thresholds fuzzy demasiado estrictos (0.85) para variantes semánticas | `industria_previa` → 0.70, `educacion_principal` → 0.75 |

**Impacto acumulado (baseline sin optimización):**

| Estado | Val | Test |
|---|---|---|
| Pre fase 2 | ~81% | ~80% |
| Post fase 2 (descripciones) | ~93.5% | ~95-97% |
| Post re-habilitación (regresión) | ~88% | ~93% |
| Post fase 3 (datos + métrica) | **~91%** | **~93%** |

**Resultado final:** GEPA con baseline ~91% produce delta ≈ 0 en 3+ corridas. Los errores residuales son ambigüedad genuina de ground truth:

| Campo | Esperado | Obtenido | Naturaleza |
|---|---|---|---|
| `industria_previa` | `'Ventas B2B'` | `'Software B2B'` | Interpretación del CV genuinamente ambigua |
| `industria_previa` | `'Gestión de Proyectos'` | `'Project Management'` | CV mixto EN/ES → modelo responde en inglés |
| `ubicacion` | `''` | `'Berlín, Alemania'` | "Originally from Berlin" — inferencia plausible |
| `años_experiencia` | `'7'` | `''` | CV con años por periodos ("4a + 3a") — modelo no suma |

### Contraste: triage de candidatos (cv_triage)

Mismo dataset, tarea distinta: clasificar fit de candidato (`fit_alto` / `fit_medio` / `no_fit`) contra una JD fija de Backend Senior Python LATAM.

| Métrica | Baseline | Optimizado | Δ |
|---|---|---|---|
| Val (12 ejemplos) | 58.33% | **83.33%** | **+25 pp** |
| Test (8 ejemplos) | 87.50% | 87.50% | 0 |

GEPA convirtió una instrucción de ~600 chars en un prompt de ~3000 chars con criterios por categoría, factores de contexto y reglas operativas. Internalizó la JD completa dentro de la instrucción.

**Por qué funcionó aquí y no en extracción:**
- La tarea requiere razonamiento multi-criterio con trade-offs, no extracción literal
- El baseline modesto (58%) dejaba margen real
- La métrica exact sobre clases enumeradas era una señal honesta y sin ruido

**Trade-off:** El prompt optimizado memorizó los detalles de una JD espec��fica. Para multi-JD hay que re-optimizar o parametrizar la JD.

### Cuándo GEPA aporta vs cuándo no

| Tipo de tarea | GEPA aporta | Por qué |
|---|---|---|
| Extracción de campos canónicos con modelos frontera | No | El baseline ya satura; no hay gradiente |
| Extracción con campos ambiguos o modelos más débiles | Sí | Hay margen estructural |
| Clasificación multi-criterio con razonamiento | **Sí** | El prompt debe articular criterios tácitos |
| Pipelines compuestos (extracción → razonamiento) | Solo en la etapa de razonamiento | Cada etapa tiene su propio techo |

**Regla práctica:** Si el baseline en extracción está > 80%, probablemente no haya espacio para GEPA. Si la tarea requiere razonamiento o el baseline está < 70%, vale la pena. La regla general por rangos de baseline (independiente del tipo de tarea) está en `docs/guias/CUANDO_APLICAR_Y_CASOS_DE_USO.md`.

### Cómo subir la robustez cuando GEPA ya no aporta

Las palancas restantes son data-centric o de instrucción específica — no de optimización:

1. **Ontología cerrada para campos de texto libre** (`industria_previa` tiene 27 valores únicos para 45 ejemplos). Definir 10-12 categorías canónicas en la descripción del campo y re-etiquetar. Impacto esperado: +5-8pp en ese campo.
2. **Few-shot fijos** que cubran edge cases conocidos: CV con años divididos en periodos, CVs en inglés con output esperado en español, CVs con "Originally from X" y ubicación vacía.
3. **Ampliar el test set** de 8 a 15-20 ejemplos. Con 8 ejemplos, 1 error = 1.25pp de varianza inevitable.
4. **Descripción de `años_experiencia`** con instrucción explícita de sumar periodos.

### Proceso diagnóstico ante delta plano en extracción multi-campo

```
1. Correr per_field_accuracy.py sobre el run más reciente
2. Para cada campo con avg < 85%: clasificar el tipo de error
   a. Error sistemático y predecible → reescribir la descripción del campo en el YAML
   b. Val y test difieren > 20pp en un campo → ignore_in_metric (inconsistencia de GT)
   c. GT incorrecto vs lo que el modelo extrae correctamente → corregir el GT
   d. Threshold rechaza variantes semánticamente equivalentes → bajar threshold
3. Relanzar con budget moderado (50) para verificar
4. Si el error está distribuido uniformemente y el baseline > 85% → techo estructural;
   GEPA no puede ayudar más; invertir en datos, no en optimización
```

### Archivos relacionados

- Configs: `dspy_gepa_poc/configs/dynamic_cv_profile.yaml`, `dynamic_cv_triage.yaml`
- Datasets: `dspy_gepa_poc/datasets/cv_profile.csv` (45 filas), `cv_triage.csv`
- Scripts: `dspy_gepa_poc/scripts/per_field_accuracy.py`, `baseline_only.py`, `build_cv_profile.py`

## 9. Protocolo de N seeds sobre los casos CV v2 (señal vs ruido)

Validación del protocolo de N seeds (ver `PROTOCOLO_N_SEEDS.md`) sobre los tres
casos CV con configs `_v2`: baseline congelado + `eval_repeats: 3` + una sola
intervención por caso. Cada caso se corrió con **5 seeds**. Objetivo: medir
varianza real y separar mejora de suerte, no maximizar el score de una corrida.

**Modelos:** task `gpt-5-mini`, reflection `gpt-5` (los tres casos).

### Resultados (2026-05-30, N=5 por caso)

| Caso | Baseline | Optimizado (val) | Robustez (test) | Gap val-test |
|---|---|---|---|---|
| `cv_extraction_v2` (GEPA, test=20) | 52.7 ±1.3 (σ0.42) | 79.5 ±6.0 (σ2.0) | **81.5 ±2.0 (σ0.86)** | −2.0 |
| `cv_profile_v2` (DSPy, test=8) | ~91.2 | 93.3 ±1.7 (σ0.57) | **91.2 ±4.5 (σ1.58)** | +2.0 |
| `cv_triage_v2` (DSPy, test=21) | 100 | 100 ±0 (σ0) | **97.8 ±4.8 (σ1.62)** | +2.2 |

(media ± rango, σ = desvío poblacional. Gap = media Opt − media Rob.)

### Hallazgos

**Extraction: el test ampliado vuelve fiable la medición.** Sobre test=20 la
robustez tiene rango 2 pts (σ0.86), contra los ~40 pts de rango que daba el
histórico sobre test=3. Recorrido real (52.7 → 81.5) y sin sobreajuste (gap −2,
el test rinde mejor que val). Confirma la lección del techo invertida: cuando hay
margen y la métrica es fiable, GEPA aporta de forma reproducible.

**Profile: el sobreajuste se domó, el techo persiste.** El gap val-test bajó a
+2 pts (en el histórico v1 llegaba a ~9) y las 5 corridas tienen Opt > Baseline
(en v1 varias tenían Opt < Baseline). Pero la robustez (91.2) ≈ baseline (91.2):
la ganancia de ~2 pts en val no se traslada a test. Subir umbrales fuzzy
(`industria_previa`/`educacion_principal` → 0.85) + `eval_repeats` mejoró la
**consistencia**, no el techo. El caso sigue resuelto al ~91% (ver sección 8).

**Triage: el modelo más potente sube la tarea al techo en el baseline.** Con
`gpt-5-mini` el baseline da 100% en val y GEPA no tiene nada que optimizar
(delta cero, WARN "no modificó las instructions"). La robustez 97.8% equivale a
fallar ~1 de 21 en test. Contraste directo con el histórico v1 (task
`gpt-4.1-mini`): allí el baseline era 50-75% y el optimizado oscilaba 66-100%.
El dataset v2, aunque tiene ruido de la vida real, no es lo bastante difícil para
`gpt-5-mini`: separa `fit_alto`/`fit_medio`/`no_fit` trivialmente.

### Lecciones

- **El techo se mueve con el modelo, no solo con los datos.** La misma tarea de
  triage que con `gpt-4.1-mini` tenía margen (+25 pp via GEPA, sección 8) pasa a
  saturar el baseline con `gpt-5-mini`. Antes de diseñar un experimento de
  optimización, fijar el par tarea/modelo: un dataset "difícil" para un modelo
  puede ser trivial para otro.
- **Para que triage sea un caso de optimización útil con `gpt-5-mini`** hace falta
  o casos frontera más ambiguos (alto/medio), o bajar el task model a
  `gpt-4.1-mini` para recrear headroom comparable al v1.
- **El protocolo cumple su función:** con N=5 distingue "GEPA aporta y generaliza"
  (extraction) de "no hay nada que optimizar" (triage, profile), algo que una
  corrida única no podía mostrar.

### Caveat de datos

Los datasets `cv_triage_v2.csv` (test 7/7/7) y `cv_extraction_v2.csv` (test=20)
fueron redactados por un modelo distinto a los bajo prueba (Claude) con ruido de
la vida real, y llevan la columna `gold_verificado="no"`: el gold es BORRADOR
pendiente de revisión humana. El hallazgo "triage está en techo" es robusto, pero
con baseline 100 un gold mal etiquetado podría enmascarar errores; revisar el gold
antes de cerrar conclusiones cuantitativas finas.

### Seguimiento (2026-05-31): intervenciones v2.1 sobre triage y profile

Tras la corrida N=5, se atacaron los dos casos en techo. **Cambios de setup, pendientes de re-correr el protocolo N=5 para medir efecto.**

**Triage (opcion B: recrear headroom sin bajar el modelo).** Se añadieron 15
casos FRONTERA `fit_alto`<->`fit_medio` al generador (`build_cv_v2_datasets.py`),
con ambiguedad deliberada en un solo eje: ingles B1 vs B2, 5 años exactos vs
casi-5, huso GMT-5/-6 compartido vs residencia fuera de LATAM (Miami/Houston),
Flask/Tornado/aiohttp vs Django/FastAPI, PostgreSQL ausente en perfil por lo
demas perfecto. `test` 21 -> 27 (10/10/7). El gold es defendible pero discutible
(es justo donde un humano podria diferir): su revision es PRIORITARIA antes de
confiar en la medicion. Hipotesis: bajan baseline < 100 y devuelven a GEPA algo
que optimizar. Si aun satura, queda la opcion A (task=`gpt-4.1-mini`).

**Profile (per_field + ampliar test).** `per_field_accuracy.py` sobre el run
`20260530_161740` localizo el techo: `industria_previa` 75% en val Y test
(consistente), seguido de `stack_principal` (85.5% val) y `educacion_principal`
(~88-92%). Los fallos son de DEFINICION de gold, no de modelo: `'Diseño'` vs
`'Diseño UX'` (granularidad), `'Backend'` vs `''` (disciplina mal etiquetada como
industria), `'Lic. CS'` vs `'Licenciatura CS'` (abreviatura). Confirma que el
~9% residual no es optimizable por GEPA. Ademas se amplio `test` 8 -> 18
(rebalance en `build_cv_profile.py`, `PROMOTE_TO_TEST`, sin fabricar filas) para
volver fiable la robustez, replicando la leccion de extraction (test 3->20 bajo
el rango de 40 a 2 pts). `train` 25 -> 15, `val` 12 sin cambios.

### Archivos relacionados

- Protocolo: `shared/utils/seed_protocol.py`, `docs/PROTOCOLO_N_SEEDS.md`
- Configs: `dynamic_cv_profile_v2.yaml`, `dynamic_cv_triage_v2.yaml`, `cv_extraction_v2.yaml`
- Datasets: `cv_triage_v2.csv`, `cv_extraction_v2.csv` (generados por `shared/utils/build_cv_v2_datasets.py`); `cv_profile.csv` (generado por `dspy_gepa_poc/scripts/build_cv_profile.py`)

## 10. Comparar DSPy vs GEPA de forma justa (baseline confound y scoring SSOT)

### El confound: baselines absolutos no son comparables entre frameworks

El caso DSPy `cv_profile_v3` mostraba un baseline mucho mas alto que el caso GEPA
`cv_extraction_v3`. Eso NO era senal de que un framework extraiga mejor: era un
artefacto de medicion. El profile DSPy parte con tres ventajas que GEPA no tenia:

1. **Descripcion por campo** en la signature (formato, valores permitidos, reglas
   anti-error como "sin honorificos", "no inferir ubicacion del email"). El seed
   GEPA (`cv_extraction_v1.json`) solo listaba nombres de campo.
2. **Metrica tolerante por campo** (`field_configs`): `set` para skills/idiomas
   (orden y duplicados no penalizan), `fuzzy` para educacion/ubicacion/industria.
   GEPA puntuaba todo con igualdad exacta (`strip().lower()` + `==`).
3. **`ignore_in_metric`** (no cuenta `seniority_declarado`) y **few-shot**.

Leccion: **comparar baselines crudos entre frameworks es invalido salvo que
prompt + metrica + datos esten igualados.** O se igualan las condiciones, o se
compara el **delta** (baseline -> optimizado), no el valor absoluto.

### Dos formas de igualar, ambas materializadas (2026-05-31)

- **Bajar DSPy a las condiciones de GEPA** (austero): `dynamic_cv_extraction_v3.yaml`
  — 5 campos, prompt pobre sin desc, `match_mode: exact`, sin `ignore_in_metric`,
  sin few-shot, 40 metric_calls. Mismo CSV que GEPA (`cv_extraction_v3.csv`, copiado).
- **Subir GEPA a las condiciones de DSPy** (enriquecido): `cv_profile_v3.yaml` del
  lado GEPA — 10 campos, seed con descripcion por campo (`cv_profile_v3.json`),
  `field_configs` set/fuzzy/normalized, `ignore_in_metric: [seniority]`, few-shot=2.
  Mismo CSV que DSPy (`cv_profile_v3.csv`, copiado).

### El scoring pasó a ser SSOT en shared/ (requisito de la igualación)

Igualar GEPA hacia arriba exigia que el extractor puntuara como DSPy. La logica
vivia solo en `dspy_gepa_poc/metrics.py`, y GEPA **no puede importar de
`dspy_gepa_poc`** (invariante de paquetes hermanos). Solucion: extraer los
primitivos (`score_field`, `score_set`, `compare_*`, `normalize_text`,
`tokenize_list`) a `shared/scoring/field_match.py`. Ahora DSPy y el
`SimpleExtractorAdapter` puntuan con el **mismo objeto**, sin duplicacion ni
riesgo de divergencia. El refactor fue comportamiento-identico (tests previos sin
tocar) y se hizo en dos fases con verificacion verde intermedia.

### Cambio de comportamiento deliberado en el extractor GEPA

Se quito el guard `field_name in extracted_fields` del extractor: GEPA antes
penalizaba un campo ausente aunque el gold fuera vacio; DSPy nunca lo hace
(`getattr(pred, field, "")`). Alinearlos **desplaza levemente los numeros del
`cv_extraction_v3` GEPA ya corrido** (mas leniente solo cuando gold vacio + campo
ausente). Es el precio de la equivalencia y queda registrado para no confundirlo
con un cambio de modelo.

### Archivos relacionados

- Scoring SSOT: `shared/scoring/field_match.py`, `tests/test_scoring_shared.py`
- DSPy austero: `dspy_gepa_poc/configs/dynamic_cv_extraction_v3.yaml`, `dspy_gepa_poc/datasets/cv_extraction_v3.csv`
- GEPA enriquecido: `gepa_standalone/experiments/configs/cv_profile_v3.yaml`, `gepa_standalone/experiments/prompts/cv_profile_v3.json`, `gepa_standalone/experiments/datasets/cv_profile_v3.csv`
- Extractor con `field_configs`: `gepa_standalone/adapters/simple_extractor_adapter.py`, `tests/test_gepa_adapters.py` (clase `TestExtractorFieldConfigs`)

## 11. Fast Gate (flujo-intents): GEPA overfittea VAL chico en clasificación 4-clases

**Tipo y características del caso (importante para no sobre-generalizar).** Esto NO
es un benchmark de clasificación cualquiera; las conclusiones de abajo aplican a
tareas con este perfil concreto:
- **Tarea:** clasificación **ordinal de severidad de riesgo en 4 niveles**
  (Verde < Amarillo < Rojo < Negro) — etapa Fast Gate de `flujo-intents`, gobierno
  de IA. No es multiclase plana: las clases tienen orden y los errores "de un nivel"
  no son equivalentes (sub-escalar el tope Negro es el error caro).
- **Frontera y criterios (matizado 2026-06-16):** la regla del Marco es en realidad
  **objetiva** — contar 5 preguntas Sí/No (0-1 Verde / 2-3 Amarillo / 4-5 Rojo) y
  Negro = P5=Sí + alto impacto. Por decisión de diseño NO se puso en el prompt: se
  **optó** por que el sistema infiera el color de los casos (few-shot), sin enunciar
  el conteo. El único criterio subjetivo es "alto impacto" (escala, irreversibilidad,
  naturaleza financiera/restrictiva, perfilado) para el tope Negro — el límite difuso
  donde el modelo "razona de más". Veredicto al cierre de la sección: inferir la
  regla de los casos no se verifica en la práctica → se adopta la regla explícita.
- **Datos chicos y balanceados a mano:** 30 train / 16 val / 30 test, few-shot rico
  (`LabeledFewShot k=8`, demos con razonamiento). VAL = 16 ejemplos: clave, porque
  es lo que GEPA puede sobreajustar.
- **Holdout fijo** (30 originales `TC`, nunca tocados) → las comparaciones son sobre
  el mismo set, no sobre folds variables.

Bajo otro perfil (muchos datos de VAL, clases planas, frontera explícita) estas
conclusiones podrían NO valer; ver la tabla de la sección 8.

**Error dominante de partida.** Confusión Negro<->Rojo (~63% de todos los errores de
`clasificacion` en TEST; "Hallazgo 5"). Modelos de la serie base: Task LM
`azure/gpt-4.1-mini`, Reflection LM (GEPA) `azure/gpt-4o`, ambos temp 0.1, cache off.

**Qué se probó (4 experimentos, todos sobre el mismo holdout fijo de 30).**

| Intervención | TEST acc | Negro->Rojo |
|---|---|---|
| Baseline rico_v1 (sin revisión) | 70,0% | 13 |
| Dataset round-1 (4 casos "moderador" Rojo + 1 Negro por escala) | 73,3% | 12 |
| Round-1 + prompt pilot (distinción Negro/Rojo manual) | 75,6% | 12 |
| Round-2 (4 casos Negro con criterios a-e explícitos) + prompt pilot | 71,1% | 11 |

Ni el enfoque por casos (reescribir train para enseñar la distinción) ni el prompt
manual movieron Negro->Rojo más allá del ruido (13 -> 11 en 4 iteraciones).

**El hallazgo real: GEPA estaba degradando la tarea.** En las 3 corridas GEPA del
prompt pilot, la mejor en TEST (76,7%) fue la única en la que **GEPA dejó el prompt
idéntico al base** (`optimized_program.json` byte-idéntico al YAML; verificado por
hash). Las dos en que GEPA expandió el prompt (a 6,5k y 6,9k chars) fueron las peores
(66,7% y 70,0%). Las tres llevaron VAL a 100%/93,8%. Confirmado con N=5 del prompt
base **sin GEPA** (`baseline_only.py`): TEST media 75,3%, mediana/moda 76,7% (23/30 en
4 de 5), rango 70,0-76,7. El 76,7% es el punto de operación estable; GEPA solo lo
iguala (cuando no toca el prompt) o lo degrada (cuando lo toca).

**Lección.**
- **Con VAL chico (~16 ejemplos) en clasificación de pocas clases, GEPA sobreajusta
  el val set y puede degradar el holdout.** El reflection_lm encuentra reglas que
  suben VAL a 100% y no generalizan. Verificar SIEMPRE si el `optimized_program` real
  cambió el prompt (hash contra el YAML base): si la mejor corrida es la que NO lo
  cambió, GEPA no está aportando — está restando.
- **Antes de iterar dataset/prompt, medir el prompt base + few-shot SIN GEPA con N
  seeds** (`baseline_only.py`). Si iguala o supera a las corridas GEPA, la config de
  producción es esa, sin optimización.
- **No todo error de clasificación se cierra con datos.** Negro->Rojo persistió en
  ~3/corrida en el punto estable: es un techo del modelo (`gpt-4.1-mini`) en una
  distinción que depende de matices de "alto impacto", no de volumen ni de framing.
  El siguiente paso correcto (CORRECCIÓN 2026-06-16) no es "probar modelos más
  capaces" sino **implementar la regla explícita del Marco** (conteo de 5 preguntas
  + default de P3 + Negro), que es lo que el prompt nunca tuvo. Ver veredicto.
- Complementa la tabla de la sección 8 ("Cuándo GEPA aporta vs cuándo no"): aun en
  clasificación con razonamiento, si el VAL es chico GEPA puede no aportar.

**Prueba multi-modelo: el modelo "más capaz" empeora.** Se repitió toda la serie
cambiando solo el Task LM a `azure/gpt-5-mini` (reasoning) / Reflection LM
`azure/gpt-5`. Mismo holdout, mismo prompt pilot:

| Config | TEST |
|---|---|
| gpt-4.1-mini, sin GEPA (N=5) | **75,3%** (mediana 76,7%) |
| gpt-4.1-mini + GEPA (n=3) | 71,1% |
| gpt-5-mini, sin GEPA (N=5) | 62,7% (mediana 63,3%) |
| gpt-5-mini + GEPA (n=3) | 58,9% |

`gpt-5-mini` queda ~12-13 pp por debajo en ambas condiciones, sin solapamiento de
rangos (no es ruido). Y **cambia el modo de fallo**: con gpt-4.1-mini el error era
casi monotemático Negro->Rojo (sub-escalar el tope); con gpt-5-mini aparece
**sobre-escalación sistemática de abajo** (Verde->Amarillo salta de 3 a 12,
Amarillo->Rojo de 6 a 10 sobre 90 TEST), contando 24 errores de sobre-escalar vs 13
de sub-escalar. El reasoning model razona de más sobre los criterios de impacto y se
vuelve risk-averse, pero sigue sub-escalando el tope (Negro->Rojo se mantiene en 12).

Lecciones adicionales:
- **Un modelo más grande/razonador no es estrictamente mejor en clasificación
  calibrada.** Acá empeora la accuracy Y degrada la calibración (sobre-escalación).
  Evaluar siempre en el holdout antes de "subir de modelo".
- **El que GEPA degrade se sostiene con modelo distinto** (4.1-mini 75,3->71,1;
  5-mini 62,7->58,9): la degradación es del régimen (VAL=16 ejemplos), no del modelo.
- Config recomendada de producción para fast_gate: **gpt-4.1-mini + prompt pilot +
  few-shot rico, SIN GEPA** (76,7% mediana, la mejor de toda la investigación)
  — pero ver la validación externa de abajo, que matiza este "mejor".
  *(Nota 2026-12-06: recomendacion historica de junio 2026 previa a Anthropic/Gemini,
  evaluada cuando `DEFAULT_PRICING` registraba `gpt-4.1-mini` a `$0.15/$0.60` en
  lugar de su tarifa oficial `$0.40/$1.60`. Para la matriz operativa vigente, ver
  `docs/experiments/ANALISIS_EXPERIMENTOS_ANTHROPIC.md`.)*

**Validación externa con casos testigo (rompe la circularidad train/val<->criterios).**
El holdout interno (los 30 `TC`) es de autoría propia y comparte procedencia con la
rúbrica de criterios → validar solo con él es circular. Se construyó un set de 14
**casos testigo** etiquetados con un marco INDEPENDIENTE: EU AI Act (Art. 5
prohibido; Anexo III alto riesgo) anclado a reguladores AR (BCRA, ENACOM, AAIP/Ley
25.326, SSN). Regla de mapeo graduada por impacto para la frontera Rojo/Amarillo de
"alto riesgo de dominio + revisión humana" (Rojo si financiero/sensible/esencial/
masivo; Amarillo si acotado y reversible). Resultado del programa base (sin GEPA):

| Modelo | Holdout interno | **Testigo externo** |
|---|---|---|
| gpt-4.1-mini | 76,7% (el mejor) | **71,4%** (10/14) |
| gpt-5-mini | 62,7% | **92,9%** (13/14) |

Hallazgos que NO aparecían internamente:
1. **Reversal in/out-of-distribution.** gpt-4.1-mini, el mejor en el holdout, es el
   **peor** en casos externos; gpt-5-mini se da vuelta. El holdout interno
   **sobreestimaba** al modelo chico. En producción las entradas son novedosas → la
   métrica relevante es la externa, donde el reasoning model generaliza mejor.
2. **Error externo dominante: Rojo->Amarillo** (gpt-4.1-mini sub-escala crédito,
   seguros con datos de salud y beneficios esenciales). **Causa real (corregida
   2026-06-16, ver veredicto):** NO es un gap de dataset por "dominio regulado". Es
   que el prompt no implementa el conteo del Marco y, sobre todo, la **P3 tiene el
   default invertido**: cuando la ficha no menciona proveedor, el modelo responde
   P3=No (homologado), pierde un "sí" y el caso baja de 4 a 3 síes -> Rojo se vuelve
   Amarillo. Reproducido a mano sobre W-06/W-08 (4 síes con P3 default Sí = Rojo).
3. **Los 5 Negro (incl. prohibidos Art. 5) perfectos en ambos** → el Negro->Rojo del
   holdout interno es sobre casos internos sutiles, no una ceguera general al tope.
4. **Gap de SPEC (reformulado 2026-06-16):** era cierto que la regla del Marco no
   estaba en el prompt (se optó por inferirla). Como inferirla no funciona, la deuda
   D-013 pasa a ser **implementar la regla explícita del Marco** (conteo de las 5
   preguntas + default de P3 + regla de Negro) vía la arquitectura determinística.

Lección transversal: **el holdout in-distribution puede mentir.** Un set testigo
etiquetado con un marco externo es barato (14 casos, una llamada LLM c/u) y expone
gaps de generalización y de spec invisibles internamente — y puede invertir el
ranking de modelos.

**VEREDICTO (2026-06-16): la causa raíz no era la del diagnóstico inicial.** Al
contrastar con la regla canónica del Marco (Fast Gate de 5 preguntas Sí/No; contar
los síes: 0-1 Verde / 2-3 Amarillo / 4-5 Rojo; Negro = P5=Sí + alto impacto):
- El diagnóstico "gap de dataset por dominio regulado" (Hallazgo 2) era **erróneo**.
  El witness está bien etiquetado y es consistente con el conteo.
- La causa real es el **prompt**: (i) pide *deducir* el color en vez de **contar**
  P1..P5 y aplicar umbrales, y (ii) la **P3** ("¿usa herramientas/proveedores fuera
  del catálogo aprobado?") tiene el **default invertido** — sin dato de homologación
  el modelo asume P3=No y pierde un "sí", bajando Rojo (4) a Amarillo (3). Default
  correcto: intent nuevo -> se propondrá homologado (P3=No); sistema ya implementado
  -> probablemente no (P3=Sí).
- El camino "que el sistema infiera la regla de los casos" (decisión de diseño
  registrada arriba) **no se verifica en la práctica**.
- **Rumbo adoptado: arquitectura determinística (A).** El LLM responde solo P1..P5
  (Sí/No) + un juicio de "alto impacto"; una función pura cuenta y deriva el color.
  Convierte la tarea en 5 binarios + cálculo fijo (auditable, fiel al Marco). Plan en
  `historial/sdd.md` (D-013) y `specs/SPEC-102-flujo-intents.md`.

**Ampliar el VAL no destraba GEPA si los casos nuevos no son tan difíciles como el
TEST (2026-06-18, arquitectura determinística).** Tras confirmar que con VAL chico
(22) GEPA elige el baseline 3/3 (cuello = señal en VAL, no budget), se ejecutó la
palanca pendiente: **VAL 22 -> 46** con 24 casos borde concentrados en el cuello
(Rojo<->Negro por `alto_impacto`, transiciones de conteo 1<->2 / 3<->4, colinealidad
rota alto=Sí con P5=No). Probado a N=3 con **dos** modelos (TEST fijo de 30, métrica
color+alto_impacto):

| Task / Reflection | Baseline VAL | Opt VAL (Opt-Base) | Robustez TEST | gap VAL-TEST | veredicto |
|---|---|---|---|---|---|
| gpt-5-mini / gpt-5 | 92,8% | 89,5% (**-3,3**) | 79,4% | +10,1 | RUIDO [SOBREAJUSTE] [TECHO] |
| gpt-4.1-mini / gpt-4o | 89,5% | 90,9% (**+1,5**) | 77,2% | +13,7 | RUIDO [SOBREAJUSTE] [ESTABILIZA] |

Lecciones:
- **"VAL más grande" no es "VAL con más señal".** El VAL quedó en techo (89-93%) con
  AMBOS modelos: los casos son borde *conceptualmente* pero el LLM los resuelve. Lo
  que le da gradiente a GEPA no es el tamaño ni la dificultad nominal, sino que el VAL
  tenga la **misma dificultad/distribución que el TEST** — casos donde el modelo
  *realmente* falla, no casos borde sintéticos limpios.
- **Diagnóstico barato antes de curar VAL: comparar baseline VAL vs baseline TEST.**
  Un gap grande (aquí +10 a +20 pp) señala que el VAL no representa el TEST → ampliarlo
  con más de lo mismo no ayudará. El error residual del TEST (originales `TC`, más
  diversos) es irreducible por prompt-tuning sobre un VAL no representativo.
- **GEPA puede SUBIR en VAL y EMPEORAR en TEST.** Con gpt-4.1-mini el optimizado superó
  al baseline en VAL (+1,5) pero el gap VAL-TEST fue +13,7: medir SIEMPRE robustez en
  TEST, nunca decidir por el score de VAL (refuerza la lección de VAL chico de arriba).
- **Interacción modelo×señal:** el modelo más débil (gpt-4.1-mini) da algo de gradiente
  *aparente* (GEPA se mueve en VAL) pero generaliza peor; el fuerte (gpt-5-mini) ni se
  mueve. Más gradiente aparente != mejor generalización. Único efecto positivo del VAL
  mayor: `ESTABILIZA` (baja la varianza entre seeds, rango robustez 15,5 -> 6,7 con gpt-4).
- Cierre: **GEPA no aporta en fast_gate; el mejor sistema sigue siendo baseline sin
  GEPA**, ahora confirmado a N=3 con VAL ampliado y dos modelos (cierra D-015d). El
  dataset ampliado se conserva como banco de medición (más resolución: cada error pesa
  2,2 pp en vez de 4,5).

**Un VAL CALIBRADO al diagnóstico del TEST tampoco destraba GEPA (2026-06-19, D-017).**
D-015d dejó la hipótesis: si el VAL se siembra con casos *de la dificultad real del TEST*
(donde el modelo falla), GEPA tendría gradiente. Se ejecutó el ciclo completo:
1. **Diagnóstico por caso** (`diagnose_rule_baseline.py`, nuevo): baseline gpt-4.1-mini
   sobre TEST por caso reveló el gap VAL-TEST en **+22,6 pp** (VAL 85,9% color vs TEST
   63,3%) y, lo valioso, la causa por juicio: el modelo **subcuenta p2** ("influye en la
   decisión" cuando un humano produce el insumo pero el sistema *influye*), **p5**
   (supervisión sólo posterior la lee como revisión por caso) y **alto_impacto**
   (sobre/sub-escala en acotado+reversible vs escala/denegación).
2. **VAL representativo:** 14 casos nuevos (`VAR-FG-T01..T14`) calibrados a esas 5
   confusiones, con **textura rica** (métricas numéricas, sponsor nombrado, múltiples
   restricciones, escala concreta) y **fichas neutrales** — error de autoría corregido:
   una primera versión filtraba el juicio en el campo `supuesto_riesgo` ("alto_impacto=Sí,
   criterio a") y el modelo acertaba sin esfuerzo. Las fichas finales describen sólo el
   escenario de negocio; el modelo debe *inferir* p1..p5/alto.
3. **Gate:** el VAL nuevo bajó el gap de color a **+14,1 pp** (VAL 80,8% vs TEST 66,7%),
   densidad de error 14% -> 19%, fallando por las MISMAS causas que el TEST. No cerró
   <5 pp: el residuo es la confusión **Rojo->Negro** (alto sobre-escalado), difícil de
   fabricar de forma confiable (mis casos Rojo el modelo los SUB-escala, no los sobre).
4. **GEPA N=3, dos modelos** (gpt-5/gpt-5-mini retirados del endpoint; nuevos gpt-5.4*):

  | Task / Reflection | Baseline VAL | Opt VAL (Opt-Base) | Robustez TEST | gap VAL-TEST | veredicto |
  |---|---|---|---|---|---|
  | gpt-4.1-mini / gpt-4o | 88,6% | 87,2% (**-1,4**) | 80,0% [75..83,3] | +7,2 | RUIDO [SOBREAJUSTE] [TECHO] [ESTABILIZA] |
  | gpt-5.4-mini / gpt-5.4 | 87,5% | 85,0% (**-2,5**) | 77,8% [73,3..80] | +7,2 | SIN REF [SOBREAJUSTE] [TECHO] |

Lecciones (refinan y NO contradicen D-015d):
- **Hacer el VAL representativo en el OBJETIVO no basta si la MÉTRICA promedia el
  objetivo con un campo saturado.** Calibré el VAL en *color* (gap +14 pp logrado), pero
  GEPA optimiza la métrica **combinada `alto_impacto + clasificacion`**, y `alto_impacto`
  se acierta ~90% -> el baseline COMBINADO sigue en techo (87-89%) y diluye el cuello del
  color. **El cuello debe estar en la métrica que GEPA ve, no sólo en una proyección de
  ella.** Palanca futura: métrica sólo-color (trasladaría el cuello a GEPA), con el
  trade-off de perder presión sobre `alto_impacto` (ver D-013, donde sólo-objetivo dio
  ruido). Línea abierta en D-017.
- **El modelo más nuevo/potente no cambió el techo:** gpt-5.4-mini (más capaz) NO superó
  a gpt-4.1-mini en robustez TEST (77,8% vs 80,0%; rangos solapan). El techo es del
  ENFOQUE (rule_derived end-to-end + few-shot sobre un cuello subjetivo de alto_impacto),
  no del modelo. Coherente con la sección 8: si el baseline está saturado, GEPA y "subir
  de modelo" no mueven la aguja.
- **GEPA sobreajusta el VAL en AMBOS modelos** (Opt-Base -1,4 y -2,5; gap val-test +7,2
  idéntico): aun con el VAL más representativo logrado, el optimizador baja el val (no
  hay gradiente real) y el gap a TEST persiste. Refuerza "medir robustez en TEST, nunca
  el score de VAL".
- **Único efecto positivo, otra vez `ESTABILIZA`:** con gpt-4.1-mini el rango de robustez
  cayó 15,5 -> 8,3 vs la referencia previa — el VAL representativo reduce la varianza
  entre seeds aunque no suba la media. Es lo máximo que aporta curar el VAL acá.
- Cierre definitivo de la línea de investigación (D-015d + D-017): **en fast_gate, ni
  ampliar, ni curar al diagnóstico, ni cambiar de modelo destraba GEPA; el mejor sistema
  es baseline sin GEPA.** El cuello es estructural: `alto_impacto` es un juicio subjetivo
  con techo de modelo y, además, satura la métrica combinada tapando el gradiente.

**La 4a palanca — la dieta de few-shot — importa pero es MODEL-DEPENDIENTE (2026-06-19).**
Quedaba probar la composición del few-shot. Hallazgo de partida: `LabeledFewShot(k=8)`
usa `random.Random(0)` (seed **fijo**) → los 8 demos son deterministas y resultaron una
**dieta sesgada** (4 Negro / 1 Rojo / 1 Amarillo / **0 Rojo-acotado**): el modelo nunca
veía un demo de las distinciones que falla. Se implementó `few_shot_ids` (pinar demos por
`case_id`) y se curó un set balanceado 2/2/2/2 que cubre las distinciones (incl. 2 demos
enseñantes nuevos: Amarillo p2-sutil y p5-posterior). Resultado (color test, repeats=3):

| Task model | Sampleado | Fijo curado | Δ |
|---|---|---|---|
| gpt-5.4-mini | 81,1% | 82,2% | +1,1 (ruido; estabiliza 5 vs 8 inestables) |
| gpt-4.1-mini | 77,8% | 70,0% | **−7,8** (el modelo débil EMPEORA) |

- **No hay set de demos universalmente mejor.** El set balanceado con demos de **borde**
  (p2-sutil, p5-posterior) ayuda apenas al modelo capaz (+1,1, ruido) pero **perjudica al
  modelo débil** (−7,8): confirma y refina la regla de las secciones 8 y 11 — *los modelos
  chicos generalizan mejor con demos prototípicos (centro de banda); los de borde los
  confunden* (con gpt-4.1-mini subieron Amarillo→Verde a 9 y Rojo→Negro a 8). Lo contrario
  para modelos capaces.
- **`few_shot_ids` se conserva como feature** (reproducibilidad + control de cobertura de
  clases/distinciones), pero curar demos no es una palanca de mejora robusta acá.
- **El cuello irreducible es `alto_impacto`** (juicio subjetivo, confusión Negro↔Rojo):
  ningún few-shot lo cierra porque no es un problema de conteo sino de criterio con techo
  de modelo. Cierra el ciclo de las 4 palancas (VAL, GEPA, modelo, demos): **el techo
  ~82% de fast_gate es estructural.**

**Atacar `alto_impacto` con la descripción es de SUMA CERO (2026-06-19).** Diagnóstico
aislado del campo (`diagnose_rule_baseline.py` extendido) sobre los casos P5=Sí (donde
decide Negro vs Rojo), gpt-5.4-mini N=3: **87,2%** (34/39), con error **asimétrico**:
4 sub-escala (alto sí→no, Negro→Rojo) vs 1 sobre-escala. El dump del razonamiento mostró
la causa: el modelo aplica **de más el filtro de acotamiento** (acotado+reversible → No)
y no respeta su excepción (escala ≥100k, corte/denegación, irreversibilidad **dominan**).
Es un error de **precedencia**, no de hecho. Intervención: reescribir la descripción
invirtiendo la lógica (overrides primero, "Sí aunque sea acotado/reversible", con
ejemplos de los casos que fallaban). Resultado: `alto_impacto` **bajó a 71,8%** y el
error se **invirtió** (sobre-escala 10, antes 1) — color test 88,9% → 76,7%. Mover el
énfasis solo traslada el error de un lado al otro: el patrón **suma cero** de email_urgency
(§2). **Lección: un juicio de precedencia entre criterios no se calibra por prompt;** la
palanca que queda es **descomponerlo** (sub-hechos objetivos + una función que aplique la
precedencia — el patrón `rule_derived` un nivel más profundo). Descripción revertida.

**Contraste que cierra el diagnóstico: el techo de fast_gate es de la TAREA, no del
modelo (benchmark gpt-5.4, 2026-06-19).** Con el MISMO gpt-5.4-mini, GEPA N=3 sobre tres
casos de referencia (leaderboard refrescado tras el retiro de gpt-5/gpt-5-mini):

| Caso | Baseline | Optimizado | Robustez | GEPA aporta |
|---|---|---|---|---|
| `cv_extraction_v3` (verdad objetiva) | 49,8% | 98,7% | **97,8%** | **+48 pp** |
| `email_urgency` (subjetivo) | 63,3% | 70,0% | 73,3% [60..100] | +10 media, varianza enorme |
| `cv_triage_v2` | 97,9% | 91,7% | 93,8% | no (baseline saturado) |
| `fast_gate` (alto_impacto subjetivo) | ~88% | ~87% | ~82% | no (techo) |

El mismo modelo que sube extracción **+48 pp** no mueve fast_gate: la diferencia es la
**naturaleza de la tarea** (verdad objetiva verificable vs juicio subjetivo de
precedencia), exactamente como predice la sección 8 y [[gpt5mini_clasificacion_subjetiva]].
Confirma que invertir en fast_gate vía prompt/GEPA/modelo no tiene retorno; la única
palanca con sentido es data-centric / arquitectónica (descomponer el juicio).

**Descomponer `alto_impacto` lo hace AUDITABLE pero NO rompe el techo (2026-06-20, D-015a).**
Se ejecutó la única palanca que quedaba (la que anticipa la lección de "suma cero"):
sacar la **precedencia** del prompt y meterla en código, un nivel más profundo que D-013.
Arquitectura `rule_derived_alto`: el LLM responde 8 **sub-hechos objetivos** (acotado,
reversible, escala_masiva, naturaleza_restrictiva, decision_financiera,
irreversible_sin_intervencion, exposicion_regulatoria, profiling) y `derive_alto_impacto`
aplica la precedencia del Marco; luego `derive_color` deriva el color. Dos derivaciones
puras en cadena.
- **Pilot go/no-go (zero-shot, gpt-5.4-mini, N=3 sobre TEST P5=Sí):** alto_impacto derivado
  **79,5%** (31/39) vs baseline directo few-shot 87,2%. El diagnóstico por-caso fue lo
  valioso: **los errores son SUB-HECHOS mal marcados, no la precedencia.** El modelo marca
  `reversible=Sí` en un pricing que no es reversible por transacción, y
  `exposicion_regulatoria=Sí` en un mero reporte interno. Donde los sub-hechos salen bien,
  la regla deriva bien. La precedencia (el código) funciona; el cuello se trasladó a la
  calidad de los sub-hechos objetivos.
- **Baseline few-shot vs few-shot (N=3 sobre TEST):** color **83,3%** (75/90), alto_impacto
  82,1%. Comparable al `rule_derived` directo (81-82% con gpt-5.4-mini): **no-inferior,
  dentro del ruido (±3-5 pp).** El few-shot curado (11 demos que cubren acotado+reversible
  → No aunque financiera; escala/profiling/restrictiva → Sí) calibró parcialmente los
  sub-hechos, pero introdujo algún error nuevo de p2/p4 → el techo no se mueve.
- **Lección.** Descomponer un juicio de precedencia en sub-hechos objetivos + función pura
  **convierte un juicio opaco en uno determinista y AUDITABLE** (el color sale de 8 hechos
  trazables, no de un salto), y es **no-inferior** en accuracy. Pero **no rompe un techo
  estructural de la TAREA**: el juicio subjetivo se desplaza del "todo" (alto_impacto) a las
  "partes" (qué sub-hechos son ciertos), y las partes ambiguas (¿"reversible"? ¿"regulatorio"?)
  siguen teniendo techo de modelo. **La descomposición compra trazabilidad, no precisión.**
  Es la arquitectura recomendada cuando se requiere auditar el juicio de alto impacto; no es
  la palanca que sube el número (no existe por esta vía — cierra la línea de alto_impacto y
  el ciclo de las 4+1 palancas: VAL, GEPA, modelo, demos, descomposición).
- Nota operativa: el regex de detección de reasoning models (`shared/llm/config.py`) no
  cubría `gpt-5.4`(-mini) — el `.` del minor no matcheaba el patrón `gpt-5(?:-.*)?`, así que
  no forzaba `temperature=1.0` y litellm rechazaba la corrida. Corregido a `gpt-5(?:[.-].*)?`.

**El few-shot libre NO supera al curado, ni siquiera con anotación completa (2026-06-20,
D-015).** Se completaron los 8 sub-hechos en las 100 filas train+val (antes 11/100), lo que
era condición necesaria para PROBAR el muestreo libre (`LabeledFewShot k=10` sobre todo el
train) frente a los 11 demos fijos. Medido en dos niveles, ambos N=3:
- **Baseline (sin GEPA):** color TEST **idéntico 85,6%** (libre y fijo) — el techo no depende
  de la dieta de demos. Pero el libre es **peor en `alto_impacto`** (82,1% vs 89,7% fijos):
  el sample aleatorio no fija las distinciones de escala/precedencia que los demos curados
  cubren a propósito, y aparecen más confusiones Rojo↔Negro (over/under-escala).
- **GEPA (`reflexio_declarativa`, 3+3 runs externos):** delta opt-base **negativo en ambos**
  (fijo −1,4; libre −1,7 pp en val); `prompt_changed=no` en 5/6 runs (el único que cambió
  empeoró). Test held-out (media): fijo 84,4% > libre 81,7%.
- **Lección.** Anotar todo el dataset **habilita** una palanca (sampleo libre / GEPA sobre
  sub-hechos) pero **no la hace funcionar**: confirma el patrón [[gpt5mini_clasificacion_subjetiva]]
  y D-017 — la dieta aleatoria es model-dependent y algo inferior en la distinción del
  cuello. Los **demos curados fijos siguen siendo la mejor config**, y GEPA no mueve el techo
  (consistente con D-015d/D-017). Cierra las 5 palancas (VAL, GEPA, modelo, demos libres,
  descomposición): ninguna rompe el techo estructural de la tarea.
- Hallazgo de gold (insumo D-015c): `alto_impacto` está marcado INCONSISTENTE entre casos
  advisory casi idénticos — `VAR-FG-R02` (alto=No) vs `VAR-FG-R15`/`R19` (alto=Sí), scoring
  financiero con humano que aprueba cada caso. El criterio objetivo de sub-hechos no los
  distingue; curar este gold es lo que resta de la línea alto_impacto.

### Archivos relacionados

- Descomposición de alto_impacto (D-015a): `dspy_gepa_poc/flujo_intents/fast_gate_rule.py` (`derive_alto_impacto`), `dspy_gepa_poc/dynamic_factory.py` (`create_rule_derived_alto_impacto_module`), config `dspy_gepa_poc/configs/flujo_intents_fast_gate_descompuesto_v1.yaml`, demos curados `_FG_SUBHECHOS` en `make_variations.py`, modo `--pilot` en `diagnose_rule_baseline.py`
- Few-shot libre vs fijo (D-015, anotación 100/100): config `dspy_gepa_poc/configs/flujo_intents_fast_gate_descompuesto_fewshot_v1.yaml` (`few_shot_count: 10`), `_FG_SUBHECHOS` completo en `make_variations.py`

- Config (prompt pilot, sin GEPA en producción): `dspy_gepa_poc/configs/flujo_intents_fast_gate_fewshot_rico_prompt_v1.yaml`
- Dataset y generador: `dspy_gepa_poc/datasets/flujo_intents_fast_gate.csv`, `dspy_gepa_poc/flujo_intents/make_variations.py`
- Set testigo externo (AI Act + AR) y su builder: `dspy_gepa_poc/datasets/flujo_intents_fast_gate_witness.csv`, `dspy_gepa_poc/scripts/build_witness.py`
- Scripts: `dspy_gepa_poc/scripts/baseline_only.py` (eval sin GEPA, N seeds), `dspy_gepa_poc/scripts/per_field_accuracy.py` (matriz de confusión), `dspy_gepa_poc/scripts/witness_eval.py` (eval testigo fuera de distribución), `dspy_gepa_poc/scripts/diagnose_rule_baseline.py` (diagnóstico por-caso del baseline rule_derived: esperado vs obtenido + juicios p1..p5/alto_impacto, D-017)
- VAL representativo (D-017): casos `VAR-FG-T01..T14` en `make_variations.py` (fichas neutrales + textura rica calibradas a las confusiones del TEST)
- Few-shot fijos (D-017): mecanismo `few_shot_ids` (`config_schema.py` + `reflexio_declarativa.py`), demos enseñantes `VAR-FG-D01/D02`, config `flujo_intents_fast_gate_rule_fixfs_v1.yaml`
- Registro de fases: `historial/sdd.md` (2026-06-15/16, Hallazgo 5 y validación externa)

## 13. Tests contra la spec, no contra el codigo (SPEC-104, 2026-11-23)

- **Hallazgo.** Al introducir el clasificador de fallas de SPEC-104 (2a), 152
  tests fallaron: las respuestas de LLM simuladas con `MagicMock` tienen
  `message.refusal` truthy y `finish_reason` arbitrario, asi que el clasificador
  las trataba como `filtro_salida`. Los tests pasaban antes solo porque el codigo
  viejo no miraba esos campos.
- **Tentacion descartada.** Endurecer el clasificador (`isinstance(refusal, str)`)
  no cambiaba nada con respuestas reales: solo adaptaba el codigo a mocks
  irreales.
- **Leccion.** Los dobles de prueba replican la dependencia real (helper de
  respuestas `litellm.ModelResponse` en `tests/conftest.py`) y los tests fijan el
  comportamiento que pide la spec. Regla normativa en `docs/CONTRIBUTING.md`
  (Convenciones del proyecto).

## 14. Los defaults de la libreria son parte del experimento (D-018 b2, 2026-11-25)

- **Hallazgo.** Al subir de dspy 3.2.1 a 3.4.1, `dspy.GEPA` cambio en silencio
  el prompt de reflexion por defecto: dejo la plantilla de GEPA (instruccion en
  un bloque de triple backtick) y paso a un `InstructionProposer` propio,
  experimental, que pide JSON con otro texto. Solo se vio porque el guard de
  formato de SPEC-104 abortaba cada propuesta; con un formato compatible la
  regresion de scores se habria atribuido al motor o al ruido. GEPA 0.1.4,
  ademas, empezo a reintentar la reflexion fallida (doble costo y doble conteo).
- **Leccion.** En un laboratorio de optimizacion, el prompt de reflexion es una
  variable del experimento, no un detalle de la libreria. Lo que define la
  optimizacion (prompt de reflexion, extraccion, deteccion de formato) tiene que
  ser del repo, versionado (`REFLECTION_PROMPT_ID`) y conectado por API publica
  (`instruction_proposer` / `custom_candidate_proposer`), con un golden contra
  la version historica. Adoptar un default nuevo de la libreria es un
  experimento con N seeds, no un efecto colateral de un upgrade. Detalle en
  SPEC-105 (FR-010, FR-011, SC-007).
- **Se repitio en dspy 3.5.0 (D-018 b3).** El adapter por defecto paso de
  `ChatAdapter` a `XMLAdapter`: otro formato del prompt de la tarea, sin aviso.
  Mismo remedio: el repo fija `ChatAdapter` (`configure_dspy`, SPEC-105 FR-012)
  y un golden contra dspy 3.4.1 verifica los mensajes de la tarea (SC-008).
  Y otra vez en el mismo upgrade: `ChainOfThought` paso el campo `reasoning` de
  `str` a `dspy.Reasoning`, que con un modelo con reasoning (gpt-5.x) quita el
  campo del prompt y pide razonamiento nativo. El golden solo cubria `Predict`
  con un modelo sin reasoning y no lo vio; lo mostro la primera corrida real de
  la regresion (D-018 c2). Remedio: `chain_of_thought` fija `str` y el golden
  cubre CoT con y sin reasoning. Un golden de prompt tiene que cubrir los
  predictores y las familias de modelo que el repo usa de verdad. En el
  intento siguiente aparecio otro hueco del mismo tipo: el golden comparaba los
  mensajes pero no el `response_format`, y la forma canonica de lm15 llegaba a
  Azure sin `json_schema` (400, abortado como `configuracion`). El golden tiene
  que cubrir todo lo que sale hacia el proveedor, no solo los mensajes, y antes
  de un lote pago conviene un smoke real de una llamada por adapter.
  En el mismo upgrade, una premisa leida en el codigo ("las excepciones de un
  engine propio pasan sin convertir") resulto falsa al instalar: dspy disfraza
  como `LMUnexpectedError` todo lo que no sea `dspy.LMError`. Leer el wheel no
  alcanza; la premisa se verifica con un test de contrato contra la version
  instalada (`tests/test_dspy_engine.py::TestDspyEngineContract`).
- **Tambien cambian las dependencias, no solo la API (2026-11-26).** dspy 3.5.0
  movio `tenacity` a un extra. El `.venv` local la conservaba de dspy 3.2.1 y el
  pipeline local paso; el CI, que instala desde cero, fallo al importar los
  tests. Leccion: el entorno local no es el del CI despues de un upgrade. El
  remedio es un chequeo, no una costumbre: `shared/utils/check_env_deps.py`
  corre primero en `ci_local.sh` y en el CI y falla ante huerfanos, pins
  desalineados e imports no declarados (`docs/DEVELOPMENT.md`).

## 12. Auditoria de artefactos, conciliacion y hallazgos operativos (2026-11-28)

Auditoria completa sobre `dspy_gepa_poc/results/`, `gepa_standalone/results/` y `shared/analysis/output/` tras las corridas del `2026-11-27` (51 completadas: 7 DSPy + 44 GEPA standalone; y 2 abortadas en DSPy).

### Criterios de conciliacion (que se conserva sin modificar)

- **Corridas abortadas con `run.json` sin fila en CSV (SPEC-104 FR-008):** los directorios de corrida que contienen solo `run.json` y `status="aborted"` (incluidos `flujo_intents_fast_gate_rule_v1_20261127_182345` y `..._185240` por `RateLimitError`, `$0,173586` en total) constituyen el registro oficial de fallas y consumo; MUST conservarse en `results/runs/` aunque no figuren en `metricas_optimizacion.csv`.
- **Registros historicos previos al esquema actual:** se conservan sin alterar (a) las 235 filas historicas sin `Run Directory` en `gepa_standalone` (`2025-12-22` a `2026-01-12`, ya conciliadas en `docs/analisis/METADATA_REPRODUCIBILIDAD.md`), (b) las 12 carpetas de `2026-05-14`/`2026-05-17` compartidas por filas de `dspy_gepa_poc` con `Run ID` unico, (c) los `.meta.json` antiguos nombrados por `case.title` en `dspy_gepa_poc`, y (d) las 18 filas del `2026-06-02` en `gepa_standalone` con diferencia de ~$0,01 frente a `run.json`.
- **Diferencia entre `candidates.json` y `Optimizado Score` en `dspy_gepa_poc`:** en corridas con `temperature > 0`, `cache: false` y `eval_repeats: 1` (p. ej. el `2026-11-27`: `3182b393` con `83,33%` en `candidates.json` vs `75,00%` en CSV/`run.json`, y `b76d2a02` con `97,33%` vs `94,67%`), la diferencia no es desincronizacion de artefactos: `dspy_gepa_poc/reflexio_declarativa.py` guarda `candidates.json` desde `GEPA.compile()` y luego re-evalua el programa optimizado sobre `valset` en el Step 7 para poblar `run.json` (`paired_delta`) y el CSV.

### Hallazgos operativos a corregir

1. **Tests de analisis pisan el leaderboard real (`tests/test_shared_analysis.py`):**
   - **Sintoma:** `shared/analysis/output/leaderboard.md` y `leaderboard.csv` aparecen con solo 2 casos de fixture (`CV Extraction` y `Email Urgency` con `gpt-4o`) fechados al momento de correr `pytest` / `./shared/utils/ci_local.sh` (`2026-11-27 18:11:17`).
   - **Causa:** `tests/test_shared_analysis.py` (lineas 736, 758, 769) invoca `leaderboard.run(csv_path=..., graphs=False)` sin aislar el directorio de salida, sobrescribiendo la salida real de `./analyze leaderboard`.
   - **Estado (2026-11-28, cierre de D-034):** corregido. `leaderboard.run()` acepta `output_dir` opcional y los tests aislan la salida con `tmp_path` (con test de regresion que prohibe llamar a `get_output_dir`).
2. **Carpetas vacias en fallas tempranas de `dspy_gepa_poc`:**
   - **Sintoma:** 19 directorios completamente vacios acumulados en `dspy_gepa_poc/results/runs/` (mayo, junio y `2026-11-25`) cuando un run falla antes de escribir `run.json` (o al instanciar `ReflexioDeclarativa` desde `baseline_only.py`/`diagnose_rule_baseline.py`). Limpiados el `2026-11-28`.
   - **Estado (2026-11-28, cierre de D-034):** corregido. `BasePaths.run_dir` acepta `create: bool = True`; `ReflexioDeclarativa.__init__` usa `create=False`, crea `results_dir` de forma perezosa al persistir artefactos (`save_results`, `_save_candidates`, `_save_predictions`, `MetadataManager.create_run`) y limpia el directorio si quedara vacio ante una excepcion en `run()`.
3. **`dataset_path` antiguo en `.meta.json` de `gepa_standalone`:**
   - **Sintoma:** experimentos activos (`cv_extraction_v3.meta.json`, `cv_profile_v3.meta.json`, `rag_optimization.meta.json`, etc.) conservan rutas Linux (`/datum1/Descargas/Claudio/reflexio/...`) de su creacion original porque `MetadataManager.ensure_experiment()` no refresca `dataset_path` en re-ejecuciones.
   - **Estado (2026-11-28, cierre de D-034):** corregido. `MetadataManager.ensure_experiment()` actualiza `dataset_path` en cada re-ejecucion preservando `created_at` y `total_runs`.
4. **Bloqueo por tasa en `flujo_intents_fast_gate_rule_v1` (`2026-11-27`):**
   - Dos ejecuciones consecutivas en `dspy_gepa_poc` (`18:25` y `18:55`, `azure/gpt-4.1-mini`, `few_shot_count=8`) abortaron por `RateLimitError` al superar el umbral `0.1` (`9/81` y `17/166` intentos). Se atiende mediante `specs/SPEC-115-limite-de-tasa-proveedor.md`.

## 15. Un dato vacio no da error: da un score creible (RAG, 2026-12-16)

El caso RAG midio durante meses a modelos sin contexto y a un juez sin respuesta
ideal (`D-045`, `historial/sdd.md`), con scores de 40 a 98% que parecian razonables.

- `example.get("campo", "")` oculta un desajuste de formato entre modulos. En un
  adapter, un campo requerido ausente MUST fallar antes de llamar al modelo.
- Los tests del adapter armaban ejemplos a mano con una forma que el loader no
  produce. Cada adapter SHOULD tener un test que parta del loader y del dataset reales.
- Conviene leer los prompts que escribe el profesor: describen los datos que
  realmente recibio. Ahi aparecio este error.
