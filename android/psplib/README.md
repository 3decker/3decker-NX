# PSP inside 3decker-NX (experimental)

PSP games run on PPSSPP's libretro core, built from source, on the Game Boy's screen (`GbaActivity`, LibretroDroid 0.14.0, RadialGamePad; [android/gbalib](../gbalib/README.md))
in its process `:retro`. The AAR is `psp-ppsspp.aar`: `libppsspp_libretro_android.so`, `psp-system.zip` (the core's tables and our fonts) and `PspBridge` (the on-screen buttons and
stick). An APK has the console when the AAR is here beside android/gbalib's three (`BuildConfig.NX_PSP`); without it the build is as before.

Status: played by nobody on a phone yet, and no commercial game was tried. The arm64 library builds from this recipe; the app around it was compiled but not run. The core has not run on a PC
either: its Windows build compiles, but stops at the link because of `-Bsymbolic` in `libretro/CMakeLists.txt`.

## Why the libretro core

The other way was PPSSPP's own Android library in a process of its own, as Dolphin and Azahar have here.

| | libretro core on LibretroDroid (chosen) | PPSSPP's own library |
|---|---|---|
| Rendering | OpenGL ES 3, which LibretroDroid gives its cores (PlayStation's 2x and 4x use it) | OpenGL ES or Vulkan |
| Speed | the same recompiler and the same renderer thread; no Vulkan | Vulkan can be faster on some phones |
| Around the game | the app's menu, three save states with a picture, autosave, buttons, picture settings, reports and saves are used as they are | all of that again, or PPSSPP's own menus: a second look, its sign-in, its online play and its downloads |
| Size | 16.5 MB of library (6.9 MB packed) and 3.7 MB of tables and fonts | about the same library, more assets, its Java and its menus |
| Work | one activity's PSP branches and this folder | a new process, JNI surface, input, settings and saves |

Vulkan through libretro was left out: the only Vulkan host here is Nintendo 64's `libretrodroid-vulkan.aar`, made for one core with one picture in flight. If OpenGL ES turns out to be too
slow on real phones, that is the thing to change first.

Every flavor (standard, legacy, mali) carries the same arm64 library: Android 10 and up, OpenGL ES 3. Nothing in it is for one GPU, and the app's GPU drivers do not apply to it (they are
Vulkan drivers).

## Pins

| Project | Commit | License |
|---|---|---|
| [hrydgard/ppsspp](https://github.com/hrydgard/ppsspp), tag `v2.0.2` | `facf1f401c5fe1cf56c66463352c80ec1f2f7419` | GPL-2.0-or-later |
| [Swordfish90/RadialGamePad](https://github.com/Swordfish90/RadialGamePad) (only its classes, for `PspBridge`) | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

The repositories PPSSPP takes in, at the commits that tag records (git checks them); only these are fetched:

| Part | Commit | License |
|---|---|---|
| `ext/SPIRV-Cross` | `f11ba9f0b21ba8fc15153d50a2a1ae31ab1cf8f7` | Apache-2.0 |
| `ext/aemu_postoffice` | `530b83579ca555b8ed8a01b787207aadb4933dba` | GPL-3.0 |
| `ext/armips` | `62adab4ef30da765f5cf22a451eb08a59c54dc8b` | MIT |
| `ext/cpu_features` | `fd4ffc1632db7b4e763bd28ffa6fc9d761cf3587` | Apache-2.0 |
| `ext/freetype` | `063ed27f481f0bcd3962fd468e1546739d7d285a` | FTL or GPL-2.0 (configured, not compiled in) |
| `ext/glslang` | `50e0708ec3a5c16020c4f845c654b80b8edb80bd` | BSD, MIT, Apache-2.0 |
| `ext/libadrenotools` | `8e71ddf1370719d814fb795666ac747ac9f77149` | BSD-2-Clause |
| `ext/libchdr` | `47d794151b2b64f6aba60304e6480f4f5a2bc24b` | BSD-3-Clause |
| `ext/lua` | `7648485f14e8e5ee45e8e39b1eb4d3206dbd405a` | MIT |
| `ext/miniupnp` | `27d13ca9beeb5541f5fbf11959dced03dac39972` | BSD-3-Clause |
| `ext/nanosvg` | `478dbb8f7ed11c3d9b20b3986a8ee2283f483ef7` | Zlib (headers) |
| `ext/rapidjson` | `73063f5002612c6bf64fe24f851cd5cc0d83eef9` | MIT (headers) |
| `ext/rcheevos` | `eea6461f172d37d36b0d56568f13a505e0a9fd86` | MIT |
| `ext/zstd` | `916e8e70b33317d469a41ee837e47317807815c8` | BSD-3-Clause |
| `ext/OpenXR-SDK` | `be392bf6949adeeabad5082aa79d12aacbda781f` | Apache-2.0 or MIT (headers) |
| `libretro/libretro-common` | `4ed412f88fedd38750c898f75178b4f7d15274fb` | MIT |

In PPSSPP's own tree: FFmpeg 3.0.2, compiled with the rest from source and with LGPL-2.1-or-later parts only (its `ext/ffmpeg/README.md`: nothing GPL, nothing nonfree); libkirk
GPL-3.0-or-later; xBRZ GPL-3.0; the atrac3 decoders LGPL-2.1-or-later; the rest MIT, BSD, Zlib, Apache-2.0 or public domain. All of it can go in a GPL-3.0 app. The notices are in the APK:
`ppsspp-GPL-2.0.txt`, `ffmpeg-LGPL-2.1.txt`, `noto-OFL-1.1.txt`, `psp-libraries.txt`.

libkirk is PPSSPP's reimplementation of the console's cipher chip and carries the constants it needs, as in every PPSSPP. `pspautotests` is not fetched and must not ship: its licence is not written.

## Making the AAR

```
powershell -File android/psplib/build_psp.ps1 -Src <a folder outside the repository> -Jobs 4
```

It fetches the commits above, applies `patches/ppsspp-3decker.patch` and `patches/ppsspp-fixes.patch` ([Later fixes](#later-fixes)) and `patches/ppsspp-frames.patch` (the count behind the overlay's frame rate, [android/gbalib](../gbalib/README.md)), builds the arm64-v8a library with the core's own CMake files, NDK 28.2.13676358 and CMake 3.31.6 (16 KB pages, C++
library inside, only libretro's entry points visible), draws the fonts, packs `psp-system.zip` and then the AAR, which is kept out of git. Nothing prebuilt is downloaded. It needs JDK 17,
Git and Python 3.14 with Pillow and fontTools. `-CoreOnly` stops before Gradle.

The patch, marked `3DECKER-NX` in the source:

- The version check PPSSPP makes over the network every few starts is off, and so is the download of its list of online servers.
- A game that cannot start: the reason is written to `saves/boot-error.txt` and nothing more runs. LibretroDroid has no answer to the core's request to close.
- No save state is taken or loaded while the game is still starting (a thread is filling the memory); one asked for then waits.
- The library's name starts with `lib`.

## Later fixes

`patches/ppsspp-fixes.patch` holds five fixes PPSSPP made after 2.0.2 (GPL-2.0-or-later), whole and as they were made. No line of a save state changes in them.

- `961248d03c` (rawb0t): a JPEG picture that names too many blocks is refused; it wrote past a table.
- `8db0e69099` (Henrik Rydgård): the links and sizes of the lists the game can overwrite in its own memory (VPL and Mbx) are checked.
- `2bd2e2b0d4` (Henrik Rydgård): the pointers a game hands to LoadModule, LoadExec and FindModuleByName are checked.
- `08396c46ac` (Henrik Rydgård): a game that jumps to the interrupt's return address by itself is a game error, not a crash of the app.
- `b9fe18bf84` (Henrik Rydgård): God of War: Ghost of Sparta, the jump down in the Nexus of Atlantis: three functions read an animation already unloaded. Its older protection stays.

The rest of PPSSPP's later changes waits for its next version. The AAR has these only once it is built again.

## Fonts

Games ask the console for its fonts. PPSSPP carries replacements (`assets/flash0/font/*.pgf`) with no record of what they were drawn from, and its dialogs' letters (`ppge_atlas`) come from
two commercial fonts, so none of them is used. `fonts/make_fonts.py` draws ours from Noto Sans and Noto Serif (SIL OFL 1.1; pinned files, checked by SHA-256): sixteen Latin ones, one Japanese,
one Korean and the dialogs' atlas. Latin text is about 16% narrower than with PPSSPP's, so it fits where that fits. 3801 rare characters found no room in the atlas (dialogs only).

## What to know

- **BIOS:** none, and no file from the console.
- **Files:** `.iso`, `.cso`, `.chd`, `.pbp`; one file a game, read where it is: by its path when the app may read all files, else through the folder's permission (`RetroDiscs`). A PlayStation game in
  a `.pbp` is left to PlayStation. Title and picture come from the game itself (`PARAM.SFO`, `ICON0.PNG`; `PspDisc`); a `.chd` shows its file's name. No cover is downloaded.
- **Saves:** the console's memory stick is `psp/saves/PSP/SAVEDATA` in the app's external files folder, one for all games. Save states and the autosave are the app's (`psp/states`, `psp/resume`).
- **Resolution:** Picture settings, 1x (480 x 272), 2x or 4x, used the next time a game opens. **Frame skip:** the game's menu, off to 3, kept for each game.
- **Texture packs:** a pack the player puts in `psp/saves/PSP/TEXTURES/<the game's code, ULUS10000>/` (unpacked, or whole as `textures.zip`) is used from the next start
  (`TexPacks`: the core's `ppsspp_texture_replacement` is on only while a folder there has something in it). A `.ktx2` takes about a quarter of a `.png`'s graphics memory; `.dds` is for PCs. The
  phone's own backup leaves the folder out. Not tried on a phone. There is no screen for it yet, and most file managers cannot reach the folder.
- **Not there:** online and console-to-console play, sign-in, cheats.
- **Closing:** the core draws from a thread of its own, so `GbaActivity` never lets LibretroDroid close it without OpenGL: the process ends with the screen.

## In the app

`Psp` (folders, files, intents), `PspDisc`, `PspSystem`, `GbaActivity`, `RetroDiscs`, `PspPads` (`src/psp` or `src/nopsp`). Tests: `dm/tools/tests/test_android_psp.py`.
