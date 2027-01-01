# The Switch 2 side (Asterwake) inside 3decker-NX

3decker-NX runs Switch 1 games with its own engine and Switch 2 games with Asterwake's (GPL-3.0, github.com/Link-248/asterwake,
version 2.0.1 at 930afcfbb, its source in `s2/`). Home's **Switch 2** button opens Asterwake's launcher, which runs inside the same app.

`s2/README.md` is Asterwake's own README as tagged v1.3.4. The source came in as 1.3.4 (import commit 13585b3a0) and moved to 2.0.1 by a three-way
merge per file: upstream's 1.3.4, upstream's 2.0.1 and this repository's copy.

Kept as this repository has them, not upstream's 2.0.1:

- the launcher's Java (upstream's new look, its foreground service permission and its fetched names and pictures are not here);
- `dm/host/hle_fs.c` and how saves are stored;
- the shader parts made before play (`DM_VK_PARTS`): the engine has them, off unless Advanced turns them on;
- games of 32-bit code: the engine's source is here, the launcher does not start them.

## How the two stay apart

| What | Switch 1 (3decker-NX) | Switch 2 (Asterwake) |
|---|---|---|
| Java package | `dev.nxnative.android`, `dev.peanuts.*` | `dev.nxnative.android.s2` |
| JNI symbols | `Java_dev_nxnative_android_*` | `Java_dev_nxnative_android_s2_*` |
| Libraries of the same name | `libnxadreno.so`, `libunoodle.so`, … | `libnxadreno_s2.so`, `libunoodle_s2.so`, `libnxpack_s2.so`, `libdmsh_xlate_s2.so`, `libSPIRV-Tools-shared_s2.so`, `libcra_s2.so`, `libzbicdec_s2.so`, `libhook_impl_s2.so`, `libmain_hook_s2.so` |
| Shared library | `libpython3.14.so` (the same file in both) | |
| Processes | `:game`, `:pack`, … | `:game_s2`, `:pack_s2`, … |
| Resources, assets, settings | their own | `s2_` names, `assets/s2/`, `s2_` settings files |
| Folders (packs, saves, keys, temp) | the app's folders | an `s2/` folder in each |
| GPU drivers | `files/gpu_drivers/`, the app's one store (`ConsoleDrivers`) | the same store (`import_s2.py` points its `GpuDriver.root` there; its unfinished installs are `.s2installing` / `.s2replaced-`); an older `files/s2/gpu_drivers/` is moved in once |

## Making the module

`src/` is generated, not kept in the repository:

1. Build Asterwake's app from `s2/android/app` (Rust's cargo with the `aarch64-linux-android` target, Git on the path):
   `gradlew apk -PnxPlay=true -PnxPackStage=<Asterwake's stage>` (the stage: the `lib/` and `assets/pack/python.zip` of its release APK).
   The stage must be of 2.0.1: `libdmsh_xlate.so` built from this `s2/dm/third_party/ryujinx` and `libSPIRV-Tools-shared.so` with the two patches in
   `s2/dm/gfx/tools/dmsh_xlate_android`. `nxPackXlateCheck` refuses an older translator.
   `libnxaes.so` is of `s2/dm/gfx/tools/aes_ecb.c` as it is here too: an older one has no `nx_shader_count`, and nothing refuses it: the search for an Unreal game's
   shaders then takes the slow way, about 100 times slower in that step.
2. Build `libnxpack_s2.so` from `s2/android/ondevice/dm_pack.c` with the NDK's clang and Python 3.14's Android headers:
   `clang --target=aarch64-linux-android31 -shared -fPIC -O2 -I<python>/include/python3.14 -o libnxpack_s2.so dm_pack.c <python>/lib/libpython3.14.so -Wl,-z,max-page-size=16384 -Wl,-soname,libnxpack_s2.so`
3. `python import_s2.py s2 <its out/nxnative-android-play.apk> <its build/generated/source/buildConfig/release/dev/nxnative/android/BuildConfig.java> libnxpack_s2.so android/s2lib/src/main`

Then build 3decker-NX as always: `settings.gradle` includes the module when `src/main/AndroidManifest.xml` is there.

## Changes made to Asterwake's source in `s2/`

- **One host for every game** (1.6.1): Asterwake builds a `libnxhost_<title ID>.so` per game with its profile compiled in (about 5.4 MB each, 35 games). Here every
  game runs on `libnxhost_generic.so`, which reads what that game's own host would have compiled in from `assets/s2/hostprofile/<title ID>/` at launch:
  `profile.tsv` (every `#define` of the game's `game_profile.h`, written by `dm/games/game.py hostprofile`) and the profile's `shader_edits*.bin`,
  `vk_prewarm.bin` and `vk_known.tsv`'s list. `dm/host/game_rt.c` loads them (`Native.load` → `configureNamed`), and the host's code reads the same `DM_GAME_*` names
  as fields of `dm_rt` (`dm/host/game_rt.h`; tables through `DM_ROWS`, `dm/host/game_rows.h`). `dm/tools/tests/test_s2_generic_host.py` (repository root)
  checks, for every game, that the loaded values equal the named header's constants. `nxNamedHosts` in `s2/android/app/gradle.properties` keeps a host of its own
  for a game that needs one (none today); `BuildConfig.NX_NAMED_HOSTS` tells `Native.load`.

- JNI names and `FindClass` paths: `dev/nxnative/android/` → `dev/nxnative/android/s2/`.
- `libnxadreno`, `libhook_impl`, `libmain_hook` and `libunoodle` are built as `*_s2` (end of `android/app/src/main/cpp/CMakeLists.txt`),
  and loaded by those names (`dm/gfx/vk_android/vka_driver.c`, `dm/third_party/libadrenotools/src/driver.cpp`, `src/hook/hook_impl.cpp`).
- **`IR3_SHADER_DEBUG=unroll2`** (`ir3-unroll2.patch`, off by default): Turnip runs two passes of a short counted loop as one block, so one fills the waits of the other;
  `unroll4` (`ir3-unroll4.patch`) runs four, where the count allows it.
  Before a game's profile turns on `unroll4`, check its changed shaders for the wave count as well as for spills.
  What it gains: `peanuts-docs/reference/shaders.md`, "Short sampling loops leave the GPU waiting on Turnip".
- Its Switch 1 profiles (`dm/games/01*`), its docs (but the two tables its build reads) and its images are left out.
- Profiles shipped without shader tables (nxnative's newer ones, as Cherry Native carries them): Prepare's full split makes the tables and the app's
  unpacked copy of the profile takes them as its own (`ShaderLibs.adoptSplitTables`, called from `PackService.splitMatchesProfile`; after Cherry Native 349/350).
- **`IR3_SHADER_DEBUG=brev`** (`ir3-brev.patch`, off by default): Turnip turns a bit reversal written out as shifts and masks into the GPU's own instruction.
  What it gains: `peanuts-docs/reference/shaders.md`, "Bit reversals written out as shifts cost 21 instructions on Turnip".
- **Drivers tried** (2.0.4): `GameActivity.start` gives the app each play session's driver through `S2Hooks.played` (`SessionStats.started`, kept on the phone in
  `files/perf/<title ID>.drivers`), so a Switch 2 report says how many were tried with the game, never which. A module made before it leaves the count out.
- **Automatic save backups** (2.0.5): `AutoBackup` backs up the save of the Switch 2 game played last when Home shows again, by the app's own rules (its `AutoBackup`):
  the same folders, the newest five, the same texts, and the app's one switch through `S2Hooks.autoBackup`. A start that meets an automatic backup stops it (`SaveStore.Stop`)
  and takes the save at once (`SaveLockWait`), as the app's own does; the backup is made after the next session. A restore, an import and a backup the player asked for are waited for.
- **The panel's 60 Hz mode** (after 2.0.8): a game whose profile says `display_slow on` (or a run with `DM_DISPLAY_SLOW=1`) gets it: at once when a cap or a frame limit holds
  it at 30 fps, else while it holds a steady 60, 30, 20 or 15 fps. `SteadyDisplay` passes the host's status on through `S2Hooks.runningDisplay`; the rule is the app's own for
  Switch 1 games (`RunningDisplayMode.switch2`), so the module has no copy of it. No other game's window gets a request.
- **A version the profile does not list** (after 2.0.4; after Asterwake c77d0fd6d, e18edf516, 6cb05e982 and 9c38db2eb, by Link-248): Prepare's question
  "Untested version" leads to a game without a profile (`DumpLayout.findUnlisted`, `Profile.accept`), where Try anyway prepared it with the listed version's
  shader tables and Play refused it. Asterwake turns the whole title with one marker; here the yes is kept per dump and build in the registry
  (`<title ID>/unlisted-<dump>`, `<build key>/unlisted`) and each pack says which host it is for (`Pack.host`), so a listed version keeps its profile, its pack
  (`packs/<title ID>`) and its card beside the other (`packs/<title ID>-<build key>`). A dump that holds a listed version is that version. Nothing of the profile
  reaches an unlisted one: the rewrite reads only the shared fingerprint patches (`pack_android.py shared_patches_only`), `Native.load` hands no host data and
  `Profile.fpsPlan` gives no plan. Saves are one per title ID for every version, as before; one
  that is there is copied before an unlisted version's first Play (`VersionSave`, `SaveUi.copyFirst`: Back up saves' own copy and place). Tests: `GameListJvmTest.unlistedVersion`, `test_android_discovery.py`.
- **The app's game folders** (2.1.8, issue #139): the app's one library scan hands the Switch 2 games it found to `FoundGames.take` (through `S2.found`), which gives
  each game with a profile a card, as Add game gives a picked folder's games. A file is opened once (`FoundList`), nothing is prepared or imported, and a game the
  player removed stays removed (`Game.remove`, `removed_ids` in the list's settings file). Files to import are offered by Add game. `S2Hooks.gameFolders` opens the
  app's folders. An older module has neither: the files stay under "files not shown". Tests: `test_android_switch2_folder.py`, `test_switch2_waiting.py`.
- **Settings search** (2.0.1): `SettingsFind` finds a row of a game's page or of Settings by its views (every `Ui.Setting` tags its own). What matches is
  the app's `dev.peanuts.ui.SettingsSearch`, given through `S2Hooks.search` (`S2.look`), so the module has no copy of it; without the hook there is no search
  button. `Tx` remembers which resource a text came from, so a row is found by its English name too: a row's title is asked for with `Tx.s`, not `getString`.
