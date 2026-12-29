#!/bin/sh
# Builds the spirv-cross the shader chain pins (TAG and COMMIT of dm/gfx/tools/spirv_cross_bin/build.sh) for a Linux computer, where the tree's own is a Mac program.
# tools/tests/run_all.py finds it, and the shader tests that need it then run. Nothing is installed: it stays in ~/.cache/3decker-nx. Needs git, make and a C++ compiler.
# Usage: tools/tests/spirv_cross.sh [jobs]
set -eu
PIN=$(cd "$(dirname "$0")/../.." && pwd)/dm/gfx/tools/spirv_cross_bin/build.sh
TAG=$(sed -n 's/^TAG=\([^ ]*\).*/\1/p' "$PIN"); COMMIT=$(sed -n 's/^COMMIT=\([^ ]*\).*/\1/p' "$PIN")
[ -n "$TAG" ] && [ -n "$COMMIT" ] || { echo "no TAG and COMMIT in $PIN" >&2; exit 1; }
OUT=${XDG_CACHE_HOME:-$HOME/.cache}/3decker-nx/spirv-cross-$TAG
[ -x "$OUT/spirv-cross" ] && { echo "$OUT/spirv-cross"; exit 0; }
WORK=$(mktemp -d); trap 'rm -rf "$WORK"' EXIT
git clone --quiet --depth 1 --branch "$TAG" https://github.com/KhronosGroup/SPIRV-Cross.git "$WORK/src"
got=$(git -C "$WORK/src" rev-parse HEAD)
[ "$got" = "$COMMIT" ] || { echo "$TAG is commit $got, not the pinned $COMMIT" >&2; exit 1; }
make -C "$WORK/src" -j "${1:-2}" spirv-cross > "$WORK/build.log" 2>&1 || { tail -20 "$WORK/build.log" >&2; exit 1; }
mkdir -p "$OUT"; cp "$WORK/src/LICENSE" "$OUT/"; cp "$WORK/src/spirv-cross" "$OUT/spirv-cross.part"; mv "$OUT/spirv-cross.part" "$OUT/spirv-cross"
echo "$OUT/spirv-cross"
