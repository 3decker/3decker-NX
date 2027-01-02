# Settings: the app

The rows of **Settings** that are about the app itself, your saves and getting help, and a few rows of a game's page that the other settings pages do not cover. The names are the app's English ones.

## Performance and picture

- **Light mode for entry-level phones**: Automatic (by this phone), On or Off. With it on, games start at a lower resolution scale, with RAM saver and the Heat guard on. Only the defaults change: what you pick for a game still wins.
- **Heat guard**: when the phone gets hot, the resolution scale goes down a step at a time while the game plays (never below 0.5x), and back up once it has cooled down. Your saved setting is not changed.
- **When the phone gets hot**: what a game does shortly before the phone slows down. **Change nothing** (the default), **Smooth** (a lower resolution, about 720p, enlarged) or **Sharp** (the same resolution at 30 fps, only in games that do not go into slow motion there). It goes back once the phone has cooled, and your saved settings are not changed. A game can have its own choice on its page, and the in-game panel's Performance tab changes it while you play. On Switch 2, Smooth works only in games whose resolution can change during play, and only with enough free memory. While it is on, the Heat guard and Smart performance take no steps.
- **Automatic tuning**: measures a game while you play, tries one change at a time and keeps what clearly helps (Off by default, still being tested). See [Performance and picture](Settings-Performance.md#automatic-tuning).
- **GPU clock**: how the app holds the GPU's clock while a game plays. Auto (as fast as each frame needs) suits most games; Always max can help a game that stutters, but the phone gets warmer; Off lets the phone decide and is the coolest. Battery saver makes it Off. Switch 2 games follow it too. From the next start.

## System

- **Achievements (RetroAchievements)** (App › Extras): for GameCube and Wii games, turn it on and log in with your RetroAchievements account.
- **App language**: the language of the app's own text. The page opens again in the language you pick.
- **All consoles on Home**: Home shows every console and the game you played last (on by default). Off: only your Switch 1 games.
- **Open on All consoles**: the app's icon opens the All consoles page instead of Home.
- **Consoles to show** (on the All consoles page): turn off the consoles you do not use; they leave Home and All consoles. Nothing is deleted, and a game added to a hidden console shows it again.
- **Automatic save backups**: after each session the game's save is copied to the `save-backups` folder, if it changed. Pressing Play stops a copy being made, and it is made after the next session. The last 5 stay; a sync app can copy that folder off the phone. Without file access the copies stay inside the app, and uninstalling it can delete them. If a copy fails, the app says so once and the setting names the game. Off: only the backups you make.
- **Saves of every game**: where the saves are, and three rows:
  - **Export all saves**: one `.zip` with every game's save, in a place you pick.
  - **Import from another emulator**: pick another Switch 1 emulator's save folder (`nand › user › save`), and the app finds your games' saves.
  - **Backups before updates**: your saves are copied before each in-app update; this row lists those copies. The newest 3 stay, and also the last one with the saves of a console that no longer has any (not for GameCube and Wii once you have opened them: their emulator keeps files of its own there, so they never look empty). Tap one to restore all its saves or one game's, or to save the `.zip` somewhere else. Before a restore, the saves it replaces are copied too, and that copy joins the list, so you can go back; a restore never deletes a copy. A game that is not in the copy keeps its save. For GameCube and Wii they hold the memory cards, the Wii games' saves, the Miis and the saves of linked Game Boy Advance games, but not the Wii's SD card (`WiiSD.raw`): it takes 128 MB or more. If you keep something on it, copy that file yourself.

## Help

### Something does not work

- **A game fails or runs slow**: pick the game, say what happens and send it. It is the same report as on the game's page.
- **Check my game files**: reads a piece of each game file in your folders and lists the ones damaged while copying. It needs all files access.
- **Readiness check**: whether this phone can run your games, and what to change.
- **Graphics self-test**: a short test picture on your GPU driver. It needs no game.
- **Share log**: the newest log, to send to someone who helps you.

### My games

- **Does my game work?**: search the games this app runs. **See it on the web** opens the table of which games work, and on which GPUs.
- **Request a game**: ask for a game to be added (opens GitHub Discussions).
- **Files each console reads**: the files the app takes for each console, from NES to Switch 2, shown again.

### Learn to use the app

- **Getting started**: the four first steps. **Show the Home tour** is there too: what each part of Home does, shown again.
- **Tutorial with pictures**: the app step by step, with pictures, on the project's site.
- **I come from Peanuts**: how to bring your games, packs and saves from Peanuts Native.
- **Questions and answers**: common questions about the app.
- **Samsung tips**: on a Samsung phone, how Game Launcher, Game Booster and charging while you play affect games.

### Talk to us

- **Ask the developer**: a question about the app. The answer comes back in the app.
- **Answers from the team**: what the team wrote to you about your comments. The row shows once there is an answer.
- **Help chat**: type or tap how to do something and get a short answer, with a button that opens the setting. It works without internet, and what you type is not sent or kept. It also leads to the report, to **Ask the developer** and to the help page on the web.
- **Suggest an improvement**: a new option, a change or a fix, sent to the developer.
- **Give us your opinion**: 1 to 5 stars and a comment on how the app is going for you. The app also asks once a week at most.
- **Survey about the app**: what you like most about the app and what we should improve, not whether a game runs. The app offers it by itself once, and once more a week later if you close it.
- **Share 3decker-NX**: pass the app's link to a friend, copy it or show it as a QR code. The page it opens helps pick the right version.
- **Report from another emulator**: how a game ran in another emulator, with its log and up to 3 pictures. It helps add or fix the game here.

## On a game's page

- **Report this game**: what works, or a problem, as a report on GitHub, with your phone, driver and settings filled in.
- **Invert motion** (Controls): turns gyro or accelerometer axes over, for the phone and controllers; from the next start.
- **Turnip render mode** (Performance, only with a Turnip driver): how Turnip draws this game, from the next start. Driver default, or one of: `sysmem` (draws straight to memory: fixes some black or garbled pictures; slower), `gmem` (always draws in the GPU's tile memory: faster in some games; may draw wrong), `nobin` (no binning pass: fixes some flicker; slower in busy scenes), `noubwc` (no image compression: fixes blocky or striped textures; uses more bandwidth), `nolrz` (no early depth test: fixes missing or flickering objects; slower).
- **Save states** (Advanced, experimental): adds **Save states** to the game menu, to save any moment of the game and come back to it. Off: only the game's own saves. For a game that cannot have them, the row says why.
- **Shader cache** (Advanced): keeps the compiled shaders, so later runs stutter less. Off: they are compiled again every run.
