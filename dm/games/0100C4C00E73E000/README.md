# Moving Out (`0100C4C00E73E000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 5cbe5c0; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unity 2018.4.21f1 IL2CPP, Nintendo SDK 9.4.1, NVN.
- Builds: 1.0.6 (`v393216`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

1,278 shaders of the map are only in the add-on content (`shader_optional.tsv`): a dump without it prepares too.

## From the source profile (another app)

### Game version

- Update 1.0.6 (shown in game as v1.3.4833.60), with the DLC.

### Frame rate

- 60 fps, as on Switch, docked and handheld. Loading a level can drop the frame rate for a few seconds.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.6 (v393216) | `v0.5.1` | plays: the menus, a new game, the DLC coworkers, the training video, the first tutorial level, continuing the save after a restart |

### Quirks and known issues

- The Team17 logo and the training video do not end by themselves: they stop on their last frame. Press A to go on.
- Black bars at the sides of the training video are normal: the video is 4:3.
- Black bars above and below the picture are normal: the game is 16:9.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
