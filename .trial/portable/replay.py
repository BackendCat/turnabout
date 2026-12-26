"""Record on x86 Linux. Compare raw output bytes, stderr and process status."""
import base64
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def load(blob):
    return json.loads(gzip.decompress(blob))


def native_version(row):
    status, out, err = row
    line = bytes.fromhex(out)
    if status != 0 or err or not line.endswith(b"\n") or line.count(b"\n") != 1:
        raise ValueError("unexpected proved version")
    note = Path(__file__).with_name("version.txt").read_bytes()
    return [0, (line[:-1] + b" " + note).hex(), ""]


def replay(exe, corpus, answers, record=False):
    cases, unix, blobs = load(corpus)

    def content(key):
        data = gzip.decompress(base64.b64decode(blobs[key], validate=True))
        if sha(data) != key:
            raise ValueError("damaged input")
        return data

    if not cases:
        raise ValueError("no comparisons")
    expected = []
    if record:
        if (sys.platform, platform.machine()) != ("linux", "x86_64"):
            raise ValueError("record on x86-64 Linux")
    else:
        fingerprint, expected = load(answers.read_bytes())
        if fingerprint != sha(corpus) or len(expected) != len(cases) + len(unix):
            raise ValueError("different inputs or missing answers")
    linux = sys.platform == "linux"
    rows = cases + (unix if linux else [])
    for n, (args, stdin, files, failed_write) in enumerate(rows):
        with tempfile.TemporaryDirectory() as tmp:
            for name, key in files.items():
                path = Path(tmp) / name
                if not name or Path(name).is_absolute() or ".." in Path(name).parts:
                    raise ValueError("unsafe fixture path")
                path.parent.mkdir(parents=True, exist_ok=True)
                if key == "link":
                    path.symlink_to("plain")
                elif key == "fifo":
                    os.mkfifo(path)
                elif key == "dir":
                    path.mkdir(exist_ok=True)
                elif key == "large":
                    with path.open("xb") as stream:
                        stream.truncate(134217729)
                else:
                    path.write_bytes(content(key))
            sink = subprocess.PIPE
            if failed_write:
                # Darwin has no /dev/full. A closed pipe forces the checked write to fail.
                if linux:
                    sink = os.open("/dev/full", os.O_WRONLY)
                else:
                    r, sink = os.pipe()
                    os.close(r)
            try:
                p = subprocess.run([exe, *args], input=content(stdin), stdout=sink,
                                   stderr=subprocess.PIPE, cwd=tmp, timeout=45)
            finally:
                if failed_write:
                    os.close(sink)
        row = [p.returncode, (p.stdout or b"").hex(), p.stderr.hex()]
        if record:
            expected.append(row)
        elif args == ["--version"] and not failed_write:
            if row != native_version(expected[n]):
                raise ValueError(f"{exe.name} case {n+1}: wrong native version {row}")
        elif row != expected[n]:
            raise ValueError(f"{exe.name} case {n+1} expected {str(expected[n])[:300]}, got {str(row)[:300]}")
    if record:
        answers.write_bytes(gzip.compress(json.dumps([sha(corpus), expected]).encode(), mtime=0))
    print(exe.name, "recorded" if record else "matched", len(rows), "calls, including",
          len(unix) if linux else 0, "Linux byte-name cases", sha(answers.read_bytes()), flush=True)


if __name__ == "__main__":
    operation, program, source, dest = sys.argv[1:]
    if operation not in ("record", "compare"):
        raise ValueError(operation)
    replay(Path(program).resolve(), Path(source).read_bytes(), Path(dest), operation == "record")
