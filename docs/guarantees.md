# What turnabout promises

These rows cover the regular Linux build from this source tree. Nothing in the [optional archives](portable.md) is proved. The application is built without proofs, so most promises rest on tests.
AnTT checked that `keys`, `photo`, `shell`, `y4m` and four methods of `Room` return without panic.
Separate proofs cover the [file readers](ratshade.md) on success and drawing in raisedot. *Tests* are functions in `tools/check_files.py`, `check_ends.py`, `check_film.py` and `check_redraw.py`, or in a crate's
`src/tests.rt`, named `file: function`. **Nothing, tried by hand**: it held when somebody tried it, and no check of ours holds it. **Nothing**: not even that.

A program that refuses every file would keep most rows. So: the files in `samples/`, and films by ffmpeg, are shown.

## From file and name to terminal

| Step | Check |
|---|---|
| Compressed bytes to pixels | Proved in `img_dec` for PNG and JPEG on success. Each side is at most 65,535 pixels and the RGBA buffer has exactly four bytes per pixel. Trust the decoders for the colours, ffmpeg for films and the application for its use of the buffers. |
| Film bytes to planes | Proved in `y4m`. The byte count returned by `Frames::take` fits the input. If the pending bytes fit a frame they still fit after the call. On completion the frame is exactly that size and consists of the old pending bytes plus the consumed prefix. Otherwise the last frame stays intact. `Planes::of` takes up to one luma plane, then up to one blue chroma plane and gives red the rest. Half sizes round up. `picture` has positive dimensions and calls `paint` with coordinates in bounds. |
| Camera orientation to pixels | Proved in `photo`. `Turn::applied` gets the output dimensions and both ends of each pixel copy in bounds, for all 16-bit sizes. Allocation can still fail. The proof does not check the choice of mirror or rotation. |
| Names and errors to text | Proved in raisedot for `one_column`. Proved in `shell` that `diagnostic` returns exactly the input bytes if and only if the text is UTF-8 without C0, DEL or C1 controls except LF. The final check includes the suggested command. |
| Text to device | Application calls are outside the proof. Tests exercise names. Trust UTF-8 decoding and the terminal. The renderer sends its own control sequences. |

These checks allow a reader that never finishes a frame or drops bytes
on earlier calls. They also allow a loop that skips pixels. The tests below
check actual pictures and playback.

## Promises

**Open a file from anybody**

| Promise | Held by | Where |
|---|---|---|
| A damaged file can show in part. A refusal names it. Neither crashes the viewer. | tests with 2000 damaged PNG, JPEG, GLB, OBJ, STL and film files | `check_files: check_damaged` |
| During interactive drawing, `q`, Escape, Ctrl+C, exit signals and closing the window work within a second. Loading a model can delay input. | tests with a million faces that all fill the window, and with 200,000 long, thin ones in a large window | `check_ends: check_large`, `check_many_lines` |
| The viewer refuses a file or view when the estimate exceeds 1 GB. Each GLB material is charged for its fitted image before the copies are made. The estimate does not bound total memory use. See below for lines and `ffmpeg`. | Tests with one material and with many sharing one image. Proof that four methods return without panic, that the limit is stored and that a successful `take` fits it on its own. A test checks that the counter starts at zero. No proof of the running total. | `check_files: check_models`, `room` (`new`, `take`, `a_new_room_has_its_whole_limit`) |
| No other file is read and nothing is fetched, whatever the file names: no materials, images, playlists, parts or numbered images | tests for films; nothing, tried by hand, for models | `check_film: check_other_files` |
| The viewer starts `ffmpeg` from `PATH` without a shell for files other than PNG, JPEG or models. `.obj` alone has no extension. | tests | `child: words_arrive_as_they_are`, `check_film: check_names` |
| ffmpeg gets the file that was opened, also if another takes its name meanwhile, and no terminal and no other open file | tests | `check_film: check_jumps`, `child: it_gets_the_input_and_no_terminal`, `it_gets_no_other_file` |
| Every name works: with spaces, quotes, `$`, `:`, `%d`, a leading `-`, line ends, or bytes that are no text. Prefix names starting with a dash, including `-h` and `-`, with `./` | tests | `check_film: check_names` |
| Neither a name nor a film's title nor a message of ffmpeg sends commands to the terminal | tests for names in the picture; proof for the conversion in raisedot's `one_column`, tests for its use | `check_film: check_names` |
| The line to paste, if ffmpeg is missing, shows this file and nothing else, whatever its name | tests with bash | `check_film: check_names`, `check_other_files` |
| The viewer leaves your file alone. With `FFREPORT` set, ffmpeg can write a log. | by reading | `open`, `child` |

**Get the terminal back**

| Promise | Held by | Where |
|---|---|---|
| `q`, Escape, Ctrl+C, SIGINT and SIGTERM restore settings. Restoring the screen needs alternate screen mode 1049. | tests | `check_ends: check_large`, `check_film: check_ends`, `check_redraw: check` |
| The mouse is off, the cursor is there and no image is left | tests of the text that is sent | `check_ends: check_traces` |
| If the terminal answers within 0.2 seconds, nothing that it says appears at the prompt afterwards, also if you leave at once or while the mouse moves | tests, with answers and moves that come up to 0.12 seconds late | `check_ends: check_answers` |
| A pane of tmux keeps its name | tests in tmux | `check_ends: check_tmux` |
| A closed window ends turnabout and ffmpeg | tests | `check_ends: check_large`, `check_film: check_closed_window` |
| Normal exit stops `ffmpeg`. After `kill -9` a stalled decoder may survive. | tests | `check_film: check_ends`, `child: nothing_that_it_started_is_left` |
| Exit allows 400 ms for reset codes and 200 ms for replies before restoring settings. | tests | `check_ends: check_deaf_terminal` |

**Look**

| Promise | Held by | Where |
|---|---|---|
| JPEG uses all eight Exif orientations. PNG is shown as stored. | tests against Pillow | `check_files: check_photos` |
| The colours of a PNG (grey, palette, 8 or 16 bits) and of a JPEG (grey, YCbCr, or red, green and blue) are right | tests against Pillow | `check_files: check_photos` |
| A picture keeps its shape, whatever the shape of a cell, if the terminal tells it. From 1.75 to 2.3 times as high as wide it counts as 2 | tests with a photo, a model and a film | `check_files: check_cells` |
| A model is seen whole, not mirrored and the right way up: y for GLB and OBJ, z for STL, with the places that a GLB gives its parts | tests for a part that is turned or scaled; nothing, tried by hand, for the rest | `check_files: check_models` |
| A model is drawn alike in any unit, from 10^-36 to 10^18 | tests with a square | `check_files: check_models` |
| A GLB is drawn from its triangles, strips and fans. One that needs `sparse` numbers or an extension is refused, and one without faces is not called broken | tests for all but the extension | `check_files: check_models` |
| The title marks partial views after about a second. Outlines can take another second. `--print` draws the whole model. | tests | `check_ends: check_large` |
| With timely input, playback keeps pace even at variable frame rates. | tests | `check_film: check_clock` |
| Skipping frames catches up by at most a second. Longer delays slow playback. | nothing, tried by hand with 0.2.0 | |
| Named films need correct colour tags. Without them ffmpeg can assume BT.601 even for HD. | tests for both matrices; nothing, tried by hand, for range and 10 bits | `check_film: check_colours` |
| A film from a phone stands upright | nothing, tried by hand with 0.2.0 | |
| A jump shows its target frame. If it stalls, press an arrow again after a second. | tests | `check_film: check_jumps`, `check_bad_jumps` |
| The title tells the end of a film from a break | tests | `check_film: check_breaks` |
| After a change of size, the picture is the one of the new size without remains | tests with a model | `check_redraw: check` |
| When idle, the viewer wakes about once a second without sending a frame. | tests with a photo and a stopped model | `check_ends: check_quiet` |

**In a script**

| Promise | Held by | Where |
|---|---|---|
| Without a terminal it prints once, and ends. A film is printed by its first picture | tests | `check_film: check_names` |
| Status is 0 even on quitting before the first frame, 1 on error (including output), 128 plus the signal number on a signal | tests for all but a closed output | `check_film: check_messages`, `check_ends`; `check_files: check_output` |
| Errors go to the standard error, after the screen is back. Those about a file name it | tests | `check_film: check_messages` |

## Together

| Promise | Held by | Where |
|---|---|---|
| Keys and signals work before the first picture of a film, while it is stopped, and during a jump | tests | `check_film: check_ends` |
| A film from a pipe leaves the keys to the terminal, and the settings that ffmpeg changed come back | tests | `check_film: check_launchers` |
| A window of any size, from 1 x 1 on, does not end the program. One that is too large ends it with a message | tests for small ones; nothing, tried by hand with 0.2.0, for large ones and for changes in a film or in true pixels | `check_ends: check_small_windows` |
| Missing ffmpeg gets a suggested command. A failure includes the first recognised error, if any. | tests | `check_film: check_messages` |
| A refused file does not touch the screen | tests for films | `check_film: check_ends` |

## What we rely on

- **ffmpeg.** It reads the file with your rights. A fault in it is a fault here, so keep it up to date.
- **raisedot** for what the terminal shows, and that the terminal draws Braille, blocks and Latin letters in one column.
- **The readers of ratshade.** The [reader proofs](ratshade.md) cover image sizes and triangle indices. They do not check the choice of pixels or corners. The application links the readers unchecked.
- **Rattle's compiler and musl.** The program needs a processor with x86-64-v3.
- **GitHub** for the program that you download. The sum beside it shows only that it arrived whole. The signature says which source and which workflow of this repository made it, and nothing about proofs.

## What we do not promise

- **That a stranger's film is harmless.** Every file of an unknown kind goes to ffmpeg, which knows many formats and has your files and your network. Open a film that you don't trust in a container or as another user, or not at all.
- **A limit for ffmpeg.** Its memory and its processor time are not counted.
- **A limit for `lines`.** In a very large window a model can need about 1 GB for lines alone, beyond the 1 GB estimate.
- **A limit of time for `--print`.** A model is drawn whole, however long that takes: a million faces that all fill the window took 53 seconds. `timeout` helps.
- **That the shell gets what you type ahead.** What you type while the program is still leaving can be lost.
- **That a cut or damaged file is marked.** What can be read is shown, and check sums are not compared.
- **Pixels that are not square.** Films with such ones come out too narrow or too wide.
- **Colours of single corners (`COLOR_0`), animated models, Draco, sound, subtitles, repeated GIFs.** Use [ratshade](https://github.com/ay27/ratshade) for stills of supported models and [mpv](https://mpv.io) for sound and subtitles.
- **Little work while a model turns.** It takes about half a processor and up to 1.5 MB a second. Space stops it.
- **256-colour terminals and `NO_COLOR`.** `--plain` writes ASCII without colour. Other modes use 24-bit colour even in files.
- **Everything after `kill -9` or `kill -STOP`.** Use `reset`.

## Rebuilding a release

In a source checkout on Ubuntu 24.04 x86-64 with Bazelisk as bazel, Git, curl, zstd, GNU tar, gzip, make and the same GCC and linker as the release, `tools/rebuild.sh vX.Y.Z` fetches the tag, checks the pinned Rattle compiler package, builds the program and compares the whole archive byte for byte with the download.
