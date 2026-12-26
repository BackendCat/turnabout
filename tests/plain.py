"""One text frame agrees with the existing coloured ASCII drawing."""
from pathlib import Path
import re
import subprocess
import sys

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
    coloured = run("--print", "--as", "ascii", *args, data=data)
    assert b"\x1b[" in coloured
    assert plain == re.sub(rb"\x1b\[[0-9;]*m", b"", coloured)
    assert plain.endswith(b"\n") and plain.strip()
    assert all(b == 10 or 32 <= b <= 126 for b in plain)
    assert plain == run("--as", "ascii", "--plain", *args, data=data)
for args in [("--as", "dots", "--plain"), ("--plain", "--as", "pixels")]:
    assert not run(*args, status=1)
print("built-in, PNG, JPEG, GLB, Y4M and conflicting looks passed")
