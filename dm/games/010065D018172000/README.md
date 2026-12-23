# Moving Out 2 (`010065D018172000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 90b023b; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unity 2021.3.16f1 IL2CPP, Nintendo SDK 14.3.1, NVN.
- Builds: 1.3.315 (`v327680`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.3.315 (shown in game), with the DLC.

### Frame rate

- 60 fps, as on Switch, docked and handheld.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.3.315 (v327680) | `v0.5.1` | plays: the intro, the menus, a new game, the first level, loading the save after a restart |

### Quirks and known issues

- At each start the game shows Team17's licence agreement (EULA). Choosing Decline still lets you play offline; online play was not tested.
- Black bars above and below the picture are normal: the game is 16:9.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
