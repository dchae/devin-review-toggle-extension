#!/usr/bin/env bash
# Refresh from the public repository without persisting checkout credentials.
set -euo pipefail
test "$GITHUB_REF" = refs/heads/main
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
git fetch --no-tags --no-recurse-submodules origin +refs/heads/main:refs/remotes/origin/main
test "$(git rev-parse refs/remotes/origin/main)" = "$GITHUB_SHA" || {
  echo 'Main has advanced. This release run is stale.' >&2
  exit 1
}
