#!/bin/bash
# Makes the files of a release in `.scratch/release/`: the program and its SHA-256. The licences of others are in the program, see
# `turnabout --licenses`. This publishes nothing.
# Usage: tools/release.sh VERSION PROGRAM
set -euo pipefail

cd "$(dirname "$0")/.."
version=$1
program=$2
if [[ -n $(git status --porcelain) ]]; then
  echo "there are changes without a commit, so nobody could make the same release" >&2
  exit 1
fi
if [[ $(file -bL "$program") != *static* ]]; then
  echo "$program needs libraries of the system" >&2
  exit 1
fi
if [[ $("$program" --version) != "turnabout $version" ]]; then
  echo "$program is another version than $version" >&2
  exit 1
fi
"$program" --licenses | cmp - app/src/licenses.txt

out=.scratch/release
mkdir -p $out
install -m 755 "$program" $out/turnabout
cd $out
sha256sum turnabout | tee turnabout.sha256
