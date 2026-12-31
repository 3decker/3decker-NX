#!/bin/sh
# CPython's _zstd, _lzma and _sha2 modules built again, optimized, over the ones of python.org's Android build (build.sh runs this; it also runs alone, on a stage
# that already exists, in any POSIX shell with the NDK, CMake and Ninja). python.org's build has zstd and xz unoptimized (its CFLAGS replace their own -O3 / -O2),
# which makes .zs files, .nup packs and LZMA bundles several times slower to read on the phone; _sha2 gets the CPU's SHA-256 instructions (sha256_armv8.c).
# The library sources are the ones CPython's build uses (zstd 1.5.7, xz 5.4.6), single-threaded as there, so compressed output stays byte for byte the same
# (dm/tools/tests/test_ondevice_pymods.py). From BananaNative (NOTICE).
# Usage: build_pymods.sh <work dir> <stage>/python/lib/python3.14 <CPython prefix (include/python3.14, lib/libpython3.14.so)> [Android API, default 33]
#   environment: ANDROID_NDK_HOME (required), CMAKE and NINJA (default: cmake, ninja on PATH)
set -e
[ $# -ge 3 ] || { echo "usage: build_pymods.sh <work dir> <python3.14 dir> <CPython prefix> [API]"; exit 1; }
NDK=${ANDROID_NDK_HOME:?set ANDROID_NDK_HOME to the Android NDK}
CMAKE=${CMAKE:-cmake}; NINJA=${NINJA:-ninja}; API=${4:-33}
mkdir -p "$1/dl"
here=$(cd "$(dirname "$0")" && pwd); W=$(cd "$1" && pwd); DL=$(cd "$2/lib-dynload" && pwd); P=$(cd "$3" && pwd)
if command -v cygpath >/dev/null 2>&1; then   # Windows: the NDK's programs take C:/ paths
  HOME_M=$(cygpath -m "$HOME"); here=$(cygpath -m "$here"); W=$(cygpath -m "$W"); DL=$(cygpath -m "$DL"); P=$(cygpath -m "$P"); NDK=$(cygpath -m "$NDK")
fi
BIN=$(ls -d "$NDK"/toolchains/llvm/prebuilt/*/bin | head -1)
CC="$BIN/clang --target=aarch64-linux-android$API"
PYV=3.14.6
SFX=cpython-314-aarch64-linux-android.so
fetch() {   # fetch <url> <sha256>
  f=$W/dl/${1##*/}
  [ -f "$f" ] || { curl -sSfL -o "$f.part" "$1" && mv "$f.part" "$f"; }
  if command -v sha256sum >/dev/null 2>&1; then h=$(sha256sum "$f"); else h=$(shasum -a 256 "$f"); fi
  [ "${h%% *}" = "$2" ] || { echo "[RED] $f: SHA-256 mismatch"; exit 1; }
}
fetch https://www.python.org/ftp/python/$PYV/Python-$PYV.tar.xz 143b1dddefaec3bd2e21e3b839b34a2b7fb9842272883c576420d605e9f30c63
fetch https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3
fetch https://github.com/tukaani-project/xz/releases/download/v5.4.6/xz-5.4.6.tar.bz2 913851b274e8e1d31781ec949f1c23e8dbcf0ecf6e73a2436dc21769dd3e6f49
B=$W/pymods; rm -rf "$B"; mkdir -p "$B/src" "$B/out"
# from the folder, by name (a tar reads "C:/..." as a remote host); zstd's lib only (its tests hold symbolic links, which Windows refuses)
(cd "$B/src" && tar -xzf ../../dl/zstd-1.5.7.tar.gz zstd-1.5.7/lib && tar -xjf ../../dl/xz-5.4.6.tar.bz2 && tar -xJf ../../dl/Python-$PYV.tar.xz Python-$PYV/Modules Python-$PYV/Android)
M=$B/src/Python-$PYV/Modules; Z=$B/src/zstd-1.5.7/lib; X=$B/src/xz-5.4.6; INC=$P/include/python3.14
grep -q '"zstd-1.5.7-' "$B/src/Python-$PYV/Android/android.py" && grep -q '"xz-5.4.6-' "$B/src/Python-$PYV/Android/android.py" ||
  { echo "[RED] CPython $PYV is built with another zstd or xz than this script"; exit 1; }
OPT="-shared -fPIC -O3 -DNDEBUG -fvisibility=hidden -D__BIONIC_NO_PAGE_SIZE_MACRO -DPy_BUILD_CORE_MODULE -I$INC -I$INC/internal -ffile-prefix-map=$B/src=. -ffile-prefix-map=$P=. -L$P/lib -lpython3.14 -Wl,-z,max-page-size=16384"
$CC $OPT -DZSTDLIB_VISIBLE= -DZSTDLIB_HIDDEN= -DZDICTLIB_VISIBLE= -DZSTDERRORLIB_VISIBLE= -I"$Z" -I"$M/_zstd" -o "$B/out/_zstd.$SFX" \
  "$M"/_zstd/*.c "$Z"/common/*.c "$Z"/compress/*.c "$Z"/decompress/*.c "$Z"/dictBuilder/*.c
"$CMAKE" -S "$X" -B "$B/xz" -G Ninja -DCMAKE_MAKE_PROGRAM="$(command -v "$NINJA")" -DCMAKE_TOOLCHAIN_FILE="$NDK/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-$API -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DCMAKE_C_FLAGS="-fvisibility=hidden -ffile-prefix-map=$B/src=." > "$B/xz.log"
"$NINJA" -C "$B/xz" liblzma.a >> "$B/xz.log"
$CC $OPT -DLZMA_API_STATIC -I"$X/src/liblzma/api" -o "$B/out/_lzma.$SFX" "$M/_lzmamodule.c" "$B/xz/liblzma.a"
# _sha2: CPython's own block function is compiled weak, so sha256_armv8.c's is the one linked
$CC -c -fPIC -O3 -DNDEBUG -fvisibility=hidden -ffile-prefix-map="$B/src=." -I"$M/_hacl" -I"$M/_hacl/include" -DSHA256_WEAK -include "$here/sha256_armv8.c" \
  -o "$B/Hacl_Hash_SHA2.o" "$M/_hacl/Hacl_Hash_SHA2.c"
$CC $OPT -ffile-prefix-map="$here=." -I"$M/_hacl" -I"$M/_hacl/include" -o "$B/out/_sha2.$SFX" "$M/sha2module.c" "$B/Hacl_Hash_SHA2.o" "$here/sha256_armv8.c"
for m in _zstd _lzma _sha2; do
  "$BIN/llvm-strip" --strip-debug "$B/out/$m.$SFX"
  if grep -qaF -e "$HOME" -e "${HOME_M:-$HOME}" -e "$W" "$B/out/$m.$SFX"; then echo "[RED] $m.$SFX names this machine's folders"; exit 1; fi
done
cp "$B/out/_zstd.$SFX" "$B/out/_lzma.$SFX" "$B/out/_sha2.$SFX" "$DL/"   # only once all three are made
echo "[OK] _zstd, _lzma and _sha2 built into $DL"
