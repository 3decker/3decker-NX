# Reports from GameCube, Wii, Wii U and 3DS games

Status: design. The app side's first part is built (the game page's button, below); the in-game menu entries need patch changes and
AAR rebuilds, not done yet.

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

## To do: the in-game menus

The same report from the pause menu needs, in each AAR, one menu entry that starts an activity of the app by class name (the AARs never
compile against the app), and on the app side that activity.

### App side (one change for all three)

A new activity `dev.nxnative.android.EmuReportActivity`, `exported="false"` (the emulators run in the same APK, so an explicit intent
reaches it), a translucent theme, in the app's main process (no `android:process`), started over the paused game:

- extras `console` (`gc`, `wii`, `wiiu`, `3ds`), `name` (the game's title as the emulator shows it), `game_id` (Dolphin's game ID, Azahar's
  program ID: sent as `game_id`, never a path);
- `onCreate` calls `FeedbackFlow.otherConsole(this, OtherGames.consoleWord(...), name, OtherGames.core(...))` with `game_id` added, and
  finishes when the last sheet is dismissed: `otherConsole` takes a `Runnable done`, passed down to `ask`, `stars` and `show` as each
  sheet's `setOnDismissListener` when no next sheet opens (Cancel, Send's result, Open GitHub);
- the manifest entry goes in `android/app/src/main/AndroidManifest.xml` beside the Switch 1 activities.

### Dolphin 2609b (`android/gclib/dolphin-2609b-3decker.patch`)

The in-game menu is `fragments/MenuFragment.kt`, laid out by `res/layout/fragment_ingame_menu.xml`, each button mapped in
`buttonsActionsMap` to an `EmulationActivity.MENU_ACTION_*` that `EmulationActivity.handleMenuAction` runs.

1. `fragment_ingame_menu.xml`: a button `@+id/menu_report_game`, text `@string/gc_report_game` ("Report this game"), above
   `menu_exit`, styled as its neighbours (`InGameMenuOption`).
2. `MenuFragment.kt`: `buttonsActionsMap.append(R.id.menu_report_game, EmulationActivity.MENU_ACTION_REPORT_GAME)`.
3. `EmulationActivity.kt`: `const val MENU_ACTION_REPORT_GAME = 40` (any free number) in the companion, and in `handleMenuAction`:
   ```kotlin
   MENU_ACTION_REPORT_GAME -> startActivity(Intent().setClassName(this, "dev.nxnative.android.EmuReportActivity")
       .putExtra("console", if (NativeLibrary.IsEmulatingWii()) "wii" else "gc")
       .putExtra("name", NativeLibrary.GetCurrentTitleDescription())
       .putExtra("game_id", NativeLibrary.GetCurrentGameID()))
   ```
   The game stays paused under it (the menu pauses it); back returns to the menu.
4. `res/values/strings.xml` `gc_report_game`, and its rows in `android/gclib/res/values-es` ("Reportar este juego") and `values-pt-rBR`
   ("Reportar este jogo").

### Cemu 0.5 (`android/wiiulib/cemu-0.5-3decker.patch`)

The menu is Compose: `emulation/EmulationScreen.kt`, `EmulationSideMenuContent`, the drawer whose last item is `TextButtonItem(label =
tr("Exit"), onClick = onQuit)`. The screen gets only `gamePath`.

1. `EmulationSideMenuContent`: a parameter `onReport: () -> Unit` and, before Exit, `TextButtonItem(label = tr("Report this game"),
   onClick = onReport)`.
2. `EmulationScreen`: the lambda, closing the drawer first:
   ```kotlin
   onReport = {
       closeDrawer()
       context.startActivity(Intent().setClassName(context, "dev.nxnative.android.EmuReportActivity")
           .putExtra("console", "wiiu").putExtra("name", gameTitle(gamePath)))
   }
   ```
   `gameTitle`: the title Cemu's game list shows for that path (its `GamesViewModel`/native game list); when not at hand, the app's own
   name for the game (pass it in the launch intent from `OtherGames.start` as an extra `tdx_name`, read in `EmulationActivity` and handed
   to `EmulationScreen`). The second is simpler and is the recommended one.
3. `tr("Report this game")`: Cemu translates through its own catalog (`TranslatableContent`); add the Spanish and Portuguese rows where
   `android/wiiulib` keeps its translations.

### Azahar 2127.1.1 (`android/3dslib/azahar-2127.1.1-3decker.patch`)

The menu is the navigation view `binding.inGameMenu`, from `res/menu/menu_in_game.xml`, handled in `fragments/EmulationFragment.kt`'s
`setNavigationItemSelectedListener { when (it.itemId) { ... } }`.

1. `menu_in_game.xml`: after `menu_settings`,
   ```xml
   <item android:id="@+id/menu_report_game" android:icon="@drawable/ic_code" android:title="@string/azahar_report_game" />
   ```
   (any icon the AAR already has).
2. `EmulationFragment.kt`, in the `when`:
   ```kotlin
   R.id.menu_report_game -> {
       startActivity(Intent().setClassName(requireContext(), "dev.nxnative.android.EmuReportActivity")
           .putExtra("console", "3ds").putExtra("name", args.game?.title)
           .putExtra("game_id", args.game?.titleId?.let { String.format("%016X", it) }))
       true
   }
   ```
3. `res/values/strings.xml` `azahar_report_game` ("Report this game"), with the Spanish and Portuguese rows in the AAR's translated
   `values-es` / `values-pt-rBR`.

Names checked against upstream: Dolphin's `MenuFragment.kt`/`buttonsActionsMap`/`handleMenuAction`, `NativeLibrary.GetCurrentTitleDescription`
and `IsEmulatingWii`; Cemu's `EmulationSideMenuContent`/`TextButtonItem`/`onQuit`; Azahar's `menu_in_game.xml` and `inGameMenu` (in the patch).
Not checked, confirm when patching: `NativeLibrary.GetCurrentGameID` in Dolphin 2609b, and the `title`/`titleId` fields of Azahar's `Game`.

### Then

Rebuild each AAR as its folder's `README.md` says, build the APKs, and check on a phone, for each console: the entry shows in the pause
menu, the report sheet opens over the paused game, Back and Cancel return to the game, and a sent report carries `console`, `core` and
the name.
