# turnabout

Turn a 3D model, look at a photo or watch a film in your terminal. <br>
One file of **950 KB** for Linux, with nothing to install beside it.

[![platform: x86-64 Linux](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#limits)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

![A donut with pink icing and sprinkles turns in a terminal. It is drawn with letters, then with coloured blocks while a drag turns it, then with dots, as an outline, and in true pixels.](docs/donut.gif)

This is Konsole, filmed as it is.

## Try it

```sh
curl -LO https://github.com/BackendCat/turnabout/releases/latest/download/turnabout
chmod +x turnabout
./turnabout
```

Without a file it shows a knot. Then give it one of yours:

```sh
./turnabout model.glb       # a model: GLB, OBJ, STL
./turnabout photo.jpg       # a photo: PNG, JPEG
```

Or a film, which `ffmpeg` reads for it:

```sh
ffmpeg -nostdin -v fatal -i film.mp4 -pix_fmt yuv420p -f yuv4mpegpipe - | ./turnabout -
```

Without `-nostdin`, `ffmpeg` takes some of the keys that you press. `-v fatal` stops it from writing over the picture.

| Do | To |
|---|---|
| drag, arrows | turn a model, move a photo |
| wheel, `+` and `-` | come closer and go farther |
| space | stop a model or a film, and let it go |
| `m` | draw it another way |
| `r` | start a model or a photo again |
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

A photo has no outline, so `lines` shows it as dots. Printed, `pixels` are dots too.

## In a script

`--print` prints once and leaves, and so does a run without a terminal, as in a pipe. `--size` gives the columns and rows:

```sh
./turnabout --print --as ascii --size 60x22 samples/rocket.glb
```

The status is 0 if there was something to show, 1 if not, and 128 and the signal's number after a signal. A damaged file may still show. The program opens the file that you name and the terminal, and nothing else: no network, no settings, no cache.

The program contains code of others. `--licenses` prints its notices, and `--version` what to name in a bug report.

## Limits

- **This program has no proof verdict.** It is written in [Rattle](https://github.com/anthropics/rattle), whose compiler can check proofs, but it is built without them. The small crates for keys, films, names and memory are proved to return and not to panic. In [raisedot](https://github.com/BackendCat/raisedot), which draws, it is proved that a new frame on the screen is the right one.
- GLB: triangles with colours and PNG or JPEG images, no animation, no compression such as Draco, and no file that requires an extension. Transparent parts are shown solid. OBJ: one colour, since material files are not read.
- PNG: not interlaced, and check sums are not looked at. JPEG: 8 bits in one or three colours, so no CMYK. At most 65,535 pixels on each side. No GIF, WebP or AVIF.
- Films: 4:2:0 or 4:4:4 in 8 bits, which `-pix_fmt yuv420p` makes of any other. No sound and no way to jump. A frame that comes late is dropped. 1920 by 1080 keeps its 25 frames a second in 120 by 40 cells. Pixels that are not square are shown as squares.
- A house of 27,000 faces with images is drawn 29 times a second in a window of 110 by 34 cells (Core Ultra 9 285H). That sends about 0.5 MB a second, too much for a slow SSH connection.
- A file and the view of it may take **1 GB of memory** together, which is a photo of about 75 megapixels. More is refused with a message.
- In names, characters that are not one column wide are spelled by their numbers, such as `\u{6e56}`.
- Every way out gives a working terminal back: the keys, an error, Ctrl+C, and the signals to end. After `kill -9`, use the command `reset`.

For photos alone, [chafa](https://github.com/hpjansson/chafa) knows many more formats and terminals. For models in more formats, and still images of high quality, take [ratshade](https://github.com/ay27/ratshade).

## Build it yourself

Get Rattle at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56`, already built from [rattle-prebuilt](https://github.com/BackendCat/rattle-prebuilt) or [from source](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source), and [raisedot](https://github.com/BackendCat/raisedot) 0.2.0. Then:

```sh
mkdir -p .cache
ln -s /path/to/rattle .cache/upstream     # the checkout, with the folders rattle and antt in it
ln -s /path/to/raisedot .cache/raisedot
bazel test //keys:all //photo:all //plain:all //y4m:all
bazel build //room //app:turnabout
python3 tools/check_redraw.py bazel-bin/app/turnabout samples/donut.glb
```

The last line needs Python with [Pillow](https://pypi.org/project/pillow/).

[The architecture page](docs/architecture/overview.md) shows the parts and what each is for.

## Credits

- [ratshade](https://github.com/ay27/ratshade) by ay27 (MIT): the readers of PNG, JPEG, GLB, OBJ and STL are copied from it. [`third_party`](third_party/README.md) lists the files and the changes.
- [ratterm](https://github.com/KakiGit/ratterm) by KakiGit (MIT): how to turn off a terminal's line editing from Rattle.

## License

[MIT](LICENSE)
