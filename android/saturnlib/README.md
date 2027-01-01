# Sega Saturn inside 3decker-NX (a proof, off)

Sega Saturn games on YabaSanshiro's libretro core, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0; [android/gbalib](../gbalib/README.md)) in its process
`:retro`, with the PlayStation's on-screen buttons ([android/ps1lib](../ps1lib/README.md)). The AAR is `saturn-yabasanshiro.aar`: `libyabasanshiro_libretro_android.so` and the notices of
what is inside it.

**No published APK has it.** An APK has the console only when it is asked for, `-PnxSaturn=true` on Gradle's line, with the AAR here beside android/gbalib's and android/ps1lib's
(`BuildConfig.NX_SATURN`). Without that the AAR is not packed even when it is here, and no list of the app names the console.

Status: the library builds and links. **No game was run with it, on a phone or a PC**: it needs a console's BIOS, and this repository neither has one nor looks for one.

arm64 only, Android 10 and up, OpenGL ES 3.1 or later.

## Pin

| Project | Commit | License |
|---|---|---|
| [libretro/yabause](https://github.com/libretro/yabause), branch `yabasanshiro` | `848ad362e946dee15ff6f9fa66a61366913eda8e` | GPL-2.0-or-later |

The libraries inside it are in its own tree, each listed with its notice in `project/saturn/src/main/assets/licenses/saturn-libraries.txt`, which the AAR carries.

**To ask before it is shown:** the tree also has `yabause/EULA.txt`, the terms of the author's own ready-made app, which forbid changing it. It names no files; only the computer app's installers use it
(`yabause/CMakeLists.txt`, `src/qt/CMakeLists.txt`), and this build uses neither. The emulator's 89 files read here each say GPL version 2 "or (at your option) any later version". Three of the core's own
say nothing, so that only the repository's `LICENSE` (the GPL, version 2) covers them: `libretro.c`, `glsym_private.c` and `glsym_private.h`. A word from the author would settle both.

## Making the AAR

```
powershell -File android/saturnlib/build_saturn.ps1 -Src <a folder outside the repository> -Jobs 3
```

It fetches the commit, applies `patches/saturn-3decker.patch`, builds the arm64-v8a core with ndk-build (`jni/Android.mk`: the source list and switches of upstream's own, NDK 28.2.13676358, 16 KB
pages, the C++ library inside, only libretro's entry points visible) and packs the AAR, which is kept out of git. Nothing prebuilt is downloaded.

The patch, marked `3DECKER-NX` in the source: a disc given as documents (`disc://3decker/...`) is read through the frontend's file interface; the core read discs only by path.

## What to know

- **BIOS:** needed, from the player's own console. The core has a replacement of its own, but its authors call it deprecated and for debugging only. The app asks for the file when the first game
  opens, looks at it (`SaturnFiles`) and keeps a copy in `saturn/system`. It neither comes with one nor says where to find one.
- **Discs:** `.cue` with its tracks, `.chd`, `.iso`.
- **Saves:** the console's memory is `saturn/saves/yabasanshiro/backup.bin`, one for all the games, as on the console.
- **Resolution:** Picture settings, 1x, 2x or 4x, used the next time a game opens.
- **Buttons:** A, B, X and Y are the four on the right, C and Z are L1 and R1, L and R are L2 and R2.

## Before it can be shown

- A run on a phone with the player's own BIOS and games: starting, picture, sound, buttons, saving, a European game's speed, leaving and coming back.
- **Save states:** the core says its own are good only until the game is closed. The app keeps its states for later days: try them, and hide them for this console if they fail.
- `SaturnFiles` tells a BIOS by its size and its first eight bytes, from what is known of the console and not from a real file: try it with the player's.
- Buttons with the Saturn's names, an icon, the texts in the seven languages, its rows in the About page, `tools/release/expected_libs.tsv` and `release.ps1`.

## In the app

`Saturn` (its row in `Small`'s table, which every list of the app asks), `SaturnFiles`, `GbaActivity`. Tests: `dm/tools/tests/test_android_saturn.py`.
