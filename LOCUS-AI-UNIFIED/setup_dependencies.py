"""Create or reuse a project virtual environment and install LOCUS AI dependencies.

Usage:
    python setup_dependencies.py
    python setup_dependencies.py --dev
    python setup_dependencies.py --check --allow-global

By default, the script creates or reuses ``.venv`` in the project root and
never installs packages into the system Python. Use ``--allow-global`` only
when that behaviour is intentional.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv


PROJECT_ROOT = Path(__file__).resolve().parent
RUNTIME_REQUIREMENTS = PROJECT_ROOT / "requirements.txt"
DEV_REQUIREMENTS = PROJECT_ROOT / "requirements-dev.txt"
MIN_PYTHON = (3, 11)
MAX_PYTHON_EXCLUSIVE = (3, 14)


def _python_in_venv(venv_dir: Path) -> Path:
    """Return the platform-specific interpreter path for a virtual environment."""
    return venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _run(command: list[str], description: str) -> None:
    print(f"\n[LOCUS AI] {description}")
    try:
        subprocess.run(command, check=True)
    except subprocess.CalledProcessError as error:
        rendered = " ".join(command)
        raise RuntimeError(
            f"Falhou ao executar: {rendered}\n"
            f"Código de saída: {error.returncode}"
        ) from error


def _validate_python() -> None:
    version = sys.version_info[:2]
    if not (MIN_PYTHON <= version < MAX_PYTHON_EXCLUSIVE):
        raise RuntimeError(
            "LOCUS AI requer CPython 3.11, 3.12 ou 3.13. "
            f"Foi detetado Python {sys.version.split()[0]}."
        )


def _validate_requirements(requirements: Path) -> None:
    if not requirements.is_file():
        raise RuntimeError(f"Ficheiro de dependências não encontrado: {requirements}")
    if not requirements.read_text(encoding="utf-8").strip():
        raise RuntimeError(f"Ficheiro de dependências vazio: {requirements}")


def _ensure_pip() -> None:
    _run([sys.executable, "-m", "pip", "--version"], "A verificar pip")


def _relaunch_in_venv(args: argparse.Namespace) -> int:
    venv_dir = PROJECT_ROOT / ".venv"
    python_path = _python_in_venv(venv_dir)

    if not python_path.exists():
        print(f"[LOCUS AI] A criar ambiente virtual em {venv_dir}")
        try:
            venv.EnvBuilder(with_pip=True).create(venv_dir)
        except Exception as error:
            raise RuntimeError(
                "Não foi possível criar o ambiente virtual. "
                "Confirma que o módulo venv está disponível nesta instalação de Python."
            ) from error

    command = [str(python_path), str(Path(__file__).resolve()), "--_inside-venv"]
    if args.dev:
        command.append("--dev")
    if args.check:
        command.append("--check")

    print("[LOCUS AI] A usar o ambiente virtual do projeto.")
    return subprocess.call(command)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepara as dependências do LOCUS AI."
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="Inclui ferramentas de desenvolvimento e testes.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Valida a resolução das dependências sem as instalar.",
    )
    parser.add_argument(
        "--allow-global",
        action="store_true",
        help="Permite usar o interpretador atual fora de um ambiente virtual.",
    )
    parser.add_argument("--_inside-venv", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    try:
        _validate_python()

        if (
            not args.allow_global
            and not args._inside_venv
            and sys.prefix == sys.base_prefix
        ):
            if args.check:
                print(
                    "[LOCUS AI] Modo de verificação: a usar o Python atual sem instalar."
                )
            else:
                return _relaunch_in_venv(args)

        requirements = DEV_REQUIREMENTS if args.dev else RUNTIME_REQUIREMENTS
        _validate_requirements(requirements)
        _ensure_pip()

        pip_command = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--upgrade-strategy",
            "only-if-needed",
        ]
        if args.check:
            pip_command.append("--dry-run")
        pip_command.extend(["-r", str(requirements)])

        action = "A validar dependências" if args.check else "A instalar dependências"
        _run(pip_command, action)
        _run([sys.executable, "-m", "pip", "check"], "A verificar compatibilidade")

        if args.check:
            print("\n[LOCUS AI] Verificação concluída sem alterações no ambiente.")
        else:
            print("\n[LOCUS AI] Dependências preparadas com sucesso.")
            print(
                "[LOCUS AI] Para iniciar a aplicação com este ambiente, execute:\n"
                "  python run_locus.py"
            )
        return 0
    except RuntimeError as error:
        print(f"\n[LOCUS AI] ERRO: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
