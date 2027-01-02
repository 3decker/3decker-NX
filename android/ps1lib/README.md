# PlayStation inside 3decker-NX

PlayStation runs on a libretro core built from source, SwanStation, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0, RadialGamePad;
[android/gbalib](../gbalib/README.md)) in its process `:retro`. The AAR is `ps1-swanstation.aar`: `libswanstation_libretro_android.so` and `Ps1Bridge` (the on-screen
buttons and sticks). An APK has the console when the AAR is here beside android/gbalib's three (`BuildConfig.NX_PS1`); without it the build is as before.

Status: played by nobody on a phone yet. On a PC, the core built from this commit and patch started free homebrew discs with OpenBIOS and the software renderer: right 2D and
3D picture, sound, buttons, save states, an `.m3u` of two discs through the frontend's files. The ARM code generator and the OpenGL ES renderer have not run anywhere yet,
and no commercial game was tried.

## Pins

| Project | Commit | License |
|---|---|---|
| [libretro/swanstation](https://github.com/libretro/swanstation) | `c79458aa0b1ec2b19705e4d1f2a9971db9b2590e` | GPL-3.0 (DuckStation as it was before it left the GPL); a few files GPL-2.0-or-later. Inside it OpenBIOS MIT, libchdr, VIXL and Zstandard BSD-3-Clause, xxHash BSD-2-Clause, miniz, glad's Khronos header, stb and libretro-common MIT, LZMA SDK and dr_flac public domain, Vulkan headers Apache-2.0 |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `Ps1Bridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

Today's DuckStation is under CC BY-NC-ND and cannot be used; none of its later files is in this commit.

## Making the AAR

```
powershell -File android/ps1lib/build_ps1.ps1 -Src <a folder outside the repository> -Jobs 4
```

It fetches the commits above, applies `patches/swanstation-3decker.patch` and `patches/swanstation-fixes.patch` ([Later fixes](#later-fixes)) and `patches/swanstation-frames.patch` (the count behind the overlay's frame rate, [android/gbalib](../gbalib/README.md)), builds the arm64-v8a library with the core's own CMake files, NDK 28.2.13676358 and CMake 3.31.6
(16 KB pages, C++ library inside) and packs the AAR, which is kept out of git. Nothing prebuilt is downloaded.

The patch: LibretroDroid's word for OpenGL ES 3 is understood; the disc functions stay valid after the call that hands them over (LibretroDroid keeps the pointer); a disc
that cannot be read is an error in place of the BIOS's own screen; the library's name starts with `lib`; one missing `#include`.

## Later fixes

`patches/swanstation-fixes.patch` holds one fix SwanStation made after the pinned commit (GPL-3.0) and one of ours:

- A part of `acbc7159b9` (LibretroAdmin, the libretro team): the memory control registers end at 1F801024h and their range at 1F801040h. The rest of the range read, and wrote over, what the
  core keeps after them, at an address the game chooses; it is now like other empty space. Only this check is brought: the commit's other changes (bus errors on code, page flags, the debug
  port's text) and the 107 commits between are not.
- Ours: the recompiler's code buffer and its guards are in steps of 16 KB. In steps of 4 KB, a phone with 16 KB memory pages refused them, and after a change of settings the core went on
  without a buffer. Found by reading the code; not tried on such a phone.

The AAR has them only once it is built again.

## What to know

- **BIOS:** none is needed. The core carries OpenBIOS (PCSX-Redux's, MIT). Some games may want the original: the game's menu has *Use my console's BIOS* for the
  player's own 512 KB file. The app links to none.
- **Files:** `.cue` with its `.bin`, `.chd`, `.pbp`, `.iso`, and an `.m3u` naming the discs of one game (then *Change disc* in the menu). A `.bin` alone is not listed. A disc
  is read where it is: by its path when the app may read all files, else through the folder's permission (`RetroDiscs`).
- **Memory card:** one 128 KB card a game, kept by the app (`RetroSave`); the discs of one game share it.
- **Resolution:** the console's own uses the software renderer; 2x and 4x use OpenGL ES.
- **Known:** the reserved-coprocessor program of ps1-tests (`cpu/cop`) ends the core's x64 code generator on a PC (its interpreter passes). No game is known to do that.

## In the app

`Ps1` (folders, files, intents), `DiscFiles`, `RetroDiscs`, `GbaActivity`, `Ps1Pads` (`src/ps1` or `src/nops1`). Saves, states and the player's BIOS are in the app's external
files folder, `ps1/`. Tests: `dm/tools/tests/test_android_sega_ps1.py`.
