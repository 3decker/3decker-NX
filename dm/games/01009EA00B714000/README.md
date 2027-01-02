<!-- PEANUTS: Peanuts-only provisional profile; Mac and Android bring-up evidence and limits. -->

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1300](https://github.com/igawa6/peanuts-native/pull/1300) (ee00fd08, by arlomonroe; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the updates 2.1 (`v1310720`) and 2.6.1 (`v1572864`) are accepted.

# Horizon Chase Turbo (`01009EA00B714000`)

> **3decker-NX, 2026-12-30:** also takes 2.6.1 (`v1572864`), its build from [Panzarin/peanuts-kits](https://github.com/Panzarin/peanuts-kits/tree/f1d5324c) (GPL-3.0-only), not run by us. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 2.1 stays as it is, with nothing to prepare again.

Update 2.1, SDK 10.4.1, Unity 2018.4.27f1 IL2CPP, FMOD, three DLC. Provisional profile from the survey; the table has 1,684 shader keys. The Mac host reaches the title screen at 60 fps.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.0.2. The longest run is of 2 minutes. #3829.
- No report of a problem.

## Android

The profile offers one rate, the game's own 60, and that is the rate measured below. No other cap is offered.

## Status

Fresh pipeline cache, AYN Thor (Snapdragon 8 Gen 2, Adreno 740, 14.9 GiB, Android 13, the test app), 2026-12-01. Frame times are the SurfaceFlinger present intervals of the game's SurfaceView. The race is San Francisco, Grass Hills, with accelerate held.

- Turnip T30 (Mr. Purple, PurpleVK 26.3.0-devel, driver ID 18, `0x6802063`). Title screen: 59.96 fps, median 16.68 ms, slowest 16.69 ms over 31.6 s. The race, about 103 mph: 59.97 fps, median 16.68 ms, slowest 16.68 ms over 41.9 s. The race timer advanced 40.9 game seconds in 41.6 wall seconds. The run wrote 111 prewarm keys.
- System driver (Qualcomm Adreno Vulkan, driver ID 8, `0x802a4035`, before 512.800). Title screen: 59.96 fps, median 16.68 ms, slowest 16.69 ms over 26.6 s. The race, about 107 mph: 59.96 fps, median 16.68 ms, slowest 16.69 ms over 41.8 s. The race timer advanced 40.9 game seconds in 41.6 wall seconds. Peak RSS `VmHWM` was 1,385,748 kB (1.32 GiB). The run wrote 143 keys. The host set `DM_VK_PREWARM=0` on this driver.

The overhead gantry sign draws as plain gray boxes on Turnip (2026-11-29); the sign on the title screen has its arrows. The system-driver race was not compared for that sign. An earlier system-driver boot held 60 fps at about 51 draws a frame (2026-11-30).

Unity pauses the game while the app is not in front. Opening the launcher's control activity to press a button takes the focus and pauses it; lines appended to the `DM_CTL` file do not.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | [`game.tsv`](game.tsv) | a 5 GB block with a 4.375 GB alias. In the first 15 s of `nnMain` the regions reach alias +3.21 GB, inside that alias (2026-11-29, rewrite `18f9b8ccd71b`). The heap check found no heap |
| `sys_resource 0x1000000` | `game.tsv` | the NPDM declares 16 MB of system resource |

## Open

The gantry sign's gray boxes are not investigated, and the system-driver race was not compared for them. More than one race and the three DLC are not tested. The Turnip run's memory peak was not read. No run was kept for 10 minutes. iOS is not brought up.
