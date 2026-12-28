# Child of Light Ultimate Edition + Valiant Hearts: The Great War (`01006C70146A2000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/01006C70146A2000) (10982ca0, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the base game 1.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The alias region is 5.375 GiB here instead of 4.375 (`game.tsv` says why). It is address space, not memory.
> - It is a collection: Prepare also prepares the games it starts.

Switch 1.0 (`v0`). Build the collection from its NSP folder with the default program selection. The Unity selector uses the host's [program handoff](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#multi-program-applications-oeexecuteprogram). The three programs share a save directory and have separate RomFS images and NVN shader libraries.

| Program | SDK | Engine | Modules |
|---|---|---|---|
| 0 · Selector | 10.4.1 | Unity 2019.4.7f1 IL2CPP | `main subsdk0 sdk` |
| 1 · [Child of Light Ultimate Edition](https://github.com/seedds/nxnative/blob/main/dm/games/01006C70146A2001/README.md) | 5.4.0 | UbiArt, Wwise | `main sdk` |
| 2 · [Valiant Hearts: The Great War](https://github.com/seedds/nxnative/blob/main/dm/games/01006C70146A2002/README.md) | 5.4.0 | UbiArt, Wwise | `main subsdk0 sdk` |

The selector uses virtual address regions reaching 3.26 GiB into its 4.375 GiB alias region at boot. It sets NVN's near plane to zero, so its profile sets `depth_mode zero` for pipeline prebuilds. The shader split finds 486 shaders in Unity's data and ten in `main`.

## Mac checks

On an Apple M6 with macOS 27.3 (26C62) and Metal 32023.928, the development host built all 7,718 shaders with no unresolved bindings. The selector ran at 60.0 FPS. Press A for Child of Light or Right then A for Valiant Hearts. Both selections started the expected program with zero bytes of launch parameters. The games wrote separate files, `sloc-000.sav` and `slot-000.sav`, in the shared save folder.

The opening checks used English, a 1920×1080 window image and the Metal HUD. Rates in the game notes are host presents over 300 frames standing still, excluding screenshot captures. Neither run logged a missing shader, a crash or a red line. Later levels, save reloads and iOS remain untested.
