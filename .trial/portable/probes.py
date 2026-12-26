"""Compare stable cases from unpacked archives on native runners."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


def collect(project, stage, answers=None, record=False):
    results = []

    def run(program, want, *words, data=b""):
        p = subprocess.run([stage / program, *words], input=data, capture_output=True, timeout=20)
        if p.returncode != want:
            raise SystemExit(f"{program} {words}: expected {want}, got {p.returncode}, {p.stderr[:200]}")
        results.append([p.returncode, p.stdout.hex(), p.stderr.hex()])

    run("dkim-check" if project == "dkim" else project, 0, "--version")
    if project == "claimloss":
        run("claimloss", 2, "--inventory", stage / "monitoring.json", "namespace", "monitoring")
        run("kubectl-claimloss", 2, "--inventory", stage / "monitoring.json", "namespace", "monitoring")
        Path("duplicate").write_bytes(b'{"x":1,"x":2}')
        run("claimloss", 3, "--inventory", "duplicate", "namespace", "monitoring")
        run("claimloss-core", 64, b"\xff")
        run("claimloss-core", 64)
    elif project == "keepmounts":
        run("keepmounts", 0, "--demo")
        if not (stage / "locations").exists():
            with zipfile.ZipFile(stage / project) as app:
                (stage / "locations").write_bytes(app.read("locations"))
            (stage / "locations").chmod(0o755)
        run("locations", 0, "metadata", data=b'{"x":[42,true,null]}')
        run("locations", 2, "metadata", data=b'{"x":1,"x":2}')
        run("locations", 2, b"\xff", data=b'null')
        for depth in (128, 129):
            run("locations", 0 if depth == 128 else 2, "metadata", data=b"["*depth+b"0"+b"]"*depth)
        rows = [[[], ["x", "y"]]]
        for after in (rows, [[[], ["x", "z"]]]):
            raw = json.dumps(dict(roots=[[[], []]]*256, before=rows, after=after)).encode()
            run("locations", int(after != rows), "trees", data=raw)
    elif project == "runewarn":
        Path("plain").write_bytes(b"clean\n")
        Path("mark").write_bytes("a\u200bb\n".encode())
        Path("link").symlink_to("mark")
        os.mkfifo("pipe")
        run(project, 0, "--strict", "plain")
        for flag in ("--json", "--sarif", "--github", "--all"):
            run(project, 1, flag, "mark")
        run(project, 2, "--json", "link", "pipe", "missing")
        run(project, 1, "--files0", data=b"mark\0")
        run(project, 0, "--lines0", data=b"mark\x002-2\x00")
        run(project, 2, "--files0", data=b"plain")
        Path("login.js").write_bytes(b'const user = "ad\xe2\x80\x8bmin";\n// for admins only:\xe2\x80\xa8allow(user);\n')
        run(project, 1, "login.js")
        # Exercise the installed Bash helper with no options, a decomposed
        # name on disk and a previous version that makes Git change diff mode.
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        def git(*args):
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "-c", "core.precomposeUnicode=false", *args], env=env, check=True,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        git("init", "-q")
        name = "cafe\u0301.js"
        Path(name).write_bytes(Path("login.js").read_bytes())
        git("add", "--", name)
        run("runewarn-git", 1)
        git("commit", "-qm", "Before")
        Path(name).write_bytes(b"x\0y")
        git("add", "--", name)
        run("runewarn-git", 0, "--github")
    elif project in ("evtx", "sigma-hits"):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import examples
        if project == "evtx":
            examples.fox()
            run(project, 1, "pre-Security.evtx", "post-Security.evtx")
        else:
            run(project, 1, "--windows", "sigma/rules/windows", data=examples.sigma(answers, record))
    elif project == "aptlint":
        shutil.copyfile(stage / "examples/Packages", "Packages")
        run(project, 1, ".")
    elif project == "dkim":
        for name in ["keys", "invoice.eml"]:
            shutil.copyfile(stage / "examples" / name, name)
        run("dkim-check", 3, "keys", "invoice.eml")
    elif project == "attested":
        sample = "vintage-0.1.0-linux-x86_64.tar.gz"
        for name in [sample, "record.jsonl", "trusted_root.jsonl"]:
            shutil.copyfile(stage / "examples" / name, name)
        run(project, 0, "verify", sample, "--bundle", "record.jsonl", "--repo", "BackendCat/vintage",
            "--tag", "v0.1.0", "--workflow", "release.yml", "--root", "trusted_root.jsonl")
        # Reject duplicate inputs before verification or any API request.
        run("attested-batch", 3, "verify", "BackendCat/vintage", "trusted_root.jsonl",
            "v0.1.0", "release.yml", "0"*40, sample, sample)
    elif project == "git-verify-range":
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        subprocess.run(["git", "clone", "-q", stage / "examples/history.bundle", "app"],
                       check=True, timeout=20, env=env)
        def commit(rev):
            return subprocess.check_output(["git", "-C", "app", "rev-parse", rev],
                                           text=True, env=env, timeout=10).strip()
        for rev, status in [("HEAD~2", 1), ("HEAD~1", 0), ("HEAD", 3)]:
            span = commit(rev) + ".." + commit("HEAD")
            run(project, status, span, "--repo", "app", "--signers", stage / "examples/signers")
        run(project, 0, commit("HEAD~2") + ".." + commit("HEAD"), "--repo", "app", "--propose")
    elif project == "layertrail":
        demo = subprocess.check_output([stage / project, "--example"], timeout=10)
        run(project, 0, data=demo)
    else:
        raise ValueError(project)
    return results


if __name__ == "__main__":
    project, stage, expected, *folders = sys.argv[1:]
    stage = Path(stage).resolve()
    original = Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        got = collect(project, stage, Path(folders[0]) if folders else None, expected == "-")
        os.chdir(original)
    if expected == "-":
        print(json.dumps(got))
    else:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from replay import native_version
        want = json.loads(Path(expected).read_text())
        want[0] = native_version(want[0])
        if got != want:
            sys.exit("exit status, stdout or stderr differs from the expected installed build")
        print(len(got), "matching calls")
