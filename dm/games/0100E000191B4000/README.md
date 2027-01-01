# Rune Factory 3 Special (`0100E000191B4000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 8d045ef; by rospec14, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 850), app 2.0.4. The longest run is of 2 minutes. #4771.
- No report of a problem.

## Status

- Unity 2020.3 IL2CPP, Nintendo SDK 14.3, NVN.
- Builds: 1.0.4 (`v131072`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Tested with update 1.0.4 (v131072) on top of the base game. Other updates are untested.

### Frame rate

- Held at 60 fps (`pacing fixed60`): the adaptive governor does not step down. Game speed is the same at 30 and 60 fps (checked by hand), so the lock changes smoothness only. Measured in the town of Sharance: about 51% GPU busy, about 113% CPU and about 1000 mA at 60 fps; a 30 fps lock gave about 25% GPU, 71% CPU and 756 mA, with no late frames. No fidelity-neutral saving was found, so 60 fps stays as is.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 (rooted) | Adreno 740 | Turnip (`vulkan.ad07xx.so`) | 1.0.4 | `v0.5.0` | plays: title, a new save, name entry, the first town |

### Quirks and known issues

- The name entry rejected every name ("This name cannot be used") until nx2android's profile set `DM_NGC_CONTENT_VERSION=1`. 3decker-NX needs no switch: its word list is always version 1 (`hle_misc.c`). The host has no word list, so the filter's version read 0 and the game treated every name as blocked. Reading 1 fixes it.
- The game ran out of address space at boot with the default memory layout; `game.tsv` now sets an 8 GB alias region and a 2 GB pool.
- No graphical glitches seen. A 30 minute soak was not run.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
