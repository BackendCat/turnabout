#!/bin/bash
# Same arguments as tools/release.sh. Leave the checked files for upload.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/.."
name=turnabout-$1-linux-x86_64
work=$(mktemp -d)
trap 'rm -rf "${work:?}"' EXIT

# A program may print its version and still fail before it exits.
(
  file() { echo static; }
  export -f file
  cat > "$work/failing" <<'FAIL'
#!/bin/sh
if [ "$1" = --version ]; then
  printf 'turnabout %s\n' "$TEST_VERSION"
  exit 17
fi
cat app/src/licenses.txt
FAIL
  chmod +x "$work/failing"
  status=0
  TEST_VERSION=$1 tools/release.sh "$1" "$work/failing" || status=$?
  if [[ $status != 17 ]]; then
    echo "expected status 17 from the version check, got $status" >&2
    exit 1
  fi
)

tools/release.sh "$@"
mv .scratch/release "$work/first"
(umask 077; TAR_OPTIONS=--format=posix GZIP=-1 POSIXLY_CORRECT=1 tools/release.sh "$@")
diff -r "$work/first" .scratch/release
assets=$PWD/.scratch/release
first=$work/first/$name.tar.gz
tools/compare-archives.sh "$first" "$assets/$name.tar.gz"
# Change just one byte of the gzip timestamp. All members still match.
printf '\001' | dd of="$first" bs=1 seek=4 conv=notrunc status=none
if tools/compare-archives.sh "$first" "$assets/$name.tar.gz" > "$work/report"; then
  echo "the comparison missed a changed byte" >&2
  exit 1
fi
grep -qF "$(sha256sum "$first")" "$work/report"
(cd "$assets" && sha256sum -c "$name.tar.gz.sha256")
mkdir "$work/empty" "$work/home"
tar -xf "$assets/$name.tar.gz" -C "$work/empty"
folder=$work/empty/$name
cmp README.md "$folder/README.md"
cmp LICENSE "$folder/LICENSE"
cmp samples/donut.glb "$folder/samples/donut.glb"
cmp samples/rocket.glb "$folder/samples/rocket.glb"
git ls-files -z docs | while IFS= read -r -d '' file; do cmp "$file" "$folder/$file"; done
for project in bumpalo crossbeam fdlibm flume rustix; do
  grep -qF "third_party/$project/" "$folder/LICENSES-OF-OTHERS.txt"
done
(cd "$assets" && sha256sum -c turnabout.sha256)
cmp "$assets/turnabout" "$folder/turnabout"

cd "$folder"
env -i HOME="$work/home" PATH=/usr/bin:/bin LC_ALL=C bash -euo pipefail <<'CHECK'
./turnabout --licenses | cmp - LICENSES-OF-OTHERS.txt
./turnabout --print --as ascii --size 24x8 samples/rocket.glb > rocket.txt
test -s rocket.txt
"$PWD/turnabout" --as ascii samples/donut.glb > donut.txt
test -s donut.txt
./turnabout --print --as ascii --size 36x12 | sed -E 's/\x1b\[[0-9;]*m//g; s/ +$//' > actual
diff -u - actual <<'EXPECTED'

            .=+++=-:
          +#*=-::::-=:
        -*-:.  #+: ...::
        +::   -*=   -:.=-
        -.:   **- -=-. **.
         ..::%*: -..   %#.
           -%=.=+=:   +%=
           *-. -+:--===:
          :-.:**-
            ...

EXPECTED
CHECK
