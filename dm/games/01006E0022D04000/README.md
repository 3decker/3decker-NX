# Ys Memoire: Revelations in Celceta (`01006E0022D04000`)

> **3decker-NX:** profile from [ZeroNoir51/Peanuts-Native-ZN51](https://github.com/ZeroNoir51/Peanuts-Native-ZN51/tree/main/games/01006E0022D04000) (f5c4a1c1, by ZeroNoir51; GPL-3.0-or-later). **Players report it working in this app; we have not run it on a phone of ours** ([What players report](#what-players-report-3decker-nx)). The runs below are its author's, on Peanuts Native: "it works", with no device, driver or length of play given.
>
> - Only the base game 1.0.0 (`v0`) is accepted, with no update.
> - Its author says only that it works, not on which phone.

Base game 1.0.0, SDK 18.3.2, rendering with NVN. Modules `main`, `subsdk0` (the SDK's movie library) and `sdk`.

## What players report (3decker-NX)
<!-- made by tools/compat/player_marks.py -->

Counted on 2027-01-01. **None of these runs is ours.**

- **It works: 1 report of 4 or 5 stars from 1 device model** (Adreno 740), app 2.1.4. The longest run is of 12 minutes. #7888.
- No report of a problem.

## Status

Starts and plays, as the player who tried the first kit (0.1.0) reports. No log, no frame times and no long run yet.

## Tested on

- The fork's own device with Peanuts zn51 0.2.3.14 and the kit 0.1.0, 2027-01-01: "it works". The device, the driver and how far it was played were not noted.

## Builds

| Version | `main` build ID |
|---|---|
| 1.0.0 (`v0`) | `bea6d731e07302344795e0469bb05204` |

## Open

- Any update of the game: only the base game is listed.
- Tessellation: five hull and five domain shaders (`nx_shader/shdlist_PNTriangle.csv` names the PN triangles set). Where the game uses them, and whether those draws are right, is not known.
- Frame rate, game speed and the memory peak are not measured. No smoke route yet.

## Memory

The NPDM declares no system resource and a 39-bit address space; the rest is the survey's guess, the numbers Atelier Ryza DX (SDK 18.3.2 too) has.

## Shaders

138 (89 vertex, 39 pixel, 5 hull, 5 domain), whole GLSLC outputs in the 145 `.shd` files of `nx_shader`. None in `main`, none compiled at run time.
