"""Run the upload guard against temporary files and a local stand-in for gh."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest


class Gate(unittest.TestCase):
    def attempt(self, fault=None, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proved = root / "reference/dkim-check-1.2.3-linux-x86_64.tar.gz"
            proved.parent.mkdir()
            proved.write_bytes(b"original")
            gh = root / "gh"
            gh.write_text("""#!/bin/bash
set -eu
case "$1 $2" in
    "release download")
        mkdir draft
        cp reference/"$5" draft/
        if [[ $FAULT == stale ]]; then echo changed >>draft/"$5"; fi ;;
    "release view")
        if [[ $FAULT == published ]]; then echo false; else echo true; fi ;;
    "api repos/demo/app/git/ref/tags/v1.2.3")
        if [[ $FAULT == light ]]; then echo commit abc; else echo tag aaa; fi ;;
    "api repos/demo/app/git/tags/aaa")
        if [[ $FAULT == moved ]]; then echo commit bbb; else echo commit abc; fi ;;
    *) exit 2 ;;
esac
""")
            gh.chmod(0o755)
            platforms = [("aarch64-unknown-linux-musl", "linux-arm64"),
                         ("aarch64-apple-darwin", "macos-arm64"),
                         ("x86_64-apple-darwin", "macos-x86_64"),
                         ("x86_64-unknown-linux-musl", "linux-x86_64-old")]
            for target, suffix in platforms:
                dest = root / "candidates" / ("extra-answers-2-" + target)
                dest.mkdir(parents=True)
                tar = dest / f"dkim-check-1.2.3-{suffix}-unproved.tar.gz"
                tar.write_text("test " + suffix)
                check = tar.with_suffix(".gz.sha256")
                digest = hashlib.sha256(tar.read_bytes()).hexdigest()
                check.write_text(f"{digest}  {tar.name}\n")
            if fault == "missing":
                tar.unlink()
            if fault == "damaged":
                tar.write_text("different")
            if fault == "sidecar":
                check.write_text(check.read_text() + "extra\n")
            if fault == "link":
                copy = tar.rename(root / "copy")
                tar.symlink_to(copy)
            if fault == "empty":
                proved.write_bytes(b"")
            env = dict(PATH=f"{root}:/usr/bin:/bin", GITHUB_SHA="abc", GITHUB_RUN_ATTEMPT="3", ANSWERS="answers-2",
                       GITHUB_REF_TYPE="tag", GITHUB_REF_NAME="v1.2.3", GITHUB_EVENT_NAME="push",
                       GH_REPO="demo/app", NAME="dkim-check", VERIFY_DRAFT="yes", GITHUB_OUTPUT="result",
                       FAULT=fault or "")
            env.update(extra)
            attempt = subprocess.run(["/bin/bash", Path(__file__).resolve().parent / "gate/check.sh"],
                                     cwd=root, env=env, capture_output=True, timeout=10)
            output = root / "result"
            if attempt.returncode:
                self.assertFalse(output.exists())
                return None
            self.assertEqual(len(list((root / "checked").iterdir())), 8)
            self.assertRegex(output.read_text(), r"^digest=[a-f0-9]{64}\n$")
            return output.read_text()

    def test_same_set(self):
        digest = self.attempt(VERIFY_DRAFT="no")
        self.assertIsNotNone(digest)
        self.assertEqual(digest, self.attempt())
        self.assertEqual(digest, self.attempt("light"))

    def test_refuse(self):
        for fault in ("missing", "damaged", "sidecar", "link", "empty", "stale", "published", "moved"):
            with self.subTest(fault=fault):
                self.assertIsNone(self.attempt(fault))
        for key, value in [("ANSWERS", "answers-3"), ("ANSWERS", ""), ("ANSWERS", "*"), ("GITHUB_REF_TYPE", "branch"),
                           ("GITHUB_EVENT_NAME", "workflow_dispatch"), ("GITHUB_REF_NAME", "v1.x")]:
            with self.subTest(key=key):
                self.assertIsNone(self.attempt(**{key: value}))


if __name__ == "__main__":
    unittest.main()
