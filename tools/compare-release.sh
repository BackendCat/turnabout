#!/bin/bash
# Usage: tools/compare-release.sh [ARCHIVE [VERSION]]
# Builds the archive again and compares it with ARCHIVE. Without ARCHIVE it only builds, into `.scratch/release/`.
# From a clean release checkout. The tag supplies the recipe, including its licence list.
set -euo pipefail
umask 022
unset TAR_OPTIONS GZIP POSIXLY_CORRECT
version=$(sed -n 's/^    version = "\(.*\)",$/\1/p' MODULE.bazel)
[[ $version == "${2:-$version}" && $version =~ ^[0-9]+[.][0-9]+[.][0-9]+$ ]] || {
  echo "unexpected module version: $version" >&2
  exit 2
}

mkdir -p .scratch .cache
mkdir .cache/upstream
archive=rattle-3237c1496-linux-x86_64.tar.zst
curl -qfsSL --retry 3 "https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/$archive" -o ".scratch/$archive"
echo "b731d6d0c3fdf9127c165cf757b36b632e22212b0be28afb4628922cb0bb698f  .scratch/$archive" | sha256sum -c -
zstd -dc --long=27 ".scratch/$archive" | tar --no-same-owner -xf - -C .cache/upstream

git clone --quiet --depth 1 --branch v0.3.1 https://github.com/BackendCat/raisedot .cache/raisedot
test "$(git -C .cache/raisedot rev-parse HEAD)" = 42c8f7816b1543e3d80cf3d719205ab56ae74b78

# Build from the root, as in CI. A dependency label changes paths in the executable.
base=$PWD/.scratch/bazel
bazel --batch --nosystem_rc --nohome_rc --output_base="$base" build //app:turnabout
tools/release.sh "$version" "bazel-bin/app/turnabout"
rebuilt=.scratch/release/turnabout-$version-linux-x86_64.tar.gz
[[ $# == 0 ]] || "$(dirname "$0")/compare-archives.sh" "$1" "$rebuilt"
