"""Writes app/src/licenses.txt, which `turnabout --licenses` prints. Run it after a change to any of the files that it reads.

    licenses.py [path/to/rattle]    the folder with Rattle's library and NOTICE, by default .cache/upstream/rattle

The program is linked with Rattle's library, so it carries that library's notices: the entries of NOTICE that speak of the
library, and the license files of every project that the library has code of. A text that several projects share is printed
once.
"""

import pathlib
import re
import sys

RULE = "=" * 80
HERE = pathlib.Path(__file__).resolve().parent.parent
OWN = [
    ("turnabout, and raisedot, which draws in it (https://github.com/BackendCat/raisedot)", "LICENSE"),
    ("Raw mode, after ratterm (https://github.com/KakiGit/ratterm)", "third_party/ratterm/LICENSE"),
    ("The readers of PNG, JPEG, GLB, OBJ and STL, from ratshade (https://github.com/ay27/ratshade)", "third_party/ratshade/LICENSE"),
    ("musl, a library for C (https://musl.libc.org)", "third_party/musl/COPYRIGHT"),
    ("The standard library of Rattle (https://github.com/anthropics/rattle)", "third_party/rattle/LICENSE"),
]
IS_NOTICE = re.compile(r"(UNLICENSE|LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT|AUTHORS|CREDITS)([-._][\w.-]*)?", re.IGNORECASE)


def library_entries(notice):
    """The entries about the library, each whole, and the headings above them. A heading has two empty lines before it."""
    kept = []
    for section in re.split(r"\n{3,}", notice.strip()):
        heading, *entries = section.split("\n\n")
        entries = [entry for entry in entries if "library" in entry]
        if entries:
            kept.append("\n\n".join([heading, *entries]))
    return "\n\n\n".join(kept)


def license_files(rattle):
    library = rattle / "library"
    folders = [place for parent in library.rglob("third_party") for place in parent.iterdir() if place.is_dir()]
    # Rattle's NOTICE also names projects whose licences live outside library/.
    for name in ("bumpalo", "crossbeam", "fdlibm", "flume", "rustix"):
        folders.append(rattle / "third_party" / name)
    for folder in sorted(folders):
        yield from sorted(file for file in folder.iterdir() if file.is_file() and IS_NOTICE.fullmatch(file.name))


rattle = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else HERE / ".cache/upstream/rattle")
parts = [f"{title}\n\n{(HERE / file).read_text().strip()}" for title, file in OWN]
entries = library_entries((rattle / "NOTICE").read_text())
parts.append("Rattle's own notice\n\n" + (rattle.parent / "NOTICE").read_text().strip())
parts.append("From Rattle's list of the works that it adapts or follows: what concerns the library\n\n" + entries)

names, texts = {}, {}
for file in license_files(rattle):
    text = file.read_text().strip("\n")
    key = " ".join(text.split())
    names.setdefault(key, []).append(str(file.relative_to(rattle)))
    texts.setdefault(key, text)
own = {" ".join((HERE / file).read_text().split()) for _, file in OWN}
parts += ["\n".join(names[key]) + ("\n\nThe same text as above." if key in own else "\n\n" + texts[key]) for key in names]
(HERE / "app/src/licenses.txt").write_text(f"\n\n{RULE}\n".join(parts) + "\n")
