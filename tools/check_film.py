"""Checks films that the program opens by name: that names arrive whole and no other file is read, what it says when something is
wrong, the colours, the jumps, and that every way out leaves no ffmpeg and the terminal as it was. Needs ffmpeg.

    check_film.py path/to/turnabout [--rescue]  (use --rescue for the optional build)
"""

import os
import signal
import subprocess
import sys
import tempfile
import termios
import time

from capture import BLOCKS, Terminal
from check_redraw import SECOND_SCREEN, Run

PROGRAM = os.path.abspath(sys.argv[1])
RIGHT, LEFT = b"\x1b[C", b"\x1b[D"
NAMES = ["my film.mp4", "it's `$HOME`.mp4", "-y.mp4", "a:b.mp4", "\x1b[2J\n.mp4", "\u6e56.mp4", os.fsdecode(b"\xff.mp4")]
PIPE = "-pix_fmt yuv420p -f yuv4mpegpipe -"
# The colours by their ten seconds in `colours.mp4`.
COLOURS = [(255, 0, 0), (0, 128, 0), (0, 0, 255), (255, 255, 0)]
# The start of a film of one grey frame, for a script that stands in for ffmpeg.
GREY = "printf 'YUV4MPEG2 W4 H4 F10:1 C420\\nFRAME\\n%s' dddddddddddddddd________"


def check(is_so, message):
    """Unlike `assert`, also with `python -O`."""
    if not is_so:
        raise SystemExit(f"check_film: {message}")


def make(options, name):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *options.split(" "), name], check=True)


def printed(name, **environment):
    command = [PROGRAM, "--print", "--size", "40x12", name]
    return subprocess.run(command, capture_output=True, timeout=20, env={**os.environ, **environment})


def script(text):
    """A PATH in which this script is ffmpeg."""
    folder = os.path.abspath(tempfile.mkdtemp(dir="."))
    with open(f"{folder}/ffmpeg", "w") as file:
        file.write(f"#!/bin/sh\n{text}\n")
    os.chmod(f"{folder}/ffmpeg", 0o755)
    return f"{folder}:{os.environ['PATH']}"


def parts(cell):
    """The colours of a cell in halves across and quarters down."""
    symbol, ink, paper = cell
    covered = {(x, y) for l, t, r, b in BLOCKS.get(symbol, []) for x in range(l, r) for y in range(t, b)}
    return [(ink if (x, y) in covered else paper) or (0, 0, 0) for x in range(2) for y in range(4)]


def are_near(one, other):
    """Whether two pictures are the same but for rounding."""
    pairs = [(a, b) for c, d in zip(one, other, strict=True) for a, b in zip(parts(c), parts(d))]
    return sum(max(abs(x - y) for x, y in zip(a, b)) for a, b in pairs) < 3 * len(pairs)


def printed_cells(text):
    terminal = Terminal(80, 40)
    terminal.feed(text.replace(b"\n", b"\r\n"))
    return [cell for row in terminal.cells for cell in row]


def title(run):
    return "".join(cell[0] for cell in run.terminal.cells[-1])


def middle(run):
    return parts(run.terminal.cells[15][45])[0]


def shows(run, colour):
    return max(abs(a - b) for a, b in zip(middle(run), colour)) < 12


def wait_for(run, is_so, seconds=10):
    end = time.time() + seconds
    while not is_so():
        check(time.time() < end, f"waited in vain; the last row is {title(run)!r}")
        run.watch(0.03)


def children(run):
    with open(f"/proc/{run.child}/task/{run.child}/children") as file:
        found = [int(child) for child in file.read().split()]
    if sys.argv[2:] == ["--rescue"]:
        # In a portable build one copy of the viewer watches the tty until
        # we quit. Count decoders here. family() still checks every exit.
        helpers = []
        for pid in found:
            try:
                if os.path.samefile(f"/proc/{pid}/exe", PROGRAM):
                    helpers.append(pid)
            except FileNotFoundError:
                pass
        check(len(helpers) == 1, f"expected one terminal helper, got {helpers}")
        found.remove(helpers[0])
    return found


def is_gone(process):
    return not os.path.exists(f"/proc/{process}")


def wait_gone(processes, message):
    end = time.time() + 5
    while not all(map(is_gone, processes)):
        check(time.time() < end, message)
        time.sleep(0.01)


def started(name, path=None):
    """Runs until the first picture."""
    before = os.environ["PATH"]
    os.environ["PATH"] = path or before
    run = Run([PROGRAM, name], (90, 30))
    os.environ["PATH"] = before
    wait_for(run, lambda: "leave" in title(run))
    return run


def leave(run):
    # A frame may be cut off.
    run.terminal.is_ending = True
    status = run.leave()
    check(status == 0, f"it ended with {status} after Ctrl+C")


def check_names():
    plain = subprocess.run(["sh", "-c", f"ffmpeg -nostdin -v fatal -i film.mp4 {PIPE} | \"$0\" --size 40x12 -", PROGRAM],
                           capture_output=True).stdout
    check(len(plain) > 1000, "no film through a pipe")
    os.mkdir("empty")
    for name in NAMES:
        os.link("film.mp4", name)
        check(are_near(printed_cells(printed(name).stdout), printed_cells(plain)), f"{name!r} is shown otherwise than by a pipe")
        without = printed(name, PATH=os.path.abspath("empty"))
        check(without.returncode == 1 and not without.stdout, f"{name!r} without ffmpeg gives {without}")
        line = without.stderr.decode().split("\n\n")[1].strip() + " --size 40x12"
        pasted = subprocess.run(["bash", "-c", line], capture_output=True).stdout
        check(pasted == plain, f"the line for {name!r} does not work: {line}")
    print(f"{len(NAMES)} odd names are shown, and so are the lines to paste")


def check_other_files():
    """A file shows itself, or nothing."""
    make("-f lavfi -i color=blue:size=64x64 -frames:v 1 -update 1", "blue.bmp")
    make("-f lavfi -i color=red:size=64x64 -frames:v 1 -update 1", "red.bmp")
    os.link("blue.bmp", "frame%02d.bmp")
    os.link("red.bmp", "frame01.bmp")
    check(printed("frame%02d.bmp").stdout == printed("blue.bmp").stdout, "a number in a name leads to another image")
    make("-i film.mp4 -t 1", "part.ts")
    with open("list.mp4", "w") as file:
        file.write("ffconcat version 1.0\nfile part.ts\n")
    with open("list.m3u8", "w") as file:
        file.write("#EXTM3U\n#EXT-X-TARGETDURATION:9\n#EXTINF:1,\npart.ts\n#EXT-X-ENDLIST\n")
    line = printed("film.mp4", PATH=os.path.abspath("empty")).stderr.decode().split("\n\n")[1]
    for name in ["list.mp4", "list.m3u8"]:
        answer = printed(name)
        check(answer.returncode == 1 and not answer.stdout, f"{name} shows another file")
        check(b"not a kind of film that I open" in answer.stderr or name != "list.mp4", f"{name}: {answer.stderr}")
        pasted = subprocess.run(["bash", "-c", line.replace("film.mp4", name)], capture_output=True)
        check(not pasted.stdout, f"the line to paste for {name} shows another file")
    check(printed("part.ts").stdout, "a part by itself is not shown")
    print("lists and numbers in names lead to no other file")


def check_colours():
    for size, matrix in [("1280x720", "bt709"), ("640x360", "bt709"), ("640x360", "smpte170m"), ("1280x720", "smpte170m")]:
        make(f"-f lavfi -i color=0xc83214:size={size},format=rgb24 -vf scale=out_color_matrix={matrix},format=yuv420p "
             f"-frames:v 1 -colorspace {matrix} -c:v ffv1", "red.mkv")
        colour = parts(printed_cells(printed("red.mkv").stdout)[0])[0]
        check(max(abs(a - b) for a, b in zip(colour, (0xc8, 0x32, 0x14))) < 5, f"{matrix} in {size} is shown as {colour}")
    print("the colours are right, in films small and large")


def check_messages():
    with open("notes.txt", "w") as file:
        file.write("no film\n")
    answer = printed("notes.txt")
    check(answer.returncode == 1 and b"notes.txt: not a picture or model that I know; ffmpeg says: " in answer.stderr, answer)
    noise = "head -c 1000000 /dev/zero | tr '\\0' '\\n' >&2; "
    for text, words in [
        ("echo '[error] made up' >&2; exit 3", b"ffmpeg says: made up"),
        (f"{noise} echo '[in#0 @ 0x5] [fatal] last' >&2; exit 3", b"ffmpeg says: last"),
        ("echo \"[error] input <$(cat | head -c 1)> $(ls /proc/$$/fd | tr '\\n' ' ')\" >&2; exit 1", b"0 1"),
        ("exit 3", b"ffmpeg failed"),
        ("exit 0", b"it ends before the first frame"),
    ]:
        answer = printed("film.mp4", PATH=script(text))
        check(answer.returncode == 1 and words in answer.stderr, f"{text!r} gives {answer}")
    path = script("").split(":")[0]
    with open(f"{path}/ffmpeg", "w") as file:
        file.write("#!/no/such/shell\n")
    check(b"interpreter is missing" in printed("film.mp4", PATH=path).stderr, "a missing interpreter is not named")
    print("its errors come with its words, also the last ones")


def check_jumps():
    run = started("colours.mp4")
    run.press(b" r")
    wait_for(run, lambda: "0:00 of 0:40" in title(run) and shows(run, COLOURS[0]))
    for keys, second, colour in [(RIGHT, "0:10", 1), (RIGHT, "0:20", 2), (LEFT, "0:10", 1), (b"r", "0:00", 0),
                                 (RIGHT + RIGHT, "0:20", 2), (RIGHT * 9, "0:39", 3)]:
        run.press(keys)
        wait_for(run, lambda: f"{second} of 0:40" in title(run) and shows(run, COLOURS[colour]))
    helpers = children(run)
    run.press(b" ")
    wait_for(run, lambda: "of 0:40" in title(run) and "over" in title(run))
    wait_for(run, lambda: not children(run))
    check(helpers and all(map(is_gone, helpers)), "an ffmpeg stays after the end")
    run.press(b"r")
    wait_for(run, lambda: "0:0" in title(run) and "over" not in title(run))
    leave(run)

    # The film's own title looks like a line of ffmpeg's log.
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", "colours.mp4", "-c", "copy", "-metadata",
                    "title=[info]   Duration: 00:00:02.00, x", "titled.mp4"], check=True)
    run = started("titled.mp4")
    check("of 0:40" in title(run), title(run))
    # The opened file is meant, not whatever has its name by then.
    os.remove("titled.mp4")
    os.link("film.mp4", "titled.mp4")
    run.press(b" " + RIGHT)
    wait_for(run, lambda: shows(run, COLOURS[1]))
    leave(run)
    print("each jump shows its place, and there is an end at both ends")


def check_bad_jumps():
    real = subprocess.run(["which", "ffmpeg"], capture_output=True, text=True).stdout.strip()
    # It ends without a picture, never gives one, or gives one that is far too large.
    fails = script(f"case \"$*\" in *' -ss '*) exit 1;; esac; exec {real} \"$@\"")
    large = script(f"case \"$*\" in *' -ss '*) printf 'YUV4MPEG2 W60000 H60000 F25:1\\nFRAME\\n'; exec sleep 1000;; esac; "
                   f"exec {real} \"$@\"")
    for path in [fails, large]:
        run = started("colours.mp4", path)
        run.press(RIGHT)
        wait_for(run, lambda: "0:10 failed" in title(run))
        wait_for(run, lambda: "0:02 of" in title(run))
        check(shows(run, COLOURS[0]), "the film does not go on after a jump that failed")
        leave(run)

    hangs = script(f"case \"$*\" in *' -ss 10'*) exec sleep 1000;; esac; echo loud > /dev/tty; exec {real} \"$@\"")
    run = started("colours.mp4", hangs)
    run.press(RIGHT)
    run.press(b"m")
    check("dots" in title(run), title(run))
    stuck = children(run)
    run.press(RIGHT)
    run.press(b"m" * 3)
    wait_for(run, lambda: "0:2" in title(run) and shows(run, COLOURS[2]))
    check(len(children(run)) == 1 and len(stuck) == 2, "a jump that hangs is not taken away")
    check("loud" not in "".join(cell[0] for row in run.terminal.cells for cell in row), "ffmpeg writes to the terminal")
    leave(run)
    print("a jump that fails or hangs does no harm")


def check_retry():
    # Hold the first jump until the next one to the same place is queued.
    # Only the successful retry reports a duration.
    path = script(f"""
case "$*" in
  *' -ss 10'*)
    if [ ! -f first ]; then
      touch first
      while [ ! -f retry ]; do sleep 0.02; done
      touch failed
      exit 9
    fi
    echo '[info]   Duration: 00:00:40.00, start: 0' >&2 ;;
esac
{GREY}
""")
    run = started("film.mp4", path)
    try:
        wait_for(run, lambda: "over" in title(run))
        os.write(run.host, RIGHT)
        wait_for(run, lambda: os.path.exists("first"))
        os.write(run.host, RIGHT + LEFT + b"m")
        wait_for(run, lambda: "m dots" in title(run))
        open("retry", "w").close()
        wait_for(run, lambda: "0:10 of 0:40" in title(run) and "over" in title(run))
        check(os.path.exists("failed"), "the first jump did not finish in time")
        check("failed" not in title(run), f"a successful retry still says it failed: {title(run)}")
        leave(run)
    finally:
        run.stop()
        os.close(run.host)


def check_breaks():
    for text, words in [
        (f"{GREY}; exit 0", "over"),
        (f"{GREY}; printf 'FRAME\\nabc'; exit 0", "broken off"),
        (f"{GREY}; exit 9", "broken off"),
        (f"{GREY}; exec sleep 1000 >&-", "over"),
    ]:
        run = started("film.mp4", script(text))
        wait_for(run, lambda: words in title(run))
        run.resize((32, 12))
        wait_for(run, lambda: words in title(run) and "q leave" in title(run))
        check(not children(run), f"a child stays after {text!r}")
        leave(run)
    print("the end is told from a break")


def check_ends():
    ways = [("q", b"q", 0), ("Ctrl+C", b"\x03", 0), ("SIGINT", signal.SIGINT, 130), ("SIGTERM", signal.SIGTERM, 143),
            ("SIGKILL", signal.SIGKILL, -9)]
    # A wrapper that starts another program is as good. `None` is before the first picture.
    silent = script("sleep 1000 & wait")
    for before in [None, b"", b" ", RIGHT]:
        for name, way, wanted in ways:
            if before is None:
                if way == signal.SIGKILL:
                    continue
                run = started_silent(silent)
            else:
                run = started("film.mp4")
                os.write(run.host, before)
                run.watch(0.05)
            helpers = family(run.child)
            run.terminal.is_ending = True
            check(helpers, "no ffmpeg runs")
            os.write(run.host, way) if isinstance(way, bytes) else os.kill(run.child, way)
            # The terminal closes a moment before the process is gone.
            run.watch(0.3)
            end, ended = time.time() + 2, 0
            while not ended and time.time() < end:
                ended, status = os.waitpid(run.child, os.WNOHANG)
                time.sleep(0.01)
            if not ended:
                run.stop()
                check(False, f"{name} does not end it, with {before} before")
            status = os.waitstatus_to_exitcode(status)
            check(status == wanted, f"{name} gives {status}")
            wait_gone(helpers, f"ffmpeg is left after {name}, with {before} before")
            if way != signal.SIGKILL:
                check(termios.tcgetattr(run.host) == run.before, f"the terminal's settings are not back after {name}")
                check(not run.terminal.modes.get(SECOND_SCREEN), f"the second screen is still there after {name}")
            if before is None:
                check(SECOND_SCREEN not in run.terminal.modes, "the second screen came without a picture")
    for way in [signal.SIGINT, signal.SIGTERM]:
        printing = subprocess.Popen([PROGRAM, "--print", "film.mp4"], env={**os.environ, "PATH": silent})
        time.sleep(0.3)
        helpers = family(printing.pid)
        check(helpers, "no ffmpeg runs for --print")
        printing.send_signal(way)
        check(printing.wait(5) == 128 + way, f"--print ends with {printing.returncode} after {way}")
        wait_gone(helpers, f"ffmpeg is left after --print and {way}")
    print("no ffmpeg is left, whether the film has begun, runs, is stopped or jumps")


def check_closed_window():
    for before in [b"", b" ", RIGHT]:
        run = started("film.mp4")
        os.write(run.host, before)
        run.watch(0.05)
        helpers = family(run.child)
        check(helpers, "no ffmpeg runs")
        os.close(run.host)
        end = time.time() + 1
        while not os.waitpid(run.child, os.WNOHANG)[0]:
            check(time.time() < end, f"it goes on after its window is closed, with {before} before")
            time.sleep(0.01)
        wait_gone(helpers, f"ffmpeg is left after a closed window, with {before} before")
    print("a closed window ends it and its ffmpeg")


def check_waits():
    """Waiting while stopped costs no frames. A slow refresh can cost at most a second."""
    for paused, count in [(True, 8), (False, 19)]:
        # Ten frames per second. The second colour starts at 0.8 or 1.9 seconds.
        rest = "printf 'FRAME\\n%s' {}________"
        path = script("\n".join([GREY] + [rest.format("d" * 16)] * (count - 1)
                                + [rest.format("z" * 16)] * 30))
        run = started("film.mp4", path)
        try:
            first = middle(run)
            if paused:
                run.press(b" ")
                run.watch(0.45)
                run.press(b" ")
            else:
                os.kill(run.child, signal.SIGSTOP)
                try:
                    time.sleep(2.2)
                finally:
                    os.kill(run.child, signal.SIGCONT)
                run.watch(0.25)
            check(middle(run) == first, f"skipped the first colour after {'pause' if paused else 'a slow refresh'}")
            wait_for(run, lambda: middle(run) != first, 3)
            leave(run)
        finally:
            run.stop()


def check_clock():
    make("-f lavfi -i testsrc2=size=320x180:rate=30:duration=4", "steady.mp4")
    # Ten frames a second from the first second on.
    make("-f lavfi -i testsrc2=size=320x180:rate=30:duration=2 -vf setpts='if(lt(N,30),N,30+(N-30)*3)/30/TB' -fps_mode vfr", "uneven.mp4")
    for name in ["steady.mp4", "uneven.mp4"]:
        run = started(name)
        begun = time.time()
        wait_for(run, lambda: "over" in title(run))
        check(3.3 < time.time() - begun < 4.8, f"{name} has 4 seconds and takes {time.time() - begun:.1f}")
        leave(run)
    print("a film takes its own time, also with an uneven number of frames a second")


def family(process):
    """All that it has started, and what these have."""
    try:
        with open(f"/proc/{process}/task/{process}/children") as file:
            own = [int(child) for child in file.read().split()]
    except FileNotFoundError:
        return []
    return own + [other for child in own for other in family(child)]


def started_silent(path):
    before = os.environ["PATH"]
    os.environ["PATH"] = path
    run = Run([PROGRAM, "film.mp4"], (90, 30))
    os.environ["PATH"] = before
    end = time.time() + 5
    while len(family(run.child)) < 2:
        check(time.time() < end, "ffmpeg is not started")
        run.watch(0.03)
    run.watch(0.1)
    return run


def check_launchers():
    """What a careless launcher hands down: signals that are ignored, open files, settings of its own."""
    code = ("import os, signal, sys; signal.signal(signal.SIGCHLD, signal.SIG_IGN); os.dup2(0, 7); os.execv(sys.argv[1], sys.argv[1:])")
    path = script(f"ls /proc/$$/fd > files; {GREY}; exit 9")
    before = os.environ["PATH"]
    os.environ["PATH"] = path
    run = Run([sys.executable, "-c", code, PROGRAM, "film.mp4"], (90, 30))
    os.environ["PATH"] = before
    # An ignored signal would hide how it ended.
    wait_for(run, lambda: "broken off" in title(run))
    with open("files") as file:
        check("7" not in file.read().split(), "ffmpeg gets a file that was open before")
    leave(run)

    line = f"stty -echo -icanon; stty -a > before; ffmpeg -nostdin -v fatal -i film.mp4 {PIPE} | \"$0\" -; stty -a > after"
    run = Run(["/bin/sh", "-c", line, PROGRAM], (90, 30))
    wait_for(run, lambda: "leave" in title(run))
    leave(run)
    with open("before") as one, open("after") as other:
        check(one.read() == other.read(), "the settings from before are not back after a film from a pipe")
    print("what a launcher hands down does not get through")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        os.chdir(folder)
        make("-f lavfi -i testsrc2=size=640x360:rate=25 -t 30", "film.mp4")
        colours = ";".join(f"color=0x{r:02x}{g:02x}{b:02x}:size=320x180:rate=25:duration=10[{i}]"
                           for i, (r, g, b) in enumerate(COLOURS))
        joined = "".join(f"[{i}]" for i in range(len(COLOURS)))
        make(f"-filter_complex {colours};{joined}concat=n={len(COLOURS)}", "colours.mp4")
        check_names()
        check_other_files()
        check_colours()
        check_messages()
        check_jumps()
        check_bad_jumps()
        check_breaks()
        check_retry()
        check_ends()
        check_closed_window()
        check_waits()
        check_clock()
        check_launchers()
