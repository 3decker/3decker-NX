# Game Boy, Game Boy Color and Game Boy Advance inside 3decker-NX

3decker-NX plays Game Boy (`.gb`), Game Boy Color (`.gbc`) and Game Boy Advance (`.gba`) games, or one of them inside a `.zip`, on its own game screen
(`android/app/src/gba/java/dev/nxnative/android/GbaActivity.java`) with the **mGBA** libretro core run by **LibretroDroid** (the frontend library Lemuroid uses) and
**RadialGamePad**'s on-screen buttons. Everything here is built from source: no prebuilt core or library is downloaded (not the libretro buildbot's, not
JitPack's). The app's `build.gradle` adds the three AARs, with the libraries they were built with, to every flavor's APK when all three are here (`nxGba`,
`BuildConfig.NX_GBA`); then it also compiles `src/gba/java`.

## Pinned upstream commits

| Project | Repository | Tag | Commit | License |
|---|---|---|---|---|
| mGBA (its libretro core) | github.com/mgba-emu/mgba | `0.10.5` | `26b7884bc25a5933960f3cdcd98bac1ae14d42e2` | MPL-2.0 (blip_buf LGPL-2.1, inih BSD-3 inside) |
| LibretroDroid | github.com/Swordfish90/LibretroDroid | `0.14.0` | `8835c3098514390a271e36983957f7bb5f40abf1` | GPL-3.0 |
| └ Oboe (its submodule) | github.com/google/oboe | — | `b15f5e39c01a7ada306d959e5129620b145fb8b4` | Apache-2.0 |
| └ libretro-common (its submodule) | github.com/libretro/libretro-common | — | `b0c348ea5543c4d7fb0bc479258aa6988b20c0c9` | MIT |
| RadialGamePad | github.com/Swordfish90/RadialGamePad | `2.0.0` | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

`build_gba.ps1` checks each checkout against these commits and stops on any other. Their license texts are in the APK (`android/app/src/main/assets/licenses/`,
`android/NOTICE.md`, Settings › About › Licenses).

## Making the AARs

`libretrodroid.aar`, `radialgamepad.aar` and `gba-mgba.aar` are built, not kept in the repository (`.gitignore`). With JDK 17, the Android SDK (`ANDROID_HOME`)
with NDK 28.2.13676358 and CMake 3.31.6, and Git:

    powershell -File android\gbalib\build_gba.ps1 -Src <a folder outside the repository>

1. It clones the three projects into `-Src` at the pinned tags (and LibretroDroid's two submodules), and checks the commits. It then applies
   `patches/libretrodroid-sram-guard.patch` to LibretroDroid: `serializeSRAM`, `unserializeSRAM`, `serializeState` and `unserializeState` do nothing (an empty
   save, `false`) once the core is gone, instead of reading a freed core (SIGSEGV at 0x68 when a save was asked for after `GLRetroView` ended the session).
   It is the same guard `android/n64lib/patches/libretrodroid-vulkan.patch` carries, so either LibretroDroid an APK ships has it. `patches/libretrodroid-vfs-close.patch`, also on either (LibretroDroid's 7e3f6a728,
   Filippo Scognamiglio, GPL-3.0), closes once, not twice, the descriptor of a disc opened by documents. `patches/libretrodroid-picture.patch`, on top of either, adds two
   viewport alignments for the Picture settings: STRETCH (the whole viewport, the shape given up) and FILL (the whole viewport, the edges cut). `patches/libretrodroid-looks.patch`, last, adds three filters written for 3decker-NX (GPL-3.0-or-later): an
   aperture grille, a slot mask and a handheld's color LCD, one pass and one texture sample each.
   It also draws any filter whose shader the phone's driver refuses as the default one, with a line in the log: LibretroDroid closed the game there. The app's `RetroView` needs them: AARs made before this
   patch stop the app build at `ShaderConfig.Grille`. `patches/libretrodroid-frames.patch`, after them, adds `LibretroDroid.gameFrames()`: AARs made before it stop the app build there.

   **Does it sound?** (`patches/libretrodroid-sound.patch`, last; for tests.) With `adb shell setprop debug.nx3.sound 1` before the game is opened, the log has every 5 s, tag `nxsound`:
   `loudest 12034 of 32767, silent 180 of 5003 ms`. The samples are the ones handed to Android, after the change of rate; loudest 0 is silence, and 0 ms played is a stream that does not run. Numbers only: no
   sound is kept and nothing goes in reports. Without the property nothing is measured.

   **The frame rate of the overlay** (`StatsOverlay` in the app). `gameFrames()` is what the core's own `retro_game_frames()` says, read after each step: the pictures the game itself has finished since it was
   opened. That function is ours, not libretro's. A core without it gives -1, and the overlay then shows no rate: the calls to a core, or the pictures it hands over, would only say how fast the phone's screen is.

   | Console | What is counted | Since |
   |---|---|---|
   | PSP | PPSSPP's own count behind its frame rate (`numFlips`): a picture was put on show and something had been drawn in it | `psplib/patches/ppsspp-frames.patch` |
   | PlayStation | the game put another picture of its memory on show (GP1 05h), once at most for each of the console's. A game that always shows the same one gives no number | `ps1lib/patches/swanstation-frames.patch` |
   | Dreamcast | Flycast showed a picture it had drawn and not shown yet | `dclib/patches/flycast-frames.patch` |
   | PlayStation 2 | the emulator's own judgement of a new picture: the buffer on show is another one, or was drawn to | `ps2lib/patches/armsx2-frames.patch` |
   | Xbox 360 | the game's own swaps (`g_guest_swaps`) | `x360lib/patches/x360-3decker.patch` |
   | Game Boy, DS, NES, Super Nintendo, Sega, Saturn and the small consoles | nothing: these consoles draw the screen anew each time, or their cores do not say when a game finished a picture | |
2. **mGBA's libretro core** with mGBA's own CMake (`BUILD_LIBRETRO=ON`, `DISABLE_DEPS=ON`, every frontend, OpenGL, debugger and scripting option off),
   arm64-v8a, Android API 29, 16 KB pages (`ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES`). It goes into `project/gba/jniLibs/arm64-v8a/libmgba_libretro_android.so`.
3. `project/` (a Gradle project run with the app's Gradle) builds three library modules: `:retro`, LibretroDroid's sources and its CMake (liblibretrodroid.so,
   `c++_static`, 16 KB pages; `-include functional` because NDK 28's libc++ no longer brings it in through other headers, so its sources stay unpatched); `:pad`,
   RadialGamePad's sources; `:gba`, the app's Kotlin bridge (`GbaBridge`: the views' and buttons' Kotlin flows as plain callbacks for the app's Java), the game
   screen's manifest entry and the core. The upstream manifests are replaced by copies without their `package` attribute, which this Gradle plugin refuses.
4. The three AARs are copied here.

Only arm64-v8a: every flavor's APK (standard, Legacy, Mali) is arm64-v8a only.

## How it stays apart

| What | Where |
|---|---|
| Game screen | `dev.nxnative.android.GbaActivity`, in the process `:retro` (LibretroDroid is one session per process and a core is never unloaded cleanly: the process ends with the game) |
| Another game while one is open | the open one saves and closes; `GbaRelaunch` (the app's process) starts the next once `:retro` is gone |
| Games | the folders the player picks (All consoles › Game Boy games folders; `Gba.folders`, document trees) |
| Battery saves, save states, BIOS | the app's external files folder: `gba/saves/<file name>.srm`, `gba/states/<file name>.state`, `gba/system/` (optional `gba_bios.bin`, `gb_bios.bin`, `gbc_bios.bin`; mGBA's own BIOS is used without one) |
| Save states, fast forward (every console on LibretroDroid, Nintendo 64 too) | `RetroPlay`, `RetroState`, `RetroSpeed`: three slots, `<console>/states/<file name>.state` (the only one of earlier versions, which still loads), `.state2` and `.state3`, each file with its picture, date, core and game; the automatic state in `<console>/resume/<file name>.<game fingerprint>.state`, written when the game is left, offered at the next start only for the same game and core (`OtherGames.core`: change its words when a core changes), not in the backups made before an update. 2x to 4x; 2x with Bluetooth, HDMI or casting, because LibretroDroid reads past its sound buffer when an output asks for more than 66 ms divided by the speed |
| Covers | libretro-thumbnails' Named_Boxarts on GitHub, by the game file's name, only with All consoles' Download covers on; a file not named the No-Intro way is matched against the collection's list of names (GitHub git trees API, kept a week), then by the ROM header's title (`GameArt.gbaPicture`, `CoverMatch`) |
| Controls | RadialGamePad (cross, A, B, Start, Select, and L/R on a Game Boy Advance, a menu button); a controller hides them until the screen is touched |
