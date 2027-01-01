# Sega Saturn inside 3decker-NX

Sega Saturn games on YabaSanshiro's libretro core, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0; [android/gbalib](../gbalib/README.md)) in its process
`:retro`, with the console's own buttons drawn by the small consoles' bridge ([android/smalllib](../smalllib/README.md)). The AAR is `saturn-yabasanshiro.aar`: `libyabasanshiro_libretro_android.so` and the notices of
what is inside it.

An APK has the console when its row in [new_consoles.tsv](../app/new_consoles.tsv) says `yes` (`-PnxSaturn=true` or `false` goes over it for one build) and the AAR is here, beside android/gbalib's and android/ps1lib's
(`BuildConfig.NX_SATURN`). Each console of that list is turned on or off alone, and taking one out leaves its folder and its saves in the app's storage. Without that the AAR is not packed even when it is here, and no list of the app names the console.

Status: the library builds and links. On a PC two games ran on the same core: one to its character select (x86 and arm64 code), one in its first level (x86), with picture,
buttons and sound. On a phone (Snapdragon 8 Gen 3) one game opened, looked right, took the buttons and saved, but closing it ended in an error; the patch's second part is for that,
and **its closing has been tried only on a PC, not yet on a phone.**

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

The patch, marked `3DECKER-NX` in the source:

- A disc given as documents (`disc://3decker/...`) is read through the frontend's file interface; the core read discs only by path.
- **Closing.** LibretroDroid closes a game from the app's main thread, where there is no OpenGL context. `context_destroy` had already freed the picture's core, and `retro_unload_game` started it again
  only so that it could be freed with the rest: without a context its shaders cannot be made, and `YglInit` aborts. It is not started again any more, nor freed twice. The save
  (`YabauseSaveBackup`) is now written to the disk first of all, in `context_destroy` and again in `retro_unload_game`; before, a save the core could not map was written only after the
  point where it ended. The thread that draws the rotating background is stopped before what it draws into is freed.

## What to know

- **BIOS:** needed, from the player's own console. The core has a replacement of its own, but its authors call it deprecated and for debugging only. The app asks for the file when the first game
  opens, looks at it (`SaturnFiles`) and keeps a copy in `saturn/system`. It neither comes with one nor says where to find one.
- **Discs:** `.cue` with its tracks, `.chd`, `.iso`.
- **Saves:** the console's memory is `saturn/saves/yabasanshiro/backup.bin`, one for all the games, as on the console.
- **Resolution:** Picture settings, 1x, 2x or 4x, used the next time a game opens.
- **Buttons:** X Y Z above A B C, L, R and Start, by name (`SaturnPads`). On a controller A, B and C are the left, lower and right face buttons, X, Y and Z are L1, the upper one and R1, L and R are L2 and R2.
- **Save states:** none. The core says its own are good only until the game is closed (`RETRO_SERIALIZATION_QUIRK_SINGLE_SESSION`), and the app's are kept for later days.

## Before it can be shown

- A run on a phone with the player's own BIOS and games: starting, picture, sound, buttons, saving, a European game's speed, leaving and coming back.
- `SaturnFiles` tells a BIOS by its size and its first eight bytes, from what is known of the console and not from a real file: try it with the player's.
- `yes` in `android/app/new_consoles.tsv`, and in `ConsoleIntro.onPhone` what the phone showed, in every language.

## In the app

`Saturn` (its row in `Small`'s table, which every list of the app asks), `SaturnFiles`, `SaturnPads`, `GbaActivity`. Tests: `dm/tools/tests/test_android_saturn.py`.
