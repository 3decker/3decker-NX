# PRAGMATA (`0400C76024710000`)

A Switch 2 game: update v196608, SDK 20.5.15 built for the Switch 2 (`Ounce`), NVN2. Capcom's RE Engine, with Havok and Wwise. Modules `main` and `sdk`; `subsdk0` and `subsdk1` (C / libc) are not loaded. It plays on the Mac: the title, a new game's intro (the ship, the tower and the lunar base; last run on chain `79939b004bb5`) and, with the save those runs left, walking through the station's first rooms (chain `d24f05cf9d78`). Tested on an M4 Pro (48 GB) only.

## What it needs

| Setting | Where | Why |
|---|---|---|
| `mem_reserve 0xA28000000`, `mem_alias 0xA00000000`, `mem_stack 0x10000000`, `app_pool 0x240000000` | [`game.tsv`](game.tsv) | the Switch 2's 9 GB pool; `main` sets a heap. In its first 15 s the game's regions reach alias +38.41 GB, one request of 32 GB among them: see [Address space](#address-space) |
| `sys_resource 0x1400000` | `game.tsv` | the NPDM declares 20 MB, so virtual address memory is on |
| `modules main sdk` | `game.tsv` | `main` takes nothing from the two subsdks that the host does not supply |
| `romfs_marker re_chunk_000.pak`, `zip_store .pak:.metallib` | `game.tsv` | the RomFS is three RE Engine PAKs (12.86 GB) |
| `shader_groups re_chunk=sdf` | `game.tsv` | the shaders are [SDF definitions inside the PAKs](../../../docs/reference/shaders.md#sdf-definitions-in-re-engine-paks) |
| `depth_mode zero` | `game.tsv` | the game calls `nvnDeviceSetDepthMode` with near = 0 |

There is no game-specific patch and no rewriter cut. The profile is the NSP script's guess from the survey, unchanged; only v196608's build row exists, and the base game has not been run.

## Shaders

36,779 in [`shader_map.tsv`](shader_map.tsv): 18,406 pixel, 10,829 vertex, 6,880 compute, 539 mesh, 62 domain, 33 hull, 30 geometry. On chain `dfd5e3048b0b` all 36,779 build and none is lost; a full Mac build with nothing cached took 82 minutes with 10 jobs on the M4 Pro (other work running beside it for part of the time), 39 minutes with the Metal compiles cached.

- Resolved on chain `ed49d5de5fe9`: pixel shader `c4ac3ca598cea32e` built, but a render pipeline with it ended Apple's compiler service, with each of its three vertex shaders (`02721ccb12f9f810`, `467d5368b677b114`, `7a8f2da68bafd2d3`): `XPC_ERROR_CONNECTION_INTERRUPTED`, a fatal error under `llvm::MCObjectStreamer::emitInstruction`. A jump Apple's GPU compiler cannot encode: the mask of a tested bit 0 is now written without its compare. Checked offline and through the compiler service on its translation (macOS 26.6.2, M4 Pro), and in a full Mac build on macOS 27.2 on an M6 (chain `02a94e855ee3`, this change on an earlier main): all 36,779 shaders, the pipeline prebuild of all 48,957 pairs with none failed, and a run on a fresh save from the first-start screens through the title into the intro on the ship, with no new red line. A `prebuild_failed.tsv` written before lists the pairs until the library's stamp changes.
- Resolved on this chain: 65 shaders with FRND of a half, 24 pixel shaders reading one handle as a texture and as an array (their alpha test entry points failed with them), 2 domain shaders under [the one-lane subgroup rewrite](../../../docs/reference/shaders.md#subgroup-operations-rewritten-for-a-one-lane-subgroup), and 21 on three instruction forms; on `dfd5e3048b0b`, pixel shader `4a9d4507eea6c837` with IPA at an offset and the barycentric coordinates.

## Android library (3decker-NX, 2026-12-24, offline only)

Prepare stopped on this game because some shaders did not build (report #476: 548 of 36,649; 493 were mesh programs whose layout was refused, fixed in 1.7.1). What was left, and what the offline work found beside it, all in the Vulkan step (`vk_android_build.py`, `vk_android_spv.py`); the translator itself is unchanged:

- **Size queries of a separate texture** (55 shaders): `separate_size_queries` loads the image itself, not a sampled image.
- **Five mesh programs** with stage memory forms the translator refuses: a scratch area of the program's own, its per-vertex values read back, and four indices stored in one word (`mesh_code`, `mesh_plane_loads`, `mesh_packed_indices`).
- **The primitive id** 490 mesh programs write: 239 of them are drawn with the 247 pixel shaders that read it. It goes to those as a per-primitive value at location 30 (`mesh_primitive_id`, `primitive_id_input`), which the mesh draws through compute carry too; the `PrimitiveId` built-in is one that path refuses. The other 251 do not write it, so they stay on that path's indexed draws. All 535 mesh programs convert for that path and the results pass `spirv-val`.
- **Storage buffers with no slot** in 111 compute shaders and, in a sample, about one pixel shader in eleven, found only because the build counts them: they validate, but the buffer was bound empty, so its reads gave 0 and its writes were lost (indirect dispatch sizes among them). The address is a pushed one plus an offset in the shader's constants, and the offset had been taken for the base (`constant_storage_bases`). Five shaders still have one: compute `3d40d775cb1832b1`, `b1bd0e8e0f7a027a`, `b8a145564fa76a69`, `f7c2fd1326ecf58c`, pixel `d337d06bc379f46e`.

The forms are described in nxnative's `docs/reference/shaders.md` (MIT). A build of the whole game on a PC (vk chain 9f1f2bd7d813): 36,649 of 36,649 shaders, 50,728 modules, all valid for `spirv-val`, a 1,392 MB library.

Known and left: eight pixel shaders are drawn with mesh programs and with a vertex shader, so their per-primitive value stays per vertex (the build prints them). 334 shaders (311 compute, 23 pixel) need 64-bit image atomics (`VK_EXT_shader_image_atomic_int64`); a driver without them leaves those passes out. Nothing here has run on a phone.

## First phone run (3decker-NX, 2026-12-24)

On a Galaxy Z Fold6 (Adreno 750, Turnip) the game started and held 60 fps, but the picture stayed black for over a minute and buttons changed nothing seen.

- **Its movies could not decode.** `[RED] movie: AVC has no SPS / PPS, no pictures`. The game's player passes the parameter sets to `InitializeH264Decoder` (`main+0x46d97e4`, `main+0x46d98fc`) and nowhere else: `h_cv_h264init` / `h_cv_h264init2` (`hle_codec_video.c`) took no such argument and gave the decoder none. All 88 MP4s of 200 kB or more in the PAK's blocks are H.264; of the 12 smallest, looked at packet by packet, 11 carry their parameter sets in the `avcC` box only. Both forms pass them on now. Checked on a PC with three of the movies through the Android packet code; on the phone the opening scene now shows.
- **Open: whether the black picture was the movie.** The log has no line of skipped draws or missing shaders, and the presses changed nothing, which fits a game waiting on its first movie; it is not shown. `DM_LOG=codec,draw,perf,present` and `DM_CODEC_STATS=2` tell: the packets and pictures of the movie, and each storage buffer binding left out (`storage buffer not bound`).
- **Half the geometry was missing, with 51 % of the draws skipped** ("guest memory the GPU cannot see", 323,034 over 300 frames). On Android a sparse pool's addresses are a page table only. Textures went through it, and storage buffers in one physical piece; vertex streams, index buffers, uniform and texel buffers, texture copies and the table for addresses loaded from memory did not, storage buffers in several pieces were refused, and nothing asked for the GPU memory behind a vertex or index address. All of them can resolve through the page table now, and a range in several physical pieces is shown by a sparse buffer bound to those pieces (`vka_mem.c`, "GPU buffers in a virtual pool"; `DM_VK_VWIN=2` turns only those off). All of them do by default for this game (`DM_VK_VPOOL=511`; 1, vertex streams and index buffers, for other games). In a phone run with 511 (2026-12-24) the title showed Earth and Moon whole, and the new game's first scene the ship, the station and the crew, which no run with 1 had. The skipped draws' addresses were not in the log, so that they lie in the sparse pool is inferred from the code.
- **Open: a GPU hang on loading.** With every operand resolved (what is now `DM_VK_VPOOL=511`) the GPU stopped as the title or first scene loaded, in three runs of three, with the sparse buffers on or off; the build before it passed the same place in one run. In each log the first unfinished submission is compute work of queue 2, but the queue 1 submission it waited for had been cut there and its first part handed to the same Vulkan queue just before, with no timeline value: the timeline stops at the compute submission whichever of the two does not end. So neither `33a2d21b25f43392` nor `15cf20c56d6b0792`, the first dispatches of those submissions, is shown to be the cause.
  - Inferred: the graphics part. In the build that passes, shaders of the GPU culling (`251426e9d44fd558`, `8c48c7ffd257c63d`) had four buffers unbound each (its log), and uniform buffers in the pool read zeros (from the code), so they had little to do. Their lanes take work from a queue in a buffer and go on until its count of open entries is 0; nxnative reports the same shaders never ending (its issue 2664, cause open there too).
  - `33a2d21b25f43392` walks a tree of boxes by skip links and repeats for ever if a link does not point past its own node (a zeroed node). It has no barrier or atomic. No log shows that buffer yet.
  - **Confirmed on the phone (2026-12-24): endless loops.** With limits on the loops of those shaders (`DM_VK_LOOP_GUARD`, on for this game) both runs passed the point of the hang, and the log named the shaders that met them: `251426e9d44fd558` and `a39d5e8748386dea` (`DM_VK_VPOOL=1`, frames 8623 and 9722), those and `12a52b683eec95c1` (511, frames 1852 to 1884). Both lost the device later: the first as the first playable area loaded, the second 60 frames on, in or after a dispatch of `a39d5e8748386dea` (`DM_VK_CRUMBS=2`).
  - What the wait does (read in the four modules): a warp adds 1 to the count at +2052 of the queue when it takes objects and takes 1 off when none are left; +2048 counts waiting entries, +2056 / +2060 are the read and write positions, the 512 slots lie before them. A lane leaves when nothing waits and the count at +2052 is 0 or less. Every access to the queue is an atomic, so there is no plain load for a compiler to move out of the loop. Entries are taken with an atomic minimum with 0 and put in with a compare-exchange on 0.
  - Ruled out from the code: the miscompile nxnative found in these four shaders (issues 2664 and 4213: eight reads of the mesh header taken from the wrong buffer, which sent the same loops to their cap). This library has all eight as reads through the address.
  - Two faults of the first limits, found in the code: these shaders leave their main loop only by returns, so the block after it is `OpUnreachable` and the cut went there, which is undefined; and a nested loop's count started again on every turn of the outer one (16,384 times 16,384 turns). The cut now returns, and all loops with barriers share a total of 32,768 turns.
  - A cut dispatch leaves counts in the queue that nothing brings back to 0, and the next one on the same buffer then goes round too. No dispatch in the hang lists clears it. The queue is now cleared before each of these dispatches (`DM_VK_QUEUE_RESET`), which changes nothing if the one before ended well.
  - **What the long loops are (run of 2026-12-24 with 511 and `DM_VK_QUEUE_RESET=3`): warps that wait.** Every queue started and ended with nothing waiting and no warp at work, also after a cut dispatch, so neither a dirty queue nor bad mesh data is behind them. Only the queue's own loop met its limit (bit 0 in `251426e9d44fd558`, 1 in `12a52b683eec95c1` and `a39d5e8748386dea`, 6 in `8c48c7ffd257c63d`), never the ones over an entry or its clusters. A warp without objects goes round until every other one is done, and each turn adds 1 to the read position whether or not anything waits: about 1,000 reads in a good dispatch (128 warps, 8 turns each), 0.86 to 1.99 million for 50 to 210 entries in a bad one, close to 128 times the limit of 16,384 turns. So in those the waiting warps left only when they were cut; that they keep the ones with work from running is inferred. A runaway read position loses nothing: slots are taken by its value modulo 512, and an entry is found after at most 512 pops of all warps together.
  - **Changed: the wait is bounded** (`DM_VK_QUEUE_EXIT`, 256 looks in a row at an empty queue; `vka_spvpatch.c` `vka_spv_queue_exit`, at load, no new Prepare). No entry can be left behind: a push is counted before its warp looks at the count again, so the warp that looks last sees 0 only when the ring is empty. A pop also looks at up to 16 slots for a filled one, and leaves the read position alone when nothing waits. Checked with a model of the queue under fair and unfair scheduling (`t_queue_exit`, 5,760 runs) and with a reduced shader on two desktop GPUs: every entry worked on once. The same runs show what leaving too early costs: at the first empty look up to 17 times the time, as a warp that left before the first push does not come back. **Run on an Adreno 750 (2026-12-24):** no limit met, 93 to 652 reads for 87 to 126 writes, the title about 85 s after the start (it was about three minutes), the intro complete, and past the point where the run before lost the device. In the first playable area 0, 1, 64 and 256 give the same frame time.
  - The clear before each dispatch was not needed in either run and is off since (`DM_VK_QUEUE_RESET=0`): its barriers took 2 to 14 ms of GPU time a frame. `DM_VK_QUEUE_RESET=2` logs the counts without clearing. The queue words a hang report prints can be older than the GPU's own (its cache is not written back when the device is lost).
  - Storage buffers whose size the game does not give are bound 64 MiB far. Two lists here (`0x6d8c817000` and the next, in the run with 511) lie 80 MiB apart, so they may be longer. `DM_VK_VPOOL` bit 512 binds 128 MiB; off by default.
  - `33a2d21b25f43392` (the tree walk) has not met its limit in either run.
  - To find which operand brings a fault: `DM_VK_VPOOL` 1, 3, 7, 31, 127, 511. `DM_VK_HANG_DISP=2` lists the work in the order it reached the queue.
  - **Open:** that run went at 1.3 to 6 fps in the first scene (GPU 140 to 960 ms a frame) and ended with the GPU not answering, about three and a half minutes into the new game.
- **Mesh geometry lost for a frame.** One batch asked for 131 MiB of the 128 MiB the device can bind (`maxStorageBufferRange`), once in each of four runs; the batches were then halved and it did not come again. This game now starts with batches of 64 draws (`vka_memu.c`; `DM_VK_MESH_EMU_BATCH=128` for the old size). Not run on a phone yet.
- **The loop limit of `251426e9d44fd558` at the end of a long run** came one frame after `DM_VK_QUEUE_EXIT=0` was set for a comparison: that switch turns the bounded wait off, so its queue loop (loop 0) meets the limit again, as before the fix. No run with the default of 256 has shown loop 0. `8c48c7ffd257c63d` met its limit in a run before the bounded wait too.
- **Open: waits of queue 4 released after 200 to 800 ms** (`a GPU wait parked queue 4`), from frame 4719 of one run and 6159 of another. The later runs are shorter than that, so they do not show it gone. In the first the waits began 19 frames after a split GPU profile ended.
- **Pixel shaders: 135 of 227 ms in one pass (first playable area, Adreno 750 with Turnip, 2026-12-24).** The pass has 10 draws of 160 vertices (`48f734286789fee2`: screen tiles, each vertex tests its class's bit in the tile's mask) into the G-buffer; the pixel shaders (`4677fd9a4caac3f3` 41 ms, `44fb486a4cc95059` 38, `8a47660835959933` 34, `a37ad60934c8deea` 21.5, `404186fe590ba5f9` 11) read the pixel's material number from an image and shade it.
  - **Cause (read in the modules; the cost is inferred from it):** each finds the lowest material of its warp and the lanes that share it with 2 x 32 reads of one lane each, written as shuffles of lane `(lane & ~31) | k`. Turnip has no shuffle instruction: its compiler makes each one a loop of rotates, a turn for each distinct distance, here 32. That is some 2,000 turns a pixel before any shading. All the slow shaders of that draw kind have 64 of them, `93590d7bd6125d1c` has 32, the G-buffer's own material shaders none.
  - **Changed, and seen on the phone:** those shuffles become broadcasts in this game's pixel shaders (`DM_VK_HALF_BCAST`, before only task and mesh shaders). The same scene went from 3 to 8.2-8.4 fps and the GPU from 227 to about 110 ms a frame, the picture correct.
  - **Quad swaps gave a wrong picture (off, `DM_VK_QUAD_SWAP=0`).** Every material shader also reads its quad neighbours for derivatives through shuffles of `lane ^ 1, 2, 3` (26 to 66 calls in the ones looked at). As quad swaps the character came out black with bright specks and the title almost black on the phone, though two desktop GPUs at 32 lanes gave equal results. **The cause is not known.** Every call gives a constant 1 or 2, so the lanes asked for are the same, and Mesa's source shows no fault; what it does show is that a quad operation makes the driver run helper lanes in full quads, which a shuffle does not.
  - **To try: `DM_VK_QUAD_SWAP=2`,** the same reads as relative shuffles (`OpGroupNonUniformShuffleXor`): one instruction in ir3 too, not a quad operation. A correct picture would put the fault in the quad operations or their helper lanes, a wrong one in this rewrite.
  - **To try: `DM_VK_LAST_LANE=1`.** Each material shader shares a value from the last active lane of each half (its leader; `8a47660835959933` twice, once inside its loop over materials) with a shuffle that is still a loop of about 32 rotates. It becomes two reads by lane (`vka_spv_last_lane`). Two of the shaders looked at closely (`873910fcd88f60ce`, `93590d7bd6125d1c`) use the same helper another way and keep the shuffle.
  - **To try: fewer pixels.** The game draws 768x432 for a 1536x864 DLSS output in every run, at 3 and at 8 fps alike, so no dynamic resolution was seen. The host answers the game's question for the input size with one size per method; `DM_DLSS_FACTOR=3` answers 512x288 (4/9 of the pixels, softer). Whether the game asks is not known: the log says `DLSS input size asked for` if it does.
  - `10e0a286118d384e` (8.8 ms) is the full-screen lighting: shadow map taps in loops, marches through the depth buffer and a loop over the lights of a cluster. It has one neighbour shuffle and no last-lane one, so only `DM_VK_MERGE_IFS` (28 ifs) and fewer pixels touch it.
  - **To try: `DM_VK_MERGE_IFS=1`.** A guest instruction under a predicate is an if of its own here; in `8d1ae773fe8e8411` 491 of 627 ask what the one before asked. A driver makes such small ifs into selects, so the work under a false predicate is always done. Merged, `8d1ae773fe8e8411` has 136 of them. Off by default: the gain is not measured, and a driver may round a fused multiply and add another way.
  - Not the cause: the pool table. A material shader looks its record's pages up once or twice and keeps the entry; each of its 79 to 201 loads then costs a compare, two selects, a 64-bit add and a mask.
- **Mesh geometry lost for a few frames.** One submission went from an arena of under 35 MiB to 55, 85 and 88 MiB in frames 5845 to 5847, and a rise is known only after the frame that lost it. The arena starts at 128 MiB for this game (`DM_VK_MESH_EMU_START_MB`), the most the device binds; it reached that size anyway.
- **Open: GPU waits released early.** `a GPU wait parked queue 4 for 250-800 ms: its producer did not come`, 16 times, at a limit of 200 ms with frames of 300 to 1,000. Whether the producer was late or never comes is not known: `DM_VK_EVENT_PARK_MS=1500` tells.

## Address space

RE Engine asks for 32.00 GiB (the request returning to `main+0x12de5a4`) and 6.27 GiB (`main+0x14cda60`) of address space as it starts. The profile had the 4.375 GiB alias region of an iPhone, where the first request cannot be met; nxnative's notes (MIT) describe the result on iOS with that size, a SIGSEGV at `main+0x788f0`, and runs that got past it into the opening with a 40 GiB region.

- **Change (3decker-NX, 2026-12-24, not tested).** `mem_alias 0xA00000000` (40 GiB), `mem_reserve 0xA28000000`, the sizes of the three other RE Engine games here (`0400101024F7A000`, `0400A58024718000`, `0400CA902660C000`). It is address space, not memory in use.
- **No effect in the Android app today.** The app does not carry this profile (no `readiness.tsv`, not in `nxGames`): Prepare makes a profile from the dump (`scripts/android_profile.py`), which gives a 39-bit program with virtual memory a 64 GiB region, and this game's NPDM is one (address space type 3, 20 MB of system resource). So the fault with the small region is not expected there. The sizes matter for this profile on a PC, or if it is ever bundled.

## Driving it on the Mac

`python3 scripts/build_ipa_from_nsp.py <folder> --platform mac` builds the Mac shaders and the host and prints the run command. In a window, `DM_PSO_PREPARE=0` skips the prepare step, which otherwise builds 48,957 pipelines before the first frame. The title is up about 90 s after boot; through `DM_CTL`, `A` (title), `A` (New Game), `A` (Standard), then left and `A` (Yes) start a new game, which plays its intro (the ship, the tower, the lunar base). With a save from an earlier run the same presses put the player in the station, where the left stick walks; which menu entries they chose there was not looked at.

Measured on the M4 Pro, in a 1920x1080 window: 60 fps at the title, 44 to 52 fps walking through the station's first rooms over four runs, with pipelines still compiling in the background. Whether the game's own target there is 60 or 30 is not known.

## Found on this game

- [NVN2 stage constants and wide image reductions](../../../docs/reference/shaders.md#nvn2-stage-constants-and-wide-image-reductions). Both build in the Android library now ([Android library](#android-library-3decker-nx-2026-12-24-offline-only)); whether a phone's driver has the 64-bit image atomics is open.

- A registered build without the profile's DLC stops at the shader split: resolved; `re_dlc_000.pak` holds 45 of the game's shaders, which are now the game's rows in `shader_map.tsv` (36,779 shaders with the DLC, 36,649 without).
- Compute dispatches past the pipeline's thread limit: resolved, found offline (no M1 or M2 run): 73 of its 255 compute shaders above 384 threads (69 of them 1,024 threads) took more registers on `applegpu_g13s` / `applegpu_g14g` than their size allows, so on an M1 or M2 their dispatches ran nothing; with the local size on the kernel all fit, and the M4 Pro's code is unchanged. What each draws is not known.
- H.264 parameter sets past the eighth argument: its opening movies. In 3decker-NX the two older `InitializeH264Decoder` forms, the only ones this game imports, still dropped them (see [First phone run](#first-phone-run-3decker-nx-2026-12-24)).
- More than 1,024 mapped runs in a sparse pool: the GPU hang 3 to 4 minutes into the intro.
- Pages changed under a buffer the GPU still uses: absurd indirect dispatches and a hang while it maps and unmaps sparse pages.
- A sparse pool's runs replaced in two steps: mesh shaders `765e6d9d2588ce70` and `5aab38bb5ba67ef7` bound to a dummy buffer for a frame.
- Queue builder size getters: read after `SetDefaults` as it makes its queue.
- Float blend clamp: it sets 1.
- A sync never fenced since its Initialize is signalled.
- The provoking vertex is the first: it sets mode 0.
- A 1D array texture uploaded as its layer count of rows per layer: its light-profile lookup table.
- A loop exit's subgroup block run by the lanes of every iteration together: resolved, found offline: compute shader `607ceeefb9478700`'s warp-aggregated `SURED.MIN` mixed keys, and 11 other compute shaders have the same shape. No picture has been traced to it.
- [Touch gestures recognized from the touch points](../../../docs/reference/services.md#touch-gestures-recognized-from-the-touch-points).
- [SDF definitions in RE Engine PAKs](../../../docs/reference/shaders.md#sdf-definitions-in-re-engine-paks).
- Pool tables that held only their own texture type: Cabin's monitor face (sprites read as 2D arrays) and every cube map read by handle.
- Integer outputs told by the pipeline's targets.
- Mesh shader per-primitive system values: the primitive count overwritten, the primitive id lost.
- Mesh shaders that also address their vertices as records.
- Mesh shaders that read their own outputs back.
- Threadgroup stores in warp-synchronous code.
- FSETP / ISETP pairs on their own accumulator, and IMAD's B.
- The shared compare-and-swap loop retries with the value it got.
- Ampere forms with a handle in a register, and SURED's other operations.
- [Ampere BMSK and the read of a covered pixel](../../../docs/reference/shaders.md#ampere-bmsk-and-the-read-of-a-covered-pixel).
- A guard band cull in every vertex shader (0x80d).
- MEMBAR is a fence, not a barrier.
- NVN2 compute's second push block holds buffer entries: the hang at frame ~1,300.
- NVN2 graphics stages' buffer banks (c\[25\] to c\[29\]) are push blocks: the black title and structures: the root cause.
- Uniform words read through a buffer address (cx).
- [Pixel `c0 + 0x620`: the sample index and GLSLC's sample position table](../../../docs/reference/shaders.md#pixel-c0--0x620-the-sample-index-and-glslcs-sample-position-table).
- Global memory at a storage buffer's address on some paths only.
- Bindless constant buffer handles in the hardware's layout.
- Handles a shader computes index the pools: 65,241 deleted texture reads in 8,630 shaders, the intro a saturated cyan.
- A handle loaded from memory on one path only: compute shader `02e1292114121308` did not load.
- 64-bit image max and min (SURED.MAX.U64).
- One handle read as a texture and as an array: 24 pixel shaders did not compile.
- FRND of a half (FRND.F16): 65 shaders did not translate.
- Ampere forms met on PRAGMATA: 21 shaders.
- [Subgroup operations rewritten for a one-lane subgroup](../../../docs/reference/shaders.md#subgroup-operations-rewritten-for-a-one-lane-subgroup): two domain shaders.
- A base the GPU compiler cannot encode cost the whole offline archive: three bases with pixel shader `c4ac3ca598cea32e`.
- Reads past a storage buffer bound by address: the colour wash in the R53 hangar ([GitHub issue #2618](https://github.com/seedds/nxnative/issues/2618)). The GI voxeliser `ef4ad01151918469` read past the one run mapped at the base of a sparse pool; its reads past the bound memory now give 0. Open: the hangar retest (no save near it here).
- IPA at an offset, and the barycentric coordinates: pixel shader `4a9d4507eea6c837` did not translate; NVN2's sample position table is signed from the pixel centre.

## Open

- `[RED] nvnCommandBufferSetFloatBlendClamp 1 …: Metal stores infinity`, once: the game asks for float blend results that overflow to become the largest finite value, which Metal cannot do (Float blend clamp); a platform limit, and no frame has been seen to differ.
- `[RED] stage 5 cb1 has no uniform buffer bound: shader 9d5de89b049f5915_b`, once: not a fault of the host. The game leaves the slot unbound, and the shader bounds each read of a slot by the size in its handle (`index < size`, the handle row the host writes: 0 for an unbound slot), so the read gives 0 as it does on the console. The line reports the unbound slot, which the host cannot tell from a missed bind; it stays.
- `[RED] queue 4: an event wait has held it 8.1 s`, once in one run, as the game left the title: the wait sat inside a frame of 11.9 s, 11.6 s of it 29 pipelines compiled at first use (the run skipped the prepare step), so the producer's submission was late, not missing. Not seen in the two runs after it.
- The shader under [Shaders](#shaders).
- How long the prepare step's 48,957 pipelines take on a first start has not been measured. A `pso_manifest.tsv` has not been recorded. Combat, later areas, a long session and iOS are not tested; the alias region above has no iPhone answer.
