#!/usr/bin/env bash
#
# Helper compartido por los runners por lotes (run_dspy_total.sh y
# run_demos_gepa.sh): codigo de salida del limite del proveedor y pausa entre
# pruebas (SPEC-115 FR-012, SC-010). SSOT de la logica comun a ambos.
#
# Uso (desde un runner, con REPO_ROOT definido):
#   source "$REPO_ROOT/shared/utils/batch_control.sh"
#   batch_cooldown_require                 # valida BATCH_COOLDOWN (exit 1 si no)
#   batch_cooldown_pause "$current_test"   # al inicio de cada prueba
#
# Variables:
#   BATCH_COOLDOWN=N   segundos (entero >= 0, default 0) de pausa entre pruebas
#                      consecutivas: no antes de la primera, no tras la ultima ni
#                      tras una detencion.
#
# EXIT_RATE_LIMIT MUST ser igual a shared.llm.failures.EXIT_RATE_LIMIT (una cifra
# en dos lenguajes; lo fija tests/test_batch_runners.py).

EXIT_RATE_LIMIT=75

# Valida BATCH_COOLDOWN con una expresion regular (no aritmetica: '08' no es
# octal) y lo normaliza al default 0. Valor invalido -> [ERROR] y exit 1.
batch_cooldown_require() {
    BATCH_COOLDOWN="${BATCH_COOLDOWN:-0}"
    if ! [[ "$BATCH_COOLDOWN" =~ ^[0-9]+$ ]]; then
        echo "" >&2
        echo "[ERROR] BATCH_COOLDOWN invalido: '$BATCH_COOLDOWN'" >&2
        echo "        Debe ser un entero >= 0 (segundos de pausa entre pruebas)." >&2
        echo "" >&2
        exit 1
    fi
    export BATCH_COOLDOWN
}

# Pausa BATCH_COOLDOWN s solo si la prueba actual no es la primera y N > 0.
# Se llama al inicio de cada prueba, asi no hay pausa antes de la primera, tras
# la ultima ni tras una detencion. 'sleep' es un comando externo.
batch_cooldown_pause() {
    local current_test="$1"
    if [ "$current_test" -gt 1 ] && [ "$BATCH_COOLDOWN" -gt 0 ]; then
        echo ""
        echo ">>> Pausa BATCH_COOLDOWN=$BATCH_COOLDOWN s"
        sleep "$BATCH_COOLDOWN"
    fi
}
