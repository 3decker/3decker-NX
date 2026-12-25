# Mortal Kombat 1 (`01006560184E6000`)

<!-- PEANUTS: a 3decker-NX profile and note (neither Banana Native nor Peanuts Native has one for this title). -->

Base 1.0.0 (`v0`), SDK `15.3.2`, NVN graphics, Wwise audio, Havok, Bink movies, `NintendoSDK_movie` (`subsdk0`). NetherRealm's Unreal Engine 4 port with the mobile renderer (`SF_GLSL_SWITCH_MOBILE`).

## Status

**Provisional: not yet run on a device.** The profile was written on 2026-12-16 from the survey and a PC shader split; its memory keys are the survey's Unreal guess, the same as Dreadout 2's, whose `sdk` and `subsdk0` builds are this game's.

## Tested on

- Nothing yet. The first device will be a Samsung Galaxy Z Fold 6 (`SM-F956U`, Snapdragon 8 Gen 3 / Adreno 750).

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v0` | `1.0.0` | `08e8842919224d63e3b0e27c8cbcdb8f` | `368f01d5cb42f06cd125dc739d036719` | `8618895246b420329b77746b960a66ab` |

## Shaders

- RomFS: one pak, `MK12/Content/Paks/MK12-Switch.pak` (6.09 GB, version 11, 160,207 files, Zlib blocks, index not encrypted as far as `uepak.py list` needed).
- Two stored shader code archives in it: `ShaderArchive-Global-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (1,028 shaders) and `ShaderArchive-MK12-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (27,885). Every shader is an LZ4 block (Unreal 4.26 and later), so no Oodle decoder is needed: `uepak.py job` found 0 Oodle records.
- The split (`DM_UE_DECODE`, on Windows): `shaders: 27925 (compute 3434, pixel 18052, vertex 6439); sources game 26902, global 1023`; 6,439 vertex shaders are single-stage programs paired with a cover of 2 pixel shaders; 12,878 variation pairs.

## The bars at the bottom (not yet tried here)

Peanuts Native's pull request #2798 (7b6f1e3a) found that the meter bars sample
RGB_DXT1 textures with transparent texels, which Vulkan's BC1_RGB reads as opaque
black: a black background, flashing, and a block above the bar. An earlier build of
it showed them right on an AYN Thor (Turnip) with version 1.29.0; this profile is
1.0.0. `DM_VK_BC1_ALPHA` (**Meter bar fix**, on by default for this game only) does
the same. No preparation is needed again. To check: a story fight with it on and off,
and that no other picture gained holes.

## Open

- First boot, memory keys, frame rate cap and game speed (fighting games usually step by frame), Bink movies, both drivers.
