# PICROSS S SNK CLASSICS & NEOGEO edition (`0100122023706000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, de1e610; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

> **3decker-NX, 2026-12-27:** also takes 1.0.3 (`v196608`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.0.1 stays as it is.

## Status

- Jupiter's own engine, Nintendo SDK 20, NVN.
- Builds: 1.0.1 (`v65536`), 1.0.3 (`v196608`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.1.

### Frame rate

- 60 fps, as on Switch.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.1 (v65536) | `v0.5.1` | plays: the title, a puzzle solved with buttons, the save loaded after a restart |

### Quirks and known issues

- None known.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
