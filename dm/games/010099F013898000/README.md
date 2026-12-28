# World War Z (`010099F013898000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010099F013898000) (76fe0d3b, by seedds; MIT), not yet tested in 3decker-NX (sin probar) as it is now: in 2.0.0 and 2.0.1 it closed on its first load ([Memory](#memory)); with 2.0.2 three reports pass it and the picture stops later ([The picture stops](#the-picture-stops)). The runs below are its author's, on a Mac: M6 Mac: the first rooftop of the New York episode at 60 fps.
>
> - Only the update 1.0.8 (`v458752`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The three things its author needed (Found on this game) are here now, none of them run on a phone: the numeric address lookup (`net_ipv4_literal on`), sockets between the game's own threads while offline (`net_local_sockets on`, `dm/host/net_local.c`: nothing reaches a network) and the two barriers of the visibility pass (`patches.py`, placed by the function's shape; a main where it does not match gets a `[RED] stub` line and no change).

The Switch 1.0.8 update (`v458752`) uses Saber Interactive's engine, Havok, FMOD, NVN and Nintendo SDK 10.4.1. The host loads `main`, `subsdk0` (GLSLC) and `sdk`. The rewriter collects both registered RomFS modules, `hydra5-NX64.nro` and `wwz_server_dllRetail.nro`. Both loaded during the Mac boot check.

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

## The picture stops

**Open.** 2.0.2, Adreno 830 (#3659, #3662: one phone; #3668): 105 to 118 s in, from a scene at 60 fps, no more frames come while the sound goes on, until the player leaves.

What the three logs show:

- No crash, no `[RED]` line and nothing about a GPU fence in the lines sent: the last frames are ordinary ones. (The middle of each log is not in the reports.)
- The picture stops as the network thread `netRedstoneInte` (0x1032) starts: one thread stack is mapped (`MapMemory … +0x20000`) after the last frame line, and in #3668 the thread's yields, counted back, begin within a second of it. It does not spin: 830 to 900 yields a second at 35 to 46 ms of CPU a second, a loop that looks about once a millisecond. `DLL_SERVER_MAIN` (0x1020), the embedded server, runs too (12 to 20 ms a second).
- The main thread and `gsRenderMng`, the busiest until then, drop out of the list of threads that use CPU: they wait. No line says for what.
- #3668 lists the services asked for: the only name lookups (3, `nnsocketGetHostByNameWithOptions`, each with a server name and a refused socket call, so the online sign-in) came 102 s before the end, some 20 s before the picture stopped. No lookup the host serves came with the stop.

That is how its author describes the campaign before the local server worked: the main thread waits for the server's ready event ([Offline campaign](#offline-campaign)). That it is the same wait here is likely, not shown.

**Found in the code:** the local sockets lacked five of the SDK's names for them, which the author's host has: `nn::socket::GetHostByName`, `nnsocketSendTo`, `nnsocketRecvFrom`, `nnsocketRead` and `nnsocketWrite`. They ran the SDK's own code, which knows neither these sockets nor that the library was never started. They are the host's now, for a profile with `net_local_sockets` (`hle_net.c` `dm_net_force`). Whether the game calls them is not known, there are no game files here: a log says `socket: … is the host's` for each one it imports. Not run on a phone.

**What the next log says by itself:** once no frame has come for 10 s, the 30 s report adds `no new picture for … s:` lines: what the main thread, the drawing thread and the two busiest wait for, with the return addresses on their stacks, and the open sockets with their ports, datagrams, last failed call and lookups (`hle_thread.c` `still_report`). `DM_STALL_DUMP=10` lists every thread, for more.

## Found on this game

- [Saber's shader caches in padded ZIP archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#sabers-shader-caches-in-padded-zip-archives)
- [Numeric IPv4 host entries offline](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#numeric-ipv4-host-entries-offline)
- [Saber visibility tests race compaction](https://github.com/seedds/nxnative/blob/main/docs/reference/rendering.md#saber-visibility-tests-race-compaction)

## Offline campaign

**Resolved.** The embedded server parses `ipv4://0.0.0.0:48800-48999` at `nro1+0xc861a8`. Previously this failed before socket creation. The main thread then waited for a server-ready event and the lobby stayed on “Starting game”. The local server now starts with guest networking off.

**Resolved.** Before the visibility fix, a menu could alternate between 159 and 94 draws on consecutive frames. The rooftop could lose all the buildings. The pass dump shows `04297aa0af6238f5` writing the 786,432-byte buffer that `1d99e30a83222abc` immediately reads. The function matcher found the call at `main+0x1c88030` in the visibility pass at `main+0x1c87b78`. The inserted barrier covers both the static and dynamic object lists.

**Resolved on the Mac in this scene.** With only that barrier, a teammate still disappeared for one frame twice after control passed to the player on the rooftop. Draw counts fell from 566 to 515 and from 563 to 516. The earlier clear (`cb6b5be14c70bb1a` at `main+0x1c87f84`) and the first atomic ORs (`5aacbcbde96baac9`) use the same visibility buffer. In alternating 120-frame intervals, six isolated drops of 24–33 draws occurred in 960 frames without ordering the clear and none in 960 frames with it. With both barriers in the rewritten game and diagnostic overrides off, a scan of 1,260 consecutive frames starting at the transition to player control found no single-frame character disappearances. The game selected a different playable character for that run.

## Frame rate

The default is 60 fps. Choose 30 fps in the launcher's **Frame rate** setting or set `DM_FPS_TARGET=30` for the original rate. The game asks NVN for two ticks per frame on a 60 Hz clock. The profile uses [shared NVN display pacing](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode) to present every tick at 60 or every other tick at 30. These settings also apply to derived profiles. They require no executable patch.

In 1.0.8 the update loop at `main+0x14ca198` subtracts the previous system tick from `nn::os::GetSystemTick()` and divides by the tick frequency. It applies the game's time scale, smoothing and limits before storing the step at `main+0x14ca6a0` and adding it to the game clock at `main+0x14ca6c4`.

On the New York rooftop, the M6 Mac rendered 600 frames at the default and 300 with the 30 fps option over matching 10-second windows without screenshots. Metal recorded 599 and 300 displayed frames respectively. Over 10.001 seconds of real time the game clock advanced 10.000 seconds at 60 fps and 10.004 seconds at 30 fps. A separate burst of 60 consecutive captures at the new default showed 60 distinct frames. These are standing-still results. Loading and first-time pipeline creation still cause pauses.

## Mac validation

The Mac development build on Apple M6 (macOS 27.2.1, Xcode 27.2) compiled all 44,040 shader stages with no unresolved bindings.

On first launch, Saber's licence agreement and the separate privacy agreement are required for offline play. The test used an isolated save. Press A at the title, wait for the connection attempt to finish, dismiss the offline notice with B, then select Campaign → Offline → Episode 1 New York → Descent → Ready.

At the original 30 fps cap on the M6 Mac, the 1280 × 720 licence screen ran at 30.0 fps. The game joined the local server, played the opening sequence and reached “Find a way down” with the city, rooftop, teammates and HUD visible. Consecutive captures of the main menu, lobby and rooftop no longer showed the alternating disappearance. Standing still on the rooftop, the host measured 540 frames over 18 seconds without screenshots (30.0 fps, median 33.33 ms, 95th percentile 33.39 ms, median GPU time 11.66 ms). Including screenshot captures, the 30-second window averaged 29.9 fps (896 frames).

With both visibility barriers, the host again rendered 540 frames in 18 seconds. That capture run lacked usable display timestamps. A separate run placed the previously missing teammate under player control. She remained visible in samples at the handoff. Metal recorded 360 displayed frames in 12 seconds without screenshots on the rooftop (30.0 fps, 95th percentile display interval 33.33 ms, no drops).

## Open

- One run paused four times for 6.4–10.5 seconds around the title screen, then reached gameplay. The same frames took at most 34.1 ms in five other runs, including one with both barriers. The cause is unknown.
- Combat, later levels, the base release, DLC, online play and iPhone behaviour are untested. Final Mac and iOS packaging was skipped.
