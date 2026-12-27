"""Checks the ways out where they are hard: while a model is drawn that takes minutes, before the terminal has answered, and with a
mouse that still moves. Each has to end the program within a second, with the terminal as it was. Also what tmux keeps of it, if
there is a tmux.

    check_ends.py path/to/turnabout
"""

import fcntl
import os
import pty
import random
import shutil
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

from capture import ATTRIBUTES, Terminal
from check_redraw import SECOND_SCREEN, Run, seen
from glb import write_glb

PROGRAM = os.path.abspath(sys.argv[1])
SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "samples")
YES = b"\x1b_Gi=9;OK\x1b\\"


def check(is_so, message):
    """Unlike `assert`, also with `python -O`."""
    if not is_so:
        raise SystemExit(f"check_ends: {message}")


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
    # Three corners, and a million faces that all lie between them and fill the window.
    write_glb("million.glb", [(-1, -1, 0), (1, -1, 0), (0, 1, 0)], bytes([0, 1, 2]) * 1_000_000)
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


class Blind:
    """Takes everything and only answers, for a window so large that ours would take seconds to follow."""

    def __init__(self):
        self.text = b""
        self.is_asked_for_attributes = False

    def feed(self, data):
        self.text += data
        self.is_asked_for_attributes = b"\x1b[c" in data
        return data[-2:]


def check_many_lines():
    """Long, thin faces give tens of millions of short lines in a large window."""
    chance = random.Random(1)
    places = []
    for _ in range(200_000):
        y, end = chance.uniform(-1, 1), chance.uniform(-0.2, 0.2)
        places += [(-1, y, 0), (1, y + end, 0), (1, y + end * 1e-3, 1e-4)]
    write_glb("thin.glb", places, list(range(len(places))), kind="I")
    for moment in [0.3, 0.9, 1.5, 2.1]:
        run = Run([PROGRAM, "--as", "lines", "thin.glb"], (900, 300))
        run.terminal = Blind()
        try:
            end = time.time() + 20
            while b"leave" not in run.terminal.text:
                check(time.time() < end, "many lines are not shown within 20 s")
                run.watch(0.05)
            run.press(b"++++++")
            run.watch(moment)
            os.write(run.host, b"q")
            check(ended(run, 1) == 0, f"many lines: q does not end it within a second, {moment} s after a key")
        finally:
            run.stop()
    print("many lines in a large window don't hold up the way out")


def check_cut_glyph():
    terminal = Terminal(20, 10)
    terminal.is_ending = True
    end = b"\x1b\\\x1b[?1049l"
    for start in (b"\xe2", b"\xe2\x96"):
        rest = terminal.feed(start + end[:1])
        check(not terminal.feed(rest + end[1:]), "reset after a partial glyph")
    for start in (b"\xff", b"\xe2!"):
        try:
            terminal.feed(start + end)
        except UnicodeDecodeError:
            continue
        check(False, "accepted invalid text")


def check_traces():
    """In true pixels, with the mouse in use: neither stays."""
    for name in ["lake.jpg", "donut.glb"]:
        run = Run([PROGRAM, "--as", "pixels", os.path.join(SAMPLES, name)], (60, 20), (10, 20))
        try:
            wait_for(run, "leave", 5)
            run.press(b"\x1b[<0;10;10M\x1b[<32;12;10M")
            check(run.terminal.images, f"{name} is not shown in true pixels")
            check(run.terminal.modes.get(1002) and run.terminal.modes.get(1006), "it does not ask for the mouse")
            run.terminal.is_ending = True
            check(run.leave() == 0, f"{name}: it does not end well")
            check(not run.terminal.images, f"an image of {name} is left")
            on = [mode for mode, is_on in run.terminal.modes.items() if is_on]
            check(on in ([], [25]), f"these modes are still on after {name}: {on}")
        finally:
            run.stop()
    print("no image is left, and the mouse is the shell's again")


def check_deaf_terminal():
    """One that reads nothing, from the start or from some moment on."""
    for seconds in [0, 1]:
        run = Run([PROGRAM, os.path.join(SAMPLES, "donut.glb")], (200, 50))
        try:
            run.watch(seconds)
            time.sleep(1)
            os.kill(run.child, signal.SIGTERM)
            end = time.time() + 1
            process = 0
            while not process:
                check(time.time() < end, "a terminal that does not read holds it up")
                time.sleep(0.01)
                process, status = os.waitpid(run.child, os.WNOHANG)
            run.child = None
            check(os.waitstatus_to_exitcode(status) == 143, f"it ends with {status}")
            check(termios.tcgetattr(run.host) == run.before, "a terminal that does not read has not its settings back")
        finally:
            run.stop()
    print("a terminal that does not read holds nothing up")


def check_quiet():
    """What does not move costs nothing."""
    for name in ["lake.jpg", "donut.glb"]:
        run = Run([PROGRAM, os.path.join(SAMPLES, name)], (90, 30))
        try:
            wait_for(run, "leave", 5)
            run.press(b" ")
            if name == "donut.glb":
                def view():
                    return [seen(cell) for row in run.terminal.cells[:-1] for cell in row]

                run.press(b"r")
                start = view()
                run.press(b"\x1b[<0;10;10M\x1b[<32;23;10M\x1b[<0;23;10m")
                check(view() != start, "dragging did not turn the model")
                run.press(b"r")
                check(view() == start, "the stopped model is still moving after reset")
            run.watch(0.5)

            def ticks():
                with open(f"/proc/{run.child}/stat") as file:
                    return sum(map(int, file.read().rsplit(")")[1].split()[11:13]))

            before = ticks()
            time.sleep(2)
            check(ticks() - before <= 1, f"{name} takes processor time while it stands still")
            check(not select.select([run.host], [], [], 0)[0], f"{name} is sent again while it stands still")
            check(run.leave() == 0, f"{name}: it does not end well")
        finally:
            run.stop()
    print("a picture that stands still takes no time and sends nothing")


def check_small_windows():
    for size in [(1, 1), (2, 1), (1, 9), (300, 1)]:
        for look in ["blocks", "lines", "pixels"]:
            run = Run([PROGRAM, "--as", look, os.path.join(SAMPLES, "donut.glb")], size)
            try:
                run.watch(0.4)
                run.terminal.is_ending = True
                check(run.leave() == 0, f"{look} in a window of {size}: it does not end well")
            finally:
                run.stop()
    print("the smallest windows do no harm")


def left_at_prompt(name, size, keys, answers):
    """What a shell would read after the program, and how often that asked what the terminal is. `answers` are pairs of a wait and what
    comes then, as over a slow line."""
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
    read_until(b"\0", 1.5)
    os.close(host)
    os.waitpid(child, 0)
    return text.split(b"READY")[-1].decode().strip(), text.count(b"\x1b[c")


def check_late_graphics():
    run = Run([PROGRAM, os.path.join(SAMPLES, "lake.jpg")], (90, 30))
    try:
        wait_for(run, "m blocks", 5)
        run.press(b"m" + YES)
        wait_for(run, "m dots", 2)
        check(not run.terminal.images, "a late answer replaced dots")
        run.press(b"mmm")
        wait_for(run, "m pixels", 2)
        check(run.terminal.images, "the answer did not enable pixels")
        run.press(b"m" + YES)
        wait_for(run, "m blocks", 2)
        check(run.leave() == 0, "leaving after a late answer failed")
    finally:
        run.stop()
        os.close(run.host)


def check_answers():
    drag = b"\x1b[<0;10;10M\x1b[<32;11;10M"
    for name, keys, answers in [
        ("lake.jpg", b"q", [(0, YES + ATTRIBUTES)]),
        ("lake.jpg", b"q", [(0.1, YES), (0.02, ATTRIBUTES)]),
        ("lake.jpg", b"\x03", [(0.1, YES[:5]), (0.03, YES[5:] + ATTRIBUTES)]),
        ("lake.jpg", b"q", [(0.1, YES + ATTRIBUTES), (0.02, ATTRIBUTES)]),
        ("donut.glb", ATTRIBUTES + drag + b"q" + drag * 20, []),
        ("donut.glb", ATTRIBUTES + drag + b"q", [(0.06, drag), (0.06, drag + ATTRIBUTES)]),
        ("donut.glb", ATTRIBUTES, [(0.5, drag + b"q"), (0.06, drag), (0.06, drag + ATTRIBUTES)]),
    ]:
        left, _ = left_at_prompt(name, (90, 30), keys, answers)
        check(not left, f"after {keys!r} and then {answers} the shell gets {left}")
    # Its answer to a last question would come when the program is gone.
    left, questions = left_at_prompt("donut.glb", (90, 30), b"", [(0.4, YES + ATTRIBUTES), (0.4, b"q")])
    check(not left and questions == 1, f"a slow terminal is asked {questions} times, and the shell gets {left}")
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
        check_many_lines()
        check_cut_glyph()
        check_traces()
        check_deaf_terminal()
        check_quiet()
        check_small_windows()
        check_late_graphics()
        check_answers()
        check_tmux()
