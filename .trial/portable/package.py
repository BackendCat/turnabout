"""Package one native rustc build. Never use the proved archive name."""
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

TOOLS = Path(__file__).resolve().parent
TARGETS = {
    "x86_64-unknown-linux-musl": ("linux-x86_64-old", 62),
    "aarch64-unknown-linux-musl": ("linux-arm64", 183),
    "x86_64-apple-darwin": ("macos-x86_64", 0x1000007),
    "aarch64-apple-darwin": ("macos-arm64", 0x100000c),
}
COIL = ["third_party/coilson/LICENSE", "third_party/coilson/NOTICE", "strict/LICENSE"]


def verify(binary, target):
    with binary.open("rb") as stream:
        header = stream.read(64)
    if target.endswith("musl"):
        magic, field = b"\x7fELF\x02\x01", header[18:20]
    else:
        magic, field = b"\xcf\xfa\xed\xfe", header[4:8]
    if not header.startswith(magic) or int.from_bytes(field, "little") != TARGETS[target][1]:
        raise ValueError("wrong executable format or architecture")


def notices(stage, files, target):
    with (stage / "NOTICES.txt").open("wb") as out:
        for file in files:
            out.write((file + "\n\n").encode() + Path(file).read_bytes() + b"\n")
        if target.endswith("musl"):
            out.write(b"musl libc\n\n" + (TOOLS / "musl-copyright").read_bytes())
    docs = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()) / "share/doc/rust"
    shutil.copyfile(docs / "COPYRIGHT-library.html", stage / "COPYRIGHT-library.html")
    shutil.copytree(docs / "licenses", stage / "licenses")


def version(source):
    marker = 'action="version", version='
    if source.count(marker) != 1:
        raise ValueError("changed version argument")
    line, = [line for line in source.splitlines() if marker in line]
    note = (TOOLS / "version.txt").read_text().strip()
    return source.replace(line, line.rstrip(")") + ' + " ' + note + '")')


def claimloss(stage, binary):
    shutil.copy2(binary, stage / "claimloss-core")
    shutil.copy2("inventory", stage)
    shutil.copy2("examples/monitoring.json", stage)
    # A pipe keeps projected data out of the filesystem on both systems.
    source = version(Path("claimloss").read_text())
    first = source.index("    # No directory entry")
    last = source.index("    return code if code", first)
    launcher = stage / "claimloss"
    launcher.write_text(source[:first] + '''    explicit = args.namespace if args.prune and args.namespace else ""
    command = [*engine, "/dev/fd/0", explicit, *targets]
    data = json.dumps(raw, separators=(",", ":")).encode()
    code = subprocess.run(command, input=data).returncode
''' + source[last:])
    launcher.chmod(0o755)
    (stage / "kubectl-claimloss").symlink_to("claimloss")
    return COIL + ["grammar/LICENSE", "document/LICENSE"]


def keepmounts(stage, binary):
    shutil.copy2(binary, stage / "locations")
    # A sibling executable avoids memfd and writable temporary executables.
    storage = Path("storage.py").read_text()
    first = storage.index("    # In the installed zipapp")
    last = storage.index("def checker(", first)
    expected = hashlib.sha256(binary.read_bytes()).hexdigest()
    storage = storage[:first] + f'''    import hashlib
    binary = Path(__loader__.archive).resolve().with_name("locations")
    require(hashlib.sha256(binary.read_bytes()).hexdigest() == "{expected}",
            "install locations and keepmounts together from one archive")
    return binary, ()


''' + storage[last:]
    storage = storage.replace("this processor has no AVX2, which keepmounts needs", "checker stopped on an illegal instruction")
    main = Path("keepmounts").read_text()
    # A Unix socket on macOS does not establish local Linux bind identity.
    def inject(marker, prefix):
        nonlocal main
        if main.count(marker) != 1:
            raise ValueError("changed keepmounts control flow")
        main = main.replace(marker, prefix + marker)

    inject("def check(config, key, service, opts):", """class DesktopBind(Unknown):
    pass


def refuse_bind(rows, kind):
    if sys.platform == "darwin" and any(row.get(kind) == "bind" for row in rows):
        raise DesktopBind("check host folders on the Linux Docker host")


""")
    inject('    project = identifier(config["name"])', """    refuse_bind(service.get("volumes", []), "type")
""")
    inject("    image = local_image(service, name, opts.command)\n", """    for container in found:
        refuse_bind(container["Mounts"], "Type")
""")
    inject("        except Unknown as error:", """        except DesktopBind:
            raise
""")
    inject("    local_host()\n    live = live_root(current)", """    if sys.platform == "darwin":
        raise DesktopBind("check host folders on the Linux Docker host")
""")
    launcher = stage / "keepmounts"
    with launcher.open("xb") as out:
        out.write(b"#!/usr/bin/env -S python3 -I\n")
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("__main__.py", main)
            archive.writestr("storage.py", storage)
            archive.writestr("command.py", version(Path("command.py").read_text()))
    launcher.chmod(0o755)
    return COIL


def runewarn(stage, binary):
    shutil.copy2(binary, stage / "runewarn")
    helper = Path("scripts/runewarn-git").read_text()
    helper = helper.replace('here=$(dirname "$(readlink -f "$0")")', """source=$0
while [[ -L $source ]]; do
    link=$(readlink "$source")
    case $link in /*) source=$link ;; *) source=$(dirname "$source")/$link ;; esac
done
here=$(cd -P "$(dirname "$source")" && pwd)""")
    for array in ("patterns", "flags", "options"):
        helper = helper.replace('"\u0024{' + array + '[@]}"', '${' + array + '[@]+"\u0024{' + array + '[@]}"}')
    target = stage / "runewarn-git"
    target.write_text(helper)
    target.chmod(0o755)
    return ["tools/licenses/unicode.txt"]


if __name__ == "__main__":
    sys.path.insert(0, str(TOOLS))
    from archives import PROGRAMS, batch_helper, git_helper, stem as prefix, unpack
    project, target, program, output, reference = sys.argv[1:]
    pack = {"claimloss": claimloss, "keepmounts": keepmounts, "runewarn": runewarn}.get(project)
    binary = Path(program)
    verify(binary, target)
    stem = f"{prefix(project)}-{TARGETS[target][0]}-unproved"
    dest = Path(output)
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp) / stem
        if pack:
            stage.mkdir()
            shutil.copy2("LICENSE", stage)
            files = pack(stage, binary)
        else:
            original = unpack(Path(reference), Path(temp) / "original")
            original.rename(stage)
            engine = stage / PROGRAMS[project][2]
            verify(engine, "x86_64-unknown-linux-musl")
            shutil.copy2(binary, engine)
            if project == "git-verify-range":
                git_helper(stage)
            if project == "attested" and target.endswith("darwin"):
                batch_helper(stage)
            files = ["_deps/libc-0.2.180/LICENSE-MIT"] if project == "turnabout" else []
        if project == "turnabout":
            shutil.copy2("docs/portable.md", stage / "PORTABLE.md")
        else:
            shutil.copy2(TOOLS / "PORTABLE.md", stage)
        notices(stage, files, target)
        archive = dest / (stem + ".tar.gz")
        with tarfile.open(archive, "x:gz") as tar:
            tar.add(stage, arcname=stem)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        archive.with_suffix(".gz.sha256").write_text(f"{digest}  {archive.name}\n")
        print(archive)
