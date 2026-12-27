"""Compare installed archives. No terminal, font or image library required."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
from time import monotonic

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
DONUT = "samples/donut.glb"
CLEAR = b"\x1b[?2026h\x1b[0m\x1b[2J"
END = b"\x1b[0m\x1b[?2026l"
LEAVE = b"\x1b[?25h\x1b[?1049l"
FILM = b"YUV4MPEG2 W16 H16 F25:1 C420jpeg\nFRAME\n" + bytes([235]) * 256 + bytes([128]) * 128
VERSION = b"turnabout 0.3.5"
MARK = b" Unproved means this build lacks Rattle's compiler proof."


def frames(program, record):
    def run(*args, data=b"", status=0, env=None):
        p = subprocess.run([program, *args], cwd=program.parent, timeout=20, env=env,
                           capture_output=True, input=data)
        assert p.returncode == status, (args, p.returncode, p.stderr[:300])
        return p.stdout

    assert run("--version") == VERSION + (b"" if record else MARK) + b"\n"
    assert run("--licenses") == (program.parent / "LICENSES-OF-OTHERS.txt").read_bytes()
    assert not run("--plain", "--as", "dots", status=1)
    closed = subprocess.run(["/bin/sh", "-c", 'exec "$0" --plain >&-', program],
                            capture_output=True, timeout=10)
    assert closed.returncode == 1 and b"standard output is closed" in closed.stderr
    for name in ("knot", DONUT, "samples/rocket.glb", "gear.stl", "vase.obj", "lake.png", "lake.jpg", "-"):
        args = [] if name == "knot" else [name if "/" in name or name == "-" else SAMPLES / name]
        for look in ("plain", "ascii", "blocks", "dots", "lines"):
            if look == "lines" and name in ("lake.png", "lake.jpg", "-"):
                continue
            mode = ["--plain"] if look == "plain" else ["--print", "--as", look]
            data = run("--size", "48x16", *mode, *args, data=FILM if name == "-" else b"")
            assert data.strip() and (b"\x1b[" in data) == (look != "plain"), (name, look)
            yield name + "/" + look, data

    # A stand-in verifies the inherited file and both allowlists on hosts without ffmpeg.
    with tempfile.TemporaryDirectory() as tmp:
        fake = Path(tmp) / "ffmpeg"
        source = Path(tmp) / "a %02d.mp4"
        source.write_bytes(b"turnabout-test-file")
        fake.write_text("""#!/bin/sh
set -eu
case " $* " in
  *" -format_whitelist mov,"*" -protocol_whitelist file -i file:$INPUT "*) ;;
  *) exit 11 ;;
esac
test "$(cat "$INPUT")" = turnabout-test-file
cat "$FRAME"
""")
        fake.chmod(0o755)
        frame = Path(tmp) / "film"
        frame.write_bytes(FILM)
        env = dict(os.environ, INPUT="/dev/fd/0" if sys.platform == "darwin" else "/proc/self/fd/0",
                   FRAME=str(frame), PATH=tmp + ":/usr/bin:/bin")
        assert run("--plain", source, env=env) == run("--plain", "-", data=FILM)


def resize(slave, width, height):
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", height, width, 0, 0))


def session(program, end, model=True, fps=None, takeover=False):
    master, slave = os.openpty()
    resize(slave, 110, 34)
    before = termios.tcgetattr(slave)
    flags = fcntl.fcntl(slave, fcntl.F_GETFL)
    args = [program, DONUT] if model else [program]
    if fps:
        args[1:1] = ["--as", fps]
    p = subprocess.Popen(args, cwd=program.parent, stdin=slave, stdout=slave, stderr=slave,
                         env={"TERM": "xterm-256color", "HOME": str(program.parent), "PATH": "/usr/bin:/bin"},
                         start_new_session=True)

    def receive(marker, seconds=6):
        data = bytearray()
        deadline = monotonic() + seconds
        while monotonic() < deadline and len(data) < 16_000_000:
            if select.select([master], [], [], 0.05)[0]:
                data.extend(os.read(master, 65536))
                if marker in data:
                    break
            elif p.poll() is not None and end != signal.SIGKILL:
                break
        assert marker in data, (marker, p.poll(), data[:100], data[-100:])
        return bytes(data)

    def draw(keys):
        os.write(master, keys + b"\x0c")
        data = receive(END)
        while CLEAR not in data or END not in data.rsplit(CLEAR, 1)[1]:
            data += receive(END)
            assert len(data) < 2_000_000
        return data.rsplit(CLEAR, 1)[1].split(END, 1)[0]

    result = {}
    try:
        data = receive(END)
        assert b"\x1b[?1049h\x1b[?25l" in data and b"\x1b[?1002h\x1b[?1006h" in data
        assert b"38;2;" in data or b"48;2;" in data
        raw = termios.tcgetattr(slave)
        assert not raw[3] & (termios.ICANON | termios.ECHO | termios.ISIG)
        assert not raw[0] & (termios.ICRNL | termios.IXON)
        assert fcntl.fcntl(slave, fcntl.F_GETFL) == flags
        os.write(master, b"\x1b[?62;22c")
        if fps:
            receive(END)
            start = monotonic()
            count = 0
            while monotonic() - start < 4:
                count += receive(END).count(END)
            rate = count / (monotonic() - start)
            print(f"{'knot' if not model else 'donut'} 110x34 {fps} {rate:.2f} frames/s", flush=True)
        elif end == b"q":
            result["stopped"] = draw(b" r")
            resize(slave, 83, 27)
            p.send_signal(signal.SIGWINCH)
            changed = receive(END)
            assert CLEAR in changed
            result["resized"] = draw(b"")
            result["drag"] = draw(b"\x1b[<0;25;12M\x1b[<32;48;15M")
            result["look"] = draw(b"m")
            assert len(set(result.values())) == len(result)
        if takeover:
            # Simulate a shell that already started editing its next line.
            # Keep echo and canonical input off, as readline does.
            p.send_signal(signal.SIGSTOP)
            assert os.WIFSTOPPED(os.waitpid(p.pid, os.WUNTRACED)[1])
            editing = termios.tcgetattr(slave)
            editing[3] |= termios.ISIG
            editing[6][termios.VMIN] = 1
            termios.tcsetattr(slave, termios.TCSANOW, editing)
            editing = termios.tcgetattr(slave)
        if isinstance(end, bytes):
            os.write(master, end)
            code = 0
        else:
            p.send_signal(end)
            code = -end if end == signal.SIGKILL else 128 + end
        trailing = receive(LEAVE)
        assert b"\x1b[?1006l\x1b[?1002l" in trailing
        assert p.wait(timeout=3) == code, (end, p.returncode)
        if takeover:
            assert termios.tcgetattr(slave) == editing, "overwrote the shell's settings"
            return result
        # Darwin marks input pending on the return to canonical mode.
        # Check every other flag now and the entire state after one line.
        pending = before.copy()
        if sys.platform == "darwin":
            pending[3] |= getattr(termios, "PENDIN", 0x20000000)
        deadline = monotonic() + 2
        while termios.tcgetattr(slave) not in (before, pending) and monotonic() < deadline:
            select.select([], [], [], 0.01)
        restored = termios.tcgetattr(slave)
        assert restored in (before, pending), (before, restored)
        if restored != before:
            print("PENDIN set before the first line", flush=True)
        os.write(master, b"echo OK\n")
        assert select.select([slave], [], [], 1)[0] and os.read(slave, 64) == b"echo OK\n"
        receive(b"echo OK")
        assert termios.tcgetattr(slave) == before, (before, termios.tcgetattr(slave))
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(timeout=3)
        os.close(slave)
        os.close(master)
    return result


def compare(program, answers, record, measure=True):
    images = dict(frames(program, record))
    for end in [b"q", b"\x03", signal.SIGINT, signal.SIGTERM] + ([] if record else [signal.SIGKILL]):
        images.update(session(program, end))
        print(f"tty restored after {end!r}", flush=True)
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in images.items()}
    if record:
        answers.write_text(json.dumps(hashes, sort_keys=True) + "\n")
    else:
        session(program, signal.SIGKILL, takeover=True)
        print("kept the shell's editing mode", flush=True)
        expected = json.loads(answers.read_bytes())
        assert hashes == expected, [k for k in hashes.keys() | expected.keys() if hashes.get(k) != expected.get(k)]
    print(len(images), "exact frames", "recorded" if record else "matched", flush=True)
    if measure:
        for model in (False, True):
            session(program, b"q", model, "blocks")
        session(program, b"q", True, "ascii")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("requires Python assertions")
    stage, path, mode = sys.argv[1:]
    assert mode in ("record", "compare")
    compare(Path(stage).resolve() / "turnabout", Path(path), mode == "record")
