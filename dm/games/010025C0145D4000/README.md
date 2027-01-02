# GUNDAM BREAKER 4

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1613](https://github.com/igawa6/peanuts-native/pull/1613) (d8b11bae, by stiben7; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal, Turnip T30: boots and plays.
>
> - Only the base game v0 is accepted, with no update.

Base game (`v0`; the display version is not known: a dump has no control data), SDK 12. **Unreal Engine** on **NVN** (`GB4/Content/Paks/pakchunk0-Switch.pak`). Modules `main`, `subsdk0` and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 1 device model** (Adreno 830), app 2.0.8 to 2.1.2. The longest run is of 18 minutes. #6095, #7276.
- **Problems: 1 report**: 1 of wrong graphics. 1 device model sent only problems.

## Status

- **Current:** boots and plays on an Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13) on the Mesa Turnip driver (T30, driver ID 18). The tester reports it runs well. A fresh run on 2026-12-03 reached the game's language menu with no `CRASH` and no `[RED]` line, at 30.0 fps with the profile as it was and 60.1 fps (frame time p50 16.7 ms) with `fps_target 60`; about 1.8 GB of memory.
- **Frame rate:** the game sets present interval 2, which is 30 fps. The host finds the Unreal console variables `t.MaxFPS` and `rhi.SyncInterval` in this build, and `fps_target 60` makes it write 60 and interval 1 (the log says `Unreal rhi.SyncInterval ... 2 → 1 vsyncs`). This is the general mechanism of the other Unreal profiles, not a patch. 30 fps stays a choice.
- **Not tested:** the speed of the game's logic at 60 (only the language menu was timed in the last run; a game that counts frames would run fast), the system GPU driver, a Mac or iOS run, DLC (the game sees none).

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v0` | not known | `0ff5cf27929e07f9f7e2512241010081` |

## Shaders

15,950 shaders (11,724 pixel, 3,054 vertex, 1,112 compute, 60 geometry) from the pak's shader code archives (`ShaderArchive-Global-` and `ShaderArchive-`, `shader_groups`). The tables were not rebuilt from a clean checkout for this note (marked open).

## Memory

An Unreal title: `nninitStartup` reserves a 62 GB address region and its allocator takes 37 GB of it, so the profile keeps a 64 GB alias region and the rewriter cuts the allocator. The NPDM declares 80 MB of system resource (`sys_resource 0x5000000`).

## Open

- The logic's speed at 60 fps in play, beyond the language menu.
- The shader tables were not rebuilt from a clean checkout for this note.
- One build, one driver, one phone.
