# Star Overdrive — Android bring-up

> **3decker-NX:** profile from [Ravi9733's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/1ea461fb/dm/games/010047E01EA24000) (1ea461fb, by Ravi9733; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the base game base (`v0`) is accepted, with no update.

Base title ID: `010047E01EA24000`
Update title ID: `010047E01EA24800`
User-reported update version: `v1.0.7` (`458752`)

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 3 reports of 4 or 5 stars from 2 device models** (Adreno 740, Adreno 750), app 2.0.6 to 2.1.2. The longest run is of 35 minutes. #5646, #7157, #7173.
- No report of a problem.

## Status

**Base-build shader source routing is now registered; the title is not yet supported or validated.**

The base profile records the surveyed module build IDs, module order, RomFS marker and 20 MB NPDM system resource. It also routes `GlobalShaderCache-` records to the global shader group and the main `StarOverdrive-Switch.utoc` cooked packages to the game shader group. These group rules follow the observed PAK/IoStore layout; they do not assert that the shader payloads have been decoded or accepted.

## Android renderer status (source audit)

The Android Vulkan replay already has a graphics draw path: `vka_exec.c` routes
`OP_DRAW` and `OP_DRAW_IDX` to `vka_draw.c`, which resolves NVN programs via
`vka_shader.c` and records Vulkan graphics pipelines/draws. Compute dispatches
are routed separately. Therefore this title is **not** blocked by a missing
generic draw renderer, and adding placeholder draw stubs would be the wrong fix.

What remains unverified for this title:

- A complete shader split/build from the Star Overdrive PAK global cache and
  IoStore cooked packages, including a working Oodle decoder on the Android path.
- SDK 17.5 NVN/HLE compatibility for the imports and object layouts actually
  reached during startup and gameplay.
- Runtime loading and registration of the five NRO/NRR module pairs.
- Real-device Vulkan pipeline creation, first rendered 3D scene, and sustained
  gameplay. Unsupported NVN operations such as DrawTexture must be checked
  against runtime logs rather than assumed harmless.

The profile remains provisional and must not be listed as playable until these
checks pass on the target device. A successful profile-header generation or APK
compilation alone is not a gameplay test.

## Confirmed base dump evidence

- Unreal Engine 4 using NVN; SDK `17_5_0`.
- Main build ID: `a4098da7ab77a165d4a6a8b91a25efc1`.
- `subsdk0`: `788e548d346186f491ba349a0238cafd`; SDK: `849bbf194a39b4092420bfebf4e97323`.
- Main PAK contains `Engine/GlobalShaderCache-SP_GLSL_SWITCH_MOBILE.bin`.
- Main IoStore contains 9,521 export-bundle chunks; 7,857 chunks touch Oodle-compressed blocks.
- The five runtime NRO/NRR pairs are EOSSDK, kitt, kitt_data_eos, kitt_support and kitt_webkit.

## Implemented in the profile

`shader_groups` now maps `GlobalShaderCache-` to `global` and `StarOverdrive-Switch.utoc#` to `game`. The existing `ue_legacy_jobs()` route scans the PAK global cache and IoStore export bundles; `ue_legacy_shaders()` and `ue_io_shaders()` pass Oodle blocks to the shared `shader_split.oodle()` decoder. On Android, that decoder can use the title host through the `DM_UE_HOST`, `DM_UE_HOST_LIB` and `DM_UE_MODULES` environment set by PackService.

## Remaining validation gates

1. Build/rewrite the base modules and produce the title host library/pack required by PackService.
2. Run the split on-device and confirm the Oodle host successfully decodes the PAK cache and IoStore blocks.
3. Confirm the decoded shader records pass the existing LSLG/NVN validation; adjust the reader only from actual failing payload evidence.
4. Audit SDK 17 NVN layouts, services and unimplemented imports against runtime logs.
5. Verify NRO/NRR registration and `nn::ro` loading.
6. Register update v1.0.7 only after its own extracted ExeFS/RomFS build IDs are surveyed.
7. Build the Android app and validate boot, title/menu and an in-game scene on the target device.

The base/update game files are user-owned inputs and are not committed to this repository. Do not label the title playable or add it to the supported-games catalog until the Android in-game test passes.
