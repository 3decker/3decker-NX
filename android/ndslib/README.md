# Nintendo DS inside 3decker-NX

3decker-NX plays Nintendo DS games (`.nds`, or one inside a `.zip`) on the Game Boy's game screen (`android/app/src/gba/java/dev/nxnative/android/GbaActivity.java`,
android/gbalib) with the **melonDS DS** libretro core, run by the same **LibretroDroid** and with **RadialGamePad**'s on-screen buttons laid out as a DS's. Everything
is built from source: no prebuilt core is downloaded (not the libretro buildbot's). The app's `build.gradle` adds `nds-melonds.aar` to every flavor's APK when it is
here and android/gbalib's three AARs are too (`nxNds`, `BuildConfig.NX_NDS`).

## Pinned upstream commits

melonDS DS v1.4.0 names its dependencies in `cmake/FetchDependencies.cmake` by a branch, a tag or a short hash; these are the full commits. `build_nds.ps1` clones each
one at its commit and runs melonDS DS's CMake with FetchContent fully disconnected, so the build itself fetches nothing.

| Project | Repository | Named in v1.4.0 | Commit | License |
|---|---|---|---|---|
| melonDS DS | github.com/JesseTG/melonds-ds | tag `v1.4.0` | `f394adbacb5722ee97c1b37c8064da9a25818310` | GPL-3.0-or-later |
| melonDS (JesseTG's fork) | github.com/JesseTG/melonDS | branch `jtg/fix-uninitialized-opengl` | `16f127dbb587a73371827ce79689c5d237c4b59b` | GPL-3.0-or-later (inside: Teakra MIT, FatFs BSD-1, tiny-AES-c Unlicense, Dolphin code GPL-2.0-or-later, FreeBIOS BSD-2-Clause) |
| libretro-common | github.com/libretro/libretro-common | `fa8a1b5` | `fa8a1b572a444fcb552007019f8caf68281108aa` | MIT |
| embed-binaries (build tool) | github.com/andoalon/embed-binaries | `078b62b` | `078b62beba97e8192c99bfb16d5e17220cfc7598` | MIT |
| GLM | github.com/g-truc/glm | `6f14f47` | `6f14f4792a0cde5d0cf2c910506724d61cb95834` | MIT (Happy Bunny) |
| libslirp (JesseTG's mirror) | github.com/JesseTG/libslirp-mirror | `e61dbd4` | `e61dbd459c8c06607b3a84694489427e8ec60f17` | BSD-3-Clause |
| pntr | github.com/robloach/pntr | `a47fe16` | `a47fe167703b0ac3bfad00785b20b0dce6712509` | Zlib |
| {fmt} | github.com/fmtlib/fmt | tag `12.2.0` | `1be298e1bd68957e4cd352e1f676f00e07dcfb57` | MIT |
| yamc | github.com/yohhoy/yamc | `4e015a7` | `4e015a7e8eb0d61c34e6928676c8c78881a72d73` | MIT |
| span-lite | github.com/martinmoene/span-lite | `f63fe29` | `f63fe2974943b5f555b928b10d910e457fbb93d4` | BSL-1.0 |
| date | github.com/HowardHinnant/date | tag `v3.0.5` | `179a6b921ccd6179b5b04dce812a89f71a51b4df` | MIT |
| zlib | github.com/madler/zlib | tag `v1.3.2` | `da607da739fa6047df13e66a2af6b8bec7c2a498` | Zlib |
| RadialGamePad (compile only) | github.com/Swordfish90/RadialGamePad | tag `2.0.0` | `aed3bc77661ce400f580013571840332ca5f4a22` | GPL-3.0 |

`build_nds.ps1` checks each checkout against these commits and stops on any other. melonDS DS's CMake writes one license file with every bundled project's text
(`cmake/GenerateAttributions.cmake`); the APK carries it (`android/app/src/main/assets/licenses/melondsds-LICENSE.txt`, `android/NOTICE.md`, Settings › About › Licenses).

## Making the AAR

`nds-melonds.aar` is built, not kept in the repository (`.gitignore`). With JDK 17, the Android SDK (`ANDROID_HOME`) with NDK 28.2.13676358 and CMake 3.31.6, Git,
and android/gbalib's AARs already made (`build_gba.ps1`):

    powershell -File android\ndslib\build_nds.ps1 -Src <a folder outside the repository>

1. It fetches melonDS DS, its dependencies and RadialGamePad into `-Src` at the pinned commits, checks them, and applies `patches/melonds-fixes.patch` to melonDS
   ([Later fixes](#later-fixes)).
2. **melonDS DS's libretro core** with its own CMake: arm64-v8a, Android API 29, `c++_static`, 16 KB pages (`ANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES`), the software
   3D renderer only (`ENABLE_OPENGL=OFF`: melonDS's OpenGL renderer needs desktop OpenGL, LibretroDroid gives OpenGL ES), its ARM64 JIT and threaded renderer on.
   Its networking code stays in (v1.4.0 does not build without it); the game screen turns Wi-Fi off. It goes into
   `project/nds/jniLibs/arm64-v8a/libmelondsds_libretro_android.so`, and its license file beside this README.
3. `project/` (a Gradle project run with the app's Gradle) builds `:nds`: the app's Kotlin bridge (`NdsBridge`: the DS's two halves of the on-screen gamepad) and the
   core. It compiles against android/gbalib's `:pad` module (RadialGamePad, from the same pinned checkout) without carrying it: the Game Boy's AAR brings it.
4. The AAR is copied here.

Only arm64-v8a, as every flavor's APK.

## Later fixes

`patches/melonds-fixes.patch` holds one fix melonDS made after the pinned commit (GPL-3.0-or-later), whole and as it was made:

- `497aa6cdd2` (Kuratius): the console's square root unit, in 64-bit mode, gave a wrong result for numbers from about 2^62 up: a step of the sum was cut to 32 bits. 32-bit roots, and smaller
  numbers, are the same as before.

The AAR has it only once it is built again.

## How it runs

| What | Where |
|---|---|
| Game screen | `dev.nxnative.android.GbaActivity` with `console=nds` in its intent, in the process `:retro` (one core per process: another game, of either console, closes the open one first through `GbaRelaunch`) |
| Games | the folders the player picks (All consoles › Nintendo DS games folders; `Nds.folders`, document trees); LibretroDroid reads a game by its path (a document's `/proc/self/fd/N` while it is open; not by LibretroDroid's file-descriptor API, which closes the descriptor its `FILE` still owns and fdsan aborts), a `.zip`'s game, or a document that cannot be opened by path, is copied to the app's cache first |
| Battery saves, save states, BIOS | the app's external files folder: `nds/saves/<file name>.srm`, `nds/states/<file name>.state`, `nds/system/` (optional `bios7.bin`, `bios9.bin`, `firmware.bin`; melonDS's own FreeBIOS is used without them) |
| Screens | both screens stacked (top above bottom); at the top of a portrait screen, in the middle of a landscape one, between the buttons. The pause menu swaps them and switches to side by side; the choice is kept |
| Touch screen | a touch on the DS's bottom screen is the stylus (LibretroDroid's pointer, melonDS DS's touch mode "touch") |
| Covers | libretro-thumbnails' `Nintendo_-_Nintendo_DS` Named_Boxarts on GitHub, by the game file's name, only with All consoles' Download covers on; a file not named the No-Intro way is matched against the collection's list of names (GitHub git trees API, kept a week), then by the ROM header's title (`GameArt.gbaPicture`, `CoverMatch`) |
| Controls | RadialGamePad: the cross, Select, L and a menu button on the left; A, B, X, Y, Start and R on the right; a controller hides them until the screen is touched |
