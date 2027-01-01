# Crysis 2 Remastered

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100582010AE0000) (2ff26768, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3.0 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `patches.py` left out: its 60 fps code is not taken; the game keeps the console's frame rate.
> - `ini_defaults.tsv` left out: it holds the settings of that 60 fps code alone.
> - `mem_39bit` left out: that row is a Mac host's; the row at the end says the same to this one.
> - Added here (`address_space 39`): the 39-bit address space the game asks for.
> - Added here (`option DM_NET_LOCAL_UDP`): the engine wakes its own network thread through local sockets, and its missions do not finish loading without them.
> - Added here (`recommend any`): the option above, on by default for this game.

Switch, `0100582010AE0000`, update v196608 (1.3.0), Saber's CryEngine port, SDK 10.8.0, NVN. Tested with the English language setting on an M4 Pro Mac.

## Profile

The 2.60 GiB heap request fits a 2.625 GiB heap region. The NPDM reserves 16 MiB of system resource. The game sets the NVN depth range to zero-to-one at startup. The only code change is for the frame rate.

## Found on this game

- [Tagged pointers](https://github.com/seedds/nxnative/blob/main/docs/reference/memory.md#the-macs-alias-region-is-the-switchs-64-gb). The provisional host placed the heap and stacks past 2³⁹. At `main+0x2f68cc8`, `ands x21, x8, #0x7fffffffff` reduced `0x100de1ed800` to `0xde1ed800`. The load through x21 at `main+0x2f68cd0` faulted. With `mem_39bit on`, the heap, stacks and a 16 GiB alias region fit below 2³⁹ on the test run.
- [CPCK shader caches](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#cryengines-cpck-shader-caches-in-backslash-named-pak-archives). All 9,016 Mac shaders compiled. The splitter flagged `gamecrysis2/gamedata.pak` because `libs/Particles/test.txt` declares Deflate with zero compressed and uncompressed bytes. The archive has no .fxcb or .cfxb entries.
- [CryNetwork](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#so_no_offload-and-so_no_ddp-are-accepted) uses the host's existing socket support.

## Mac gameplay

On a fresh save, confirm English and the brightness setting. Press Plus at the autosave screen, then Down and A for Campaign. Choose New Campaign and Recruit, then press A when the loading movie offers to enter the game. In **In at the Deep End**, wait for the “Look around” prompt aboard USS Nautilus. Moving the right stick changed the view and cleared the prompt.

## Frame rate

Two independent limits hold 1.3.0 to 30 fps. NVN already uses interval one. Changing either limit alone left the menu at 30 fps. Changing both reached 60 fps there.

- [ini_defaults.tsv](https://github.com/seedds/nxnative/blob/main/dm/games/0100582010AE0000/ini_defaults.tsv) sets CryEngine's `sys_maxfps` from 30 to 60 in the staged `engine/config/console_nx.cfg`. The renderer looks up `sys_MaxFPS` at `main+0x2f581a4` and reads it at `main+0x2f571fc`.
- [patches.py](https://github.com/seedds/nxnative/blob/main/dm/games/0100582010AE0000/patches.py) halves the renderer's separate minimum frame duration. A write watch caught the constructor storing 0.033 seconds at object offset `+0xa78` (`main+0x2f705f0`). The render thread compares that field with elapsed time at `main+0x2f68254` and sleeps for the remainder. Changing the high half of the float to make 0.0165 seconds preserves that check and the game's own clock.

The [function matcher](../../../peanuts-docs/reference/rewriter.md#function-matched-cuts-for-unregistered-builds) found the constructor uniquely on 1.3.0 (cut at `main+0x2f705d8`) and v0 (`main+0x2f363a8`). Both store the same constant at the same offset and use the same elapsed-time check. The rewriter produced identical code for 1.3.0 with its build ID changed. The base game was checked offline only. Other titles have not been verified to advance at normal speed with this change.

On an M4 Pro with the windowed Mac host and Metal HUD, the “Look around” interaction went from **30.0 fps** (450 frames) to **59.5 fps** (893 frames in 15 seconds, frames 7016–7908, six missed presents). Median frame time fell from 33.31 to 16.67 ms. The longest frame took 88 ms. Two spikes above 650 draws around the transition into the submarine were 18.2 seconds apart at 30 fps and 17.9 seconds apart at 60 fps. The right stick still cleared the prompt. No missing shaders were reported.

## The sockets it never got (3decker-NX)

`DM_NET_LOCAL_UDP` was on for this game and did nothing: the engine makes its two wake-up sockets with `nn::socket::Socket(int, int, int)`, and that one entry point (`hle_offline.c`) did not ask `net_localudp.h`; every other call did. The log said so: `[asked] socket call refused (plain) 1` at the start with the option on, and never the line `a datagram socket inside this process`. Without them the engine runs with an empty socket manager, whose thread spins and whose game starts all fail ([CryNetwork](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#so_no_offload-and-so_no_ddp-are-accepted), found by nxnative on Crysis 3 Remastered).

No log of this game shows it (#3160 stopped itself earlier, over command memory); it has the same socket manager as Crysis 3 Remastered (nxnative's services page), so the same correction applies to it.

Corrected: that call makes the socket, `GetLastErrno` gives the real error while the option is on ("try again" on an empty socket, no longer "the network is down"), and `Shutdown` takes such a socket. `test_net_local_udp.py` repeats the engine's start through these calls. **Not run on a phone**, and whether it also ends each stopped picture in the reports is not known: the freeze under Open or the one below can be behind some. A new log should have `own UDP socket` in `[asked]`, no `socket call refused (plain)`, and `Network` far from 1000 ms/s. The option "Local network stand-in" turned off gives the earlier behaviour back.

## The engine's locks (3decker-NX)

CryEngine gives a lock back with a plain store, which a phone's cores may show to another core before what the lock protects ([CryEngine's locks given back with a plain store](../../../peanuts-docs/reference/threads.md#cryengines-locks-given-back-with-a-plain-store)). From [ibuhs/Crysis2RemasterediOS](https://github.com/ibuhs/Crysis2RemasterediOS) (MIT): its own small-block allocator gave one free block to two threads within seconds on a Mac, never with the barriers. In this build that is 393 stores in 428 functions (its count).

`DM_CRYENGINE_FIX` (`option` "Fix for crashes and endless loading" and `recommend` in `game.tsv`, on by default) puts a barrier before each of those stores as the game is loaded. The prepared game stays as it is. **Not run on a phone here.** With it on, the log says `lock releases in` with the two counts, or `the engine's locks are left as they are` with the reason.

**The loading screen that stays for good.** The file threads have the same code as Crysis Remastered's (`main+0x2bd3720`), where level changes stayed on the loading screen ([its page](../0100E66010ADE000/README.md#the-engines-locks-3decker-nx)), and get the same correction. ibuhs did not see that hang in this game. The log says `file threads look again`.

**The black picture at a level change that stays for good.** A thread that deletes itself (`ParticleCompute`, `ParticleCompute2`) runs its end twice (`main+0x43eae0`, called from `main+0xd07690` and `main+0xd076f4`); when another one ends in between, it waits for the first while it holds the lock the first needs, and `WaterUpdate`, the render thread and the main thread wait behind them. ibuhs saw it once in about 30 level changes on a Mac. The second run has nothing to do and is left out now. The log says `no longer take the list's lock twice`.

## Command memory (3decker-NX)

Report #3160 (1.9.4, Adreno 750) closed on loading the campaign with `nn::diag` abort. Its backtrace is `sdk+0x144f18` (the abort), `main+0x2f70574`, two host frames, `main+0x2e16b80`; the host frames are `cmd_cb_call` in `hle_nvn.c` (read in that version's library), so `main+0x2f70574` is inside the game's callback for more command memory. The callback slept for some time and then stopped the game.

The host's command records are larger than the console's, so a list that fits there can run out here, and the host then calls that callback. With `DM_NVN_CMD_OVERFLOW_HOST` (`option` and `recommend` in `game.tsv`, on by default) the list goes on in a host segment and the callback is not called. Not run with the game. If the picture still stops, set `DM_STALL_DUMP` to `10` in the advanced settings: the log then says what each thread waits on. `nvnDeviceApplyDeferredFinalizes`, logged by all three games, is not the lead: the author's runs on a Mac log it too and play on.

## The stopped picture: the render thread waits for the main thread (3decker-NX)

Report #4254 (2.0.3, Adreno 730), on a loading screen: `RenderThread` waits for a mutex, with no timeout, from the moment the picture stops (33.3 s of 33), from `main+0x2bab688` (via `main+0x2ed3de0`, `main+0x2d313c4`). The main thread is in no wait: it yields 9,500 times a second. The line does not name the mutex's owner; in Crysis Remastered (#3144), stopped the same way, it is the main thread.

So the two threads wait for each other, as in the one run on a Mac that [Crysis 3 Remastered](../0100CD3010AE2000/README.md)'s Open names. Crysis 3 Remastered's reports have since shown the other side: the main thread holds the mutex and polls for the render thread ([its page](../0100CD3010AE2000/README.md#the-stopped-picture-3decker-nx)). Why the console does not stop there is not known. The socket correction does not explain it: this report has no refused socket call.

**Tried here, not run on a phone:** `DM_LOCK_LEND` (`option` "Fix for the frozen picture" and `recommend` in `game.tsv`, on by default). Once the owner of the mutex has done nothing but yield for 250 ms, the render thread takes it over until it unlocks, and the main thread gets it back as it was ([A mutex whose owner polls for the thread that waits for it](../../../peanuts-docs/reference/threads.md#a-mutex-whose-owner-polls-for-the-thread-that-waits-for-it)). The console does not do this, and whether the render thread may draw that movie while the main thread stands in the middle of its update is not known: a close or a wrong picture there is possible where it only stopped before. To compare: a new save, choose the language, go on to the first mission; the option on and off. With it on, the log has `mutex ... lent to` once for each stop it ended, or `not lent` with the reason.

What would settle the rest is the main thread's stack while it yields. With `DM_STALL_DUMP` set to `10` the thread list now has it too (`stopped picture: 0x1001 guest stack`), and the log on the phone has it without any setting (both lines stay on the phone, no report carries them; `stopped picture: ... 0x1001 'main thread' ... in svc 0xb; stack:`, and `held by` for the mutex).

## The compute shaders of `main` (3decker-NX)

#5605 and #4846 count 1 dispatch a frame, #4254 3, and every one `0 compute` pipelines. [Crysis Remastered](../0100E66010ADE000/README.md#objects-that-flicker-and-vanish-3decker-nx), the same engine, keeps its compute shader in a record of `main` that the split left out. This game's two (`fb377fcb356fecd1` and `c0e141172e76d38e` in `pso_manifest.tsv`) may be left out in the same way, but **that is not shown**, and the logs also speak against it: they have no mark of cut lines, and a shader the library lacks would be named in a `missing shader` line, which none has. Another reading fits as well: the movie library's shaders are left out on purpose (`DM_VK_SKIP_NDVE`), and such a dispatch counts the same way, without a pipeline. The split now reads the engine's records, so a game prepared from 2.1.6 on has whatever they hold; no update is offered for it. What settles it is the line `dispatches not run up to frame` of the phone's own log, which names each shader and why (no report carries it). Not run on a phone; nothing says it changes the stopped picture.

## Open

The host reported `nvnDeviceApplyDeferredFinalizes` at startup and [conservative rasterization](../../../peanuts-docs/reference/rendering.md#conservative-rasterization-remains-unimplemented) in the mission (`nvnCommandBufferSetConservativeRasterDilate`). Neither blocked the opening. Their effect on later rendering and resource lifetime is unknown. Later missions and iOS remain untested.
