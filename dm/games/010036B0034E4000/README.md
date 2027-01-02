# Super Mario Party (`010036B0034E4000`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/010036B0034E4000) (145a51ae, by seedds; MIT). **Players' reports are mixed (2 that it works, 3 of problems); we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). **On Android it stopped as it started up to 2.0.5 (below):** the runs below are its author's, on a Mac: the intro and the Party Plaza, 60 fps; no board and no minigame.
>
> - Only the update 1.1.0 (`v131072`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - The game makes shaders when it starts (3 programs by the author's count): Prepare starts it once to save them, then finishes.

The [game profile](game.tsv) registers Switch update 1.1.0 (`v131072`) over the base NSP. It uses NintendoWare Bezel Engine 1.21.1 on NVN with Nintendo SDK 9.4.0. The standard rewriter handled `main`, the two `subsdk` modules, `sdk`, and all 20 registered NROs under `nro/NX_Master`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 2 reports of 4 or 5 stars from 2 device models** (Adreno 750, Adreno 825), app 2.0.8 to 2.1.0. The longest run is of 20 minutes. #6043, #6350.
- **Problems: 3 reports**: 2 that it closed or got stuck, 1 that it is slow. 2 device models sent only problems.

## Profile and shaders

- The NPDM declares no system resource memory. Startup requests a 3.14 GiB heap in the standard 4 GiB address layout.
- The game sets NVN near depth to zero and switches window origin to upper left. The profile records the depth mode for offline pipeline builds.
- The shared shader split reads the Bezel Engine archives and the three outputs the game's own GLSLC compiler produces at startup. The Mac builds produced all 11,201 shaders on chains `cb83384d4e4b` and `a9991526bbf5` with Metal `32023.922`. The build generates the shader tables from the game files.

## On the Mac

The development host ran in docked mode with the Metal HUD and audio enabled on an Apple M6, macOS 27.2.1 (26B131), and Xcode 27.2 (27B52). The smoke runs covered player setup, the intro, the title, character selection, a save commit and movement at the Party Plaza entrance. The host logged no runtime `[RED]` diagnostics. A warm 300-frame sample at the plaza had a 16.67 ms median and 16.68 ms p95. With pipeline prebuild skipped, the first cutscene draw took up to 2.98 seconds while compiling pipelines. One run logged two startup audio underruns and the following samples logged zero.

For a development build, use `scripts/build_ipa_from_nsp.py <NSP folder> -k <prod.keys> --platform mac`. Add `DM_METAL_HUD=1` to the printed launch command. The game asks for a single Joy-Con per player in horizontal hold. Once horizontal hold is set, whole-controller **L**/**R** (Mac keyboard **Q**/**E**, **[**/**]**, touch gamepad **L**/**R**, or an extended pad / lone iOS Joy-Con's shoulders) act as **SL** and **SR**, **A** (**J**) confirms, and **WASD** / left stick move. On a real Joy-Con read natively, use the rail buttons labelled SL and SR. [Controls on an emulated single Joy-Con](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#controls-on-an-emulated-single-joy-con)

## Reports: it stopped as it started (3decker-NX)

Reports #4415 and #4416 (2.0.4, one phone, Adreno 740, the system's driver and Turnip): `[RED] sf: the game connects to service hid itself, which the host does not serve`, then a null read at `sdk+0x3526bc` under `main+0x5d503c`, before the first picture.

- **Cause:** `nn::hid::EndForcedVibrationSession` (hid command 210, `EndPermitVibrationSession`), at the same address as nxnative's issue #2513. The Switch 2 host answered it; the Switch 1 host, which runs this game, did not.
- **Since 2.0.6:** the host answers it, and the console's own motion sensor (`InitializeConsoleSixAxisSensor` and three more), which version 1.0.0 asks for before the controllers are chosen. A controller call the host still lacks no longer leaves the SDK with a null object: the log on the phone has its name, `hid service: command N (Name)`.
- **Not run:** no 3decker-NX build with this has started the game. What comes after that point on a phone is not known.

## Open

- The base NSP alone, boards, minigames, motion controls, and multiplayer remain untested. Final Mac and iOS packages were skipped, and there was no iOS device test (including touch **L**+**R** and lone Joy-Con **SL**+**SR** at the title screen).

## Found on this game

- [Store-first compare-exchange loops](https://github.com/seedds/nxnative/blob/main/docs/reference/rewriter.md#store-first-compare-exchange-loops) on 1.0.0.
- [Console motion sensor initialization before controller selection](https://github.com/seedds/nxnative/blob/main/docs/reference/services.md#console-motion-sensor-initialization-before-controller-selection) on the 1.0.0 launch build.
