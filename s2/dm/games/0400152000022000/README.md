# Mario Kart 8 Deluxe for Nintendo Switch 2

> **3decker-NX:** imported from BananaNative `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here. The profile, its shader tables, its notes below and the results they report are BananaNative's (its upstream nxnative and the contributors named there); nothing in them was run on 3decker-NX's Switch 2 side yet.

> **3decker-NX:** not enabled: BananaNative has no shader map for it, which the build and Prepare's library need. The two host fixes it found (the NX-format Mii system data 0400000000000802 in `hle_fs.c`, and an NDVE movie pack with two NDSR sections in `shader_split.py`) are ported. A split of a matching dump makes its shader tables; then a `readiness.tsv` status row and `nxGames` list it.

The profile registers 4.0.1, SDK 21.4.7 Ounce, with NVN2. The Switch 1 release has its own profile.

## Status

nxnative tested menus, movie previews and Mario Kart Stadium on Mac. Android bring-up requires generating the shader map from a compatible dump and checking the pack on device. Upstream bring-up

## Found on this game

- NX-format Mii system data on Switch 2.
- An NDVE movie pack with two NDSR sections.
