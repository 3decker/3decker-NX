# Phoenix Wright: Ace Attorney Trilogy (`0100CB000A142000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, e45448c; by ElHereward, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 7 reports of 4 or 5 stars from 1 device model** (Adreno 750), app 2.0.4 to 2.0.8. The longest run is of 90 minutes. #4808, #4858, #5153, #5269, #5557, #5810, #5926.
- No report of a problem.

## Status

- Unity 2017.4.8f1 IL2CPP, Nintendo SDK 5.5.0, NVN.
- Builds: 1.1.0 (`v196608`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.1.0 (v196608). The base game alone was not tested.

### Frame rate

- 60 fps, fixed (as on Switch). The game moves one step per frame: held at 30 fps it runs at half speed, so there is no 30 fps choice.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Thor (Android 13) | Adreno 740 | Mesa Turnip Gen8 V39-patched (`--vulkan-driver`) | 1.1.0 | `v0.5.1` | Playable: the logos, the menus, the first case from its intro to the courtroom lobby, a save and its load after a restart. Later cases were not played |

### Quirks and known issues

- On the first launch, the privacy notice offers **Details**, which needs the Switch's web browser: choose **Back**.
- The question before a save is loaded has **No** selected.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
