---
name: performance-investigation
description: Investigate a 3decker-NX performance problem (low FPS, stutter, frame pacing, memory, heat) — define a reproducible workload and context, take a baseline, change one variable at a time, compare repeated runs, and report the method. Use for "slow"/"performance" reports or before claiming an optimization.
---

# Performance investigation

Inputs: game (title ID, version), device, GPU and driver, app version and flavor, settings (resolution, docked/handheld, frame cap, frame generation, upscaler).

1. Context from the report or log: the `[vk] pace` lines (fps, GPU busy p50/p90, recording time), `[longframe]` lines (what each long frame spent its time on; `dm/tools/longframes.py` names the causes. Builds before 1.7.3 put a blocked present in the line of the frame after it), `audren` render times, thermal state, memory lines. See `peanuts-docs/development/FPS-METHODS.md` and `peanuts-docs/reference/frame-rate.md`.
2. Workload: the same scene/route each run, a stated duration past loading, the same settings. A copied save, never the only one (`peanuts-docs/development/android/TESTING.md`).
3. Baseline first, on the unchanged build. Note thermal state at start.
4. Device runs cover the system driver and a Turnip driver where possible (`CONTRIBUTING.md` "Testing"); say which were done.
5. Change one variable at a time (a setting, a `DM_*` switch via the game's extra environment, a driver) and repeat each run at least twice.
6. Compare: fps average and 1 % low, frame-time spread, GPU vs. CPU-bound evidence from the pace lines, memory and heat where logged.
7. A code change follows only after the measurement shows the bottleneck; new defaults that change look or timing need a default gate (`peanuts-docs/development/development.md`).

Never claim an improvement from reading code alone, and never report numbers that were not measured. Device runs need the owner's go-ahead and the test app, not the owner's main install.

Output: context, workload, method, a before/after table with run counts, the conclusion and its confidence, and what was not measured.
