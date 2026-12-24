"""Films the viewer in a real Konsole on a hidden display, for the picture in the README.

    film.py path/to/turnabout samples/donut.glb docs/donut.gif

It needs konsole, xvfb-run, dbus-run-session and ffmpeg. Konsole gets settings of its own, so yours stay as they are.
"""

import os
import pty
import select
import subprocess
import sys
import tempfile
import termios
import time
import tty

SIZE = (820, 500)
# The part of the window that has cells.
SHOWN = (778, 420)
# Konsole keeps its toolbar here, so the film leaves out the top.
TOOLBAR = 47
RATE = 10
DRAG = [(35 + step, 12 + step // 16) for step in range(0, 48, 2)]

# What a hand does, as (seconds since the start, bytes).
HAND = (
    [(0.4 + i * 0.05, "\x1b[<64;40;12M") for i in range(4)]
    # From letters straight to blocks.
    + [(5.8, "mmm"), (6.4, "\x1b[<0;35;12M")]
    + [(6.5 + i * 0.07, f"\x1b[<32;{x};{y}M") for i, (x, y) in enumerate(DRAG)]
    + [(8.3, "\x1b[<0;83;15m")]
    + [(9.6, "m"), (10.6, "mm"), (11.6, "m")]
)
SECONDS = 10.3


def play(command):
    """Runs the viewer between Konsole and itself, and presses the keys."""
    old = termios.tcgetattr(0)
    pid, viewer = pty.fork()
    if pid == 0:
        os.execv(command[0], command)
    termios.tcsetwinsize(viewer, termios.tcgetwinsize(0))
    tty.setraw(0)
    start, waiting = time.monotonic(), list(HAND)
    try:
        while True:
            ready, _, _ = select.select([0, viewer], [], [], 0.01)
            if 0 in ready:
                os.write(viewer, os.read(0, 65536))
            if viewer in ready:
                left = os.read(viewer, 65536)
                while left:
                    left = left[os.write(1, left):]
            while waiting and time.monotonic() - start > waiting[0][0]:
                os.write(viewer, waiting.pop(0)[1].encode())
    except OSError:
        pass
    termios.tcsetattr(0, termios.TCSADRAIN, old)


def film(viewer, model, out):
    here = os.path.abspath(__file__)
    with tempfile.TemporaryDirectory() as home:
        os.makedirs(f"{home}/share/konsole")
        with open(f"{home}/share/konsole/Film.profile", "w") as profile:
            profile.write(
                "[General]\nName=Film\nParent=FALLBACK/\n[Appearance]\nColorScheme=Film\nFont=Noto Sans Mono,8\n"
                "[Scrolling]\nScrollBarPosition=2\n[Terminal Features]\nBlinkingCursorEnabled=false\n"
            )
        with open(f"{home}/share/konsole/Film.colorscheme", "w") as colours:
            colours.write(
                "[General]\nDescription=Film\n[Background]\nColor=16,17,22\n[Foreground]\nColor=210,212,220\n"
            )
        with open(f"{home}/konsolerc", "w") as settings:
            settings.write(
                "[Desktop Entry]\nDefaultProfile=Film.profile\n[KonsoleWindow]\nRememberWindowSize=false\n"
            )
        environment = {key: value for key, value in os.environ.items() if key != "WAYLAND_DISPLAY"}
        environment |= {"XDG_CONFIG_HOME": home, "XDG_DATA_HOME": f"{home}/share", "QT_QPA_PLATFORM": "xcb"}
        width, height = SIZE
        script = (
            f'konsole --separate --hide-menubar --hide-tabbar --fullscreen -e "$0" "$1" --play "$2" --as ascii "$3" & '
            f"sleep 3.5; ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -framerate {RATE} -video_size {width}x{height}"
            f' -i "$DISPLAY+0,{TOOLBAR}" -t {SECONDS - 0.5} "$4/film.mkv" -c:v ffv1; kill %1'
        )
        subprocess.run(
            ["timeout", "-k", "3", "60", "xvfb-run", "-a", "-s", f"-screen 0 {width}x{height + TOOLBAR}x24", "dbus-run-session"]
            + ["bash", "-c", script, sys.executable, here, os.path.abspath(viewer), os.path.abspath(model), home],
            env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        width, height = SHOWN
        palette = f"crop={width}:{height}:0:0,split[a][b];[a]palettegen=max_colors=48:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{home}/film.mkv", "-vf", palette, out], check=True)


if __name__ == "__main__":
    if sys.argv[1] == "--play":
        play(sys.argv[2:])
    else:
        film(*sys.argv[1:])
