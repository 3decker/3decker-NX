# Mortal Kombat 1 (`01006560184E6000`)

<!-- PEANUTS: a 3decker-NX profile and note (neither Banana Native nor Peanuts Native has one for this title). -->

Base 1.0.0 (`v0`), SDK `15.3.2`, NVN graphics, Wwise audio, Havok, Bink movies, `NintendoSDK_movie` (`subsdk0`). NetherRealm's Unreal Engine 4 port with the mobile renderer (`SF_GLSL_SWITCH_MOBILE`).

## Status

**Provisional: not yet run on a device.** The profile was written on 2026-12-16 from the survey and a PC shader split; its memory keys are the survey's Unreal guess, the same as Dreadout 2's, whose `sdk` and `subsdk0` builds are this game's.

## Tested on

- Nothing yet. The first device will be a Samsung Galaxy Z Fold 6 (`SM-F956U`, Snapdragon 8 Gen 3 / Adreno 750).

## Builds

| Version | Display | `main` | `subsdk0` | `sdk` |
|---|---|---|---|---|
| `v0` | `1.0.0` | `08e8842919224d63e3b0e27c8cbcdb8f` | `368f01d5cb42f06cd125dc739d036719` | `8618895246b420329b77746b960a66ab` |

## Shaders

- RomFS: one pak, `MK12/Content/Paks/MK12-Switch.pak` (6.09 GB, version 11, 160,207 files, Zlib blocks, index not encrypted as far as `uepak.py list` needed).
- Two stored shader code archives in it: `ShaderArchive-Global-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (1,028 shaders) and `ShaderArchive-MK12-SF_GLSL_SWITCH_MOBILE.ushaderbytecode` (27,885). Every shader is an LZ4 block (Unreal 4.26 and later), so no Oodle decoder is needed: `uepak.py job` found 0 Oodle records.
- The split (`DM_UE_DECODE`, on Windows): `shaders: 27925 (compute 3434, pixel 18052, vertex 6439); sources game 26902, global 1023`; 6,439 vertex shaders are single-stage programs paired with a cover of 2 pixel shaders; 12,878 variation pairs.

## Memory

Not tried in 3decker-NX yet. Peanuts Native's open pull request #2799 (5b1e60bfd, aaron4567891-prog) prepares only the programs whose draws missed for this game, at any RAM size. Its author measured on an AYN Thor (15 GB, Turnip), in a fight, 6.55 -> 4.63 GB resident and 2.09 -> 0.71 GB of malloc. That was version 1.29.0 with 73,665 programs in its list.

Here the option **Prepare shaders from gameplay** (`DM_VK_PSO_DRAW_ONLY=1`, on by default for this game) does the same. Expect less than the author's figures:

- This profile (1.0.0) lists 12,878 pairs, about a sixth. All of them pair a vertex shader with one of two cover pixel shaders, which the game does not draw.
- A phone under 10000 MiB of RAM never prepared the list: report 854 (7.3 GiB) has `0 programs of the profile`. Nothing changes there. Report 348 (10.9 GiB) has `12878 programs of the profile (12878 prepared)`; phones like that one get the change.

The cost: a fighter or a stage not drawn before can miss for a moment the first time; it is prepared at the next start. A parts cache made earlier with the whole list is started empty once (`vkpg_list_dropped`), or it would fill the same memory; only the programs learned in play are made again, behind Preparing shaders.

## Videos

Not tried in 3decker-NX yet. Peanuts Native's open pull request #2797 (6880b478d, aaron4567891-prog) found why the Bink videos shake: the render thread wakes the decoder threads and submits the draw that shows their planes about 0.1 ms later; the decoders finish 2-5 ms after, so about one frame in ten was copied half decoded. Its author counted 20-80 bad frames a minute on an AYN Thor (Turnip, version 1.29.0), and about 4 with the change.

**Steady videos** (`DM_VK_VIDEO_SETTLE=1`, on by default for this game only) holds a submission up to 8 ms after the game made it, only within 250 ms of a copied video plane, and copies a plane again when the CPU wrote into it meanwhile. The hold ends early when the game waits for that work. Fights and menus are not held. To check: the intro and a story video with it on and off, their frame rate (the author saw 42-54 fps with a hold that did not end early), and the log's `submissions held` line.

## Slow story scenes on phones of 8 GB (3decker-NX)

Report #8325 (1.29.0, Adreno 650, 8 GB, 2.1.6, mods on): story scenes at 10 to 26 fps. Read from logs and code; **the change has not run on a phone**.

- **Not the GPU, the shaders or the game's files:** in the long frames the GPU works 4 to 7 ms, no pipeline is made, and the game's file reads take about 0.1 ms.
- **What is proven: our own copies to storage.** The game makes and ends small shader-code pools all the time. On a phone with less than 9 GiB the app moves each one into a file (`vka_mem.c`, File-backed pools) on the thread that makes it. The Adreno engine waits for the storage at every move; the Mali engine skips that wait while 2 GB stay available (`DM_MEM_FILEBACK_KEEP_MB`), which covered 257 of the 2,194 MiB in #5206. All seven reports from 8 GB phones that carry the count show it: five at the app's default, and #6601 and #6602 with **RAM saver** on, which does the same:

  | Report | Phone | Moved to the file | In the file, last seen in the log |
  |---|---|---|---|
  | #8325 | Adreno 650 | 1,886 MiB in 674 pools (1,530 frames) | 118 MiB |
  | #6322 | Adreno 650 | 5,559 MiB in 2,563 pools | 50 MiB |
  | #2843 | Adreno 650 | 3,519 MiB in 1,728 pools | 41 MiB |
  | #3241 | Adreno 650 | 1,971 MiB in 1,152 pools | 45 MiB |
  | #5206 | Mali-G615 | 2,194 MiB in 1,260 pools | 41 MiB |
  | #6601 | Mali-G615 | 1,511 MiB in 988 pools | 32 MiB |
  | #6602 | Mali-G615 | 1,680 MiB in 1,152 pools | 44 MiB |

  The moves a log happens to time took 3 to 25 ms each for 1.5 to 5 MiB.
- **A likely part, not proven:** a move holds the lock that the texture work needs to protect pages (`nvn_dirty_hold`). In #8325, 11 frames spend 48 to 104 ms in "changed textures" while all their uploads take 0 to 12 ms, which fits waiting for that lock. No line names the holder.
- **Changed:** `mem_fileback off`, as Dragon Ball FighterZ has for the same pattern. The cost: what was in the file stays in RAM (the system can compress it). The last column is only the last figure of a partial log, so the peak may be higher. The Mali edition's default on such phones also covers texture pools of 64 MiB or more (`fb_ram_small`), and those stay in RAM now too; #5206 (Mali, default) had none in the file at its last line. Phones with 9 GiB or more never did this. **RAM saver** still turns it on. Nothing has to be prepared again.
- **If memory gets worse:** `DM_MEM_FILEBACK_WAIT_MS=5000` without this row moves only the pools that live 5 seconds. Not proven on an 8 GB phone either.
- **What stays:** the scene also rebuilds large texture arrays nearly every frame (17.5, then 18.2, then 18.9 MiB; about 300 to 415 copies and 16 to 24 MB uploaded a frame, 15 to 40 ms), and giving back placed pools took 2.5 s in all (448 times). So this change alone may not reach 30 fps. `pool_giveback async` would take the second off the game's thread; another Unreal game had trouble with it (`01001BE01908C000`), so it is not set here.
- **Mods:** not shown to be the cause. Six other reports move pools the same way, and of those only #5206 says mods were on (the others do not say); whether the scene in #8325 is as slow without mods is not known.
- **To check:** the same scene before and after, and the log's `file-backed pools` lines gone. On an installed version: `DM_MEM_FILEBACK=0` in Extra environment.

## White picture with ARM's own driver (3decker-NX, open)

Reports #8330 (2.1.7), #6066 (2.0.8) and #4849 (2.0.5), all 1.29.0, all the same phone model (Mali-G925, system driver r49p1). #5598 (same GPU and driver, 1.0.0) says only "wrong colors".

- **Nothing is missing: the fight is drawn far too bright.** Three still frames of a video linked from #4849 show it: in the fight the bars and text are right and the fighters are faint shapes in white; the pause menu and the stage selection look right there. Players report menus too: #6066 has a completely white screen "in the game or menus" with the action faintly visible behind it, and #4849 says "White Menus". So it is not only fights, and which menus is not known.
- **Only ARM's driver so far.** #7171 is the same phone model with PanVK: it speaks of black marks near the bar and smooth play, not of white. No other Mali report of this game, nor of Mortal Kombat 11, says white. ARM's driver there runs in the engine's copy mode (no placed memory), PanVK does not, so the driver and the copy mode are not told apart yet.
- **Guess: the automatic exposure goes to its maximum.** An exposure histogram cleared by one compute dispatch and filled by the next, with no barrier between them, does that in `0100317013770000`; here dispatches are ordered only by the game's own barriers. The other candidate is a value the GPU writes and the copy mode hands on late. The shader was not identified: its names are not in the archives.
- **Ruled out by the reports:** background pipelines (on in #6066 and #4849, off in #8330), the upscaler (both kinds), RAM saver and "More room for the game" (#4849 has neither).
- **To find out, one at a time, in Extra environment:** `DM_VK_DISPATCH_ORDER=1` (a barrier after every dispatch); then `DM_VK_AHB_ALIAS=1` (shared memory instead of copies; experimental, only tested on a PC). White gone with the first: a missing order between dispatches. Gone with the second only: the copy mode. Neither: the driver or a shader.

## The bars at the bottom (not yet tried here)

Peanuts Native's pull request #2798 (7b6f1e3a) found that the meter bars sample
RGB_DXT1 textures with transparent texels, which Vulkan's BC1_RGB reads as opaque
black: a black background, flashing, and a block above the bar. An earlier build of
it showed them right on an AYN Thor (Turnip) with version 1.29.0; this profile is
1.0.0. `DM_VK_BC1_ALPHA` (**Meter bar fix**, on by default for this game only) does
the same. No preparation is needed again. To check: a story fight with it on and off,
and that no other picture gained holes.

## Frame rate (1.0.0, by disassembly; the cap of 30 measured on one phone)

What sets the game's speed: a fixed time step a drawn frame, never the time that passed. The game's own controller (`UNRSFrameRateCustomTimeStep`, `UpdateTimeStep` at `main+0x21010a8`) gives Unreal 1/60 s or 1/30 s a frame by its mode, and the engine then does not wait (`main+0x144077c`): only the present interval holds the real speed. There is no clamp and no catching up, so a late frame is lost time.

| | Mode | Unreal's step | Fight steps a frame | Interval | Speed at a real 30 fps |
|---|---|---|---|---|---|
| Fights | 1 (60 fps) | 1/60 s | 1 of 1/60 s | 1 | half |
| Intros, menus, Fatal Blows, Fatalities | 3 (30 fps) | 1/30 s | 2 of 1/60 s | 2 | full |

- The mode: one byte that forces it (`main+0x9aec2cc`, 0 = not forced, read first by every reader), then a request word per mode (`+0x9aec2d0` 60 fps, `2d4` 30 fps paused, `2d8` 30 fps, `2dc` unlocked). The begin-frame handler (`main+0x51f7564`) takes a changed mode at once: step, `rhi.SyncInterval`, frame budget and a few quality variables (cloth, kinematic bones, occluders, lights).
- The fight: `main+0x121bf60` runs int(max(speed × (2 in the 30 fps modes, else 1), 1)) steps a frame, each a constant 1/60 s (the factor at `main+0x121c06c`, the loop from `0x121c0b4`). The step is the one the online resimulation repeats, so its hits, moves and frame counts do not depend on the drawing rate. `speed` is the game's own fight speed (float at `[main+0x9b98670]+0x43c`, 1.0; scripted scenes set it).

**A cap of 30** (Game settings › Frame rate cap, or the in-game panel) holds the byte at 3 (`fps_lock` rows, `hle_fpslock.c` `nrs_tick`): a phone that draws a fight at 30 fps then plays it at full speed. The default cap stays 60, where fights are as they were. Not used in online play (`[main+0x9af7078]+0xa20`). No new Prepare.

**Measured** on 2026-12-31, one phone (Galaxy Z Fold 6, Adreno 750, Turnip), test build of 2.1.3, offline two-player Versus, the round timer in screen recordings against real time:

| Cap | Drawn fps | Speed of the fight |
|---|---|---|
| 60 | 60 | 100 % |
| 60, held at 30 by the frame limit | 30 | 50 % |
| 30, held at 30 by the frame limit | 30 | 100 % |
| 30, held at 25 by the frame limit | 25 | 83 % |
| 60, GPU overloaded | 44 to 50 | about 75 % |
| 30, the same fight, GPU overloaded | about 27, then 29.6 | about 90 %, then 100 % |

Changing the cap in the middle of a fight took effect at once both ways. The sound of a hit stayed with its picture (10 hits at 30, 5 at 60; no drift). **Not tested:** Fatalities, the story, online play, a phone with a weaker GPU, version 1.29.0 (below).

- **Below 30 fps** each frame is still 1/30 s, so 25 fps is 83 % of the speed (42 % without the mode). A third step is possible with the game's own `speed` at 1.5 (int(1.5 × 2) = 3), but Unreal's step would stay at 1/30 s for what is not in the fight step (effects, cloth, perhaps the camera). Not done.
- **Sound:** Wwise plays in real time whatever the frame rate; the game only starts sounds, from its steps. At half speed the music and voices run ahead of the fight; at full speed they agree again.
- **Input:** read once a drawn frame as far as the code shows, so both steps see the same buttons, and a press takes up to one 30 fps frame longer.
- **The 30 fps scenes at a cap of 60** ran almost twice as fast: the same Fatal Blow took 15.7 s at the cap of 30 and 8.8 s at 60 (56 to 60 fps drawn). The host held `rhi.SyncInterval` and the present at 1 vsync while each frame was 1/30 s of game time. Now `nrs_tick` reads the mode the game is in (the forced byte, else the first request of unlocked, 30 fps, 30 fps paused, 60 fps, as the begin-frame handler does) and both are 2 while it is a 30 fps one, 1 again in the fight (`dm_fps_lock_scene`). Host tests only, **not yet run on a phone**. To check: that Fatal Blow at 60 takes about 16 s and draws 30 fps, and the fight after it 60. Not covered in 1.0.0: the 60 fps mode with the word at `main+0x9aec310` at 1, which the controller also steps by 1/30 s; never seen. 1.29.0 has the same word at `main+0xb147038`, and there it is read.
- **Version 1.29.0** (report #7706, Mali-G615, a cap of 30: "always slow motion", 28 to 29 fps drawn with interval 2, so the fights ran at about half speed). Until now a cap of 30 there only made every phone slow. Its main (build `6e3d5f5c37d6ab858d2fd8bab6946bee`, read from the update) has the same controller at other places and with one change, so `game.tsv` has two rows of its own:

  | | 1.0.0 | 1.29.0 |
  |---|---|---|
  | Step count of the fight | `main+0x121c03c` | `main+0x19a5174` |
  | Byte that forces the mode | `main+0x9aec2cc` | `main+0xb14701c` |
  | Request words (60, 30 paused, 30, unlocked) | from the byte + 4 | the same |
  | Word that makes the 60 fps mode step by 1/30 s | `main+0x9aec310` | `main+0xb147038` |
  | Online state | `[main+0x9af7078]+0xa20` | `[main+0xb156040]+0x498` |

  - **The one change:** the fight's step count also doubles when the last word is 1, whatever the mode. The words of the code around it are different too, so `nrs_words` knows both shapes and takes no other.
  - **Online:** the byte at `+0x498` is the state of the game's rollback (0 off, 1, 2 keeps snapshots, 3 in use). Any state but 0 keeps the forced mode out, and a cap of 30 is then in slow motion, as before this change. Which modes set it, read in the program:
    - A mission decides it (`main+0x22d341c`) from its own `mInitialRollbackState` (`+0x750`) and `mEnableNetworkInputs` (`+0x763`). With the second off it stays 0 by the game's own `NRS.SwitchOfflineMode`, which is 1 from the start: offline fights, by the code.
    - The tutorial, offline, turns on `NRS.SwitchForceRollbackEnable` (the game's own help text: it keeps snapshots to go back to the start of a chapter). That skips the rule above, so the state is not 0 there.
    - The online modes (`UGameModeOnlineKoth` and another) turn on both mission values: 3, but 2 first while a start flag is set (`main+0x22d2d94`), and 2 again when `main+0x1eabdcc` steps down from 3.
    - So **2 is both the tutorial and a moment of online play**: the byte alone does not tell them apart, and the check stays as it is. What may: the value of `NRS.SwitchForceRollbackEnable` beside a state of 2. Not proven (nobody has read both in online play), and not used.
  - **In the log (since 2.1.9):** at a cap of 30 the phone's log has a line at each change, `main: 30 fps reason of the game N at S s` (`hle_fpslock.c` `nrs_why`): 0 the cap is no longer 30, 1 the mode is in, 2 the game has asked for no mode yet, 3 the byte cannot be read, 4 the game forces a mode itself (it can be the 30 fps one), 0x101 to 0x103 the byte's state. No such line at a cap of 30: the profile's rows were not taken. Reports do not carry it (`Feedback.SEND_MK1_30FPS`): only a player who shares the log shows it. Report #8227 (slow motion at 30, perhaps the tutorial) had no such line.
  - **At a cap of 60** its own 30 fps scenes get interval 2, as in 1.0.0.
  - **Read in the code and tested on a PC** with its real words and addresses. **Not run on a phone.** To check: a fight's clock at 30, a Fatal Blow at 60, and the line above in the tutorial, practice and a fight at 30.

## Open

- First boot, memory keys, frame rate cap and game speed (fighting games usually step by frame), Bink movies, both drivers.

## Pools given back during fights (3decker-NX)

Players' logs (52 of them) count 1,000 to 7,700 memory pools of about 2.5 MiB finalized in a session, 2 to 7 ms each where the game finalizes them; in #7114 (Xclipse 530) 7,680 in 44,356 frames, 5.7 ms each. The option **Faster loading test** (`DM_VK_GIVEBACK_ASYNC`, off) gives them back on a worker thread. **Not run on a phone with this game.** To check: the same fight with it off and on, the `[longframe]` lines' `give-back` and the lows.

## Stops at the start or before a fight (3decker-NX)

- **1.29.0, #3126 (1.9.4), #2166 and #2177 (1.8.4):** the game stops itself in its first second. #3126's text is Unreal's `I/O Error ' (Not Found)'`: a chunk that is in none of the containers it opened; another player runs the same version and DLC. It has no name in it, so the log now lists the last of its own files the game asked for and did not get (`game files not found`, dm/host/fs_missing.h), which a report carries as `missing_files`, and the containers it opened (`before the abort:`). A chunk missing inside the containers is not a file, so it still has no name; the line says whether a whole `.utoc`, `.ucas` or `.pak` was asked for and was not there.
  - **What it looks for** (read in 1.29.0's main; the same calls in #3126, #5100, #5196, #5244, #6553 and #3716, apps 1.9.4 to 2.1.6): Unreal's global name table, chunk type 8, the first part it asks its containers for (`main+0x1898e28`). It is in `MK12/Content/Paks/global.utoc` (621 bytes, three chunks: types 7, 8 and 9) and `global.ucas` (1.6 MB). #3716 opened `global.utoc` and `MK12-Switch.utoc`, so the files are there; the game leaves a container out without a word when its table does not read right, and then stops at this. Not a DLC, a language or a save: those come later.
  - **Why the table could not be used is not known.** What the logs say: it lasts on a phone, it does not come and go between starts. #3364 and #3489 are one phone: it stopped twice, two hours apart, with two packs and two drivers, and played a day later with the first pack's version again, so the setup was changed in between. #5196 and #5244 are one phone too, 45 minutes apart. Other players start 1.29.0 on the same apps, and nothing between 2.0.2 and 2.1.6 changed how these files are read. Fits all of it, without proof: a copy with bytes that are wrong or not there yet, since a `.nup` whose size is right opens even when part of it is still zeros (a copy or a download that reserves the whole size first). No read that fails only sometimes was found: the game reads the table in order on one thread, and the host tries interrupted and partial reads again. Since 2.1.9 the host checks the tables when the game stops this way (`fs_stop_check`, dm/host/fs_reads.h), and the notice says to import the game again only when one is damaged (`game-file-damaged`). The log on the phone says what the check found (`fs: the game stopped; …`): as it was imported, the cause is another; not checked, nothing is known; as it was imported but the game got other first bytes, a read of ours went wrong. Reports do not carry it (`Feedback.SEND_FILE_CHECK`): only a player who shares the log shows it.
- **1.0.0, #460 (Adreno 740, 1.6.0), #1919 and #2922 (Xclipse 540), #7200 (Adreno 825, 2.1.2), and once on our own phone with 2.1.3 (Adreno 750):** `RHIThread` jumps to a heap address, `lr=main+0x105903c`: see [The jump in `RHIThread`](#the-jump-in-rhithread-3decker-nx). 1.29.0 has one of the same family, #6671 (Adreno 725, 2.0.7), there too.
- **Mali, ARM's own driver, #3920 (1.29.0, Mali-G925, r49p1; being tested):** the driver faults at address 0x10 (`libGLES_mali.so+0x92ca30`) in `vkCmdBeginRenderPass` for a pass without attachments (its draws only write memory): the replay gave no list of views, having none to give, and ARM's driver reads that list's count without looking whether it is there. The validation layer accepts the call, so it is the driver's fault, and the replay now always gives the list, empty (`DM_VK_NOATT_LIST`, `0` = as before). Reproduced on a PC with a driver model that makes the same read; not tried on a Mali phone.
- **1.29.0, #7171 (Mali-G925, PanVK, 2.1.2; the intro of the second match), cause unknown:** `TaskGraphThreadHP 3` reads address 0 at `main+0x1442b24`. The function (`main+0x14425d8`) fills a list on a worker thread: for each of four objects it takes the pointer at `+0x28`, puts it in the list and calls it. The first object's was good and the second's (`0x3234e87828`) was 0, and still 0 when the log was written. The object itself was there. The game's code has no check for that; who empties it, or has not filled it yet, is not in the log. Nothing ties it to the lock below. One report in 117 of this version, so no patch: one that skips the object would hide the cause.
- **Not the same:** #3881 (Adreno 750, Turnip) runs at 30 fps with a black screen, cause unknown; #3874 (Adreno 650, 1.9.2) is a GPU hang without details; #3903 (Mali-G720, PanVK) is about speed and has no log.

## The jump in `RHIThread` (3decker-NX)

`crash-game-jump`, `lr=main+0x105903c`, `pc` = `x8` = a heap address, when a stage or a scene is loaded (1.0.0; reports #460, #1919, #2922, #7200 and one log of our own). Read from the disassembly and those five logs; **the change has not run on a phone yet**.

- **Where:** `main+0x1058f80` deletes the render objects whose GPU fence has passed (the list at `main+0xb8f1308`) through their first virtual function. The object in `x0` was already freed: its first word is a link of the allocator's free list. The blocks beside it are 32-byte ones, and four of the five logs show the class at `main+0x992cfa8` there, a pooled uniform buffer. An object that is freed by this same list and is still in it was put there twice.
- **How one gets there twice:** those buffers come from a pool by size (`main+0xb8f21f0`) with a spin lock of its own (`main+0xb8f21e8`). Taking it is ordered (`ldaxr`). Giving it back is a plain `str wzr` with no barrier before it, at all its seven places. Of the 238 locks at a fixed address in this `main`, it is the only one given back so. Armv8 lets the store of 0 be seen before what was written under the lock, the count of free buffers among it: the next thread takes the lock, reads the old count and gets the same buffer as the thread before. Two uniform buffers then own it and both put it in the list.
- **Why only when something big is loaded:** "deleting" such a buffer puts it back in the pool, which is harmless twice; only past 1,000 buffers in one frame (`main+0x19a6550`) is it really freed. The five logs had deleted 1,216, 2,118, 1,784, 1,230 and 1,795 objects in that pass (`w21`): every one above 1,000.
- **Fix:** `patches.tsv` puts `dmb ish` before each of the seven stores. The code around them is as shipped. The game is prepared again. The rewriter, run on a PC on this `main`, places the seven stubs; `dm/tools/tests/test_mk1_pool_lock.py` checks the rows without game files.
- **1.29.0 has the same fault** (read from the update's `main`, build `6e3d5f5c37d6ab858d2fd8bab6946bee`): the pool is at `main+0xcf6c1c0`, its lock at `main+0xcf6c1b8`, taken with `ldaxr` at five places and given back by a plain `str wzr` without a barrier at seven (`0x1417604`, `0x1417b08`, `0x1872d48`, `0x1ed9e80`, `0x2817d38`, `0x507d110`, `0x507d520`), and a buffer is really freed past 1,000 in a frame as in 1.0.0 (`main+0x1ed9b50`). #6671 closed in the function that empties the same list (`main+0x1fc7cec`, the list at `main+0xcf6b2f8`): `RHIThread` at `main+0x1fc7db8` read address 0x5e, so the list held something that is no object. That report has no log, so whether this lock is behind it is not known.
  - **The option:** **Stage loading fix** (`DM_MK1_POOL_LOCK`, off). One report is too little to make everybody prepare the game again, and a row of `patches.tsv` would: it is in the key of every version. So the same repair goes in as 28 code words when the game starts (`option_patch`): each store becomes a branch to a gap between two functions, which holds `dmb ish`, the store and the branch back. No pack changes, and 1.0.0 keeps its own rows. **Not run on a phone.**
  - The loader checks all 28 words first and stops the start when one is not as expected, so a `main` changed by a mod may need the option off.
- **Proved:** the object was free when the list reached it, the lock has no barrier, it is the only one so, and all five logs are above 1,000. **Not proved:** that the two entries come from this lock; nobody has watched two threads get one buffer. If a log of a version with this change shows the same `lr`, there is another path.
- **To check on a phone:** Versus fights one after another, a new stage each time, with the cap at 30 and at 60. Reports of the next version with `lr=main+0x105903c` decide it.
- On the Switch the same order is allowed by the rules; why it does not show there is not known (`peanuts-docs/reference/threads.md`).

## Mali phones of 8 GB: memory

- **Closed by Android for memory (#4698 and #6602, Mali-G615, `lmkd`) with 2,025 and 2,125 MiB of images;** Adreno phones have 558 to 916 MiB (#6322, #6445, #7012, #7200, #7540). The Mali engine unpacks BC textures. Part of it stays: the 1024x1024 arrays of 23 normal maps (format 0x49, 76.7 MiB each) are not packed. Android phones with more memory, or with an Adreno GPU, are as before.
  - Since 2.1.8 the app keeps its colour textures as ASTC on Mali phones of 8 GB or less (`MemLevel.maliTextures`, `DM_VK_MALI_TEX_OUTPUT=1`; why it needs 2.1.8's engine: [Demon Slayer](../0100309016E7A000/README.md)). Nothing has to be prepared again. Normal maps and HDR textures stay unpacked, so the saving is not known. **Not run on a phone:** check the `memory:` line ("N textures as ASTC: X MiB instead of Y"), the picture, and how long a load takes. `DM_VK_MALI_TEX_OUTPUT=0` in Extra environment turns it off.

## 3decker-NX: a crash while loading, cause not known

- **Report #8371** (1.29.0, Adreno 660, 2.1.6, cheats and mods off): about 39 s in, the game's `GameThread` reads address 0 at `main+0x1f18634`, called from `main+0x1f15600`. One report only, so nothing was changed. A second one with the same two addresses would show that it repeats.
