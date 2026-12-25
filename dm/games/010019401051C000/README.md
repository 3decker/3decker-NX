# Mario Strikers: Battle League (`010019401051C000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010019401051C000) (d9ae7471, by seedds, Diego; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: a Quick Battle at Lava Castle up to its first goal, 60 fps; menus at 30 fps.
>
> - Only the update 1.3.2 (`v393216`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.
> - It has no online play.
> - [`patches.tsv`](patches.tsv) has one cut of Diego's own profile of the game (nxnative pull request #459) for a close on the way into some menus, which the notes below still call open.

Update 1.3.2 (`v393216`) over the base game. Next Level Games' engine uses SDK 13.3.0 (NVN 55.15), NintendoWare UI and fonts, Havok and Wwise. The host loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`.

## What it needs

- The NPDM declares 32 MiB of system resources. At boot the game reserves 10 GiB of virtual space through `nn::mem::StandardAllocator::Initialize` and had mapped about 2.79 GiB at the end of the address-region check. The existing host allocator cap handles the smaller alias layout. The port keeps the regular 4.375 GiB profile alias region and uses the SDK's existing function-matched region alignment and node-area rules. [StandardAllocator address regions](../../../peanuts-docs/reference/memory.md#standardallocators-over-12-to-62-gb-of-address-space)
- `depth_mode zero` matches the mode the game asks NVN to use. The Mac build produced all 3,230 shader libraries and prebuilt all 120 pipeline bases. The build used Apple Metal 32023.922 from Xcode 27.2 with `--allow-other-metal` because the checked-in compiler fingerprint entries are `missing`. [Revision-4 shader archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#next-level-games-archives-of-revision-4)

## Mac check

- On 2026-12-04, an Apple M6 Mac running macOS 27.2.1 reached the local user picker after skipping the intro on the stock development host. A separate test host selected the sole local test user and reached a single-console Quick Battle at Lava Castle. The match continued through the first goal without a crash or a missing shader.
- The match averaged **59.8 fps** across 10 seconds of active play with the player idle and the other players moving, with a 16.76 ms p99 frame time. The main menu and goal celebration both ran at **30.0 fps**. Rates come from NVN frame submissions with the Metal HUD enabled. Captured frames were 1920×1080.
- The intro skip passed three times on this Mac. The earlier intermittent movie teardown crash remains open. iOS, the base game by itself and longer gameplay were outside this check. [Movie decoder teardown](https://github.com/seedds/nxnative/blob/main/docs/reference/movies.md#video-decoded-off-the-callers-thread)

## Running on the Mac

Use [`scripts/build_ipa_from_nsp.py`](https://github.com/seedds/nxnative/blob/main/scripts/build_ipa_from_nsp.py) with the base and update NSPs and `--platform mac`. Use the printed run command with `DM_METAL_HUD=1` to show the Metal HUD. On a fresh save, skip the intro, choose a local user and go to the main menu. Choose **Quick Battle**, **Single Console**, then **1 Player**. Pick a side with the left stick. In character selection, **Y** picks randomly. Confirm the uniforms and both stadium halves to start.
