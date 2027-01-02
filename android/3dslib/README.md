# Nintendo 3DS (Azahar) inside 3decker-NX

3decker-NX runs Nintendo 3DS games with **Azahar** (azahar-emu/azahar, GPL-3.0-or-later, release `2127.1.1`; github.com/azahar-emu/azahar), the
continuation of Citra, built as an Android library and put in every APK (standard, Legacy and Mali; Azahar needs Android 10). Home's **3DS** button
opens Azahar's own game list (`N3ds.java`). Azahar asks for its user folder the first time (its own setup screens); games are the user's own dumps
(decrypted `.3ds`, `.cci`, `.cxi`, `.3dsx`, or `.cia` installed through its menu).

## How it stays apart

| What | 3decker-NX | Azahar |
|---|---|---|
| Java/Kotlin package | `dev.nxnative.android`, `dev.peanuts.*` | `org.citra.citra_emu` (unchanged, so its JNI names stay) |
| Process | the app's, `:game`, `:pack`, … | `:n3ds` (its menus and the game; a process name must start with a letter) |
| Start | `NxApp` | `ThreeDeckerInit`, a provider in `:n3ds`, calls `CitraApplication.init` (no Application of its own) |
| Preferences | the app's default file | `azahar_preferences` (`Prefs3ds`), never the shared default file |
| Native libraries | `libhook_impl.so`, `libmain_hook.so`, `libSPIRV-Tools-shared.so`, … | `libcitra-android.so`, `libyuv.so`, `lib*hook*_3ds.so`, `libSPIRV-Tools-shared_3ds.so` |
| Resources | its own | Azahar's; the 101 names the app, Dolphin or Cemu also had are `azahar_*` on Azahar's side |
| Folders | the app's | the folder the user picks in Azahar's setup |

## Making `azahar-3ds.aar`

`azahar-3ds.aar` is built, not kept in the repository (`.gitignore`):

1. Azahar at tag `2127.1.1` with its submodules, and `azahar-2127.1.1-3decker.patch` (this folder) applied, the part under
   `externals/libadrenotools` inside that submodule (`git apply` from the top of the checkout does both: the patch names those paths).
   Then `azahar-2127.1.1-wake.patch` (this folder) on top of it: see [After the handheld sleeps](#after-the-handheld-sleeps).
   Then `azahar-2127.1.1-fixes.patch` (this folder): see [Later fixes from Azahar](#later-fixes-from-azahar).
   Then `azahar-2127.1.1-buttons.patch` (this folder), last: see [The touch buttons on any screen](#the-touch-buttons-on-any-screen).
2. Its build needs JDK 17, Android SDK 37, NDK 27.3.13750724 and CMake 3.25 or newer. From `src/android`:
   `gradlew :app:assembleRelease -x verifyReleaseResources` (the resource check of a library build does not see its navigation graphs, which the
   AAR does carry).
3. Copy `src/android/app/build/outputs/aar/app-release.aar` here as `azahar-3ds.aar`.

### Only the touch buttons

The buttons patch changes no native code and no resources, so the AAR of 2.1.9 is the one of 2.1.8 (sha256 `9828152b850eb2aa39b48f354aaf5a828295041919cfb9da1556f45c7a3e3355`: the first three patches) with four classes of `classes.jar`:
`InputOverlay`, `InputOverlay$Companion` and `InputOverlayDrawableJoystick` replaced, `OverlayPlaces` added. Everything else in it is byte for byte the same.

1. Copy `src/android` of the checkout with all four patches to another folder, and take the two `externalNativeBuild` blocks out of the copy's `app/build.gradle.kts`.
2. There: `gradlew :app:compileReleaseKotlin :app:compileReleaseJavaWithJavac` (under a minute; no NDK, no CMake).
3. `python buttons_aar.py <the 2.1.8 .aar> <the copy's app folder> azahar-3ds.aar` (this folder). It stops unless the compile gives the base's own classes again, but for those three
   and the four that carry the build's version name or date, which stay the base's. It prints the sha256 of the AAR (2.1.9: `0ae43fa59d355f75ba0caa7048f935c01121d663c35b9b5471d3236a5dae370e`)
   and of the four classes. Another Python may pack the same classes into other bytes: compare the classes then.

A full build with the four patches has not been compared with it.

The app's `build.gradle` adds it, with the libraries Azahar's own build has, when the file is there (`nx3ds`, `BuildConfig.NX_3DS`).

## What the patch changes

- From AzaharPlus 2127.1-A (GPL-3.0), without any of its built-in key material, seeds, OTP or downloads: encrypted games load and encrypted `.cia` files install
  only with the user's own `sysdata/aes_keys.txt` (or `boot9.bin`) and `seeddb.bin`; without them they still fail with `ErrorEncrypted`. A `.cia` in the games
  folder plays without installing (an encrypted one is decrypted once, with those keys, into `cia_decrypted/`). Built-in cheats (AzaharPlus's database, from the
  community collection Slade1972/CTRPF-AR-CHEAT-CODES), added beside the cheat file's own.
- A failed `.cia` install says why in a dialog over the app (CiaInstallWorker.onResult, set by MainActivity while it is in front), not only in a notification.
- The `app` module is a library: no application id, signing, flavors, shrinking, Vulkan validation layers or x86_64; one ABI, `arm64-v8a`.
- The manifest: no Application, launcher or file-open entries; every activity in `:n3ds`, not exported; the `opengles.aep` feature not required of
  the whole app.
- `CitraApplication` is started by `ThreeDeckerInit` with the app's Application.
- Its preferences live in their own file.
- libadrenotools' hook libraries and SPIRV-Tools' shared library carry `_3ds`, and the names it opens them by.
- The resources that collided are `azahar_*`, with their references and ViewBinding classes.
- Its code reads Material's attributes through its own `R` (`org.citra.citra_emu.R`): the app's Material is newer, and its `R` no longer carries
  every attribute Azahar's 1.9.0 did (a `NoSuchFieldError` otherwise).
- The games list has an **Add games folder** button ("+" once there are games), as Settings' "Select Applications Folder".
- No update prompt of its own, and its update settings are off: Azahar is updated with 3decker-NX.
- WorkManager (its CIA installs, `CiaInstallWorker`) lives in `:n3ds` only: `CitraApplication.init` starts it there (default process `:n3ds`),
  androidx.startup no longer starts it in the app's own process, and its services and receivers run in `:n3ds`.
- The system Vulkan driver is opened directly (`dlopen("libvulkan.so")`, as Dolphin does) when no libadrenotools feature is asked for;
  libadrenotools (custom drivers) reads its hook libraries from the APK (`<apk>!/lib/arm64-v8a/`), since 3decker-NX does not extract them;
  custom drivers go to `files/gpu_driver_3ds/`.
- `drawable/scrollbar_thumb.xml` lost a stray second XML declaration (a library build rejects it).

## After the handheld sleeps

`azahar-2127.1.1-wake.patch` is five commits of the branch `stable-wakefix` of https://github.com/Oslosziz/azahar (4de52969f8, c3b02b28ee, aeefcf0122, 2a8c10a77c and 550575299e;
GPL-3.0), Oslosziz's port to 2127.1.1 of Azahar's own a77d5f521 and d114a544a by NovaChild. On a handheld with two screens the emulator could close when it woke up: the game's
windows were drawn to after Android took them away, and a second window was made while the display was still off. The `azahar-3ds.aar` built on
2026-12-28 has it: Super Mario 3D Land starts and draws on a Fold 6; waking up a two-screen handheld was not tried.

## Later fixes from Azahar

`azahar-2127.1.1-fixes.patch` holds two fixes of azahar-emu/azahar (GPL-3.0), made after 2127.1.1. Neither changes what a saved state holds.

- `c074078d4` (Danele Murua): a stop signal is no longer lost while a thread starts to wait, which hung the emulator when a state was loaded or the game closed.
- `16e95a47b` (PabloMK7): the sound output stops while the game is paused. Its part for frame advance (`core.cpp`, `perf_stats.cpp/.h`) is left out: the
  Android app has no frame advance.

The AAR has these fixes only once it is built again.

## The touch buttons on any screen

Azahar writes the touch buttons' places once, in pixels, for the screen of its first start (`OverlayInit`), and uses them on every other. On a fold first opened on the outer
screen, R and A are past the right edge of the inner one; and the default places do not fit a nearly square screen at all. `azahar-2127.1.1-buttons.patch` (ours, GPL-3.0) works
them out for the view's size each time it changes (`OverlayPlaces`): a button nobody moved gets its default place there, with left and right measured from their own edge on a
screen narrower than 16:9; one the player moved stays, and is brought inside only when part of it is outside. Places moved from then on are kept per shape of screen, under
new keys (`700@2160x1856-X`); the old ones are not changed. Screens of 16:9 and wider keep the places they had.
`dm/tools/tests/test_android_n3ds_buttons.py` tries it on 24 screens, both ways up. After a new Azahar version, compare `res/values/integers.xml` with the test's table.
The AAR has this only once it is built again, or by [Only the touch buttons](#only-the-touch-buttons).

## Speed

The patch carries most of the **azahar-nano** speed series by TheGammaSqueeze (GammaOS, GPL-2.0-or-later), as rebased onto Azahar 2127 for dArkOS and published with ROCKNIX's `azahar-lr`
package (their own patches GPL-2.0-or-later too), and the shader JIT fix of Azahar pull request 2797 (calls out of the JIT use absolute addresses). The series reads its switches from
Android properties; here `src/common/gammaos_tweak.cpp` answers those reads from the player's settings, taken once at each game start, so two games in one process can differ.

Settings, Speed (also in a game's own settings):

| Setting | Key | Default | What it turns on |
|---|---|---|---|
| Faster drawing | `speed_tweaks` | on | clears inside render passes, depth from the vertex stage, the hardware scissor, reuse of bindings and vertex data, linked pipelines, compressible targets, one frame of overlap with the drawing thread; what is never shown, when the right eye is off |
| Do not wait for new effects | `speed_skip_draws` | off | a draw whose pipeline is not built yet runs its vertices on the CPU or is left out; up to 6 incomplete frames are held back |
| Extra processor speed | `speed_tweaks_extra` | off | what the series turns on by itself only on its Mali handhelds: JIT block layout, sound, idle cores, dynamic state on Arm's driver; plus JIT warm-up (files in the user folder's `jit/`) and keeping the renderer when a state loads |
| Fast memory | `speed_fast_memory` | off | the CPU JIT's direct memory view (not on 16 KB page kernels) |
| Graphics on their own thread | `speed_gpu_thread` | off | the asynchronous GPU worker, mode 3 |

Not switchable, small and meant to give the same result: thread lists, page table lookups, Y2R, exclusive stores, the reads of pages the GPU holds, bounds checks of vertex and sound
buffers, no null descriptors on Arm's driver.

Changed from the series: states are written at once and straight to their file (a rename does not replace a file in an Android document tree) and their format is Azahar's, so states of
earlier versions load; GammaOS's baked shaders are not used; "Simulate 3DS GPU timings" stays off by default. Left out: patch 0009 (encrypted games, ours differs), and what only serves
Linux or libretro (0101, 0103, 0105, 0107, 0111, 0112, 0114, 0118 to 0121). Azahar's own shader cache of each game is made again once after this change.
`dm/tools/tests/test_android_3ds_speed.py` checks the switches.

## GPU drivers

The app's one driver store (`files/gpu_drivers/`, `ConsoleDrivers`) serves Azahar too. Azahar loads from `files/gpu_driver_3ds/` (the meta.json there
names the library), so a driver picked for 3DS in the app's GPU driver page is hard-linked there (a copy when a link cannot be made) at the `:n3ds`
process's start. A driver installed in Azahar's own screen keeps working and stays until the player picks again in the app.

liblinkernsbypass's libdl-named symbols are hidden in `libhook_impl_3ds.so`, as in `dm/third_party/libadrenotools` (`LINKERNSBYPASS_HIDDEN`, commit 0565cfed0): exported, they made
every custom driver crash in the Switch engine on Android 11 (GitHub #1). Not tried with this console there yet, so the app still does not offer to share a driver with it below Android 13.

## Report this game in the in-game menu

Not in the patch: the app adds the item (`dev.nxnative.android.EmuMenus`, in the `:n3ds` process) to the `in_game_menu` NavigationView, before
Close game (`menu_exit`, taken out and added again after it), with its own click listener. After a new Azahar version, check that `in_game_menu`,
`menu_exit`, `text_game_title` (the menu's header) and `ic_chat` still exist.

## On a handheld with two screens

Azahar shows the touch screen on the second display by itself. The app (`dev.nxnative.android.EmuScreens`, in the `:n3ds` process) tells it which display and, while the
player has chosen no layout, sets the main screen's to the top screen alone (`N3dsLayout`). After a new Azahar version, check `EmulationActivity.secondaryDisplayManager`
(`preferredDisplayId`, `onDisplayChanged`, `pres`), `CitraSettings`, `SettingsFile.saveSetting`, `IntSetting.SCREEN_LAYOUT` and `SECONDARY_DISPLAY_LAYOUT`.
Azahar opens its window in `onCreate`, while the page before the game may still have one there; Android 17 refuses the second one and Azahar keeps the display on its refused list
(`rejectedDisplays`), so `EmuScreens` asks again through `SecondaryDisplay.onDisplayChanged` and looks at its private `pres` (check both after a new version).
