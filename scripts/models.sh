#!/usr/bin/env bash
# Fetch code at known commits. Never check out over an existing installation.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p third_party
pinned_repo() {
    local url=$1 target=$2 commit=$3
    if [[ -e "$target" || -L "$target" ]]; then
        if [[ -f "$target/hubconf.py" && "$(git -C "$target" rev-parse HEAD)" == "$commit" ]]; then
            echo "Found $target at $commit"
            return
        fi
        echo "$target exists but does not match $commit. Inspect it before retrying." >&2
        exit 1
    fi
    local stage
    stage=$(mktemp -d third_party/.download-XXXXXXXX)
    git init -q "$stage"
    git -C "$stage" fetch --depth 1 "$url" "$commit"
    git -C "$stage" checkout -q --detach "$commit"
    mv "$stage" "$target"
}
pinned_repo https://github.com/facebookresearch/dinov2.git third_party/dinov2 7764ea0f912e53c92e82eb78a2a1631e92725fc8
pinned_repo https://github.com/verlab/accelerated_features.git third_party/accelerated_features e92685f57f8318b18725c5c8c0bd28c7fe188d9a
