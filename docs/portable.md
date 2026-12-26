# Turn the donut on a Mac, ARM Linux or an older PC

These optional downloads are built with rustc. Nothing in them is proved.
The release compares frames with the x86-64-v3 Linux program. That viewer
also runs without proofs. Its Rattle build checks proofs of some parts
separately. See `docs/guarantees.md` in the archive.

| System | Archive for 0.3.1 |
| --- | --- |
| Apple silicon | `turnabout-0.3.1-macos-arm64-unproved.tar.gz` |
| Intel Mac | `turnabout-0.3.1-macos-x86_64-unproved.tar.gz` |
| Linux ARM64 | `turnabout-0.3.1-linux-arm64-unproved.tar.gz` |
| Older x86-64 Linux, no AVX2 needed | `turnabout-0.3.1-linux-x86_64-old-unproved.tar.gz` |

A [release](https://github.com/BackendCat/turnabout/releases/tag/v0.3.1)
can have just the regular Linux files. Each optional archive has a matching
`.sha256` file. The bare `turnabout` download is for x86-64-v3 Linux only.

## Download and check

Use an empty folder and [GitHub CLI](https://cli.github.com/) for the
attestation. A Mac running the shell under Rosetta will select Intel.
On Linux replace the first line with `platform=linux-arm64` or
`platform=linux-x86_64-old` and use `sha256sum -c` in place of `shasum -a 256 -c`.

```sh
platform=macos-$(uname -m)
name=turnabout-0.3.1-$platform-unproved
file=$name.tar.gz
url=https://github.com/BackendCat/turnabout/releases/download/v0.3.1
curl -fLO "$url/$file" &&
  curl -fLO "$url/$file.sha256" &&
  shasum -a 256 -c "$file.sha256" &&
  gh attestation verify "$file" --repo BackendCat/turnabout \
    --source-ref refs/tags/v0.3.1 \
    --signer-workflow BackendCat/turnabout/.github/workflows/unproved.yml &&
  tar -xzf "$file" &&
  cd "$name" &&
  ./turnabout --version
```

Stop if either check fails. Look for `OK`, a successful verification and
a version line that says `Unproved`.

## If macOS blocks the first command

There is no Apple Developer ID signature or notarization. Check the file
and its origin as above. Only if you trust it, follow
[Apple's instructions](https://support.apple.com/en-us/102445)
under System Settings > Privacy & Security > Open Anyway for this program.
Retry the command. Leave Gatekeeper on. If macOS reports damage or malware,
stop.

## First example

Run this inside the extracted folder in a UTF-8 terminal.

```sh
./turnabout --as ascii samples/donut.glb
```

Drag to turn it, press `m` to change views and `q` or Ctrl+C to leave.
If dragging selects text, use the arrow keys. Run `./turnabout` for a
knot. Only films need `ffmpeg` in your PATH.

## What the checks cover

`tests/portable.py` compares the bytes of fixed frames, including colours,
after a resize, a drag and a change of view. It checks the keys and the
terminal settings in a pseudo-terminal. Fonts, graphics support and the
speed of your terminal can differ. A helper tries to restore the settings
if the viewer alone is killed. If the whole group dies or the terminal
stops reading, you may need to type `reset` and press Return. A stalled
decoder can survive a forced kill.

On macOS a jump needs a new handle to the same film. Keep it at its
original path. See `NOTICES.txt` and the Rust licence files in the archive
for the extra native dependencies.
