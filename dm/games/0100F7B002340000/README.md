# FIFA 18 (`0100F7B002340000`)

> **3decker-NX:** profile from [peanuts-native #98](https://github.com/igawa6/peanuts-native/pull/98) (83fc63f3, by kenccc; an open pull request, GPL-3.0-or-later). **Most reports are of problems (15 that it works, 30 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native with an AYN Odin 2 and a Retroid Pocket 6.
>
> - **Only the base game 1.0.0 (`v0`) is accepted, without an update.** The game's updates (request #579 has `v458752`) have other code: this profile was never tried with one, and its `game.tsv` lists none.
> - Known fault, on every driver tried: some faces in the kit preview and in close-ups show wrong textures. On Qualcomm's own driver the crowd can be black in the first match.
> - The EA archive reader and `image_raw32` it uses were already in this app.
> - nxnative's list of pipelines recorded on a Mac is not here: 97 of its 106 programs are not in this shader map, so it was probably recorded on another version of the game, with other shaders.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game 1.0.0 (v0), no update tested. SDK 3.4.0, NVN. EA's FIFA engine for the Switch (EA basekit: AssetStream, the RNA renderer `fifarna`, Apt UI, EAThread). Modules `main`, `subsdk0` (NVN's GLSLC, which `main` imports but never calls: `nn::gfx::detail::GlslcDll` is linked and unused) and `sdk`. The RomFS ships `fifazf.nss`, an unstripped ELF of `main` (symbols and DWARF), which makes every crash report and every disassembly readable by name.

Uses the EA BIG4 reader of `shader_split.py` (its shaders) and the profile key `image_raw32` (the close-up kits and faces).

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 15 reports of 4 or 5 stars from 13 device models** (Adreno 830, Adreno 650, Adreno 735, Mali-G57 MC2, Mali-G615 MC6, Adreno 644 and others), app 1.8.3 to 2.1.0. The longest run is of 54 minutes. The last 8: #4574, #4727, #4828, #5134, #5176, #5963, #6753, #7247.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 30 reports**: 5 that it closed or got stuck, 19 of wrong graphics, 4 that it is slow, 2 that it could not be prepared. 14 device models sent only problems.

## Status

**Plays whole matches at 60 fps on Turnip and on Qualcomm's system driver; faces in the kit preview and in some close-ups are wrong on both (see Open).** What ran ([Tested on](#tested-on)):

- AYN Odin 2, docked 1080p, default settings, `image_raw32 on`, a fresh pipeline cache before each driver's run (the run posted on pull request #98, 30 Nov 2026):
  - Import and Prepare on the phone, base game only: 16 min 5 s, no errors. The import took 910 s; Prepare took 55 s. Its targeted split read only `datax.big` (3 s) and gave 330 shaders, byte for byte the profile's tables (`sh_irradiance_prefilter.cs` `ad6448a83337e2ef` included). All 330 translated, and the 363 SPIR-V modules pass `spirv-val`.
  - On each driver, a whole Kick Off match (6-minute halves, about 10.5 minutes of play) plus the menus, training, the walkout, replays and celebrations: no crash, no `VK_ERROR` or device loss, no failed pipeline. The menus' text, the training arena, and the players, crowd, shadows, pitch and HUD in matches are right. The players show in replays, celebrations, the walkout and the goalkeeper's camera on both drivers.
- Retroid Pocket 6, 17 Nov 2026, test builds from before the host changes were split out: the menus with their text and whole matches at 60 fps at 1080p (docked; GPU about 10 ms a frame), with the players, crowd, shadows and rain right, on both drivers. On Turnip T30 the replays, celebrations, training, the goalkeeper's camera and the kit preview's faces were right as well; on Qualcomm's driver 0676.53 they are open items.

Frame rate: the game's own pacing (60 fps in play, 30 in replays and cut scenes). The profile offers no cap. On the Odin 2 (60 Hz panel; SurfaceFlinger's present intervals over each run of about 17 minutes, menus and replays included):

| Driver | Median | p95 | p99 | Slowest | 15 s windows, median / lowest | Game speed |
|---|---|---|---|---|---|---|
| Turnip 27.0.0-R2 | 16.67 ms | 16.67 ms | 33.33 ms | 366.7 ms | 56.9 / 47.7 fps | 1.00x (6.25 match minutes in 50 s) |
| Qualcomm `1a285a84ae` | 16.67 ms | 16.67 ms | 33.33 ms | 383.3 ms | 56.9 / 47.6 fps | 0.98x (6.50 match minutes in 53 s) |

With 6-minute halves, 6.25 match minutes take 50 s at full speed.

## Tested on

- AYN Odin 2: Snapdragon 8 Gen 2 (QCS8550), Adreno 740, 16 GB, Android 13 (API 33), 60 Hz panel. Turnip 27.0.0-R2 (`Mesa 27.0.0-devel (git-2648b2059f)`, Vulkan 1.4.367, through `DM_VK_DRIVER`) and Qualcomm's system driver (build `1a285a84ae`, Vulkan 1.3.128). Test app built from `dev` `ccce9f15` with this profile (build `53b4b25bbd39`).
- Retroid Pocket 6: Snapdragon 8 Gen 2, Adreno 740. Qualcomm's system driver 0676.53 and Turnip T30 (`26.3.0-T30-1.4.359`). Test apps built from this profile and the host changes it uses, before they were split into their own pull requests.

## Builds

| Version | Display | `main` | `subsdk0` (GLSLC) | `sdk` |
|---|---|---|---|---|
| `v0` | `1.0.0` | `36cffaaac1363c53a9aafb9488b502cd` | `83af90f1f9f3551423636eff2f123f00` | `a26029f675095f3910c45a9fef585bbc` |

## Files and shaders

- RomFS: EA BIG4 archives (`data0` … `data7`, `datax`, one per language, with `.bh` tables beside them). Their members are chunk-compressed (`chunkzip`, `chunzstd`); `datax.big`'s are also EASF-encrypted.
- 330 shaders (160 vertex, 160 pixel, 10 compute) from 189 NXSHADER effects (`.fxo`: an `NXSHADER` header and one whole GLSLC output each, a vertex + pixel program or a compute one) in `data/fifarna/shader.big` and `shaderboot.big` inside `datax.big`. All 330 translate and pass `spirv-val`.

## Memory

- Peak resident memory (`VmHWM`) over a whole match on the Odin 2: 1,527,928 kB (1,492 MiB) on Turnip 27.0.0-R2, 1,209,872 kB (1,182 MiB) on Qualcomm's driver.
- The memory layout (`mem_reserve`, `mem_alias`, `mem_stack`, `app_pool`) is the survey's guess. `mem_used` comes from the size of the Android rewrite (111.5 MB: `main` 86.2, `subsdk0` 14.4, `sdk` 10.9), as its line in `game.tsv` says.

## Found on this game

- **No shader container found:** the shaders are NXSHADER effects in BIG4 archives behind EASF and chunkzip ([reference](../../../peanuts-docs/reference/shaders.md#nxshader-effects-in-ea-big4-archives-behind-easf-and-chunkzip)). `shader_split.py` reads the archive's table, then only the members named `.big` or `.fxo`; the EASF key is found in `main`'s code at split time and never stored.
- **Players and crowd drew black in matches:** `sh_irradiance_prefilter.cs` (the compute shader that bakes the spherical-harmonic lighting, key `ad6448a83337e2ef`) was missing from the map. SDK 3.4's GLSLC writes its control section 0x180 bytes longer than its +0x20 says, and the bytes after +0x20's length (float constants) passed as headerless compute code. `glslc_shaders` takes the output's own section header there (the Trails in the Sky rule, widened to code that starts with a scheduling word). 1 of the 189 outputs.
- **The menus had no text:** the glyph cache (`EA::Text::GlyphCache_RNA`, a 1024x1024 R8 linear texture) is filled first by a GPU copy and then by the CPU through `nvnMemoryPoolMap`. Fixed by the general rule that a GPU-written linear texture follows the CPU's writes once its copy-back has run (`vka_wbfollow.h`, found on Mario Tennis Fever's glyph cache).
- **Close-up kits and faces red with alpha 0, orange shadows:** the runtime texture compressors (`compress_bc1.cs`, `compress_bc3.cs`, `SportsRNA::Utility::DXTBatchJob`) load the composited RGBA8 textures with `SULD.D .B32`, and an `R8G8B8A8_UINT` view returns only the red byte ([reference](../../../peanuts-docs/reference/shaders.md#raw-32-bit-loads-of-integer-storage-images-over-4-byte-textures-of-another-class)). This profile sets `image_raw32 on`.

## Open

- **Faces, on both drivers.** The kit preview's faces: black on Qualcomm's driver (0676.53 and `1a285a84ae`) from a fresh cache; on Turnip 27.0.0-R2, dark and yellow patches on first entry, and other textures (a club crest, magenta, kit stripes) on re-entry with warm pipelines. In close-ups (the walkout, replays, a celebration) a few players' and an assistant referee's faces show other textures (kit stripes, yellow-green) while the others in the same frame are right, on Turnip 27.0.0-R2 and on Qualcomm `1a285a84ae`. On Turnip T30 (Retroid Pocket 6) the kit preview's faces were right. Not looked into: the faces are composited at run time, like the kits that `image_raw32` fixed, and which texture they end up sampling is not known.
- **The crowd drew black for the first match on Qualcomm `1a285a84ae` from a fresh cache**, and right in the next match once the pipelines were cached. Not looked into; one guess is that a pipeline was not ready when the crowd's lighting was first baked.
- **Replays, celebrations, training, the goalkeeper's camera and similar close-up views: the players are not visible, on Qualcomm's driver 0676.53 (Retroid Pocket 6) only.** Turnip, and Qualcomm's `1a285a84ae` on the Odin 2, show them. They are drawn (with the pitch's pixel shaders skipped through `DM_VK_SKIP_FS`, every player shows, textured), but the pitch, drawn after them in the next render pass on the same targets with the same less-or-equal test, covers them. In a normal match the passes come in the same order and the players show, so the players' depth in these camera modes is wrong or lost there. Not yet found which part of that driver's handling of these passes does it.
- Not run: handheld mode (720p), an update, a companion, the Mac, penalty and free-kick cameras, a frame rate cap. Rain was seen only on the Retroid Pocket 6.
- `nvnCommandBufferSetSubpixelPrecisionBias` and `nvnQueueGetTotal*MemoryUsed` / `nvnQueueResetMemoryUsageCounts` are unimplemented (red lines, no visible effect).

## 3decker-NX: two threads get the same block (being tested)

Players' reports #1680 and #2173 (FIFA 23, Adreno 610 and 644: `main+0xf998`) and #1654 (FIFA 18, Xclipse 940:
`main+0xeffc`): a write to 0 on purpose, the small block allocator's own check. The next free block it read was not
an address but text (`NAME0`, `FILE_PAT`): the block had already been handed out and written.

- **Cause (from the code and the three register dumps):** the allocator's lock is `EAThread::Futex`, inlined. It takes its
  word with `ldxr; cbnz <out>; mov; stxr` (or `ldxr; add; stxr`) and no barrier after it, so the reads of the free
  list may be done before the lock is held, and two threads take the same block. The rewriter repaired only the
  shorter form of this lock (`acquire_lock_sites`).
- **Fix:** every exclusive load and store without ordering, in every module of every game, becomes a load-acquire
  or a store-release (`exclusive_order_sites`, [threads.md](../../../peanuts-docs/reference/threads.md)). In 1.9.0 to
  1.9.2 a rule this game's `patches.py` named did it for its `main` alone.
- **Open:** not seen here (the crash never came on the Galaxy Z Fold6), so the players' next reports decide.
  #1899 and #1960 (a jump to a wild address on the main thread) may be the same damage or something else.

## 3decker-NX: stutter on Mali phones when textures are made (being tested)

Report #3752: 520 waits for the GPU in a session, 7.8 s, 15 ms each. The counts read as a game that compresses textures on the GPU (a dispatch writes the blocks, a copy brings them into the texture). Mali phones have no such
formats, so the copy is decoded, and until now the replay sent its work, waited for the GPU, read the blocks back and decoded them on the CPU, once for each copy. `DM_VK_MALI_BC_COPY_GPU` (on in this game;
`0` = as before) decodes them on the GPU in the same command buffer, without the wait. In a synthetic test on a PC (17 copies written by the GPU, a software Vulkan driver) the waits go from 17 to 0 and the
texels are the same within 1 of 255. Not tested with the game, nor on a Mali phone: how much time a frame gets back is not known, and the GPU's own work grows a little. The `replay:` part of a `[longframe]`
line (`waits for the GPU's results`) shows whether waits are left.

## 3decker-NX: letters missing in the menus (on, not tried on a phone)

Reports #3194, #5466, #5712, #5931, #6907 and #7790 (Adreno 6xx and Mali, several drivers) have menus with letters missing. The glyph cache is the
same kind of texture as [FIFA 23's](../01001C8016B4E000/README.md): 1024x1024, R8, linear, drawn by the CPU and read as an image. On a Mali phone's log
it is uploaded again 378 times, 261 MB in all. There `DM_VK_IMG_REG_CPU` keeps the CPU's letters, on by default, and no report of missing letters
in FIFA 23 was found after the version that brought it. That the cause is the same here is likely, not proven. The option (**Missing letters fix**) is on by default
and can be turned off. Nothing has to be prepared again.

Its cost, read in the code of both Vulkan replays and not measured: it makes no image and no copy. It leaves out the mark that a registration puts on a
linear texture, and with it the copy of the whole texture back into the game's memory after the submission. A dispatch, a pass or a copy that writes
such a texture still marks it itself. So a weak phone has the same work or less, as in FIFA 23. To check: the menus with it on and off, and the two screens where the letters went missing.

## 3decker-NX: wrong colours on faces and kits (cause not found)

Reports #1833, #4211 and #4621 (one phone model), #5498 and #6481: faces with the colours of other textures, on four Adreno chips with five Turnip builds.
The logs that came with them have no error line. It is the first item of Open above, which its author also saw on Qualcomm's driver, so one driver alone is unlikely.

What the engine does (read in `vk_android`, and counted in the logs):

- `compress_bc1.cs` and `compress_bc3.cs` read the picture the game composed and make compressed blocks. Buffer copies fill new BC3 textures: the log of
  #6615 (the same game, its first 15 seconds) has about 60 small ones, and those it names have the shader image flag (`0x4`). That these copies carry the blocks of
  those jobs is likely (on Mali the replay had to wait for blocks the GPU wrote, above), not proven.
- **A missing barrier after those jobs is not the cause, as far as the code and the logs show.** `not needed` in the line `dispatches up to frame` does not mean that
  a needed barrier was left out: it counts the barriers that another barrier (often the game's own) made unnecessary, or that passed on to a later dispatch. `compress_bc3.cs` is in that line in #5931 and
  #6907, with 0.0 barriers a frame left for the host to add. Draws, clears and copies all settle what is pending before they are recorded, and so does a submission cut in
  parts. So `DM_VK_DISPATCH_ORDER=1` is not expected to change the faces.
- **What is open (a possible cause, not proven):** those copies stay in the texture's Vulkan image. They are not written to its storage, because
  `vka_tex_b2t_mirror` leaves out textures with the shader image flag (`not mirrored into its storage: texture flags 0x4`). A second texture of the same place and shape
  shares the image and is right. One of another shape (more or fewer mip levels) gets an image of its own, filled from the storage, which still holds what was there
  before: another face, a crest or a kit, as in the reports. No log shows yet that the game makes such a second texture for a face.
- **What settles it:** a short run to a close-up with `DM_VK_SHARE_MISS=1` (a diagnostic: it only writes lines). `share miss` lines with a `gpu-drawn` image of VkFormat 131 to
  138 (BC1 to BC3) and another number of levels would show that it happens. For a second texture with fewer levels, the app
  already writes `begins where serial ... does ... not shared` without any switch (since 2.1.5, the first six), so a whole log of this game can answer that half; the logs sent so far
  are older or cut. Then `DM_VK_MIP_PREFIX=1` is the next try, for a texture with fewer levels than the first. Neither was tried with this game.

## 3decker-NX: other reports

- **Wrong colours on PowerVR (#7479, #7462 and #8345, one phone model, BXM-8-256):** cause not found. The start of #8345 had mods on; a run without them was asked for.
- **Crashes at `main+0xeffc` (#1654, #5935) and `main+0x4e3c4c` (#5894):** all on app 1.8.3, before the lock repair above. No later report of this game has either. That the
  second is the same damage is not proven.
- **#6566 (2.1.0, Adreno 650, Turnip 27.0.0-R2):** the GPU stopped answering and the app closed. Seen once.
- **#6615 (2.1.0, Turnip 25.1.0):** sent as a crash, but its log ends when the app goes to the background, with no crash in it.
