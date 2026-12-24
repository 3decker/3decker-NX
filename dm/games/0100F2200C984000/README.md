# Mortal Kombat 11 (`0100F2200C984000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 376d4ff; by Gnaoh Neyugn, MIT), not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

## Status

- Unreal Engine 3 (NetherRealm), Nintendo SDK 9.3.1, NVN.
- Builds: 1.0.26 (`v1703936`). The preparation takes these versions only.
- Reported there as **playable**. Not run on any device in 3decker-NX: only the profile checks passed.

## Patches

- 1280x1080 preview textures take the uncompressed path: the static preview textures of exactly 1280x1080 draw corrupted through the compressed path of RHICreateTexture2DFromDecompressedImage.

## From the source profile (another app)

### Game version

- Update 1.0.26 (`v1703936`) over the base game. The tested data pack also included 31 DLCs.

### Frame rate

- 60 fps in fights, and 30 fps in menus, Fatalities, and fight endings (the game's built-in caps).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| RedMagic 11 Pro (NX809J) | Adreno 840 | Turnip Gen8 V39 patched (Mesa 27.0.0-devel, git-2648b2059f) | 1.0.26 | `v0.4.0` | plays well: Konquer Story mode and Klassic Towers for 30 minutes; 60 fps in fights, 30 fps in menus and Fatalities/fight endings |
| Redmi Turbo 3 | Adreno 735 | - | 1.0.26 | - | playable |

Tested on RedMagic 11 Pro with PR #723 (`bbe108ab2c1c9d5fbd1e87171a852ee9abe8185b`) and PR #724 (`8bb4a4e71595f8457bd75e66c1a5e67da120af92`).

### Quirks and known issues

- Menus, Fatalities, and fight endings run at 30 fps due to the game's built-in frame-rate caps; fights run at 60 fps.

## Open

- **Flicker (report #561, Adreno 732; not confirmed).** Two things in the player's logs fit it.
  - One log has `texture ID 559 has no view of shape 0x1 (storage): reads as unbound` for a 1920x1080 RGBA8 texture with flags 0x9 (display, compressible): the game writes a screen image from a compute shader, and the replay does not remake a texture that presents hold. `DM_VK_IMG_UPGRADE_HELD` (on by default for this game) lets it. Not run on a phone.
  - The other log has 22,963 draws skipped while their pipelines were made, the longest wait 23.7 s. Background pipelines off is the check for that one.
  - Next measurement: a log with `bound as a shader image, not remade with storage use now`, or neither that line nor the unbound one and the flicker still there.

- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
- The translator reads `LDC.U16 c[14][0x8448]` (a constant buffer load with no base register and an offset of 0x8000 or more) with a signed offset; nx2android's translator takes it as unsigned and clamps loads past the bank. Until the translator here does too, the shaders with such loads can read wrong values.
- Storage image use of display and colour textures without the NVN image flag, storage writes from graphics shaders and samplers whose texture and sampler words come from two uniform buffers needed switches there. The display textures: see the flicker below. The other two are not checked.
- The movies hand over a native texture with a capacity of 0; `hle_movie.c` takes that since this import.
- The game's `.xxx` packages are Oodle-compressed: the preparation decodes them on the phone, and 76,865 shaders make it long.
