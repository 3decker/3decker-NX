# MY HERO ONE'S JUSTICE 2

> **3decker-NX:** profile from [igawa6/peanuts-native's open pull request #1028](https://github.com/igawa6/peanuts-native/pull/1028) (049eea87, by codetz7; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: POCO Pad X1 (Snapdragon 7+ Gen 3, 8 GB), TurnipZ: 30 fps at normal speed; with Qualcomm's driver it crashed.
>
> - Only the update 1.1.5 (`v983040`) is accepted.
> - Added here (`recommend driver.id=8`): with Qualcomm's driver the game closed on its author's phone (README.md): a Turnip driver is suggested there.
> - Choose a Turnip driver: its author's phone closed the game with Qualcomm's own.

<!-- PEANUTS: Android-tested game profile -->

## Status

Playable at 30 FPS with normal game speed on Turnip.
DLC mounts and characters appear after the ReadFile fix.
At 30 FPS, median frame time was 33.42 ms, slowest frame time was 2837.85 ms, and game speed was 100.2% of real time.

## Tested on

- POCO Pad X1
- Snapdragon 7+ Gen 3
- 8 GB RAM, Android 16
- TurnipZ 0.3.0
- Qualcomm system Vulkan: crash in libllvm-qgl.so.

## Builds

- Title ID: `01007E700DBF6000`
- Update: `v983040`
- Unreal Engine 4, SDK 6.4.0
- Modules: main, subsdk0, sdk
- Main build ID: `29e1cd0fbb24697e379da855ca5c367b`

## Shaders

Prepared directly on Android using native Termux.

- Full split: 122.867 seconds.
- Targeted split: 115.540 seconds.
- Scan jobs: 1442 full, 64 targeted.
- Targeted tables matched the profile byte for byte.
- Total: 9686 shaders.
- Compute: 463; geometry: 17; pixel: 8040; vertex: 1166.
- SPIR-V validation: 17870 modules.

## Memory

The profile uses the Unreal allocator rewrite and a 64 GiB
alias address region. This is virtual address space,
not physical RAM usage.

## Dependencies

- #1025: Unreal Engine legacy PAK v7 support.
- #1026: ReadFile overload with ReadOption.
- #1027: Registered offset jump table fallback.

## Open

- Display version needs verification.
- Runtime validation after the jump-table refactor.
- Fresh-cache gameplay logs and pipeline keys.
- Sustained 60 FPS and quantitative frame-time measurements.
- Individual testing of all DLC characters.
- Qualcomm system Vulkan driver crash.
