# turnabout

How do you view a 3D model on Linux without a desktop?
`turnabout` rotates models, shows photos and plays videos without sound in your terminal.

The [Rattle](https://github.com/anthropics/rattle) viewer is built without proofs. [Separate proofs](#limits) cover drawing and show that parts of the viewer return without panic.

[![build](https://github.com/BackendCat/turnabout/actions/workflows/build.yml/badge.svg)](https://github.com/BackendCat/turnabout/actions/workflows/build.yml)
[![platform: x86-64-v3 Linux](https://img.shields.io/badge/platform-x86--64--v3%20Linux-e9a93c)](#limits)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Try it](#try-it) with one 1.1 MB file for x86-64-v3 Linux. [Mac, ARM Linux and older PCs](docs/portable.md) have optional unproved archives. Films also need `ffmpeg`.

Use files you trust. If you use 0.3.1, update before opening GLB files. Even a small model with many materials sharing one image can exhaust memory in that version.

## Example

Run `./turnabout` for a knot. The archives include the donut. With the single file, [download the donut](https://raw.githubusercontent.com/BackendCat/turnabout/eb986fc3e5d7186c52ad01d2a2b7f808cc1fa5b9/samples/donut.glb) into `samples/`.
Drag to turn it, press `m` to [switch views](#looks) and `q` to quit.

```sh
./turnabout --as ascii samples/donut.glb
```

![A pink donut turns in a terminal. A drag turns it in coloured blocks. The views use letters, blocks, dots, outlines and pixels.](docs/donut.gif)

Recorded in Konsole.

## Try it

The [archive](https://github.com/BackendCat/turnabout/releases/download/v0.3.3/turnabout-0.3.3-linux-x86_64.tar.gz) includes the donut, rocket, README, documents and licences. [SHA-256](https://github.com/BackendCat/turnabout/releases/download/v0.3.3/turnabout-0.3.3-linux-x86_64.tar.gz.sha256).

<!-- script -->
```sh
curl -fLO "https://github.com/BackendCat/turnabout/releases/download/v0.3.3/turnabout{,.sha256}" &&
  sha256sum -c turnabout.sha256 &&
  chmod +x turnabout &&
  ./turnabout
```
<!-- answer on the screen -->

Without a file it shows a knot that turns: drag it, and leave with `q`. Then give it one of yours:

```sh
./turnabout model.glb       # a model: GLB, OBJ, STL
./turnabout photo.jpg       # a photo: PNG, JPEG
./turnabout film.mp4        # a film, without sound: most that your ffmpeg reads
```

`gh attestation verify turnabout --repo BackendCat/turnabout` asks whether GitHub built it from this repository. [This workflow](.github/workflows/release.yml) does.

| Do | To |
|---|---|
| drag, arrows | turn a model, move a photo |
| arrows | jump in a film: 10 seconds to the side, a minute up and down |
| wheel, `+` and `-` | come closer and go farther |
| space | stop a model or a film, and let it go |
| `m` | draw it another way |
| `r` | start again |
| `q`, Escape, Ctrl+C | leave |

## Looks

`m` goes through them, and `--as` starts with one:

| `--as` | Needs |
|---|---|
| `blocks` | 24-bit colour. Two colours in each cell; models start with it |
| `dots` | Braille characters in the font |
| `ascii` | Only the letters and signs of ASCII, still in colour |
| `lines` | Braille too. The outline and the sharp edges of a model |
| `pixels` | A terminal that knows [kitty's images](https://sw.kovidgoyal.net/kitty/graphics-protocol/), such as kitty or Ghostty; tried in Konsole. Photos start with it there |

A photo has no outline, so `lines` shows it as dots. With `--print`, `pixels` also uses dots.

## Films

The viewer reads GLB, OBJ, STL, PNG and JPEG directly. It cannot show text glTF or PLY as models. For other files, including `.gltf` and `.ply`, it starts `ffmpeg` from your `PATH` and stops it when you leave. A jump starts it anew at the other place. On a laptop the picture was there after 0.1 to 0.4 seconds in 1080p, and after up to 0.8 in 4K. If the jump fails, playback continues from the previous position.

If there is no `ffmpeg`, you get a line for your file that shows it through a pipe, to paste into a shell such as Bash. A pipe also helps when the film is on another machine, or needs other options:

```sh
ffmpeg -nostdin -v fatal -i film.mp4 -pix_fmt yuv420p -f yuv4mpegpipe - | ./turnabout -
```

To begin in the middle, put `-ss` with a time before `-i`:

```sh
ffmpeg -nostdin -v fatal -ss 12:30 -i film.mp4 -pix_fmt yuv420p -f yuv4mpegpipe - | ./turnabout -
```

Without `-nostdin`, `ffmpeg` takes some of the keys that you press. `-v fatal` stops it from writing over the picture; if none comes, leave it out to see why. A film from a pipe only goes forward.

## In a script

For a file preview or a log, `./turnabout --plain --size 36x12` writes one ASCII picture.
It keeps trailing spaces and ends each row with LF. It works with `--as ascii` and refuses other looks.
The existing `--print --as ascii` still includes colour codes.

`--print` prints once and leaves, and so does a run without a terminal, as in a pipe. `--size` gives the columns and rows:

<!-- script -->
```sh
./turnabout --print --as ascii --size 36x12
```

<!-- output -->
```text

            .=+++=-:
          +#*=-::::-=:
        -*-:.  #+: ...::
        +::   -*=   -:.=-
        -.:   **- -=-. **.
         ..::%*: -..   %#.
           -%=.=+=:   +%=
           *-. -+:--===:
          :-.:**-
            ...

```

That is the knot again, in colour on your screen. Name a file at the end to print that instead, such as [the rocket](samples/rocket.glb) of this repository.

The status is 0 if there was something to show, 1 if not, and 128 plus the signal number after a signal. A damaged file may still show, and of a film only the first picture is tried. For names starting with a dash, including `-h` and `-`, put `./` first. Otherwise you may get help or read from a pipe.

The program opens the file that you name and the terminal, and nothing else: no network, no settings, no cache. The `ffmpeg` that it starts gets this one file and no terminal. Playlists, lists of parts and SVG are refused, since they could show you other files. This does not isolate `ffmpeg`. It runs with your permissions. Your own settings for `ffmpeg`, such as `FFREPORT`, still count.

The program contains code of others. `--licenses` prints its notices, and `--version` what to name in a bug report.

## Limits

- On one Linux builder, `--print --size 120x40` for a 48 megapixel RGB PNG took 1.03 seconds and 327 MiB.
- The regular Linux download needs x86-64-v3, available on most processors from Intel since 2013 and AMD since 2015.
- The Rattle compiler can check proofs. Separate checks prove that `keys`, `photo`, `shell`, `y4m` and four `Room` methods return without panic. [raisedot](https://github.com/BackendCat/raisedot) has proofs for drawing. The viewer as a whole has no proof verdict.
- GLB: triangles, strips and fans, with the colours and the PNG or JPEG images of their materials. Colours of single corners (`COLOR_0`) are left out. No animation, no sparse accessors, no compression such as Draco, and no file that requires an extension. Transparent parts are shown solid. OBJ: one colour, since material files are not read.
- PNG: not interlaced, and checksums are ignored. JPEG: 8 bits, grey or colour, but no CMYK. At most 65,535 pixels on each side. GIF, WebP and AVIF go through `ffmpeg` as films, so you can't come closer.
- Films: no sound and no subtitles. By name, a film is scaled down to 800 pixels on its longer side, and one in HD that does not say which colours it has may be a shade off. A name that ends with `.obj`, `.stl` or `.glb` is always a model. From a pipe, it has to be 4:2:0 or 4:4:4 in 8 bits, which `-pix_fmt yuv420p` makes of any other. A frame that comes late is dropped. 1920 by 1080 keeps its 25 frames a second in 120 by 40 cells. Pixels that are not square are shown as squares.
- A house of 27,000 faces with images is drawn 29 times a second in 110 by 34 cells (Core Ultra 9 285H). That sends 0.5 MB a second, too much for a slow SSH connection.
- The viewer refuses a file or window when its memory estimate exceeds **1 GB** (1,000 MB). It counts a separate copy of a GLB image for each material that uses it. A wide or tall image can cost less than the estimate. Actual memory use can also exceed 1 GB. In a large window, `lines` alone can add about 1 GB. Allow extra memory for `ffmpeg` (about 180 MB for 1080p or 520 MB for 4K).
- A model that takes over a second to draw is shown as far as it got, and the title says so. With `--print` it is drawn whole, however long that takes: `timeout` helps.
- In names, characters that are not one column wide are spelled by their numbers, such as `\u{6e56}`.
- Quitting with the keys, an error, a closed window, SIGINT or SIGTERM restores the terminal and stops `ffmpeg`. After `kill -9`, use the command `reset`; `ffmpeg` then ends when it writes the next picture, so one that hangs stays. Ctrl+Z does nothing, and after `kill -STOP` the terminal is not set up anew.

**[All promises](docs/guarantees.md)**, what holds each, and what we do not promise.

## Compared to

For films with sound, take [mpv](https://mpv.io). For photos alone, [chafa](https://github.com/hpjansson/chafa) knows many more formats and terminals. For models in more formats, and still images of high quality, take [ratshade](https://github.com/ay27/ratshade).

## Build it yourself

In a fresh clone on x86-64 Linux with AVX2 and Docker, run
`./tools/prove.sh` from the top folder. Allow 16 GB of RAM and
30 GB of free disk. The first run downloads a 2.9 GB unofficial
[Rattle image](https://github.com/BackendCat/rattle-prebuilt)
and any project dependencies. It checks a temporary copy.
The clone stays read-only. Build outputs go away on exit.

This checks keys, photo, shell, room and y4m with raisedot 0.3.1.
The child process wrapper, the application and the copied image and model
readers are outside the proof. Building `//...`
also requests standalone proofs for the two readers. Those checks fail
because the copies lack the proofs.
The following checks build the application and exercise the readers through it.

Get Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, already built from [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) or [from source](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source), and [raisedot](https://github.com/BackendCat/raisedot) 0.3.1. Then:

```sh
mkdir -p .cache
ln -s /path/to/rattle .cache/upstream     # the checkout, with the folders rattle and antt in it
ln -s /path/to/raisedot .cache/raisedot
bazel test //child:all //keys:all //photo:all //room:all //shell:all //y4m:all
bazel build //room //app:turnabout
(for check in redraw files ends film; do python3 tools/check_$check.py bazel-bin/app/turnabout || exit 1; done)
```

Bazel fetches the source of [musl](https://musl.libc.org), a library for C, and builds it with your `gcc` and `make`. The checks need Python with [Pillow](https://pypi.org/project/pillow/), `ffmpeg` and `tmux`. For the film check, `ffmpeg -h full` must list `-fps_mode`.

[The architecture page](docs/architecture/overview.md) shows the parts and what each is for.

## Credits

- [ratshade](https://github.com/ay27/ratshade) by ay27 (MIT): the readers of PNG, JPEG, GLB, OBJ and STL are copied from it. [`third_party`](third_party/README.md) lists the files and the changes.
- [musl](https://musl.libc.org) (MIT) is linked into the program.
- [ratterm](https://github.com/KakiGit/ratterm) by KakiGit (MIT): how to turn off a terminal's line editing from Rattle.

Did it find something, or miss something? [Tell us](https://github.com/BackendCat/turnabout/issues)

## License

[MIT](LICENSE)

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
