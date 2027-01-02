# ENDER LILIES: Quietus of the Knights (`0100CCF012E9A000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 4a79b72; by rospec14, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 650, Adreno 740), app 1.8.3 to 2.0.4. The longest run is of 47 minutes. #1371, #4709.
- It runs, with 1 to 3 stars: 1 report.
- No report of a problem.

## Status

- Unreal Engine, Nintendo SDK 10, NVN.
- Builds: 1.1.5c (`v458752`). The preparation takes these versions only.
- Reported there as **experimental**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Tested with update v458752 (1.1.5c) on top of the base game. Other updates were not tried.

### Frame rate

- The game runs at its own rate, with no lock: the profile has no `fps_ceiling` or `DM_FPS_PIN` row, so the game presents at its own interval. That was 60 fps on the tested device. The game steps by the time that really passed, so it also runs at normal speed at 30 fps. It is light on the Odin 2 (about 0.95 A drawn from the battery in play, GPU about 40 to 55 %).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 | Adreno 740 | KIMCHI turnip v26.0.0_R8 | 1.1.5c | `v0.5.1` | plays: the title, a new save, the first hour of the game |

### Quirks and known issues

- Experimental for now: only about the first hour of the game was played. Later areas, bosses and effects were not tested, so they may show graphical glitches, missing shaders or crashes.
- In that first hour no issue was seen. A fresh install (no captured shaders, no pipeline cache) played the opening with no graphical glitches.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
