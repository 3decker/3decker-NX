# Reports from GameCube, Wii, Wii U and 3DS games

Status: built (1.5.8), not yet checked on a phone. The game page's button and the in-game menu entries are both in; the menus of GameCube, Wii
and 3DS need no AAR rebuild (the app adds their entries), Wii U's took a Cemu patch change and its AAR rebuilt.

A Switch 1 game sends a report from its game page and from the in-game menu (`InGamePanel` › Send a report, `FeedbackFlow.inGame`); a
Switch 2 game from its notice, page and menu (`FeedbackFlow.switch2`). GameCube and Wii (Dolphin, `android/gclib`), Wii U (Cemu,
`android/wiiulib`) and 3DS (Azahar, `android/3dslib`) games run inside prebuilt AARs, made from upstream plus the patch in their folder, so
their pause menus are the emulators' own.

## Built: the game page (All consoles)

`AllGamesActivity.page()`, the page of a GameCube, Wii, Wii U or 3DS game, has **Report this game** under Emulator settings. It calls
`FeedbackFlow.otherConsole(activity, console, name, core)`:

- the two questions (what happened, without "It did not build or import": these games are never built; then the stars), then the preview
  and Send, as every report;
- the lines: `game` (the name only: these games have no title ID the app reads, and the file's name is never sent), `console`
  (`GameCube / Wii`, `Wii U`, `Nintendo 3DS`), `core` (`Dolphin 2609b`, `Cemu 0.5`, `Azahar 2127.1.1`: `OtherGames.core`), the app,
  device, GPU, SoC, RAM and Android lines, `driver: Set in the emulator`;
- no log (each emulator keeps its own) and no settings (they are the emulator's).

The Worker takes the lines as they are. Its compatibility page reads only `game` lines that end in a 16-digit title ID, so these reports
do not mix into the Switch table.

## Built: the in-game menus

Each pause menu has **Report this game**; it starts `dev.nxnative.android.EmuReportActivity` (main process, `exported="false"`, `Theme.Banana.Share`:
nothing but the sheets, over the game) with extras `console` (`gc`, `wiiu`, `3ds`) and `name` (the title the menu shows). It calls the same
`FeedbackFlow.otherConsole`, so the report has the same lines as the game page's (no game ID, no path). It finishes when its window has the focus
again with no sheet over it and no report being sent (`FeedbackFlow.sending()`), so Cancel, the thank-you's OK and coming back from GitHub return to the
game.

How each entry gets there, least change first:

- **GameCube / Wii (Dolphin 2609b)**: no patch change. `EmuMenus` (installed by `NxApp` in the `:gc` and `:n3ds` processes only) watches for Dolphin's
  `EmulationActivity` and, on each layout, when `layout_options` (the in-game menu's list) is on screen without the entry, inflates
  `android/gclib/res/layout/tdx_gc_report_button.xml` (Dolphin's own `InGameMenuOption` style, so it looks as its neighbours) at the list's end, above
  Exit. The name is the menu's `text_game_title`.
- **3DS (Azahar 2127.1.1)**: no patch change. The same hook finds the `in_game_menu` NavigationView, adds an item (icon `ic_chat`) with its own
  `OnMenuItemClickListener` (a menu item's listener runs before the NavigationView's, which never sees the item) and moves Close game after it. The name
  is the menu header's `text_game_title`.
- **Wii U (Cemu 0.5)**: its side menu is Compose, which nothing outside can add to, so the patch has it: `EmulationSideMenuContent` takes an
  `onReport`, shown as `TextButtonItem(tr("Report this game"))` above Exit; `EmulationActivity` starts the activity by class name with the name from
  the extra `tdx_name`, which Cemu's own list (`MainActivity.createIntentForGame`) and the app's `OtherGames.start` put in the launch. Spanish and
  Portuguese rows in `android/wiiulib/assets/translations`.

Rejected: overriding the AARs' menu layouts by resource name (a full copy of each layout to keep in step) and patching Dolphin and Azahar (two
native rebuilds for what the host can add).

### To check on a phone

For each console: the entry shows in the pause menu, in the app's language; the report sheet opens over the game; Cancel and back return to the
game, which takes touches again; a sent report carries `console`, `core` and the game's name.
