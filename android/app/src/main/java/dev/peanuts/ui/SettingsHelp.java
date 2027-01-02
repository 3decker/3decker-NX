package dev.peanuts.ui;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

/**
 * What each row of Settings does and its app default, for the bottom screen's explanation of the row the focus is on (SettingsPage, BottomPanel's
 * explanation page). Keyed by the row's title as Settings builds it (SettingsSections has the same titles). The default is the words the row's value
 * shows on a fresh install; null for a row that opens a page or does something (Rescan, Share log), and for a default that depends on the device.
 * Plain Java, no Android: peanuts/tests/test_settings_explain.py runs SettingsHelpJvmTest on it.
 */
public final class SettingsHelp {
    private SettingsHelp() {}

    /** A row's explanation and its default (null: none to name) */
    public static final class Help {
        public final String text, deflt;
        Help(String text, String deflt) { this.text = text; this.deflt = deflt; }
    }

    private static final Map<String, Help> ALL;

    private static void put(Map<String, Help> m, String title, String text, String deflt) { m.put(title, new Help(text, deflt)); }

    static {
        Map<String, Help> m = new HashMap<>();
        // Library
        put(m, "Game folder", "A folder the app looks in for your games: NSP, NSZ, XCI and XCZ files, .nup files and dump folders. Everything inside shows on Home. Open it to remove it from the list; its files stay where they are.", null);
        put(m, "Update and DLC folder", "A folder with game updates and DLC as NSP or NSZ files, matched to their games by title ID. Open it to remove it from the list; its files stay where they are.", null);
        put(m, "Build folder", "Where new builds are written, on the phone or on an SD card. The first folder is the default, and a game page can pick another.", null);
        put(m, "Frontend pictures", "The folder where your frontend, such as ES-DE or Cocoon, keeps the covers and pictures it scraped. Each game takes its cover and banner from there, and Game options › Pictures can still choose others. The app only reads the folder.", null);
        put(m, "Saves folder", "One folder for every game's save, each in a folder named after its title ID, so a sync app such as Syncthing or a save editor can reach them, and they stay when the app is uninstalled. Setting it copies your saves there, and a game with a different save in each place asks which one to keep; nothing is deleted. A game with its own save folder keeps that one. Open it to pick another or turn it off.", null);
        put(m, "Frontend folder", "A folder for frontends such as Cocoon. Each game ready to play gets a small file here, named after the game, that starts it. The app keeps the files current and changes only its own. Open it to turn it off.", null);
        put(m, "Create the app's games folder", "Makes the folder 3decker-NX/Games in your phone's internal storage and adds it to your game folders. If it is there already, it is used as it is. Your other folders and files do not change.", null);   // 3DECKER-NX (OwnFolder)
        put(m, "Add folder", "Adds a folder with games, with updates and DLC, for builds, for your saves, with your frontend's pictures, or for a frontend: it asks what is in it, then opens the folder picker. Add several in a row, on the phone and on an SD card.", null);
        put(m, "Folders", "One game's folders: where its game files, its pack and its saves are. With more than one game, it asks which game first.", null);
        put(m, "Rescan", "Reads the folders again, for games you added or removed while the app was open.", null);
        put(m, "Tap a game to play it", "Off (the default): tapping a game's tile, on Home, the Switch 2 list or All consoles, opens the game's page, where Play is; hold the tile to play it at once. On: a tap plays it, as before, and holding opens the page. Continue always plays.", "Off");   // 3DECKER-NX
        put(m, "Load NSP / XCI directly", "Builds and plays uncompressed NSP and XCI files directly without creating a .nup copy. Saves gigabytes of storage, but the original files must stay where they are and your keys must stay in the app at every start. NSZ and XCZ files still import to .nup.", "Off");
        put(m, "Free up space", "Deletes the original dump of a game that is built already. The game keeps playing from its build. Keep the original while a later update may come: an update needs it.", null);
        put(m, "Saves of every game", "Where every game's save is, one .zip of all of them in a place you pick, and saves from another Switch 1 emulator: pick that emulator's save folder and the app finds the saves of your games. Each current save is backed up first.", null);
        put(m, "Storage", "Finds leftovers and old files the app no longer needs, and removes the ones you tick. Saves are never listed.", null);
        put(m, "Played", "The time you played every game in this app, counted only while a game runs. Each game's own time is on its page and on the second screen's card.", null);
        put(m, "Only while charging", "A new build starts only while the phone charges. A build that runs goes on when the phone is unplugged; the next one waits for the charger.", "Off");
        put(m, "Overnight", "New builds start only from 23:00 to 7:00. A build that runs at 7:00 goes on; the next one waits for the night. On Android 14 and newer it asks once for Alarms & reminders, so the builds start on time.", "Off");
        put(m, "Ignore PCs", "A builder on a computer connected over adb can show on Home what it does for this device and the games it can bring. On, the app leaves what the computer writes unread until you turn it off again. Commands over adb still work.", "Off");
        // Console
        put(m, "Keys", "Your console's prod.keys. The app needs them to read inside NSP and XCI files and to build a game. They stay inside the app.", null);
        put(m, "Firmware", "Your console's firmware, from a folder or a .zip. The app takes its fonts and Mii parts from it. Use the same version as your keys.", null);
        put(m, "Console language", "The default language and region (such as English, Spanish or Japanese) every game starts in. Once set, each game's Default follows this language instead of the phone's, and a game's own Game language setting can still override it with any fixed language.", "Phone's language");
        put(m, "Time of day", "The clock a game sees from its next start.", "The phone's clock");
        // Graphics
        put(m, "GPU driver", "The Vulkan driver games run on: the phone's own, or one you installed. A game can have its own.", "System");
        put(m, "Console mode", "Docked draws as on a TV, up to 1080p. Handheld draws as on the Switch's own screen, up to 720p, which is lighter. Unset, each game uses its own mode.", "Each game's own");
        put(m, "Resolution", "The size games with a choice of their own draw at.", "Phone 1080p");
        put(m, "Resolution scale", "Draws the game's picture at a multiple of the size the game asks for. Above 1x is sharper and needs more of the GPU, below 1x is lighter. From the next start.", "1x");
        put(m, "Upscaler", "How the game's picture is scaled up to the screen. FSR and SGSR also sharpen it, the plain filters only scale.", "SGSR 1");
        put(m, "FSR sharpness", "How strongly FSR sharpens the picture. Higher is crisper and can show hard edges.", "Default");
        put(m, "CRT filter", "Draws the picture as a CRT shows it: scanlines, and for the CRT looks an aperture-grille mask and a vignette, curved as well. A game can have its own, and the quick menu changes it live.", "Off");
        put(m, "Picture touch-ups", "Changes the finished picture: sharpness, colors, dark areas, help for color blindness, smoother edges and color bands. A game can have its own, and the quick menu changes it live.", "Off");
        put(m, "Distant textures", "Keeps the ground and walls sharp further away, where games blur them to save work. On a weak phone it can cost some speed.", "As the game has them");
        put(m, "CRT filter on the bottom screen", "Draws the same CRT filter look on a game's companion screen on the bottom screen too, live. Android 13 and later; not on the companion beside the game.", "Off");
        put(m, "Dynamic resolution", "Lets a game draw smaller while a scene is heavy, so its frame rate holds.", "40%");
        put(m, "Frame rate cap", "The highest frame rate games run at. A lower cap saves battery and keeps the device cooler.", "60 fps");
        put(m, "Frame generation", "Draws frames between the game's own, for smoother motion with a little more input delay. Uses your Lossless.dll if you have one, else the built-in engine.", "Off");
        put(m, "Light mode for entry-level phones", "For entry-level phones: games start at a lower resolution scale (0.75x, or 0.5x on the lowest-end GPUs), with RAM saver and the Heat guard on. Automatic turns it on by this phone's GPU and memory. Only the defaults change: what you pick for a game still wins.", "Automatic");   // 3DECKER-NX (LightMode)
        put(m, "When the phone gets hot", "What a game does shortly before the phone slows down: nothing, a lower resolution (about 720p, enlarged), or the same resolution at 30 fps where that is not slow motion. It goes back once the phone has cooled, and your saved settings are not changed. A game can have its own, also while you play. While it is on, the Heat guard and Smart performance take no steps.", "Change nothing");   // 3DECKER-NX (HeatMode)
        put(m, "Heat guard", "When the phone gets hot, the resolution scale goes down a step at a time while the game plays (never below 0.5x), and back up once it has cooled down. Your saved setting is not changed.", "Off, on in Light mode");   // 3DECKER-NX (ThermalGuard)
        put(m, "Automatic tuning", "Measures the game while you play, tries one change at a time and keeps only what clearly helps on this phone: a lower resolution, the graphics chip's speed left to the phone, or 30 fps where the game keeps its speed (Cooler). It remembers what it found for each game and says what it did in the game's page and the quick menu. Your own settings are not changed and always win.", "Off");   // 3DECKER-NX (AutoAdjust)
        put(m, "Smart performance", "Before the phone gets hot, the load goes down one step at a time while the game plays (frame generation, the GPU clock, the resolution, then a 40 fps cap where the game allows it), and comes back once it has cooled down. Your settings are not changed. The easing works only on phones that report their temperature forecast. From the next start the screen also drops to 60 Hz while a game holds a steady 60 or 30 fps, and with GPU clock on Auto the clock follows each frame.", "Off");   // 3DECKER-NX (AutoTune)
        put(m, "Processor cores", "Where the game's busiest threads run. Auto: Android decides. Saver: the fastest cores rest, which can use less battery. Performance (the old Use fast cores): off the small cores, and a little warmer. On a chip with only two kinds of core, Saver does as Auto.", "Auto");   // 3DECKER-NX
        put(m, "Overlay", "Shows the frame rate and other values over the game. Tap the row to pick what it shows.", "On");
        // Controls
        put(m, "Controllers", "Each player and the controller on it: its button mapping, the set-up, sticks and rumble. Kept for each controller.", null);
        put(m, "On-screen controller", "The touch controls over the game: their layout, when they show, their size and opacity, and vibration.", null);
        put(m, "Controller: in-game panel", "How a controller opens the in-game menus: pressed, the game menu; held, the quick menu. By touch, swipe in from the left edge for the game menu or from the right edge for the quick menu.", "Home, or hold − and +");
        put(m, "Quick menu button", "A button of your own that opens the quick menu in a game at once. Home (on the AYN Thor: Back) still opens the game menu, and held the quick menu.", "Not set");
        // Screens
        put(m, "Bottom screen", "On a device with a second screen: the game you are on, with Play and its page, while you are in the app. Off leaves that screen to Android.", "On");
        put(m, "Games without a companion", "What the second screen shows while you play a game that has no companion: Android's own screen, the game's live stats, or its cover. The stats page's gear picks what it shows and its OLED guards.", "Stats");
        put(m, "Swap screens", "Starts games on the other screen and the companion on this one, for a clip-on top screen. From the next game start.", "Off");
        put(m, "Match main screen brightness", "While a companion shows, its screen follows the brightness of the main screen. Off leaves each screen's brightness to Android, so the second screen keeps its own. From the next game start.", "Off");
        put(m, "Rest the second screen", "While you play, a companion or the game's cover on the second screen goes black once nothing on it has changed or been touched for 5 minutes, and a page that moves with the game dims after 15 minutes without a touch. The first tap only brings the page back. A picture that stays still for hours can mark an OLED screen. From the next game start.", "On");   // 3DECKER-NX (GuardCover)
        put(m, "Smoother second screen", "A companion's page moves at up to 60 frames a second instead of 30. Only companions made for 60 look different; the others stay the same. It gives the phone more work, so a heavy game can run slower. From the next game start.", "Off");   // 3DECKER-NX (PagePace)
        put(m, "Wii U GamePad on the second screen", "In Wii U games, the GamePad's picture goes to the device's second screen, and touching it touches the GamePad. Replace TV with PAD, in the game's menu, swaps the two screens. With a TV connected and Play on the TV, the TV shows the game and the device the GamePad. The game draws two pictures, so it can run slower and warmer. From the next game start. Still being tested.", "Off");   // 3DECKER-NX (WiiUPad)
        put(m, "Dual-screen companions", "Dual-screen companions are pages made for one game that show while you play, like its map, items or stats: on a second screen, beside the game or from the in-game menu. Install, update or remove them here, also from a .dsmod.zip file without the internet.", null);
        put(m, "Companion beside the game", "On a device with one screen, while a controller is connected, the game and its companion share the screen: the game at the left or on top, the companion beside it. Arrange screens in the in-game menu moves and resizes them. Without a controller the touch controls need the whole screen, so the game keeps it.", "On");
        put(m, "Companion on a TV", "While you play on this device, a TV or monitor connected by cable or wireless shows the game's companion. With Play on the TV the game goes to the TV, and its companion stays on this device.", "Off");
        put(m, "The screen on the cable is a TV", "For a TV or monitor that the app takes for a second screen of the device. Leave it off with a clip-on screen.", "Off");
        put(m, "TV and monitors", "What a connected TV or monitor shows. System leaves it to Android and the device, as for any app. Play on the TV starts a game full screen there, and the screen it left goes black.", "System");
        put(m, "Screen rotation", "Whether a game keeps the screen in landscape (either side, or one fixed side), or turns with the phone.", "Landscape");
        put(m, "Keep the screen on while preparing", "Keeps the screen on while Home shows a game being prepared. Some phones stop a job once the screen goes off.", "On");
        // Users
        put(m, "Users", "The console's users, each with saves of their own, and the one games start with.", "Player");
        put(m, "Miis", "Make Miis of your own. Games that ask for a Mii list them as the console's.", null);
        put(m, "amiibo", "Lets games find your amiibo on 3decker-NX's own stand, no figure or keys needed. Off, a game finds no amiibo, as before. A game's own amiibo switch in its Game options comes first. From the next start.", "Off");
        put(m, "amiibo pictures", "Turning this on downloads each amiibo's picture from AmiiboAPI on GitHub (raw.githubusercontent.com) when a page shows it, while amiibo is on, and keeps it on this device. Off, the app downloads nothing for amiibo and shows its own card.", "Off");
        // App
        put(m, "Home view", "How Home shows your games: Grid, Row, Compact, Carousel or Covers. The View button on Home switches it too; hold it to choose.", "Grid");
        put(m, "Haptics", "The app's touch feedback. System follows Android's setting, Off turns the app's own feedback off.", "System");
        put(m, "Theme", "How the app looks: its background and its colours, on both screens. Games never change.", "Classic");
        put(m, "Seasonal decoration", "Snow and lights on Home from December 1 to January 6, fireworks and a countdown to the new year from December 31 to January 2, and the logo dressed for the season. Never during a game. Automatic stays still in battery saver, Always on moves then too.", "Automatic");   // 3DECKER-NX (Seasonal)
        put(m, "Seasonal icon", "The phone's icon for the app wears a Santa hat at Christmas and a party hat at New Year. It changes when you leave the app, never during a game. Some launchers take the icon off the home screen when it changes: add it again from the app list, or turn this off.", "On");
        put(m, "Living circuits", "Pulses of light run along the 3decker theme's grid, as current through a circuit board. They rest when you stop touching the screen and never run during a game.", "Off");   // 3DECKER-NX
        put(m, "Motion", "The app's animations and the moving backgrounds. System follows Android's setting, Reduced keeps fades and progress only.", "System");
        put(m, "Sounds", "Soft sounds for each step, choice and Play, in the app and in the in-game menus. Silent when Android's touch sounds are off or the phone is on silent.", "Off");
        put(m, "Pop-ups", "Short messages over the game and in the app, like when the second screen hides or comes back. Off shows none.", "On");
        put(m, "Place in games", "Where pop-ups show in a game. At the top they come down from the top edge, at the bottom left and right they slide in from that side. Short ones stack away from the edge, the newest nearest it; a longer one shows alone. In the app they always show at the top center, joined into one.", "Top center");
        put(m, "Pop-up time", "How long a pop-up stays before it goes. A warning stays half as long again. With TalkBack on, as long as Android's accessibility timeout asks.", "3 seconds");
        put(m, "Pop-up size", "The size of a pop-up's text, and with it the pop-up.", "Normal");
        put(m, "Pop-ups at once", "How many pop-ups show at the same time. The others wait their turn.", "Up to four");
        put(m, "Pop-up sound", "The menus' soft open sound when a pop-up comes. Only while Sounds is on.", "On");
        put(m, "Mods tab", "The quick menu's Cheats and Mods tabs: the game's cheats and mods while it runs, each tab when the game has some. A game's own Mods & Cheats page can hide them for that game.", "On");
        put(m, "App update", "A newer version of the app: what it brings, the download and the installation. Games, builds, saves, mods and settings stay.", null);
        put(m, "Check for updates", "Looks for a newer version of the app on GitHub.", null);
        put(m, "Beta updates", "A new version is a pre-release on GitHub for about a day before it becomes a full release. On, the app offers it already then, marked as a beta. Off, only full releases, and a beta on offer goes at once. A beta you have installed stays until the next update.", null);
        put(m, "Automatic save backups", "After each session, a copy of the game's save goes to the save-backups folder if the save changed. The last 5 automatic copies stay, your own backups are never touched, and Restore saves lists them. A sync app (Syncthing, a cloud folder app) can copy that folder off the phone. Without file access the copies stay inside the app, and uninstalling it can delete them.", "On");   // 3DECKER-NX
        put(m, "Achievements (RetroAchievements)", "GameCube and Wii games can earn RetroAchievements: this opens Dolphin's page to turn them on and log in with your retroachievements.org account. Dolphin keeps only your name and a token, never the password. 3DS games have none yet.", null);   // 3DECKER-NX
        put(m, "Samsung tips", "How Samsung's Game Launcher and Game Booster can help instead of slowing games down, and Pause USB PD charging for playing on the charger.", null);   // 3DECKER-NX
        put(m, "Tutorial with pictures", "Opens in your browser a tutorial with pictures of the app: which APK you need, keys and firmware, adding games, preparing, playing and GPU drivers. It needs a connection.", null);   // 3DECKER-NX (TutorialTip)
        put(m, "Getting started", "Shows again the four first steps: keys and firmware (only for Switch games), your games folder, preparing each Switch game once, and playing. Each step says Done once it is. It also has Show the Home tour, the bubbles that say what each part of Home does.", null);
        put(m, "A game fails or runs slow", "Pick the game, say what happens and send it: the same report as on the game's page, with its log when there is one.", null);   // 3DECKER-NX (AllGamesActivity.reportPick)
        put(m, "I come from Peanuts", "How to bring your games, packs and saves from Peanuts Native, step by step, without preparing every game again.", null);   // 3DECKER-NX (GettingStarted)
        put(m, "Files each console reads", "Which files each console takes, from NES to Switch 2, and how a 3DS .cia is installed before it shows in the list.", null);   // 3DECKER-NX
        put(m, "Check my game files", "Reads a piece of each game file in your folders and lists the ones damaged while copying (a text-mode copy, a wrong header), with what to do.", null);   // 3DECKER-NX
        put(m, "Does my game work?", "Every game with a profile, Switch 1 and Switch 2, with the versions it is made for, how well we tested it and what players report. Search by name or title ID before you get a game. See it on the web opens the game compatibility table, with the GPUs each game works on.", null);   // 3DECKER-NX
        put(m, "Request a game", "Ask for a game to be added: opens the Ideas page of the app's GitHub Discussions.", null);   // 3DECKER-NX
        put(m, "Ask the developer", "Send the developer a question about the app, with no account: pick its topic and, if you want, attach the newest log. When the developer answers, the answer shows in a pop-up when you open the app, and you can reply there. Your phone's model and GPU go with it, and questions are public on GitHub.", null);   // 3DECKER-NX (AskDevForm)
        put(m, "Report from another emulator", "Tell the developer how a game ran in another emulator, with its log and up to 3 pictures. It helps add or fix the game here. The logs are cleaned of folders, file names and keys first, and reports are public on GitHub.", null);   // 3DECKER-NX (OtherEmuReport)
        put(m, "Give us your opinion", "How the app is going for you, from 1 to 5 stars, with a comment if you like and no account. The app also asks once a week at most, unless you tap Don't ask again. Opinions are public on GitHub.", null);   // 3DECKER-NX (OpinionForm)
        put(m, "Survey about the app", "What you like most and least of the app: its menus, mods, chat, support and more, in less than a minute and with no account. The app offers it by itself once, and once more a week later if you tap Not now. Answers are public on GitHub.", null);   // 3DECKER-NX (OpinionForm)
        put(m, "Answers from the team", "What the 3decker-NX team wrote to you about a comment you sent with your stars or with your thank-you. Only you see it. The row shows once there is an answer.", null);   // 3DECKER-NX (TeamReplies)
        put(m, "Share 3decker-NX", "Pass the app's link to a friend with any app on your phone, copy it, or show it as a QR code. The page it opens helps pick the right version. Only the number of times the link is shared and opened is counted, not who does it.", null);   // 3DECKER-NX (ShareApp)
        put(m, "Suggest an improvement", "Send the developer an idea for the app: a new option, a change or a fix, with no account. Your phone's model and GPU go with it, and ideas are public on GitHub.", null);   // 3DECKER-NX (SuggestIdea)
        put(m, "Help chat", "Type or tap how to do something and get a short answer in the app's language, with a button that opens the setting. It works without internet, and what you type is not sent or kept. The help page on the web is there too.", null);   // 3DECKER-NX (HelpAsk)
        put(m, "Changelog", "What the version of the app you have brought. It comes from the app's releases on GitHub once and is kept, so it shows without internet after that.", null);
        put(m, "Build kits", "A game's build kit holds its shader list and fixes. Allow unsigned build kits, off unless you turn it on, takes kit files from someone else or made by you, each only after you say yes to it; the project has not checked them.", null);
        put(m, "Mod kits", "A mod kit converts a whole mod, such as CTGP Deluxe, for your version of the game. The app brings mod kits. With downloads on, it looks for newer ones in its releases on GitHub, and an installed mod changes only when you update it in the game's Mods & Cheats.", "Off");
        put(m, "Smooth Experience", "A game starts and plays without technical details: the 3decker-NX logo and the game's cover instead of log lines, and no notices about graphics work over the game. The parts show under it while it is on. The logs keep every detail. Testers who want more detail use Developer › Developer view.", "On");
        put(m, "App language", "The language of the app's own pages: Automatic follows the phone, Español shows them in Spanish. Games keep their Console language.", "Automatic");   // 3DECKER-NX
        put(m, "All consoles on Home", "On, Home shows the game you played last on any console, a carousel of the consoles and the games of the one you choose. Off, Home shows only your Switch 1 games, and the other consoles are behind the Consoles button.", "On");
        put(m, "Consoles to show", "A switch for each console. One you turn off leaves Home and All consoles; its games, saves and settings stay. If you add a game to it, it shows again.", "All of them");
        put(m, "Installed consoles", "Add the ones you want, and free the space of those you do not use. Your saves and your games always stay.", null);   // 3DECKER-NX: an app built in pieces only
        put(m, "Open on All consoles", "On, the app's icon opens Consoles › All consoles, the games of every console on one page, instead of Home. Back goes to Home. The page has the same switch.", "Off");
        put(m, "Start screen", "Part of Smooth Experience: the game's cover and the 3decker-NX logo instead of log lines, until the game shows.", "On");
        put(m, "Preparing graphics notice", "Part of Smooth Experience: no notice while a game makes graphics in the background. On a first run parts of the picture may be missing for a moment.", "On");
        put(m, "Graphics driver notice", "Part of Smooth Experience: no notice when the graphics driver left out parts of the picture.", "On");
        put(m, "Play with other apps' sound", "Off, starting a game pauses music or a video, as most games do. On, they keep playing beside the game, a video in picture-in-picture too, and a phone call still pauses the game's sound. From the next game start.", "Off");
        // Help
        put(m, "Readiness check", "Checks whether this device can run your games: Android, memory, file access, the GPU and its driver, and each game's needs.", null);
        put(m, "Graphics self-test", "Draws a test picture for a few seconds, with no game, and says whether the GPU and its driver passed.", null);
        put(m, "Questions and answers", "Answers to common questions, and what to try when something fails. Opens the browser.", null);
        put(m, "Share log", "Sends the newest log of a game run or of a build, for a bug report.", null);
        // Developer
        put(m, "Advanced", "Every switch the app's host offers, by area, with a search. Each starts at Auto, which writes nothing.", "Auto");
        put(m, "Preview season", "Shows Christmas's or New Year's decoration on any day, to try it. Auto follows the phone's date.", "Auto");   // 3DECKER-NX (Seasonal)
        put(m, "Tester settings", "Shows the rows made for testing in a game's settings: advanced resolution, Upscaler and Dynamic resolution. Developer view is a different switch: it shows technical messages.", "Off");
        put(m, "ADB control (debug)", "Lets adb commands add games, start Prepare and install GPU drivers. Turn it on only while you use adb.", "Off");
        put(m, "Developer view", "Shows the messages only testers need, such as an unknown switch or an ignored adb command, and the in-game menu's tool words. Off, those messages go to the log only and the in-game menu says it in plain words. On for an app installed before this version, off for a new one. The start screen and the notices over a game are Smooth Experience's, in App › Extras.", null);
        ALL = Collections.unmodifiableMap(m);
    }

    /** The row's help, null for a row this table does not know */
    public static Help of(String title) { return title == null ? null : ALL.get(title); }

    /** Every title with help, for the test */
    static java.util.Set<String> titles() { return ALL.keySet(); }

    /** The line under a row's title on the explanation: its section, and for the game defaults whose a game can override, that they are for every game */
    public static String place(SettingsSections.Section s) {
        if (s == null) return "";
        return s.key.equals("graphics") || s.key.equals("controls") ? s.label + ", for every game" : s.label;
    }
}
