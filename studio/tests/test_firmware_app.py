"""Run the actual firmware core with an in-process HAL and synthetic fixtures."""
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile


def run_simulator(tmp_path):
    root = Path(__file__).resolve().parents[2]
    base = root / "firmware/nrf5x"
    patch_module = runpy.run_path(str(root / "patch_firmware.py"))
    patch = patch_module["patch_nrf_firmware"]
    patch_error = patch_module["PatchError"]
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
    scenarios.update({
        "rolling_start_failure": {"google_eik": bytes([4]) * 32, "google_pair_date": 0, "now": 0},
        "rolling_late_failure": {"google_eik": bytes([4]) * 32, "google_pair_date": 0, "now": 0},
        "rolling_stop_failure": {"google_eik": bytes([4]) * 32, "google_pair_date": 0, "now": 0},
        "stop_failure": {"apple_keys": [a], "google_eid": g},
        "permanent_stop_failure": {"apple_keys": [a], "google_eid": g},
    })
    for name, config in scenarios.items():
        image, _ = patch(binary, **config)
        target = tmp_path / name
        target.write_bytes(image)
        target.chmod(0o700)
        subprocess.run([str(target), name], check=True, timeout=10)

    # Corrupted images are injected only into the host simulator. No real
    # credentials or target executable/firmware is created.
    marker = binary.index(b"FMH_CONFIG_V1!!!")
    apple = binary.index(b"OFFLINEFINDINGPUBLICKEYHERE!")
    google = binary.index(b"GOOGLE_FINDHUB_EID!!")
    mutations = (
        (marker, b"X"),
        (marker + 16, bytes([128])),
        (marker + 17, bytes([1])),
        (marker + 63, bytes([1])),
        (marker + 16, bytes([1])),  # rolling flag with blank EIK
        (apple, bytes(28)),
        (apple, bytes([255]) * 28),
        (apple + 28, b"X"),  # unused slot after placeholder
        (google, bytes(20)),
        (google, bytes([255]) * 20),
    )
    for index, (offset, value) in enumerate(mutations):
        corrupt = bytearray(binary)
        corrupt[offset:offset + len(value)] = value
        target = tmp_path / f"bad-{index}"
        target.write_bytes(corrupt)
        target.chmod(0o700)
        subprocess.run([str(target), "invalid"], check=True, timeout=10)

    # The patcher must reject malformed input rather than resize an image
    # or create a credential slot that the device rejects.
    for field, length in (("apple_keys", 28), ("google_eid", 20), ("google_eik", 32)):
        for value in (bytes(length), bytes([255])*length, b"x", b"x"*(length+1)):
            config = {field: [value] if field == "apple_keys" else value}
            try:
                patch(binary, **config)
            except patch_error:
                pass
            else:
                raise AssertionError(f"Accepted malformed {field}")


    # Truncated or overlapping patch regions must never be treated as
    # writable slots. These are isolated synthetic byte arrays.
    apple_marker = patch_module["APPLE_MARKER"]
    config_marker = patch_module["CONFIG_MARKER"]
    google_marker = patch_module["GOOGLE_MARKER"]
    bad_images = [
        (apple_marker + bytes(3), {"apple_keys": [a, b]}),
        (apple_marker + google_marker + bytes(8), {"apple_keys": [a, b]}),
        (apple_marker + bytes(28) + config_marker + bytes(2),
         {"apple_keys": [a], "apple_adv_interval_ms": 1000}),
        (apple_marker + bytes(28) + config_marker + bytes(47),
         {"apple_keys": [a], "apple_adv_interval_ms": 1000}),
        (apple_marker + bytes(28) + config_marker + bytes(47) + b"X",
         {"apple_keys": [a], "apple_adv_interval_ms": 1000}),
        (config_marker + bytes(48),
         {"google_eik": bytes([4]) * 32, "google_pair_date": 0, "now": 2**32}),
    ]
    for image, options in bad_images:
        try:
            patch(image, **options)
        except patch_error:
            pass
        else:
            raise AssertionError("Accepted invalid patch region or counter")


def test_firmware_app(tmp_path):
    if shutil.which("gcc") is None:
        import pytest
        pytest.skip("Host GCC not installed")
    run_simulator(tmp_path)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        run_simulator(Path(directory))
    print("All simulated firmware lifecycle and malformed-config cases passed")
