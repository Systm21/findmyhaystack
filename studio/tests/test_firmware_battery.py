"""Exercise the platform-independent C battery model in host CI."""
from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.skipif(shutil.which("gcc") is None, reason="Host C compiler not installed")
def test_battery_model(tmp_path):
    root = Path(__file__).resolve().parents[2]
    source = root / "firmware/nrf5x/tests/test_battery_model.c"
    executable = tmp_path / "battery_model_test"
    subprocess.run(
        ["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
         str(source), "-o", str(executable)],
        check=True,
    )
    subprocess.run([str(executable)], check=True)
