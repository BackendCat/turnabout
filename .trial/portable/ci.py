"""Record from the same run's Rattle archive or compare an installed candidate."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
from archives import PROGRAMS, stem, unpack
from replay import replay
from package import TARGETS

PINS = {
    "raisedot": ("BackendCat/raisedot", "42c8f7816b1543e3d80cf3d719205ab56ae74b78"),
    "rattle": ("anthropics/rattle", "3237c1496bb7566637d2bacf51c67d8c984d4e56"),
    "passhash": ("BackendCat/passhash", "6b1ea952a0d8c188460449b521560f891eab5dfa"),
    "ratchet": ("BackendCat/ratchet", "e320c70d620b98b5526a4dc93f07e94832b7fdd8"),
    "treelog": ("BackendCat/treelog", "3118a88fb8f0a11f298bc37219dbac425009a6e4"),
}


def dependencies():
    graph = Path("tools/portable/graph.json")
    if not graph.exists():
        return
    for dep in sorted({path.split("/")[1] for path, _ in json.loads(graph.read_bytes()).values()
                       if path.startswith("_deps/")}):
        repo, sha = PINS[dep]
        folder = Path("_deps") / ("upstream" if dep == "rattle" else dep)
        folder.mkdir(parents=True)
        git = ["git", "-C", folder]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "remote", "add", "origin", f"https://github.com/{repo}.git"], check=True)
        filters = []
        if dep == "rattle":
            # Only the zlib example and its four shared source links are inputs.
            paths = ["rattle/examples/zlib"] + [
                f"rattle/third_party/{port}/examples/zlib" for port in ("zlib", "zlib-ng", "fdeflate")]
            subprocess.run([*git, "sparse-checkout", "set", "--cone", *paths], check=True)
            filters = ["--filter=blob:none"]
        subprocess.run([*git, "fetch", "-q", "--depth=1", *filters, "origin", sha],
                       check=True, timeout=240)
        subprocess.run([*git, "checkout", "-q", "--detach", sha], check=True, timeout=240)
        if dep == "raisedot":
            import viewer
            viewer.libc()
        if dep == "rattle":
            (folder / "rattle").rename("_deps/rattle")


def script(file, *args, **kw):
    subprocess.run([sys.executable, "-I", TOOLS / file, *args], check=True, **kw)


def build(app, work, target):
    system = "Darwin" if target.endswith("darwin") else "Linux"
    cpu = ("arm64" if system == "Darwin" else "aarch64") if target.startswith("aarch64") else "x86_64"
    if (platform.system(), platform.machine()) != (system, cpu):
        raise ValueError("wrong host for this target")
    if app == "turnabout" and system == "Darwin":
        # libc lacks this flag. Check the decoder binding against the runner SDK.
        subprocess.run(["cc", "-x", "c", "-fsyntax-only", "-"], check=True,
                       input=b'#include <spawn.h>\n_Static_assert(POSIX_SPAWN_SETSID == 0x0400, "setsid");\n')
    dependencies()
    script("test_erase.py")
    script("test_package.py")
    graph, binary, _ = PROGRAMS[app]
    script("erase.py", graph, work)

    # Dependency diagnostics otherwise bake the random staging directory
    # into the program. Preserve workspace-relative source locations.
    env = dict(os.environ, CARGO_ENCODED_RUSTFLAGS=f"--remap-path-prefix={work}=")
    def cargo(subcommand, *flags, **kw):
        subprocess.run(["cargo", subcommand, "--offline", "--target", target, *flags],
                       cwd=work, env=env, check=True, **kw)
    cargo("test", "--workspace")
    cargo("build", "--release")
    cargo("build", "--release", "-p", binary, "--example", "overflow")
    compare_panics(work / "target" / target / "release/examples/overflow")
    if app in ("layertrail", "aptlint"):
        with (work / "lanes.txt").open("wb") as log:
            cargo("run", "--release", "-p", "bytes", "--example", "lanes", stdout=log)
        compare_lanes(work / "lanes.txt")
    return work / "target" / target / "release" / binary


def compare_panics(probe):
    # Rattle output for overflow.rs from @laneprobe//:arith.
    rows = [(3, 32, "attempt to add with overflow"),
            (4, 37, "attempt to subtract with overflow"),
            (5, 37, "attempt to multiply with overflow"),
            (6, 37, "attempt to divide by zero"),
            (7, 12, "portable test")]
    for n, (line, col, text) in enumerate(rows):
        p = subprocess.run([probe] + ["x"] * n, capture_output=True, timeout=10)
        stderr = f"panicked at external/laneprobe+/src/main.rs:{line}:{col}:\n{text}\n"
        if (p.returncode, p.stdout, p.stderr) != (-4, b"", stderr.encode()):
            raise ValueError(f"panic {n} differs: {p.returncode}, {p.stdout!r}, {p.stderr!r}")
    print("5 matching panic calls", flush=True)


def compare_lanes(path):
    # lanes.rs against the upstream Rattle bytes library at PINS["rattle"].
    if hashlib.sha256(path.read_bytes()).hexdigest() != "7f758c27c36ed963b724211e81ddf06d0c91f963a2a246745ee7e815b4b7dea8":
        raise ValueError("Rattle SIMD and scalar output differ")
    print("1056 SIMD rows matched", flush=True)


def exercise(app, stage, answers, record):
    engine = stage / PROGRAMS[app][2]
    if app == "turnabout":
        script(Path.cwd() / "tests/portable.py", stage, answers / "turnabout.json",
               "record" if record else "compare")
        return
    if record and app == "keepmounts":
        with zipfile.ZipFile(stage / app) as archive:
            engine.write_bytes(archive.read("locations"))
        engine.chmod(0o755)
    replay(engine, Path("tools/portable/cases.json.gz").read_bytes(), answers / (app + ".gz"), record)
    if app in ("claimloss", "keepmounts", "runewarn"):
        script("write.py", "record" if record else "compare", app, engine, answers)
    probes = answers / (app + ".json")
    if record:
        with probes.open("wb") as stream:
            script("probes.py", app, stage, "-", answers, stdout=stream)
    else:
        script("probes.py", app, stage, probes, answers)


def run(app, release, answers, target, output, temp):
    original = release / (stem(app) + "-linux-x86_64.tar.gz")
    if not target:
        answers.mkdir()
        exercise(app, unpack(original, temp / "reference"), answers, True)
        with (answers / "SHA256SUMS").open("w") as hashes:
            for path in sorted(answers.glob(app + ".*")):
                print(hashlib.sha256(path.read_bytes()).hexdigest(), "", path.name, file=hashes)
        return
    subprocess.run(["shasum", "-a", "256", "-c", "SHA256SUMS"], check=True, cwd=answers)
    binary = build(app, temp / "cargo", target)
    script("package.py", app, target, binary, output, original)
    archive, = output.glob("*.tar.gz")
    stage = unpack(archive, temp / "install cafe\u0301")
    exercise(app, stage, answers, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=PROGRAMS)
    parser.add_argument("release", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--target", choices=TARGETS)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if bool(args.target) != bool(args.output):
        parser.error("supply both --target and --output for native jobs")
    with tempfile.TemporaryDirectory() as tmp:
        run(args.app, args.release.resolve(), args.answers.resolve(), args.target, args.output, Path(tmp))
