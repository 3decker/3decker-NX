# Stray

> **3decker-NX, 2026-12-27:** also takes 1.6.0 (`v131072`), its build from [nxnative](https://github.com/seedds/nxnative) (b69bc8a6, MIT), not run in this app. On the phone its shader tables are made from the player's own game when they are not this folder's ([`shader_versions`](../README.md)). A game prepared from 1.0.0 stays as it is. The cut that lets this profile hold 60 fps is of the base game's `main` alone: 1.6.0 keeps the game's own 30 fps.

<!-- PEANUTS: a Peanuts Native profile and note (Banana Native has none for this title). -->

Base game (`v0`, 1.0.0), SDK 17.5.6. BlueTwelve Studio's **Unreal Engine 4** game on **NVN**, with Bink 2 (`subsdk0`, `NintendoSDK_movie`). Modules `main`, `subsdk0` and `sdk`. `ue_malloc.py` and `ue_region.py` handle Unreal Engine 4's allocator and virtual address region automatically; [`patches.tsv`](patches.tsv) and `fps_target 60` in [`game.tsv`](game.tsv) unlock 60 fps.

## Frame rate

- **Current:** 60 fps (30 on the Switch). The game caps itself at 30 twice: `DefaultEngine.ini` sets `bUseFixedFrameRate=True` and `FixedFrameRate=30.0`, and `BaseSwitchDeviceProfiles.ini` sets `rhi.syncinterval=2`. [`patches.tsv`](patches.tsv) renames the `bUseFixedFrameRate` INI lookup key in `main` so `bUseFixedFrameRate` stays at its `false` default, and `fps_target 60` (`hle_fpslock.c`) writes `60` into `t.MaxFPS` and `1` into `rhi.SyncInterval`.

## Android bring-up (`2026-11-22`)

Brought up on a POCO F7 (`Snapdragon 8s Gen 4`, Adreno 825, Android 16):

- **Driver:** Mesa Turnip (`26.3.0-T30-1.4.359`, `PurpleVK 26.3.0-devel`, `git-62ac221a33`) and Qualcomm system driver (`Vulkan 1.3.295`), both reaching in-game play.
- **Shaders:** 10,748 shaders extracted from the Oodle-compressed base `.pak` (`shader_split.py` via `DM_OODLE_OOZ`: `676` compute, `3` geometry, `7,752` pixel, `2,317` vertex; `0` missing in runtime logs across 14,700+ frames).
- **Result:** Boots cleanly through logos and title screen into gameplay at 60 fps (`~2.2-2.6 GB` resident) with audio, controls, and normal game speed.
- **Open items:** In the opening thunderstorm alcove before the storm clears, dark unlit surfaces appear mostly black until illuminated by lightning flashes; full daylight gameplay immediately following renders normally. Not tested on iOS or macOS; updates other than 1.6.0 are not registered.

## The watchdog (3decker-NX)

Unreal's `FThreadHeartBeat` ends the game on purpose (a write to address 3 at `main+0xbdafe0`, thread `FHeartBeatThread`) when a thread makes no progress for a while. ibuhs saw it while a save loaded on an overloaded Mac; with `game_args -nothreadtimeout`, Unreal's own argument to turn that watch off, a stall of over a minute passed and the level loaded ([ibuhs/StrayiOS](https://github.com/ibuhs/StrayiOS) 13aa4cba, MIT). In `game.tsv` since 2.1.8: the prepared game stays as it is. **Not run on a phone here.** A game that hangs for good now stays hung where it closed before.

## Mali phones: textures as ASTC

The app sets `DM_VK_MALI_TEX_OUTPUT=1` for this game (`GameActivity.java`), but the engine refused textures with the `SPARSE` flag, which Unreal Engine 4 puts on all it streams, so it was without effect on them. Since 2.1.8 they are packed (see [Demon Slayer](../0100309016E7A000/README.md)). Not run on a phone: check the `memory:` line ("N textures as ASTC") and the picture. `DM_VK_MALI_TEX_OUTPUT=0` turns it off.
