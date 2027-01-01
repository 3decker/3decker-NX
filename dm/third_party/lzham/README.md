Source: https://github.com/richgel999/lzham_codec at commit `d379b1f` (`include/lzham.h` and `lzhamdecomp/*.h`, `lzhamdecomp/*.cpp` only: the decompressor, without the compressor or the build scripts). License: Public Domain (`LICENSE`).

Use: `android/ondevice/build.sh <work dir> zbic` builds `dm/gfx/tools/lzham_api.cpp` and `lzhamdecomp/*.cpp` into the APK's `liblzham.so`, which `dm/gfx/tools/lzham.py` loads through ctypes for the shader split of LEGO Harry Potter Collection's `.DATNX` archives (`dm/gfx/tools/datnx.py`).

The files are as [NX 18](https://github.com/kencalx/NX18) and [nxnative](https://github.com/seedds/nxnative) (MIT) ship them. Compared with the upstream commit file by file on 2027-01-01, they differ in these places alone:
- `lzhamdecomp/lzham_traits.h`: `__is_pod(T)` on clang in place of the old libstdc++ internal `std::__is_pod<T>::__value`.
- `lzhamdecomp/lzham_core.h`: `LZHAM_PLATFORM_PC` / `_X64` / `_X86` on macOS only for x86 builds, keeping 64-bit little-endian unaligned loads on arm64.
- `lzhamdecomp/lzham_platform.h`: x86 `int $3` and `pause` behind `__i386__ || __x86_64__`; `__builtin_trap()` elsewhere.
- `lzhamdecomp/lzham_platform.cpp`: `__builtin_trap()` in place of MSVC's `__asm {int 3}` on macOS.

Changed here: `lzhamdecomp/lzham_platform.cpp` leaves out its own `sprintf_s` and `vsprintf_s` under MinGW, which has both (`dm/tools/tests/test_split_datnx.py` builds the library on Windows). The first line of `include/lzham.h` leaves out its author's e-mail address, which `peanuts/scripts/check-publish.sh` refuses.
