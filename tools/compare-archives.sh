#!/bin/bash
# Compare the compressed files. On a mismatch show the members and their digests.
set -euo pipefail
unset TAR_OPTIONS GZIP POSIXLY_CORRECT

manifest() {
  tar -tvzf "$1"
  tar -xzf "$1" --to-command='printenv TAR_FILENAME; sha256sum'
}

if ! cmp "$1" "$2"; then
  sha256sum "$1" "$2"
  diff -u <(manifest "$1") <(manifest "$2") || true
  exit 1
fi
echo "yes, the archives are identical"
