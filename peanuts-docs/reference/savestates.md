# Save states (experimental)

The whole game as it stands, written to a file and put back, in the same run or in a later one. Android, the standard and Legacy apps (the Mali app has them hidden: below), one game at a time: Game settings › Save states, off by default, which starts the game with `DM_SAVESTATES=1` and loads the host through `nxplace.c`. From SwitchUNative (MIT; NOTICE).

The game is ARM code on the phone's own threads, and much of what it uses is the host's: threads, events, Vulkan images, sound outputs, files. A state holds the game's memory as it is, and each host object that memory refers to as a description from which it is made again.

## What a state holds

| Part | Where | How it comes back |
|---|---|---|
| Guest memory: heap, mappings, module data, stacks, an Unreal game's heap, lent blocks and command memory | `hle_savestate.c` | Blocks of 256 KiB in LZ4; a load writes only the pages that differ |
| The memory map | `hle_svc.c` `dm_ss_map_*` | Mappings undone and made until they match |
| Threads, waits, events | `hle_thread.c` `dm_ss_threads_*` | Registers and thread block; a wait goes on with the time it had left. With the core lock (`core_preempt` lock) also whose turn it is on each core (`ss_turns`) |
| Host variables | `DM_SS_KEEP(v)` beside each | Copied |
| Open files | `hle_fs.c` `dm_ss_fs_*` | Opened again under the same handle |
| RAM disks | `hle_fs.c` `ss_disk_*` | Written into a fresh folder while the load can still be refused, which then takes the place of the disk's own |
| NVN: pools, descriptor pools, program keys and copies, buffer list, queue bindings | `hle_nvn.c` `nvn_ss_*`, `vka_exec.c` | Made again |
| Images the GPU wrote | `vka_tex.c` `vka_ss_*` | Their texels; every other image is read again from guest memory at its next use |
| Sound outputs, the audio renderer | `hle_audio.c`, `hle_audren.c` | Opened again with the blocks they still had to play |
| The renderers of an old SDK that the host serves, and their sessions | `hle_audren_svc.c` `dm_ss_rens_*`, `hle_sf.c` | Voices and mixes as they stood; a render thread is kept, started or ended |

The game's save files are never in a state and never written by a load. After a load the game has the memory of the older moment, so its next save writes that progress over the newer one: the launcher says so and copies the save before each load (`SaveStates.java`).

## Fixed addresses (only with the switch)

Pointers are not translated: everything lies at the same address in every run.

| Address | What |
|---|---|
| `0x0800000000`-`0x3700000000` | virtual memory pools |
| `0x3700000000` | command memory and program copies lent by the host |
| `0x3800000000` | an Unreal game's heap (`hle_ueheap.c`) |
| `0x3e00000000` | `libnxhost.so` (`nxplace.c`) |
| `0x3f00000000`, `0x3f80000000` | the game's modules, its NROs |
| `0x3fc0000000` | lent blocks (`dm_lend`) |
| `0x3fd0000000`, `0x3ff0000000` | the main thread's stack, thread blocks |
| `0x4000000000` | guest memory (with or without the switch) |

A state so belongs to one build of the app and one version of the game: the header's host hash and module list are checked first and another build's state is refused.

## Order of a load

1. The header, the parts and, for a state of another run, every block are read and checked.
2. The host's sound and movie threads leave, every game thread stops where it can be put back, the GPU finishes.
3. The last checks that need the game to stand. Until here a refusal leaves the game as it was.
4. The state is put back whole. A failure from here on ends the game with a message in the log.

## Threads that never come back on their own

A thread in host code cannot be described, so the stop is tried again until each stands in the game's code or in a kernel wait. Two kinds never got there: a sound thread inside `AudioRenderSystem::Update` (it waits for the render lock a hold keeps: `dm_audren_hold` now takes the lock while no update runs) and one in the blocking `oe::PopNotificationMessage` (it sleeps there for the whole game: `dm_ss_oe_nudge` sends it back with a repeated focus notice, 15, while the stop is asked for). Measured on a Fold 6: Mario Kart 8 Deluxe in a race, state of another run loaded; Paper Mario: The Thousand-Year Door now stops, and was then refused for its RAM disk (carried now, not tried on a phone yet). A menu with a movie behind it (Mario Kart 8 Deluxe's) gives a state for that run and that movie only.

## Refused, with a message

32-bit games; games that use OpenGL or Vulkan themselves; games that make code as they run (JIT) or run code hooks; a co-op room; a paused game; while the game writes its own save; a RAM disk with more than 256 MB or 8192 entries, or with anything but plain files and folders; too little storage. A state of another resolution scale is not refused: the running game goes to the state's scale first, as a live change does. Switch 2 games have none.

What is known beforehand (the Mali app without its developer switch, a 32-bit pack, a profile with guest Vulkan) is said on the game's page and beside its setting (`SaveStates.never`); what only a run shows is remembered from the last try with this build of the app (`SaveStates.last`).

## The Mali app

The code is in it (`dm/gfx/vk_android_mali`, the same parts as the standard engine's) and hidden: no phone has tried it. The line `DM_MALI_SAVESTATES=1` in `env.txt` in the app's folder makes the setting usable and, once the game's own setting is on, puts the button in the game menu. It is off by default and no screen offers it.

In that engine's copy mode (`DM_VK_MALI_STAGING`, on by itself with Arm's driver and PanVK without placed maps or an exported alias) the GPU works on a copy of the game's memory, and what it wrote reaches the game's memory late, or never in a pool the CPU has no access to. `vka_ss_copy.h` holds the order:

1. Before a state is made, with the game standing and the GPU idle, everything the GPU wrote is copied back into the game's memory (`vka_ss_bring`). Only then is the memory read. A piece that cannot be copied back, or work that is not done, refuses the save; the file of the last state stays as it is.
2. Before a load the same, so that nothing the GPU wrote earlier is copied back later over the state's memory. Then comes the memory, the pools and `vka_ss_send`, which gives the GPU's copy all of the game's memory again, and after it the images.
3. GPU writes the engine does not follow make saving refuse for the rest of the run (`vka_ss_untracked`), with the reason in the log: stores through storage texel buffers and buffer textures' atomics (`DM_VK_TBUF_GW=1` follows them), transform feedback, the mips of a drawn block-linear texture, a raw global memory store without a log or past its log's end, linear textures with `DM_VK_WB_MALI_SYNC=0`, and a virtual pool's range with a gap in it.

A shader that stores past the size the game declared for a storage buffer is followed over the declared size only. Bringing back fills pools that only the GPU used, so the game takes more memory after a save. The file is the same as the other apps' (`VER` too), and another app's state is refused by the host hash.

## Threads that take turns

With the core lock a thread waits for its core while the holder stands, so the stop never saw all of them standing. A thread that waits in game code (preempted) can now be stopped in that wait (`core_lock_take_uc`); one that waits at the end of a system call counts as leaving it. The state keeps each thread's place in its core's queue. A load draws the queues anew in that order after every thread has been given its state: a waiting thread looks for that before its ticket.

A movie, sound decoder or output stream that is open cannot be described (`dm_ss_bound`): such a state loads only in the run that made it. Images with MSAA, sparse images and video images are not kept.

## Adding something

- A `static` in an `hle_*.c` file that changes while the game runs: `DM_SS_KEEP(name)`.
- Something before a save or after a load: `DM_SS_BEFORE(f)`, `DM_SS_AFTER(f)`.
- Anything that changes an address, thread or allocation: behind `dm_ss_on()`.
- `dm_ss_on()` never from a constructor or anything it calls: the app sets its environment after the library is loaded, and the answer is kept for the whole file. `hle_nvn.c` asked there, so every run gave its textures the same serials and a state of another run mixed them (Princess Peach: Showtime! without its background).
- Any change to what is written: raise `VER` in `hle_savestate.c`.
