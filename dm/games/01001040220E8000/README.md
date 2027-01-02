# Troublemaker (`01001040220E8000`)

> **3decker-NX:** profile from [hidayat077/Polar](https://github.com/hidayat077/Polar/tree/experimental/fixes/dm/games/01001040220E8000) (39ffc19d, by hidayat077; MIT). **Most reports say it closes (6 that it works, 94 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Polar: Android with Turnip: smooth at 30 fps.
>
> - Only the update 1.0.2 (`v65536`) is accepted.

Base game 1.0.2 (`v65536`, the `.nup` meta block: Troublemaker, SOFT SOURCE PTE LTD; the project's own name is
"Troublemaker: Raise Your Gang", PT Gamecom Team Studio), SDK 17.5.6. Unreal Engine 4.27.2
(`SDK MW+EpicGames+UnrealEngine-4_27_2` in `main`), NVN, `subsdk0` = `NintendoSDK_movie`. Modules `main`,
`subsdk0` and `sdk`.

Status: surveyed from the game's `.nup` (read in place, no extraction) and split for its shaders. Tested on
Android (2026-12-24): runs smoothly at 30 fps with the Turnip Vulkan driver (first device run, by the user).
No Mac host run is recorded. The memory layout is carried over from Stray (same Unreal/SDK builds), not
measured for this game.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 6 reports of 4 or 5 stars from 5 device models** (Adreno 725, Adreno 735, Adreno 830, Mali-G52 MC2, Mali-G615 MC2, Mali-G720 MC7), app 1.9.1 to 2.0.3. The longest run is of 39 minutes. #3692, #4107, #5159, #6668, #7418, #7893.
- It runs, with 1 to 3 stars: 8 reports.
- **Problems: 94 reports**: 65 that it closed or got stuck, 1 of wrong graphics, 19 that it is slow, 9 that it could not be prepared. 51 device models sent only problems.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0x140000000`, `mem_alias 0x118000000`, `mem_stack 0x10000000`, `app_pool 0xCD500000` | `game.tsv` | Unreal's `nninitStartup` reserves a 62 GB engine region; the rewriter's engine-wide rules cut the `FMallocBinned3` constructor and give the region what the alias region has room for. Layout carried over from Stray ([010075101EF84000](../010075101EF84000/README.md), the same Unreal Engine 4.27.2 / SDK 17.5.6 builds and the same `sdk`/`subsdk0` build IDs); not measured here — the heap check sizes the heap region at bring-up |
| `sys_resource 0x4000000` | `game.tsv` | the NPDM declares 64 MB of system resource |
| `fps_target 60` | `game.tsv`, `hle_fpslock.c` | the shared Unreal timing code: the host writes 1 into `rhi.SyncInterval`, so the game asks for present interval 1 itself instead of the Switch's 2. The first phone run (2026-12-24, Turnip) held 30 fps; whether 60 is device-bound there or the limiter did not engage is not yet separated |
| `pad_layout full` | `game.tsv` | the pak's `DefaultInput.ini` maps `Gamepad_RightX`/`Gamepad_RightY`: a 3D game with a free camera on the right stick. Unverified here |
| `shader_groups ShaderArchive-Global-=global ShaderArchive-=game` | `game.tsv` | the two shader code archives: the engine's global shaders and the game's material shaders |

No `depth_mode` is set: set it to `zero` only if a run or disassembly shows the game selecting near = 0
(Stray sets it from its boot observation; nothing measured for this game yet). No game-specific host hook or rewriter
cut is included at this stage: the build registered here is 1.0.2 (`v65536`), and any build-bound patch must
wait for a run that shows what it fixes.

## Files and shaders

- One `.nup` package, base only: `exefs/` (`main`, `main.npdm`, `rtld`, `sdk`, `subsdk0`) and a RomFS of 111
  files (2,226,076,991 bytes): the one pak `Troublemaker1_Switch/Content/Paks/Troublemaker1_Switch-Switch.pak`
  (1,170,870,651 bytes, version 11, 35,824 entries), 103 `.mp4` movies under `Content/Movies/` (the chapter
  cutscenes, 1,049,764,689 bytes), `Engine/Content/SlateDebug/Fonts/LastResort.ttf` and the `UE4CommandLine.txt`
  / manifest texts at the root. The pak's `DefaultGame.ini` has `bShareMaterialShaderCode=True` and
  `PakFileCompressionMethod=Kraken` (Oodle); there is no IoStore pair.
- The shader code archives in the pak were decoded here from the RomFS with the ooz worker
  (`dm/third_party/ooz/build.sh`, `DM_OODLE_OOZ` + `DM_UE_DECODE`; the Oodle blocks are not the game's own
  decoder): `ShaderArchive-Global-SF_GLSL_SWITCH.ushaderbytecode` (1,559 shaders) and
  `ShaderArchive-Troublemaker1_Switch-SF_GLSL_SWITCH.ushaderbytecode` (6,195 shaders), each shader an LZ4
  block (`uepak.py` `lz4_shaders`). The split found 7,533 unique shaders with no `[RED]` lines: 1,649 vertex,
  4,928 pixel, 31 geometry and 925 compute; 5,978 from the game archive and 1,555 from the global one, none
  in `main` or a loose RomFS file. It makes 925 compute answers and 1,649 variation pairs (the 1,649 vertex
  shaders are single-stage, paired with a cover of one pixel shader); `pso_pairs.tsv` is empty. Unreal
  combines vertex and pixel shaders per draw from its pipeline state, so every vertex shader is made to link
  with any pixel shader (`shader_split.py` `separable_pairs`). The tables came from the `.nup` read in place;
  no game file was copied into the repository (the decoded archives and shader package are in the work folder
  beside the survey in `/tmp`, outside the repository).

## Status

Profile, shader tables, docs and the Android game list are in place; the docs / Android game-list checks
pass. First device run (2026-12-24, by the user): the game runs smoothly at 30 fps on Android with the
Turnip Vulkan driver. `status` stays `bring-up` until a run records how far it gets (title, gameplay, save),
the system driver, and the heap request behind the survey memory rows (the
[03-bringup](../../../peanuts-docs/agents/03-bringup.md) loop on the 8 GB / Adreno 650 target).

## Open

- No Mac host run is recorded. The phone run (2026-12-24, Turnip, 30 fps) confirms the boot and a smooth
  frame rate on that driver; the memory layout, the pad layout, visuals in play, the system driver and how
  far the run reached (gameplay, save) are not yet recorded.
- `pso_manifest.tsv`, `bf_want.tsv` and a `vk_prewarm.bin` are not made yet (they come from Mac or phone runs
  recorded here; the 2026-12-24 phone run's library was not measured into the repo).
- On-device shader prep (`scripts/test_ondevice_shaders.py`) is checked against a built Android shader
  library; the audit passes against this profile, but no library built from the phone run is recorded here.

## Mali phones of 8 GB: memory

- **Closed by Android for memory (#6688, Mali-G615 MC2, 1.9.1, `lmkd`, after 28 minutes: 1,365 MiB of images).** In #6722, on the same phone model, they went from 1,876 to 2,480 MiB. Its textures are BC with the `SPARSE` flag (#7744: format 0x45, flags 0x20), which the Mali engine unpacks. No log of an Adreno phone as far into the game to compare with. Android phones with more memory, or with an Adreno GPU, are as before.
  - Since 2.1.8 the app keeps its colour textures as ASTC on Mali phones of 8 GB or less (`MemLevel.maliTextures`, `DM_VK_MALI_TEX_OUTPUT=1`; why it needs 2.1.8's engine: [Demon Slayer](../0100309016E7A000/README.md)). Nothing has to be prepared again. Normal maps and HDR textures stay unpacked, so the saving is not known. **Not run on a phone:** check the `memory:` line ("N textures as ASTC: X MiB instead of Y"), the picture, and how long a load takes. `DM_VK_MALI_TEX_OUTPUT=0` in Extra environment turns it off.

## Nothing drawn while the game runs

- **#8184 (2.1.5, Mali-G57 MC2, 4 GB, PanVK faux123 v2.0.0): cause not known.** For its last 600 frames the game asks for 1,114 to 1,341 draws a frame, and the log counts 0 render passes and 0 pipelines made, none of them failed. The opening movie is being decoded and the game goes on. Persona 5 Royal draws with the same driver on a Mali-G57 (#7920), and this game draws on the phone's own driver of such chips (#4743, #6369, #6509), slowly. So every draw is left out before its pipeline is asked for: no usable shader library is one way to that, not confirmed. The `[RED]` line that would say why is not among the lines a report carries.
- **Nine reports of one phone model** (PowerVR GE8320, Vulkan 1.1) and #8254 (a Mali driver with Vulkan 1.1) are phones that cannot open any Switch 1 game: the app says so before Prepare since 2.1.6.
- **GPU stops on Arm's driver r38p1** (#3514 and #3930, Mali-G57, 2.0.0): see [Little Nightmares II](../010097100EDD6000/README.md#players-reports).
