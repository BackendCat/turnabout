#!/bin/bash
# Pack the archive and keep the original download beside it. This publishes nothing.
# Usage: tools/release.sh VERSION PROGRAM
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/.."
umask 022
unset TAR_OPTIONS GZIP POSIXLY_CORRECT
version=$1
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] && grep -Fxq "    version = \"$version\"," MODULE.bazel || {
  echo "expected the version in MODULE.bazel" >&2
  exit 1
}
program=$2
state=$(git status --porcelain)
if [[ -n $state ]]; then
  echo "there are changes without a commit, so nobody could make the same release" >&2
  exit 1
fi
kind=$(file -bL "$program")
if [[ $kind != *static* ]]; then
  echo "$program needs libraries of the system" >&2
  exit 1
fi
actual=$("$program" --version)
if [[ $actual != "turnabout $version" ]]; then
  echo "$program is another version than $version" >&2
  exit 1
fi
"$program" --licenses | cmp - app/src/licenses.txt

name=turnabout-$version-linux-x86_64
mkdir -p .scratch
out=$(mktemp -d .scratch/pack.XXXXXXXX)
trap 'rm -rf "${out:?}"' EXIT
mkdir "$out/$name"
install -m 755 "$program" "$out/$name/turnabout"
install -m 644 app/src/licenses.txt "$out/$name/LICENSES-OF-OTHERS.txt"
install -m 755 "$program" "$out/turnabout"
(cd "$out" && sha256sum turnabout > turnabout.sha256)

# Only tracked documents, linked files and example inputs belong in the archive.
git -c tar.umask=0022 archive HEAD -- \
  LICENSE README.md CHANGELOG.md docs samples/rocket.glb samples/donut.glb .github/workflows/release.yml third_party/README.md \
  third_party/ratshade/LICENSE third_party/musl/COPYRIGHT | tar -xf - -C "$out/$name"

committed=$(git log -1 --format=%ct)
(
  cd "$out"
  tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$committed" -c "$name" | gzip -n9 > "$name.tar.gz"
  sha256sum "$name.tar.gz" | tee "$name.tar.gz.sha256"
  rm -r "${name:?}"
)
# Leave no files from a previous version in the upload.
rm -rf .scratch/release
mv "$out" .scratch/release
trap - EXIT
