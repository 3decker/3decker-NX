# Rune Factory 5 (`01002F7013224000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 0ea0c5c; by rospec14, MIT). **Players' reports are mixed (1 that it works, 1 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 850), app 2.0.4. The longest run is of 4 minutes. #4796.
- **Problems: 1 report**: 1 that it closed or got stuck. 1 device model sent only problems.

## Status

- Unity 2019.4.17f1 IL2CPP, Nintendo SDK 10.4.1, NVN.
- Builds: 1.0.2 (`v131072`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.2 (`v131072`). Other updates are untested.

### Frame rate

- 30 fps in the world, as on the Switch; menus and loading screens run at 60.
- The game's speed follows its frame rate: forced to 60 fps, the player walks at about 0.7x speed. Keep the game's own 30 fps.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 | Adreno 740 | system | 1.0.2 | `v0.4.0` | plays: the title, a loaded save, the town outdoors |

### Quirks and known issues

- Experimental: tested only up to a loaded save and the town; longer play is unchecked.
- The first run after install hitches (frames up to about 200 ms) while it builds its pipelines; this stops once the cache is warm.
- Grass and ground textures can look soft; not yet compared with the Switch.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
