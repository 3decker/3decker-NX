# Mario + Rabbids Sparks of Hope (`0100FC60185AE000`, Asian release)

> **3decker-NX:** profile from [St-Yukio's fork of igawa6/peanuts-native](https://github.com/igawa6/peanuts-native/tree/7716fd93/games/0100FC60185AE000) (7716fd93, by yukio; GPL-3.0-or-later), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on Peanuts Native: nothing is said of Android: the profile is the one of the other release, compared byte by byte.
>
> - Only the update 1.6.2 (`v393216`) is accepted.
> - `patches.py` left out: its cuts make the engine reserve less address space for a phone that gives little; with the row at the end this app gives it the console's own.
> - Added here (`address_space 39`): the 39-bit address space the game asks for, as the other release of this game has it.
> - `shader_facts.tsv` left out: it says nothing without the shader map, which the profile came without: Prepare makes both from the game's files.
> - `shader_map.tsv.conflicts.tsv` left out: it says nothing without the shader map, which the profile came without: Prepare makes both from the game's files.
> - `pso_pairs.tsv` left out: it says nothing without the shader map, which the profile came without: Prepare makes both from the game's files.
> - `bf_want.tsv` left out: it says nothing without the shader map, which the profile came without: Prepare makes both from the game's files.
> - This is the Asian release, with its own ID.

Asian release entry added with the c443 game table (P5-2): build 1.6.2 (`v393216`, main `2545826ca04fc82c8cc6cc426281edf3`), the profile's runtime fields reconstructed from the c450 packaged runtime profile and verified byte-identical by `gen_runtime_profile.py`.

The profile is `pad_layout full` and shares the game's western release profile (`0100317013770000`) through the regional resolver.
