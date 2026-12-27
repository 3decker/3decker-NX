<!-- PEANUTS: a Peanuts Native profile (Banana Native has none for this title) -->
# Mario Tennis Aces (`0100BDE00862A000`)

> **3decker-NX, 2026-12-27:** also takes 3.1.1 (`v851968`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 3.1.0 stays as it is.

Update 3.1.0 (`v786432`). SDK 4.5.0 (2018), Camelot's engine on NintendoWare (`Atk` / `G3d` / `Ui2d` / `Vfx` / `Font`) and Pia 5.9.0, on NVN. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`.

## Status

Playable on Turnip: boots to the title screen, plays the opening movie, and runs gameplay (the Mushroom Cup and the adventure mode were played through). A 35-minute session (127,200 frames; two background pauses excluded) holds 16.69 ms p50 / 18.58 ms p95 over 422 windows (59.9 fps median, game speed 0.992×; worst frame 681.37 ms, window ending frame 54,300). One 5 s window (frame 77,100) is 33.24 / 35.61 ms with the GPU at 7.02 / 12.59 ms. The Qualcomm system driver crashes (see Open). Profile and shader split complete.

## Tested on

- Retroid Pocket 6 (QCS8550 / Adreno 740, 12 GB, Android 13).
- Turnip 27.0.0-R2 (Mesa 27.0.0-devel `git-2648b2059f`, driver ID 18), host build `bab71994`, `PN_BUILD_ID` `32487E7E3D94954E6EB824ABE489B2FC`: the opening movie, the Mushroom Cup and the adventure mode, about 35 minutes (two background pauses excluded).
- Qualcomm Adreno Vulkan Driver (Driver Build `69e13475cb`), host build `bab71994`: the Flower Cup, crashed after about 14 minutes (see Open).

## Builds

- `v786432` (3.1.0): `main=32487e7e3d94954e6eb824abe489b2fc`, `subsdk0=303578054faefc2198114b62e408c498`, `sdk=e01ad5381c948c4ec3b0bb210b08d5c8`

## Shaders

- `shader_split.py` over update 3.1.0 (`v786432`): 21,703 shaders (compute 30, domain 2, geometry 3, hull 2, pixel 14,935, vertex 6,731); sources model 15,391, effect 3,880, ssgsystem 2,347, main 40, shader 30, layout 9, movie 5, audience 1. BNSH / BFSHA in the RomFS and in `main`. The full split with `DM_SPLIT_FILES` took 15.4 s (3,152 files scanned) and wrote `shader_files.tsv` (818 files); the targeted split (`DM_SPLIT_TARGETED=1`) took 8.5 s (818 files) and reproduced the four tables byte for byte.

## Memory

- Turnip: footprint 918 MiB at frame 300, 1,839 MiB peak at frame 122,700, last 1,835 MiB. The game process PSS was 2,064,935 KB, peaked at 2,344,456 KB (11:46), then held 2.29 GB.
- The Qualcomm system driver run held 1.47-1.95 GB PSS before the crash.
- `app_pool 0xCD500000` (3,285 MiB) is the game's own heap request plus 64 MiB: the log reports `heap 3.14 GB (heap region 3.25 GB)`, so the request is 3,221 MiB and the region cap 3,328 MiB. `mem_reserve`, `mem_alias` and `mem_stack` remain survey estimates. The NPDM declares 0 MB of system resource (`sys_resource 0x0`).

## Crowd

Spectators vanished or popped during play, whole kinds at once (peanuts-native issue #3304). Two causes, by the account of peanuts-native #3755 (TheRealGD2X), whose two changes 3decker-NX takes behind the game option **Crowd fix** (`DM_VK_DEPTH_FOLLOW`, on by default for this game only):

- Each crowd sprite has a depth buffer of 88 or 96 pixels that the game does not clear every frame: it moves the depth range 1/136 nearer each frame and compares with LESS. On the Switch the two sizes share their memory; in the replay each has an image of its own, with zeros or older steps, so every pixel fails. A depth target of at most 256x256 that is not the image last drawn into over its storage now starts at the far value.
- When the sprites change size the game finalizes about 150 small targets at once, and only 32 images outlived their texture objects. With the option up to 512 do.

Measured in that pull request, not by 3decker-NX (AYN Odin 2 Portal, Adreno 740, Turnip): frames of size 88 with under 80 % of the usual crowd colour, 257 of 296 without and 0 of 260 with it. Not run on a phone with 3decker-NX.

## Open

- The Qualcomm system driver crashes: the Flower Cup, frame 44,712 (about 14.2 minutes), `CRASH sig=11 addr=0x18` with `pc=art::StackVisitor::WalkStack...`; the fault at 0x18 is in no mapping, the crash thread is not a guest thread, and Android reports reason 5 (APP CRASH(NATIVE)). The run's log and keys are attached; the cause is open. Turnip is unaffected.
- The stadium crowd fills in over the first seconds of a court view (the spectators appear gradually and are then complete); seen on the fresh pack at the Mushroom Cup aerial shot and at court view on serve. It is not a flicker; the old `NVN format 0x97` and no-view lines are gone. The cause is open (the `cs_audience` compute and the game's texture streaming are the leads).
- The one heavy window (frame 77,100) is CPU-side: the GPU takes 7.02 ms of its 33.24 ms frame and the main thread is the busiest. The cause is open.
- Single-frame spikes up to 681.37 ms occur through the run (window ending frame 54,300); the cause is open.
- The fresh pack (`v-67daf7a35f16`) cleared the `[RED]` `NVN format 0x97` line, the 8 `texture ID ... has no view of shape 0x1` (960x540) lines and the 64 `NV-only geometry passthrough` skipped draws. The remaining game-side `[RED]` lines are `SRC1 blend` and `virtual pool` (sparse pools have no GPU side on Android; `vpool_map`); the 13 `mtl_*` lines are the Mac renderer's statistics stubs, as on every Android profile.
- Base game `v0` was not surveyed (the dump is the standalone update). An older update is not in `game.tsv`, so it takes the full shader scan; a player with no update is untested.
- The game's command-memory callback never registers its out-of-memory handler slot (+0xd0). That null-handler case is covered by #1905 for every game, so the profile sets no key for it; the first-match-frame path with #1905 is not yet shown on a device.
- Audio: 4 underruns in the first 2,000 callbacks (16 ms zero-padded), none after.

On the release list from 0.2.0 (`peanuts/release-titles.txt`, so in the default APK). Use Turnip: Qualcomm's own driver crashed after about 14 minutes. <!-- PEANUTS: on the 0.2.0 release list -->
