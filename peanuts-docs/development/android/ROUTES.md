# Recorded routes for the smoke test

Status 2026-12-21: built and **tested on the Galaxy Z Fold6** (1.5.7 test build): the NSMBUD route's five presses landed on time (log `DM_PAD_ROUTE` lines) and the run ended on the world map at 60 fps. smoke.py had to open the route folder's permissions (adb's shell user makes it; the app could not read it). `t_pad_route` (19 checks) and `t_hid` with its `t_route` (266 checks) also pass, built with the Android NDK on Windows and run on the phone (no Linux or Mac needed):

```sh
CC=<sdk>/ndk/29.0.14206865/toolchains/llvm/prebuilt/windows-x86_64/bin/aarch64-linux-android30-clang.cmd; G=0100EA80032EA000; O=<out>
python -I dm/games/game.py header $G $O/gen/$G/game_profile.h
cd dm/host/tests
$CC -O1 -Wall -Werror -Wno-unused-function -o $O/t_pad_route t_pad_route.c
$CC -O1 -Wall -Werror -Wno-format -Wno-unused-function -ffunction-sections -fdata-sections -I.. -I$O/gen/$G -I../../games/$G \
    -o $O/t_hid t_hid.c ../hle_haptics.c ndk_stubs.c -lm -Wl,--gc-sections
adb push $O/t_pad_route $O/t_hid /data/local/tmp/tdx/ && adb shell 'cd /data/local/tmp/tdx && chmod 755 t_* && ./t_pad_route && ./t_hid | tail -1'
```

(`-Wno-format`: hle_hid.c prints uint64_t with %llu, which is unsigned long on Linux.) Still to do: routes for the other smoke games. Step 3 is not started.

## Built (2026-12-21)

- **Engine**: `dm/host/pad_route.h` (the route file's steps and what they hold at a time, plain C) and `dm/host/hle_hid.c` (`route_start`, read once from
  `hid_keys_init`; `route_hook`, set as `dm_pad_hook`; the call in `fill` for player 1 only, after every input source and before the sticks' direction bits).
  Times count from the game's **first read of player 1's controller** (the hook's first call), not from the first frame: the host's load time before that
  varies by phone and run, the game's own start does not, and the hook already sees every read. Without `DM_PAD_ROUTE` the hook is null and `fill` pays one
  pointer check. The log says `DM_PAD_ROUTE: …` at the start, at the first read, at each step and at the end.
- **Route file**: as below, plus: a line without a leading time starts where the previous step (or `wait`) ended; `wait` only moves that point; up to 256
  steps; a line it cannot read is skipped and counted in a `[RED]` line.
- **Host tests**: `dm/host/tests/t_pad_route.c` (the parser and the timing; run on Windows with the NDK's clang and the mingw runtime: 19 checks pass) and
  `t_hid.c`'s `t_route` (a three-step route through `fill`: buttons and stick at the right times, nothing outside them, player 2 untouched; compiled with
  `-fsyntax-only` for Android, **not run**: it needs the Linux / Mac `make -C dm/host/tests GAME=<id> run`).
- **App**: `SmokeRoute.java`, called from `GameActivity.start()`: only when `BuildConfig.NX_TEST` (the test app; `testApp()` is true in every build, so it is not
  used) and `files/routes/<title ID>.route` exists, `DM_PAD_ROUTE=<that path>` is passed; in the released app a `DM_PAD_ROUTE` line of the player's is dropped.
  `dm/tools/tests/test_android_smoke_route.py` runs it on the JVM.
- **smoke.py**: `--routes <dir>` pushes the route (or removes an old one), takes `<id>-first.png` before the first step, and reports `route`
  (`used`, `moved`: the mean grey change from first to last screenshot, `differs`: above 30, a threshold not yet tuned) in `results.json` and a Route column in
  `report.md`.
- **Routes**: `tools/smoke/routes/0100EA80032EA000.route` (New Super Mario Bros. U Deluxe, A at the title and menus): tested, ends on the world map with an existing save.

Still needs the phone: a test-app build with this code, a smoke run with `--routes`, the log's `DM_PAD_ROUTE` lines and the two screenshots checked, the NSMBUD
route's times fixed, and the threshold looked at.

## The original design

## Why

`tools/smoke/smoke.py` starts each ready game and leaves it running 75 s untouched. Most games then sit on their title screen, so the test proves the game boots and draws, not that it plays. A recorded route is a short list of controller inputs the game receives as if a player pressed them ("press A at 20 s, hold the stick up for 3 s"), so the test reaches a menu, a level or a race.

## What exists

- `dm/host/dm_input.h` declares `dm_pad_hook(now, *buttons, *lx, *ly, *rx, *ry)`: a point where the controller state can be changed after GetNpadState fills it in. In this fork it is declared but nothing defines it and `hle_hid.c` does not call it (upstream used it for a Mac-only touch script).
- The control interface (`peanuts-docs/development/CONTROL.md`) starts and stops games and takes screenshots; it has no input command.
- A game's start reads environment lines (as `DM_VK_DRIVER` in `env.txt`).

## Design

1. **Route file** (text, one step a line, times from the game's first controller read; the design said first frame, see Built):
   ```
   # 0100EA80032EA000 New Super Mario Bros. U Deluxe: title → world map
   20.0  press A
   24.0  press A
   30.0  hold up 2.0
   35.0  press A
   ```
   Steps: `press <button>` (100 ms), `hold <button|up|down|left|right> <seconds>`, `wait <seconds>`. Buttons as on the Switch pad: A B X Y L R ZL ZR PLUS MINUS.
2. **Engine (`dm/host/hle_hid.c`)**: `DM_PAD_ROUTE=<path>` read once at start; when set, `dm_pad_hook` is defined and called for player 1 only, ORing the route's buttons and replacing the left stick while a step is active. No route, no change: the hook stays null and the cost is one pointer check a read.
3. **App**: the test app only (`BuildConfig` test flavor) passes `DM_PAD_ROUTE` when `files/routes/<title id>.route` exists, so the released app never reads a route.
4. **smoke.py**: `--routes tools/smoke/routes/` pushes the game's route before `play`, and the report says "route: reached" when the last screenshot differs from the title screen (the picture-change check it already has).
5. **Routes kept in the repo**: `tools/smoke/routes/<title id>.route`, a few lines each, no game data.

## Order of work

1. Engine hook and a host unit test (`dm/host/tests`: a route of two steps changes the buttons at the right times).
2. Test-flavor env line, one route (NSMBUD), a phone run.
3. Routes for the games in the smoke test; README table says which reached gameplay.

The owner's yes for step 1 (it touches the engine's input path) was given on 2026-12-21.
