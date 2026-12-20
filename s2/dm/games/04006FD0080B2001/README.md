# Overcooked! 2 - Nintendo Switch 2 Edition (`04006FD0080B2001`)

> **3decker-NX:** imported from BananaNative `dff7c0c5af22` (MIT; copyright seedds, Swap2-Native contributors, EddizEge), not yet tested here. The profile, its shader tables, its notes below and the results they report are BananaNative's (its upstream nxnative and the contributors named there); nothing in them was run on 3decker-NX's Switch 2 side yet.

> **3decker-NX:** the Edition is program 1 of its dump, as for Kirby and the Forgotten Land - Nintendo Switch 2 Edition here.

Version 1.0.19, SDK 20.5.14 (Ounce). Unity IL2CPP, FMOD.

The NX contains a standalone program 1 update at version 0. Program 0 is Overcooked! 2 version 1.0.15 (v983040). Use `--program 1` with the Android packer to select the Edition. Its own RomFS contains Unity bundles under `Data/`. The archive also has six add-ons.

## Android bring-up (open)

The Android host compiled and the code packer rewrote `main` and `sdk`. On an AYN Thor (Android 13), both the system driver and Turnip rendered the L+R title prompt with on-demand shaders. Gameplay remains unverified.

The full split scanned the original RomFS first, then program 1 and the add-ons. Of 133,197 unique keys, 117,850 first appeared in program 1 (the `/0/Data/` prefix comes from its update version). The split completed without unreadable files. Checking the control sections gives 110,221 NVN2 keys, matching the upstream port. The other 22,976 keys belong to the original Switch architecture.

## Found on this game

- Loose Unity assets skipped before the second pass (resolved).
