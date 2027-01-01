# GameCube and Wii (Dolphin) inside 3decker-NX

3decker-NX runs GameCube and Wii games with **Dolphin 2609b** (GPL-2.0-or-later, github.com/dolphin-emu/dolphin, tag `2609b`), built as an Android
library and put in every APK (standard, Legacy and Mali). Home's **GC / Wii** button opens Dolphin's own game list (`Gc.java`).

## How the two stay apart

| What | 3decker-NX | Dolphin |
|---|---|---|
| Java/Kotlin package | `dev.nxnative.android`, `dev.peanuts.*` | `org.dolphinemu.dolphinemu` (unchanged, so its JNI names stay) |
| Process | the app's, `:game`, `:pack`, … | `:gc` (every Dolphin component) |
| Start | `NxApp` | `ThreeDeckerInit`, a provider in `:gc`, calls `DolphinApplication.init` (no Application of its own) |
| Native libraries | `libhook_impl.so`, `libmain_hook.so`, … | `libmain.so`, `libhook_impl_gc.so`, `libmain_hook_gc.so`, `libgsl_alloc_hook.so`, `libfile_redirect_hook.so` |
| Resources | its own | Dolphin's; the 7 names both had are `gc_*` on Dolphin's side |
| Folders | the app's | `dolphin/` in the app's external folder (Config, Wii, GC, saves) and in its internal one (Sys, GPU drivers) |

## Making `dolphin-gc.aar`

`dolphin-gc.aar` is built, not kept in the repository (`.gitignore`):

1. Dolphin's source at tag `2609b` with all its submodules, and `dolphin-2609b-3decker.patch` (this folder) applied; the part under
   `Externals/libadrenotools` goes inside that submodule, with a command of its own:

   ```
   git -c core.autocrlf=false clone -c core.autocrlf=false --depth 1 --branch 2609b --recurse-submodules --shallow-submodules https://github.com/dolphin-emu/dolphin.git
   cd dolphin
   git apply --exclude='Externals/libadrenotools/*' <this folder>/dolphin-2609b-3decker.patch
   git -C Externals/libadrenotools apply -p3 --include='src/*' <this folder>/dolphin-2609b-3decker.patch
   git apply <this folder>/dolphin-2609b-fixes.patch
   git apply <this folder>/dolphin-2609b-textures.patch
   ```

   The second to last is Dolphin's own later fixes: see [Later fixes from Dolphin](#later-fixes-from-dolphin). The last is ours: see [Memory of texture packs](#memory-of-texture-packs).
2. Its Android build needs what its own README says (JDK 17, Android SDK 37, NDK 30.0.15729638, CMake 3.25 or newer), with `JAVA_HOME` and `ANDROID_HOME`
   set (or `sdk.dir` in `Source/Android/local.properties`): from `Source/Android`, `gradlew :app:assembleRelease`. The native build takes every core.
3. Copy `Source/Android/app/build/outputs/aar/app-release.aar` here as `dolphin-gc.aar`.

Then build 3decker-NX as always: `android/app/build.gradle` adds the AAR and its libraries to each flavor's APK when the file is there.

## Later fixes from Dolphin

`dolphin-2609b-fixes.patch` holds one fix Dolphin made after 2609b (GPL-2.0-or-later), whole and as it was made:

- `1e9c7b403e` (dok.slade): on arm64, `fctiw` and `fctiwz` turn a value that is not a number into 0x80000000, as the console, the interpreter and the PC's recompiler do. They gave 0
  ([bug 14136](https://bugs.dolphin-emu.org/issues/14136)).

The AAR has it only once it is built again.

## Memory of texture packs

`dolphin-2609b-textures.patch` changes how Dolphin keeps the files of a texture pack (`VideoCommon/Assets`, `VideoCommon/Resources`). Dolphin 2612 and its main branch on 2027-01-01 are the
same there as 2609b. The AAR has it only once it is built again.

- **The limit.** Dolphin lets them take half of the device's memory, and always leaves 2 GiB. On Android it is now a twelfth, from 128 MiB to 1 GiB: about 340 MiB of 4 GB, 510 of 6 GB,
  680 of 8 GB and 1 GiB from 12 GB (a phone reports a little less than it is sold with). The textures in the GPU are apart: Dolphin drops those not drawn for 64 frames.
- **Unloading frees.** Dolphin took an unloaded texture off its count, but `TextureDataResource` kept the data: past the limit memory went on growing, so a lower limit alone would have done
  nothing. Now it lets go of it. A texture already in the GPU stays as it is and reads nothing; one that is made again shows the game's own picture until the file is read.
- **What was just loaded lasts for a frame**, and is the last to go. Before it was the first: a scene larger than the limit read the same files at every frame and never showed them all.
- With Dolphin's graphics mods on, the limit is Dolphin's: their textures do not come back once unloaded. Without packs nothing changes.

`dm/tools/tests/test_gc_texture_memory.py` runs Dolphin's own files with the patch and without it (`NX_CORES_SRC`). After a new Dolphin version, look at `TextureDataResource` first.

## What the patch changes in Dolphin

- `Source/Android/app/build.gradle.kts`: a library (`com.android.library`), arm64 only, no application ID, version code, signing or baseline profile;
  `settings.gradle.kts` leaves `:benchmark` out.
- `AndroidManifest.xml`: no `<application>` attributes; every component in `:gc`; no launcher, TV launcher, link or file-picker intent filters; no
  Android TV channel permissions; the `ThreeDeckerInit` provider.
- `DolphinApplication.kt`: an `init(Application)` in place of an `Application`; `ThreeDeckerInit.kt` calls it.
- `DirectoryInitialization.kt`: the user folder is `dolphin/` in the app's external folder, Sys and GPU drivers `dolphin/` in its internal one; never
  the legacy `/sdcard/dolphin-emu`, which a Dolphin app installed beside may use.
- `GCAdapter.kt`: the USB permission action from the package name (a library has no `BuildConfig.APPLICATION_ID`).
- `MarioKartGP.cpp`: Mario Kart Arcade GP and GP 2 with a home Mario Kart's buttons: A gas (accepts in the menus), B brake, X, Y or Z item, the D-Pad steers
  too, D-Pad down the VS cancel button; the analog triggers stay the pedals.
- `IOPorts.cpp`, `InputOverrider.cpp` (JNI), `ThreeDeckerCoin.kt`: a coin from the app's own button in the arcade (Triforce) games.
- `JitAsm.cpp`: Dolphin's own later fix `0e576de87` (pull request 15148, by Phillip May): the recompiler's far code is flushed from the instruction cache after the
  common routines are written, so an ARM processor never runs what was there before (a crash, seen in Sonic Heroes). Save states keep format 192. Drop it with a
  Dolphin that has the line.
- `libadrenotools`: `hook_impl` and `main_hook` are built and loaded as `*_gc`.
- Resources: `ic_launcher`, `ic_launcher_background`, `ic_add`, `ic_more`, `ic_play`, `ic_search` and `ic_settings` are `gc_*`; the patch deletes the 11
  originals too (`git apply` does it), or the build stops at `ic_launcher_background`.

## GPU drivers

The app's one driver store (`files/gpu_drivers/`, `ConsoleDrivers`) serves Dolphin too. Dolphin loads only from its own `GPUDrivers/Extracted` folder with
`GFX.ini`'s `DriverLibName`, so a driver picked for GameCube / Wii in the app's GPU driver page is hard-linked there (a copy when a link cannot be made)
and `DriverLibName` set, at the `:gc` process's start (`NxApp.attachBaseContext`, before `ThreeDeckerInit`). A driver installed in Dolphin's own screen
keeps working and stays until the player picks again in the app.

## Spanish and Portuguese

Dolphin's Android texts (`Source/Android/app/src/main/res/values/strings.xml` at 2609b, 903 of them) are English only upstream. `res/values-es` and
`res/values-pt-rBR` here hold them translated; the app build adds this `res` folder when the AAR is there (`build.gradle`, `nxGc`), and Android's
resource merge puts them over the AAR's English by name, so the AAR itself does not change. They show when the app's language is Spanish or
Portuguese (Settings › App › App language sets Android's per-app language too, Android 13+). After a new Dolphin version, translate the names it adds.

## Game settings of our own

`assets/Sys/GameSettings` holds Dolphin game settings this app adds or replaces: Mario Kart Arcade GP (`GKPJ6E`) and GP 2 (`GNLE82`, Dolphin's own file
with our lines added) start without the cabinet's camera. The app build merges them over the AAR's. Dolphin copies `Sys` out of the APK only when its own
version changes, so `GcGameFixes` also puts them in the copied folder at each start of `:gc`. After a new Dolphin version, compare `GNLE82.ini` with its
own.

The coin: the patch's `ThreeDeckerCoin` puts one in the slot (`InsertCoin`, `IOPorts.cpp`), and the app shows a coin button on an arcade game's picture and
Insert a coin in its menu (`EmuMenus`). Shaking the phone works too (Dolphin's default for Triforce/Coin).

## Report this game in the in-game menu

Not in the patch: the app adds it (`dev.nxnative.android.EmuMenus`, in the `:gc` process) at the end of the menu's `layout_options` list, as a button
made from `res/layout/tdx_gc_report_button.xml` here (Dolphin's `InGameMenuOption` style). After a new Dolphin version, check that
`layout_options`, `text_game_title` and `InGameMenuOption` still exist.
