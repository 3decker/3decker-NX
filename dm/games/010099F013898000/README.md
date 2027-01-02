# World War Z (`010099F013898000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010099F013898000) (76fe0d3b, by seedds; MIT). **Most reports are of wrong graphics (5 that it works, 85 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)) as it is now: in 2.0.0 and 2.0.1 it closed on its first load ([Memory](#memory)); with 2.0.2 and 2.0.3 it passes it, and the loading of a match never ended ([The loading never ends](#the-loading-never-ends)): cause found, the fix has not run on a phone. The runs below are its author's, on a Mac: M6 Mac: the first rooftop of the New York episode at 60 fps.
>
> - Only the update 1.0.8 (`v458752`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The three things its author needed (Found on this game) are here now, none of them run on a phone: the numeric address lookup (`net_ipv4_literal on`), sockets between the game's own threads while offline (`net_local_sockets on`, `dm/host/net_local.c`: nothing reaches a network) and the two barriers of the visibility pass (`patches.py`, placed by the function's shape; a main where it does not match gets a `[RED] stub` line and no change).

The Switch 1.0.8 update (`v458752`) uses Saber Interactive's engine, Havok, FMOD, NVN and Nintendo SDK 10.4.1. The host loads `main`, `subsdk0` (GLSLC) and `sdk`. The rewriter collects both registered RomFS modules, `hydra5-NX64.nro` and `wwz_server_dllRetail.nro`. Both loaded during the Mac boot check.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 5 reports of 4 or 5 stars from 4 device models** (Adreno 825, Adreno 732, Adreno 750, Adreno 830), app 2.0.2 to 2.1.4. The longest run is of 7 minutes. #3665, #6824, #6981, #7554, #7965.
- It runs, with 1 to 3 stars: 3 reports.
- **Problems: 85 reports**: 33 that it closed or got stuck, 46 of wrong graphics, 3 that it is slow, 3 that it could not be prepared. 28 device models sent only problems.

## Profile

The NPDM declares 32 MiB of system resource. During the 15-second Mac address check, StandardAllocator requested 8 GiB at `main+0xca0ce0` and mapped 26.25 MiB. Later reservations needed 3.17 GiB. Its author's profile limited that allocator's reservation to 896 MiB to fit the 4.375 GiB alias region; ours gives the Switch's 64 GiB instead ([Memory](#memory)). The game sets NVN depth to near = 0.

The shader split reads 47 indexed caches from `preload/paks/client/initial.pak`. The 30-second capture boot produced no new GLSLC output. All 87 shader keys it submitted were in the offline map.

## Memory

**Closed about 10 s in, on the first load (3decker-NX 2.0.0 and 2.0.1: #3394, #3484, #3486, all Adreno 825; #3390, Adreno 750, without a log; 2.0.0 on an Adreno 720: #3602, #3608). Cause found in the logs. In the three logs of 2.0.2 (#3659, #3662, #3668, Adreno 830) the alias region is 64 GB, the first load passes and nothing is refused.**

- The loader (thread `load_async_cb_p`) asks for an address region (`nn::os::AllocateAddressRegion`, returning to `main+0xca53bc`) and three instructions later maps memory at the address it got (`AllocateMemoryPages`, returning to `main+0xca53c8`). It does not look at the result in between.
- The alias region of the 5 GB block (4.375 GiB) had no room left for it. #3486 logs the refusal: `[mem] address region refused (inferred): 0.02 GB asked, returning to main+0xca53bc`. Only 1.5 GB of the 3.21 GB pool was mapped: address space ran out, not memory.
- So the game maps what its variable held. In #3394 and #3484 that was an address of its own heap that is not page aligned (`0x405b9a9120+0x2120000`, `0x405b4efb80+0x1410000`), the kernel call fails with 0xd401 and the SDK aborts. In #3486 it was an access to a page not mapped instead, in the decompressor (`main+0x6c9334`), and #3390 (no log) stopped the same way in the same thread, 0x44 bytes further on if its mapping starts at `main`. That these two follow from the refused region is likely, not shown.
- **Fix:** `address_space 39`, the Switch's own 64 GiB alias region, reserved without commit ([The Switch's alias region for a 39-bit address space](../../../peanuts-docs/reference/memory.md#the-switchs-alias-region-for-a-39-bit-address-space)), and no `stdalloc_cap`. The type is inferred, there are no game files here to read the NPDM: the game asks for one region of 8 GiB at its start, more than the alias region of a 36-bit process (6 GiB) holds.
- The host does not check the game's address for it: a refused region stays the game's to notice, as on the console.

## The loading never ends

**Cause found in the logs and the code; the fix has not run on a phone.** 2.0.2 and 2.0.3, Adreno and Mali (#3659, #3662, #3668, #3724, #3794, #3844, #3850, #3916): when a match loads, the picture stops or a loading screen goes on for ever, with the sound on and no error, until the player leaves.

- The campaign's server runs inside the game and needs sockets of its own ([Offline campaign](#offline-campaign)). `net_local_sockets on` gives them, but not while the node of local play over IP is up (`net_local.h` `dm_lsk_on`).
- The app starts that node for every game whose `main` imports `nn::ldn` and has no `local_play 0` (`LocalStart.hold`, "ready start": `DM_COOP=auto`). World War Z imports it, so the key never worked on a phone. The author's Mac has no such start.
- The node gives datagram sockets only while the game is in local wireless, and never TCP (`coop_vnet_socket`): the server's sockets were refused with ENETDOWN, it never said it was ready, and the main thread waited for it.

What shows it in the logs: every one of these starts has `DM_COOP=auto`; #3428 has `coop: co-op node up` for this `main`; the frame lines of #3659, #3662, #3668, #3724, #3794, #3850 and #3916 say `fallback: local play`, printed only with the node. In #3916 (2.0.3) the server's address lookup is answered, then the main thread waits 36.7 s (return address `main+0x12ebb4c`) while `DLL_SERVER_MAIN` yields 2,150 times a second, and the line about the game's own sockets, which `net_local_sockets` always prints there, is missing. `test_net_local_names.py` repeats that start with the real node: lookup answered, both kinds of socket refused; without the node the server's socket opens and binds.

**Fix:** `local_play 0`: the app starts the game with `DM_COOP=off`. It costs Play together for this game, which nobody had reported working; whether its local wireless works over IP is unknown. `DM_COOP=auto` in the game's Extra environment gives the earlier start back, and `DM_COOP=off` there is the same fix in 2.0.2 and 2.0.3.

The five names 2.0.3 added (`hle_net.c` `dm_net_force`) were needed too: `nn::socket::GetHostByName` is the lookup #3916 makes.

**What the next log says by itself:** `[asked]` at the end lists `own socket`, with how many the game made. If a picture still stops, `no new picture for … s: the game's own sockets:` lists them with their ports, datagrams and last failed call.

## Found on this game

**On phones, 40 of the 845 compute shaders were not in the library (2.1.3, not tried on a phone yet).** A build log (#5705) has them refused by `spirv-val` with `OpLoad Result Type does not match Pointer's type`: gathers from the game's texture pools, which the translator broke when it added the Android build's gather bias. The error, its cause and the fix are in [A gather from the pools with the gather bias](../../../peanuts-docs/reference/shaders.md#a-gather-from-the-pools-with-the-gather-bias-in-the-vulkan-library). A white, grey or empty world fits it: #6645's log has `04297aa0af6238f5`, the visibility test below, as not in the library, and what it does not mark is not drawn. That it is one of the 40 is likely, not proved: that build log has no keys. A build now names them (`did not build, spirv-val failed: …`), so a new one settles it. **The game has to be prepared again** with the fixed app; nothing else has to. In 2.1.3 itself "Prepare again" does not do it: only "Clear this build…" and then Build does. From 2.1.4 on the cover of an older pack offers the update (`remake_before`, [why](../../../peanuts-docs/reference/shaders.md#prepare-again-leaves-out-shaders-that-a-newer-app-can-make-android)).

**On phones, 2 of 23 dispatches a frame are not run (probably the same cause).** The `pace cost` line counts 23.0 recorded, `dispatches up to frame` 21.0 run. `04297aa0af6238f5`, which marks what is visible for `1d99e30a83222abc` (Offline campaign), was not among the six most frequent of any log sent from a pack made before 2.1.3, while the passes before and after it run twice a frame. `dispatches not run up to frame` in the phone's log names what was left out and why (`vka_dispmiss.h`; it does not go with a report). **In packs made by 2.1.4 it runs** (#7711, #7812 and #8014: 1.5 to 2 times a frame), so preparing again does give the game that shader.

- [Saber's shader caches in padded ZIP archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#sabers-shader-caches-in-padded-zip-archives)
- [Numeric IPv4 host entries offline](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#numeric-ipv4-host-entries-offline)
- [Saber visibility tests race compaction](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#saber-visibility-tests-race-compaction)

## Near things drawn black, without colour (3decker-NX)

**Cause found in the game's own shaders and the logs; the fix has not run on a phone.** The game's characters and the weapons in hand are drawn black, without colour, or as flat dark shapes, while the distance has its colour (#7414, #7812).

- The fog is drawn over the finished picture by the pixel shader `380b1265ab53544a` (`common_nx64_fog.sdc`). Its colour 0 is the fog's own light, `C * (1 - T)`, and its colour 1 is `T`, how much of the picture behind comes through, one value for each of red, green and blue. The pipeline takes colour 1 as a `SRC1` blend factor (the logs below), so the picture is multiplied by it and colour 0 is added; that it is the picture's factor is read from the two outputs, the blend state itself was not captured.
- The logs of #6645 and #7708 (2.1.4, with a pack made by 2.1.4) say of this shader: `a SRC1 blend factor with no dual-source module … the second source reads as zero`. With `T` read as zero the picture behind is lost: what is far has the fog's colour, and what is near, where the fog is thin, is black.
- No driver, texture or character shader is at fault, and it is not the white world of [Found on this game](#found-on-this-game), which 2.1.3 corrected. #7812 has no such line, but its report left out 1,238 lines of the log.
- **Fix:** [A second blend source no list asked for](../../../peanuts-docs/reference/rendering.md#a-second-blend-source-no-list-asked-for-android): `DM_VK_DUAL_MAKE`, an option of this game, on by default, makes the module while the game runs, in packs already made. `dual_want.tsv` puts it in the library of a game prepared from nothing with 2.1.6 or later.
- **Prepare again:** not needed, but on Qualcomm's driver before 512.800. The option does nothing there, so an older pack stays black. "Prepare again" does not help either: it finds nothing due and keeps the old library. A Turnip driver does, or "Clear this build…" on the game's page (Build) and then Build. That takes the pack, in the app's storage or in a build folder, and the kept copy of its shaders; it leaves the saves (`BuildClean.java`, `test_android_storage.py`). Settings, Storage, "Remove … data…" is not the way: it does not take a pack in a build folder, nor the kept copy. "Delete save data", in the game's Saves, is the one that deletes saves.
- **Checked on the PC** with the game's shaders: the module made for both fog shaders passes `spirv-val`, and a library built with the list has it.
- **No other shader is missing:** the whole game (1.0.8 with its 8 add-ons) was split and translated on the PC with the tools of 2.1.6: 44,040 of 44,040 shaders, the 845 compute ones among them, all accepted by `spirv-val`.

**What a phone has to show:** the log says `pixel shader 380b1265ab53544a: its second blend source made from the module it has`, or, with a game prepared from nothing with 2.1.6 or later, has no `SRC1 blend factor` line; the characters at the start of Descent (New York) have their colours. With an older pack, turning the option off in the same place brings the black back. With a new one it changes nothing: the library has the module already.

## Offline campaign

**Resolved.** The embedded server parses `ipv4://0.0.0.0:48800-48999` at `nro1+0xc861a8`. Previously this failed before socket creation. The main thread then waited for a server-ready event and the lobby stayed on “Starting game”. The local server now starts with guest networking off.

**Resolved.** Before the visibility fix, a menu could alternate between 159 and 94 draws on consecutive frames. The rooftop could lose all the buildings. The pass dump shows `04297aa0af6238f5` writing the 786,432-byte buffer that `1d99e30a83222abc` immediately reads. The function matcher found the call at `main+0x1c88030` in the visibility pass at `main+0x1c87b78`. The inserted barrier covers both the static and dynamic object lists.

**Resolved on the Mac in this scene.** With only that barrier, a teammate still disappeared for one frame twice after control passed to the player on the rooftop. Draw counts fell from 566 to 515 and from 563 to 516. The earlier clear (`cb6b5be14c70bb1a` at `main+0x1c87f84`) and the first atomic ORs (`5aacbcbde96baac9`) use the same visibility buffer. In alternating 120-frame intervals, six isolated drops of 24–33 draws occurred in 960 frames without ordering the clear and none in 960 frames with it. With both barriers in the rewritten game and diagnostic overrides off, a scan of 1,260 consecutive frames starting at the transition to player control found no single-frame character disappearances. The game selected a different playable character for that run.

## Frame rate

The default is 60 fps. Choose 30 fps in the launcher's **Frame rate** setting or set `DM_FPS_TARGET=30` for the original rate. The game asks NVN for two ticks per frame on a 60 Hz clock. The profile uses [shared NVN display pacing](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode) to present every tick at 60 or every other tick at 30. These settings also apply to derived profiles. They require no executable patch.

In 1.0.8 the update loop at `main+0x14ca198` subtracts the previous system tick from `nn::os::GetSystemTick()` and divides by the tick frequency. It applies the game's time scale, smoothing and limits before storing the step at `main+0x14ca6a0` and adding it to the game clock at `main+0x14ca6c4`.

On the New York rooftop, the M6 Mac rendered 600 frames at the default and 300 with the 30 fps option over matching 10-second windows without screenshots. Metal recorded 599 and 300 displayed frames respectively. Over 10.001 seconds of real time the game clock advanced 10.000 seconds at 60 fps and 10.004 seconds at 30 fps. A separate burst of 60 consecutive captures at the new default showed 60 distinct frames. These are standing-still results. Loading and first-time pipeline creation still cause pauses.

## Slow frames while the changed textures are prepared (3decker-NX)

- **Symptom:** on a phone with a Mali-G615 (#8320, app 2.1.7, PanVK) the `[longframe]` lines give 110 to 400 ms a frame to `changed textures`, while 1 to 8 textures are read again and their uploads take 0.3 to 5 ms. The replay thread is busy for all of that time.
- **When it starts (from the logs):** in #7783 (same GPU and driver, 2.1.4) that part took 0.3 to 1.2 ms until the line `dirty-page tracking: in blocks of 1024 KiB from now on`, 15 to 31 ms right after it, and 60 to 200 ms later on. In #3844 (same GPU, tracking by 4 KiB pages) it took 0.2 to 0.5 ms. Reports from Adreno phones show it too, smaller: #7898 (27 to 52 ms before the blocks of 4 MiB and 31 to 217 ms after, 101 in the middle), #5780 in blocks of 1 MiB (82 to 89 ms at times).
- **Cause (the start is in the logs; how the time divides is not measured):** this game keeps 40,000 and more memory maps, 60 to 70 % of what Linux allows a process, so the tracker of texture writes moves to blocks of 1 or 4 MiB (`vka_mapbudget.h` `vkmb_block`). A write then marks every texture with a byte in its block. Each of them is checked at every submission, 11 or 12 a frame, by hashing its storage in the blocks it shares with others (`img_edges_clean_`): up to a whole block at each end, and both ends although one was written.
- **Change:** an end with no page written since the last check is not hashed, and the hash reads four words at a time. The answer is the same, checked over random writes, also while the blocks grow (`t_android_mali_edges`: 45 % fewer bytes hashed there; the hash itself is about twice as fast on a PC). On in the Mali edition (`DM_VK_MALI_DIRTY_OPT`, default 1). In the standard one only the faster hash is; `DM_VK_MALI_DIRTY_OPT=1` turns on the rest.
- **Ways back (both live):** `DM_VK_EDGE_HASH=0` for the faster hash, which every Switch 1 game has in both editions; `DM_VK_MALI_DIRTY_OPT=0` for the ends that are not hashed (Mali edition). Try the second first if a texture looks stale there: an end is skipped when the CPU has not written it, so a GPU write that the tracker did not see is no longer noticed by chance.
- **Open:** not run on any phone, so how much of the 110 to 400 ms goes away is not known. The blocks keep their size: smaller ones would bring back the stop at the limit of memory maps. In the Mali edition the `M5C texprof` line now ends with the textures asked and the MiB hashed.

## Mac validation

The Mac development build on Apple M6 (macOS 27.2.1, Xcode 27.2) compiled all 44,040 shader stages with no unresolved bindings.

On first launch, Saber's licence agreement and the separate privacy agreement are required for offline play. The test used an isolated save. Press A at the title, wait for the connection attempt to finish, dismiss the offline notice with B, then select Campaign → Offline → Episode 1 New York → Descent → Ready.

At the original 30 fps cap on the M6 Mac, the 1280 × 720 licence screen ran at 30.0 fps. The game joined the local server, played the opening sequence and reached “Find a way down” with the city, rooftop, teammates and HUD visible. Consecutive captures of the main menu, lobby and rooftop no longer showed the alternating disappearance. Standing still on the rooftop, the host measured 540 frames over 18 seconds without screenshots (30.0 fps, median 33.33 ms, 95th percentile 33.39 ms, median GPU time 11.66 ms). Including screenshot captures, the 30-second window averaged 29.9 fps (896 frames).

With both visibility barriers, the host again rendered 540 frames in 18 seconds. That capture run lacked usable display timestamps. A separate run placed the previously missing teammate under player control. She remained visible in samples at the handoff. Metal recorded 360 displayed frames in 12 seconds without screenshots on the rooftop (30.0 fps, 95th percentile display interval 33.33 ms, no drops).

## Open

- One run paused four times for 6.4–10.5 seconds around the title screen, then reached gameplay. The same frames took at most 34.1 ms in five other runs, including one with both barriers. The cause is unknown.
- Combat, later levels, the base release, DLC, online play and iPhone behaviour are untested. Final Mac and iOS packaging was skipped.
