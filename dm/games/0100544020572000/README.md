# Atelier Yumia: The Alchemist of Memories & the Envisioned Land (`0100544020572000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 65b4c6b; by ElHereward, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Koei Tecmo's KTGL (Gust), Nintendo SDK 18.3.2, NVN.
- Builds: 1.7.0 (`v917504`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Differences from the source profile

- `android_fetch1d`: not needed; an untyped 1D fetch is always read as rows here, and `vka_tbuf.c` gives it a buffer texture's bytes as such rows.
- `android_tbuf_2d_row`: not needed, for the same reason: the slot keeps a sampled image, which takes a 2D texture as it is.
- `shader_facts_manual.tsv`: left out; its rows make texture buffers of slots that some characters bind as 2D textures, and the row reading takes both.

## From the source profile (another app)

### Game version

- Update 1.7.0 (`v917504`) with the DLC packs beside it. Other updates were not tested.

### Frame rate

- 30 fps (as on Switch) in the field, the battles and the menus, held on the AYN Odin 3.

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| AYN Odin 3 (Snapdragon 8 Elite, Android 15) | Adreno 830 | system | 1.7.0 | `v0.5.1` | plays: the first-launch options, the prologue, the first field and the tutorial battle, the autosave, loading it after a restart (about 25 minutes) |
| AYN Thor (Snapdragon 8 Gen 2, Android 13), underclocked: GPU at most 680 MHz | Adreno 740 | Turnip Gen8 V39 | 1.7.0 | `v0.5.1` | plays at 30 fps: the first-launch options and the opening cutscene; short hitches in the cutscene |

### Quirks and known issues

- Only the prologue was tested; later areas, synthesis and the DLC content were not.

## Open

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
