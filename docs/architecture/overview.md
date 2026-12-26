# Architecture

The viewer has the files, the keys, the mouse, the time, the loop, and the way back to the shell. It is a program and not a library. What a terminal has to be sent for a picture is the work of [raisedot](https://github.com/BackendCat/raisedot).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="diagrams/img/dark/way.svg">
  <img src="diagrams/img/light/way.svg" alt="The way from a file to the terminal. open reads the file and gives a photo to Lightbox, which moves over it, or a model to Turntable, which turns it. ffmpeg gives frames to Film, which shows the one that is due. Stage asks one of the three for what it shows, 30 times a second. It goes to the terminal through raisedot, which makes cells and sends only the changed ones, or through pixels, which makes images. What the terminal sends back goes through keys to Stage.">
</picture>

A file becomes a photo or a model once, at the start. After that a loop runs: wait for a key or the next thirtieth of a second, take what came, and show the scene again if something changed. A film is the exception: it goes on reading while it runs, from a pipe that `ffmpeg` fills. If the film was named, `Film` has started that `ffmpeg` itself.

## How input is handled

1. **Bytes.** `terminal.rt` turns off line editing, so that a key arrives when it is pressed. It asks for the mouse as text, too. One `poll` waits for the terminal and for signals, and it ends early for a new frame that is due.
2. **Events.** `keys` takes the first whole event from the front of the bytes: a key, an arrow, a press, a drag, a turn of the wheel. A sequence can come in pieces, so its start stays until the rest is there. A lone Escape byte could be such a start. It counts as the key once nothing has followed for a tenth of a second.
3. **Who takes it.** `stage.rt` keeps what is the same everywhere: leave, the next look, draw again. All else goes to the scene, by `Scene::take`. A scene changes its own state, such as the angle of a model or the middle of a photo, and says whether that changes what is seen.
4. **Drawing.** Only then is there a new frame, and at most one in a thirtieth of a second. Ten drags in that time make one frame. If nobody touches a photo, nothing is computed and nothing is sent.
5. **Listening meanwhile.** A model from a stranger can take minutes to draw. So whoever draws one asks `Watch` all the time whether to go on. It looks at the keys and the signals each 50 milliseconds. One that ends the program ends the picture too, and other keys wait until it is there. After a second it says no, and what was drawn until then is shown.

Time comes in the same way: `Scene::advance` says whether it changed anything, and `Scene::next_change` when it will.

A film can come through standard input, so the keys can't. They are read from the terminal that standard output shows, which is so in every case.

## The parts

| Folder | |
|---|---|
| `app/src/open.rt` | picks a reader by the file's name, and turns what it gives into a `Picture` or a `Model` |
| `app/src/lightbox.rt`, `turntable.rt`, `film.rt` | the three scenes: which part of a photo is seen, from where a model is looked at, or which frame of a film is due |
| `app/src/input.rt` | the pipe that a film comes through |
| `app/src/ffmpeg.rt` | the words that `ffmpeg` is started with, what its log says, and the line to paste |
| `app/src/stage.rt` | the loop, the line with the keys, and the look |
| `app/src/watch.rt` | what was typed and not yet taken, and the look at it while a picture is drawn |
| `app/src/terminal.rt` | the only file that changes the terminal: its size, raw mode, signals, and the way back |
| `room` | the remaining budget for a file and its view |
| `child` | another program with its output in a pipe, through C's `posix_spawnp` |
| `keys` | the bytes of a terminal as keys, drags and turns of the wheel |
| `photo` | turns a photo the way the camera was held (Exif) |
| `shell` | a file's name in quotes, for a command to paste |
| `y4m` | the bytes of a film as frames, and a frame as a picture |
| `third_party` | the readers, see [its README](../../third_party/README.md) |

From outside come [raisedot](https://github.com/BackendCat/raisedot), which draws everything made of cells and makes a file's name safe to show, and two crates beside it: `solid` looks at a model and gives a picture, and `pixels` sends a picture in kitty's protocol.

## Why it is so

- **Everything meets in a `Picture`.** A photo, a view of a model and an image for true pixels are the same type. A new look works for all of them at once, and so does a new format.
- **The terminal says whether it knows images.** The program asks once at the start and goes on with blocks. If the answer comes, `pixels` joins the looks, and a photo changes to it. A second question, which every terminal answers, tells when no more will come. In tmux and screen nothing is asked.
- **The last word is the terminal's.** After turning the mouse off, the program asks once more what every terminal answers, and reads up to that answer, for 0.2 seconds at most. Else the shell would get what was still on its way: moves of the mouse, or the answer about images. A terminal whose first answer took longer is not asked again, since this answer would come too late as well.
- **A film runs by the clock.** The stream has no times, only a speed. So the film reads up to the frame that is due and shows that one. The frames before it cost their bytes and no more, and nothing is stored but the last frame and the coming one. A film that is stopped is not read, and then `ffmpeg` waits as well.
- **A jump is a new `ffmpeg`.** Nothing has to be asked of the one that runs. The last picture stays until the new one has a frame, and only then the old one is ended. So a held arrow shows pictures on its way, and a jump that finds nothing changes nothing. The first picture of a film is such a jump too, so the keys and the signals work while it is awaited.
- **Nothing of `ffmpeg` can stay or disturb.** It has a session of its own, no terminal, and no open file but its three. It ends when its `Child` goes, with all that it has started, and if this program is killed, at its next write to the pipe. The signals to end are held back before it starts, so none can part the two. Its number is only used while it is not waited for, since it may belong to another program after that.
- **A film reads only itself.** `ffmpeg` gets the opened file and not its name, so `%02d` in a name is no number, and a file that is replaced while it plays changes nothing. A list of formats keeps out playlists and all others that lead to further files.
- **A named film has the colours of BT.709.** Small films mostly have those of BT.601, and the stream has no word for it. After scaling, the size says nothing either. So `ffmpeg` is asked for one kind, and the frames are read as that. A film that does not name its own is taken for BT.601 by `ffmpeg`, in any size.
- **One static file.** Rattle's library can't start a program, so `child` asks C's. A program with foreign code is linked with the system's library, which every Linux has in another version. `app/BUILD.bazel` links it with musl.
- **Cells of another shape.** Two by four pixels in a cell are square if it is twice as high as wide. Most fonts are near that, and from 1.75 to 2.3 the picture is made as if they were, since a model would lose its sharp edges. Otherwise a photo or a film is scaled by the shape of the cell, and a model is drawn larger and squeezed.
- **Images replace each other.** A new image is sent under another number, and the old one is taken away only then. So nothing flickers.
- **One way back.** Raw mode, the mouse and the second screen belong to one value, `Session`. Its end undoes all three, whether the loop ends by a key, an error or a signal; a panic, which skips such ends, calls the same function.
- **Nothing waits for the terminal.** It may stop reading at any time. So the program opens it once more for itself, sends only what is taken at once, and draws the next frame only when the last one is gone. The way back throws away what was not read.
- **Memory estimates.** The readers and the view share a budget in `room`. The GLB reader counts each extra copy of a decoded image before it makes one. Later, before making the smaller images for the materials, the viewer counts the rectangle each must fit into. The budget covers estimates for large buffers. It does not track every allocation or include the lines of a model or `ffmpeg`.
- **Few proofs here.** The standard library's contract refuses the call that turns off line editing, so the program is built without proofs. The copied readers came without theirs, and no proof reaches the C library that `child` calls. `keys`, `photo`, `room`, `shell` and `y4m` build with proofs: they return and do not panic. What a terminal shows after an update is proved in raisedot.

## Checks

`tools/check_redraw.py` runs the program in a terminal of our own, turns and resizes the picture, and compares the cells with a frame that is sent whole. `tools/check_film.py` opens films by name, jumps, and looks for an `ffmpeg` that is left after every way out. `tools/check_files.py` compares photos with what Pillow makes of them, and opens 2000 damaged files. `tools/check_ends.py` leaves where that is hard: while a large model is drawn, before the terminal has answered, in tmux. `tools/capture.py` saves what such a terminal shows as text and as an image, and stops at any sequence that it does not know. `tools/film.py` films a real Konsole for the picture in the README. `tools/make_samples.py` computes the files in `samples/`, and `tools/make_donut.py` makes the donut in Blender.
