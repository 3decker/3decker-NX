# LEGO MARVEL Super Heroes 2 (`01007690040A0000`)

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #2358](https://github.com/igawa6/peanuts-native/pull/2358) (10fddcb8, by kikamitrsh22; GPL-3.0-or-later). **Players' reports are mixed (7 that it works, 7 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin3 (Snapdragon 8 Elite), Turnip Gen8 V39: 18 minutes in three runs, up to the start of the first level, 30 fps and 60 with the frame limit.
>
> - Only the update 1.0.7 (`v458752`) is accepted.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update 1.0.7 (v458752) over the base game 1.0.0 (v0), SDK 4.4.0. TT Games' own engine (Nu2: DAT archives, NuUbershader), the engine of [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md) and [LEGO CITY UNDERCOVER](../010085500130A000/README.md#for-the-next-tt-games-title), on NVN. Modules `main`, `subsdk0` (GLSLC, NVN's run-time GLSL compiler), `subsdk1` (NintendoSDK_movie) and `sdk`.

## What players report (3decker-NX)

Counted on 2027-01-01, all with update 1.0.7 but #7565. **None of these runs is ours.**

**It works: 7 reports from 5 phone models**, all Adreno with Turnip. None is of 2.1.3 or 2.1.4, and none is on Mali.

| Report | App | GPU | Minutes | Average fps | The player says |
|---|---|---|---:|---:|---|
| #3318 | 1.9.5 | Adreno 640 | 2 | 29.5 (cap 30) | - |
| #3586 | 2.0.0 | Adreno 830 | 2 | 41.8 | not steady |
| #3831 | 2.0.0 | Adreno 750 | 37 | 21.7 | - |
| #5796 | 2.0.0 | Adreno 619 | 50 | 22.9 (cap 30) | flickers now and then |
| #3658 | 2.0.2 | Adreno 640 | 4 | 41.3 | - |
| #7117 | 2.1.2 | Adreno 810 | 2 | 29.6 | - |
| #7286 | 2.1.2 | Adreno 810 | 3 | 29.4 (cap 30) | - |

**It does not: 7 reports.** Only #7565 is of 2.1.3 or later; whether the others still happen is not known.

- **#3813 (2.0.0, Mali-G720, Arm's driver), sent as a crash: open.** The log shows no crash. The game runs at 60 frames a second and draws 22 things with a single pipeline, from frame 3,900 to 5,000 at least: a screen that does not move on, with no sound. No DLC, and a new save, where the other five logs of these problems have an old one: the game may be waiting for a button at its first start, or be stuck there. Not known which.
- **#5532 (2.0.6, Mali-G615, PanVK), sent as a crash: no crash in the log.** The player stopped it ("stopped by the user") 99 s in, while it loaded at 19 fps.
- **#4245 (2.0.3, Mali-G710, Arm's driver), objects or characters missing: two possible causes, neither confirmed.** The game had 3 of its DLC (3, 5 and 6), and the app read no DLC shaders before 2.0.6 ([Prepared on the PC](#prepared-on-the-pc-with-the-10-dlc)): what uses them could not be drawn. If that was it, adding the game again with a later version is enough. Also, by frame 3,300 the log counts 7,163 draws skipped while their pipelines were made in the background, 17 s of work in all and up to 5 s of wait for one. Settings › Background pipelines off draws them at the cost of pauses.
- **#5808 (2.0.8, Mali-G57, a community driver), wrong colours: open.** The log has no error line for it. The phone is hot (thermal 3) and takes up to 1.4 s a frame.
- **#5484 (2.0.4, Mali-G615, PanVK), slow: the GPU.** About 27 fps with the GPU busy 28 to 33 ms a frame.
- **#5722 (2.0.8, Adreno 810), "locked at 30": not locked.** The log shows 37 to 42 fps with the GPU busy 18 to 22 ms a frame and the phone hot (thermal 3).
- **#7565 (2.1.3, Adreno 825), Prepare never ends: the update was not added.** From 1.0.0 alone 4,487 of the 14,148 shaders are missing, so the app searches all the files again.

### Prepared on the PC, with the 10 DLC

2027-01-01, the app's own tools on a PC, from 1.0.0 with the update 1.0.7 and its 10 DLC. **Not run on a phone.**

- The game and the update: all 14,148 shaders of the table are found, none missing, and the tables are the profile's byte for byte. 18,326 modules, every one valid for `spirv-val`.
- The 10 DLC (`01007690040A1001` to `01007690040A100A`) are all taken. They hold **1,233 shaders that the table does not list** (1,078 pixel, 155 vertex), some in each DLC. The app finds them while it prepares the game (`DM_SPLIT_ADDONS`, since 2.0.6) and uses the longer list: 15,381 shaders, 19,959 modules, every one valid.
- So a game prepared before 2.0.6, or before its DLC were added, lacks those shaders: add it again with all its files.

## Status

Plays on Android on Turnip: boot, the title, the menus and the start of the first level, with no crash, in three runs of about 3, 8 and 7 minutes (2026-12-08). Nothing drew wrong. The profile is the survey's guess (`dm/games/profile_guess.py`) plus the frame rate keys; the shader tables are the split's.

- At 30 (Game owned, the game's own present interval 2): frame time p50 33.0 ms, p95 33.1-33.2 ms over 21 windows of 300 frames; the slowest frame 403 ms, at a load.
- At a cap of 60 (Game settings, frame limit; `fps_limit_present`): 60.6 fps presented, frame time p50 16.50 ms, p95 16.55-16.57 ms, max 16.6 ms in play over 88 windows of 300 frames (about 7 minutes); the slowest frame 446 ms, at a load. GPU busy p50 about 12.5 ms in the level. The game's speed looked normal in play at 60; a timed comparison (10 game seconds against 10 s) was not made.
- Memory: footprint at most 2,892 MiB.

## Tested on

- AYN Odin3: Snapdragon 8 Elite (CQ8725S, Adreno 830), 16 GB, Android 15.
- Driver: Turnip Gen8 V39 (Mesa 27.0.0-devel, git-2648b2059f, Vulkan 1.4.367), picked in the launcher. The system driver was not run.
- The Peanuts test app (`dev.nxnative.android.peanutstest`), host builds `663e598b` (0.1.11) and `db30d45f` (`dev`), pack built on Windows from the `.nup` of 1.0.7.
- Played: boot, title, menus, a new save, the start of the first level.

## Builds

| Module | Build ID |
|---|---|
| `main` | `794534b11cf3be40a1bf048a62200a89` |
| `subsdk0` (GLSLC) | `3758eb95355911f578cd54846e006a5a` |
| `subsdk1` (movie) | `b9f54e24ea38aa8a4971f3ca35d60955` |
| `sdk` | `9de92bad67c4150268943ab4843ace65` |

The app builds 1.0.7 only (`android_builds v458752`).

## Files and shaders

- RomFS: `GAME.DAT`, `GAME0.DAT` to `GAME4.DAT` and the update's `PATCH.DAT` (24.5 GiB in the `.nup` with the update); no loose files.
- The DAT index is version -12, which `ttdat.py` reads like -11 ([BNSH files in TT Games' DAT archives](../../../peanuts-docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives)). The shaders are single-stage BNSH files in the `.nnx_shaders` resources.
- `shader_split.py` on the update's RomFS and `main`, `J=8`: 14,148 shaders (pixel 11,539, vertex 2,609), 13,719 from the DATs and 429 from `main`'s GLSLC outputs; no variation pairs, no `[RED]` line. The Android library: 18,326 modules, every one valid for `spirv-val`, 79.7 MB.
- `shader_files.tsv` lists the 6 of the 7 archives that hold shaders. On Windows (8 threads) the full split took 83 s and the targeted split (`DM_SPLIT_TARGETED=1`) 82 s, with tables identical byte for byte.
- As in the other Nu2 games, the engine can compile a shader its caches lack at run time through `subsdk0`'s GLSLC; such a key would be missing from the shader map. None was reported in these runs.

## Frame rate

The game presents at 30 (present interval 2). Its engine is the Nu2 `GameFramework` of LEGO MARVEL Super Heroes and LEGO CITY UNDERCOVER, which step by measured frame time, so the profile offers the launcher's frame limit as experimental: `fps_limit_present 1` with `fps_limit_max 120`. The game starts Game owned (30) until the player picks a rate. Measured numbers are under Status.

## Memory

The survey's guess: `main` sets a heap of at most the pool − 64 MB (`mem_reserve 0x100000000`, `app_pool 0xCD500000`); the NPDM declares no system resource (`sys_resource 0x0`). No heap check was run (the PC has no Mac host); the runs peaked at a 2,892 MiB footprint.

## Open

- The system driver was not run; only Turnip Gen8 V39.
- Game speed away from 30 not timed (it looked normal at 60); caps of 90 and 120 not measured.
- Memory rows are the survey's guess, not measured with a heap check.
- `[RED]` lines seen, not looked into: `vk: shader … binding … texture ID … has no view of shape …: it reads as unbound` (8 in the 7-minute run) and `vk: buffer → texture copy source … is not in placed guest RAM` (1 to 5 a run, as on [LEGO MARVEL Super Heroes](../01006F600FFC8000/README.md#open)). Nothing looked wrong on screen.
- Only the start of the first level was played: later levels, the open-world hub and two players were not.
- The base game alone (1.0.0) and other updates are not supported.
- No dual-screen companion.

## Found on this game

- [BNSH files in TT Games' DAT archives](../../../peanuts-docs/reference/shaders.md#bnsh-files-in-tt-games-dat-archives): the DAT index version -12, which the split did not read (only `main`'s 429 shaders were found until `ttdat.py` took it).
