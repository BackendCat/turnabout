#!/bin/bash
# No checkout. No execution or extraction of anything in an artifact.
set -euo pipefail
ulimit -f 400000
[[ $GITHUB_EVENT_NAME == push && $GITHUB_REF_TYPE == tag ]]
[[ $GITHUB_REF_NAME =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ && $NAME =~ ^[a-z-]+$ ]]
[[ $ANSWERS =~ ^answers-[1-9][0-9]*$ ]]
prefix=$NAME-${GITHUB_REF_NAME#v}
mkdir checked
count=0
for pair in aarch64-unknown-linux-musl:linux-arm64 aarch64-apple-darwin:macos-arm64 \
            x86_64-apple-darwin:macos-x86_64 x86_64-unknown-linux-musl:linux-x86_64-old; do
    dir=candidates/extra-$ANSWERS-${pair%:*}
    file=$prefix-${pair#*:}-unproved.tar.gz
    [[ -s $dir/$file && ! -L $dir/$file && ! -L $dir/$file.sha256 ]]
    (cd "$dir" && sha256sum "$file" | cmp - "$file.sha256")
    cp "$dir/$file" "$dir/$file.sha256" checked/
    count=$((count+1))
done
[[ $count == 4 ]]
# Match the existing proved asset byte for byte, including on a runewarn pin tag.
proved=$prefix-linux-x86_64.tar.gz
test -s "reference/$proved"
if [[ $VERIFY_DRAFT == yes ]]; then
    gh release download "$GITHUB_REF_NAME" --pattern "$proved" --dir draft
    cmp "reference/$proved" "draft/$proved"
    [[ $(gh release view "$GITHUB_REF_NAME" --json isDraft --jq .isDraft) == true ]]
else
    [[ $VERIFY_DRAFT == no ]]
fi
object=$(gh api "repos/$GH_REPO/git/ref/tags/$GITHUB_REF_NAME" --jq '.object | .type + " " + .sha')
while [[ $object == tag\ * ]]; do
    object=$(gh api "repos/$GH_REPO/git/tags/${object#tag }" --jq '.object | .type + " " + .sha')
done
[[ $object == "commit $GITHUB_SHA" ]]
printf 'digest=%s\n' "$(sha256sum checked/*.tar.gz | sha256sum | cut -d' ' -f1)" >> "$GITHUB_OUTPUT"
