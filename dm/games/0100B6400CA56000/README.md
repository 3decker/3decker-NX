# DAEMON X MACHINA

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1602](https://github.com/igawa6/peanuts-native/pull/1602) (f840fc56, by stiben7; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: AYN Odin 2 Portal (Snapdragon 8 Gen 2), Turnip T30: about 19 minutes of play, 60 fps.
>
> - Only the update 1.4.2 (`v786432`) is accepted.
> - It has only been run with a Turnip driver.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Update `v786432` (1.4.2), SDK 5.3.0. Unreal Engine 4.16 (pak version 5) with CRIWARE, on NVN. Modules `main`, `subsdk0` and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 830), app 1.8.3. The longest run is of 3 minutes. #1887.
- No report of a problem.

## Status

- Completely playable. A run of 2026-12-02 lasted about 19 minutes of play: median 59.6 fps (142 readings), frame time p50 16.65 ms, memory footprint about 2.5 GB and GPU memory about 1.4 GB, no `CRASH` and no `[RED]` line.
- 60 fps comes from one cut in `patches.tsv`: the game's start-up command `t.MaxFPS 30` is read as 60 ([game-patches.md](../../../peanuts-docs/agents/game-patches.md)). It is a stand-in for the console variable finder, which does not read this build.
- `fps_limit 60` lets the launcher offer 60, 45, 40 and 30. Only 60 was measured.

## Tested on

AYN Odin 2 Portal (Snapdragon 8 Gen 2, 8 GB, Android 13), Mesa Turnip T30 (driver ID 18), a `peanuts-native-0.1.9-dev` build.

## Builds

| Version | Display | `main` build ID |
|---|---|---|
| `v786432` | 1.4.2 | `937209e79e2e0e5ddcaf0bb2505e90c8` |

The cut is keyed to this build ID, so another build runs at the game's own 30 fps until its address is carried over (`dm/tools/nso_fnmap.py`).

## Shaders

6,686 shaders (1,082 vertex, 5,191 pixel, 3 geometry, 410 compute), all from the shader code archives of `turtle-Switch.pak` (`shader_groups /turtle/=game`). The split needs the pak version 5 reader of `uepak.py`.

## Open

- The 45, 40 and 30 caps, and the game's speed at them, are not measured.
- The Qualcomm system driver, the base game's RomFS and DLC are not tested.
- Three pak members compressed with Oodle or LZ5 (`Model/BG/CLASS/City/ST/ST_UdGateAH_300.uexp` and two particle system `.uasset` files) are not decoded by the split without the Mac host's decoder.
