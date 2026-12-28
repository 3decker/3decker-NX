# The DioField Chronicle (`010032B015D66000`)

> **3decker-NX:** profile from [davdxpx/peanuts-kits's open pull request #347](https://github.com/davdxpx/peanuts-kits/pull/347) (0c4e1e7d, by UrDone4; GPL-3.0-only), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: AYN Odin 3, Turnip: 18 minutes from a new game.
>
> - Only the update 1.2.0 (`v131072`) is accepted.

Update 1.2.0 (v131072), SDK 12.3.2. Square Enix / Lancarse, Unreal Engine 4.27: everything in one pak (`DFC/Content/Paks/DFC-Switch.pak`, 9.4 GB, its index AES-encrypted), NVN, CRIWARE, movies through the SDK's movie module. Modules `main`, `subsdk0` (the movie module) and `sdk`, the same `sdk` and movie module builds as TRIANGLE STRATEGY (`0100CC80140F8000`), whose profile this one follows.

## Status

Playable on an AYN Odin 3 (Adreno 830, 14.8 GiB, Android 15) with Turnip Gen8 V41 (Mesa 27.0.0-devel da3f9ea9b1): 18 minutes from a new game, 15 of them through the opening tutorial; menus, characters, the battle map, movies and sound right, no faults.

## Tested on

| Device | Driver | App | Result |
|---|---|---|---|
| AYN Odin 3 | Turnip Gen8 V41 | 0.2.3 | playable, ~59.7 fps at the 60 cap |
| AYN Odin 3 | Qualcomm system driver | | not tried |

## Open

- The Qualcomm system driver has not been tried.
- The 20 and 30 fps caps are TRIANGLE STRATEGY's (whole vsyncs of `rhi.SyncInterval`); only 60 was played.
- No smoke route and no prewarm seed list yet.

## Shaders

The two shader code archives in the pak (`ShaderArchive-Global-SF_GLSL_SWITCH`, 1,567 shaders, and `ShaderArchive-DFC-SF_GLSL_SWITCH`, 14,988) are LZ4 only, decoded by the split on a PC (with `_nxaes` for the pak index) and on the phone. 16,455 shaders: 1,498 vertex, 14,202 pixel, 711 compute, 44 geometry. On the first run every profile program was prepared and no pipeline was made on the frame path.

## Memory

TRIANGLE STRATEGY's 3.75 GB guest block (`mem_reserve 0xF0000000`, `mem_alias 0xC8000000`). The game asks Unreal for a 62 GB region and gets 2.81 GB, as TRIANGLE STRATEGY; the process footprint reached 2.7 GB and Unreal's heap 0.27 GB in 18 minutes.

## Frame rate

The game asks for 30 fps (`rhi.SyncInterval` 2); the 60 cap sets 1, and it held ~59.7 fps (GPU 12–14 ms a frame on Adreno 830) except while loading.
