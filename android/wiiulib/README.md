# Wii U (Cemu) inside 3decker-NX

3decker-NX runs Wii U games with **Cemu's Android port** (SSimco/Cemu, MPL-2.0, tag `0.5`; github.com/SSimco/Cemu), built as an Android library and
put in every APK (standard, Legacy and Mali; Cemu needs Android 11, so on Android 10 Legacy and Mali offer no Wii U). Home's **Wii U** button opens Cemu's own game list (`WiiU.java`). Decrypted games (Loadiine folders with `code`, `content`,
`meta`; `.wua`; `.wuhb`) need no keys; encrypted ones (`.wud`, `.wux`) need the user's own `keys.txt` in Cemu's folder.

## How it stays apart

| What | 3decker-NX | Cemu |
|---|---|---|
| Java/Kotlin package | `dev.nxnative.android`, `dev.peanuts.*` | `info.cemu.cemu` (unchanged, so its JNI names stay) |
| Process | the app's, `:game`, `:pack`, … | `:wiiu` (its menus) and `:wiiu_emu` (the game, as upstream's `:EmulationProcess`) |
| Start | `NxApp` | `ThreeDeckerInit` and `ThreeDeckerInitEmu`, a provider in each of its processes, call `CemuApplication.init` (no Application of its own) |
| Native libraries | `libhook_impl.so`, `libmain_hook.so`, … | `libCemuAndroid.so`, `libc++_shared.so`, `lib*hook*_wiiu.so` |
| Resources | its own | Cemu's; the 13 names the app or Dolphin also had are `wiiu_*` on Cemu's side |
| Folders | the app's | `cemu/` in the app's external folder (settings, saves, graphic packs, shader caches) |
| Documents provider | — | `<package>.wiiuprovider` |

## Making `cemu-wiiu.aar`

`cemu-wiiu.aar` is built, not kept in the repository (`.gitignore`):

1. Cemu's Android port at tag `0.5` with its submodules, and `cemu-0.5-3decker.patch` (this folder) applied, the part under
   `dependencies/libadrenotools` inside that submodule.
   Then `cemu-0.5-fixes.patch` (this folder) on top of it: see [Later fixes from Cemu](#later-fixes-from-cemu).
   Last, every patch of `fixes-217/` in the order of its number: see [Fixes from Cemu's other ports](#fixes-from-cemus-other-ports). Not those of `trials/`.
   And then the one of `fixes-219/` (same section). `next/` is not for this build: see [The newer Cemu](#the-newer-cemu-not-built-yet).
2. Its build needs JDK 17 or newer, Android SDK 36, NDK 29.0.14206865 and CMake 3.25 or newer. Its native libraries come from vcpkg, which also builds
   a few tools for the computer it runs on: on Windows without Visual Studio, put a MinGW-w64 GCC on `PATH` and set
   `VCPKG_DEFAULT_HOST_TRIPLET=x64-mingw-static`. That GCC may be llvm-mingw's; if it brings no `pkg-config`, set `PKG_CONFIG` to the one vcpkg downloads
   (`<vcpkg downloads>/tools/msys2/*/mingw64/bin/pkg-config.exe`): the configure stops at `Could NOT find PkgConfig` without one. From `src/android`: `gradlew :app:assembleRelease` (the first build takes long: vcpkg compiles
   boost, glslang, curl, OpenSSL and the rest).
3. OpenSSL keeps the compiler's whole command line in the library, so the AAR says in whose home folder it was built. Take that out as the last step:
   `python tools/release/neutral_paths.py src/android/app/build/outputs/aar/app-release.aar android/wiiulib/cemu-wiiu.aar` (same length, nothing else
   changes). `release.ps1` stops on an APK that still has it.

Then build 3decker-NX as always: `android/app/build.gradle` adds the AAR and its libraries to each flavor's APK when the file is there.

## What the patch changes in Cemu

- `src/android/app/build.gradle.kts`: a library (`com.android.library`, added to `gradle/libs.versions.toml`), no application ID, version, signing
  or code shrinking; `BuildConfig.VERSION_NAME` kept as a field.
- `AndroidManifest.xml` (main and release): no `<application>` attributes (the activities name `Theme.Cemu`); the components in `:wiiu`,
  `EmulationActivity` in `:wiiu_emu`; no launcher or file-open intent filters; the documents provider is `${applicationId}.wiiuprovider`; the
  `ThreeDeckerInit` and `ThreeDeckerInitEmu` providers.
- `vcpkg.json`: `hidapi` only off Android (the Android build has `ENABLE_HIDAPI=OFF`; on a Windows computer its configure wants pkg-config).
- `CemuApplication.kt`: `init(Application)` in place of an `Application`; `ThreeDeckerInit.kt` calls it.
- `ContextExtensions.kt`, `GraphicPacksViewModel.kt`: Cemu's folder is `cemu/` in the app's.
- `DocumentsProvider.kt`, `EmulationActivity.kt`: no `BuildConfig.APPLICATION_ID` (a library has none).
- `GamesListScreen.kt`: an Add games folder button on the games list (its toolbar, and in the middle while no folder is set), so a folder
  is added without going to Settings › General › Game paths.
- `EmulationScreen.kt`, `EmulationActivity.kt`, `MainActivity.kt`: the side menu's **Report this game**, above Exit, starts 3decker-NX's
  `dev.nxnative.android.EmuReportActivity` by name with `console=wiiu` and the game's name (extra `tdx_name`, put by Cemu's list and by the app's
  All consoles). Its Spanish and Portuguese rows are in `assets/translations`.
- `libadrenotools`: its four hook libraries are built and loaded as `*_wiiu`.
- H264 video decoder (`src/Cafe/OS/libs/h264_avc`, `dependencies/ih264d`): upstream Cemu's H264 fixes made after 0.5 (a39e99ec, 359f1d9b, 0e1c927d, a53cf0ec, 02b5f211, 8e4eb1e5) and its ARM colour fix (65a37336). Without them Mario Party 10 crashed at the start of every minigame (its instruction video overwrote the game's memory; cemu-project/Cemu#1470), and the minigame titles lost letters.
- CPU and memory fixes from upstream (3a1d2573, 10ba5585, 8cf39971, 9a5b3301, daacdda0), NaN-safe 32-bit `fctiwz`, a longer crash log, and a debug-only `norec.txt` in Cemu's folder that keeps listed guest address ranges interpreted (nothing happens without the file).
- The pad window on a screen of its own (`LatteRenderTarget.cpp`, `RendererOuputShader.cpp`, `VPADController.cpp`, `NativeInput.cpp`, `NativeEmulation.cpp`/`.kt`): with
  `NativeEmulation.setPadOnOwnScreen(true)`, Replace TV with PAD gives the pad window the TV's picture in place of the GamePad's on both, and a touch on that picture is none. Each
  window keeps its own picture's size, so a graphic pack that widens only the TV's picture does not move the GamePad's touch. `getPadImageArea()` says where the pad window's picture is.
- Resources: `ic_add`, `ic_build`, `ic_close`, `ic_delete`, `ic_refresh`, `ic_save`, `ic_search`, `ic_settings`, `ic_launcher`, `ic_launcher_round`,
  `app_name`, `backup_rules` and `data_extraction_rules` are `wiiu_*`. The patch deletes the originals.

## Later fixes from Cemu

`cemu-0.5-fixes.patch` holds six fixes of cemu-project/Cemu (MPL-2.0), made after 0.5:

- `feb7c7b07` (Exzap): while a pipeline is still compiling in the background, the rest of that draw sequence is skipped instead of drawn with no pipeline.
  0.5 has one draw function for the first and the following draws, so the one line covers upstream's two.
- `d1ca2e987` (Crementif): the recompiler's function scan no longer reads unmapped memory.
- `5a0430b75` (Exzap): an invalid geometry copy shader is an error of that shader, not a crash. Placed by hand in the geometry function (`git apply`
  of upstream's own diff puts half of it in the pixel one).
- `922f61793c` (Exzap): a recompiled function is tracked in every piece of code it covers, not only the piece its start lies in. Code a game wrote over in another piece kept
  running as it was: upstream names crashes in Mario Party 10 and Wii U Party. Ported by hand: 0.5's invalidation puts back the whole range in the tables where upstream's puts
  back the function's own entries, and a piece can lie where no code was loaded, where the tables have no memory. `PPCRecompiler_invalidateTableRange` skips those
  (marked `3DECKER-NX`).
- `934329f93a` (Crementif): an empty GX2 command buffer too small for the next command is replaced by a bigger one. It was compared with the whole pool's size, so the command was written past its end.
- `f38c013b18` (Crementif): the alarm list is not read once its last alarm has fired.

Not brought: `278500f55` and `aa5032cc2` (ARM64 `stfs` truncation). They need the single-precision FTZ store mode and the store optimisation pass, which 0.5
does not have. `0df18ba8cc` (no free in the system heap after the scheduler ended) either: it asks a function 0.5 lacks, and here the heap's lock is free then, so the free works, unless a
thread was stopped while it held it. Only a title that starts another one gets there; leaving a game ends the process.

The AAR has these fixes only once it is built again.

## Fixes from Cemu's other ports

`fixes-217/` holds one patch for each. They come from Fractal (github.com/dfdx047/Fractal) and one from Cemu Plus (github.com/danielcamilo1/cemu-plus), both MPL-2.0 in these files;
each patch's first lines give the commit, its author and what differs here. Each fault was found in 0.5's own source before the fix was taken. None touches where the saves are or how they
are written, apart from `truncate`, which makes a call work that stopped the game.

| Patch | The fault in 0.5 | The fix |
|---|---|---|
| `pipeline-state` | The pipelines made from the cache when a game opens took depth, stencil and clipping from what the GPU had at that moment, not from the cached registers, so they were made again in the game | The registers given are used. The pipelines are made once more after the update |
| `register-edge` | The recompiler dropped the load of a value kept for the next block when the block ends in a jump, and the next block read what was left in the register | The load goes before the jump, as the allocator's other path does |
| `filecache` | When the table of a shader cache grew and its new place overlapped the old one, its own entry was written in the middle of the new table: an entry of up to 4 GB, which was then read whole | The entry goes only with the table. Entries past the end of the file are dropped when it opens. The format is the same: a sound cache is taken whole, and the version of before reads a new one |
| `memory-4gb` | The games' heaps align the host's address, and the 4 GB for the console's memory began at any page: a game that asks for 128 KB alignment could get less | They begin at a multiple of 4 GB. If the phone does not give the 8 GB of addresses that takes (addresses, not memory), as before |
| `truncate` | `FSTruncateFile` stopped the game | The file is cut at the game's position, if it is still the file that is open |
| `atomics64` | A 64-bit atomic at an address that is not a multiple of 8 stopped the game on ARM | Those go through a lock; the others are as they were |
| `fiber-tls` | A console thread can go on in another thread of the phone, and with link-time optimisation it kept using the first one's variables | They are read only in functions that are never inlined, as upstream does for the interpreter's |
| `fetch-mask` | A vertex fetch program of 5 to 8 or 13 to 16 fetches was taken for one of the old format | The count's third bit is out of the comparison |

`fixes-219/` goes after those, with one patch, also from Fractal (`a95f1b41`): `rect-block`. Cemu draws the console's rectangles with a geometry shader of its own, which declared no `gl_PerVertex`
block, so it had the full one (position, point size, clip and cull distances), while the vertex shader before it declares the position alone. The two have to match. Both shaders are as
told in 0.5's source and in the newer Cemu's. That Qualcomm's driver then draws nothing, and that Twilight Princess HD's minimap is black because of it, is what its author says: we have not seen it.
A vertex shader that also writes the point size declares `gl_PointSize` too: with those the blocks still differ, as before.

Not brought:

- `b8d27fdf` (`fsel` copies the second half of the register too). 0.5's interpreter does that and its recompiler does not, but Dolphin, whose console has the same kind of processor, leaves
  that half alone in `fsel`, as both of Cemu's do in `fmr`. So the recompiler is probably the one that is right, and its author only saw the fault become rarer.
- The part of `42a2fbd7` that goes on when Cemu's folders cannot be made: the game would run with no place for its saves, and the player would not know.

`trials/` holds two that are not applied, each to be measured on a phone first:

- `flush-to-zero` (`b385304f`): very small numbers become zero, as the console's own mode and Cemu on a PC do. 0.5 asks for it only when `__arm64__` is defined, and the NDK defines `__aarch64__`. It changes the
  arithmetic of every game. The other two `__arm64__` of that file must stay: they choose how a thread is started.
- `compile-threads` (`9893cf72`): one or two threads make pipelines instead of up to seven. Less work for the processor while a game runs, but what is not ready yet can take longer to show on a
  fast phone. Its author measured it on three devices, none like ours.

The AAR has these only once it is built again.

## The newer Cemu (not built yet)

`next/` holds the source step of a move from 0.5 to Cemu `f1e764ea` (December 2026). Nothing of the app uses it. `python next/make_tree.py <clone of SSimco/Cemu> <new folder>` joins that Cemu
with the Android port, applies the patches and says whether `src/` came out as it should. HamzaDevz's own join (github.com/HamzaDevz/Cemu, `ham/odin3`) was the guide for `00-merge`; nothing of Fractal's
disc keys, shared shader caches or save states is here.

| Patches | What they are |
|---|---|
| `00-merge` | The files of both sides that Git cannot join alone (`merge-files.txt` are taken from Cemu first) |
| `01` to `05` | `cemu-0.5-3decker.patch`, and what `cemu-0.5-fixes.patch` has that this Cemu lacks. The rest of that one is in it already |
| `06-engine-name` | The asset `wiiu-engine.txt`, which starts the copy of the saves (below) |
| `11` to `20` | `fixes-217/01` to `10`, one for one, `loader-names` included. `memory-4gb` also keeps this Cemu's guard space |
| `31-rect-block` | `fixes-219`'s |
| `32-fetch-format` | HamzaDevz's `af6de619`: an unknown format in a shader cache is logged, not a stop. 0.5 had no such stop |
| `33-folder-order` | `7861a335` of LuismaSP89, from WatermelonU's fork: a folder made of a game and its update is listed by name, as on the console (ZombiU) |
| `34-query-sync` | `01ad9fc9`, same author: a game that asks for an occlusion result waits for it. It changes timing: leave it out if a game gets slower |

It builds and links (1 January 2027), but it has not run on a phone yet. On a Windows PC without Visual Studio, CMake needs `-DVCPKG_HOST_TRIPLET=x64-mingw-static`: this Cemu asks for `x64-windows`. WatermelonU's larger changes wait until this base has run on a phone.

**Saves.** From reading both sources, the save folder and its files do not change, nor the format of the shader caches, and `settings.xml` only gains three names that 0.5 ignores. Since none of that is tried,
`WiiUCopy` copies `mlc01/usr/save` and `settings.xml` to `backups/wiiu-before-<engine>/` of the app's storage before an engine with `wiiu-engine.txt` first starts. 0.5 has no such asset, so it does
nothing today. 
**Before any library with `wiiu-engine.txt` goes into the app**, that copy still needs:

1. The player told when it cannot be made, and asked, before Cemu starts. Today Cemu starts all the same and only the log says so; a copy made at a later start would have saves the new engine may
   have changed, under a name that says "before".
2. To be made from the app's own screen, with its progress, before `:wiiu` starts. Today it runs while the process begins: many or large saves could look like a frozen app.
3. A way to see it and put it back. "Backups before updates" lists only its own `.zip` files.

Left to do: build it (the steps above, from the new folder), raise `test_android_wiiu_log.py`'s list (three of its messages are gone in this Cemu), the texts for `cemu.po` (none is new), and compare both
engines on a phone: the same scenes, a save of 0.5 opened, saved and opened again in both, and a `settings.xml` written by the new one read by 0.5.

## GPU drivers

The app's one driver store (`files/gpu_drivers/`, `ConsoleDrivers`) serves Cemu too. Cemu takes a folder path (`settings.xml`'s `custom_driver_path`)
and copies the library itself, so a driver picked for Wii U in the app's GPU driver page is given as the store's folder, at the start of `:wiiu` and
`:wiiu_emu`. Its `customDrivers/` folder is taken into the store once and left in place (its own screen and game profiles may name it).

`fixes-217`'s `loader-names` (ours) hides the five names of liblinkernsbypass that are also libdl's, in `libhook_impl_wiiu.so` and `libCemuAndroid.so`, as the Switch engine's copy and the
3DS library have them: exported there, they made every custom driver crash on Android 11 (GitHub #1). Nobody has told of it with Wii U, and it is not tried on a phone with Android 11.
After a build, `NX_WIIU_AAR=<the AAR> python dm/tools/tests/test_android_wiiu_fixes_217.py` looks for them in its libraries.

## Spanish and Portuguese

Cemu's Android screens translate their texts with gettext (`tr("…")`, `common/ui/localization/Translation.kt`): a language is offered in Cemu's
**General settings › Language** when the APK has `assets/translations/<code>/cemu.po`. Upstream ships none, so `assets/translations/es/cemu.po` and
`assets/translations/pt/cemu.po` here hold the 391 texts of tag `0.5` translated; the app build adds this `assets` folder when the AAR is there, so
the AAR itself does not change. Cemu's `tr` formats with Java's `MessageFormat`: a translation keeps the `{0}` placeholders and has no apostrophe.
`fixes-217`'s `phone-language` (ours): a new install starts in the phone's language when there is a translation for it, else in English. `appSettings.json` keeps its format: `GuiSettings`
never wrote English (it is its default), so a file with no language may be a player who chose it, and stays in English. With no file yet the language is empty, which means the phone's.
After a new Cemu version, extract the `tr("…")` and `trNoop("…")` texts again and translate the new ones.

## The GamePad on a handheld's second screen

The app shows it (`dev.nxnative.android.WiiUPad`, in the `:wiiu_emu` process; off by default): a window on the other display with a surface that gets Cemu's own
`EmulationViewModel.padHolderCallback`, the one its **Show PAD** uses, and touches given to `NativeInput.onTouchDown/Move/Up(x, y, isTV = false)` by the app's own rules
(`PadTouch`: Cemu's `CanvasOnTouchListener` loses quick taps and cancelled ones). A finger that goes down on the black bars is none (`PadArea`).
The window follows a screen that is connected or taken away; with Settings › TV and monitors › Play on the TV it goes to the TV and Replace TV with PAD is turned on for it. With an AAR older than
`setPadOnOwnScreen` the second screen works as before: no TV, and Replace TV with PAD shows the GamePad on both screens. Cemu passes a touch on only when a controller's type is Wii U GamePad (`getControllersCount`). After a new Cemu version, check those, `isEmulationInitialized`,
`emulationError`, `sideMenuState`/`updateSideMenuState` and `SideMenuState`'s four fields.
