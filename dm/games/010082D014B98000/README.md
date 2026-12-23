# Wife Quest (`010082D014B98000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 39bfc54; by ElHereward, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unity 2019.4.33f1 IL2CPP, Nintendo SDK 13.3.2, NVN.
- Builds: 1.0.2 (`v131072`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.2 (v131072). The base game alone was not tested.

### Frame rate

- 60 fps on the AYN Thor, with single late frames. The GPU is about 20% busy at its lowest clock and the game takes about one CPU core.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Thor (Android 13) | Adreno 740 | Mesa Turnip Gen8 V39-patched (`--vulkan-driver`) | 1.0.2 | `v0.5.1` | plays: the opening, a new game, the first two areas up to the first enemies, save and load |

### Quirks and known issues

- None known.
- Not tested: the later areas, the bosses, the magic mode, docked mode and the on-screen gamepad.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
