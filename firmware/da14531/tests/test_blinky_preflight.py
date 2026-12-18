"""Synthetic XML only: no vendor source, IDE or hardware needed."""
import contextlib
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import preflight_blinky as gate


def target(name, device, toolset="ARM-ADS"):
    return f"""<Target><TargetName>{name}</TargetName><ToolsetName>{toolset}</ToolsetName>
    <TargetOption><TargetCommonOption><Device>{device}</Device>
    </TargetCommonOption></TargetOption></Target>"""


def document(*targets):
    return ("<?xml version='1.0' encoding='UTF-8'?><Project><Targets>"
            + "".join(targets) + "</Targets></Project>").encode()


class BlinkyTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / gate.BLINKY_PROJECT
        self.project.parent.mkdir(parents=True)
        self.project.write_bytes(document(target("demo", "DA14531"), target("other", "DA14535")))

    def test_inventory_and_selection(self):
        digest, targets = gate.read_project(self.root)
        self.assertEqual(digest, hashlib.sha256(self.project.read_bytes()).hexdigest())
        self.assertEqual(targets["demo"], ("DA14531", "ARM-ADS"))
        gate.check_selection(digest, targets, digest, "demo", "DA14531", "ARM-ADS")
        for args in (
            ("0" * 64, "demo", "DA14531", "ARM-ADS"),
            ("not_sha", "demo", "DA14531", "ARM-ADS"),
            (digest, "demo", "DA14531-01", "ARM-ADS"),
            (digest, "other", "DA14535", "ARM-ADS"),
            (digest, "demo", "DA14531", "GCC"),
            (digest, "missing", "DA14531", "ARM-ADS"),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                gate.check_selection(digest, targets, *args)

    def test_invalid_project(self):
        for data in (
            b"",
            b"<broken",
            b"<NotProject/>",
            document(),
            document(target("test", "DA14531"), target("test", "DA14535")),
            document(target("test", "")),
            document(target("test", "DA14531", "")),
            b"<!DOCTYPE Project [<!ENTITY x 'test'>]><Project/>",
            document(target("test", "DA14531")).decode().encode("utf-16"),
        ):
            self.project.write_bytes(data)
            with self.subTest(data=data), self.assertRaises((ValueError, gate.ET.ParseError)):
                gate.read_project(self.root)

    def test_external_project(self):
        with tempfile.TemporaryDirectory() as external:
            path = Path(external) / "blinky.uvprojx"
            path.write_bytes(self.project.read_bytes())
            self.project.unlink()
            self.project.symlink_to(path)
            with self.assertRaises(ValueError):
                gate.read_project(self.root)

    def test_cli_fails_closed(self):
        digest = hashlib.sha256(self.project.read_bytes()).hexdigest()
        args = ["--sdk-root", str(self.root), "preflight",
                "--expected-project-sha256", digest, "--target", "demo",
                "--device", "DA14531", "--toolset", "ARM-ADS"]
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            gate.main(args)
        self.assertEqual(exc.exception.code, 2)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(gate.main(args + ["--authorized-sdk"]), 0)
        self.project.write_bytes(document(target("demo", "DA14531-01")))
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(args + ["--authorized-sdk"]), 1)


if __name__ == "__main__":
    unittest.main()
