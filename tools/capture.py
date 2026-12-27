"""Runs a program in a terminal of a given size, and saves what the terminal shows as text and as an image.

    capture.py --size 100x30 --seconds 1.5 --keys 'm' --out evidence/knot -- path/to/turnabout model.obj

The terminal here is a small one of our own. It knows only the sequences that the viewer sends, and stops at any other, so a
capture also checks those. Block characters and Braille dots are drawn as shapes, the way that most terminals do.
"""

import argparse
import base64
import fcntl
import os
import pty
import re
import select
import struct
import termios
import time

from PIL import Image, ImageDraw, ImageFont

CELL = (10, 20)
OWN_PAPER = (16, 17, 22)
OWN_INK = (210, 212, 220)
# Only for the saved image.
FONT = os.environ.get("CAPTURE_FONT", "/usr/share/fonts/noto/NotoSansMono-Medium.ttf")
SEQUENCE = re.compile(rb"\x1b\[([?0-9;]*)([A-Za-z])")
# An image, or a part of one, or an order about images: https://sw.kovidgoyal.net/kitty/graphics-protocol
GRAPHICS = re.compile(rb"\x1b_G([^;\x1b]*);?([^\x1b]*)\x1b\\")

# What a terminal says that is asked what it is.
ATTRIBUTES = b"\x1b[?62;22c"

# Parts of a cell as (left, top, right, bottom), in halves across and quarters down.
UL, UR, LL, LR = (0, 0, 1, 2), (1, 0, 2, 2), (0, 2, 1, 4), (1, 2, 2, 4)
BLOCKS = {
    "▀": [UL, UR], "▌": [UL, LL], "▘": [UL], "▝": [UR], "▖": [LL], "▗": [LR], "▚": [UL, LR],
    "▂": [(0, 3, 2, 4)], "▆": [(0, 1, 2, 4)],
}
BLOCK_PIXELS = {
    symbol: {(x, y) for l, t, r, b in parts for x in range(l, r) for y in range(t, b)}
    for symbol, parts in BLOCKS.items()
}
DOTS = [(0, 0), (0, 1), (0, 2), (1, 0), (1, 1), (1, 2), (0, 3), (1, 3)]


class Terminal:
    def __init__(self, columns, rows):
        self.columns, self.rows = columns, rows
        self.clear()
        self.column = self.row = 0
        self.ink, self.paper = OWN_INK, None
        self.modes = {}
        self.images, self.image_parts, self.question = {}, None, False
        self.is_asked_for_attributes = False
        # The last frame may stop anywhere, also inside a sequence.
        self.is_ending = False

    def clear(self):
        self.cells = [[(" ", OWN_INK, None)] * self.columns for _ in range(self.rows)]

    def feed(self, data):
        """Takes whole sequences and gives back the unfinished rest."""
        at = 0
        while at < len(data):
            # The end of a sequence that was cut off, or of none.
            if data[at:at + 2] == b"\x1b\\":
                at += 2
                continue
            if data[at:at + 2] == b"\x1b_":
                found = GRAPHICS.match(data, at)
                if not found:
                    return data[at:]
                self.show(dict(part.split("=") for part in found[1].decode().split(",")), found[2])
                at = found.end()
                continue
            if data[at] == 0x1B:
                found = SEQUENCE.match(data, at)
                if not found:
                    following = data.find(b"\x1b", at + 1)
                    if self.is_ending and following >= 0:
                        at = following
                        continue
                    if len(data) - at > 40:
                        raise SystemExit(f"unknown sequence {data[at:at + 20]!r}")
                    return data[at:]
                self.obey(found[1].decode(), found[2].decode())
                at = found.end()
                continue
            size = 1 if data[at] < 0x80 else 2 if data[at] < 0xE0 else 3 if data[at] < 0xF0 else 4
            if at + size > len(data):
                return data[at:]
            # A flush can split the last glyph as well as a control sequence.
            # Only discard a valid UTF-8 prefix cut off by the exit marker.
            if self.is_ending and size > 1:
                cut = data.find(b"\x1b", at + 1, at + size)
                if cut >= 0:
                    if cut + 1 == len(data):
                        return data[at:]
                    if data[cut:cut + 2] == b"\x1b\\":
                        try:
                            data[at:cut].decode()
                        except UnicodeDecodeError as error:
                            if error.reason == "unexpected end of data" and error.start == 0:
                                at = cut
                                continue
            self.put(data[at:at + size].decode())
            at += size
        return b""

    def show(self, keys, letters):
        if self.image_parts:
            self.image_parts[1] += letters
            keys = {**self.image_parts[0], **keys}
        if "a" not in keys:
            return
        if keys["a"] == "q":
            self.question = True
        elif keys["a"] == "d":
            self.images = {} if keys["d"] == "A" else {i: it for i, it in self.images.items() if i != keys["i"]}
        elif keys["m"] == "1":
            self.image_parts = self.image_parts or [keys, letters]
        else:
            letters = self.image_parts[1] if self.image_parts else letters
            if len(letters) * 3 // 4 < int(keys["s"]) * int(keys["v"]) * 3:
                self.image_parts = None
                return
            size = (int(keys["s"]), int(keys["v"]))
            room = (int(keys["c"]) * CELL[0], int(keys["r"]) * CELL[1])
            pixels = Image.frombytes("RGB", size, base64.b64decode(letters, validate=True))
            self.images[keys["i"]] = (self.column * CELL[0], self.row * CELL[1], pixels.resize(room))
            self.image_parts = None

    def obey(self, parameters, letter):
        numbers = [int(number or 0) for number in parameters.lstrip("?").split(";")]
        if letter == "H":
            self.row, self.column = (number - 1 for number in (numbers if len(numbers) == 2 else (1, 1)))
        elif letter == "J" and numbers == [2]:
            self.clear()
        elif letter in "hl" and parameters.startswith("?"):
            self.modes[numbers[0]] = letter == "h"
            if numbers[0] == 1049 and letter == "h":
                self.clear()
        elif letter == "m":
            self.dress(numbers)
        elif letter == "c" and not parameters:
            self.is_asked_for_attributes = True
        else:
            raise SystemExit(f"unknown sequence CSI {parameters}{letter}")

    def dress(self, numbers):
        if numbers == [0]:
            self.ink, self.paper = OWN_INK, None
        elif numbers == [49]:
            self.paper = None
        elif numbers == [39]:
            self.ink = OWN_INK
        elif numbers[:2] == [38, 2] and len(numbers) == 5:
            self.ink = tuple(numbers[2:])
        elif numbers[:2] == [48, 2] and len(numbers) == 5:
            self.paper = tuple(numbers[2:])
        elif not self.is_ending:
            raise SystemExit(f"unknown colour {numbers}")

    def put(self, symbol):
        if symbol == "\r":
            self.column = 0
        elif symbol == "\n":
            self.row += 1
            if self.row == self.rows:
                self.row -= 1
                self.cells = self.cells[1:] + [[(" ", OWN_INK, None)] * self.columns]
        else:
            if self.column >= self.columns:
                if self.is_ending:
                    return
                raise SystemExit(f"wrote past column {self.columns} of row {self.row}")
            self.cells[self.row][self.column] = (symbol, self.ink, self.paper)
            self.column += 1

    def text(self):
        return "\n".join("".join(cell[0] for cell in row).rstrip() for row in self.cells) + "\n"

    def image(self):
        wide, high = CELL
        image = Image.new("RGB", (self.columns * wide, self.rows * high), OWN_PAPER)
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(FONT, 15)
        for row, cells in enumerate(self.cells):
            for column, (symbol, ink, paper) in enumerate(cells):
                x, y = column * wide, row * high
                if paper:
                    draw.rectangle((x, y, x + wide - 1, y + high - 1), paper)
                if symbol in BLOCKS:
                    for left, top, right, bottom in BLOCKS[symbol]:
                        draw.rectangle((x + left * 5, y + top * 5, x + right * 5 - 1, y + bottom * 5 - 1), ink)
                elif 0x2800 <= ord(symbol) < 0x2900:
                    for bit, (across, down) in enumerate(DOTS):
                        if (ord(symbol) - 0x2800) >> bit & 1:
                            dot = (x + across * 5 + 1, y + down * 5 + 1)
                            draw.ellipse((*dot, dot[0] + 3, dot[1] + 3), ink)
                elif symbol != " ":
                    draw.text((x, y - 1), symbol, ink, font)
        for left, top, pixels in self.images.values():
            image.paste(pixels, (left, top))
        return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", default="100x30")
    parser.add_argument("--seconds", type=float, default=1.0, help="how long to run after the keys")
    parser.add_argument("--keys", default="", help="what to type, with Python escapes; a comma is a pause")
    parser.add_argument("--pixels", action="store_true", help="be a terminal that can show images")
    parser.add_argument("--leave", action="store_true", help="press q at the end and check the terminal's state")
    parser.add_argument("--out", required=True)
    parser.add_argument("command", nargs="+")
    options = parser.parse_args()
    columns, rows = map(int, options.size.split("x"))

    child, host = pty.fork()
    if child == 0:
        time.sleep(0.2)
        os.execv(options.command[0], options.command)
    fcntl.ioctl(host, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, columns * CELL[0], rows * CELL[1]))
    before = termios.tcgetattr(host)

    terminal, rest, total, frames = Terminal(columns, rows), b"", 0, 0

    def watch(seconds):
        nonlocal rest, total, frames
        end = time.time() + seconds
        while time.time() < end:
            if select.select([host], [], [], 0.02)[0]:
                try:
                    data = os.read(host, 1 << 16)
                except OSError:
                    return
                total += len(data)
                frames += data.count(b"\x1b[?2026l")
                rest = terminal.feed(rest + data)
                if terminal.question and options.pixels:
                    os.write(host, b"\x1b_Gi=9;OK\x1b\\")
                if terminal.is_asked_for_attributes:
                    os.write(host, ATTRIBUTES)
                terminal.question = terminal.is_asked_for_attributes = False

    watch(0.7)
    for keys in filter(None, options.keys.split(",")):
        os.write(host, keys.encode().decode("unicode_escape").encode("latin-1"))
        watch(0.12)
    total = frames = 0
    watch(options.seconds)

    with open(options.out + ".txt", "w") as file:
        file.write(terminal.text())
    terminal.image().save(options.out + ".png")
    print(f"{options.out}: {frames} frames and {total / 1e6:.2f} MB in {options.seconds} s")
    if options.leave:
        terminal.is_ending = True
        os.write(host, b"q")
        watch(0.5)
        after = termios.tcgetattr(host)
        still_on = [mode for mode in (1049, 1002, 1006) if terminal.modes.get(mode)]
        print("settings restored:", before == after, "| modes left on:", still_on, "| cursor shown:", terminal.modes.get(25))
    os.close(host)
    _, status = os.waitpid(child, 0)
    if options.leave:
        print("exit status:", os.waitstatus_to_exitcode(status))


if __name__ == "__main__":
    main()
