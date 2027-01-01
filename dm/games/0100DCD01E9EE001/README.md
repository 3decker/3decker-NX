# LUNAR Silver Star Story (`0100DCD01E9EE001`)

> **3decker-NX:** profile from [seedds/nxnative](https://github.com/seedds/nxnative/tree/main/dm/games/0100DCD01E9EE001) (e6854355, by seedds; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on a Mac. [nx2android](https://github.com/shirai91/nx2android)'s authors ran it on an AYN Thor (Adreno 740, Turnip) from a profile of their own: films, the first scenes, a save and its loading; no battles.
>
> - Only the update 1.0.3 (`v196608`) is accepted.
> - It ships no shader tables: Prepare reads every file of the game and takes the shaders it finds as the profile's list, so finding them takes longer.
> - `program_of 0100DCD01E9EE000` left out: how the Mac packs a collection in one app: here each program has its own profile and pack.
> - Added here (`option DM_VK_UBO_COMPONENT`): its text shader picks each glyph's page by a component it computes, which Turnip reads wrongly: letters with holes (nx2android's notes; README.md).
> - Added here (`recommend driver.id=18`): on by default with Turnip alone, whose reads it corrects (README.md, peanuts-docs/reference/shaders.md).
> - It is part of a collection: start it from the collection's first screen, or from its own card.

Program 1 of [LUNAR Remastered Collection](../0100DCD01E9EE000/README.md), Switch 1.0.3 (`v196608`). Select it through the collection launcher. The [profile](game.tsv) reserves 3.5 GiB of address space to accommodate a 2,816 MiB heap region alongside 559 MiB of main BSS.

## Mac check

The shader split found 18 shaders in `data.cpk`. Choose **LUNAR Remastered Mode**, press Plus to skip the opening movie, then choose **New Game**. The title menu can default to Continue. The opening cliff scene showed Alex at the monument with English subtitles. After the [control memory fix](../0100DCD01E9EE000/README.md#separate-command-control-memory-from-blend-states), the final 300-frame sample reached 59.6 FPS, following 57.5 FPS during the transition. Before the fix the cliff scene ran at 59.6–60.0 FPS.

The allocator at `main+0x182220` supplies two 1 MiB blocks. The [patch](https://github.com/seedds/nxnative/blob/main/dm/games/0100DCD01E9EE001/patches.py) changes the cursor load at `+0x184a60` and replaces the writeback at `+0x184a7c`. A watch at heap offset `0xa41000c0` showed the state changing from `0x482041828` to a command entry before the fix. Only blend setters wrote it on the retest.
