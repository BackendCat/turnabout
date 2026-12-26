"""Build a disposable Cargo workspace from the reviewed Rattle sources.

This is a narrow release adapter. Never infer general equivalence from it.
Run from the project root. Review source changes before updating the digest.
"""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import re

COIL = {"coilson": ("third_party/coilson", ""), "strict": ("strict", "coilson")}
PROJECTS = {
    "claims": {**COIL, "claims": (".", ""), "grammar": ("grammar", ""),
               "document": ("document", "grammar"),
               "claimloss-core": ("cli", "claims coilson strict document")},
    "mounts": {**COIL, "mounts": (".", ""), "locations": ("cli", "mounts coilson strict")},
    "runewarn": {"runewarn": (".", ""), "scanner": ("cli", "runewarn")},
}

# Protect literals and comments even when they span lines. The supported
# clauses use AnTT identifiers with apostrophes, but no AnTT character literals.
TOKEN = re.compile(r'''//[^\n]*|/\*|(?:br|r)(\#*)"|"(?:[^"\\]|\\.)*"|'(?:[^'\\\n]|\\.)'|"''', re.S)


def mask(src):
    chars = list(src)
    at = 0
    while m := TOKEN.search(src, at):
        at = m.end()
        if m[0] == "/*":
            depth = 1
            while depth:
                opening = src.find("/*", at)
                close = src.find("*/", at)
                if close < 0:
                    raise ValueError("unterminated comment")
                if 0 <= opening < close:
                    depth += 1
                    at = opening + 2
                else:
                    depth -= 1
                    at = close + 2
        elif m[1] is not None:
            end = '"' + m[1]
            at = src.index(end, at) + len(end)
        elif m[0] == '"':
            raise ValueError("unterminated string")
        chars[m.start():at] = re.sub(r"[^\n]", "~", src[m.start():at])
    return "".join(chars)


CLAUSE = re.compile(r"(?m)^[ \t]*(?:(requires|ensures)(?:[ \t]+\w+)?|ghost(?:[ \t]+\w+[ \t]*=)?|prove!)[ \t]*\{")
ATTR = re.compile(r"(?m)^[ \t]*#!?\[(?:targets\(~+\)|dialect\(Rust\)|partial|total|derive\([\w, ]+\))\][ \t]*$")


FIELDS = {
    **{f"_deps/raisedot/src/{file}.rt": "sized" for file in ("lib", "frame", "picture")},
    "_deps/raisedot/src/light.rt": "divided",
    "_deps/raisedot/src/raw.rt": "there",
    "_deps/raisedot/src/blocks.rt": "small",
    "sha1/src/stream.rt": "waits",
    "_deps/passhash/hashing/sha256/src/stream.rt": "waits",
    "_deps/passhash/hashing/sha2_512/src/stream.rt": "waits",
    "_deps/rattle/examples/zlib/common/src/target.rt": "inside full",
    "_deps/rattle/examples/zlib/format/src/huffman.rt": "each agree",
    "_deps/rattle/examples/zlib/format/src/bits.rt": "within",
    "_deps/rattle/examples/zlib/inflate/src/symbols.rt": "room same",
    "_deps/rattle/examples/zlib/inflate/src/table.rt": "fit",
    "third_party/exograph/exo_bignum/src/modulus.rt": "fit valid",
    "third_party/exograph/exo_der/src/reader.rt": "within",
    "third_party/exograph/exo_ecdsa/src/lib.rt": "fit",
    "third_party/exograph/exo_ecdsa/src/point.rt": "valid",
}
MODELS = {
    "_deps/raisedot/src/lib.rt": "Canvas",
    "_deps/raisedot/src/picture.rt": "Picture",
    "_deps/raisedot/src/frame.rt": "Frame",
    "_deps/raisedot/src/screen.rt": "Screen",
    "third_party/exograph/exo_bignum/src/modulus.rt": "Elem Modulus",
    "third_party/hognose/x509/src/cert.rt": "Cert",
    "document/src/lib.rt": "Node Element",
    "_deps/rattle/examples/zlib/common/src/target.rt": "Target",
    "_deps/rattle/examples/zlib/format/src/huffman.rt": "Code",
    "_deps/rattle/examples/zlib/format/src/bits.rt": "Bits",
}


def erase(src, name="", project=""):
    if project == "turnabout":
        import viewer
        src = viewer.prepare(name, src)
    if name == "third_party/zstd_decoder/src/lib.rs":
        # Only the Rattle module is part of this build.
        alternate = src[src.index("#[cfg(stripped)]"):src.index("#[doc(hidden)]\npub mod huf4;")]
        if hashlib.sha256(alternate.encode()).hexdigest() != "b32a097080066cf2a1e93da5f68379740a631faefa01bb84d0d29a7fac3e0ef5":
            raise ValueError("changed zstd module")
        src = src.replace(alternate, "")
    if name in ("hashing/src/lib.rt", "_deps/attested/hashing/src/lib.rt") and "ghost waits:" in src:
        old = "    ghost waits: { length rest ≡ count % 64 },"
        if src.count(old) != 1:
            raise ValueError("changed hash state")
        src = src.replace(old, "")
    if name in FIELDS:
        for field in FIELDS[name].split():
            src, count = re.subn(r"(?m)^    ghost " + field + r": \{[^{}]*\},$", "", src)
            if count != 1:
                raise ValueError(f"expected ghost field {field}")
    if project == "attested" and name == "cli/src/main.rt":
        for pattern, expected in [(r"    ghost paths: \{ specs.Paths \}", 4),
                                  (r"    ghost path: \{ List . \}", 2),
                                  (r"    always io \{ .* \}", 4)]:
            src, count = re.subn("(?m)^" + pattern + "$", "", src)
            if count != expected:
                raise ValueError("changed file session")
    if project in ("evtx", "attested"):
        src = re.sub(r"(?m)^    panics_only_if \{ ⊤ \}$", "", src)
    code = mask(src)
    edits = []
    at = 0
    while m := CLAUSE.search(code, at):
        depth = 1
        for i in range(m.end(), len(code)):
            depth += (code[i] == "{") - (code[i] == "}")
            if depth == 0:
                break
        else:
            raise ValueError("unterminated clause")
        at = i + 1
        if not m[1] and code.startswith(";", at):
            at += 1
        if code[at:].partition("\n")[0].strip():
            raise ValueError("unexpected text after clause")
        edits.append((m.start(), at, "\n" * code[m.start():at].count("\n")))
    for m in ATTR.finditer(code):
        new = ""
        if "derive(" in m[0]:
            traits = [s.strip() for s in m[0].split("(")[1].split(")")[0].split(",")]
            if "Drop" not in traits:
                continue
            traits.remove("Drop")
            if traits:
                new = "#[derive(" + ", ".join(traits) + ")]"
        elif "targets(" in m[0] and 'targets("x86_64-linux")' not in src[m.start():m.end()]:
            raise ValueError("unexpected target")
        edits.append((m.start(), m.end(), new))
    end = len(src)
    for start, stop, new in sorted(edits, reverse=True):
        if stop > end:
            raise ValueError("overlapping edits")
        src = src[:start] + new + src[stop:]
        end = start
    if name in MODELS and "Model" in src:
        src = re.sub(r"(?m)^use (core|std)::marker::Model;$", "", src)
        for model in MODELS[name].split():
            # A runtime item left inside an impl prevents this match.
            src, count = re.subn(r"(?m)^impl(?:<'a>)? Model for " + model + r"(?:<'a>)? \{\s*\}$", "", src)
            if count != 1:
                raise ValueError(f"unexpected Model for {model}")
    if re.search(r"\b(ghost|requires|ensures|unsafe)\b|prove!|\balways\s+io\s*\{|"
                 r"#!?\[(targets|dialect|partial|total|never_panics|unconfined|keyed_by)\b",
                 mask(src)):
        raise ValueError("unsupported syntax")
    remaining = mask(src)
    for attr in re.finditer(r"#!?\s*\[([^\]]*)\]", remaining):
        if not re.fullmatch(r"(?:test|cfg\(test\)|derive\((?:Clone|Copy|PartialEq|Eq|Debug|Default|Hash|Ord|PartialOrd|,| )+\)|inline(?:\((?:always|never)\))?|forbid\(unsafe_code\)|allow\(clippy::(?:manual_div_ceil|too_many_arguments)\)|doc\(hidden\)|non_exhaustive)", attr[1]):
            raise ValueError("unknown attribute: " + attr[1])
    if re.search(r"\b(?:panics_only_if|invariant|decreases|unconfined|Model|keyed_by|never_panics)\b|\b(?:include|asm|global_asm|prove)\s*!|\bextern\s+~", remaining):
        raise ValueError("unreviewed construct")
    return src


FLAGS = """#[cfg(all(target_os = "linux", target_arch = "x86_64"))]
const NOFOLLOW: i32 = 1 << 17;
#[cfg(all(target_os = "linux", target_arch = "aarch64"))]
const NOFOLLOW: i32 = 1 << 15;
#[cfg(target_os = "linux")]
const NONBLOCK: i32 = 1 << 11;
#[cfg(target_os = "macos")]
const NOFOLLOW: i32 = 0x100;
#[cfg(target_os = "macos")]
const NONBLOCK: i32 = 4;"""


def adapt(name, src, project=""):
    def change(old, new):
        nonlocal src
        if src.count(old) != 1:
            raise ValueError(f"{name} expected once: {old}")
        src = src.replace(old, new)
    if name.endswith("/src/main.rt") and "fn main() -> u8" in src:
        src = re.sub(r"fn main\(\) -> u8\s*\{", "fn main() -> u8 {", src)
        change("fn main() -> u8 {", """fn main() -> std::process::ExitCode {
    run().into()
}

fn run() -> u8 {""")
    if "env::try_args()" in src:
        change("env::try_args()", "env::args_os().map(|a| a.into_string()).collect::<Result<Vec<_>, _>>().map(Vec::into_iter)")
    if name == "cli/src/main.rt" and project == "attested":
        change("use std::env::{self, Args};", """type Args<'a> = std::slice::Iter<'a, Vec<u8>>;""")
        change("use std::fs::logged::Logged;", "use std::io::{Read, Write};")
        change("Logged::metadata(file)", "file.metadata()")
        change("io::stdout_session()", "io::stdout().lock()")
        change("io::write(file, &line)", "if file == 1 { io::stdout().write(&line) } else { io::stderr().write(&line) }")
        change("fn run() -> u8 {", """fn run() -> u8 {
    let raw: Vec<_> = std::env::args_os().map(OsString::into_vec).collect();""")
        src = src.replace("env::args()", "raw.iter()").replace(".next_bytes()", ".next().map(Vec::as_slice)")
    if name == "_deps/treelog/src/vectors.rt":
        # Rattle tests return zero for success. Carry every one into cargo test.
        def wrapper(m):
            fn = m[1]
            return f"#[test]\nfn {fn}() {{ assert_eq!({fn}_status(), 0); }}\nfn {fn}_status() -> u8 {{"
        src, count = re.subn(r"(?m)^#\[test\]\nfn (\w+)\(\) -> u8 \{$", wrapper, src)
        if count != 13:
            raise ValueError("changed treelog test set")
    if project == "layertrail" and name == "src/lib.rt":
        for function in (("admit", "extend") if "fn admit<T: Drop>" in src else ()) + ("decide", "seal"):
            change(f"fn {function}<T: Drop>", f"fn {function}<T>")
    if project == "sigma-hits" and name == "cli/src/main.rt":
        change("use std::{env, io};", "use std::env;\nuse std::io::{self, Read, Write};")
        change("io::read(0, &mut buf)", "io::stdin().read(&mut buf)")
        change("io::write(fd, bytes)", "(if fd == 1 { io::stdout().write(bytes) } else { io::stderr().write(bytes) })")
    if project == "evtx" and ".extend_from_bytes(" in src:
        src = src.replace(".extend_from_bytes(", ".extend_from_slice(")
    if project in ("evtx", "aptlint") and ("as_os_str().as_bytes()" in src or "OsStr::from_bytes(" in src):
        src += "\nuse std::os::unix::ffi::OsStrExt;\n"
    if name == "_deps/rattle/examples/zlib/bytes/src/lib.rt":
        change("use core::simd::prelude::{SimdPartialEq, u8x16, u8x32};", "")
        change("use core::slice::chunk_at_mut;", """fn chunk_at_mut<const N: usize>(s: &mut [u8], at: usize) -> &mut [u8; N] {
    (&mut s[at..at+N]).try_into().unwrap()
}""")
        change("u8x16::from_slice(s.split_at(at).1.split_at(16).0).to_array()", "s[at..at+16].try_into().unwrap()")
        change("""(u8x32::from_slice(a)
        .simd_eq(u8x32::from_slice(b))
        .to_bitmask()
        + 1)
        .trailing_zeros() as usize""", "a.iter().zip(b).take_while(|(x, y)| x == y).count()")
    if project == "layertrail" and name == "cli/src/store.rs":
        change("0o400000 | 0o4000", "NOFOLLOW | NONBLOCK")
        change("    if let Ok(file) = OpenOptions::new()", '    #[cfg(all(target_os = "linux", target_arch = "x86_64"))]\n    if let Ok(file) = OpenOptions::new()')
        change("open(&child(parent.as_ref().unwrap_or(root), part))?", "open_part(parent.as_ref().unwrap_or(root), part)?")
        change("symlink_metadata(child(root, name))", "probe_part(root, name)")
        src += "\n" + FLAGS + "\n" + Path(__file__).with_name("layout.rs").read_text()
    if name == "cli/src/main.rt" and "OsString::from_vec" in src:
        change("use std::ffi::OsString;", "use std::ffi::OsString;\nuse std::os::unix::ffi::{OsStrExt, OsStringExt};")
    if "use std::fs::logged::Reader;" in src:
        if name == "src/lib.rt":
            change("use std::fs::logged::Reader;", "use std::fs::File as Reader;")
        elif name == "cli/src/input.rt":
            change("use std::fs::logged::Reader;", "")
            change("const NOFOLLOW: i32 = 0o400000;\nconst NONBLOCK: i32 = 0o4000;", FLAGS)
            change("Reader::new(file)", "file")
            change("&reader.into_inner()", "&reader")
    if name.endswith("/src/main.rt") or name.endswith("/src/main.rs"):
        match, = re.findall(r"fn main\(\)(?: -> std::process::ExitCode)? \{", src)
        change(match, match + " install_panic_hook();")
        # Change only the human version line. VERSION also enters SARIF.
        if project and project not in ("claims", "mounts", "turnabout"):
            note = Path(__file__).with_name("version.txt").read_text().strip()
            if project == "git-verify-range":
                # The internal checker prints its version for *any* argument.
                # Only the launcher's --version request gets the notice.
                change('println!("git-verify-range {}", VERSION);',
                       'let suffix = if std::env::args_os().nth(1).as_deref() == '
                       'Some(std::ffi::OsStr::new("--version")) { " ' + note + '" } else { "" };'
                       ' println!("git-verify-range {}{}", VERSION, suffix);')
            elif project == "attested":
                old, = re.findall(r'return Some\(" \d+\.\d+\.\d+"\);', src)
                change(old, old.replace('");', ' ' + note + '");'))
            else:
                label = "dkim-check" if project == "dkim" else project
                marker = label + (" {VERSION}" if project == "sigma-hits" else " {}")
                change('"' + marker, '"' + marker + " " + note)
        src += "\n" + Path(__file__).with_name("panic.rs").read_text()
    return src


# The pinned upstream shares these four files between ports.
LINKS = {f"_deps/rattle/examples/zlib/{file}.rt":
         f"../../../../third_party/{repo}/examples/zlib/{file}.rt"
         for file, repo in [("inflate/src/tables", "fdeflate"),
                            ("common/src/bits", "fdeflate"),
                            ("common/src/output", "zlib-ng"),
                            ("common/src/tables", "zlib")]}


def sources(project):
    for crate, (folder, deps) in PROJECTS[project].items():
        root = Path(folder) / "src"
        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"missing or linked source directory: {root}")
        seen = set()
        for path in sorted(root.rglob("*")):
            if path.is_dir() and not path.is_symlink():
                continue
            if path.is_symlink() and str(path.readlink()) != LINKS.get(str(path)):
                raise ValueError(f"unexpected link: {path}")
            if project == "turnabout" and str(path) == "app/src/licenses.txt" and path.is_file():
                continue
            if not path.is_file() or path.suffix not in (".rt", ".rs") or str(path.with_suffix("")).casefold() in seen:
                raise ValueError(f"unexpected source: {path}")
            seen.add(str(path.with_suffix("")).casefold())
            yield crate, deps, path


LAUNCHERS = {
    "claims": ("claimloss", "inventory"),
    "mounts": ("keepmounts", "storage.py", "command.py"),
    "runewarn": ("scripts/runewarn-git",),
}


def digest(project):
    h = hashlib.sha256()
    for crate, deps, path in sources(project):
        h.update(f"{crate} {deps} {path}\n".encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    # New local crates (even if absent from the graph) need an explicit review.
    local = sorted(path for path in Path(".").rglob("*")
                   if not any(part.startswith(".") or part in ("_deps", "bazel-bin",
                              "bazel-out", "bazel-testlogs") for part in path.parts)
                   and (path.suffix in (".rt", ".rs", ".bzl") or path.name in ("BUILD", "BUILD.bazel")))
    for path in local:
        if path.is_symlink():
            raise ValueError(f"unreviewed source link: {path}")
        h.update(f"{path}\n".encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    files = [Path(d) / "BUILD.bazel" for d, _ in PROJECTS[project].values()]
    for path in (Path("tools/portable/graph.json"), Path("tools/portable/cases.json.gz")):
        if path.exists():
            files.append(path)
    workflow = "proved"
    if project == "turnabout":
        workflow = "build"
        files.extend(map(Path, ("app/src/licenses.txt", "tests/portable.py")))
    for path in files + list(map(Path, ("MODULE.bazel", f".github/workflows/{workflow}.yml", *LAUNCHERS[project]))):
        h.update(f"{path}\n".encode())
        h.update(hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def location_table(files):
    # Retain the original line numbers of unconfined .rs code. File paths
    # come from Cargo's workspace-relative panic locations.
    rows = ["fn original(file: &str, line: u32) -> Option<(&'static str, u32)> {",
            "    match (file, line) {"]
    for cargo, path, source, translated in files:
        before = source.splitlines()
        after = translated.splitlines()
        for op, i, j, a, b in difflib.SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
            if op == "equal" or (op == "replace" and j-i == b-a):
                rows.append(f'        ("{cargo}", {a+1}..={b}) => Some(("{path}", line - {a} + {i})),')
    return "\n".join(rows + ["        _ => None,", "    }", "}", ""])


def generate(project, dest):
    dest.mkdir(parents=True, exist_ok=False)
    (dest / "Cargo.toml").write_text("""[workspace]
resolver = "2"
members = %s
[profile.release]
overflow-checks = true
panic = "abort"
strip = true
""" % list(PROJECTS[project]))
    files = []
    for crate, deps, path in sources(project):
        out = dest / crate
        (out / "src").mkdir(parents=True, exist_ok=True)
        (out / "Cargo.toml").write_text(f"""[package]
name = "{crate}"
edition = "2024"
version = "0.0.0"
[dependencies]
""" + "".join(f'{d} = {{path = "../{d}"}}\n' for d in deps.split()))
        try:
            data = adapt(str(path), erase(path.read_text(encoding="utf-8"), str(path), project), project)
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
        folder = PROJECTS[project][crate][0]
        result = out / path.relative_to(folder).with_suffix(".rs")
        result.parent.mkdir(parents=True, exist_ok=True)
        result.write_text(data, encoding="utf-8")
        if path.suffix == ".rs":
            files.append((result.relative_to(dest), path, path.read_text(), data))
        if path.name in ("main.rs", "main.rt"):
            entry = result
            binary = crate
    if project == "turnabout":
        lib = Path("_deps/libc-0.2.180").resolve()
        with (entry.parent.parent / "Cargo.toml").open("a") as cargo:
            cargo.write("libc = {path = " + json.dumps(str(lib)) + "}\n")
        for file in ("native.rs", "decoder.rs", "licenses.txt"):
            folder = Path("app/src" if file == "licenses.txt" else "tools/portable")
            (entry.parent / file).write_bytes((folder / file).read_bytes())
    with entry.open("a", encoding="utf-8") as main:
        main.write("\n" + location_table(files))

    # Compare a real release build with an independent Rattle overflow probe.
    sample = Path(__file__).with_name("overflow.rs").read_text()
    probe = adapt("probe/src/main.rs", sample)
    name = "examples/overflow.rs"
    target = dest / binary / name
    target.parent.mkdir(exist_ok=True)
    target.write_text(probe + "\n" + location_table([
        (target.relative_to(dest), "external/laneprobe+/src/main.rs", sample, probe)]))

    if "bytes" in PROJECTS[project]:
        examples = dest / "bytes/examples"
        examples.mkdir()
        (examples / "lanes.rs").write_bytes(Path(__file__).with_name("lanes.rs").read_bytes())

    if project == "runewarn":
        tests = dest / "scanner/tests"
        tests.mkdir()
        (tests / "open.rs").write_bytes(Path(__file__).with_name("open.rs").read_bytes())


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    graph = Path("tools/portable/graph.json")
    if graph.exists():
        key, = re.findall(r'(?m)^    name = "([a-z_]+)",', Path("MODULE.bazel").read_text().split(")", 1)[0])
        key = key.replace("_", "-")
        PROJECTS[key] = json.loads(graph.read_bytes())
        LAUNCHERS[key] = {"git-verify-range": ("git-verify-range",), "attested": ("attested-batch",)}.get(key, ())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", choices=PROJECTS)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    current = digest(args.project)
    if args.output is None:
        print(current)
    elif current != Path("tools/portable/reviewed.sha256").read_text().strip():
        parser.error("review source and adapter changes first")
    else:
        generate(args.project, args.output)
