# Rune Factory 5 (`01002F7013224000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 0ea0c5c; by rospec14, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unity 2019.4.17f1 IL2CPP, Nintendo SDK 10.4.1, NVN.
- Builds: 1.0.2 (`v131072`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## From the source profile (another app)

### Game version

- Update 1.0.2 (`v131072`). Other updates are untested.

### Frame rate

- 30 fps in the world, as on the Switch; menus and loading screens run at 60.
- The game's speed follows its frame rate: forced to 60 fps, the player walks at about 0.7x speed. Keep the game's own 30 fps.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 | Adreno 740 | system | 1.0.2 | `v0.4.0` | plays: the title, a loaded save, the town outdoors |

### Quirks and known issues

- Experimental: tested only up to a loaded save and the town; longer play is unchecked.
- The first run after install hitches (frames up to about 200 ms) while it builds its pipelines; this stops once the cache is warm.
- Grass and ground textures can look soft; not yet compared with the Switch.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
