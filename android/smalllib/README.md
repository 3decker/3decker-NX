# The small consoles inside 3decker-NX

Each small console runs on a libretro core of its own, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0, RadialGamePad;
[android/gbalib](../gbalib/README.md)) in its process `:retro`. The one AAR is `small-consoles.aar`: a library per console and `SmallBridge` (the on-screen buttons). An
APK has these consoles when the AAR is here beside android/gbalib's three (`BuildConfig.NX_SMALL`); without it the build is as before.

Status: played by nobody on a phone yet, and no commercial game was tried. On a PC (Linux x86-64, the pinned sources with the same patches):

| Console | Core | Checked on a PC |
|---|---|---|
| WonderSwan, WonderSwan Color | Beetle WonderSwan | With a small program made for this check: picture, both ways up, every button both ways, sound, battery memory, save states after a restart. Saves in an EEPROM and the clock of some cartridges were not run |
| Neo Geo Pocket, Neo Geo Pocket Color | Beetle NeoPop | With a small program made for this check: picture in colour and in grey, buttons, sound, what a game writes on its cartridge (both ways a game can write), save states after a restart |
| Atari Lynx | Handy | With demos of [new_bll](https://github.com/42Bastian/new_bll) and [lynx_hacking](https://github.com/42Bastian/lynx_hacking) (Apache-2.0): starting from a cartridge, picture, turning it, buttons, sound, an EEPROM's save, save states after a restart |
| PC Engine, TurboGrafx-16 (cartridges) | Beetle PCE Fast | With a small program made for this check: picture, the controllers of two and six buttons and the change between them, sound, the 2 KB backup memory, save states after a restart, files with a header and of 8 KB to 2.5 MB. The 32 KB of the one cartridge with its own memory were not run |

## Pins

| Project | Commit | License |
|---|---|---|
| [libretro/beetle-wswan-libretro](https://github.com/libretro/beetle-wswan-libretro) | `77d26500ac23f7d30ecfd4014a9ce2bdcbe67963` | GPL-2.0-or-later; inside it the NEC V30MZ emulator (its author asks for a credit), Blip_Buffer LGPL-2.1-or-later, libretro-common MIT |
| [libretro/beetle-ngp-libretro](https://github.com/libretro/beetle-ngp-libretro) | `a50d5ac288a81f2104ddf43195a4efdd15c72227` | GPL-2.0-or-later; inside it T6W28_Apu and Blip_Buffer LGPL-2.1-or-later, libretro-common MIT |
| [libretro/libretro-handy](https://github.com/libretro/libretro-handy) | `bc55d462f0b2d6b073ea93dc552ebd73cec60fd1` | zlib; inside it Stereo_Buffer GPL-2.0-or-later, Blip_Buffer LGPL-2.1-or-later, libretro-common MIT |
| [libretro/beetle-pce-fast-libretro](https://github.com/libretro/beetle-pce-fast-libretro) | `2e08e70fdb558ad865b738d48ffab5b03c4716e7` | GPL-2.0-or-later; inside it Blip_Buffer LGPL-2.1-or-later, libretro-common MIT |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `SmallBridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

All of it can go in a GPL-3.0 app. The notices are in the APK: `beetle-GPL-2.0.txt`, `small-consoles-libraries.txt`.

## Making the AAR

```
powershell -File android/smalllib/build_small.ps1 -Src <a folder outside the repository> -Jobs 4
```

It fetches the commits above, applies the patches in `patches/`, builds the arm64-v8a libraries with NDK 28.2.13676358 (`jni/Android.mk`, each core's own list of sources,
16 KB pages, only `retro_*` exported) and packs the AAR, which is kept out of git. Nothing prebuilt is downloaded. It needs JDK 17 and Git. `-CoresOnly` stops before Gradle.

The patches, marked `3DECKER-NX` in the source:

- `ngp.patch`: a game saves by writing on its cartridge. NeoPop kept that in a file of its own, from a list of blocks that could not hold a whole 64 KB one; now it is the pages
  that differ from the game's file, handed to the app like any battery save (up to 256 KB) and kept in the save states with every bound checked. The game is taken from memory, not from a path.
- `handy.patch`: a cartridge's EEPROM is handed to the app like any battery save, with no file of the core's; the game is taken from memory; a loader told longer than its room,
  chips of an unknown size and a file shorter than it says no longer read or write outside; a file that is no game does not fill the log.
- `pcefast.patch`: the game is taken from memory, not from a path (cartridges only), and the controller can be changed while a game runs.

`src/lynxdec.cpp`, ours, decodes a Lynx cartridge's loader. Handy's own file for that comes from a forum and gives no licence, so it is not built; only the console's public number is read
from it when the library is made. Both gave the same bytes for 2000 random loaders.

`src/no_ogg.c`, ours, stands in Beetle PCE Fast for the file that plays a CD's Ogg Vorbis music: with no CD games, Tremor (Ogg Vorbis) and libchdr are not built.

## Left out

- **RACE** (Neo Geo Pocket): one of its files allows only non-commercial use, which the GPL-3.0 this app is under does not allow to be added.
- A few of the first **Atari Lynx** cartridges have no loader of their own and need the console's BIOS: the app says that the file cannot be read.
- **PC Engine CD** games: they need the BIOS of the CD unit's card. **SuperGrafx** games (a handful) need another core.

## In the app

`Small` (the table: a row per console, which every list of the app asks), `SmallFiles` (what a file says; pure), `SmallGame` (options and buttons), `SmallPads` (`src/small` or
`src/nosmall`), `GbaActivity`, `ConsoleIntro.smallText`. Files are read whole, also out of a `.zip`; one that is not a cartridge of its console is told so before the core gets it.
Battery saves, save states and the autosave are the app's, in `<console>/saves` and `<console>/states`. Tests: `dm/tools/tests/test_android_small.py`.

To add a console: its pin and `Lib` in `build_small.ps1`, a section in `jni/Android.mk`, its library in `project/small/build.gradle`'s check and `tools/release/expected_libs.tsv`,
a row in `Small`, its files in `SmallFiles`, its options and buttons in `SmallGame`, its texts, icon and licences. The test looks for each.
