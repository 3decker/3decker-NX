# Terminator 2D: NO FATE (`0100B51020B68000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 97815e1; by Tung Pham, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 4 reports of 4 or 5 stars from 4 device models** (Adreno 620, Adreno 640, Adreno 735, Adreno 740), app 1.7.4 to 2.0.8. The longest run is of 6 minutes. #686, #3307, #5163, #5776.
- **Problems: 1 report**: 1 of wrong graphics. 1 device model sent only problems.

## Status

- Unity 6000.0.60f1 IL2CPP, Nintendo SDK 20.5.19, NVN.
- Builds: 1.0.4 (`v262144`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.4.

### Frame rate

- 60 fps, as on Switch, docked and handheld.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.4 (v262144) | `v0.5.1` | plays: the menus, Story Mode, the intro, the first stage with combat |

### Quirks and known issues

- Black screens with white text, and black bars in cutscenes, are part of the game.
- Black bars above and below the picture are normal: the game is 16:9.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
