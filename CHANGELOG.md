# Changelog

## 0.3.5 - Unreleased

The guide clarifies terminal requirements, display options and installation.

## 0.3.4 - 2026-12-26

0.3.3 has no downloads: its build for Mac and ARM failed.

An OBJ or ASCII STL file that starts with a UTF-8 byte order mark is shown.
Before, it was called broken.

## 0.3.2 - 2026-12-26

A small GLB could exhaust memory when many materials shared an image.
The viewer now counts the copy for each material before making any of them.
It refuses models that would exceed its estimated memory budget.
The error message now identifies the estimate.

## 0.3.1 - 2026-12-26

The archives now include the donut in the first example.
[Optional unproved builds](docs/portable.md) run on Apple silicon,
Intel Macs, ARM64 Linux and older x86-64 Linux PCs.

## 0.3.0 - 2026-12-26

Use `--plain` to write a single ASCII frame without terminal escapes. Existing output modes stay the same.
Diagnostics containing C0 controls other than line feed, DEL or C1 controls are dropped. The film and photo libraries check more bounds in their proofs.

## 0.2.2 - 2026-12-26

`--licenses` also gives the texts of bumpalo, crossbeam, fdlibm, flume, memchr and rustix, which were missing. Beside the single file `turnabout` there is an archive with the program, its documents and the licences.

## 0.2.1

- The keys and the signals work while a model is drawn. A small file can hold a million faces that all fill the window: before, only `kill -9` ended the program then. A picture that takes over a second is shown as far as it got, and the title says "too much to draw". A closed window ends the program then too. `--print` still draws the whole model, however long that takes.
- The terminal's answers and the last moves of the mouse no longer land at the shell's prompt, if the terminal answers within 0.2 seconds. What you type for the shell while the program is still leaving can be lost.
- tmux and screen are not asked about images. They took the question for a new name of the pane. `--as pixels` still sends some.
- A JPEG that stores red, green and blue has its colours. Before, they were wrong.
- GLB: strips and fans are drawn. A file whose faces need `sparse` numbers is refused, and was shown wrong. A file with only points or lines has "no faces in it", and is not called broken.
- Models of any size are shown, from 10^-36 to 10^18.
- A picture keeps its shape in cells that are not about twice as high as wide, if the terminal tells their size.
- A file such as MP3 is "not a kind of film that I open". Before, the message said that it could open others.
- The release has the SHA-256 beside the program, and a signature of GitHub that says which workflow built it.
- New [`docs/guarantees.md`](docs/guarantees.md): all promises, what holds each, and what is not promised. The README says plainly that a stranger's film meets the whole of `ffmpeg`, that `COLOR_0` is left out, and which processors will do.
- New checks: photos against Pillow, 2000 damaged files, and the ways out while a large model is drawn.
- Building it needs raisedot 0.3.1.

## 0.2.0

- `turnabout film.mp4` shows a film. The program starts `ffmpeg` for it, and for every other file that it can't read itself, such as GIF and WebP. Files that lead to others, such as playlists, are refused.
- The arrows jump in such a film, `r` starts it again, and the title says how long it is.
- Without `ffmpeg`, the message has the line that shows this file through a pipe, ready to paste.
- A file of an unknown format is refused at its first bytes. Before, a large one was read whole and called too large.
- The keys work before the first picture of a film too, and the title tells its end from a break.
- After a film from a pipe, a terminal with settings of its own gets exactly these back.
- A closed standard output is an error.
- The clock of a film waits if `ffmpeg` is too slow.
- The file is 1.1 MB and not 950 KB, since it has musl in it, a library for C.
- Building it needs raisedot 0.3.0, `gcc` and `make`.

## 0.1.0

Photos, turning models, and films from a pipe.
