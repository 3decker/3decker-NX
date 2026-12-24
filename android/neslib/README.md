# NES and Super Nintendo inside 3decker-NX

Two libretro cores built from source, played on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0, RadialGamePad; [android/gbalib](../gbalib/README.md)) in
its process `:retro`:

| Console | Core | AAR | Library |
|---|---|---|---|
| NES | Nestopia (libretro) | `nes-nestopia.aar` | `libnestopia_libretro_android.so` |
| Super Nintendo | Supafaust (Mednafen 1.29.0's snes_faust, libretro) | `snes-supafaust.aar` | `libsupafaust_libretro_android.so` and `SnesBridge` (the on-screen buttons) |

An APK has each console when its AAR is here beside android/gbalib's three (`BuildConfig.NX_NES`, `NX_SNES`); without them the build is as before. Status: played by
nobody on a phone yet. On a PC, both cores built from these commits ran homebrew games and test programs with the right picture, sound, save states and battery memory.

## Pins

| Project | Commit | License |
|---|---|---|
| [libretro/nestopia](https://github.com/libretro/nestopia) | `d071ee07c39b5501bb7de5122beae05e11649fc6` | GPL-2.0-or-later; nes_ntsc LGPL-2.1-or-later; libretro-common MIT |
| [libretro/supafaust](https://github.com/libretro/supafaust) | `642d1d1b6684aa7e306a02a89885f3f5456a5157` | GPL-2.0-or-later (a few files without a header are under the repository's `COPYING`, GPL 2) |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `SnesBridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

## Making the AARs

```
powershell -File android/neslib/build_nes.ps1 -Src <a folder outside the repository> -Jobs 8
```

It fetches the commits above, applies `patches/supafaust-load-error.patch` (a file Supafaust cannot load answers "false" to the frontend, in place of a C++ exception
that ends the process), builds arm64-v8a libraries with NDK 28.2.13676358 (`jni/Android.mk`, 16 KB pages, only `retro_*` exported) and packs the AARs. They are kept
out of git. Nothing prebuilt is downloaded.

## Why these cores

- **Snes9x** is out: its license forbids commercial use, which the GPL-3.0 this app is under does not allow to be added.
- **bsnes** (GPL-3.0) would be allowed, but it is made for exactness on a PC, and its libretro core writes the battery save itself. The app keeps every battery
  save (a copy before a session's first change, a whole-file write: `RetroSave`), so the core has to hand that memory over; Supafaust does. Supafaust was written
  for phone-class ARM processors. Its speed on a phone has not been measured here.
- **Nestopia** is exact, small, and its palettes are plain colour tables.

Neither core carries, or needs, a file from a console: Supafaust has its own sound start-up program and DSP-1 tables.

## What does not run

- Famicom Disk System (`.fds`): it needs that console's BIOS. The files are not listed.
- Super Nintendo cartridges with a DSP-3, DSP-4, OBC1, S-RTC, SPC7110, ST010/ST011 or ST018 chip, and the Super Game Boy. The core would start some of them and show a
  wrong or black picture, so `SnesCart` reads the header first and the app names the chip. DSP-1, DSP-2, Cx4, Super FX, SA-1 and S-DD1 are in the core.

## In the app

`Nes`, `Snes` (folders, files, intents), `SnesCart`, `GbaFiles.nesImage`, `GbaActivity.startNes` (the cores' options), `SnesPads` (`src/snes` or `src/nosnes`). Saves and
states are in the app's external files folder, `nes/` and `snes/`. Tests: `dm/tools/tests/test_android_nes_snes.py`.
