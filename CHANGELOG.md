# Changelog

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
