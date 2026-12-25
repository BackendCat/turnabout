"""Checks the ways out where they are hard: while a model is drawn that takes minutes, before the terminal has answered, and with a
mouse that still moves. Each has to end the program within a second, with the terminal as it was. Also what tmux keeps of it, if
there is a tmux.

    check_ends.py path/to/turnabout
"""

import fcntl
import json
import os
import pty
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

from capture import ATTRIBUTES
from check_redraw import SECOND_SCREEN, Run

PROGRAM = os.path.abspath(sys.argv[1])
SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "samples")
YES = b"\x1b_Gi=9;OK\x1b\\"


def check(is_so, message):
    """Unlike `assert`, also with `python -O`."""
    if not is_so:
        raise SystemExit(f"check_ends: {message}")


def write_million_faces(name):
    """Three corners, and a million faces that all lie between them and fill the window."""
    places = struct.pack("<9f", -1, -1, 0, 1, -1, 0, 0, 1, 0)
    indices = bytes([0, 1, 2]) * 1_000_000
    scene = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
        "buffers": [{"byteLength": len(places) + len(indices)}],
        "bufferViews": [{"buffer": 0, "byteLength": len(places)},
                        {"buffer": 0, "byteOffset": len(places), "byteLength": len(indices)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                      {"bufferView": 1, "componentType": 5121, "count": len(indices), "type": "SCALAR"}],
    }
    text = json.dumps(scene).encode()
    text += b" " * (-len(text) % 4)
    body = places + indices + b"\0" * (-(len(places) + len(indices)) % 4)
    with open(name, "wb") as file:
        file.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)))
        file.write(struct.pack("<I4s", len(text), b"JSON") + text)
        file.write(struct.pack("<I4s", len(body), b"BIN\0") + body)


def title(run):
    return "".join(cell[0] for cell in run.terminal.cells[-1])


def wait_for(run, words, seconds):
    end = time.time() + seconds
    while words not in title(run):
        check(time.time() < end, f"no {words!r} within {seconds} s; the last row is {title(run)!r}")
        run.watch(0.05)


def ended(run, seconds):
    """How it ended, and `None` if it did not in this time."""
    end = time.time() + seconds
    while time.time() < end:
        run.watch(0.02)
        process, status = os.waitpid(run.child, os.WNOHANG)
        if process:
            run.child = None
            return os.waitstatus_to_exitcode(status)
        time.sleep(0.01)
    return None


def check_large():
    write_million_faces("million.glb")
    ways = [("q", b"q", 0), ("Ctrl+C", b"\x03", 0), ("Escape", b"\x1b", 0), ("SIGTERM", signal.SIGTERM, 143),
            ("SIGINT", signal.SIGINT, 130), ("a closed window", None, None)]
    for look in ["blocks", "lines"]:
        for name, way, wanted in ways:
            run = Run([PROGRAM, "--as", look, "million.glb"], (110, 40))
            try:
                wait_for(run, "too much to draw", 20)
                shown = sum(cell[0] != " " or cell[2] is not None for row in run.terminal.cells[:-1] for cell in row)
                check(shown > 100, f"{look}: only {shown} cells show something of a model that is too large")
                run.watch(0.3)
                run.terminal.is_ending = True
                if way is None:
                    os.close(run.host)
                    end = time.time() + 1
                    while not os.waitpid(run.child, os.WNOHANG)[0]:
                        check(time.time() < end, f"{look}: it goes on for a second after {name}")
                        time.sleep(0.01)
                    run.child = None
                    continue
                os.write(run.host, way) if isinstance(way, bytes) else os.kill(run.child, way)
                status = ended(run, 1)
                check(status == wanted, f"{look}: {name} gives {status} within a second")
                check(termios.tcgetattr(run.host) == run.before, f"{look}: the settings are not back after {name}")
                check(not run.terminal.modes.get(SECOND_SCREEN), f"{look}: the second screen is still there after {name}")
            finally:
                run.stop()
    print("a million faces are shown in part, and each way out works within a second")


def left_at_prompt(name, size, keys, answers):
    """What a shell would read after the program: some bytes may come late, as over a slow line."""
    line = '"$0" "$1"; stty -icanon -echo min 0 time 5; printf READY; dd bs=1000 count=1 2> /dev/null | od -An -c'
    child, host = pty.fork()
    if child == 0:
        time.sleep(0.2)
        os.execv("/bin/sh", ["/bin/sh", "-c", line, PROGRAM, os.path.join(SAMPLES, name)])
    fcntl.ioctl(host, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], 0, 0))
    text = b""

    def read_until(words, seconds):
        nonlocal text
        end = time.time() + seconds
        while words not in text and time.time() < end:
            try:
                text += os.read(host, 1 << 16)
            except OSError:
                return

    read_until(b"leave", 5)
    os.write(host, keys)
    for delay, answer in answers:
        time.sleep(delay)
        os.write(host, answer)
    read_until(b"READY", 3)
    start = len(text)
    read_until(b"\0", 1.5)
    os.close(host)
    os.waitpid(child, 0)
    return text[start:].split(b"READY")[-1].decode().strip()


def check_answers():
    drag = b"\x1b[<0;10;10M\x1b[<32;11;10M"
    for name, keys, answers in [
        ("lake.jpg", b"q", [(0, YES + ATTRIBUTES)]),
        ("lake.jpg", b"q", [(0.1, YES), (0.02, ATTRIBUTES)]),
        ("lake.jpg", b"\x03", [(0.1, YES[:5]), (0.03, YES[5:] + ATTRIBUTES)]),
        ("donut.glb", ATTRIBUTES + drag + b"q" + drag * 20, []),
    ]:
        left = left_at_prompt(name, (90, 30), keys, answers)
        check(not left, f"after {keys!r} and then {answers} the shell gets {left}")
    print("nothing that the terminal says is left for the shell")


def check_tmux():
    tmux = shutil.which("tmux")
    if not tmux:
        print("no tmux here, so what it keeps is not checked")
        return
    own = {name: value for name, value in os.environ.items() if name not in ("TMUX", "TMUX_PANE")}

    def ask(*words):
        return subprocess.run([tmux, "-S", "socket", "-f", "/dev/null", *words], env=own, capture_output=True, text=True).stdout.strip()

    ask("new-session", "-d", "-x", "90", "-y", "30", "/bin/sh")
    try:
        ask("select-pane", "-T", "mine")
        for name in ["donut.glb", "lake.jpg"]:
            ask("send-keys", f"'{PROGRAM}' '{os.path.join(SAMPLES, name)}'", "Enter")
            end = time.time() + 5
            while "leave" not in ask("capture-pane", "-p"):
                check(time.time() < end, f"{name} is not shown in tmux")
                time.sleep(0.05)
            for keys in ["", "q"]:
                if keys:
                    ask("send-keys", keys)
                time.sleep(0.5)
                kept = ask("display-message", "-p", "#{pane_title}")
                check(kept == "mine", f"{name} renames a pane of tmux to {kept!r}")
    finally:
        ask("kill-server")
    print("a pane of tmux keeps its name")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        check_large()
        check_answers()
        check_tmux()
