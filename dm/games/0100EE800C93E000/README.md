# BLAZBLUE CENTRALFICTION Special Edition (`0100EE800C93E000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 58459dc; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Engine not recorded, Nintendo SDK 5.5.0, NVN.
- Builds: 1.0.1 (`v65536`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.1 (`v65536`), the base game with its update NSP. Other updates were not tested.

### Frame rate

- 60 fps, as on the Switch: menus, movies and battles hold 60 fps with no dropped frames on the tested device.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 1.0.1 | `v0.5.0` | plays: the opening movie, the title, the menus, Tutorial Mode, Training Mode, 30 minutes of Arcade Mode and its story scenes |

### Quirks and known issues

- The game draws at 1280x720 in docked and handheld mode, as on the Switch; the app scales it to the screen.
- Online play (Network) was not tested.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
