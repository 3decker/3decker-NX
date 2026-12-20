---
name: shader-chain-change
description: Guarded workflow for any proposed change touching the 3decker-NX shader chain (dm/gfx/tools/dmsh_*.py, dm/gfx/tools/vk_android_*.py, dmsh_abi_vk.h, the chain lock/headers, vk_android_same.tsv). Starts read-only, lists the full regenerate-and-byte-compare procedure and its prerequisites, and stops if it cannot be completed.
disable-model-invocation: true
---

# Shader-chain change (guarded)

This skill is invoked by the owner only. Begin read-only.

1. Read `CONTRIBUTING.md` "The shader chain is one thing, not two" in full, and `AGENTS.md` ("The shader chain is one chain", hard rules).
2. List the exact protected files the change would touch. Files under `s2/` belong to the Switch 2 module's own chain: follow `s2/AGENTS.md` for those. Note that a change to either chain moves `DMSH_VK_CHAIN` and forces re-translation on every device.
3. List prerequisites for the procedure and check each one is available: Python tools, a known game's files on the owner's machine (outside the repository), the previous version's `dmsh_vk.lib` for that game, time for a full build.
4. If any prerequisite is missing: stop, write the plan (steps below) and the blocker. Do not edit, and never shorten the procedure.
5. Only with the owner's go-ahead and all prerequisites:
   1. `python dm/gfx/tools/tool_lock.py --update-lock` if an Apple-chain input moved.
   2. `python dm/gfx/tools/dmsh_chain.py --header`.
   3. `python dm/gfx/tools/vk_android_build.py --header`.
   4. Check whether `DMSH_VK_ABI` moved and say what that means for installed libraries.
   5. Full build of the known game; byte-compare its `dmsh_vk.lib` with the previous version's. Identical → a `vk_android_same.tsv` row naming the build and the comparison; different → no row.
   6. `python dm/gfx/tools/vk_android_build.py --check <rebuilt dmsh_vk.lib>`.
   7. A shader impact report (`peanuts/scripts/vk_impact.py`, `pr_ready.py --impact`) for the change text.

Never fabricate byte-comparison evidence or numbers, and never publish a shader library.

Output: protected files involved, prerequisites status, procedure results (or the plan and blocker).
