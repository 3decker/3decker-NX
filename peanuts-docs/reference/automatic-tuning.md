# Automatic tuning

3DECKER-NX. `AdjustPlan.java` is the rule and `AdjustRun.java` the order of a run (when it may begin, the mark, the way back), both free of Android; `AutoAdjust.java` reads, applies, remembers and tells. Off by default: played against simulated games only (`AdjustPlanJvmTest`, `AdjustRunJvmTest`), not measured on a phone. Every number below comes from that or from `HeatPlan`, so each is a starting point.

## What it reads

The engine's pace window, every 5 s, through `Native.perfStatus` (`nxhost_perf_status`, `dm/gfx/vk_android/vka_perf.c`):

| Key | Use |
|---|---|
| `fps`, `slow99` | The average, and the frame time that 1 % of the frames reached: the slow moments |
| `period` | The frame time the game asks for |
| `gpu50`, `gpu90` | The GPU's time a frame |
| `draws` | Draw calls a frame: whether two windows are of a similar scene |
| `gpu_mhz`, `floor` | The GPU's clock, where the phone lets it be read, and whether the engine's floor is on |
| `rec` | The recording time a frame: shown to nobody yet, for a later rule about the processor |

Also the phone's heat (`HeatRead`, with `HeatPlan`'s marks) and, unplugged, the battery's draw (`BatteryWatch.watts`: the last reading, asked for every 5 s on a thread of its own; none with the charger in or when it is older than 6 s, and then the GPU's work and clock decide). These stay on the phone; the log lines have no readings.

## What limits the game

- **Heat:** the phone is at `HeatPlan`'s marks. Left to Heat guard or "When the phone gets hot" where one of those is on.
- **GPU:** under 95 % of the rate it asks for, with the GPU busy more than 85 % of a frame or 80 % of the time.
- **Processor:** under that rate with the GPU free. No change here helps; the player is told.
- **Room:** it holds its rate with the GPU under 60 % of a frame.

## What it may change

| Change | Smoother | Balanced | Cooler |
|---|---|---|---|
| Resolution scale, a step down (`ResScale.sendLive`) | up to 2 steps | 1 step | 1 step, only if it saves power |
| GPU clock floor off (`DM_VK_GPU_FLOOR=0`) | with room | with room, or hot | with room, or hot |
| 30 fps (`AutoAdjust.Cap30`) | no | no | only where the game keeps its speed, never in online play |

It asks the phone for more or less; it sets no clock. It never changes the driver, frame generation, or an option marked as a test.

## How it decides

1. 90 s of play first. Movies, shader work, pauses and loading screens do not count.
2. Four windows that agree on the limit and have similar draw calls (within 15 %) are the first A. Then the change (B, four windows), then back (the second A). Windows of another scene are skipped; after 2 minutes the test ends as not clear.
3. It is kept when it beats both A's by more than their noise: 5 % more fps, or the same fps with 5 % fewer watts (or less GPU work, 10 %, where the phone gives no watts). The slow moments may not get worse.
4. At most three tests a run, 2 minutes apart; a change tested twice without an answer, or that did not help, is not tested again.
5. What is kept is watched. The clock floor comes back at the first window whose slow moments are 10 % worse, in its test too. 30 fps goes when the game does not hold 28.5 for three windows, and at once when it would be slow motion now (Full game speed turned off while the game runs). What was kept for heat goes back after 2 cool minutes; the resolution goes up again after 3 minutes with room.

The player's own pick of a resolution scale, a frame rate or a GPU clock for the game closes that change. Off, or another goal, takes everything back at once; what cannot be sent is tried again every 30 s, and the log says "as before" only when it was done.

The resolution is counted down from the player's own scale for the run, never from the scale of the moment. While Heat guard, "When the phone gets hot" or Smart performance holds something lower, nothing begins or is measured and no scale is sent; a scale still to be given back waits until that helper has given back its own.

## What it remembers

`auto_adjust_found@<title ID>`: one line for the driver, app version, Android build and goal; with any other, it starts again. "Reset settings" clears it.

`auto_adjust_mark@<title ID>`: written before each change, removed after 2 minutes or when the player closes the game. If the next start finds it, Android's exit reason decides (`AdjustPlan.blames`): a crash, a hang, a failed start, an error exit, a signal other than SIGKILL, or an unknown end keeps that change out of the run, and the second time for good. Low memory, SIGKILL, the player's own closing and the system's other ends do not count against it. Android 10 keeps no exit reason: there every end within 2 minutes of a change counts, also swiping the game away.

## The second step: Mali and Switch 2

Neither has `nxhost_perf_status`, so the row says that it does not work there.

**Mali** (`dm/gfx/vk_android_mali/vka_perf.c`): has `pace_tick`, `mtl_gpu_ms` and its own `vka_pace.h`. It needs

1. `nxhost_perf_status` and the new fields, as in `vk_android`. The launcher's hook is a weak symbol and needs nothing.
2. A check on a phone that its drivers give GPU times. With `gpu50` at 0 the rule does nothing.
3. No clock floor: `floor=0`, so only the resolution and 30 fps remain.
4. `AutoAdjust.works()` true there, once the readings are confirmed.

**Switch 2** (`s2/dm/gfx/vk_android/vka_perf.c`): has the same base. It needs

1. `nxhost_perf_status` with the fields, and `Native.perfStatus` with its JNI function in the s2 `nxlaunch.c`.
2. Its own copy of `AdjustPlan`, as `HeatPlan` has, and a smaller `AutoAdjust`.
3. A size change that works while the game runs: there is no `DM_RES_SCALE` there. Its `HeatMode` changes the size only in games whose profile allows it and with enough free memory.
