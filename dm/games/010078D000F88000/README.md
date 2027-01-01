# DRAGON BALL XENOVERSE 2 FOR NINTENDO SWITCH (`010078D000F88000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010078D000F88000) (db0c6fec, by seedds; MIT). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). **Its author never ran it on Android:** the runs below are its author's, on a Mac: what this page says below.
>
> - The updates 1.26.01 (`v2621440`) and, since 2.0.1, 1.27.00 (`v2686976`) are accepted. The build of 1.27.00 is from [davdxpx/peanuts-kits](https://github.com/davdxpx/peanuts-kits/pull/125) (b11fe83b, by Gh107; GPL-3.0-only), who played its hub and first battles on a vivo with an Adreno 840. Not run by us. A game prepared from 1.26.01 stays as it is.
> - The option `DM_FRIENDS_PRESENCE` (on by default) accepts the friends presence and sends it nowhere: 1.27.00 closes at its start (Result `0x2a2`) when `nn::friends::UserPresence` fails. That 1.26.01 needs it too is likely, not proven: its runs on the Mac were on a host that already accepted it.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `patches.py` left out: its 60 fps code is not taken; the game keeps the console's frame rate.
> - Online play is not available.

Update 1.26.01 (`v2621440`) over the base game. Nintendo SDK 10.4.1, NVN, Dimps' engine, Havok and CRIWARE. The host loads `main`, `subsdk0` (GLSLC), `subsdk1` (NintendoSDK_movie) and `sdk` with the existing rewriter. The registered build plays offline on the Mac. The unsigned IPA has been built and archive-verified. An iPhone run is still open.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 6 reports of 4 or 5 stars from 5 device models** (Adreno 725, Adreno 619, Adreno 735, Adreno 740, Adreno 825), app 2.0.5 to 2.1.3. The longest run is of 28 minutes. #5784, #6101, #6565, #7156, #7205, #7596.
- **Problems: 16 reports**: 3 that it closed or got stuck, 3 of wrong graphics, 4 that it is slow, 6 that it could not be prepared. 11 device models sent only problems.

## What it needs

| Setting | Why |
|---|---|
| `mem_reserve 0x100000000`, `mem_alias 0x10000000`, `mem_stack 0x10000000`, `sys_resource 0x0` | The NPDM declares no system resource. The game requested a 3.14 GiB heap at startup, which fits the 3.25 GiB heap region. |
| `depth_mode zero` | The game sets near depth to zero. The prebuild uses the matching vertex shader entry point. |
| `romfs_marker data2.cpk` | The update's merged RomFS contains 14 CRI CPK archives. The packaged build includes the offline HTML content beside its RomFS. |

## Shaders

The full split has 8,014 keys (1,802 vertex, 6,204 pixel and 8 compute). It reads 3,963 keys from `main` and 4,051 from the `data/adam_shader` members of `data.cpk` and `data2.cpk`. All 8,014 built for Mac and iOS with Xcode 27.2.

## Frame rate

Dimps has separate controls for the base rate and for halving the simulation rate. On 1.26.01, Start Game restores a 60 Hz base rate with the half-rate flag set. The renderer receives 60 Hz for rendering and 30 Hz for simulation, and the game stays at 30 fps with a one-refresh NVN present interval. The flag also doubles the game clock's step. The rewriter selects the full base rate in the flag setter so the game configures its renderer and clock together.

Conton City's initializer has a separate 30 Hz request. It now passes through the incoming base rate that it saves on entry and restores on exit. The character menu and opening movie select their own 30 Hz base rate.

The game profile matches both functions and checks their original instructions in 1.25.02 and 1.26.01. A later build can reuse each patch if its code still matches. The rewriter leaves the shipped timing in place when a match fails.

On an Apple M6 Mac mini at 1600 × 900, 1.26.01 went from 33.44 ms to 16.78 ms median frame time in the opening story and from 33.46 ms to 16.80 ms standing still at the same spot in Conton City (about 30 to 60 fps in both). The opening movie and character selection ran at their requested 30 Hz.

## Mac playtest

The fresh-save check on an Apple M6 Mac mini with macOS 27.2.1 reached region selection, the opening logos and the autosave notice without missing shaders. The first-launch menus ran at about 59.5 fps at 1600 × 900. The user then confirmed offline gameplay. J is A on the Mac keyboard.

Both packages include the 81 DLC images the extractor could read. The local copy of add-on index 10 failed the NCA filesystem hash check and was excluded. Individual DLC gameplay and online play remain open.

## Found on this game

- [BNSH in EMZ archives](https://github.com/seedds/nxnative/blob/main/docs/reference/shaders.md#bnsh-in-emz-archives).
