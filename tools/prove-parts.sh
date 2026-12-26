#!/bin/bash
# Keep the input from the reviewed build workflow.
set -euo pipefail
git clone --quiet --depth 1 --branch v0.3.1 https://github.com/BackendCat/raisedot .cache/raisedot
test "$(git -C .cache/raisedot rev-parse HEAD)" = 42c8f7816b1543e3d80cf3d719205ab56ae74b78
bazel build --jobs=4 --local_resources=memory=12288 //keys //photo //shell //room //y4m
