# Sakuna: Of Rice and Ruin (`0100B1400E8FE000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 2a49c76; by rospec14, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Edelweiss' own engine, Nintendo SDK 10, NVN.
- Builds: 1.0.9 (`v589824`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `shader_inline`: the split takes main's inline shaders (`flush_code`) and the TGP0 archives (`ssr_tgp0.py`) without a profile row.

## From the source profile (another app)

### Game version

- Update 1.0.9 (v589824). Other updates are not tested.

### Frame rate

- The game's own rates: 60 fps in dungeons and combat, 30 fps in its other scenes (the farm, the village and the cutscenes), as on the Switch. The port follows the game and sets no cap.
- When a dungeon frame runs long, the game drops itself to 30 fps for a moment and goes back to 60. On the AYN Odin 2 this shows as short 25 ms frames in busy combat.
- Combat on the AYN Odin 2 (docked 1080p): about 5.5 W, GPU 77% busy.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 2 (Android 13) | Adreno 740 | Turnip (KIMCHI turnip v26.0.0_R8, Mesa 26.0.0-devel), packed by default | 1.0.9 | `v0.5.0` | plays: 4 hours, the intro cutscenes, the farm, every map after the postgame and the Amagaeshi Shrine endgame dungeon, with no glitches |

### Quirks and known issues

- The first launch can stutter while the Vulkan pipeline cache fills (the log says "ignored incompatible or corrupt pipeline cache" after a reinstall).
- The purple fog over the water at the bottom of the cave screen is the game's art, the same on both drivers.

## Sound

- 2.0.1 stopped on a loading screen (Adreno 650, report #3617): `FATAL Opus decoder … was not initialized by the host`. The game initializes the decoder through its class and decodes with the C function; the host now takes that decoder where it is: [the reference](../../../peanuts-docs/reference/audio.md#a-decoder-initialized-through-its-class-then-used-by-the-c-functions). Not run on a phone.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
