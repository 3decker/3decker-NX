# Ultra Kaiju Monster Rancher (`01008E0019388000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, a88d34e; by medelitopresco, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Engine not recorded, Nintendo SDK 13.3.5, NVN.
- Builds: 1.0.1 (`v0`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Patches

- offline start: nn::ssl::Context::Create answers success: the game's network start-up gives up the whole start when it cannot make an SSL context, which only online play uses.

## From the source profile (another app)

### Game version

- Update 1.0.1.

### Frame rate

- 30 fps (60 runs the game twice as fast).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 (Snapdragon 8 Gen 2, Adreno 740, Turnip driver), tutorials and battles | Adreno 740 | Turnip | 1.0.1 (v0) | `v0.4.0` | playable |

Tested on the AYN Odin 2 (Adreno 740) with a Turnip Vulkan driver.

What was tested:

- Tested through the tutorials and battles.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
