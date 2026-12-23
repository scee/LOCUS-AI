"""Prepare LOCUS AI dependencies and launch the Streamlit application.

Usage:
    python run_locus.py
    python run_locus.py --server.port 8502
    python run_locus.py --server.address 0.0.0.0

The launcher always uses the project-local .venv. It does not install packages
into an unrelated virtual environment or the system Python.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


PROJECT_ROOT = Path(__file__).resolve().parent
VENV_DIR = PROJECT_ROOT / ".venv"
SETUP_SCRIPT = PROJECT_ROOT / "setup_dependencies.py"
APP_FILE = PROJECT_ROOT / "app.py"


def venv_python(venv_dir: Path) -> Path:
    """Return the Python executable inside the project virtual environment."""
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def bootstrap_python() -> Path:
    """Choose a Python interpreter that can create the project virtualenv."""
    # If launched from an unrelated virtual environment, use its base Python.
    if sys.prefix != sys.base_prefix:
        base_executable = getattr(sys, "_base_executable", None)
        if base_executable:
            return Path(base_executable)
    return Path(sys.executable)


def main() -> int:
    if not SETUP_SCRIPT.is_file():
        print(f"[LOCUS AI] ERRO: não foi encontrado {SETUP_SCRIPT.name}.")
        return 1

    if not APP_FILE.is_file():
        print(f"[LOCUS AI] ERRO: não foi encontrado {APP_FILE.name}.")
        return 1

    project_python = venv_python(VENV_DIR)

    print("[LOCUS AI] A preparar o ambiente do projeto...")

    if project_python.is_file():
        # Reuse only the project's own virtual environment.
        setup_command = [str(project_python), str(SETUP_SCRIPT)]
    else:
        # setup_dependencies.py creates .venv and installs into it.
        setup_command = [str(bootstrap_python()), str(SETUP_SCRIPT)]

    try:
        setup_result = subprocess.run(setup_command, cwd=PROJECT_ROOT)
    except OSError as error:
        print(f"[LOCUS AI] ERRO ao iniciar a preparação das dependências: {error}")
        return 1

    if setup_result.returncode != 0:
        print(
            "\n[LOCUS AI] Não foi possível preparar as dependências. "
            "Consulta a mensagem de erro acima."
        )
        return setup_result.returncode

    # The setup script may have created .venv during this run.
    project_python = venv_python(VENV_DIR)
    if not project_python.is_file():
        print(
            "[LOCUS AI] ERRO: o ambiente virtual do projeto não foi encontrado "
            "após a instalação."
        )
        return 1

    print("\n[LOCUS AI] A iniciar a aplicação Streamlit...")

    command = [
        str(project_python),
        "-m",
        "streamlit",
        "run",
        str(APP_FILE),
        *sys.argv[1:],
    ]

    try:
        return subprocess.call(command, cwd=PROJECT_ROOT)
    except OSError as error:
        print(f"[LOCUS AI] ERRO ao iniciar o Streamlit: {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
