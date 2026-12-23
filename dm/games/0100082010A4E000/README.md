# Voxelgram (`0100082010A4E000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, cc1cd0b; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unity 2022.3, Nintendo SDK 18, NVN.
- Builds: 2.1.11 (`v458752`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 2.1.11.

### Frame rate

- 60 fps, as on Switch.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 (TB322FC) | Adreno 830 | system | 2.1.11 (v458752) | `v0.5.1` | plays: the title, a puzzle solved with buttons, the save loaded after a restart |

### Quirks and known issues

- The game saves on its own auto-save timer, not when you solve a puzzle. If you close the app less than about a minute after you solve a puzzle, the game does not keep that puzzle. The timer is in the game's own code (AUTO_SAVE_INTERVAL), not in the port.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
