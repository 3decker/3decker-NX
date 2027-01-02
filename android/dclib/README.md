# Dreamcast inside 3decker-NX (experimental)

Dreamcast games run on Flycast's libretro core, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0, RadialGamePad;
[android/gbalib](../gbalib/README.md)) in its process `:retro`, the way of [android/psplib](../psplib/README.md). The AAR is `dc-flycast.aar`:
`libflycast_libretro_android.so` and `DcBridge` (the on-screen buttons and stick). An APK has the console when the AAR is here beside android/gbalib's three
(`BuildConfig.NX_DC`); without it the build is as before.

Status: not run on a phone yet, and no commercial game was tried. The same patched sources, built for a PC, ran test discs written for this (a picture, the controller and the memory card)
under a small stand-in for LibretroDroid: speed at 60 and 50 Hz and with a 30 fps game, fast forward, pause, memory card, save states, restart, and damaged files.

Every flavor (standard, legacy, mali) carries the same arm64 library: Android 10 and up, OpenGL ES 3; 4.6 MB (2.0 MB packed). The app's GPU drivers do not apply to it (they are Vulkan
drivers): LibretroDroid gives its cores OpenGL ES.

## Pins

| Project | Commit | License |
|---|---|---|
| [flyinghead/flycast](https://github.com/flyinghead/flycast), tag `v2.7` | `5aa091fde632fb332c8d8c34e280d62dc951954c` | GPL-2.0-or-later |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `DcBridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

The repositories Flycast takes in, at the commits that tag records (git checks them); only these are fetched:

| Part | Commit | License |
|---|---|---|
| `core/deps/libchdr` | `5f82799f2c8cad1e9cd26d39a0f8d36369a5534b` | BSD-3-Clause |
| `core/deps/tinygettext` | `41572a67f96013691685a38f0032f3c97aa34f79` | Zlib |
| `core/deps/asio` | `d3402006e84efb6114ff93e4f2b8508412ed80d5` | BSL-1.0 (headers) |
| `core/deps/rcheevos` | `3106e6d3d274b63c59976cb07dda94a292ab45ca` | MIT (not compiled in) |
| `core/deps/glslang` | `fc9889c889561c5882e83819dcaffef5ed45529b` | BSD, MIT, Apache-2.0 (not compiled in) |
| `core/deps/Vulkan-Headers` | `b5c8f996196ba4aa6d8f97e52b5d3b6e70f7e4e2` | Apache-2.0 or MIT (not compiled in) |
| `core/deps/VulkanMemoryAllocator` | `1d8f600fd424278486eade7ed3e877c99f0846b1` | MIT (not compiled in) |

In Flycast's own tree: VIXL, libzip and miniupnpc (BSD-3-Clause), libelf, xxHash and ifaddrs (BSD-2-Clause), xBRZ and libcdio's definitions (GPL-3.0), Nowide (BSL-1.0), GLM, JSON for
Modern C++, stb and libretro-common (MIT), LZMA SDK (public domain), code from QEMU (MIT), VisualBoyAdvance (GPL-2.0-or-later) and MAME (LGPL-2.1-or-later, BSD-3-Clause). All of it can go in
a GPL-3.0 app. The notices are in the APK: `flycast-GPL-2.0.txt`, `dc-libraries.txt`.

## Making the AAR

```
powershell -File android/dclib/build_dc.ps1 -Src <a folder outside the repository> -Jobs 4
```

It fetches the commits above, applies `patches/flycast-3decker.patch` and `patches/flycast-fixes.patch` ([Later fixes](#later-fixes)) and `patches/flycast-frames.patch` (the count behind the overlay's frame rate, [android/gbalib](../gbalib/README.md)), builds the arm64-v8a library with the core's own CMake files, NDK 28.2.13676358 and CMake 3.31.6 (16 KB pages, C++
library inside, only libretro's entry points visible) and packs the AAR, which is kept out of git. Nothing prebuilt is downloaded. It needs JDK 17 and Git. `-CoreOnly` stops before Gradle.

The patch, marked `3DECKER-NX` in the source:

- **Pace.** LibretroDroid calls the core once per frame of the rate read at the start and never waits for its sound, so a 30 fps game would run at double speed and a 50 Hz one 20% fast.
  Each call takes one frame's sound, and the console's thread waits once three are ready.
- **Files.** A disc given as documents (`disc://3decker/...`) opens by its exact names through version 2 of the frontend's file interface; the player's files are never opened for writing.
- **Damaged files.** A `.gdi` or `.cue` cut short no longer reads for ever, a damaged `.chd` cannot write past its words' buffers, an empty `.cdi` and another console's disc are refused.
  The reason goes to `saves/boot-error.txt`, also when a running game stops; LibretroDroid has no answer to the core's request to close.
- **Memory card.** Each write reaches the file at once (the process ends without closing it); a card that cannot be read whole is kept as `.damaged` beside the new one.
- **Save states.** The size and the state come from the same moment, and a state that does not load leaves the game as it was.
- **Triggers.** L and R read how far they are pressed from the right stick's X and Y (below).
- One controller with its memory card is plugged in from the start; the picture's buffer has the size of the chosen resolution.
- **Memory.** The library is linked to `libandroid`, whose `ASharedMemory_create` Flycast names weakly: without it the console's memory ("nvmem") was always off on Android. Where it cannot be had all the
  same, loading a game no longer moves the console's context and memory: the recompiler, the interpreter and the sound chip's compiled program went on with freed addresses, which gave a black picture or
  ended the app at start (`Verify Failed: !ctx->CpuRunning`), by chance. Save states are the same: they hold contents, not addresses.
- **The picture.** After each frame the core left one of its vertex buffers bound, and LibretroDroid draws the screen from plain memory, which OpenGL ES then reads as places inside that buffer:
  the game ran, with sound, behind a black screen, in every game. The core now unbinds its buffers before it hands the frame over (`glsm_state_unbind`).
- **A picture written straight to video memory** keeps its place above 1x: it has the console's own size, and the core moved it by the chosen resolution, so it went too far and lost an edge.
- **Left out:** the network, the arcade boards' lists of games, their settings and printers' letters, and the translations. The library's name starts with `lib`.

## Later fixes

`patches/flycast-fixes.patch` holds four fixes Flycast made after 2.7 (GPL-2.0-or-later), whole and as they were made:

- `2a57c9ffd9` (Acts1631): the sizes a save state names for the disc drive's two buffers and for the picture's list are checked before that many bytes are copied. A damaged state wrote past them.
- `a5dc811814` (Joe Mattiello): a state with a broadcast, cable or region that does not exist is refused; it ended the app, with those values already in the settings.

- `5eb52090ad` (Joe Mattiello): the sound processor's recompiler keeps the overflow flag over logical operations, as the ARM7 does. Arm64's own instructions clear it, so a signed branch after
  one could go the wrong way.
- `d207cd9198` (Joe Mattiello): the table of the console's memory is emptied when that memory is freed (only where the fast memory map could not be made); an access before the next start
  used freed memory.

The first two answer with the error `retro_unserialize` already takes: the game goes on from where it was (our patch, "Save states"). A good state loads as before. The AAR has them only once it is
built again.

## What to know

- **BIOS:** none, and no file from the console. Flycast's replacement starts the disc; a game that needs the real one does not run.
- **Files:** `.gdi` and `.cue` with their tracks in the same folder, `.chd`, `.cdi`, and an `.m3u` for a game of several discs. A `disc.gdi` goes by its folder's name. Arcade games are not read.
- **Saves:** each game's memory card is `dc/saves/<the disc's number>.A1.bin` in the app's external files folder. Save states and the autosave are the app's (`dc/states`, `dc/resume`); a state is about
  27 MB. A state brings its own copy of the memory card, which the game's next save writes to the file.
- **Resolution:** Picture settings, 1x (640 x 480), 2x or 4x, used the next time a game opens. **Frame skip:** the game's menu, off to 3, kept for each game.
- **L and R:** a controller's triggers count by how far they are pressed (`DcTriggers`); the on-screen ones, and a controller's buttons, press them whole. LibretroDroid has no call for a trigger's travel,
  so the app sends it as the right stick's X and Y, which the console's controller does not have, and the patch reads them there.
- **Texture packs:** a pack (`.png` or `.jpg` files named by their texture's hash) the player puts in `dc/system/dc/textures/<the disc's number, spaces as _>/` is used from the next start
  (`TexPacks`: the core's `reicast_custom_textures` is on only while a folder there has something in it). Each picture is unpacked whole into graphics memory. Not tried on a phone. There is no
  screen for it yet, and most file managers cannot reach the folder.
- **Not there:** online play, cheats, light gun, keyboard and mouse, a second player.

## In the app

`Dc` (folders, files, intents), `DcDisc`, `GbaActivity`, `RetroDiscs`, `DcPads` (`src/dc` or `src/nodc`). Tests: `dm/tools/tests/test_android_dc.py`.
