# Princess Peach Showtime! (`01007A3009184000`)

<!-- PEANUTS: a 3decker-NX profile and note (neither Banana Native nor Peanuts Native has one for this title). -->

Base 1.0.0 (`v0`), SDK `15.3.2`, NVN graphics, Wwise audio, `NintendoSDK_movie` (`subsdk0`, the `.mp4` cutscenes). Good-Feel's game runs on Unreal Engine 4 (project `PJ037`, `UE4CommandLine.txt` names `PJ037.uproject`), with the shader format `SF_GLSL_SWITCH` (not the mobile renderer's `SF_GLSL_SWITCH_MOBILE` of Mortal Kombat 1).

## Status

**Provisional: not yet run on a device.** The profile was written on 2026-12-17 from the survey and a PC shader split. Its memory keys are the survey's Unreal guess, the same as Mortal Kombat 1's and Dreadout 2's, whose `sdk` and `subsdk0` builds are this game's; `sys_resource` is what the NPDM declares.

## Tested on

- Nothing yet. The first device will be a Samsung Galaxy Z Fold 6 (`SM-F956U`, Snapdragon 8 Gen 3 / Adreno 750).

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v0` | `1.0.0` | `928efe2954f680557b8b3839481c97db` | `368f01d5cb42f06cd125dc739d036719` | `8618895246b420329b77746b960a66ab` |

## Shaders

- RomFS: 12 files, 4.57 GB: one pak, `PJ037/Content/Paks/PJ037-Switch.pak` (4.37 GB, version 11, 103,924 files: 79,105 Oodle, 1,069 Zlib, 23,750 stored; its index is AES-encrypted, and `uepak.py` finds the key in `main` as for Octopath Traveler 0), 8 `.mp4` movies and 3 small root files.
- Two stored shader code archives in the pak: `ShaderArchive-Global-SF_GLSL_SWITCH.ushaderbytecode` (1,563 shaders) and `ShaderArchive-PJ037-SF_GLSL_SWITCH.ushaderbytecode` (55,311). No shader inside them is compressed (`uepak.py job`: 0 compressed, 0 Oodle records), so the split needs no Oodle decoder even though most of the pak's other files are Oodle. `Engine/GlobalShaderCache-SF_GLSL_SWITCH.bin` is Oodle-compressed and was not read.
- The split (`DM_UE_DECODE`, on Windows): `shaders: 56594 (compute 1021, geometry 81, pixel 45424, vertex 10068); sources game 55036, global 1558`; 10,068 vertex shaders are single-stage programs paired with a cover of 1 pixel shader; 10,068 variation pairs.

## Open

- First boot and the memory keys (the guess), 81 geometry shaders, the `.mp4` movies, frame rate cap and game speed, both drivers.
