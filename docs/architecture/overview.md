# Architecture

The viewer has the files, the keys, the mouse, the time, the loop, and the way back to the shell. It is a program and not a library. What a terminal has to be sent for a picture is the work of [raisedot](https://github.com/BackendCat/raisedot).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="diagrams/img/dark/way.svg">
  <img src="diagrams/img/light/way.svg" alt="The way from a file to the terminal. open reads the file and gives a photo to Lightbox, which moves over it, or a model to Turntable, which turns it. ffmpeg gives frames to Film, which shows the one that is due. Stage asks one of the three for what it shows, 30 times a second. It goes to the terminal through raisedot, which makes cells and sends only the changed ones, or through pixels, which makes images. What the terminal sends back goes through keys to Stage.">
</picture>

A file becomes a photo or a model once, at the start. After that a loop runs: wait for a key or the next thirtieth of a second, take what came, and show the scene again if something changed. A film is the exception: it goes on reading while it runs.

## How input is handled

1. **Bytes.** `terminal.rt` turns off line editing, so that a key arrives when it is pressed. It asks for the mouse as text, too. One `poll` waits for the terminal and for signals, and it ends early for a new frame that is due.
2. **Events.** `keys` takes the first whole event from the front of the bytes: a key, an arrow, a press, a drag, a turn of the wheel. A sequence can come in pieces, so its start stays until the rest is there. A lone Escape byte could be such a start. It counts as the key once nothing has followed for a tenth of a second.
3. **Who takes it.** `stage.rt` keeps what is the same everywhere: leave, the next look, draw again. All else goes to the scene, by `Scene::take`. A scene changes its own state, such as the angle of a model or the middle of a photo, and says whether that changes what is seen.
4. **Drawing.** Only then is there a new frame, and at most one in a thirtieth of a second. Ten drags in that time make one frame. If nobody touches a photo, nothing is computed and nothing is sent.

Time comes in the same way: `Scene::advance` says whether it changed anything, and `Scene::next_change` when it will.

A film comes through standard input, so the keys can't. They are read from the terminal that standard output shows, which is so in every case.

## The parts

| Folder | |
|---|---|
| `app/src/open.rt` | picks a reader by the file's name, and turns what it gives into a `Picture` or a `Model` |
| `app/src/lightbox.rt`, `turntable.rt`, `film.rt` | the three scenes: which part of a photo is seen, from where a model is looked at, or which frame of a film is due |
| `app/src/input.rt` | standard input, for films |
| `app/src/stage.rt` | the loop, the line with the keys, and the look |
| `app/src/terminal.rt` | the only file that changes the terminal: its size, raw mode, signals, and the way back |
| `room` | how much memory a file and the view of it may still take |
| `plain` | text from outside, such as a file's name, made safe to show |
| `keys` | the bytes of a terminal as keys, drags and turns of the wheel |
| `photo` | turns a photo the way the camera was held (Exif) |
| `y4m` | the bytes of a film as frames, and a frame as a picture |
| `third_party` | the readers, see [its README](../../third_party/README.md) |

From outside come [raisedot](https://github.com/BackendCat/raisedot), which draws everything made of cells, and two crates beside it: `solid` looks at a model and gives a picture, and `pixels` sends a picture in kitty's protocol.

## Why it is so

- **Everything meets in a `Picture`.** A photo, a view of a model and an image for true pixels are the same type. A new look works for all of them at once, and so does a new format.
- **The terminal says whether it knows images.** The program asks once at the start and goes on with blocks. If the answer comes, `pixels` joins the looks, and a photo changes to it.
- **A film runs by the clock.** The stream has no times, only a speed. So the film reads up to the frame that is due and shows that one. The frames before it cost their bytes and no more, and nothing is stored but the last frame and the coming one. A film that is stopped is not read, and then `ffmpeg` waits as well.
- **Images replace each other.** A new image is sent under another number, and the old one is taken away only then. So nothing flickers.
- **One way back.** Raw mode, the mouse and the second screen belong to one value, `Session`. Its end undoes all three, whether the loop ends by a key, an error or a signal; a panic, which skips such ends, calls the same function.
- **Nothing waits for the terminal.** It may stop reading at any time. So the program opens it once more for itself, sends only what is taken at once, and draws the next frame only when the last one is gone. The way back throws away what was not read.
- **Memory is counted before it is taken.** A few bytes can ask for gigabytes, and an allocation that fails ends the program on the spot, with the terminal as it is then. So the readers and the view ask `room` first, and a file or a window that is too large is an error like any other.
- **Few proofs here.** The standard library's contract refuses the call that turns off line editing, so the program is built without proofs, and the copied readers came without theirs. `keys`, `photo`, `plain`, `room` and `y4m` build with proofs: they return and do not panic. What a terminal shows after an update is proved in raisedot.

## Checks

`tools/check_redraw.py` runs the program in a terminal of our own, turns and resizes the picture, and compares the cells with a frame that is sent whole. `tools/capture.py` saves what such a terminal shows as text and as an image, and stops at any sequence that it does not know. `tools/film.py` films a real Konsole for the picture in the README. `tools/make_samples.py` computes the files in `samples/`, and `tools/make_donut.py` makes the donut in Blender.
