"""No network. Exercise the selection of a proved artifact and the version exception."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference.find_run import ready
from replay import native_version


class Reference(unittest.TestCase):
    def select(self, drafts, **changes):
        repo = {"full_name": "owner/project"}
        run = dict(id=12, run_attempt=2, path=".github/workflows/release.yml", event="push",
                   head_branch="v1.0.0", head_sha="abc", conclusion=None, repository=repo, head_repository=repo)
        run.update(changes)

        def query(path):
            if path.endswith("/runs?event=push&head_sha=abc&per_page=100"):
                return {"workflow_runs": [run]}
            self.assertEqual(path, "repos/owner/project/actions/runs/12/attempts/2/jobs?per_page=100")
            return {"jobs": [dict(name="draft", conclusion=c) for c in drafts]}

        return ready("owner/project", "v1.0.0", "abc", query)

    def test_wait(self):
        self.assertIsNone(self.select([]))
        self.assertIsNone(self.select([None]))
        self.assertEqual(self.select(["success"]), 12)
        for key, wrong in dict(head_branch="main", head_sha="old", event="pull_request",
                               path=".github/workflows/unproved.yml", head_repository={"full_name": "other/project"}).items():
            self.assertIsNone(self.select(["success"], **{key: wrong}))

    def test_stop(self):
        for jobs in [["failure"], ["skipped"], ["success", "success"]]:
            with self.assertRaises(ValueError):
                self.select(jobs)
        with self.assertRaises(ValueError):
            self.select(["success"], conclusion="failure")

    def test_only_version(self):
        line = b"tool 1.2.3\n"
        expected = b"tool 1.2.3 Unproved means this build lacks Rattle's compiler proof.\n"
        self.assertEqual(native_version([0, line.hex(), ""]), [0, expected.hex(), ""])
        for row in [[1, line.hex(), ""], [0, line.hex(), "61"], [0, (line * 2).hex(), ""]]:
            with self.assertRaises(ValueError):
                native_version(row)


if __name__ == "__main__":
    unittest.main()
