# Picross S+ (`0100D7B01AE58000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 2c0b057; by alexsg91, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.0.5. The longest run is of 3 minutes. #4966.
- No report of a problem.

## Status

- Engine not recorded, Nintendo SDK 16, NVN.
- Builds: 1.0.1 (`v65536`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.1.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Retroid Pocket 6 (Adreno 740, Android 13); PurpleVK-public git-62ac221a33 | Adreno 740 | PurpleVK | 1.0.1 (v65536) | `v0.4.0` | playable |

Tested on the Retroid Pocket 6 with PurpleVK.

What was tested:

- Menu and puzzle verified.

### Quirks and known issues

- **Mali rendering issues**.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
