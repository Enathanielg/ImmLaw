#!/usr/bin/env python3
"""Bootstrap script for installing and launching the Immigration Updates app."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Sequence

DEFAULT_VENV_DIR = Path(".immigration_updates_env")


class InstallerError(RuntimeError):
    """Raised when installation steps fail."""


def run_command(command: Sequence[str], *, cwd: Path | None = None) -> None:
    """Run a subprocess and stream its output."""

    print("$", " ".join(command))
    try:
        subprocess.run(command, cwd=cwd, check=True)
    except subprocess.CalledProcessError as exc:  # pragma: no cover - interactive helper
        raise InstallerError(
            f"Command {' '.join(command)} failed with exit code {exc.returncode}."
        ) from exc


def ensure_python_version() -> None:
    if sys.version_info < (3, 11):
        raise InstallerError(
            "Python 3.11 or later is required. Please install a newer Python interpreter."
        )


def create_virtualenv(venv_dir: Path) -> Path:
    """Create the virtual environment if it does not exist."""

    if not venv_dir.exists():
        print(f"Creating virtual environment in {venv_dir}...")
        run_command([sys.executable, "-m", "venv", str(venv_dir)])
    else:
        print(f"Using existing virtual environment in {venv_dir}.")

    scripts_dir = venv_dir / ("Scripts" if os.name == "nt" else "bin")
    python_bin = scripts_dir / "python"
    if os.name == "nt":
        python_bin = python_bin.with_suffix(".exe")
    if not python_bin.exists():
        raise InstallerError(
            "Virtual environment was created but the python executable was not found."
        )
    return python_bin


def install_package(python_bin: Path, *, with_web: bool) -> None:
    """Install the project into the virtual environment."""

    extras = "[web]" if with_web else ""
    print("Installing dependencies...")
    run_command([str(python_bin), "-m", "pip", "install", "--upgrade", "pip"])
    run_command([str(python_bin), "-m", "pip", "install", f".{extras}"])


def launch_dashboard(python_bin: Path, host: str, port: int) -> None:
    """Launch the bundled dashboard server."""

    run_command(
        [
            str(python_bin),
            "-m",
            "immigration_updates.web",
            "--host",
            host,
            "--port",
            str(port),
        ]
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install the Immigration Updates tracker into a private virtual environment.",
    )
    parser.add_argument(
        "--venv",
        type=Path,
        default=DEFAULT_VENV_DIR,
        help="Location for the virtual environment (default: %(default)s)",
    )
    parser.add_argument(
        "--skip-web",
        action="store_true",
        help="Do not install optional Flask components.",
    )
    parser.add_argument(
        "--start-dashboard",
        action="store_true",
        help="Launch the dashboard immediately after installation finishes.",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Dashboard host when --start-dashboard is used (default: %(default)s)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8765,
        help="Dashboard port when --start-dashboard is used (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    try:
        ensure_python_version()
        python_bin = create_virtualenv(args.venv)
        install_package(python_bin, with_web=not args.skip_web)
    except InstallerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    scripts_dir = args.venv / ("Scripts" if os.name == "nt" else "bin")
    cli_cmd = scripts_dir / ("immigration-updates.exe" if os.name == "nt" else "immigration-updates")
    web_cmd = scripts_dir / ("immigration-updates-web.exe" if os.name == "nt" else "immigration-updates-web")

    print()
    print("Installation complete! Next steps:")
    print(f"  • Command-line tool: {cli_cmd}")
    print(f"  • Dashboard server: {web_cmd}")
    print("You can create shortcuts or double-click these launchers from your file explorer.")

    if args.start_dashboard:
        try:
            launch_dashboard(python_bin, args.host, args.port)
        except InstallerError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":  # pragma: no cover - direct execution entry point
    sys.exit(main())
