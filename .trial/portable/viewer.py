"""Exact substitutions for turnabout. Keep native code out of the proof eraser."""
from pathlib import Path
import hashlib
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent


def libc():
    archive = Path("_deps/libc.crate")
    subprocess.run(["curl", "-qfsSL", "--retry", "3", "--max-time", "60", "-o", archive,
                    "https://static.crates.io/crates/libc/libc-0.2.180.crate"], check=True, timeout=260)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != "bcc35a38544a891a5f7c865aca548a982ccb3b8650a5b06d0fd33a10283c56fc":
        raise ValueError("changed libc crate")
    with tarfile.open(archive) as tar:
        tar.extractall("_deps", filter="data")


def prepare(name, src):
    def change(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError(f"{name}: expected once: {old}")
        src = src.replace(old, new)

    def section(start, end, replacement):
        a = src.index(start)
        change(src[a:src.index(end, a)], replacement)

    if name == "_deps/raisedot/src/edit.rt":
        change("use core::slice::fill_bytes;", "")
        change("fill_bytes(&mut self.cells, 0)", "self.cells.fill(0)")
    if name in ("room/src/lib.rt", "third_party/ratshade/img_dec/src/lib.rt", "third_party/ratshade/mesh_io/src/lib.rt"):
        change("#![total(derives)]", "")
    if name in ("_deps/raisedot/src/light.rt", "_deps/raisedot/src/picture.rt"):
        change(" -> Rgb + Drop>", " -> Rgb>")
    if name in ("third_party/ratshade/mesh_io/src/" + n for n in ("glb.rt", "json.rt", "types.rt")):
        change("use core::num::MaybeNan;", "")
        src = src.replace("MaybeNan<f64>", "f64").replace("MaybeNan::new", "f64::from")
        for ty in ("f32", "f64"):
            src = src.replace(f"MaybeNan::<{ty}>::new", f"{ty}::from")
        if name.endswith("glb.rt"):
            change("use std::thread;", "")
            section("    let (left_res, right_res) = thread::join(", "    let mut left = left_res", """    let left_res = decode_image_range(bin, jobs, start, mid, left_workers, room);
    let right_res = decode_image_range(bin, jobs, mid, end, right_workers, room);
""")
        else:
            change("use core::num::casts::FloatCast;", "")
            if name.endswith("json.rt"):
                change("FloatCast::cast(n)", "n as u32")
            else:
                change("FloatCast::cast(v)", "v as f32")
                for axis in "xyz":
                    change(f"FloatCast::cast(v.{axis})", f"v.{axis} as f64")
    if name.startswith(("_deps/raisedot/solid/src/", "app/src/")):
        # Here Model is the actual 3D mesh. Keep rejecting proof models.
        if "impl Model for" in src or "marker::Model" in src or "SceneMesh" in src:
            raise ValueError("unexpected model")
        import re
        src = re.sub(r"\bModel\b", "SceneMesh", src)
    if name in ("app/src/main.rt", "app/src/stage.rt", "app/src/terminal.rt"):
        change("use std::signal::", "use crate::native::")
    if name in ("app/src/input.rt", "app/src/terminal.rt"):
        change("use std::os::linux;", "use crate::native;")
        src = src.replace("linux::", "native::")
    if name in ("app/src/ffmpeg.rt", "app/src/film.rt"):
        change("use child::Child;", "use crate::decoder::Child;")
    if name == "app/src/main.rt":
        change("mod ffmpeg;", "mod native;\nmod decoder;\nmod ffmpeg;")
        change("fn main() -> ExitCode", "fn main() -> std::process::ExitCode")
        change('const VERSION: &str = "turnabout 0.3.1\\n";',
               'const VERSION: &str = "turnabout 0.3.1 ' + (HERE / "version.txt").read_text().strip() + '\\n";')
    if name == "app/src/film.rt":
        change("use std::os::fd::FromRawFd;", "")
        change("unsafe { File::from_raw_fd(0) }", "crate::native::stdin_file()")
    if name == "app/src/ffmpeg.rt":
        change("file:/proc/self/fd/0\"", 'file:{}", crate::decoder::INPUT')
    if name == "app/src/terminal.rt":
        section("const TCGETS:", "/// Ends a sequence", "use native::{Settings, EAGAIN, EINTR};\n\n")
        section("/// `struct termios`", "pub const READABLE", "")
        section("const EINTR:", "/// How large", "")
        change("native::ioctl_tiocgwinsz(STDOUT, TIOCGWINSZ,", "native::size(STDOUT,")
        change("    before: Settings,\n", "    before: Settings,\n    _rescue: native::Rescue,\n")
        section("        let terminal = opened", "        let signals = signals()?", """        let terminal = native::opened(1)?;
        let is_shared = !io::stdin().is_terminal();
        let (before, raw) = native::settings(terminal, is_shared)?;
""")
        section("        let mut raw = before;", "        let traces =", """        let rescue = native::Rescue::start(terminal, before)?;
        native::set(terminal, &raw)?;
""")
        change("Ok(Session { terminal,", "Ok(Session { _rescue: rescue, terminal,")
        change("checked(native::ioctl_tcgets(self.terminal, TCSETS, &mut self.raw))?;", "native::set(self.terminal, &self.raw)?;")
        for which in ("TCIFLUSH", "TCOFLUSH"):
            change(f"native::ioctl_ficlone(terminal, TCFLSH, {which})", f"native::flush(terminal, libc::{which})")
        section("    let mut before = before;", "\n}", "    let _ = native::set(terminal, &before);")
        section("/// A terminal that the shell", "/// Sends text now", "")
        change('opened(b"/proc/self/fd/2\\0")', "native::opened(2)")
        section("fn clear_flags(", "pub fn write(", "pub use native::fill_streams;\n\n")
    return src
