#!/bin/bash
set -euo pipefail
[[ $# == 1 && $1 =~ ^v[0-9]+[.][0-9]+[.][0-9]+$ ]] || { echo "usage: $0 vX.Y.Z" >&2; exit 2; }
repo=https://github.com/BackendCat/turnabout
compare=$(realpath "$(dirname "$0")/compare-release.sh")
work=$(mktemp -d)
# Bazel makes its folders read-only, and only root could remove those.
trap 'chmod -R u+w "${work:?}"; rm -rf -- "${work:?}"' EXIT
cd "$work"; git init -q; git fetch -q --depth=1 "$repo.git" "refs/tags/$1"
git checkout -q --detach FETCH_HEAD
mkdir .scratch; curl -qfsSL "$repo/releases/download/$1/turnabout-${1#v}-linux-x86_64.tar.gz" -o .scratch/published.tar.gz
"$compare" .scratch/published.tar.gz "${1#v}"
