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

@pytest.mark.skipif(shutil.which("gcc") is None, reason="Host C compiler not installed")
def test_battery_monitor_cache(tmp_path):
    root = Path(__file__).resolve().parents[2]
    source = root / "firmware/nrf5x/tests/test_battery_monitor.c"
    executable = tmp_path / "battery_monitor_test"
    subprocess.run(
        ["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic",
         str(source), "-o", str(executable)],
        check=True,
    )
    subprocess.run([str(executable)], check=True)

@pytest.mark.skipif(shutil.which("gcc") is None, reason="Host C compiler not installed")
def test_application_compiles_without_vendor_sdk(tmp_path):
    root = Path(__file__).resolve().parents[2]
    base = root / "firmware/nrf5x"
    # Compile the application with only standard C and bundled protocol headers.
    # This catches accidental dependencies on vendor SDKs before porting.
    subprocess.run(
        ["gcc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-attributes",
         "-c", str(base / "main.c"), "-o", str(tmp_path / "main.o")],
        check=True,
    )
