"""Exercise the portable checks on builder2 or another Linux x86-64 host.

Pass a disposable generated Cargo workspace, an extracted Linux reference
folder and the answers JSON from tests/portable.py record. Use offline
rustc 1.93.0 with the musl target. Run with the same checkout and adapter
used to build the reference. Each case must compile before it can count.
"""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from portable import compare, session

NATIVE = "turnabout/src/native.rs"
MAIN = "turnabout/src/main.rs"
STAGE = "turnabout/src/stage.rs"
CASES = [
    (MAIN, "printed(&frame.text())", "printed(&frame.render())", "data.strip()"),
    (MAIN, "128 + signal.number()", "127 + signal.number()", "p.wait(timeout=3)"),
    (MAIN, "turnabout 0.3.1 Unproved", "turnabout 0.3.1 Verified", 'run("--version")'),
    (NATIVE, "OUTPUT.load(SeqCst) < 0", "false", "closed.returncode"),
    (NATIVE, "w.ws_row, w.ws_col", "w.ws_col, w.ws_row", "hashes == expected"),
    (NATIVE, "raw.c_lflag &= !keys", "raw.c_lflag &= !(keys & !c::ECHO)", "raw[3]"),
    (NATIVE, "raw.c_iflag &= !input", "raw.c_iflag &= !c::ICRNL", "raw[0]"),
    (NATIVE, "c::tcsetattr(1, c::TCSANOW, &before);", "", "restored in (before, pending)"),
    (NATIVE, "c::tcgetattr(fd, &mut current) == 0", "true", "== editing"),
    (NATIVE, "for _ in 0..32 {", "for _ in 0..0 {", "marker in data"),
    ("turnabout/src/terminal.rs", "?1006h", "?1006l", "?1002h"),
    ("turnabout/src/turntable.rs", "from_column as f32", "column as f32", "hashes == expected"),
    ("raisedot/src/screen.rs", "self.number(colour.red as u32)", "self.number(colour.blue as u32)", "hashes == expected"),
    ("turnabout/src/ffmpeg.rs", "-protocol_whitelist file -i file:", "-protocol_whitelist http -i file:", "p.returncode == status"),
    (STAGE, "Event::Key(CTRL_C) |", "Event::Key(42) |", "marker in data"),
    (STAGE, "Event::Key(b'q') |", "Event::Key(b'Q') |", "marker in data"),
]
TARGET = "x86_64-unknown-linux-musl"


def check(work, reference, answers):
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "install"
        shutil.copytree(reference, stage)
        program = stage / "turnabout"

        def build():
            env = dict(os.environ, CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(work / "target"))
            proc = subprocess.run(["cargo", "build", "--release", "--offline", "--target", TARGET],
                                  cwd=work, timeout=120, env=env, capture_output=True)
            if proc.returncode:
                raise RuntimeError(proc.stderr[-2000:])
            shutil.copy2(work / "target" / TARGET / "release/turnabout", program)

        build()
        compare(program, answers, False, False)
        # A shell writing its prompt can hold the nonblocking tty.
        # Make a short write follow two transient errors.
        path = work / NATIVE
        original = path.read_text()
        probe = original.replace("for _ in 0..32 {", "for step in 0..32 {").replace(
            "let n = write(1, &reset[offset..]);",
            """let n = match step {
                0 => EAGAIN, 1 => EINTR, 2 => write(1, &reset[..5]),
                _ => write(1, &reset[offset..]),
            };""")
        assert "match step" in probe
        try:
            path.write_text(probe)
            build()
            session(program, signal.SIGKILL)
            print("recovered from busy tty, interrupt and short write", flush=True)
        finally:
            path.write_text(original)
        for file, old, new, wanted in CASES:
            path = work / file
            original = path.read_text()
            assert original.count(old) == 1, (file, old)
            try:
                path.write_text(original.replace(old, new))
                build()
                try:
                    compare(program, answers, False, False)
                except AssertionError as error:
                    line = traceback.extract_tb(error.__traceback__)[-1].line
                    if wanted not in line:
                        raise
                    print("caught", file, old, "by", wanted, flush=True)
                else:
                    raise AssertionError(("survived", file, old))
            finally:
                path.write_text(original)
        build()
        compare(program, answers, False, False)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("requires Python assertions")
    check(*(Path(arg).resolve() for arg in sys.argv[1:]))
