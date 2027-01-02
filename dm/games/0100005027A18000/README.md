# Graveyard Keeper 2 (`0100005027A18000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 91e723a; by Phạm Minh Tùng, MIT). **Players' reports are mixed (2 that it works, 2 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

> **3decker-NX, 2026-12-27:** also takes 1.0.5 (`v327680`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run by us. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.0.4 stays as it is.

> **3decker-NX, 2.1.4:** a player's game ended after 64 minutes (report 7206, 1.0.5, two cheats and mods on): `[mem] address region refused (inferred): 0.02 GB asked`, then the game's own abort. The profile now asks for the Switch's 64 GB alias region ([`address_space 39`](../../../peanuts-docs/reference/memory.md#the-switchs-alias-region-for-a-39-bit-address-space)). Likely the cause; a session of over an hour without cheats is what would show it.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 1 device model** (Mali-G720 MC7), app 2.1.4. The longest run is of 8 minutes. #7788, #7815.
- **Problems: 2 reports**: 2 that it closed or got stuck. 1 device model sent only problems.

## Status

- Unity 6000.3.9f1 IL2CPP, Nintendo SDK 21.4.4, NVN.
- Builds: 1.0.4 (`v262144`), 1.0.5 (`v327680`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `fps_target 60` and its frame-limit rows: left out, the game keeps its own frame rate.

## From the source profile (another app)

### Game version

- Update 1.0.4.

### Frame rate

- 60 fps (30 on Switch).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 TB322FC (Snapdragon 8 Elite, Adreno 830, Android 16) | Adreno 830 | not recorded | 1.0.4 (v262144) | `v0.1.2` | playable |

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
