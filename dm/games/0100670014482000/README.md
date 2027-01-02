# Assassin’s Creed The Ezio Collection (`0100670014482000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100670014482000) (da369ef9, by seedds; MIT), not yet tested in 3decker-NX (sin probar). **It has never run on Android, in any app:** the runs below are its author's, on a Mac: what this page says below.
>
> - Only the update 1.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - It is a collection: Prepare also prepares the games it starts.
> - Its profile turns `DM_VK_TBUF_ALIGN` on: the game's culling pass writes what is in view into texel buffers that do not start on a 64-byte boundary, and left unbound the scene is culled. Found by ddagent on Assassin's Creed II 1.3 (peanuts-native 34e0d091b, where it then played for 30 minutes on an Adreno 740). A driver that allows no such offset (Qualcomm's own, and maybe Mali's) still needs that author's second change, which is not here (#2035): use Turnip.
>
> **Still black, 2027-01-01 (report #8316: AYN Thor, Turnip T30, app 2.1.7).** `DM_VK_TBUF_ALIGN` was on and Assassin's Creed II was black as soon as play started, so it is not enough. The log asks for two shaders the library lacks as that scene loads, `2405a4193559eaec` and `b05bb9f374d13764`, and makes no compute pipeline in the whole run.
> - **Proven:** both are compute shaders in `main` itself (`main+0x261d980` and `+0x261f235` by the `shader_map.tsv` of Peanuts Native's pull request #2040, which has seven there). Their code has no header, so our split could not tell it from the bytes on the other side and left them out of every pack. `ssr_scimitar_main.py` (from its #2036) reads the record's own header. Checked with made-up shaders only: we do not have this game.
> - **Probable, not proven:** that this is the black scene. The runs that drew it, on a Mac and on an Adreno 740, had both shaders; the author of #2040 saw the collection's menu go black when the first one's dispatch was skipped. What they compute here is not known.
> - A pack made before 2.1.9 lacks them, so it must be prepared again; its cover offers it (`remake_before`) and nothing is forced.

Switch update 1.3 (`v196608`) includes four AArch64 programs. They share Nintendo SDK 11.4.3, NVN and the Ubisoft Scimitar engine. Program 0 starts the collection selector and relaunches itself with the launcher disabled for Assassin’s Creed II.

| Program | Contents | Game data |
|---|---|---|
| 0 | Collection selector and Assassin’s Creed II | The base and update RomFS |
| 1 | [Assassin’s Creed Brotherhood](https://github.com/seedds/nxnative/blob/main/dm/games/0100670014482001/README.md) | Add-on `0100670014483001` |
| 2 | [Assassin’s Creed Revelations](https://github.com/seedds/nxnative/blob/main/dm/games/0100670014482002/README.md) | Add-on `0100670014483002` |
| 3 | [The Lost Archive](https://github.com/seedds/nxnative/blob/main/dm/games/0100670014482003/README.md) | The same Revelations add-on |

The host uses the standard [program handover](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#multi-program-applications-oeexecuteprogram). The selector mounts Revelations at DLC index 2 and the Lineage and Embers films at indices 4 and 5. The supplied dump lacked the Brotherhood add-on at index 1. Add-on indices count from the collection title ID. [Program add-on content](https://github.com/seedds/nxnative/blob/main/docs/reference/packing.md#a-program-of-a-multi-program-game-mounts-the-wrong-dlc)

Each program declares zero system-resource memory. The standard 4 GiB layout fits the 3.14 GiB heap requested by AC II in its 3.25 GiB heap region. AC II reports NVN API 55.15 and sets depth near to zero. The shader splitter uses the game’s Oodle decoder to read Scimitar archives from both the base RomFS and available DLC. [Scimitar and Anvil forge archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#control-sections-and-code-areas-in-scimitar--anvil-forge-archives)

## Mac validation

The Mac development build used the shared rewriter and host. The split found 52,979 distinct shader keys for program 0 with the supplied DLC. The smoke tests use the libraries for the scenes exercised, built with chain `b1ae71a6f159`.

The selector rendered and relaunched program 0 into AC II. On a Mac mini with Apple M6 (`Mac18,5`), macOS 27.2.1 (`26B131`) and Xcode 27.2 (`27B52`), the HUD-enabled development host entered Story Mode and reached the playable Abstergo corridor. All 460 shaders in the test library compiled. The corridor retest had no shader misses, pipeline failures or audio underruns.

## Frame rate

AC II, [Revelations](https://github.com/seedds/nxnative/blob/main/dm/games/0100670014482002/README.md) and [The Lost Archive](https://github.com/seedds/nxnative/blob/main/dm/games/0100670014482003/README.md) default to 60 fps through the host’s [display pacing](https://github.com/seedds/nxnative/blob/main/docs/reference/frame-rate.md#a-present-interval-that-is-the-games-only-limit-in-display-mode). The native window requests two display ticks per frame. The launcher’s **Frame rate** setting chooses one tick at 60 fps or two at 30 fps. The profiles use the same setting across builds. Brotherhood keeps its original pacing until its campaign can be tested.

In the Abstergo corridor at 1920 × 1080, AC II went from 29.8 fps on the original profile to 60.0 fps on the M6. The median displayed interval fell from 33.33 to 16.67 ms. Paired runs from the same save reached the same corridor view and dialogue on the same schedule. The steady corridor samples reported about 0.65 W of CPU power at 30 fps and 1.26 W at 60 fps. With chain `e817950f9e5c` and the profile defaults, the corridor presented at 59.95 fps over 10 seconds.

Frame-counted animations in some 2D-only scenes can advance faster at 60 fps. The **30 fps** setting restores the original presentation cadence. [FPSLocker’s AC II timing notes](https://github.com/masagrator/FPSLocker-Warehouse/blob/v4/SaltySD/plugins/FPSLocker/patches/0100670014482000/824B38A25986B2AB.yaml)

## Open

- Brotherhood gameplay requires add-on `0100670014483001`.
- Extended gameplay remains untested.
- Full shader compilation, final macOS and iOS builds, and on-device testing were skipped.

## iPad community report

[Discussion #4230](https://github.com/seedds/nxnative/discussions/4230) reports a short check of Assassin's Creed II (build 1.3) on an 11-inch M4 iPad Pro (`iPad16,3`, 8 GB, iPadOS 27.2.1) from Dec 12–18 `main`: **60 fps** in the controllable opening. Longer play remains untested.
