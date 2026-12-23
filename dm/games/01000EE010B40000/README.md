# Piczle Cross Adventure (`01000EE010B40000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 0c50f94; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unreal Engine 4, Nintendo SDK 8, NVN.
- Builds: 1.0.1 (`v65536`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.1.

### Frame rate

- 30 fps: the game presents every second vsync (its own present interval); frame times stay near 2 ms of GPU work, so the device is not the limit.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.1 (v65536) | `v0.5.1` | plays: the title, a puzzle solved with buttons, the save loaded after a restart |

### Quirks and known issues

- None known.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
