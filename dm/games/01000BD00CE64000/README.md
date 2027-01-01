# Vampyr (`01000BD00CE64000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #660](https://github.com/davdxpx/peanuts-kits/pull/660) (d22eb522, by pwnguino; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: OnePlus CPH2771 (Adreno 829), Turnip Gen8 V41: three sessions, the longest of 30 minutes, 30 fps.
>
> - Only the update 0.4 (`v131072`) is accepted.
> - Loading can stop the picture for a few seconds, and 60 fps makes the phone very hot.

Update 0.4 (v131072) over the base game, SDK 8.2.0, NVN. Modules `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. Made on the owner's own PC (Linux) from their own dump.

## App requirement

**3decker-NX:** this app reads version 3 paks since it has this profile (`test_uepak_v7.py`); the rest of this section is about its author's app.

**Needs an app that reads version 3 Unreal paks.** All 40 paks are version 3. The Rust reader of `core-v2` reads them (`crates/archives/src/uepak.rs`; played with the test release `core-0.1.7`). The Python reader of 0.2.3 (`dm/gfx/tools/uepak.py`) starts at version 4, so a build there finds no shaders. No feature name for this exists yet in the app's `FEATURES` or in `catalog/features.tsv`; until one does, `kit.toml` cannot name it.

## Status

**Playable (2026-12-31).** Three sessions, 10, 6 and 30 minutes with menus and cutscenes, without a crash. The player was in control for at least 20 minutes of the last one, by their estimate, and saw no fault in the picture, cutscenes included.

- Device: OnePlus CPH2771 (SM8845, Adreno 829, 12 GB, Android 17), Turnip Gen8 V41 (Mesa 27.0.0-devel git-da3f9ea9b1), app 0.3.0.7-core.1.7.
- Settings of the last session: 1x resolution, the game's own 30 fps, no frame generation, Background pipelines on.
- Last session, test kit 0.1.1 (56,100 frames): 342 five-second windows with a 3D scene, median 30.2 game frames a second, none under 28; 4.8 W on average in them, 7.2 W at most; Android thermal status 0 throughout; footprint peak 2,227 MiB; 21 save commits; no failed pipeline; one `[RED]` line, the virtual pool aliasing that is not yet on Android.
- First session, test kit 0.1.0, at the launcher's default of 60 fps: about 60 fps, 8 to 13 W in play, hottest sensor 103.8 C after 10 minutes.

Test kit 0.1.1 has the same settings and shaders as 1.0.0.

## Known problems

- **Pauses while loading**: up to 2.9 seconds, near the start of the game.

## Frame rate

The game sets Unreal's `rhi.SyncInterval` to 2, 30 fps. The host finds the variable by name, so 60 works too. `fps_target 30` makes the game's own rate the default, for the heat above.

## Files

46 RomFS files, 7.08 GB: 40 Unreal paks (version 3, Zlib blocks) under `AVGame/Content/Paks/` and 5 Sofdec movies (`.usm`).

## Shaders

32,476 shaders, all in `ShaderCache.pak`: 669 from Unreal's `GlobalShaderCache-GLSL_SWITCH.bin` and 31,807 from `DNEGlobalShaderResourceCache.bin`, the materials' cache, both as zlib-compressed `LSLG` records.

## Memory

`nninitStartup` reserves a 62 GB address region, as other Unreal games do. The rewriter does not recognise the form of that reservation, so the whole region is asked for; the 64 GB alias region (`mem_alias 0x1000000000`) holds it. The NPDM declares 64 MB of system resource and a 39-bit address space.
