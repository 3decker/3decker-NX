# Vampire Survivors (`010089A0197E4000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010089A0197E4000) (45c10e29, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: a run of Mad Forest to its Game Over, 60 fps.
>
> - Only the update 1.14.111 (`v1572864`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.

Switch update 1.14.111 (`v1572864`) uses Unity 6000.0.36f1 IL2CPP with FMOD, Nintendo SDK 19.3.13 and NVN.

## What it needs

- The profile loads `main`, `subsdk0` (NintendoSDK_movie) and `sdk`. The shader split uses the existing Unity reader to scan `Data/data.unity3d`, Addressables bundles and the supplied DLC. [Profile](game.tsv)
- The NPDM declares 16 MiB of system resource. In the first 15 seconds of `nnMain`, the address-region check reached +1.81 GiB against the profile's 4.375 GiB alias region. The common SDK node-area rule matched. The optional `ALLOC_BUCKET` matcher left Unity's reservation intact because the name reference did not load `x1` directly. [SDK address-region rules](../../../peanuts-docs/reference/memory.md#the-sdks-address-region-node-area)
- The game sets NVN near depth to zero. The offline pipeline prebuild uses that mode to select the same vertex entry as live draws.

## Mac controls

Run `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac`, then run the command it prints. Press `J` (Switch A) to advance past the title screens, select Antonio and start Mad Forest. Set `DM_METAL_HUD=1` to show the Metal HUD.

## Mac validation

- On 2026-12-02, the development build compiled all 4,697 shader stages with zero unresolved bindings using Xcode 27.2 (27B52). Pipeline prebuild compiled 2,296 bases with zero failures and left 13 pairs to live draws.
- A windowed run on an Apple M6 Mac mini with macOS 27.2.1 reached Mad Forest with a fresh save. In a seven-second sample of the first enemy wave, the game submitted 59.9 fps at 1920×1080, with 16.67 ms median frame time and 16.78 ms at the 95th percentile. The display link took all 419 sampled submissions. Metal returned no on-screen timestamps.
- The host recognized all eight supplied add-ons and mounted the seven containing RomFS data. The run reached Game Over, produced zero runtime `[RED]` lines and exited cleanly. Audio underruns were confined to startup.

The standalone base version, later stages, DLC gameplay, save reload, co-op and iOS device testing remain unverified. The final Mac app and iOS builds were skipped.
