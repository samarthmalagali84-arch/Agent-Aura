"""Launcher for AURA UI from the root directory."""

from pathlib import Path
import runpy


def run() -> None:
    """Execute the root launcher without relying on the current working directory."""
    runpy.run_path(str(Path(__file__).with_name("main.py")), run_name="__main__")


if __name__ == "__main__":
    run()
