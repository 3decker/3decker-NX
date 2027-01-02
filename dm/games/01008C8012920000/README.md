# Dying Light Platinum Edition (01008C8012920000)

> **3decker-NX:** its author and others report runs on Android in another app (below); our own team has not run it here yet.

Chrome Engine 6 (Techland), NintendoSDK 12.3, NVN. Update v327680 (1.0.5). The main build is 8c93b930348c9787.

Not run on our own devices yet: the runs below are reported runs on an AYN Odin 3, with no log in our hands.

## Status

**Plays** in reported runs. On an AYN Odin 3 (Turnip) the intro movies, the menus, the opening cinematic and the Tower render right. Checkpoint saves load from Continue. It holds 60 fps by default (60.6 measured in the Tower, GPU 5.5 to 8 ms a frame). The game's own rate is 30, and every cap from 20 to 120 is offered (display pacing). At a 120 cap the Odin reaches 64 to 88 fps, with the CPU held at 1.79 / 1.96 GHz by its performance mode.

## Tested on

Reported runs: AYN Odin 3 (Snapdragon 8 Elite, Adreno 830), Turnip; the update v327680 (1.0.5) build below. Played as far as the Tower's first room: intro movies, menus, the opening cinematic, Continue from a checkpoint save. 60.6 fps in the Tower at the default cap (GPU 5.5 to 8 ms a frame); 64 to 88 fps at a 120 cap. Not run on our own devices yet, and no log from these runs is in our hands (below tier A until a run with its log is attached).

## Builds

| Version | Module | Build ID |
|---|---|---|
| update v327680 (1.0.5) | `main` | `8c93b930348c978708ae9e6bc0c9cca9` |
| update v327680 (1.0.5) | `subsdk0` | `434729719bfacada3bd0ed4842a10e55` |
| update v327680 (1.0.5) | `sdk` | `dfa12b7019fffbe725fa4b4f1335988c` |

## What it needed

- **Address space** (`address_space 39`): the engine reserves a 12 GB region in its static constructors (`main+0x730348`) and maps up to 8 GB of it at start. Only a 39-bit layout's alias region (the Switch's 64 GB, reserved without commit) holds that, so the profile states that address space type; it is inferred, not read from the NPDM. The reported runs used a 15 GB `mem_alias` instead; `mem_reserve 0x158000000` keeps their 768 MB heap region (main never sets a heap). With the provisional 4.4 GB alias region it stopped in `nninitStartup` with `Allocation error encountered: 1 (VIRTUAL_MEMORY_ALLOCERROR_OUT_OF_PHYSICAL_MEMORY)`.
- **Friends** (`hle_friends.c`): the game asks for the account-ID overload of `nn::friends::GetFriendList` while starting (`main+0x1e1ce94`). Without a hook the SDK connected to `friend:u` itself, which the host does not serve, and aborted with Result 0xe15. The hook returns an empty list.
- **Movies** (`hle_movie.c`): the engine's video thread (`main+0x91188`) points the output `movie::Buffer` at its own frame memory with a capacity of 8, then copies the planes out of that memory into three linear R8 textures. The SDK's CPU mode (`DecoderImpl::GetOutputBuffer`, `subsdk0+0x11c320`) writes the frame to `Buffer::Base()` without checking the capacity, and the engine relies on that. The host refused the frame, then lent one of its own; either way the engine copied its untouched memory, and every movie drew one flat colour. The host now writes the frame into the client's memory, as the SDK does, and lends a frame only to a buffer with none.
- **Dual-source blending:** `dual_want.tsv` lists the 83 pixel shaders that write exactly colours 0 and 1 (a superset; Android has no `DM_NVN_DUAL_WANT`). Without them the log had `[RED] vk: a SRC1 blend factor with no dual-source module`, the second source read as zero, and the 3D scenes lost their lighting (the Tower room near-black, the menu character a silhouette).
- **Frame rate** (`fps_limit 60`, `fps_limit_present 1`, `fps_limit_max 120`): the game presents at interval 2 and steps its logic by the time between frames. masagrator's [FPSLocker-Warehouse](https://github.com/masagrator/FPSLocker-Warehouse) patch for this build (`SaltySD/plugins/FPSLocker/patches/01008C8012920000/8C93B930348C9787.yaml`) assumes the same: it changes no frame limit, only dynamic resolution's timings and the dynamic GPU clocks. Display pacing with the host's frame limit does the rest.

## The stopped picture (3decker-NX)

Reports #1479 (1.8.3, Adreno 640), #3877 (2.0.2, Adreno 750) and #4006 (2.0.3, Adreno 720), three phones and three drivers: the picture stops, and from then on the main thread keeps a whole core busy (984 and 995 ms/s in #1479 and #4006; 647 in #3877, over 30 s the stop fell in). In #3877 and #4006 the sound falls silent with it. In #4006 it makes **not one system call** more (1,491,014 in three lines over a minute; the last one is a finished wait for an address). Its two workers (`0x1004`, `0x1005`) went to sleep at the same moment, from `main+0x260d24`, their place for having no work; the movie's audio reader (`main+0x2ed754`) 0.7 s later. #3877 and #4006 were in a movie, with 761 write-protected pages released a frame (one 3.1 MB picture, in about 24 write faults); #1479 was in play. So nothing is left waiting for the network, a file or the decoder: #3420, from #1479's phone, says the same in words, and its log ends before the stop.

A thread like that either loops in the game's code or repeats one write that faults for ever. The second was possible here: the write tracker answered "run it again" without end for a page left read-only that it did not hold as protected (`nvn_dirty.c`). Now such a page is made writable after 0.2 s, with the line `write that never ended`. **Whether that is this game's stop is not known**: no log says where the main thread runs. The next one does, on the phone: `stopped picture: ... 0x1001 'main thread' ... runs at main+...`, three times 20 ms apart.

## The stop and a crash in later versions (3decker-NX, 2027-01-01)

- **#7842 (2.1.4, Adreno 750, Turnip) is the same stop, and not in a movie:** 16 minutes in, the picture stops with the main thread at 997 ms/s and not one system call more (54,280,382 in both lines, 30 s apart), its two workers asleep from `main+0x260d24` and the sound silent. The last movie had ended some 15 minutes earlier. This version has the fix for a write that faults for ever, and the part of the log that was sent has no `write that never ended`: that explanation loses weight, and a loop in the game's own code gains it. Not proven: nothing sent says where the thread runs. Its game was prepared by app 0.2.3: preparing it again is a cheap first step.
- **#8334 (2.1.7, Adreno 750, another Turnip build and another phone model) is the same stop:** about 11 minutes in, with the 30 fps cap. The player closed the game 17 s after
  the last picture. The main thread is in no wait, and its last system call is the same as in #7842 (`0xb` from `sdk+0xdc053c`). The two workers are asleep from
  `main+0x260d24`. The last movie picture was 662 s earlier, so this stop too was not in a movie. The part of the log that was sent has no `write that never ended`.
- **#7478 (2.1.3, Adreno 750, Turnip) is a crash, not the stop:** SIGSEGV reading address 0xb at `main+0x732cbc` (return address `main+0x274bac`), in a loader thread while a level loads. The code is next to the 12 GB region's constructor (`main+0x730348`), so it looks like the engine's own memory allocator, and the bad pointer was read from a page that holds float data. The thread's last eight system calls are all MapPhysicalMemory.
- **A possible link, not proven:** an allocator whose lists are damaged can crash in one run and go round for ever in another.
- **Read and ruled out on the host's side:** the movie's writes stay inside the frame (1920 x 1080 x 1.5 = 3,110,400 bytes, no 1088 rows); memory that is mapped again reads as zeros (a released range gets a fresh anonymous mapping, and a page opened before is cleared, `alias_initialize`).
- **What settles it:** the line `stopped picture: ... 'main thread' ... runs at main+...` of one stop.

## Open

- The Warehouse's dynamic-resolution timings are not taken. The game keeps its 30 fps targets, so it never lowers its resolution at a higher cap. The rows need an auxiliary data page (`fpslocker_plan` with relocations).
- `[RED] nvnDeviceGetInteger unknown item 0x61` at boot, and one `color clear of target 0, which is not bound`. Neither has a visible effect so far.
- Tested as far as the Tower's first room.
- **The stopped picture is not the network's (section above; #1517, Adreno 825, fits it too).** `Created the SSL context` and a network request every 3 to 4 s are in the logs of runs that play well too (#3021, #3027, #3351), all of them are answered, and no socket call is refused, so it is not World War Z's or Crysis' case.
