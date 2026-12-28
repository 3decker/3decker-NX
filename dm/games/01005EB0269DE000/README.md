# My Little Puppy (01005EB0269DE000)

> **3decker-NX:** profile from [aidencantcode/SwitchUNative](https://github.com/aidencantcode/SwitchUNative/tree/main/dm/games/01005EB0269DE000) (8a14c49c, by aidencantcode; MIT), not yet tested in 3decker-NX (sin probar). The runs below are its author's, on SwitchUNative: no run is described in its profile.
>
> - Only the base game v0 is accepted, with no update.

Unity 2022.3.60f1 (IL2CPP), SDK 19.3.16, FMOD; base version only (in-game version 1.2.2605.130594).

- Profile made from the survey (`scripts/build_ipa_from_nsp.py`), with the memory layout of Another Crab's Treasure (`mem_reserve 0x428000000`,
  `mem_alias 0x400000000`): the game sets a 5 GB heap with a large alias region.
- Shader split: 22,478 stages (10,939 vertex, 10,943 pixel, 562 compute) from 16 UnityFS bundles and `main`; no red lines. Pack: 27,309 SPIR-V
  modules, all valid for Vulkan 1.3.
- Checked on an AYN Odin 3 (Turnip), 2026-12-16: boots on the first try, the title, the opening and play render as on a Switch. 60 fps with a 1%
  low of 57-59; at the 120 cap 120 fps, 1% low 92-98, GPU 3.5 ms median and 6.9 ms at the 90th percentile.
- Save states: a 514 MB state saved and loaded in play; the game goes on after the load.
- Display pacing with caps from 20 to 120 (`present_interval display`, `fps_limit 60`, `fps_limit_max 120`); the game steps by measured time.
