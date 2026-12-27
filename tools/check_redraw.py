"""Checks that a picture built up from many small changes equals the same picture sent whole, that the program follows the
terminal's size, and that it leaves the terminal as it was.

    check_redraw.py path/to/turnabout [file]
"""

import fcntl
import os
import pty
import select
import signal
import struct
import sys
import termios
import time

from capture import ATTRIBUTES, Terminal

SECOND_SCREEN = 1049


class Run:
    def __init__(self, command, size, cell=(0, 0)):
        """`cell` is the size of a cell in pixels, as a terminal tells it. 0 is what one says that does not know."""
        self.cell = cell
        self.child, self.host = pty.fork()
        if self.child == 0:
            time.sleep(0.2)
            os.execv(command[0], command)
        self.rest = b""
        self.before = termios.tcgetattr(self.host)
        self.resize(size)

    def resize(self, size):
        self.terminal = Terminal(*size)
        fcntl.ioctl(self.host, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], size[0] * self.cell[0], size[1] * self.cell[1]))

    def watch(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            if select.select([self.host], [], [], 0.02)[0]:
                try:
                    self.rest = self.terminal.feed(self.rest + os.read(self.host, 1 << 16))
                except OSError:
                    return
                if self.terminal.is_asked_for_attributes:
                    self.terminal.is_asked_for_attributes = False
                    os.write(self.host, ATTRIBUTES)

    def press(self, keys):
        os.write(self.host, keys)
        self.watch(0.3)

    def leave(self, seconds=2):
        """Presses Ctrl+C, and gives back how the program ended: `None` if it did not."""
        os.write(self.host, b"\x03")
        end = time.time() + seconds
        while time.time() < end:
            self.watch(0.05)
            ended, status = os.waitpid(self.child, os.WNOHANG)
            if ended:
                self.child = None
                return os.waitstatus_to_exitcode(status)
        return None

    def stop(self):
        """For a program that a check has given up on."""
        if self.child:
            os.kill(self.child, signal.SIGKILL)
            os.waitpid(self.child, 0)


def title(run):
    return "".join(cell[0] for cell in run.terminal.cells[-1])


def seen(cell):
    symbol, ink, paper = cell
    return (symbol, None if symbol == " " else ink, paper)


def drawn(terminal):
    """How many cells show something in the rows of the picture, and the text of the row with the keys."""
    *picture, keys = terminal.cells
    shown = sum(seen(cell) != (" ", None, None) for row in picture for cell in row)
    return shown, "".join(cell[0] for cell in keys)


def check(run, look):
    run.watch(0.6)
    run.press(b"m" * look)
    run.watch(1.0)
    run.press(b" ")
    changed = run.terminal

    def resized(size):
        run.resize(size)
        # The new terminal has no modes until the first frame. Mode 2026 ends with the frame.
        end = time.monotonic() + 3
        while run.terminal.modes.get(2026) is not False:
            assert time.monotonic() < end, f"look {look}: no complete frame at {size}"
            run.watch(0.05)
        return run.terminal

    small = resized((40, 12))
    whole = resized((90, 30))

    for name, terminal in [("changed", changed), ("small", small), ("whole", whole)]:
        shown, keys = drawn(terminal)
        assert shown >= 20, f"look {look}: {shown} cells show something in the {name} frame"
        assert "leave" in keys, f"look {look}: no keys in the last row of the {name} frame: {keys!r}"

    different = sum(
        seen(a) != seen(b) for one, other in zip(changed.cells, whole.cells) for a, b in zip(one, other)
    )
    assert different == 0, f"look {look}: {different} cells differ between the changed and the whole frame"

    status = run.leave()
    assert status == 0, f"look {look}: the program ended with {status} after Ctrl+C"
    assert termios.tcgetattr(run.host) == run.before, f"look {look}: the terminal's settings are not back"
    assert not run.terminal.modes.get(SECOND_SCREEN), f"look {look}: the second screen is still there"
    print(f"look {look}: {drawn(whole)[0]} cells drawn, none differs, left in order")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("requires Python assertions")
    for look in range(4):
        run = Run(sys.argv[1:], (90, 30))
        try:
            check(run, look)
        finally:
            run.stop()
