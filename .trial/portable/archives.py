"""Use the tag's proved archive for examples, attribution and reference executables."""
import hashlib
from pathlib import Path
import re
import shutil
import tarfile

# repo, Bazel module or graph, rustc executable, installed engine
PROGRAMS = {
    "turnabout": ("turnabout", "turnabout", "turnabout"),
    "claimloss": ("claims", "claimloss-core", "claimloss-core"),
    "keepmounts": ("mounts", "locations", "locations"),
    "runewarn": ("runewarn", "scanner", "runewarn"),
    "layertrail": ("layertrail", "layertrail", "layertrail"),
    "sigma-hits": ("sigma-hits", "sigma_hits", "sigma-hits"),
    "evtx": ("evtx", "evtx", "evtx"),
    "aptlint": ("aptlint", "cli", "aptlint"),
    "git-verify-range": ("git-verify-range", "checker", "git-verify-range-checker"),
    "dkim": ("dkim", "dkim_check", "dkim-check"),
    "attested": ("attested", "attested_cli", "attested"),
}


def stem(app):
    module = Path("MODULE.bazel").read_text()
    version, = re.findall(r'\bversion = "(\d+\.\d+\.\d+)"', module.split(")", 1)[0])
    return ("dkim-check" if app == "dkim" else app) + "-" + version


def unpack(archive, dest):
    actual = hashlib.sha256(archive.read_bytes()).hexdigest()
    if archive.with_suffix(".gz.sha256").read_text().split() != [actual, archive.name]:
        raise ValueError("archive checksum")
    top = archive.name[:-7]
    dest.mkdir(parents=True, exist_ok=False)
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            path = Path(member.name)
            if path.parts[:1] != (top,) or ".." in path.parts:
                raise ValueError(member.name)
            file = dest / path
            file.parent.mkdir(parents=True, exist_ok=True)
            if member.isdir():
                file.mkdir(exist_ok=True)
            elif member.isfile():
                with file.open("xb") as output:
                    shutil.copyfileobj(tar.extractfile(member), output)
                file.chmod(member.mode & 0o755)
            elif member.issym() and path.parts == (top, "kubectl-claimloss") and member.linkname == "claimloss":
                file.symlink_to("claimloss")
            else:
                raise ValueError("unexpected archive member " + member.name)
    return dest / top


def git_helper(stage):
    script = stage / "git-verify-range"
    source = script.read_text()

    def change(old, new, count=1):
        nonlocal source
        if source.count(old) != count:
            raise ValueError("changed Git launcher")
        source = source.replace(old, new)

    change('realpath -- "$0"', '''/usr/bin/python3 -I -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$0"''', 2)
    change('realpath -e -- "$common"', 'cd -P -- "$common" && pwd -P')
    change("mktemp -d)", 'mktemp -d "\u0024{TMPDIR:-/tmp}/verify.XXXXXXXX")')
    for name, flag in [("signers", "c"), ("bases", "l"), ("new", "l"), ("verdict", "l")]:
        old = f"wc -{flag} <{name}"
        change(old, old + " | tr -d ' '")
    change('base64 -d <<<"$key" | sha256sum | head -c 64 | tr a-f A-F | basenc --base16 -d | base64 | tr -d =',
           '''/usr/bin/python3 -I -c 'import base64 as b, hashlib as h, sys;print(b.b64encode(h.sha256(b.b64decode(sys.argv[1], validate=True)).digest()).decode().rstrip("="))' "$key"''')
    script.write_text(source)


def batch_helper(stage):
    # macOS ships Bash 3 and BSD stat. Keep the inventory before all I/O.
    script = stage / "attested-batch"
    source = script.read_text()
    start = source.index("    local file id")
    end = source.index("\n}", start)
    source = source[:start] + '''    python3 -I - "$@" <<'PY'
import os, sys, stat
seen = {}
for name in sys.argv[1:]:
    if "\\n" in name or "\\r" in name:
        print("line break in file name:", repr(name), file=sys.stderr)
        sys.exit(3)
    try:
        info = os.stat(name)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError
    except (OSError, ValueError):
        print("expected a regular file:", repr(name), file=sys.stderr)
        sys.exit(2)
    key = info.st_dev, info.st_ino
    if key in seen:
        print("file named twice:", seen[key], "and", name, file=sys.stderr)
        sys.exit(3)
    seen[key] = name
PY''' + source[end:]
    for old, new in [
        ('sha256sum <', 'shasum -a 256 <'),
        ('temp=$(mktemp -- "$file.attestation.XXXXXXXX")',
         'case $file in -*) file=./$file ;; esac\n            temp=$(mktemp "$file.attestation.XXXXXXXX")'),
        ('ln -T --', """python3 -I -c 'import os,sys;os.link(*sys.argv[1:])'"""),
        ('readlink -f "$0"', """python3 -I -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$0" """),
    ]:
        if source.count(old) != 1:
            raise ValueError("changed batch helper")
        source = source.replace(old, new)
    script.write_text(source)
