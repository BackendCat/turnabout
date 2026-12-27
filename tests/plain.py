"""One text frame agrees with the existing coloured ASCII drawing."""
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

if not __debug__:
    raise SystemExit("requires Python assertions")

program = Path(sys.argv[1]).resolve()
samples = Path(__file__).resolve().parents[1] / "samples"


def run(*args, data=b"", status=0):
    p = subprocess.run([program, "--size", "40x20", *args], timeout=20, capture_output=True, input=data)
    assert p.returncode == status, (args, p.returncode, p.stderr)
    return p.stdout


film = b"YUV4MPEG2 W16 H16 F25:1 C420jpeg\nFRAME\n" + bytes([235]) * 256 + bytes([128]) * 128
for args, data in [([], b""), ([samples / "lake.png"], b""), ([samples / "lake.jpg"], b""),
                   ([samples / "rocket.glb"], b""), (["-"], film)]:
    plain = run("--plain", *args, data=data)
    if not args:
        assert list(map(len, plain.splitlines())) == [40] * 20
    coloured = run("--print", "--as", "ascii", *args, data=data)
    assert b"\x1b[" in coloured
    assert plain == re.sub(rb"\x1b\[[0-9;]*m", b"", coloured)
    assert plain.endswith(b"\n") and plain.strip()
    assert all(b == 10 or 32 <= b <= 126 for b in plain)
    assert plain == run("--as", "ascii", "--plain", *args, data=data)
# The byte order mark of some Windows editors changes nothing.
triangle = {"obj": b"v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
            "stl": b"solid t\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid t\n"}
with tempfile.TemporaryDirectory() as folder:
    # Escaping an ASCII letter in a JSON key keeps every part of the model.
    rocket = samples / "rocket.glb"
    data = rocket.read_bytes()
    length, = struct.unpack_from("<I", data, 12)
    text = data[20:20 + length]
    assert b'"mesh"' in text
    escaped = text.replace(b'"mesh"', br'"\u006Desh"').replace(b'"POSITION"', br'"P\u004fSITION"')
    escaped += b" " * (-len(escaped) % 4)
    total = len(data) + len(escaped) - length
    model = Path(folder, "escaped.glb")
    model.write_bytes(data[:8] + struct.pack("<II", total, len(escaped)) + b"JSON" + escaped + data[20 + length:])
    assert run("--plain", model) == run("--plain", rocket)

    # An unused position must not shrink the visible triangle.
    small = Path(folder, "small.obj")
    side = 2**-100
    face = f"v 0 0 0\nv {side} 0 0\nv 0 {side} 0\nf 1 2 3\n"
    small.write_text(face)
    shown = run("--plain", small)
    small.write_text(face + f"v {2**50} 0 0\n")
    assert shown.strip() and run("--plain", small) == shown

    for end, text in triangle.items():
        model = Path(folder, "model." + end)
        model.write_bytes(text)
        shown = run("--plain", model)
        assert shown.strip() and shown.endswith(b"\n"), end
        model.write_bytes(b"\xef\xbb\xbf" + text)
        assert run("--plain", model) == shown, end
    marked = Path(folder, "indented.stl")
    marked.write_bytes(b"\xef\xbb\xbf  " + triangle["stl"])
    assert run("--plain", marked) == run("--plain", Path(folder, "model.stl"))

    # A binary header may start just like marked text.
    binary = Path(folder, "binary.stl")
    face = struct.pack("<I12fH", 1, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0)
    binary.write_bytes(b" " * 80 + face)
    shown = run("--plain", binary)
    assert shown.strip() and shown.endswith(b"\n")
    binary.write_bytes(b"\xef\xbb\xbfsolid ".ljust(80, b" ") + face)
    assert run("--plain", binary) == shown
for args in [("--as", "dots", "--plain"), ("--plain", "--as", "pixels")]:
    assert not run(*args, status=1)
print("built-in, PNG, JPEG, GLB, Y4M, marked text models and conflicting looks passed")
