# Crysis 3 Remastered

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100CD3010AE2000) (4d686d5f, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3.0 (`v262144`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `patches.py` left out: its 60 fps code is not taken; the game keeps the console's frame rate.
> - `ini_defaults.tsv` left out: it holds the settings of that 60 fps code alone.
> - `mem_39bit` left out: that row is a Mac host's; the row at the end says the same to this one.
> - Added here (`address_space 39`): the 39-bit address space the game asks for.
> - Added here (`option DM_NET_LOCAL_UDP`): the engine wakes its own network thread through local sockets, and its missions do not finish loading without them.
> - Added here (`recommend any`): the option above, on by default for this game.

Switch, `0100CD3010AE2000`, update v262144 (1.3.0), Saber's CryEngine port, SDK 10.8.0, NVN.

## Found on this game

- [Tagged pointers](https://github.com/seedds/nxnative/blob/main/docs/reference/memory.md#the-macs-alias-region-is-the-switchs-64-gb). CryEngine's lock-free lists use only the low 39 bits of a pointer. `mem_39bit on` keeps the heap, stacks and alias region below that limit on Mac.
- [CPCK shader caches](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#cryengines-cpck-shader-caches-in-backslash-named-pak-archives). The engine and level archives include the colour grading shader needed for the 3D scene behind the HUD.
- [CryNetwork](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#so_no_offload-and-so_no_ddp-are-accepted) needs the local socket manager even for the offline tutorial.
- **Resolved for packing.** The original NSP extraction passed NCA verification. Two Deflate placeholders (`Libs/Particles/test.txt` and `Shaders/LensOptics.ext`) have zero bytes in both size fields. In `c3/levels/canyon/terraintexture.pak`, `tile7_7.raw` declares a 512 × 512 image of 786,440 bytes including its header. Its stream ends at 783,084 bytes with a different CRC. The scanner recognizes terrain data without decoding the pixels. The game files stay unchanged.

## Mac gameplay

On macOS 27.2.1 (M4 Pro), the game requested a 2.60 GiB heap in a 2.625 GiB region and selected zero-to-one depth. The strict shader split found 3,149 shaders and all compiled for Mac. The prewarm list included 65 keys outside this map. No missing shader was reported in play.

Confirm English, press Plus at the autosave and title screens, and confirm brightness and safe area. Choose Campaign → New Campaign → Recruit → Yes for the tutorial. In Virtual Training Mode the skyline, ground reflections and HUD rendered. Moving the right stick turned the view at the “Look Up” prompt.

## Frame rate

Two independent limits apply with NVN already at interval one. In the 1.3.0 language menu, changing only the setting gave 45.4 fps, changing only the renderer stayed near 30 fps, and changing both gave 60.0 fps.

- [ini_defaults.tsv](https://github.com/seedds/nxnative/blob/main/dm/games/0100CD3010AE2000/ini_defaults.tsv) raises `sys_maxfps` from 30 to 60 in the staged `engine/config/nx.cfg`.
- [patches.py](https://github.com/seedds/nxnative/blob/main/dm/games/0100CD3010AE2000/patches.py) changes the high half of the renderer's 0.022-second minimum from `0x3cb4` to `0x3c87`, retaining the low half `0x3958` for a 16.51 ms minimum. The constructor stores the period at `+0x8c8`. The render thread compares it with elapsed time and sleeps for the remainder.

One [function fingerprint](../../../peanuts-docs/reference/rewriter.md#function-matched-cuts-for-unregistered-builds) matched uniquely on 1.3.0 and v0. The instructions are at `main+0x13c8554` and `main+0x138a8a4` respectively, with the elapsed-time comparisons at `main+0x13c2928` and `main+0x1384c78`. Only 1.3.0 was played.

On the M4 Pro in the windowed Mac development host with Metal HUD, Basic Training went from **30.0 fps** (450 displayed frames, 2601–3050) to **59.7 fps** (900 frames, 4251–5150). Median display time fell from 33.33 to 16.67 ms. Both samples lasted about 15 seconds. The patched run included a right-stick turn. Before the sample, frames 3985 and 3986 took 456 and 474 ms entering the scene while Metal built new pipelines.

The tutorial warning ran at comparable speed. From the return to 25 draws after the 29-draw fade to the 3-draw black screen took 12.63 seconds at stock speed (frames 2051–2430) and 12.75 seconds patched (3159–3924).

## The sockets it never got (3decker-NX)

`DM_NET_LOCAL_UDP` was on for this game and did nothing: the engine makes its two wake-up sockets with `nn::socket::Socket(int, int, int)`, and that one entry point (`hle_offline.c`) did not ask `net_localudp.h`; every other call did. The log said so: `[asked] socket call refused (plain) 1` at the start with the option on, and never the line `a datagram socket inside this process`. Without them the engine runs with an empty socket manager, whose thread spins and whose game starts all fail ([CryNetwork](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#so_no_offload-and-so_no_ddp-are-accepted), found by nxnative on Crysis 3 Remastered).

Reports #3168 (1.9.4), #3339 (1.9.5), #3434 and #3516 (2.0.1): the picture stops when the language is chosen, and `Network` takes a whole core (991 and 976 ms/s in #3339 and #3516).

Corrected: that call makes the socket, `GetLastErrno` gives the real error while the option is on ("try again" on an empty socket, no longer "the network is down"), and `Shutdown` takes such a socket. `test_net_local_udp.py` repeats the engine's start through these calls. **Not run on a phone**, and whether it also ends each stopped picture in the reports is not known: the freeze under Open or the one below can be behind some. A new log should have `own UDP socket` in `[asked]`, no `socket call refused (plain)`, and `Network` far from 1000 ms/s. The option "Local network stand-in" turned off gives the earlier behaviour back.

## The stopped picture (3decker-NX)

15 reports stop at a picture that no longer changes, most of them once the language is chosen: #3168, #3339, #3434, #3516, #4145, #4701, #5019, #5040, #5389, #5729, #5738, #6008, #6014, #6017 and #7210 (1.9.4 to 2.1.2, with Turnip and with Qualcomm's driver). The cause is two threads of the game that wait for each other:

- `RenderThread` waits, with no timeout, for a mutex owned by `0x1001`, the main thread (the thread lists of #4701 and #5738): from `main+0x12690dc`, called from `main+0x13541c8`, `main+0x1429de0`, `main+0x1428d74`.
- The main thread is in no wait. It yields from `main+0x14329cc` (`main+0x1354fe0`, `main+0x1b2f86c`, `main+0x1b27264`, `main+0x1277d74`), and has made no call that locks, unlocks or signals since the picture stopped (20 s in #5738, 50 s in #4701).
- #5389 and #7210 have the same two places in their `no new picture` lines.
- The threads that decode the menu's video are created about 0.7 s before the stop. So it happens as the first video inside the menu starts. That the main thread is in the menu movie's update and asks the renderer for a flush there is read from CryEngine's design, not from names in this file.
- It is not the sockets above: #5729 and #5738 have `own UDP socket` and no refused call, and stop all the same. It is not the driver either.

The profile's author saw the same two places once in three new saves on a Mac, so a fast phone is not what it takes. Why the console does not stop is not known.

**Tried here, not run on a phone:** `DM_LOCK_LEND` (`option` "Fix for the frozen picture" and `recommend` in `game.tsv`, on by default). Once the owner of the mutex has done nothing but yield for 250 ms, the render thread takes it over until it unlocks, and the main thread gets it back as it was ([A mutex whose owner polls for the thread that waits for it](../../../peanuts-docs/reference/threads.md#a-mutex-whose-owner-polls-for-the-thread-that-waits-for-it)). The console does not do this, and whether the render thread may draw that movie while the main thread stands in the middle of its update is not known: a close or a wrong picture there is possible where it only stopped before. To compare: a new save, choose the language, go on to the first mission; the option on and off. With it on, the log has `mutex ... lent to` once for each stop it ended, or `not lent` with the reason.

## The engine's locks (3decker-NX)

CryEngine gives a lock back with a plain store, which a phone's cores may show to another core before what the lock protects ([CryEngine's locks given back with a plain store](../../../peanuts-docs/reference/threads.md#cryengines-locks-given-back-with-a-plain-store)). From [ibuhs/Crysis3RemasterediOS](https://github.com/ibuhs/Crysis3RemasterediOS) (MIT): the engine is the one of Crysis Remastered, whose allocator gave one free block to two threads. Its work is on 1.2.0 (341 stores in 132 functions). **1.3.0, the one accepted here, was not compared:** the stores are found by their form as the game starts, and the log says how many.

`DM_CRYENGINE_FIX` (`option` "Fix for crashes and endless loading" and `recommend` in `game.tsv`, on by default) puts a barrier before each of those stores as the game is loaded. The prepared game stays as it is. **Not run on a phone here.** With it on, the log says `lock releases in` with the two counts, or `the engine's locks are left as they are` with the reason.

## Command memory (3decker-NX)

Report #3168 (1.9.4, Adreno 750): the picture stops after the menu, with no error, `main thread` and `RenderLoadingThread` polling. No thread list came with it, so its cause is not known (the freeze under Open, seen by the profile's author on a Mac, is another candidate). Crysis 2 Remastered, the same engine, stopped itself inside its callback for more command memory (#3160). The option is on here for that reason alone.

The host's command records are larger than the console's, so a list that fits there can run out here, and the host then calls that callback. With `DM_NVN_CMD_OVERFLOW_HOST` (`option` and `recommend` in `game.tsv`, on by default) the list goes on in a host segment and the callback is not called. Not run with the game. If the picture still stops, set `DM_STALL_DUMP` to `10` in the advanced settings: the log then says what each thread waits on. `nvnDeviceApplyDeferredFinalizes`, logged by all three games, is not the lead: the author's runs on a Mac log it too and play on.

## The compute shaders of `main` (3decker-NX)

#3168, #3339, #5729 and the others with these lines count 2 to 5 dispatches a frame, and every one `0 compute` pipelines. [Crysis Remastered](../0100E66010ADE000/README.md#objects-that-flicker-and-vanish-3decker-nx), the same engine, keeps its compute shader in a record of `main` that the split left out. This game's two (`fb377fcb356fecd1` and `c0e141172e76d38e` in `pso_manifest.tsv`) may be left out in the same way, but **that is not shown**, and the logs also speak against it: they have no mark of cut lines, and a shader the library lacks would be named in a `missing shader` line, which none has. Another reading fits as well: the movie library's shaders are left out on purpose (`DM_VK_SKIP_NDVE`), and such a dispatch counts the same way, without a pipeline. The split now reads the engine's records, so a game prepared from 2.1.6 on has whatever they hold; no update is offered for it. What settles it is the line `dispatches not run up to frame` of the phone's own log, which names each shader and why (no report carries it). Not run on a phone; nothing says it changes the stopped picture.

## Open

- One fresh save stopped at frame 1098 on confirming English. The main thread waited for a renderer flush (`main+0x14329cc` via `main+0x1354fe0`) while RenderThread waited at `main+0x12690dc` on a mutex owned by the main thread. Two further fresh saves reached training, including one with confirmation at frame 1095. The trigger remains unknown. On phones this is what stops the game: The stopped picture, above.
- The same pair of waits is in the thread list of Crysis Remastered's report #3144 (the owner is the main thread there too) and fits Crysis 2 Remastered's #4254; see [their](../0100E66010ADE000/README.md) [pages](../0100582010AE0000/README.md). This game's own reports are read under The stopped picture.
- The host reported `nvnDeviceApplyDeferredFinalizes` at startup and [conservative rasterization](../../../peanuts-docs/reference/rendering.md#conservative-rasterization-remains-unimplemented) (`nvnCommandBufferSetConservativeRasterDilate`) in training. Neither blocked that run. Later missions, including the Canyon tile, and iOS remain untested.
