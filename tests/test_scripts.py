import pytest

from conftest import NETWORK_SCRIPTS, SCRIPTS, run_script

ALL = sorted(p for p in SCRIPTS.glob("check_*.py"))


@pytest.mark.parametrize("script", ALL, ids=[p.stem for p in ALL])
def test_script(script, script_env, request):
    if script.name in NETWORK_SCRIPTS:
        if not request.config.getoption("--network"):
            pytest.skip("requer internet; use --network")
    result = run_script(script, script_env)
    assert result.returncode == 0, (result.stdout + "\n" + result.stderr)[-3000:]
