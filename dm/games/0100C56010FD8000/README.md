# Plants vs. Zombies: Battle for Neighborville (`0100C56010FD8000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100C56010FD8000) (bb5c4e32, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: the title, Town Center, Giddy Park and Sundrop Hills on a Mac with part of the shaders, 60 fps; standing still, no fight.
>
> - Only the update 1.0.4 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - Added here (`shader_coverage_one on`): its pixel shaders discard a fragment by the coverage mask, which the translator here does not give: without it surfaces are black.
> - Three of its pixel shaders blend with a second colour (reports #5572, #5667): the host makes their module while the game runs ([why](../../../peanuts-docs/reference/rendering.md#a-second-blend-source-no-list-asked-for-android)).

Update 1.0.4 (`v262144`) uses SDK 10.4.0 and NVN. The build information NRO identifies Frostbite 2018.2. The profile registers the update only. The supplied add-on is a licence with no game content.

## Memory

The NPDM requests 16 MiB of system resource and the game sets a heap of about 0.02 GiB. Three 2 GiB reservations from `main+0x359b20` contribute to a peak above alias +10 GiB during startup. The Mac test used the profile's 16 GiB alias region. Mappings reached alias +10.53 GiB in Town Center. A phone would need extended virtual addressing. No iOS build or device test was made.

## Found on this game

- [Split exclusive windows](https://github.com/seedds/nxnative/blob/main/docs/reference/rewriter.md#split-exclusive-windows-across-an-unconditional-branch) resolved the rewrite failure without a game cut.
- [Frostbite superbundles](../../../peanuts-docs/reference/shaders.md#compiledbytecode-resources-in-frostbite-superbundles) yielded 50,552 stored bytecode resources and 22,863 shader keys. The game selects zero near depth.
- [Maxwell pixel coverage](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#maxwell-pixel-coverage-mask) restored the title background. Pixel shader `97e1af0835e4a8e9` was one of the shaders that discarded every fragment.
- [Recording missing shaders](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#recording-missing-shader-keys-stalled-replay) blocked queue replay during partial-library runs.

## Frame rate

The default is 60 fps. Select 30 in **Frame rate** or set `DM_FPS_TARGET=30` to restore 30 fps. The game sets NVN present interval 2 once. With `present_interval display`, the [host applies the cap through the present interval alone](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode). The profile has no build-specific timing patch. The optional Frostbite detector still reports that it cannot find both simulation fields in 1.0.4. This build reaches 60 fps with its simulation settings untouched.

In Giddy Park, Peashooter's Chili Bean Bomb cooldown advanced by nine seconds over nine real seconds at both caps. Samples taken three seconds apart showed 12, 9, 6, 3 at 30 fps and 13, 10, 7, 4 at 60 fps. This checks the countdown rate during idle play.

## Missing objects (3decker-NX, open: one cause found, and its fix is not enough)

Reports #5572, #5667 and #8203 (one phone model, Adreno 825), #7541 (Adreno 650) and #7802 (Adreno 740), all on 2.0.6 to 2.1.4; then #8203 again on 2.1.8.

- **Proven in the logs of #5572, #5667 and #8203:** the pixel shaders `d465604db95aae45`, `50ec18a848bb1de6` and `dbec4b3e43aa71a6` blend with a second colour that read as zero. The option **Blending fix** (`DM_VK_DUAL_MAKE`) makes it, on by default here since 2.1.5; nothing to prepare again.
- **Not enough, on one phone (#8203, 2.1.8, Turnip):** the log has `DM_VK_DUAL_MAKE=1` and the module made for 16 pixel shaders, the three above among them, no shader left without it, and the player still sees the objects missing. So something else leaves them out, not found yet. Which parts of the picture the shaders draw is not known.
- **Not known:** whether #7541 and #7802 have it too. Their logs left out 2,033 and 1,033 lines, and the line that names the shaders is written once. #7802 says that almost nothing but some models is drawn, which looks like more than three shaders.
- **Not the cause in #5572, #5667 and #8203:** pipelines still being made. None was made on the frame's path, queued or failed.
- **Not the occlusion queries, in #7541 and #7802:** no report the host counted says 0 samples.
- **EA SPORTS FC 25 and FC 26:** the same second colour is missing there, and the same option makes it. That it explains the hands and legs missing in those games is not known either.

## The GPU hang (3decker-NX, cause not known)

Reports #7903 (Adreno 735, 2.1.4), #8109 (Adreno 730, 2.1.5, game build `v196608`, which this profile does not support) #8228 (Adreno 730, 2.1.7), on three Turnip builds, and #8352 (Mali-G615 with PanVK, 2.1.7). #7903 ran without the Blending fix and #8352 with it, so the option is not what starts it.

- **The indirect arguments in the log are not proof.** The line gives the last indirect record of a part, a draw's or a dispatch's, as the CPU reads it after the device is lost. A dispatch takes the first three words only (`vkCmdDispatchIndirect`, 12 bytes).
- **#8228:** `0 0x1 0x1 …` is a dispatch of no groups: harmless; the two words after it are other data. It is of part 1, and the GPU's timestamps show parts 1 to 3 of 4 done, so the hang is most likely in part 4 (the slot's old timestamps could only read so if its use before had three parts).
- **#7903:** `0xffffffff 0x1 0x1 …` would be 4,294,967,295 groups, over Vulkan's limit and enough to hang. But the frame's only part has no result, so the GPU may have stopped before it wrote that record. Whether it read that value is not known.
- **Ruled out by reading and by test:** a barrier missing between the dispatch that writes the record and the indirect one. The host's narrow barriers cover indirect reads (`vka_gbar.h`; `t_android_gbar.c` goes through 13 million sequences). It holds where the game itself asks for a barrier.
- **Ruled out in the frames that hung:** a dispatch left out for a missing shader or a pipeline still being made. Both logs say `0 skipped`.
- **#7903 and #8352 stop in the same kind of frame, on two makers' GPUs:** one part, 40 and 38 draws (3 indirect in both), 76 and 71 dispatches (31 and 27 indirect), the last vertex shader `84e0e55b673451e6`, the last compute shader `a6bec9737c24a37b`. So a driver's own fault is unlikely. #8352's last record could not be read. #8228 is another frame.
- **Who could write `0xffffffff` there:** not one of the host's own fills (by reading: 0, 1 or a test's pattern; the game's own fills keep the game's value). Left are the game's first value, a copy or fill of the game, or a shader. Which one is not known.
- **Common to both logs:** some 20 to 30 frames before the stop, four 16-byte buffer textures are read as images for the first time while GPU stores into them are not done (`tbuf gw`). The host reads those right, through a copy the GPU makes. Final Fantasy Resonance timed out from counts read through an older copy (`vka_tbuf.h`). None of the five missing-object logs has such a line (two of them left lines out).
- **A gap in the host, found by reading:** that rule counts stores only. If the game brings a count into such a buffer with a buffer copy or a fill, a read through an image binding gets the frame before's bytes, or leftover memory. `DM_VK_TBUF_GW_COPY` (option **Freeze fix (test)**, off) counts those too. That this game does it is not known, so neither is whether the option helps. In the Mali edition it does nothing with the phone's own Arm driver, where `DM_VK_TBUF_GW` is off; it can be tried on Adreno and with PanVK.
- **Missing objects:** a stale count could also leave objects out (0 instead of some). Nothing in the five logs shows it, and the cause above is not enough, so this stays open.
- **Open:** whether a shader computes a wrong count. That needs the game's shaders, `7e89a37eb2d39208` and `5dd3436f43e21a51` first.
- **To check on a phone, one at a time:** the option above; `DM_VK_BREADCRUMB=2` in Extra environment names the step that did not end; `DM_VK_BAR_NARROW=0` with `DM_VK_DISPATCH_ORDER=1` makes every barrier a full one.

## Mac testing

Press Y (I on the Mac keyboard) for Play Offline. On first launch the game presents the EA User Agreement. Use A (J) to advance Major Sweetie's dialogue, choose Single Player Adventure and launch Sundrop Hills. The Mac development host reached Town Center as Peashooter with health, abilities and the “Report to Major Sweetie” objective visible. Testing covered standing still at spawn.

Testing used partial Mac shaders. The full shader library and final packages were not built.

Reloading the save brought Peashooter to Giddy Park after Major Sweetie's welcome. Measurements used an Apple M6 running macOS 27.2.1 (1920 × 1080 game image, 1280 × 720 drawable). FPS measures submitted frames (`@frame_ms`), including first-use stalls. Metal returned no display timestamps.

| Scene | Cap | Frames | FPS | Median ms | 95th percentile ms |
|---|---:|---|---:|---:|---:|
| Giddy Park, player override | 30 | 2030–2329 | 29.2 | 33.30 | 33.86 |
| Giddy Park, profile default | 60 | 4000–4599 | 59.9 | 16.69 | 17.70 |
| Sundrop Hills, at spawn | 60 | 8700–9299 | 57.6 | 16.68 | 18.17 |
| Sundrop Hills, next minute | 60 | 9300–12899 | 59.8 | 16.67 | 17.69 |

The 30 fps run included a 272 ms frame with three new libraries and three new pipelines. The 60 fps run followed it with a warmer cache. All 600 sampled Giddy Park frames at 60 used one display tick each.

### First-use stalls

The measurements above precede the 1.0.4 prewarm list. With a fresh save copy and only the bundled 1.0.2 list, the host prepared zero pipelines for 1.0.4. On the way into Sundrop Hills, loading frames 7866 and 7868 took 719 and 730 ms, including 619 and 601 ms creating pipelines and libraries. At spawn, frame 8679 took 317 ms including 300 ms on the same work. These stalls have a different cause from the earlier missing-shader recording delay below.

The profile retains the 1.0.2 entries and adds 1,961 unique pipelines recorded on 1.0.4 through offline startup, Giddy Park and Sundrop Hills. The host matches them by shader key. With an empty pipeline archive and only the updated list, the Mac host prepared all 1,508 render and 453 compute pipelines in 11.92 seconds before the first frame. The boot check used the partial library with ten more shaders from the Sundrop Hills run. Gameplay after prewarming, combat and iOS performance remain unverified.

### Earlier tests at the original 30 fps cap

| Scene | Frames | FPS | Median ms | 95th percentile ms |
|---|---|---:|---:|---:|
| Animated title | 350–1099 | 29.0 | 33.33 | 33.73 |
| Sundrop Hills, first spawn before the lock change | 4500–4949 | 27.9 | 33.33 | 33.85 |
| Sundrop Hills, first spawn after the lock change | 3600–4049 | 29.9 | 33.31 | 33.79 |
| Giddy Park, reload | 3240–3689 | 29.7 | 33.34 | 33.99 |
| Giddy Park, repeat | 2250–2699 | 29.0 | 33.33 | 34.18 |

Sundrop Hills frame 4529 took 664 ms. Submission took 653 ms wall time and 2.8 ms CPU, with 11.7 ms GPU time and no new pipelines, libraries or uploads. It coincided with missing pixel shader `c9886ef42c1fbea1`. There was no stack sample for that frame. The likely cause is the same wait reproduced on nearby shaders when replaying a copy of the pre-spawn save with the original 1,633-shader library and startup pipeline cache. Two frames of 186 and 190 ms spent 164 and 174 ms in `want_note` waiting for background writes of 166 and 176 ms.

After the lock change, four duplicate reports on the replay thread finished in under 1 µs each during a 43.7 ms write. The slowest frame of the spawn sample took 67 ms. First-use pipeline builds varied between runs, so the FPS difference includes that variation. A later 168 ms frame spent 164 ms on pipelines and libraries. A 234 ms frame on the Giddy Park repeat spent 221 ms there. These measurements cover partial libraries and idle play only.
