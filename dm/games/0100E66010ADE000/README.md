# Crysis Remastered

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100E66010ADE000) (20f78df9, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.8.0 (`v524288`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `patches.py` left out: its 60 fps code is not taken; the game keeps the console's frame rate.
> - `ini_defaults.tsv` left out: it holds the settings of that 60 fps code alone.
> - `mem_39bit` left out: that row is a Mac host's; the row at the end says the same to this one.
> - Added here (`address_space 39`): the 39-bit address space the game asks for.
> - Added here (`option DM_NET_LOCAL_UDP`): the engine wakes its own network thread through local sockets, and its missions do not finish loading without them.
> - Added here (`recommend any`): the option above, on by default for this game.

Switch, `0100E66010ADE000`, update v524288 (1.8.0), Saber's CryEngine port, SDK 10.8.0, NVN.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 1 device model** (Adreno 830), app 2.0.5. The longest run is of 6 minutes. #4891, #5438.
- It runs, with 1 to 3 stars: 1 report.
- **Problems: 9 reports**: 1 that it closed or got stuck, 6 of wrong graphics, 1 that it is slow, 1 that it could not be prepared. 5 device models sent only problems.

## Profile

The game requests a 2.60 GiB heap. The profile leaves 2.625 GiB for it and 1.875 GiB for aliases. During the first 15 seconds in `nnMain`, allocations reached 0.69 GiB into that alias region. The NPDM requests 16 MiB of system resource. The game sets zero-to-one depth at startup.

## Found on this game

- [Tagged pointers](https://github.com/seedds/nxnative/blob/main/docs/reference/memory.md#the-macs-alias-region-is-the-switchs-64-gb). Four sites mask pointers to 39 bits. At `main+0x2840760`, CryEngine masks x8 with `0x7fffffffff` and loads through the result at `main+0x2840768` if nonzero. `mem_39bit on` keeps the Mac allocations in range.
- [CPCK shader caches](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#cryengines-cpck-shader-caches-in-backslash-named-pak-archives). The split found 11,822 shaders. Five raw tiles failed CRC checks in the Harbor, Ice, Rescue and Village `terraintexture.pak` archives. Each archive lists only 64 `.raw` tiles.

## Mac gameplay

On a fresh save, select English, press Plus at the autosave notice and title screen, then choose Campaign → New Game → Normal. Let the opening of **Contact** play through the aircraft sequence. During the skydive, pressing Down at the night vision prompt switched the view to green and brought up the battery gauge.

## Frame rate

Two limits apply even though NVN already presents at interval one. In 1.8.0 the renderer change alone left the menu at 30 fps. Raising only `sys_maxfps` gave 45.4 fps. Together they reached 60 fps.

- [ini_defaults.tsv](https://github.com/seedds/nxnative/blob/main/dm/games/0100E66010ADE000/ini_defaults.tsv) raises `sys_maxfps` from 30 to 60 in the staged `engine/config/console_nx.cfg`.
- [patches.py](https://github.com/seedds/nxnative/blob/main/dm/games/0100E66010ADE000/patches.py) changes the high half of the renderer's minimum frame duration from `0x3cb4` to `0x3c87`, keeping the low half `0x3958`. This shortens the minimum from 22 to 16.51 ms. The constructor stores it at offset `+0x8c8` (1.8.0 address `main+0x3ccf6a0`). The render thread compares it with elapsed time at `main+0x284d2d0` and sleeps for the difference.

The [function matcher](../../../peanuts-docs/reference/rewriter.md#function-matched-cuts-for-unregistered-builds) found one constructor per version, with the instruction at `main+0x2847f4c` on 1.8.0 and `main+0x661d00` on v0. The base game has the same store and elapsed-time check (`main+0x28648c4`) and accepts the same configuration change. It was checked offline only. Neither constructor matched the local Crysis 2 or 3 Remastered updates.

On an M4 Pro with macOS 27.2.1, the windowed Mac host and Metal HUD, the Contact skydive went from **30.0 fps** (450 frames, 9300–9749) to **59.7 fps** (896 frames, 14070–14965). Both samples covered about 15 seconds including the night vision toggle. Median frame time fell from 33.30 to 16.67 ms. The longest patched frame took 36.07 ms.

The opening advanced at the same speed. The first burst above 3,500 draws in the island sequence and the spike above 6,000 draws entering the aircraft interior were 51.96 seconds apart originally and 51.97 seconds apart patched. From the latter spike to the next one above 3,500 draws at the end of the dive took 113.89 and 113.66 seconds respectively.

## The sockets it never got (3decker-NX)

`DM_NET_LOCAL_UDP` was on for this game and did nothing: the engine makes its two wake-up sockets with `nn::socket::Socket(int, int, int)`, and that one entry point (`hle_offline.c`) did not ask `net_localudp.h`; every other call did. The log said so: `[asked] socket call refused (plain) 1` at the start with the option on, and never the line `a datagram socket inside this process`. Without them the engine runs with an empty socket manager, whose thread spins and whose game starts all fail ([CryNetwork](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#so_no_offload-and-so_no_ddp-are-accepted), found by nxnative on Crysis 3 Remastered).

Report #3144 (Crysis Remastered, 1.9.4, Adreno 750): a refused call in every start, up to four after more tries at New Game, and New Game never starts.

Corrected: that call makes the socket, `GetLastErrno` gives the real error while the option is on ("try again" on an empty socket, no longer "the network is down"), and `Shutdown` takes such a socket. `test_net_local_udp.py` repeats the engine's start through these calls. **Not run on a phone**, and whether it also ends each stopped picture in the reports is not known: the freeze under Open or the one below can be behind some. A new log should have `own UDP socket` in `[asked]`, no `socket call refused (plain)`, and `Network` far from 1000 ms/s. The option "Local network stand-in" turned off gives the earlier behaviour back.

## The engine's locks (3decker-NX)

CryEngine gives a lock back with a plain store, which a phone's cores may show to another core before what the lock protects ([CryEngine's locks given back with a plain store](../../../peanuts-docs/reference/threads.md#cryengines-locks-given-back-with-a-plain-store)). From [ibuhs/CrysisRemasterediOS](https://github.com/ibuhs/CrysisRemasterediOS) (MIT): its own small-block allocator gave one free block to two threads within seconds on a Mac, and a run on an iPhone closed at `main+0x260f284`; with the barriers, neither. In this build that is 774 stores in 228 functions (its count).

`DM_CRYENGINE_FIX` (`option` "Fix for crashes and endless loading" and `recommend` in `game.tsv`, on by default) puts a barrier before each of those stores as the game is loaded. The prepared game stays as it is. **Not run on a phone here.** With it on, the log says `lock releases in` with the two counts, or `the engine's locks are left as they are` with the reason.

**The loading screen that stays for good.** The engine's file threads stop taking requests while more than 10 MB of read data waits to be unpacked, and sleep on an event that only the next request signals. The main thread waits for one of the requests left on the list and sends no other (`main+0x2620a1c`, `main+0x2628b10`). ibuhs saw 4 of 6 changes into Recovery stay there on a Mac, and none of 9 with the correction: with requests on its list the thread sleeps 5 ms and looks again. The log says `file threads look again`.

**The black picture at a level change.** A thread that deletes itself runs its end twice (`main+0x265cb0`, called from `main+0x751088` and `main+0x7510dc`), and when another one ends in between, the two wait for each other. Found in [Crysis 2 Remastered](../0100582010AE0000/README.md#the-engines-locks-3decker-nx); this build has the same code, and ibuhs did not see it here in normal play. The second run is left out now. The log says `no longer take the list's lock twice`.

**To check on a phone** (the game stays prepared; nothing else has to change):

1. Start the game. The log has three lines: `main: 774 lock releases in 228 functions run behind a barrier`, `main: the engine's file threads look again` and `main: the engine's ended threads no longer take`. None of them starts with `[RED]`. The numbers may differ a little: note them if they do.
2. New game, play Contact until Recovery loads. It has to finish loading; try it three times from the last save.
3. Play 20 minutes with shooting and driving. It does not close, and the frame rate is not lower than with the option off (note both).
4. In Crysis 2 Remastered the lines are `393 lock releases in 428 functions` and the same other two; one level change is enough.

## Command memory (3decker-NX)

Report #3144 (1.9.4, Adreno 750): the menu freezes on New Game, with sound, no error and the main thread polling (its thread list, sent later with 2.0.2, is read under The stopped picture below). The sequel has the same engine and its report names one: Crysis 2 Remastered (#3160) stopped itself inside its callback for more command memory. The option is on here for that reason alone.

The host's command records are larger than the console's, so a list that fits there can run out here, and the host then calls that callback. With `DM_NVN_CMD_OVERFLOW_HOST` (`option` and `recommend` in `game.tsv`, on by default) the list goes on in a host segment and the callback is not called. Not run with the game. If the picture still stops, set `DM_STALL_DUMP` to `10` in the advanced settings: the log then says what each thread waits on. `nvnDeviceApplyDeferredFinalizes`, logged by all three games, is not the lead: the author's runs on a Mac log it too and play on.

## The stopped picture: the render thread waits for the main thread (3decker-NX)

Report #3144, log of 2.0.2 with `DM_STALL_DUMP`: `RenderThread` waits for a mutex whose owner is `0x1001`, the main thread, from `main+0x26a50a4` (via `main+0x27b6f0c`, `main+0x28cb23c`). The main thread is in no wait: it yields and sleeps without end. Every other thread is idle, and nothing is left for `Network` (0.38 s of CPU in 78 s).

So the two threads wait for each other, as in the one run on a Mac that [Crysis 3 Remastered](../0100CD3010AE2000/README.md)'s Open names. Crysis 3 Remastered's reports have since shown the other side: the main thread holds the mutex and polls for the render thread ([its page](../0100CD3010AE2000/README.md#the-stopped-picture-3decker-nx)). Why the console does not stop there is not known. The socket correction does not explain it: Crysis 2 Remastered's report #4254 stopped this way with no refused socket call.

**Tried here, not run on a phone:** `DM_LOCK_LEND` (`option` "Fix for the frozen picture" and `recommend` in `game.tsv`, on by default). Once the owner of the mutex has done nothing but yield for 250 ms, the render thread takes it over until it unlocks, and the main thread gets it back as it was ([A mutex whose owner polls for the thread that waits for it](../../../peanuts-docs/reference/threads.md#a-mutex-whose-owner-polls-for-the-thread-that-waits-for-it)). The console does not do this, and whether the render thread may draw that movie while the main thread stands in the middle of its update is not known: a close or a wrong picture there is possible where it only stopped before. To compare: a new save, choose the language, go on to the first mission; the option on and off. With it on, the log has `mutex ... lent to` once for each stop it ended, or `not lent` with the reason.

What would settle the rest is the main thread's stack while it yields. With `DM_STALL_DUMP` set to `10` the thread list now has it too (`stopped picture: 0x1001 guest stack`), and the log on the phone has it without any setting (both lines stay on the phone, no report carries them; `stopped picture: ... 0x1001 'main thread' ... in svc 0xb; stack:`, and `held by` for the mutex).

## The black picture (3decker-NX)

The 3D picture can go black for a frame or several while the HUD stays (reports #5428, #4969 and #4874 name flicker; that they are this fault is likely, not shown). `DM_VK_UB_ROUND` (`option` and `recommend` in `game.tsv`, on by default, live) is the correction: [A uniform buffer bound smaller than the shader reads](../../../peanuts-docs/reference/rendering.md#a-uniform-buffer-bound-smaller-than-the-shader-reads-android). Its author's run on an Adreno 750 had no black colour table in 16,341 frames with it and 20 in 3,620 without. Not run here. To compare: the palms at the start of Contact, five minutes with the option on and five with it off.

## Objects that flicker and vanish (3decker-NX)

Reports #7814, #7821 and #7826 (2.1.4, one tablet model, Adreno 750, three Turnip builds): objects and characters flicker, go and come back, with the black picture's fix on. **The cause is known from another app's work and fits our logs; the fix has not run on a phone.**

- The engine keeps its own programs in `main`, in records (`Shader`, the stage, three lengths, the code, its control section). One is a compute shader, `9ae3702d96f08163` (`main+0x2d1e7d0`). Its code has no header, so the code after it passed the same checks, and our split left the shader out.
- The game asks for it once a frame: every log counts 1 dispatch recorded a frame and `0 compute` pipelines made, in 2.0.5 as in 2.1.4. It is no fault of a driver, nor new.
- [peanuts-native #1273](https://github.com/igawa6/peanuts-native/pull/1273) and [#2160](https://github.com/igawa6/peanuts-native/pull/2160) (Shape6253) found it on an Adreno 750: without it, objects, fire and characters vanished a second or two after the camera stopped; with it, the rocks and trees of the start stayed for over a minute.
- **Fix:** the split takes the code area such a record names ([CryEngine's records in main](../../../peanuts-docs/reference/shaders.md#cryengines-program-records-in-main)). The shaders have to be made again: `remake_before 2.1.6` offers it on the cover.

**What a phone has to show:** prepared again with the fix, the log says `1 compute` in `pipelines up to frame` and has a `dispatches up to frame` line. The phone's own log (no report carries the line) says under `dispatches not run up to frame` which shader is left out and why: before the fix it should name `9ae3702d96f08163` as `not in the shader library`, and after it no longer. In the picture: at the start of Contact, stand still for a minute, then turn slowly; palms, rocks and people stay. If they still flicker, `DM_VK_PART_EFFECTS=1` (advanced) is the next thing to try: the game draws by about 700 to 1,200 occlusion results a frame, which reach it only at the end of the frame's GPU work.

## Open

The host reported two unimplemented NVN calls, `nvnDeviceApplyDeferredFinalizes` and [`nvnCommandBufferSetConservativeRasterDilate`](../../../peanuts-docs/reference/rendering.md#conservative-rasterization-remains-unimplemented). Neither blocked the opening. No missing shaders were logged with the compiled libraries. Later resource lifetime, rendering in the levels with tile warnings, and iOS remain unverified.
