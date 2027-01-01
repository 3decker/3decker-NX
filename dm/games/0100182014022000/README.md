# Grand Theft Auto: Vice City – The Definitive Edition (`0100182014022000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 4c7073f; by ElHereward, MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 4 reports of 4 or 5 stars from 3 device models** (Adreno 740, Adreno 650, Adreno 730), app 1.7.1 to 2.1.2. The longest run is of 24 minutes. #557, #650, #3681, #7118.
- **Problems: 2 reports**: 2 that it is slow. 1 device model sent only problems.

## Status

- Unreal Engine 4, Nintendo SDK 10.4.1, NVN.
- Builds: 1.0.8 (`v524288`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `ue_legacy_decode`: Unreal's compressed shader code is decoded on the phone here for every game.

## From the source profile (another app)

### Game version

- Update 1.0.8 (`v524288`). Other updates were not tried.

### Frame rate

- 30 fps, the rate the game asks for.
- Driving through the city can cause short stutters while new areas load, and loading a save stutters too.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin3 | Adreno 830 | Turnip 27.0.0-devel (git-2648b2059f) | 1.0.8 | `v0.5.1` | plays: a new game, the intro, the hotel, a loaded save, driving through the city (runs of up to 14 minutes) |

### Quirks and known issues

- The thin neon lines on some buildings, such as the Malibu club, look broken and flicker. This was not compared with a Switch.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
