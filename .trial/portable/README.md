# Optional native builds

One adapter serves all eleven repositories. It covers specific source trees
and dependency versions. It does not implement the Rattle language.
Keep the Rattle build, Action downloads and hook pins separate.

Unproved archives use the same Rattle sources and undergo comparison tests, but Rattle's compiler proof does not cover the rustc executables.

## Updating a program

1. Review the changes to the Rattle tools, standard library, modules,
   sources and scripts. Review the dependency list against BUILD.bazel.
   The three small graphs are in erase.py. Other programs carry
   tools/portable/graph.json mapping crate names to a source directory and
   a space-separated list of dependencies. Check external commits in
   ci.py against the program's module versions.
2. In a disposable clean program checkout run the following commands.
   Replace APP with the repository name. The first command fetches
   pinned public dependencies into a new _deps folder if needed.

   ```sh
   tool=../rattle-prebuilt/portable
   python3 -I "$tool/review.py" APP
   cat tools/portable/reviewed.sha256
   python3 -I "$tool/test_erase.py"
   python3 -I "$tool/test_package.py"
   python3 -I "$tool/test_gate.py"
   ```

3. Inspect the proposed change. Never update reviewed.sha256 automatically.
   Even new Rust syntax that would compile must stop generation until
   reviewed. Make any required repair here and add a rejection test.
   If the source set is understood, record its digest in the program.
   Inspect the generated Cargo tree before shipping. Use erase.py with
   the graph name from archives.py and an unused output directory.
4. Test the installed files. For example, use a clean checkout, rustc
   1.93.0 with the musl target, and a directory containing the proved
   archive and its .sha256 file. Run the two commands in separate clean
   checkouts with the same sibling directories. Use new output paths.

   ```sh
   python3 -I ../rattle-prebuilt/portable/ci.py APP ../reference ../answers
   python3 -I ../rattle-prebuilt/portable/ci.py APP ../reference ../answers \
     --target x86_64-unknown-linux-musl --output ../extra
   ```

5. Pin all composite actions in the consumer workflow to the same
   published full commit of this repository. Never copy the adapter
   into a consumer. Tag only after that commit is available.

## What gets compared

tools/portable/cases.json.gz is gzip JSON. The three entries are common
rows, extra Linux rows and a dictionary of input files. Each row has
arguments, stdin hash, relative file map and a failed-write flag. File
values are hashes or link, dir, fifo and large. Each hash is SHA-256 of
the original bytes. Its dictionary entry is base64 of gzip of the bytes.
replay.py checks the input hash, status, stdout and stderr without text
normalization. It records the corpus digest and rows of status and two
hex strings. Negative status means a signal. A closed pipe stands in for
/dev/full on macOS. Only Linux accepts arbitrary byte names.

The independent unproved.yml tag run records fresh answers from its reference archive on x86 Linux.
It also runs the installed examples. examples.py fetches pinned public
test inputs for evtx and sigma-hits. No Sigma rules enter an archive.
Each target checks its own unpacked archive, with overflow checks on.
Keep the independent Rattle expectations for overflow.rs and lanes.rs
in ci.py under review when changing compilers or the bytes library.
Matching these cases does not imply equal timing, memory handling,
all panic diagnostics or behavior on every file system.

## Release boundary

The proved draft can be published on its own. The reference action waits
for the matching release.yml draft job on this repository, SHA and tag.
A missing runner can delay only unproved.yml. Runewarn uses its existing
attested draft and verifies the pin-only tag commit first. The four native
jobs have read access. Signing and attaching are separate jobs without a
checkout. They check the matching native files, hashes and tag. Attachment
also checks that the draft still has the same proved bytes. Keep the draft
open to receive extras. If a comparison fails, investigate before making
a new release. Never replace files in a published release.

The only output exception is a successful --version. Check the exact
proved version with one space and the sentence in version.txt appended.
Keep its exit status and empty stderr. Other output stays byte for byte.
Claimloss exits 3 on failed report writes from 0.2.0 onward.

## Retrying jobs

Give the step recording answers an id such as `record`. Export its
`steps.record.outputs.answers` as the answers job's `answers` output.
Make native and both gate jobs depend directly on that job and pass
`answers: ${{ needs.answers.outputs.answers }}` to all three actions.
Pin the three actions and reference together. A new answers job starts a
new group. Retrying one native job keeps its successful siblings.
Older workflows need a pin and wiring update. Rerun those in full.

## Turnabout

The Linux application itself is built without proofs. Its build checks
selected Rattle libraries. The optional binaries have no proofs.
Use the pinned raisedot checkout and the checked libc source from
viewer.py. Review the two native Rust modules alongside the substitutions.
They implement signals, the terminal and the decoder process on each OS.
The mesh reader decodes embedded textures sequentially.

Instead of a command corpus the viewer uses tests/portable.py. It checks
the installed sample files, version warning, notices, closed output,
static frames and interactive redraws against the Linux archive. It also
checks raw mode, keyboard and mouse events, signal exits and the terminal
helper. It reports throughput without treating machine speed as a gate.
