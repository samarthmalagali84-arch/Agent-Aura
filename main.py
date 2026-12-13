"""Root launcher for AURA.

Redirects execution to 'AURA main/main.py' using the project's virtual environment.
"""

import os
import subprocess
import sys


def run():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    aura_main_dir = os.path.join(base_dir, "AURA main")
    venv_python = os.path.join(aura_main_dir, ".venv", "Scripts", "python.exe")
    target_main = os.path.join(aura_main_dir, "main.py")

    python_executable = venv_python if os.path.exists(venv_python) else sys.executable

    # Change working directory so relative paths, config files, and assets resolve correctly
    os.chdir(aura_main_dir)
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    if sys.platform == "win32":
        env["QT_MEDIA_BACKEND"] = "windows"
    env["QT_LOGGING_RULES"] = "qt.multimedia.*=false;qt.text.*=false"
    env["AV_LOG_FORCE_NOCOLOR"] = "1"
    sys.exit(subprocess.call([python_executable, target_main] + sys.argv[1:], env=env))


if __name__ == "__main__":
    run()
