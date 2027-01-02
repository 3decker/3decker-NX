# Mortal Kombat 11 (`0100F2200C984000`)

> **3decker-NX:** profile from [nx2android](https://github.com/shirai91/nx2android) (its `nxnative/` folder, 376d4ff; by Gnaoh Neyugn, MIT). One player says it works for them on 2.1.4 (#7684), and our own run was two fights on one phone ([Frame rate](#frame-rate)). The other runs described below are from other apps or devices.

## Status

- Unreal Engine 3 (NetherRealm), Nintendo SDK 9.3.1, NVN.
- Builds: 1.0.26 (`v1703936`). The preparation takes these versions only.
- Reported there as **playable**. In 3decker-NX one player (Adreno 732) reached the title and no further. Another says the game works for them on 2.1.4 (#7684), and we ran one fight at each of two starts ([Frame rate](#frame-rate)).

## Frame rate

Normal speed on a phone that gives 30 fps (1.0.26 only, asked for in report #127). Measured on one phone, below. Read in main's code (it has its symbols); the two functions that matter were also run on a PC.

- Every step of the game is 1/60 s and no real time is measured, so a phone that draws 40 fps plays at two thirds of the speed. Only the Krypt uses 1/30 s (`appGetFPS`, float main+0xa6e78f0).
- The game has a 30 fps form of its own, "frame skipping": while the word `GT_GSkippingFrameBitField` (main+0xac66ad8, one bit a reason) is not 0, it draws every second step only (`ComputeFrameRenderingSkip`, main+0x1274c28).
  `appEnableFrameSkipping` (main+0x861548) sets a reason and, with the first and the last one, the interval `GT_GFramePresentInterval` (main+0xa6e78e8) to 2 or 1.
  - Reasons seen: 0x8 main menu, Fatalities, Fatal Blows and cinematics; 0x40 Krypt; 0x2040 character customization; 0x1000 loading screens.
- **A frame rate cap of 30** adds a reason of the host's, 0x200 (`hle_fpslock.c` `skip_tick`, two `fps_lock` rows): a fight then runs two 1/60 s steps a drawn frame. No code of main gives 0x200, and the game leaves it out when it picks its heavier 30 fps picture, as it does a loading screen's.
- **Never in online play**: the game's online state (main+0xbe5a9a8) is above 1 from entering online to leaving it.
- Both rows apply only when the words of the game's two functions, and the pointers they load, are the ones expected.
- **At a cap of 60** nothing is written. The game does not set NVN's present interval: it waits in its own end of frame (main+0xa90ea0) until 1/30 s has passed, so its 30 fps scenes should not run double at 60 as Mortal Kombat 1's did.
- Each drawn frame is two steps and no more: under 30 drawn fps the game slows again, in proportion.
- Likely, not measured: some effects and the interface's resolution follow the interval, so a fight's frame can cost a little more at 30 than at 60. The `.mko` scripts can set reasons too, and were not read.

**Measured** on 2027-01-01, one phone (Galaxy Z Fold 6, app 2.1.4), one fight at each of two starts, the fight's clock against real time:

| Cap | Phone | Speed of the fight |
|---|---|---|
| 30 | gives 30 fps | normal: 28 counts of the clock in 27.96 s |
| 60 | held at 30 fps | half |

**Not checked:** the sound, a Fatal Blow and a Fatality at both caps, the cap changed in a fight, and an online menu (the log should say `not used in online play`).

## Patches

- 1280x1080 preview textures take the uncompressed path: the static preview textures of exactly 1280x1080 draw corrupted through the compressed path of RHICreateTexture2DFromDecompressedImage.

## From the source profile (another app)

### Game version

- Update 1.0.26 (`v1703936`) over the base game. The tested data pack also included 31 DLCs.

### Frame rate

- 60 fps in fights, and 30 fps in menus, Fatalities, and fight endings (the game's built-in caps).

### Tested devices

| Device | GPU | Vulkan driver | Game version | nx2android | Result |
|---|---|---|---|---|---|
| RedMagic 11 Pro (NX809J) | Adreno 840 | Turnip Gen8 V39 patched (Mesa 27.0.0-devel, git-2648b2059f) | 1.0.26 | `v0.4.0` | plays well: Konquer Story mode and Klassic Towers for 30 minutes; 60 fps in fights, 30 fps in menus and Fatalities/fight endings |
| Redmi Turbo 3 | Adreno 735 | - | 1.0.26 | - | playable |

Tested on RedMagic 11 Pro with PR #723 (`bbe108ab2c1c9d5fbd1e87171a852ee9abe8185b`) and PR #724 (`8bb4a4e71595f8457bd75e66c1a5e67da120af92`).

### Quirks and known issues

- Menus, Fatalities, and fight endings run at 30 fps due to the game's built-in frame-rate caps; fights run at 60 fps.

## Open

- **Slow loads and a very slow customize menu (3decker-NX; a player with an Adreno 732 and 8 GB says the whole game then stays slow until it is opened again).** Two things, and only the first has logs.
  - **Seen in the logs:** for each piece it loads the game makes a memory pool of 2 MiB and finalizes it. The 13 logs of players that count them past the start have about 13,700 before the title (1.2 to 3.1 ms each, 17 to 42 s in all on Adreno) and about a thousand more in 20 s when characters load (#2635: 34,112 to 35,072, 2 fps meanwhile). Each give-back waits for the GPU, copies the 2 MiB and frees it on the thread that finalized the pool.
  - **The change:** the option **Faster loading test** (`DM_VK_GIVEBACK_ASYNC`, off) gives them back on a worker, as `pool_giveback async` does for DRAGON BALL FighterZ. At most 128 MiB wait for the worker, in both engines, when the option turned it on (a game whose profile has `pool_giveback async` has no limit, as before); past that the game's thread gives its own pool back, so a start with 27 GB of pools cannot fill the memory. **Not run on a phone.** Which thread of the game finalizes them is not in the logs, so how much a menu gains is not known.
  - **Not known:** why it stays slow afterwards. No log shows that menu followed by a fight. What would tell, in one log with a fight, the customize menu and the same fight again:
    - `pace up to frame N`: 29.9 or 30.0 fps in the second fight with a low `GPU busy` means the game stayed in its own 30 fps mode, which the gear menu turns on (reasons 0x2000 and 0x40, [Frame rate](#frame-rate)). Uneven figures mean something else.
    - `[mem] rss:` and `MemAvailable`: memory near its end, with the game's pages `in swap` and `major` page faults in the `[longframe]` lines. #2635 (8 GB) ended so after half an hour: 1,143 MiB free, 1 to 4 fps.
    - `placed memory: N give-backs`: still growing during the second fight means the pools never stop.
    - `memory: placed pools … images …`: larger in the second fight than in the first means something is kept.

- **Flicker (report #561, Adreno 732): confirmed gone by one player** with 1.7.3, on a Turnip driver. The game writes a screen image from a compute shader, and the replay did not remake a texture that presents hold (`texture ID 559 has no view of shape 0x1 (storage): reads as unbound`, 1920x1080 RGBA8, flags 0x9). `DM_VK_IMG_UPGRADE_HELD` (on by default for this game) lets it. No other GPU has been reported.
- **Stages flicker with Background pipelines on (reports #809 and #822, one player, Adreno 732, Turnip T31v2, 1.8.0): right with them off**, so they are off by default for this game (`recommend any pso_async=off`).
  - A draw or a compute dispatch whose pipeline is not made yet is left out until it is. The game has many: a log of the same phone with them on (#561, 1.7.1) counts 22,963 draws left out by frame 2700, with one pipeline 23.7 s in the queue. That is a flicker of many seconds in each new stage, not of one frame.
  - Likely, not shown: no log of 1.8.0 on that phone with them on was sent (the one in #809 is the run with them off). Whether a stage still flickers the second time it is played is not known; if it does, something else is wrong too.
  - With them off the first visit to a stage can pause while its pipelines are made.
- **Slow after a long time in character customization, until the game is restarted (report #8176, one player, Adreno 732, Turnip, app 2.1.2, no cap set): cause not known.** The last two minutes of its log hold 30 fps with the GPU busy 13 ms a frame, no wait for the GPU or for the host's pacer (16.7 ms a frame, interval 1) and no heat. That is what the game's own 30 fps form does, which its menus use and customization too (reason 0x2040, above); the host of 2.1.2 never writes that word. The log does not say whether those minutes are a menu or a fight. If a fight then runs at normal speed, a reason was left set; in slow motion, the game is short of processor time instead. From 2.1.9 the log says the game's own reasons when they change (`30 fps reason of the game`, `hle_fpslock.c` `skip_say`), and a report carries the last 12.
  - **Likely a menu, not a fight:** the log's last two minutes count 11,926 GPU-written ranges at 378 draws a frame. In the players' logs looked at, a count over 11,000 only comes with 30 fps windows; every window near 60 fps has under 2,700. So that log probably does not show the slow fight; a fight stuck in the 30 fps form could look the same.
  - **Nothing of the host's has grown there, after 76 minutes and 178,500 frames:** recording takes 4.7 to 5.3 ms a frame (3.9 to 5.1 in the 30 fps windows of #561 and #688, another phone with the same GPU, minutes after the start), no pipeline is waiting, no texture is loading, the footprint is 1.8 to 2.0 GiB, and 4,775 memory maps of 65,530 are in use. What a fight costs then is not in the log.
  - **The game gives its customization reason back (read in main, not run):** `MK11CustomizeGearMode::EnterMode` (main+0x1e37f38) sets 0x2040 and its `ExitMode` (main+0x1e37f88) always clears it; the game mode manager's three ways out (main+0x1d6b10c, +0x1d6af74, +0x1d6b278) all call `ExitMode`. `GamelogicJump` (main+0x1b687d4) clears 0x4c only, so a 0x2000 left set would stay. No native path was found that leaves it; the `.mko` scripts can set and clear reasons too and were not read.
  - **Another way it could stay slow (possible, never seen):** `appEnableFrameSkipping` goes back to the 60 fps picture profile (`Load60hzProfile`) only while no prerendered film plays (`GIsPreRenderedCinema`). Leaving during one would keep the heavier 30 fps picture with the reason at 0, until the next menu or Fatal Blow. The sign would be a higher GPU time in the same fight.
- **The 3D scene goes black for single frames at 30 fps (report #918, one player, Adreno 650, Turnip 27.0.0-R2, 1.8.2 or later): cause not known.** Seen in the player's video, with Background pipelines turned off in that same video.
  - In the menus about 25 frames in 14 s lose the whole 3D scene (background and cards); the 2D interface over it stays. The player also sees it in Fatal Blows and Fatalities (30 fps), not in the 60 fps fights, and says it starts when the screen is recorded.
  - So the interface is drawn and presented, and the scene's image under it is empty or not ready. Asked: GPU timing "Per submission" (the game's dynamic resolution then sees other times), and a log.
  - Of the reports up to #1117, nearly all those with a wrong picture had Background pipelines on; #822, #1092, #1094 and #1112 with them off have none.
- **Stays on "Updating Game Data..." at the title (reports #561 and #688, the same player, 1.0.26 with 31 DLCs): cause not known.** The game goes on at 30 fps with no failed pipeline; the player left one run on for almost 6 minutes (354 s from its start).
  - It is not every run. The first one, with a new save, closed the message (`[MsgBox] Requesting close for "Updating Game Data..."`) and then asked for a web page, which the host refuses (`web::ShowWebPage (cut)`); the player stopped it there. The two later runs that reached the message had that save and did not close it. A save left half-way by the first run is a guess, not shown.
  - What the game asks for meanwhile was in the middle of the logs, which a report leaves out. From the version after 1.7.4 the log ends with `[asked]` lines (`dm/host/hle_note.c`): the calls to services the host does not have, the last one first, and the game's own last lines. A call it polls stands near the start of the list, with a high count.
  - One difference from nx2android, where the game plays: there `StandardNetworkSystemClock::GetCurrentTime` answers with the user clock, as a console that has synced once does offline; here it failed. `DM_NET_CLOCK` (on by default for this game since the version after 1.7.4) gives that answer here too. A guess: `network clock` in the `[asked]` lines tells whether this game asks at all; with no such line the switch does nothing and the cause is another one.
  - Next checks: a log from the next version, and one run with a new save (the old one kept aside).

  - **Since 1.8.0 the same player gets past it, to menus and fights** (#809). The log has `network clock 19729` in its `[asked]` line, so the game does poll that clock. The guess fits; the switch was not tried off again.

- **Closes on an 8 GB phone, perhaps for memory (reports #3632, #3638, #3639, one player, Mali-G615, 2.0.2, PanVK, frame generation on): not proven, nothing changed.** After a match, on the way back to the characters, the phone's free
  memory went from about 3,000 MiB to 540-660 MiB; no log says who ended the app. Images were 1,151 MiB in 6,186 and 1,452 MiB in 12,332 (limit 1,024), placed pools 1,122 MiB.
  - Demon Slayer's answer (textures packed as ASTC, `DM_VK_MALI_TEX_OUTPUT=1`) would do nothing there: those runs are of the **standard** edition, which does not unpack BC textures; only the Mali edition's engine does and has that switch.
    The Mali edition is another case: see the next point.
  - To try there: frame generation off, "Save memory".
- **The Mali edition uses twice the images of the others, and on 8 GB the phone's memory runs out (#6047, Mali-G57, 2.0.5: 41, 17 and 0 MiB left with 1,680 MiB of images).** The log does not say who ended the app. With about the same number of images (11,750 to 11,940), the Mali edition has 1,680 to 1,732 MiB (#1810, #2373, #4678, #6047) and the standard one 550 to 799 MiB (#688, #1035, #1386, #2168, #2646): the unpacked BC textures. Android phones with more memory, or with an Adreno GPU, are as before.
  - Since 2.1.8 the app keeps its colour textures as ASTC on Mali phones of 8 GB or less (`MemLevel.maliTextures`, `DM_VK_MALI_TEX_OUTPUT=1`; why it needs 2.1.8's engine: [Demon Slayer](../0100309016E7A000/README.md)). Nothing has to be prepared again. Normal maps and HDR textures stay unpacked, so the saving is not known. **Not run on a phone:** check the `memory:` line ("N textures as ASTC: X MiB instead of Y"), the picture, and how long a load takes. `DM_VK_MALI_TEX_OUTPUT=0` in Extra environment turns it off.
- A first run in 3decker-NX: start, menus, play, a save, and the frame rate.
- The translator reads `LDC.U16 c[14][0x8448]` (a constant buffer load with no base register and an offset of 0x8000 or more) with a signed offset; nx2android's translator takes it as unsigned and clamps loads past the bank. Until the translator here does too, the shaders with such loads can read wrong values.
- Storage image use of display and colour textures without the NVN image flag, storage writes from graphics shaders and samplers whose texture and sampler words come from two uniform buffers needed switches there. The display textures: see the flicker above. The other two are not checked.
- The movies hand over a native texture with a capacity of 0; `hle_movie.c` takes that since this import.
- The game's `.xxx` packages are Oodle-compressed: the preparation decodes them on the phone, and 76,865 shaders make it long.
- **"Please recook": one file is zeros in the player's copy (3decker-NX; #1296, #1297, #1342, #2718, #2753, #3043, #3048, #3349, #8143).** The game stops with `TeamFourCC 0, Expected 825314125`: the file opened, and its first bytes were 0.
  - Three files so far: `GEARASSETS_SCO_ScriptAssets_SPA.xxx` (Scorpion's gear in Spanish; #3043, #3048, #8143), `GEARASSETS_SPA_ScriptAssets_POR.xxx` (Spawn's in Portuguese; #1296, #1297) and `GlobalShaders_shaders.xxx` (the others, at the start).
  - **They are in the game:** the base with update 1.0.26 over it has all three, under the name and case the game asks for, and every localized set has its seven languages. They come whole from the update, not from a DLC. #1386 (1.8.0) loads Scorpion's Spanish file to the end, with the same version and the same 31 DLC.
  - **The file system finds them:** a missing one would be answered "not found", and the game would have no zeros to read.
  - **When:** the eight reports that name the app that prepared the game all say 1.7.1 (8 of the 34 logs with such a game, from four phones; none of the 43 logs with a later one). #8143's log was cut before that line.
  - **Not that version's import, as far as its code shows** (`nximport.c` of v1.7.1): each block it reads is checked against the game's own hashes, the SHA-256 it keeps is of the very bytes it writes, and a failed write or a failed sync at the end deletes the `.nup`. Zeros inside an encrypted dump would come out as noise, not as zeros, so these zeros came after the import: a `.nup` copied or downloaded with a hole, or storage that lost what it had taken. Which one is not known.
  - **What tells:** the file's SHA-256 in the `.nup` against its bytes on the phone. Check my game files (`Nup.blank`) looks for runs of blank compressed files half a MiB apart, so a single file like these can pass it. **What helps:** a whole copy of the game, imported again from its original files, then prepared. Preparing again over the same `.nup` keeps the zeros.
