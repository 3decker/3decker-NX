# Little Nightmares II (`010097100EDD6000`)

> **3decker-NX:** profile from [Polar](https://github.com/hidayat077/Polar) (`49df63ee1`, `60b600fc8`; by hidayat077, MIT), not yet tested in 3decker-NX (sin probar). The run under Status is Polar's, on its own engine; `DM_VK_BOOT_PRECOMPILE` and `DM_VK_POOL_TEXEL_RETYPE` named there are Polar's switches, not this app's. Players' reports from this app decide when this mark goes.

Base package v262144, display version 1.4 (the `.nup` meta block), SDK 10.4.1, NVN, Unreal Engine 4 (project `Helios`), Wwise, with `NintendoSDK_movie` for its cutscenes. The dump is one base package — no update or add-on packages in this `.nup` — holding four code modules (`main`, `rtld`, `sdk`, `subsdk0`) and a RomFS of four loose files (5,256,897,240 bytes): the pak `Helios/Content/Paks/Helios-Switch.pak` (5,256,892,668 bytes, the profile's `romfs_marker`), the Unreal manifest, `UE4CommandLine.txt` and a 6-byte `__rom` marker. Everything else is inside the pak. The profile was made from the user's own `.nup`, read in place (`nup.py verify`: 23 files, 0 bad); **bring-up is still open** — a first Android device run is recorded under Status.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `modules main subsdk0 sdk` | [`game.tsv`](game.tsv) | `main`, `subsdk0` (NintendoSDK_movie) and `sdk`; load order main, subsdk*, sdk (`rtld` is replaced by the host) |
| `romfs_marker Helios/Content/Paks/Helios-Switch.pak` | `game.tsv` | the game's one pak, present in every copy of this game |
| `zip_store .pak:.txt` | `game.tsv` | already-stored pak and the loose text files |
| `mem_reserve`, `mem_alias`, `mem_stack`, `app_pool` | `game.tsv` | survey values for an Unreal game with virtual address memory (`dm/games/profile_guess.py`'s rule: a 62 GiB engine region in a 64 GiB alias region, cut to fit by the rewriter, as in [Unreal's engine address region and its options](../../../peanuts-docs/reference/memory.md#unreals-engine-address-region-and-its-options)); not measured on this game — confirm the heap request and alias split at bring-up |
| `sys_resource 0x5000000` | `game.tsv` | the NPDM declares 80 MiB of system resource (read from this dump's `main.npdm`) |
| `shader_groups` | `game.tsv` | the global shader cache (see Pak and shaders) |
| `status bring-up` | [`readiness.tsv`](readiness.tsv) | the launcher warns that the game may stop or draw wrongly; a first phone run boots and presents steadily (see Status), but input and visual correctness are not yet assessed |

No game-specific host hook or rewriter cut is included at this stage: the build registered here is 1.4 (v262144), and any build-bound patch must wait for a run that shows what it fixes. `depth_mode` is unset; set it to `zero` only if a run or disassembly shows the game selecting near = 0.

## Pak and shaders

`Helios-Switch.pak` is Unreal pak **version 8**: its index is AES-256 encrypted (the key is in `main`; `uepak.Keys` finds it from the ExeFS `main` of the base package, and it is never printed), mount point `../../../`, 43,523 files, 5,248,060,908 bytes raw — 17,436 `.uexp` and 17,106 `.uasset` cooked packages, 2,670 `.ubulk`, 402 `.wem` (the Wwise audio) — under `Helios/Content` and `Engine/Content`. The entries are stored (the footer's compression methods are empty); the 48 `.ini` configs are the only AES-encrypted entries.

There are no shader code archives and no `.ushaderbytecode`: each material's shaders are inline in its cooked package, and the engine's global shaders are in `Engine/GlobalShaderCache-GLSL_SWITCH.bin` (9,433,626 bytes raw), read by `shader_split.py`'s UE legacy pak jobs (`ue_legacy_jobs`) in place on the `.nup`, with the key from `main`.

The split reads **20,170 shaders** (16,293 pixel, 3,195 vertex, 45 geometry, 637 compute) with no `[RED]` lines: by source group 17,705 game, 1,458 global and 1,007 engine; `main` contributed none. It makes 3,195 variation pairs (every vertex shader is a single-stage program paired with a cover of one pixel shader, as Unreal combines them per draw) and compute answers for all 637 compute shaders; [`pso_pairs.tsv`](pso_pairs.tsv) is empty. The split needs the PC decoders for the pak's Oodle/LZ5-compressed files — `unoodle` (`dm/third_party/ooz/build.sh`, as `DM_OODLE_OOZ`) and `lz5unoodle` (`dm/third_party/lizard/build.sh`, as `DM_LZ5_DECODER`): a first pass without them could not read four files (three level `.umap` and `SEQ_6_150_EnterFleshVoid.uasset`) and left their shaders out, and found the same 20,170 keys, so no key is missing because of them. The tables came from the `.nup` read in place; no game file was copied into the repository (the decoded shader package is in the work folder beside the `.nup`).

## Status

Profile, shader tables, docs and the Android game list are in place; the docs / Android game-list checks pass. First Android device run (realme RMX3371, Snapdragon 870 / Adreno 650, Turnip v27.0.0-R3, 2026-12-21, build eb9bdcec, `DM_VK_BOOT_PRECOMPILE=0` from the player's Extra environment): the game boots with its 20,170-shader library (199 prewarm pipeline keys from earlier runs on the device), audio starts (AAudio 48 kHz stereo), and it presents steadily at 29.7–30.6 fps at interval 2 (~600 draws a frame, GPU busy p50 ~17–19 ms) over 5,400+ frames with no crash (stopped by the user). The only game-specific `[RED]` lines are five pool texel slot warnings (a float-class buffer without an R32 uint view; `DM_VK_POOL_TEXEL_RETYPE` is the host's hint for those) — whether anything draws wrongly because of them is not known from the log, and neither are input or how far into the game that session played. At ~18 ms GPU a frame, 60 fps would not hold on this device as the profile stands (no `fps_target` yet). Next: confirm visuals and input in play, then a phone run on the system driver as in [03-bringup](../../../peanuts-docs/agents/03-bringup.md); `status` stays `bring-up` until then. The registered build is this dump's 1.4 (v262144); any other build gets a derived profile when its dump is in hand.

## Players' reports

- **Black picture with sound on a Mali or Xclipse phone, standard app** (#1253, #1329, #4530, #5077, #8098; all 1.8.0): the phone's driver has no placed memory maps, and without them the standard engine leaves every draw out (`vka_draw.c` `draws_on`): some 1,260 draws a frame, 0 render passes. The Mali app has a copy mode for this and draws the game on a Mali-G68 (#7918, 2.1.4). #5887 (Mali app 2.0.8, Mali-G52, a PanVK without update after bind) drew nothing either; cause not known.
- **The GPU stops after about a minute; cause not known** (#4646, 2.0.4, Mali-G57 MC2; #7710, 2.1.4, Mali-G68; Arm's driver r38p1 both, Vulkan 1.3.219): a submission gets no answer for 6 s, with no error of the driver. In #7710 the part without a result is 150 draws, no dispatch, no indirect draw; its last pixel shader is Unreal's `DefaultVirtualTextureMaterial` (`ff1fb9c7aff743ab`). Troublemaker stops the same way on that driver (#3514, #3930), and other games do on r49p1 (#3600, #5504, #6061), so it is not this driver version alone.
- **To try:** a PanVK driver. #7918 (Mali-G68, PanVK faux123 v2.0.0) drew without a stop, slowly.
