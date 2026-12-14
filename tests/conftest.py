import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = Path(__file__).resolve().parent / "scripts"

# Os scripts em tests/scripts executam asserts no nível do módulo; são rodados em subprocesso.
collect_ignore_glob = ["scripts/*"]

NETWORK_SCRIPTS = {"check_websearch.py", "check_search_provider.py"}


def pytest_addoption(parser):
    parser.addoption("--network", action="store_true", default=False,
                     help="executa também os testes que acessam a internet")


@pytest.fixture(scope="session")
def script_env(tmp_path_factory):
    home = tmp_path_factory.mktemp("home")
    env = os.environ.copy()
    env.update({
        "QT_QPA_PLATFORM": "offscreen",
        "PYTHONPATH": str(ROOT),
        "HOME": str(home),
        "USERPROFILE": str(home),
        "LOCALAPPDATA": str(home / "AppData" / "Local"),
        "PYTHONIOENCODING": "utf-8",
    })
    return env


def run_script(path, env):
    return subprocess.run(
        [sys.executable, str(path)], cwd=str(ROOT), env=env,
        capture_output=True, text=True, timeout=300,
    )
