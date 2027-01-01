# A.O.T. 2: Final Battle (`0100F6C00641C000`)

> **3decker-NX:** profile from [codetz7's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/ee3ca2a6/dm/games/0100F6C00641C000) (ee3ca2a6, by codetz7; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours**, and more of them report problems ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
>
> - Only the update `v917504` is accepted.

The profile came with no notes of its own.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 750, Adreno 830), app 2.0.2 to 2.1.3. The longest run is of 3 minutes. #3705, #7492.
- **Problems: 17 reports**: 2 that it closed or got stuck, 11 of wrong graphics, 4 that it could not be prepared. 7 device models sent only problems.

## Run-time shaders

> **3decker-NX, 2026-12-31, not run on a phone.** Players see a black screen with sound. Four logs (reports 7028, 5936, 5934 and 4640) name `8f8eab868b7515ae` and `4a9827c6eb662959` as missing from the library, one also `24344858e2453d06`.

A key is the hash of a compiled shader, and these three are keys of [Hyrule Warriors: Definitive Edition](../0100AE00096EA000/README.md)'s and [Fire Emblem Warriors](../0100F15003E64000/README.md)' run-time shaders: 7 GLSL sources the engine compiles at boot with the game's own GLSLC. This game has Hyrule Warriors' very builds of the `sdk` (`ae34e75d…`) and of both `subsdk` modules (`798c30e1…`, `8e7d6d12…`, the GLSLC among them), and `3d793798a022d788` in its `main`, as the two others. The map has the same 7 `/glslc_capture/` rows, which Build saves on the phone by starting the game once.

- The other 4 of the 7 were not seen in a log of this game. If it does not compile them, Build may stop and say how many are missing.
- A pack of an app before 2.1.3 lacks them, and one before 2.1.6 the other programs of its start (below): its cover offers the update (`remake_before`). Nothing is forced: the pack goes on starting.
- The logs also say that 29 shaders of the game's files are missing from the library: the same 29 in every report (the first is `03c02408ea518259`, a pixel shader of `LINKDATA_A.BIN`). **Found on 2027-01-01 with the real files:** they are the whole of entry 11797 of `LINKDATA_A.BIN`, which is compressed (zlib in chunks), and the split only searched the archive's bytes as they are. `ssr_ktlink.py` reads each entry of these archives. On a PC, with the base and `v917504`, the split now finds 739 of the map's 746 shaders, at the map's own places; the 7 left are the run-time ones. All 739 translate, and every module is valid for spirv-val. They are probably the land: their samplers are named `sLand0`, `sLand1` and `sBlendMap`, and the log of report 7736 (no ground) asks for 20 of them as the scene loads. Not run on a phone.
- **2027-01-01, reports 7661 and 7550 (Mali-G610), not run on a phone.** Build saved 25 programs at the game's start, six of the 7 rows among them, and the library took only the rows. `glslc_keep_all` takes the others too. Report 7550's black screen names three shaders of no map (`25d69b30d81e08cf`, `775fc78823e1a99a`, `0fb073a9378c6113`), which are probably of those programs.
- Build stopped at "30 shaders still missing" at every Retry: it counted the 29 of the files, which no start can give. It now ends as ready and says how many are missing, and with the 29 in the library that should be none of the files'.
- The start takes its whole 150 s. One that the game or the player cuts short does not count: the ready message says so, and the next Prepare starts the game again, unless it closed by itself twice at the same point in this app version.
- A pack of an older app whose start had saved the 25 programs is made again without another start.
