"""Exercise the code between the reviewed sources and an installed engine."""
import importlib.util
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
import json


def module(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pack = module("package")
erase = module("erase")


class Release(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.stage = Path(temp.name)

    def test_wrong_target(self):
        file = self.stage / "fake"
        for target, (_, cpu) in pack.TARGETS.items():
            if target.endswith("musl"):
                header = b"\x7fELF\x02\x01" + bytes(12) + cpu.to_bytes(2, "little")
            else:
                header = b"\xcf\xfa\xed\xfe" + cpu.to_bytes(4, "little")
            file.write_bytes(header.ljust(64, b"\0"))
            for other in pack.TARGETS:
                if target == other:
                    pack.verify(file, target)
                else:
                    with self.assertRaises(ValueError):
                        pack.verify(file, other)

    @unittest.skipUnless(any(Path(files[0]).is_file() for files in erase.LAUNCHERS.values()), "legacy graph")
    def test_review_includes_launcher_and_source(self):
        project, = [p for p, files in erase.LAUNCHERS.items() if Path(files[0]).is_file()]
        before = erase.digest(project)
        read = Path.read_bytes
        for key in [Path(erase.LAUNCHERS[project][0]), Path("src/lib.rt"), Path(".github/workflows/proved.yml")]:
            with patch.object(Path, "read_bytes", lambda p: read(p) + (b"x" if p == key else b"")):
                self.assertNotEqual(before, erase.digest(project))

    @unittest.skipUnless(Path("keepmounts").is_file(), "keepmounts launcher")
    def test_missing_and_wrong_sibling(self):
        binary = self.stage / "engine"
        binary.write_bytes(b"#!/bin/sh\nexit 0\n")
        pack.keepmounts(self.stage, binary)
        core = self.stage / "locations"
        core.unlink()
        for missing in (True, False):
            if not missing:
                core.write_bytes(b"#!/bin/sh\necho same\n")
                core.chmod(0o755)
            result = subprocess.run([sys.executable, "-I", self.stage / "keepmounts", "--demo"],
                                    capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 78, result)
            self.assertIn(b"locations", result.stderr)

    @unittest.skipUnless(Path("keepmounts").is_file(), "keepmounts launcher")
    def test_mac_bind(self):
        pack.keepmounts(self.stage, Path("LICENSE"))
        app = runpy.run_path(str(self.stage / "keepmounts"), run_name="test_zip")
        mount = sys.modules["storage"].Mount(("data",), "bind", "", ("host",))
        with patch.object(sys, "platform", "darwin"), self.assertRaisesRegex(app["Unknown"], "Linux Docker host"):
            list(app["bind_issues"]({}, [], [mount]))

        # An old bind removed by the plan and a first start both bypass bind_issues.
        # The refusal must escape preview's ordinary overridable warnings.
        for old in (True, False):
            opts = Mock(demo=False, old={}, root={}, override=True, only_check=False)
            opts.command.compose, opts.command.services = [], []
            opts.command.config.return_value = []
            opts.command.values.return_value = []
            volumes = [] if old else [{"type": "bind", "source": "/vm", "target": "/db"}]
            config = {"name": "demo", "services": {"db": {"volumes": volumes}}}
            live = [{"Mounts": [{"Type": "bind"}]}] if old else []
            mocks = dict(settings=Mock(return_value=opts), containers=Mock(return_value=live),
                         run=Mock(side_effect=[b"2.24", json.dumps(config).encode()]),
                         read_json=json.loads, gone=Mock(side_effect=AssertionError))
            with patch.dict(app["main"].__globals__, mocks), patch.object(sys, "platform", "darwin"):
                with self.assertRaisesRegex(app["DesktopBind"], "Linux Docker host"):
                    app["main"]([])


if __name__ == "__main__":
    unittest.main()
