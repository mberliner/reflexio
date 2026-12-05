"""
Shared modules for Reflexio Dicta project.

SPEC-125 FR-018: LiteLLM usa el mapa de modelos que trae la version fijada, sin
descargar el remoto al importar (con red, las capacidades de un modelo posterior
a la libreria cambiarian segun haya red o no). Se fija aca, antes de que
cualquier modulo de `shared/` importe `litellm`, y pisa un valor del entorno.
"""

import os

os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
