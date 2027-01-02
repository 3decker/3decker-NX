# FIFA 23 Legacy Edition (`01001C8016B4E000`)

> **3decker-NX:** imported with the Polar profiles, not yet tested in 3decker-NX (sin probar). Runs described below are from other apps or devices; players' reports from this app decide when this mark goes.

EA proprietary engine, NVN, SDK 13.3.5. The profile registers base 1.0.0 (v0)
and update 1.0.3 (v196608), packages the update and extracts shaders from v0.
`main` and `sdk` load; no game or SDK rewriter cuts are added.

**Current integration loads a match on the Mac (user-tested).** The real archive
split finds all 386 expected keys and all 386 Mac shader libraries compile.
The reader, structural profile and crash-report API hooks are on current main.
The GPU fixes are limited to the requirements reproduced on current main:
compressed IMAGE copy storage, empty direct grids, nested view offsets and
placed-texture parent residency. The current owner, view cache, heap recycler
and queued residency commits are retained. The upload stress fixture passes
without the PR's separate upload-residency set.
Historical gameplay on the contributor's combined candidate does not validate
this integration.

## 3decker-NX: why the phone's preparation stops (reports #112, #128)

Two gaps of this app's split, found from the code. The first is proven closed on a PC with the
real game (1.0.3); no phone has run a preparation since.

- **EASF keys.** `eabig.key_for` only knew FIFA 18's way (the key name compared in
  `main`'s code, then the key loaded by `adrp`/`add`/`ldp`). This game keeps a key
  registry in `main`'s data (`{name[8], key[16]}`, as the other app's reader below
  reads it), so every EASF member was left out without a red line and the split
  read no shader ("no shaders found"). The split now also tries the registry, in
  every `main` of the split. **Proven on a PC:** given the real 1.0.3 `main` and
  `datax.big`, this app's split opens the archive and finds all 386 shaders (187
  vertex, 187 pixel, 12 compute), the same keys as the profile's map, and the same
  12 compute rows as `shader_facts.tsv`. The game's other files were not scanned.
- **Foreign tables.** `shader_map.tsv`, `shader_pairs.tsv` and `shader_facts.tsv`
  were made by another app's reader: its sources are named
  `datax.big#…#x.fxo#NXSHADER@<program offset>`, this app's split names them
  `/datax.big/…/x.fxo#GLSLC@<offset>`, and the package indices follow each reader's
  order. The phone first compares the maps row by row, which fails here, and then
  by their keys alone (`ShaderLibs.sameKeys`, in the app since 1.9.3). That second
  check passes on the real game's split, so the preparation goes on without **Try
  anyway**; the build finds each record by its hash.
- **The pairs are right as they are.** `shader_pairs.tsv` pairs all 187 vertex
  shaders with one pixel shader, `02272ae66bc21088`. It is a cover, not a mistake:
  that shader reads inputs 0 to 7, which is every input any of the 187 pixel
  shaders reads, so each vertex shader is given a value for all of them whatever
  it is drawn with. This app's split pairs each vertex shader with the pixel
  shader of its own `.fxo`; no such pair lacks an input, so both tables give the
  same picture for them, but the cover also serves a mix of two `.fxo` files.
- **Do not replace the three tables.** They are part of the digest a prepared game
  is checked against: with new ones, a game prepared before says its shaders are
  of another list and asks to be prepared again before it plays. They would fix
  nothing: the keys and the compute rows are the same and the pairs are safer.
- **Still missing:** a player's preparation log (`split.log`: the `shaders:` total
  and any `EA BIG4` red line).

## 3decker-NX: the crash after the controller setup (resolved)

The phone's first boot (1.5.8 test, Galaxy Z Fold6, Balemuni Turnip) loaded the
button files and crashed: `pc=lr=sdk+0x36ee40`, read at 0, from `main+0x13257c8`.
That is the SDK's `nn::oe::DisableCrashReport` described under
[Crash-report call path](#crash-report-call-path-resolved). `hle_oe.c` now takes
over `EnableCrashReport` and `DisableCrashReport` (the host sends no crash
reports). With it the game reached the EA user agreement and its intro at 60 fps
and ran 120 s untouched without a crash; nothing past the agreement was tried.

## 3decker-NX: letters missing in the menus (not yet tried here)

Peanuts Native's pull request #3635 (260d122f, pd-phuc) found the cause on a Galaxy
S20 FE (Adreno 650, Turnip): the game draws glyphs with the CPU into a linear
1024x1024 R8 texture that is also registered as an image, each registration marked
the texture as written by the GPU, and the whole image was copied back over the
newer glyphs. `DM_VK_IMG_REG_CPU` (**Missing letters fix**, on by default for this
game only) leaves the mark out. No preparation is needed again. To check: the menus
with it on and off, "MATCH TYPE" in Kick Off among them. That black characters have
the same cause is not known.

## What it needs

BIG4 archives contain EASF-encrypted chunkzip archives and NXSHADER programs.
The format reader discovers keys from each version's own ExeFS `main` registry
and verifies them against the SHA-256 of the first 32 decrypted bytes. This is
prefix verification, not whole-file authentication. CommonCrypto supplies AES-CBC;
no additional Python crypto package or title-specific resource path is required.

The imported memory settings reserve 5 GiB with a 1.5 GiB alias region and
256 MiB of stacks, an application pool of `0xCD500000` and system resource
reservation of `0x800000`. The contributor reported a startup heap need of about
2.91 GiB. These settings still need validation on current main and on iOS.

## Crash-report call path (resolved)

SDK build `43211771ed39e7fcef03d88e27091831` was extracted from the update.
`DisableCrashReport` starts at `sdk+0x36ee30`: it calls
`GetApplicationFunctions` at +0xc, then `ldr x8, [x0]` at +0x10 faults when the
returned interface is null. The getter reads the application-functions slot at
+0x48 of the SDK's am context. The called service method at `sdk+0x2f844` masks
the argument to one bit and sends command `0x5a` (90). Hand-translated from this
instruction trace, the wrapper is `r = f->EnableApplicationCrashReport(false)`
and aborts if `r` fails. The host intentionally creates no am proxy when replacing
`oe::Initialize`; completing its HLE API coverage fixes that boundary. A full
applet IPC implementation would not add a crash-report service to macOS.

## Builds and shader inputs

- Main 1.0.0: `da9da20e1649759ab2e3ebfbd6307c11`.
- Main 1.0.3: `4b713267a882da35b4789a5e45823ac4`.
- SDK: `43211771ed39e7fcef03d88e27091831`.
- 386 unique shader keys: 187 vertex, 187 pixel, 12 compute.
- 187 single-stage cover pairs and 12 compute-query rows; all references and
  package indices validate. These tables contain structural metadata only.

## Validation

Current checks cover synthetic archive decryption without PyCryptodome, directory
and RomFS-image reads, base/update key separation, DLC extraction, package export,
compute facts, existing Unreal/RPF6 decryption and the host's oe calls. The real
Mac build succeeds with the expected shader keys and current-chain libraries.
The user confirmed that a match loads on Apple M6, macOS 27.2.1, Xcode 27.2
(27B52). A corrupted controller-button glyph was then reported; a synthetic
compressed IMAGE copy test reproduced stale guest storage (38 checks, one failure
on main), and the storage fix passes all 38 checks with API/Shader Validation
and deferred encoding off/on. The same-menu capture and the user's retest show the correct A/B button glyphs
with only that storage predicate changed. All 386 iOS shader libraries compile; the final unsigned IPA build succeeds (13.6 GB).
Match-end sequences and an iOS device run remain unverified. Startup also logs
the existing queue-memory usage query/reset and subpixel-precision-bias stubs;
these are unchanged and did not prevent the user's match-loading test.

Focused current-main GPU checks: empty direct grids pass; registered nested views
pass 48 checks; depth/stencil copies pass 20 checks in both encoder modes; upload
budget passes 261 checks in both modes without a batch-residency replacement.
The placed-texture sampling case passes. Its two allocation-threshold failures
also reproduce on untouched main (337 checks versus 340 with the new case),
with the same allocation delta; the thresholds are unchanged.

The two-game full regression runs cover The Binding of Isaac: Rebirth and
Catherine: Full Body, the lighter local routes for the NVN replay changes. Both
reach their frame targets with unchanged MSL/reflection/variants and no new red
categories. The raw reports are REGRESSION because their screenshots compare
random room/lighting states (Isaac) and different movie/scene progress (Catherine).
Identical-main controls reproduce both screenshot failures, with essentially
the same image differences. These are route limitations, not green screenshot
checks. Busy-machine samples do not establish a performance difference.

Reports: `pr1696-final-nvn`, `pr1696-isaac-control` and
`pr1696-catherine-control` under the harness reports folder.

C lint has no new findings. Python lint reports 22 diagnostics at an unchanged
packer Popen call; the same diagnostics reproduce in the original main source.
Archive, AES, package, chain and documentation tests pass (125 checks), and the
host's oe test passes all 75 checks.


Historical evidence from PR #1696: its combined candidate, based on upstream
`d365496d` with chain `337c3caedaa7`, was contributor-reported playable at 60 FPS
on a MacBook Air M1, iPhone Air and iPad Air M2. These are observations, not a
controlled performance comparison. Match-end scenes and commentary were not
independently verified. The current Mac and iOS libraries were freshly published with their generated
tables for chain `3dc8a0b295d9`; no old libraries were relabelled.

Mac verification route: Home -> Kick Off -> local player -> Ready ->
Single Match -> Manchester United/Liverpool -> kits -> Play Match. Plus at the
loading drill enters the match. Open a visible window with the Metal HUD for
the user to test this route.

## Found on this game

- [EA BIG4, EASF and NXSHADER archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#ea-big4-easf-and-nxshader-archives).
- [Application crash-report switches](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#application-crash-report-switches).
- [Compressed IMAGE copy storage](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#gpu-copies-into-compressed-image-textures).
- [Empty direct compute grids](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#direct-compute-dispatches-with-an-empty-grid).
- [Placed-texture parent residency](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#views-of-placed-textures-need-their-parent-resident).
- [Nested views](../../../peanuts-docs/reference/rendering.md#compatible-views-made-from-the-texture-under-a-view).

## 3decker-NX: the resolution scale (being tested)

**With the option and the turns it works (reports read on 1-1-2027).** 2.0.2 on an Adreno 650 (#3843): 30 passes a frame scaled, 2 at 1x, 20 images. 2.0.3 on an Adreno 618 (#4228): 12 and 3. 2.0.2 on a Mali-G720 (#3699): 15 and 5.
#3843 also says wrong colors or textures, with no word on what; whether the option causes it is not known, so it stays off by default. What follows was written before those reports.

The Resolution scale changed nothing (reports #2975, #3003, #3020). On an Adreno 750, title screen at 0.5x with `DM_RES_SCALE_IMAGE=1`: 2 scale-ups, then 2 scale-downs, one for a shader image binding and one for a pass
mix, and every pass at 1x from then on; on two Mali phones 11 and 11, 9 of them for a binding. With the option, a target that a compute shader writes is now 1x for that dispatch only
([A resolution scale undone by one compute write](../../../peanuts-docs/reference/rendering.md#a-resolution-scale-undone-by-one-compute-write-android)). Not run on a phone yet: which of the passes stay scaled, and whether the
copies cost more than the smaller passes save, is to be read from the `res scale:` line and the frame rate.

**The rule, and what the app does (2.0.2).** On Adreno it is the shader image flag of the colour targets (`vka_resscale.inc` `rs_can_locked`, `no = 4`), and a pass is scaled whole or not at all (`vka_rp_rs`), so their depth stays as well. This is deduced from the counts below: the
lines that name each image's rule were among those the reports leave out, so from 2.0.2 the `res scale:` line has the counts by rule. Reports #3444, #3456, #3462 and #3470 (no
option) have `scale-ups 0`, no refusal for memory and no denied shape. In #2803 (1.8.6, Adreno, with the option, which lifts that rule only) the same game has 7 scale-ups, 6 undone by a
shader's write; the Mali engine, which has no such rule, has 9 to 16 (#2975, #3003, #3427, #3452), all undone, 7 to 10 of them by a shader's write. The swapchain, the formats, the sizes and this
profile refuse none of those. The rule stays: without the turns it only trades "never scaled" for "undone at once". So the app says in this game's settings and in the panel that the scale does nothing,
offers no factor and sends none, until **Try the scale in this game** is on. Heat guard and AutoTune take no resolution step in it. No report has the option on with the turns (1.9.5 or later): one is
needed, with its `res scale:` line, before they can be this game's default.

## 3decker-NX: textures on phones with 16 KiB of shared memory (not tested on a phone)

The BC1, BC3 and BC4 encoders (`4516b43d24132cfe`, `79c65037b18b63c8`, `7f716c67ebe8b7a2`) take 31232
bytes of shared memory and the Adreno 610 has 16384, so they were refused. They now keep it in a storage
buffer ([how](../../../peanuts-docs/reference/shaders.md#compute-programs-over-the-devices-shared-memory)).

**Check on a phone with 32 KiB (an Adreno 750), test app, still to do:**

1. A first start with no saved pipelines: clear the test app's cache (not its data).
2. In the game's page, Advanced > Advanced switches: `DM_VK_TEST_SHARED_KB` set to `16`.
3. The log must have `DM_VK_TEST_SHARED_KB=16: a test`, `compute program …: its 31232 bytes of shared memory,
   over the device's 16384, kept in a storage buffer` for the encoders used, and `shared memory spill buffer`.
   Without these lines the run proves nothing. No `not moved` and no `not made` line for them.
4. Play to a match: the kits and the faces must be there from the start, with no block patterns. Note any
   freeze and its length (the first compile of each encoder is waited for).
5. Close it and start again: the same picture, and no such freeze.
6. The same two starts with the switch on Auto, to compare. Then leave it on Auto.

This shows that the rewritten programs work and what they cost there; the speed and the driver of an
Adreno 610 are another matter.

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

## 3decker-NX: closes on phones with a Mali-G57 (open)

Not one fault. The reports of 1.8.3 to 2.0.2 with a log, by what ended the run:

- **`main+0x637538`, a read at 0xba8** (#3418 on 2.0.0, #3150 on 1.9.3; #3446 sends #3150's log again), after 14 and 16 minutes on phones with 8 GB: a null object in the game's code. It is there with the ordering of
  the exclusive loads too (2.0.0, if the game was prepared again).
- **A jump to an address in the heap, called from `main+0x12d3178`** (#3259 on 1.9.0, system driver; #3838 on 1.8.3, PanVK), after 2 minutes: a function pointer read from memory that no longer holds one. Both are older
  than the ordering of every exclusive load and store.
- **No memory left** on phones with 4 GB (#1892, #2657, #3288, #3427): Android closes the app.
- **The driver ends a job** (#3528, 2.0.1, system driver, about 4 minutes in at 30 fps): `JOB_READ_FAULT` and `TERMINATED` with no address. #1796 and #2098 (Mali-G615, system driver) are read faults with an address. Which draw
  it was is not in the report.
- **The GPU stops as a match starts or as one is left** (cause unknown): #1594, #1595, #1796, #1999, #2098, #3423 at the start, #1735, #1819, #2469, #2629, #2780, #3277, #3452, #3528, #3919 on the way out, with ARM's driver
  and with several PanVK builds; #2268, #3456 and #3462 stop at the start of a match on an Xclipse 920 too. So one Mali driver's fault is unlikely. Where there is an address it is a shader's read. #3598, #3607, #3909 and #3919
  are one phone. The log's `GPU hang:` lines now say whether the address was in pool memory given back (`given back … s ago`, `freed`), what the last four parts held, and the arguments of the last indirect draw: memory
  freed too early and a bad argument are the two suspects.
- **Memory freed too early, one case found in the code (being tested; not shown to be the cause of these hangs):** the game reads 20 to 27 textures a submission through the texture pool, by handles left in buffers.
  When a texture's image went (its texture object or memory pool finalized, as a match is entered or left, or evicted), its slot in the replay's pool table kept the freed view, and a shader that read it read freed
  memory; Adreno's drivers put up with that more than the others. Now those slots are written before the next submission (`DM_VK_POOL_SLOT_RETIRE`, on for Mali and Xclipse; `0` = as before). Shown with the engines'
  own code and a GPU that lags behind (`dm/tools/tests/test_pool_slot_retire.py`), not with the game nor on a phone.
- **Indirect draws (read, no fault found):** the arguments are copied before the submission runs and the GPU's own writes to them are left alone; the barriers before them cover indirect reads.

## 3decker-NX: stutter on Mali phones when textures are made (being tested)

Reports #3811, #3712, #3769, #3699, #3635 and #3528: up to 3,873 waits for the GPU in a session (23.6 s, about 6 ms each), and 17 and 35 of them in one part of a frame, with as many dispatches and copies. The counts read as a game that compresses textures on the GPU (a dispatch writes the blocks, a copy brings them into the texture). Mali phones have no such
formats, so the copy is decoded, and until now the replay sent its work, waited for the GPU, read the blocks back and decoded them on the CPU, once for each copy. `DM_VK_MALI_BC_COPY_GPU` (on in this game;
`0` = as before) decodes them on the GPU in the same command buffer, without the wait. In a synthetic test on a PC (17 copies written by the GPU, a software Vulkan driver) the waits go from 17 to 0 and the
texels are the same within 1 of 255. Not tested with the game, nor on a Mali phone: how much time a frame gets back is not known, and the GPU's own work grows a little. The `replay:` part of a `[longframe]`
line (`waits for the GPU's results`) shows whether waits are left.

## 3decker-NX: files that do not match their checksums (probable cause)

- Fourteen reports, from nine phone models, stop the import with "is damaged" at one same byte of the base game's data (`0x121850000`). #5288 repeats #5207's log and #8302 repeats #8295's, so they are 12 different logs. The same byte on so many phones points to the file they all started from, not to each copy or phone. **Probable, not proven:** nobody here has read such a file.
- Two more bytes come back: `0x2430c8000` (#4802, #5606, #6078) and `0x12307c000` (#3369, #7644). #4161, #5063 and #6309 stop at bytes nobody else has, which fits a bad copy.
- #2598 and #3121 imported well, then stopped at "the shaders are not the ones this app knows" and finished with Try anyway. #6575 is the clean example of a good import.
- #6309 failed its check four times and then was prepared with **Load NSP / XCI directly**, which does not read that data: it ended "ready to play". Since this change the game's page says so.

## 3decker-NX: a crash in the driver of PowerVR phones, cause not known

- **Report #8335** (1.0.3, PowerVR BXM-8-256, 2.1.7): the driver (`vulkan.mtk.so+0x14c458`) reads address `0x59a` inside `vkCmdDraw` (encoder record 23). #6474, another game on a Mali phone, ends in its driver inside `vkCmdDrawIndexed` (record 24). The compute shader `7f716c67ebe8b7a2` had crashed the driver before and was left out by then. One report of this game, so nothing was changed.
