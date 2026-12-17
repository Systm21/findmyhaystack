"""Run the actual firmware core with an in-process HAL and synthetic fixtures."""
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


def run_simulator(tmp_path):
    root = Path(__file__).resolve().parents[2]
    base = root / "firmware/nrf5x"
    patch = runpy.run_path(str(root / "patch_firmware.py"))["patch_nrf_firmware"]
    exe = tmp_path / "app_sim"
    subprocess.run(
        ["gcc", "-std=gnu99", "-Wall", "-Wextra", "-Werror", "-Wno-attributes",
         "-O2", "-DFMH_EXTERNAL_MAIN", "-fsanitize=undefined",
         *(str(base / p) for p in ("main.c", "openhaystack.c", "findhub.c", "tests/test_app_hal.c")),
         "-o", str(exe)], check=True,
    )
    binary = exe.read_bytes()
    # Deliberately artificial values; these host executables never touch a radio.
    a, b, g = bytes([1]) * 28, bytes([2]) * 28, bytes([3]) * 20
    scenarios = {
        "blank": {},
        "apple": {"apple_keys": [a]},
        "apple_two": {"apple_keys": [a, b]},
        "google": {"google_eid": g},
        "dual": {"apple_keys": [a], "google_eid": g},
    }
    for name, config in scenarios.items():
        image, _ = patch(binary, **config)
        target = tmp_path / name
        target.write_bytes(image)
        target.chmod(0o700)
        subprocess.run([str(target), name], check=True, timeout=10)


def test_firmware_app(tmp_path):
    if shutil.which("gcc") is None:
        import pytest
        pytest.skip("Host GCC not installed")
    run_simulator(tmp_path)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run_simulator(Path(directory))
    print("All 5 simulated firmware scenarios passed")
