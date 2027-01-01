# Eastward (`010071B00F63A000`)

> **3decker-NX:** profile from [Itsneslab/Eastward-Custom-Android](https://github.com/Itsneslab/Eastward-Custom-Android/tree/main/dm/games/010071B00F63A000) (3f077251, by Itsneslab; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Eastward Custom: Infinix X692 (Helio G80, Mali-G52 MC2), Android 10: gameplay at about 26 to 40 fps.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `app_repo github.com/Itsneslab/Eastward-Custom-Android` left out: a page for its own launcher.
> - `app_icon f5c428 161820` left out: colours for its own launcher.
> - `app_name Eastward Custom` left out: a name for its own launcher.
> - `shader_glslc_capture on` left out: its name for this app's `glslc_outputs`.
> - `nvn_tex_base 0x20` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `nvn_tex_slots 32` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `nvn_samp_base 0x568` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `nvn_img_base 0x120` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `nvn_img_slots 8` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `nvn_ssbo_bases vs=0x110 ps=0x510 cs=0x310` left out: the places every game has here (`dm/gfx/nvn/dmsh_abi.h`).
> - `touch_zlzr on` left out: two buttons on its own touch pad: this app draws them already.
> - `shader_map.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `shader_map.tsv.conflicts.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `shader_pairs.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `shader_facts.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `bf_want.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `pso_pairs.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - `pso_manifest.tsv` left out: its 115 shaders are all made by the game as it starts (57 programs): Prepare saves them on the phone and makes the tables from them.
> - Only the base game 1.0.0. It makes its shaders as it goes on: Prepare opens it once by itself, for about four and a half minutes, to save them.
> - **Black screen at the title** (report #8087, Adreno 740, app 2.1.5): four programs of the title scene were not in the library, and every draw with them was skipped. Two of them are in the author's list, two are not, so that list is not complete either. The start that saves the programs ended at 57 of them or after 30 s without a new one. Now it goes on for its whole time and presses A (`glslc_outputs 57 whole`, `capture_keys`). Not tried on a phone. What a later scene needs can still be missing: the game setting Missing graphics saves those while playing.

The profile came with no notes of its own.
