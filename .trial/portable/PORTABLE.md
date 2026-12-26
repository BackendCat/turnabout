# Unproved build

Unproved archives use the same Rattle sources and undergo comparison tests,
but Rattle's compiler proof does not cover the rustc executables.

The release workflow checks the unpacked programs against the x86-64
Linux Rattle build. On supported x86-64 Linux use that build instead.
The extra Linux binaries use musl and do not require AVX2. The Mac
binaries have no Developer ID signature or Apple notarization.

Before opening an archive check its GitHub attestation against the
expected repository, tag and release workflow. Keep the files together.
On macOS, after verifying the download, remove quarantine only from
the specific programs you intend to run. For a program called NAME use
"xattr -d com.apple.quarantine ./NAME" if the attribute is present.
Never disable Gatekeeper. See the Install section of the tagged README.

Keepmounts refuses Docker Desktop bind mounts on macOS. The Linux VM
sees different host paths. Check on the Linux Docker host.
