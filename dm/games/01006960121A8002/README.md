# Piczle Lines DX 500 More Puzzles! (`01006960121A8002`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, afe2c96; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unreal Engine 4.16, Nintendo SDK 9, NVN.
- Builds: 1.0 (`v0`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `tex_sparse_upload`: a sparse texture whose memory the game writes itself is uploaded here without a profile row.

## From the source profile (another app)

### Game version

- Base game 1.0.0 of the Piczle Lines DX Bundle (500 More Puzzles! shows v1.0 in its menu). Other updates are not tested.

### Frame rate

- 60 fps, as on the Switch.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.0 | `v0.5.1` | plays: the main menu, Play Puzzles, the tutorial puzzles by touch, a restart that keeps the save |

### Quirks and known issues

- None known.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
