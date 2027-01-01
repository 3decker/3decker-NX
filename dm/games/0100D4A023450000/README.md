# Football Manager 26 Touch (`0100D4A023450000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, a4138d6; by Tung Pham, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Engine not recorded, Nintendo SDK 20.5.14, NVN.
- Builds: 1.0.2 (`v131072`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.2.

### Frame rate

- 30 fps (as on Switch).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| Lenovo Legion Y700 TB322FC (Snapdragon 8 Elite, Adreno 830, Android 16) | Adreno 830 | not recorded | 1.0.2 (v131072) | `v0.4.0` | playable |

## Players' reports in 3decker-NX

- **Text that cannot be read, a white pitch: open.** Adreno 618 with four Turnip builds (#796, #801, #1070, #7015; #8169 reports wrong colours or textures on the same phone model) and a Mali-G615 MC6 with PanVK and MaliSX2 (#4050, #4078: all text blurred). So it is not one GPU or one driver; the render scale at 1x, docked mode and other drivers did not help. No report says that the text was right.
- **A lead, not a proven cause:** the log of #8169 has five 256x256 R8 textures that the CPU filled and flushed and the host did not upload, because an image the GPU had written lay over the same storage. Letters are often kept in such textures; the log does not say what these hold. It has no line about a texture format the GPU lacks, and no failed pipeline.
- **Unreadable text fix** (`DM_VK_TEX_FLUSH_KEY`, off) uploads those textures anyway. Not run on a phone. To check: a menu with the option off and on, with a screenshot of each, then the pitch in a match. Nothing has to be prepared again.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
