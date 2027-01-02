# Sniper Elite 4 (`010007B010FCC000`) <!-- SWITCHU -->

> **3decker-NX:** profile from [aidencantcode/SwitchUNative](https://github.com/aidencantcode/SwitchUNative/tree/main/dm/games/010007B010FCC000) (59efe610, by aidencantcode; MIT). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on SwitchUNative: AYN Odin 3 (Adreno 830, Turnip): menus and shooting ranges right at 90 to 110 fps, pink or striped textures in the first mission.
>
> - Only the update 1.3 (`v196608`) is accepted.
> - In the first mission some textures may look pink or striped, and the plants may flicker.

Rebellion's Asura engine, NintendoSDK 10, NVN. The update v196608 (1.3) holds the whole game; the 13 add-ons import with it. A profile of SwitchUNative's own: Peanuts Native has none for this title.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 9 reports of 4 or 5 stars from 7 device models** (Adreno 825, Adreno 725, Adreno 722, Adreno 750, Adreno 830), app 1.9.4 to 2.1.3. The longest run is of 98 minutes. The last 8: #3221, #3358, #3411, #4326, #6442, #6484, #6629, #7465.
- **Problems: 3 reports**: 2 that it closed or got stuck, 1 that it is slow. 2 device models sent only problems.

## Status

**Plays, with broken textures in the campaign.** On an AYN Odin 3 (Adreno 830, Turnip Gen8) the main menu and the shooting ranges render as on the Switch, at 90 to 110 fps with a 120 cap (display pacing, every cap from 20 to 120; 60 by default). In the first mission many textures draw pink or striped (see Open).

## Builds

| Version | Module | Build ID |
|---|---|---|
| update v196608 (1.3) | `main` | `4eea2970df38ece1cb72df182c8cc474` |
| update v196608 (1.3) | `subsdk1` | `2c35246689bc9c3d21b19cebedd74646` |
| update v196608 (1.3) | `sdk` | `204eaef83fe5e5617d0787c8ef01a080` |

`subsdk0` (GLSLC) is not loaded: the host supplies what main takes from it.

## What it needed

| Change | Where | Why |
|---|---|---|
| `DM_NVN_CMD_OVERFLOW_HOST` (profile `option`, on by default through `recommend`) | `dm/gfx/nvn/hle_nvn.c` `cmd_alloc_keep` | The game records its G-buffer pass setup (four colour targets and the depth target) once at load into a 1 KB slot sized for the Switch's command encoding, and submits that handle every frame. The host's records are larger, so the render-target record overflowed; the game's memory callback answered with memory from its per-frame command ring, the slot's JUMP led there, and a few frames later the ring was recorded over. From then on the geometry drew depth only, and the deferred lighting read a G-buffer left from the first frames: smeared surfaces, flat grey walls, a slab in the sky. With the switch, a recording that outgrows its memory continues in a host segment, reclaimed when the game hands the slot's memory out again (13 segments, 3.3 MB, steady). |
| Copy strides reset at each command buffer (`DM_VK_COPY_STRIDE_RESET=1`, this game's "Magenta texture fix" option, on by default here and off for every other game) | `dm/gfx/vk_android/vka_exec.c` (`copy_stride_start`) | A copy that names no row stride used the previous command buffer's: the 1024x1024 ASTC copy read its rows at 480 bytes, and the texture came out magenta. Found by ridhanwara (#18) on an Adreno 740. |
| `pso_async=off` (`recommend`) | `game.tsv` | Draws skipped while their pipelines built in the background (about 28,000 on a cold start) left the front end's lighting black and blown out for good. |
| `mem_used 0x8000000` | `game.tsv` | 124 MB of modules is more than the provisional used-memory report; the game's heap request failed without it. |

## Files and shaders

- Textures stream from `envs/blobs/install_blob.pc_textures` and `SP_blob.pc_textures` (the update's RomFS); 128×128 placeholders until the full mips arrive are the game's own behaviour.
- The shader split reads the Asura shader packages; the pack's SPIR-V modules all pass `spirv-val` for Vulkan 1.3.

## Not taken over

SwitchUNative also has a "Foliage fix" (`DM_VK_VB_REPACK`): it copies every vertex stream whose stride or an attribute offset is not a multiple of 4. It is not here. An 18-byte stride is legal in Vulkan, so the copy hides a flicker whose cause is not known (seen on one Adreno 830 with Turnip); it adds CPU work to each such draw; and its copy can be written while an earlier frame still reads it.

## Open

- **Pink and striped textures in the first mission** (the rocket, aircraft, crates, soldiers, rocks; green water reflections), in every build so far. Checked and right:
  the .nup on the device (same md5 as the PC's), the game's reads of `envs/blobs/install_blob.pc_textures` (byte for byte, `DM_FSLOG_HASH`), the staging data of
  about 4,000 buffer → texture copies (whole levels, tight rows, no zero blocks at record time) and dumped BC1 images (`DM_VK_IMG_DUMP`, clean normal maps).
  No effect: snapshotting the copy sources, the replay worker off, a 30 fps cap, `DM_CORE_LOCK`, mirroring copies into CPU_NO_ACCESS pools, `tex_flush_upload` /
  `tex_dirty_upload`, `DM_VK_TEX_TRACK=0`. Next: the ASTC 6x6 colour textures (NVN 0x8b, 0x7d) and which image a broken draw samples.
- No bloom or lens flare around the sun (a flat disc; darker blotches where the flare's ghosts would be), and one flicker on very fast camera turns.
- A full campaign mission and the co-op/multiplayer menus (offline) are not checked yet.
