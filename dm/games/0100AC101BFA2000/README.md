# Fit Boxing 3 -Your Personal Trainer- (`0100AC101BFA2000`)

> **3decker-NX:** profile from [TAKAGIVEGETA's fork of seedds/nxnative](https://github.com/seedds/nxnative/tree/011af6f5/dm/games/0100AC101BFA2000) (011af6f5, by TAKAGIVEGETA; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3.0 (`v524288`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.

> **3DECKER-NX, 2026-12-28:** the two engine answers this page counts on, the `notif:a` service (`dm/host/hle_sf.c`) and the boot screen's message 95 after `EnableStartupLogoDisappearedMessage` (`dm/host/hle_oe.c`), are in this app now, for every game. Not run on a phone here yet.

Update 1.3.0 (v524288) over base game `[本体v1.0.0][0100AC101BFA2000]`. SDK 17.5.6. Unity 2023.2.15f1 IL2CPP on NVN, CRIWARE + FMOD audio. Modules `main`, `subsdk0` (`NintendoSDK_movie`) and `sdk`. Dual Joy-Con motion controls (hands boxing) supported on macOS natively via dedicated Joy-Con HID driver (`joycon_mac.h`).

## What it needs

| Setting | Where | Why |
|---|---|---|
| Dual Joy-Con HID & HD Rumble driver | `dm/host/joycon_mac.h`, `dm/host/hle_hid.c`, `dm/host/haptics_apple.m` | Fit Boxing 3 requires dual Joy-Con motion input (`STYLE_JOYDUAL`), communicating with Left and Right Joy-Con 6-axis IMUs independently at 60 Hz and sending Report `0x10` HD Rumble |
| 7 GB guest layout: `mem_reserve 0x1C0000000`, `mem_alias 0x118000000`, `mem_stack 0x90000000`, `app_pool 0x40000000` | [`game.tsv`](game.tsv) | NPDM declares 16 MB system resource (`sys_resource 0x1000000`); `mem_stack` (2.25 GB) prevents `MapAliasStack` fragmentation across 400+ Unity worker threads; `app_pool` (1 GB) leaves +2 GB alias headroom so `StandardAllocator` does not starve Unity render target allocations |
| `notif:a` HIPC service | `dm/host/hle_sf.c` | In-game alarm reminder settings connect to `notif:a` via `nn::notification::ListAlarmSettings` |
| `shader_groups _unitybuiltinshaders_=engine /Resources/=engine /StreamingAssets/=assets /Data/=data` | `game.tsv` | Built-in shaders in engine, asset bundles in assets, serialized data in data |

## Found on this game

- [Game-linked HIPC clients of system services](../../../peanuts-docs/reference/services.md#game-linked-hipc-clients-of-system-services): in-game settings open `notif:a` for workout alarm reminders.
- NVN texture & memory pool magic validation (`dm/gfx/nvn/hle_nvn.c`): guards `nvnTextureGetMemoryPool` and `nvnTextureInitialize` against uninitialized texture structs.

## Controls

- Dual Joy-Cons connected via Bluetooth to macOS:
  - Left Joy-Con: Left jab, body blows, D-pad, L, ZL, Minus.
  - Right Joy-Con: Right straight, hooks, uppercuts, ABXY, R, ZR, Plus.
  - Motion tracking: 6-axis IMU on both hands sampled independently at 200 Hz, converted into Switch coordinate frame and fed to `nn::hid` JoyDual sensors.
