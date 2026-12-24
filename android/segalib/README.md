# Sega's consoles inside 3decker-NX

Genesis (Mega Drive), Master System, Game Gear, Sega CD and 32X run on one libretro core built from source, BlastEm, on the Game Boy's screen (`GbaActivity`, LibretroDroid
0.14.0, RadialGamePad; [android/gbalib](../gbalib/README.md)) in its process `:retro`. The AAR is `sega-blastem.aar`: `libblastem_libretro_android.so` and `SegaBridge` (the
on-screen buttons). An APK has the console when the AAR is here beside android/gbalib's three (`BuildConfig.NX_SEGA`); without it the build is as before.

Status: played by nobody on a phone yet. On a PC, the core built from this commit and patch:

| Console | Checked on a PC with free homebrew |
|---|---|
| Genesis | Picture, sound, six buttons, save states, battery memory |
| Master System | Picture, sound, buttons, Pause, save states |
| Game Gear | Only the 160x144 picture's position and save states, with a Master System program renamed `.gg` |
| Sega CD, 32X | **Not run**: both need the console's own BIOS, which nobody can give away. Only the refusal without one was checked. 32X is experimental in BlastEm itself |

## Pins

| Project | Commit | License |
|---|---|---|
| [libretro/blastem](https://github.com/libretro/blastem) | `b910633a2564a167939891c1c66b8b8de0c6f22f` | GPL-3.0-or-later (its README); inside it libchdr BSD-3-Clause, dr_flac public domain or MIT-0, zlib Zlib, LZMA SDK public domain, `libretro.h` MIT |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `SegaBridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

`osd_font.c`, the letters of its LaserActive player's on-screen texts, comes from a font whose terms the source does not give, so it is left out:
`src/osd_font_blank.c` is a table of blanks written here. No console this app offers draws with it.

## Making the AAR

```
powershell -File android/segalib/build_sega.ps1 -Src <a folder outside the repository> -Jobs 4
```

It fetches the commits above, applies `patches/blastem-3decker.patch`, generates the processors' sources with BlastEm's own `cpu_dsl.py` (`gen_sources.py`; Python 3),
builds the arm64-v8a library with NDK 28.2.13676358 (`jni/Android.mk`, 16 KB pages, only `retro_*` exported) and packs the AAR, which is kept out of git. Nothing
prebuilt is downloaded. The generated 68000 (`m68k.c`, 56 MB) is the slowest file.

- **Z80:** generated with `call` dispatch, not the Makefile's default `goto`. That one is a single 113,000-line function, and the NDK's clang 19 spent 22 minutes in its
  ARM instruction selection at `-O2` (at `-O1` it had not finished after 100 seconds); with `call` the file takes 7 seconds. On a PC both gave the same pictures and sound at the same speed.
- **Size:** the APK stores libraries uncompressed. The 68000's and SH-2's handlers are built with `-Oz` and without unwind tables, and the relocations are packed: at `-O2`
  the library was 32 MB, now 10 MB. On a PC the games ran as fast either way; on a phone neither choice has been measured.

The patch:

- the Master System's Pause button answers the pad's Start, and the Z80's RETN is decoded (it ran as nothing, which broke the game after Pause);
- the Game Gear shows its own 160x144 picture and runs at its 60 Hz;
- the battery memory of the Sega CD, of 32X cartridges and of Master System and Game Gear cartridges is handed to the app, which keeps every battery save itself (`RetroSave`).

## Why BlastEm

- **Genesis Plus GX** and **PicoDrive** are out: their licenses forbid commercial use, which the GPL-3.0 this app is under does not allow to be added.
- BlastEm is GPL-3.0-or-later, exact, and one core for the whole family. On ARM it has no just-in-time compiler: every processor is interpreted, so **its speed on a
  phone is the open question** (Sega CD and 32X run two to four processors).

## What does not run

- Sega CD without `bios_CD_U.bin`, `bios_CD_E.bin` or `bios_CD_J.bin` (by the disc's region), and 32X without `32X_M_BIOS.bin`, `32X_S_BIOS.bin` and `32X_G_BIOS.bin`. The
  player picks their own files the first time; the app links to none.
- SG-1000, Pico, ColecoVision and LaserActive: the core has parts of them, the app does not offer them. A disc inside a `.zip`.
- A `.md` or `.bin` is listed only with a cartridge's header ("SEGA" at 0x100), so a text or a disc's track is not taken for a game.

## In the app

`Sega` (folders, files, intents), `DiscFiles` (which console, a disc's files, the BIOS a disc asks for), `RetroDiscs` (a disc's files for the core), `GbaActivity`,
`SegaPads` (`src/sega` or `src/nosega`). Saves, states and the player's BIOS files are in the app's external files folder, `sega/`. Tests:
`dm/tools/tests/test_android_sega_ps1.py`.
