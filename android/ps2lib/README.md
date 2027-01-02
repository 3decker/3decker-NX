# PlayStation 2 inside 3decker-NX

PlayStation 2 games on ARMSX2's libretro core, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0; [android/gbalib](../gbalib/README.md)) in its process
`:retro`, with the PlayStation's on-screen buttons ([android/ps1lib](../ps1lib/README.md)). The AAR is `ps2-armsx2.aar`: `libarmsx2_libretro_android.so` and the notices of what is inside it.

An APK has the console when its row in [new_consoles.tsv](../app/new_consoles.tsv) says `yes` (`-PnxPs2=true` or `false` goes over it for one build) and the AAR is here, beside android/gbalib's and android/ps1lib's
(`BuildConfig.NX_PS2`). Each console of that list is turned on or off alone, and taking one out leaves its folder and its saves in the app's storage. Without that the AAR is not packed even when it is here, and no list of the app names the console.

Status: the library builds and links. On a PC a game ran on the same core's arm64 code: menu, opening scene and first level, with picture and sound. **Not run on a phone yet.**

arm64 only, Android 10 and up, OpenGL ES 3.1 or later.

## Pins

| Project | Commit | License |
|---|---|---|
| [ARMSX2/ARMSX2](https://github.com/ARMSX2/ARMSX2), 3.1 | `68122704675408cfb032120f91aada0998003a91` | GPL-3.0-or-later |
| [pnggroup/libpng](https://github.com/pnggroup/libpng), 1.6.51 | `49363adcfaf098748d7a4c8c624ad8c45a8c3a86` | libpng-2.0 |
| [libjpeg-turbo/libjpeg-turbo](https://github.com/libjpeg-turbo/libjpeg-turbo), 3.1.4.1 | `9217719d3a58633923b096af4c1d50d304768a64` | IJG, BSD-3-Clause, zlib |
| [facebook/zstd](https://github.com/facebook/zstd), 1.5.7 | `f8745da6ff1ad1e7bab384bd1f9d742439278e99` | BSD-3-Clause |
| [lz4/lz4](https://github.com/lz4/lz4), 1.10.0 | `ebb370ca83af193212df4dcbadcc5d87bc0de2f0` | BSD-2-Clause |
| [webmproject/libwebp](https://github.com/webmproject/libwebp), 1.6.0 | `4fa21912338357f89e4fd51cf2368325b59e9bd9` | BSD-3-Clause |
| [libsdl-org/SDL](https://github.com/libsdl-org/SDL), 3.2.26 | `badbf8da4ee72b3ef599c721ffc9899e8d7c8d90` | Zlib |
| [freetype/freetype](https://github.com/freetype/freetype), 2.14.1 | `526ec5c47b9ebccc4754c85ac0c0cdf7c85a5e9b` | FTL |
| [sammycage/plutovg](https://github.com/sammycage/plutovg), 1.3.2 | `5695a711dd1cff1f01fa6542f3fe6a15de082c63` | MIT |
| [sammycage/plutosvg](https://github.com/sammycage/plutosvg), 0.0.7 | `31f7d2675416cd777c8e86220b035364873b2a8b` | MIT |
| [curl/curl](https://github.com/curl/curl), 8.11.1, no TLS | `75a2079d5c28debb2eaa848ca9430f1fe0d7844c` | curl |
| [google/shaderc](https://github.com/google/shaderc), 2025.4 | `73743588fe9c39f2f1c780a087d94afac691a189` | Apache-2.0 |
| [KhronosGroup/glslang](https://github.com/KhronosGroup/glslang) | `7a47e2531cb334982b2a2dd8513dca0a3de4373d` | BSD, MIT, Apache-2.0 |
| [KhronosGroup/SPIRV-Headers](https://github.com/KhronosGroup/SPIRV-Headers) | `01e0577914a75a2569c846778c2f93aa8e6feddd` | MIT |
| [KhronosGroup/SPIRV-Tools](https://github.com/KhronosGroup/SPIRV-Tools) | `19042c8921f35f7bec56b9e5c96c5f5691588ca8` | Apache-2.0 |

The libraries' versions are those of ARMSX2's own Android recipe (`.github/workflows/scripts/android/build-dependencies.sh` of the same commit). What is in ARMSX2's own tree (`3rdparty/`) is
listed, with every notice, in `project/ps2/src/main/assets/licenses/ps2-libraries.txt`, which the AAR carries. All of it can go in a GPL-3.0 app.

## Making the AAR

```
powershell -File android/ps2lib/build_ps2.ps1 -Src <a folder outside the repository, with a short path> -Jobs 3
```

It fetches the commits above, builds the libraries, applies `patches/armsx2-3decker.patch` and `patches/armsx2-frames.patch` (the count behind the overlay's frame rate, [android/gbalib](../gbalib/README.md)), builds the arm64-v8a core with its own CMake files, NDK 28.2.13676358 and CMake 3.31.6 (16 KB
pages, the C++ library inside, only libretro's entry points visible) and packs the AAR, which is kept out of git. Nothing prebuilt is downloaded. It needs JDK 17, Git and Python 3.
`-DepsOnly` and `-CoreOnly` stop earlier.

The patch, marked `3DECKER-NX` in the source:

- **Files.** LibretroDroid answers yes to version 3 of the file interface and hands over version 2, whose table is shorter: the core read past its end. It now uses the version it was given,
  and asks whether a document (`disc://3decker/...`) is there by opening it.
- **Pace.** LibretroDroid also says yes to a change of the frame rate and keeps the first one; the core's own limiter keeps the time, so that a 50 Hz game does not run 20% fast.
- **A game that does not start.** The reason goes to `saves/boot-error.txt`, which the app looks for; LibretroDroid has no answer to the core's message nor to its request to close.
- **Left out:** `patches.zip`, the PCSX2 project's patches for games: [their repository](https://github.com/PCSX2/pcsx2_patches) gives no licence. Games keep the fixes of `GameIndex.yaml`, which is
  in PCSX2's own tree.
- Only libretro's entry points are visible, as the core does on Linux. The library's name starts with `lib`, and libpcap is not asked for (nothing links it on Android).

## What to know

- **BIOS:** needed, from the player's own console. The app asks for the file when the first game opens, looks at it (`Ps2Files`) and keeps a copy in `ps2/system/pcsx2/bios`. It neither comes with
  one nor says where to find one.
- **Files:** `.iso`, `.chd`, `.cso`, `.zso`, and an `.m3u` for a game of several discs.
- **Saves:** the memory cards are in `ps2/system/pcsx2/memcards`. Save states are the app's; the core asks for up to 68 MB for each, so there is no automatic one when the player leaves (`RetroPlay`), only the three slots.
- **Resolution:** Picture settings, 1x, 2x or 4x, used the next time a game opens.

## Before it can be shown

- A run on a phone with the player's own BIOS and games: starting, picture, sound, buttons, a memory card, a save state, leaving and coming back, a 50 Hz game.
- The memory a save state takes (up to 68 MB, in Java's memory; about three times that while it is written or loaded).
- Vulkan: this screen gives its cores OpenGL ES; the core's Vulkan renderer needs the bridge of [android/n64lib](../n64lib/README.md).
- `yes` in `android/app/new_consoles.tsv`, and in `ConsoleIntro.onPhone` what the phone showed, in every language.

## In the app

`Ps2` (its row in `Small`'s table, which every list of the app asks), `Ps2Files`, `GbaActivity`. Tests: `dm/tools/tests/test_android_ps2.py`.
