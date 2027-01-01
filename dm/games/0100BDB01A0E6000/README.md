# EA SPORTS FC 24 (`0100BDB01A0E6000`)

> **3decker-NX:** profile from [ibuhs/FC24iOS's patches](https://github.com/ibuhs/FC24iOS/tree/45358c1d/patches) (45358c1d, by ibuhs; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac and an iPhone: menus, the intro and offline matches, one through its first half, 60 fps.
>
> - Only the update 1.53.dd6d (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `tables_from` left out: NX 18's way to say there are no shader tables: here Prepare sees it.
> - `preselected_user` left out: NX 18's key: here it is the option DM_NO_PRESELECTED_USER.
> - `fps_target` left out: the author's 60: the game keeps its own 30 until the player chooses 60, as in EA SPORTS FC 27's profile.
> - Added here (`fps_target 30`): the console's rate; the frame rate menu offers 60 (README.md, Frame rate).
> - Added here (`fps_lock a8d4fee18023f15cc937d3a117657910`): Frostbite's frame regulator in this build, by ibuhs's patch 0004 (hle_fpslock.c); the simulation rate's place is there too.
> - Added here (`option DM_NO_PRESELECTED_USER`): no user is open before the title screen asks for one (hle_account.c; README.md, Sign-in).
> - Added here (`recommend any`): on for every phone: without it the title never ended for its author (README.md, Sign-in).
> - Added here (`option DM_VK_DUAL_MAKE`): as in EA SPORTS FC 25, the same renderer, for the shaders dual_want.tsv does not name.
> - Added here (`recommend any`): peanuts-docs/reference/rendering.md, "A second blend source no list asked for": why it is on (not run on a phone).
> - We do not have this game: it has never run in this app. **Not checked:** that Prepare rewrites its code (the form of its far jump was built for a test from ibuhs's description, `dm/tools/tests/test_jump_far.py`), that it finds the 7,053 shaders, the sign-in, 60 fps, the picture, the sound, saves.
> - In what follows, `preselected_user off` is this app's option `DM_NO_PRESELECTED_USER`, and only a game with that option answers "no such user". The `DM_` switches it names belong to the author's Mac program.

Update 1.53.dd6d (v131072), SDK 15.3.2, on NVN. **Frostbite**, laid out like [FC 27](../0100C49025D3E000/README.md): superbundles (`.toc`, `.cas`), the NVN renderer in an NRO the game loads at run time (`Engine.Render.Core2.PlatformNvn.nro`). Modules `main` and `sdk`.

On the Mac (2026-12-18): the title, the offline notice, the user agreement, the intro scene, the favourite-team setup, the main menu, Kick Off, and a Classic Match (Atlanta United v Orlando City) played by script in two runs, the second through the whole first half to the half-time statistics: 661 s at a mean of 59.97 fps (lowest second 56.9), 4.2 GB footprint.

## What it needs

| Setting | Why |
|---|---|
| `preselected_user off` | the title screen waited without end ([Sign-in](#sign-in)) |
| 7 GB block with a 5.25 GB alias region | as FC 27. The SDK hands out regions upward and then wraps around, so the log's "mapped up to" reaches near the top of any size (+4.00 of 4.25 GB, +5.00 of 5.25 GB) while 1.25 GB is mapped |
| `sys_resource 0x600000` | the NPDM declares 6 MB of system resource; the game asks for a 1.14 GB heap |
| `depth_mode zero`, `shader_key_skip 0x7d0+0x18`, `shader_groups` | as FC 25 and FC 27: the same renderer |
| [`dual_want.tsv`](dual_want.tsv) | four pixel shaders a match blends with their output 1 as the second source, noted with `DM_NVN_DUAL_WANT` and in the first iPhone log |
| `fps_target 60`, `present_interval display` | 60 fps ([Frame rate](#frame-rate)) |

## Sign-in

- **Symptom:** the title logo stays, at 60 fps, and no button does anything.
- **Cause:** the title's profile load waits for the event of a user signing in, which the game sends after it opened the user picker. `control.nacp` has `startup_user_account` 0, so a console opens no user beforehand. The host did, always; and it also gave a name to the user EA's `EAUser` makes for every controller from a handle it never filled, so that user counted as signed in instead of as a guest, and the request for a user returned at once without the event.
- **Fix:** the profile key `preselected_user off`, and `nn::account::GetNickname` answers "no such user" (2124-0100) for any Uid but the local user's, in every game (`hle_account.c`).

## Frame rate

- 60 fps in the menus, the intro scene and a match. The simulation's 30 and the frame regulator's 30 are both set to 60 (`hle_fpslock.c`: this build reads the simulation settings through the global offset table, which the search by name does not find, so its addresses are a row there).
- The game's speed is right: with six-minute halves (7.5 match seconds a second) the match clock went 01:37 → 02:52 → 04:08 in steps of 10.04 s.

## Shaders

- 7,053 shaders, all built. `pso_manifest.tsv`: 823 rows that fit this version, recorded on 2026-12-18 on the Mac (553) and in the first iPhone session (203), the rest older.

## On the Mac

- Run with `DM_ALIAS_SIZE=0x150000000`, the profile's size. With the Mac's 64 GB alias region the block crosses 2^39 at a place that changes per launch, and the game's allocator looks a block's owner up by 39-bit addresses: skipping the intro scene then read in front of an unmapped block (`main+0x63edf7c`). An iPhone's block starts at `0x7000000000` and stays below 2^39.
- With a save: A (Start) about 30 s after start, A (offline notice), then the main menu; Down to Kick Off, A, A (offline notice), A, Left (home side), A, then A through teams, kits and Play Match; hold A to skip the presentation.

## Sound

Many voices (commentary, shouts) are multi-stream Opus in the hybrid mode, SILK up to 8 kHz and CELT above; other lines are pure CELT, as is the menu music. The game hands them to the console's decoder (`main+0xf94330`), which the host replaces with the `sdk`'s software one. `main` carries a newer libopus and exports its SILK tables under the same names, and the loader bound the `sdk`'s references to them: `silk_NLSF_CB_WB` is 0x48 bytes there and 0x40 in the `sdk`. Every hybrid voice came out mirrored in frequency, next to nothing below 2 kHz and a hiss at 4 to 6 kHz. Pure CELT was right, so menus and part of the commentary sounded clean. Since 2026-12-19 each module keeps its own `silk_*` (`keeps_own_def` in `loader.c`).

## On the iPhone

First session (2026-12-18, iPhone Duo, 475 s, controller, built-in speaker): mean 59.4 fps, 433 of 454 seconds at 59.5 or more. The player heard crackling in play, commentary and menus clean: 0 underruns after the start. Second session with a recording: the player named the centre channel as the source; no skipped device cycle, longest wait between callbacks 10.3 ms at a 10 ms buffer. The cause was the voice decoder's tables (Sound, above). With the fix the player called the sound perfect (2026-12-19). 172 GPU command buffers came back as innocent victims between 57 and 277 s, no picture fault reported.

## Open

- The first time Select a Side opens in a session, the A and B icons of its hint line can be missing; they are there the next time. It loads behind the offline notice. Pipeline lists, pass-as-compute and texture re-uploads are not the cause (each switched off).
- Not played: a match to its end, careers, Ultimate Team (needs EA's servers), a second controller.
