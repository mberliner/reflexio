"""Tests de los runners por lotes ante el limite del proveedor (SPEC-115 FR-012, SC-010).

Sin LLM, sin red y sin dormir: cada runner se copia a un repo temporal con un
``.venv/bin/python`` falso (devuelve el k-esimo codigo de ``FAKE_EXIT_CODES`` y
registra la llamada) y un ``sleep`` falso al frente del ``PATH`` (registra el
argumento). El camino ``winpty`` (stdout en terminal) no se prueba: sin tty.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

from shared.llm.failures import EXIT_RATE_LIMIT

REPO = Path(__file__).resolve().parent.parent

RUNNERS = {
    "dspy": ("dspy_gepa_poc/run_dspy_total.sh", "dspy_gepa_poc/configs"),
    "gepa": ("gepa_standalone/run_demos_gepa.sh", "gepa_standalone/experiments/configs"),
}

_FAKE_PYTHON = """#!/bin/bash
n=$(cat "$FAKE_DIR/py_count" 2>/dev/null || echo 0)
n=$((n + 1))
echo "$n" > "$FAKE_DIR/py_count"
echo "$*" >> "$FAKE_DIR/py_calls"
IFS=',' read -r -a codes <<< "${FAKE_EXIT_CODES:-0}"
code="${codes[$((n - 1))]:-0}"
exit "$code"
"""

_FAKE_SLEEP = """#!/bin/bash
echo "$1" >> "$FAKE_DIR/sleeps"
exit 0
"""


def _find_bash():
    """Bash real, excluyendo el lanzador de WSL (System32)."""
    found = shutil.which("bash")
    if found is None or "system32" in found.lower():
        return None
    return found


BASH = _find_bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash no disponible")


def _write_exec(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _build_repo(tmp_path: Path, runner_key: str):
    runner_rel, configs_rel = RUNNERS[runner_key]
    root = tmp_path / "repo"
    runner = root / runner_rel
    runner.parent.mkdir(parents=True)
    shutil.copy(REPO / runner_rel, runner)
    for helper in ("keep_awake.sh", "python_env.sh", "batch_control.sh"):
        src = REPO / "shared/utils" / helper
        if src.exists():
            dst = root / "shared/utils" / helper
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
    configs = root / configs_rel
    configs.mkdir(parents=True)
    for name in ("a", "b", "c"):
        (configs / f"{name}.yaml").write_text("{}\n")
    _write_exec(root / ".venv/bin/python", _FAKE_PYTHON)
    fake_dir = tmp_path / "fake"
    fake_dir.mkdir()
    bindir = tmp_path / "bin"
    _write_exec(bindir / "sleep", _FAKE_SLEEP)
    # El clear real sale con 1 sin TERM (o con TERM=dumb) y los runners usan set -e.
    _write_exec(bindir / "clear", "#!/bin/bash\nexit 0\n")
    return runner, fake_dir, bindir


def _run(tmp_path, runner_key, codes="0,0,0", cooldown=None, continue_on_fail=None):
    runner, fake_dir, bindir = _build_repo(tmp_path, runner_key)
    env = {
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path),
        "SKIP_ENV_CHECK": "1",
        "KEEP_AWAKE": "0",
        "FAKE_DIR": str(fake_dir),
        "FAKE_EXIT_CODES": codes,
    }
    if cooldown is not None:
        env["BATCH_COOLDOWN"] = cooldown
    if continue_on_fail is not None:
        env["CONTINUE_ON_FAIL"] = continue_on_fail
    proc = subprocess.run(
        [BASH, str(runner)],
        input=b"all\n1\n",
        env=env,
        capture_output=True,
        timeout=120,
        cwd=tmp_path,
    )
    out = (proc.stdout + proc.stderr).decode("utf-8", "replace").replace("\r", "")

    def _lines(name):
        f = fake_dir / name
        return (
            f.read_text().split()
            if f.exists() and name == "sleeps"
            else (f.read_text().splitlines() if f.exists() else [])
        )

    return proc.returncode, out, len(_lines("py_calls")), _lines("sleeps")


@pytest.fixture(params=sorted(RUNNERS))
def runner_key(request):
    return request.param


class TestCooldownEntrePruebas:
    def test_k_menos_uno_pausas(self, tmp_path, runner_key):
        rc, out, calls, sleeps = _run(tmp_path, runner_key, "0,0,0", cooldown="7")
        assert rc == 0, out[-800:]
        assert calls == 3
        assert sleeps == ["7", "7"]
        assert "Pausa BATCH_COOLDOWN=7 s" in out

    def test_sin_cooldown_no_pausa(self, tmp_path, runner_key):
        rc, out, calls, sleeps = _run(tmp_path, runner_key, "0,0,0")
        assert rc == 0, out[-800:]
        assert calls == 3
        assert sleeps == []

    def test_cooldown_cero_no_pausa(self, tmp_path, runner_key):
        _rc, _out, _calls, sleeps = _run(tmp_path, runner_key, "0,0,0", cooldown="0")
        assert sleeps == []

    def test_cooldown_con_cero_a_la_izquierda_es_decimal(self, tmp_path, runner_key):
        """D23: '08' no se lee como octal."""
        rc, _out, _calls, sleeps = _run(tmp_path, runner_key, "0,0,0", cooldown="08")
        assert rc == 0
        assert sleeps == ["08", "08"]


class TestValorInvalido:
    @pytest.mark.parametrize("valor", ["abc", "-1", "1.5"])
    def test_invalido_detiene_antes_de_la_primera_prueba(self, tmp_path, runner_key, valor):
        rc, out, calls, sleeps = _run(tmp_path, runner_key, "0,0,0", cooldown=valor)
        assert rc == 1
        assert calls == 0
        assert sleeps == []
        assert "BATCH_COOLDOWN" in out
        assert "[ERROR]" in out


class TestCodigo75:
    def test_75_en_la_segunda_corta_y_sale_75(self, tmp_path, runner_key):
        rc, out, calls, sleeps = _run(tmp_path, runner_key, "0,75,0", cooldown="7")
        assert rc == EXIT_RATE_LIMIT
        assert calls == 2
        assert sleeps == ["7"]  # solo la pausa previa a la segunda; 0 tras la detencion
        assert "limite del proveedor (codigo 75)" in out
        assert "1 sin ejecutar" in out

    def test_75_corta_tambien_con_continue_on_fail(self, tmp_path, runner_key):
        rc, out, calls, _sleeps = _run(tmp_path, runner_key, "0,75,0", continue_on_fail="1")
        assert rc == EXIT_RATE_LIMIT
        assert calls == 2
        assert "BATCH DETENIDO: limite del proveedor (codigo 75)" in out

    def test_75_en_la_primera_corta_sin_pausas(self, tmp_path, runner_key):
        rc, _out, calls, sleeps = _run(tmp_path, runner_key, "75", cooldown="5")
        assert rc == EXIT_RATE_LIMIT
        assert calls == 1
        assert sleeps == []

    def test_75_en_la_ultima_no_deja_pruebas_sin_ejecutar(self, tmp_path, runner_key):
        rc, out, calls, _sleeps = _run(tmp_path, runner_key, "0,0,75")
        assert rc == EXIT_RATE_LIMIT
        assert calls == 3
        assert "0 sin ejecutar" in out


class TestSinRegresion:
    def test_falla_comun_corta_por_defecto_con_1(self, tmp_path, runner_key):
        rc, out, calls, _sleeps = _run(tmp_path, runner_key, "0,1,0")
        assert rc == 1
        assert calls == 2
        assert "limite del proveedor" not in out

    def test_falla_comun_con_continue_on_fail_sigue(self, tmp_path, runner_key):
        rc, _out, calls, _sleeps = _run(tmp_path, runner_key, "0,1,0", continue_on_fail="1")
        assert rc == 1
        assert calls == 3

    def test_falla_comun_con_continue_on_fail_conserva_las_pausas(self, tmp_path, runner_key):
        _rc, _out, calls, sleeps = _run(
            tmp_path, runner_key, "1,0,0", cooldown="3", continue_on_fail="1"
        )
        assert calls == 3
        assert sleeps == ["3", "3"]


class TestConstanteUnica:
    def test_exit_rate_limit_del_helper_coincide_con_python(self):
        helper = REPO / "shared/utils/batch_control.sh"
        assert helper.exists()
        proc = subprocess.run(
            [BASH, "-c", f'source "{helper.as_posix()}"; printf %s "$EXIT_RATE_LIMIT"'],
            capture_output=True,
            timeout=60,
        )
        assert proc.stdout.decode().strip() == str(EXIT_RATE_LIMIT)
