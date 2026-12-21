# Recorded routes for the smoke test (design, not built yet)

Status 2026-12-21: a design only. Nothing here is in the app yet.

## Why

`tools/smoke/smoke.py` starts each ready game and leaves it running 75 s untouched. Most games then sit on their title screen, so the test proves the game boots and draws, not that it plays. A recorded route is a short list of controller inputs the game receives as if a player pressed them ("press A at 20 s, hold the stick up for 3 s"), so the test reaches a menu, a level or a race.

## What exists

- `dm/host/dm_input.h` declares `dm_pad_hook(now, *buttons, *lx, *ly, *rx, *ry)`: a point where the controller state can be changed after GetNpadState fills it in. In this fork it is declared but nothing defines it and `hle_hid.c` does not call it (upstream used it for a Mac-only touch script).
- The control interface (`peanuts-docs/development/CONTROL.md`) starts and stops games and takes screenshots; it has no input command.
- A game's start reads environment lines (as `DM_VK_DRIVER` in `env.txt`).

## Design

1. **Route file** (text, one step a line, times from the game's first frame):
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

Needs the owner's yes before step 1: it touches the engine's input path.
