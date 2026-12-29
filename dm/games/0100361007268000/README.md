# MotoGP™18 (`0100361007268000`)

> **3decker-NX:** profile from [shirai91/nx2android's open pull request #571](https://github.com/shirai91/nx2android/pull/571) (931ac665, by hadymoch78-web; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's: Redmi Turbo 3 (Snapdragon 8s Gen 3), base game: races at 30 fps; the bike's front windscreen is not drawn.
>
> - The base game 1.0.0 (`v0`) and its update 1.0.2 (`v131072`) are accepted. The shader tables are 1.0.2's; on the phone 1.0.0's are made from the player's own game when they differ ([`shader_versions`](../README.md)).
> - `patches.py` left out: it holds a wide-screen try its author had not finished.
> - `tex_cpu_uncached` left out: this app has no such switch, but for every game it already takes a texture's data from the game's memory at its first sample (`vka_tex.c` `storage_sampled_content`), compressible ones too. Not run with this game.
> - The bike's front windscreen and some pictures on the bikes may be missing.

The profile came with no notes of its own.
