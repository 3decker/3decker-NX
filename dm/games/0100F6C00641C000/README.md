# A.O.T. 2: Final Battle (`0100F6C00641C000`)

> **3decker-NX:** profile from [codetz7's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/ee3ca2a6/dm/games/0100F6C00641C000) (ee3ca2a6, by codetz7; GPL-3.0-or-later). **Most reports are of wrong graphics (2 that it works, 17 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: what this page says below.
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
- The logs also say that 29 shaders of the game's files are missing from the library: the same 29 in every report (the first is `03c02408ea518259`, a pixel shader of `LINKDATA_A.BIN`). **Found on 2027-01-01 with the real files:** they are the whole of entry 11797 of `LINKDATA_A.BIN`, which is compressed (zlib in chunks), and the split only searched the archive's bytes as they are. `ssr_ktlink.py` reads each entry of these archives. On a PC, with the base and `v917504`, the split now finds 739 of the map's 746 shaders, at the map's own places; the 7 left are the run-time ones. All 739 translate, and every module is valid for spirv-val. They are probably the land: their samplers are named `sLand0`, `sLand1` and `sBlendMap`, and the log of report 7736 (no ground) asks for 20 of them as the scene loads. One report on 2.1.7 (8260, Adreno 640 with Turnip) says the ground and the minimap are right again; nobody has said so on another phone, and we have not run it on one.
- **2027-01-01, reports 7661 and 7550 (Mali-G610), not run on a phone.** Build saved 25 programs at the game's start, six of the 7 rows among them, and the library took only the rows. `glslc_keep_all` takes the others too. Report 7550's black screen names three shaders of no map (`25d69b30d81e08cf`, `775fc78823e1a99a`, `0fb073a9378c6113`), which are probably of those programs.
- Build stopped at "30 shaders still missing" at every Retry: it counted the 29 of the files, which no start can give. It now ends as ready and says how many are missing, and with the 29 in the library that should be none of the files'.
- The start takes its whole 150 s. One that the game or the player cuts short does not count: the ready message says so, and the next Prepare starts the game again, unless it closed by itself twice at the same point in this app version.
- A pack of an older app whose start had saved the 25 programs is made again without another start.

## Open: the gas trail

> **3decker-NX, 2027-01-01, from report 8260 and by reading only; the cause is not known.** The same report says that on 2.1.7 the gas trail and some other effects are missing, and that on 2.1.4 the trail was there, without the ground. It says the problem "is back", so the trail was probably missing before 2.1.4 too. This is one memory of two versions: no picture or log shows the trail in either. The log ends in a heavy 3D scene after a movie (477 draws a frame on average, up to about 840), and does not say whether that is a mission. What was sent of it names neither a missing shader nor an effect left out, but 1,712 lines were not sent, so that proves nothing.

- **Probably not a new translation of its shaders.** The translator looks the same in 2.1.4 and 2.1.7 (both logs say shader chain `077302b21a05`). Since 2.1.4 this game's library should only gain programs: the 29 above and the others of its start. This comes from the code and the logs; the two libraries were not compared byte by byte.
- **Possible: its effects are quads the GPU counts, as in Fire Emblem Warriors.** 23 of this game's 38 compute shaders are also in [Fire Emblem Warriors](../0100F15003E64000/README.md#effects)' map, with the same keys; that is a trait of the engine, not proof of the same particles. That game draws its particles as indirect quads whose record the GPU writes in the same submission, and needs `DM_VK_QUAD_IND` for them; here the switch is off and there is no option for it. Nobody has seen this game make such a draw. It would also not explain by itself why 2.1.4 differs: with the switch off, both versions read the record the same way.
- **Possible: the land, now drawn, covers the trail** in colour or depth, where 2.1.4 had nothing. It would fit a trail that was missing before 2.1.4 only if the land was drawn then. Not checked.
- **Possible: a program of the game's start that the library now has** lets a draw happen that was left out before. Not checked.
- **Possible: the player's own settings.** 14 cheats were on, background pipelines off and the resolution changed. Whether they were the same on 2.1.4 is not known.

What would tell: one mission with the trail in view, without cheats and at the default resolution, with the whole log. `indirect draws of quads or a line loop read their record on the CPU at replay` or `indirect draw of quads … skipped` points to the second item. In that case, the same place with `DM_VK_QUAD_IND=1` in the game's extra environment (live, a test and not a remedy) shows whether the trail comes back.
