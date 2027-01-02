package dev.peanuts.ui;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.UnaryOperator;

/**
 * 3DECKER-NX: the questions and answers of Settings › Help › Help chat (HelpAsk): what players ask most, each with a short answer and the one place in the app
 * where it is set. One list, made by hand from the guides (peanuts-docs/players) and the settings; nothing is made up when a question is not in it. The
 * translations are rows of the language tables, the other ways to ask are in assets/3decker-nx/help_words.tsv. No internet, nothing kept.
 * An entry's place is a row of Settings (area null: SettingsSections' title), or an area of a game's page with a row of it (GameAreas; row null: the area).
 * Plain Java, no Android: peanuts/tests/test_help_list.py runs HelpListJvmTest on it, which fails for a place that is not there any more.
 */
public final class HelpList {
    private HelpList() {}

    public static final class Entry {
        public final String id, area, row, question, answer;
        Entry(String id, String area, String row, String question, String answer) { this.id = id; this.area = area; this.row = row; this.question = question; this.answer = answer; }
        /** Somewhere to go: false for an answer that only tells */
        public boolean opens() { return area != null || row != null; }
    }

    private static Entry e(String id, String area, String row, String question, String answer) { return new Entry(id, area, row, question, answer); }

    public static final List<Entry> ALL = Collections.unmodifiableList(Arrays.asList(
            e("start", null, "Getting started",
                    "How do I start?",
                    "Add the folder with your games. For Switch games, also add your keys and firmware. Then tap a game, prepare it once if it asks, and play."),
            e("keys", null, "Keys",
                    "How do I add my keys?",
                    "Choose the prod.keys file from your own console. The app brings no keys and cannot give you any. Yours stay on your phone."),
            e("firmware", null, "Firmware",
                    "How do I add the firmware?",
                    "Choose your own console's firmware, as a folder or a .zip. Games take their fonts and Mii parts from it. Use the same version as your keys."),
            e("where", null, null,
                    "Where do I get games?",
                    "The app brings no games, keys or BIOS, and we cannot tell you where to find them. It plays the copies you make of your own games."),
            e("add", null, "Add folder",
                    "How do I add my games?",
                    "Put your games in a folder on the phone or the SD card, and add that folder here. You can add several. Everything inside shows on Home."),
            e("missing", null, "Rescan",
                    "Why does my game not show?",
                    "Check that its folder is added, then search again here. Switch files need your keys first, and an update file alone does not show as a game."),
            e("files", null, "Files each console reads",
                    "Which files does each console read?",
                    "Each console takes its own kinds of file, such as NSP or XCI for Switch. This page lists them all, and says how to install a 3DS .cia."),
            e("consoles", null, "Files each console reads",
                    "How do I play other consoles?",
                    "Add the folder with those games. Then tap Consoles on Home and pick the console. Besides Switch there are 3DS, GameCube, Wii, Wii U and older ones."),
            e("switch2", null, "Readiness check",
                    "Can I play Switch 2 games?",
                    "Yes, the ones the app supports. They need the normal edition of the app, a powerful Snapdragon phone and Android 13 or newer. The Legacy and Mali editions do not have them."),
            e("updates", null, "Update and DLC folder",
                    "How do I add an update or DLC?",
                    "Put the update or DLC file in the game's folder, or add its own folder here. Then open the game's page and prepare it. If it was ready already, it offers to take them in."),
            e("prepare", "build", null,
                    "What does Prepare do, and how long does it take?",
                    "A Switch game is prepared once on your phone before the first play. A big game can take a long time. Keep the phone charging and with free space; the page shows the time left."),
            e("stuck", null, "Keep the screen on while preparing",
                    "Preparing is stuck or stops. What do I do?",
                    "The same percentage for a long time is normal in a big game. Keep the phone charging, cool and with the app open. If it stops, the game's page says why and how to go on."),
            e("damaged", null, "Check my game files",
                    "How do I know if my game file is damaged?",
                    "This check reads your game files and lists the ones that were damaged while copying. If yours is there, copy it again, or make a new copy from your console."),
            e("compatible", null, "Does my game work?",
                    "Does my game work here?",
                    "Search it by name in this list. It shows the versions the app is made for and what other players report. A game that is not there has no support yet."),
            e("version", null, "Does my game work?",
                    "What does Wrong version mean?",
                    "The app is made for certain versions of each game. Look up yours in this list and add the update it names to the game's folder. Then prepare it."),
            e("request", null, "Request a game",
                    "Can you add a game?",
                    "Yes, ask for it here. First look in the compatible games list, in case it is there already. We cannot promise a date."),
            e("phone", null, "Readiness check",
                    "Will it run on my phone?",
                    "This check looks at your phone's Android, memory, graphics chip and driver, and says what each game needs. It does not need a game to run."),
            e("edition", null, "Readiness check",
                    "Which edition of the app do I need?",
                    "Normal: Snapdragon phones with Android 13 or newer. Legacy: Snapdragon phones with Android 10 to 12, or with an older chip. Mali: phones with another graphics chip. Each installs over the other and keeps your games."),
            e("appupdate", null, "Check for updates",
                    "How do I update the app?",
                    "Look for a new version here and install it over the one you have. Your games, saves and settings stay. Do not uninstall the app first: that can delete your saves."),
            e("uninstall", null, "Saves of every game",
                    "What do I do before I uninstall or change phones?",
                    "Save a copy first. This makes one .zip with the saves of all your Switch 1 games, in a place you pick. On the new phone, each game's Import save reads that .zip."),
            e("crash", null, "A game fails or runs slow",
                    "A game closes by itself. What can I do?",
                    "Restart the phone, close other apps and try another GPU driver. If it still closes, pick the game here and send the report: it takes the log of what happened with it."),
            e("black", "graphics", "GPU driver",
                    "The screen stays black. What do I do?",
                    "Wait first: a game's first start can take a while. If it stays black, pick another GPU driver for this game. On a Mali phone, use the Mali edition of the app."),
            e("picture", "graphics", "GPU driver",
                    "The picture looks wrong or things are missing. What do I do?",
                    "On the first start, parts of the picture can be missing for a moment. If it stays wrong, try another GPU driver for this game. If nothing helps, report it with a picture of the screen."),
            e("driver", null, "GPU driver",
                    "Which GPU driver should I use?",
                    "Open this row: the app names the driver it advises for your phone. On most Snapdragon phones it is a Turnip driver; on other phones, usually the phone's own. If a game already runs well, keep what you have."),
            e("installdriver", null, "GPU driver",
                    "How do I install or change a GPU driver?",
                    "Open this row and pick one from the list, or add a driver .zip you already have. You can go back to the phone's own driver at any time. A game can also have its own driver on its page."),
            e("notready", null, "Readiness check",
                    "Why does it say Not ready for this game?",
                    "Almost always the GPU driver lacks something the game needs. This check says what is missing. Another driver can fix it, but not on every phone."),
            e("slow", "graphics", "Resolution scale",
                    "The game is slow. How do I make it faster?",
                    "Lower this scale to 0.75x or 0.5x: the picture is softer and the phone works less. Close other apps, and let a hot phone cool down. In the first minutes a game can stutter more."),
            e("stutter", "advanced", "Background pipelines",
                    "Why does the game stutter at first?",
                    "The first time you see a scene, the game makes its graphics for your phone. Each scene is smoother the next time. Leave this switch on: it turns most of those stops into a short pop-in."),
            e("slowmotion", "graphics", "Full game speed",
                    "The game runs in slow motion. Why?",
                    "Many games slow down when the frame rate drops, as on the console. Where this row shows, turn it on and the game keeps its speed. Else make the picture lighter with the resolution scale."),
            e("hot", null, "When the phone gets hot",
                    "My phone gets hot. What can I do?",
                    "Choose here what a game does shortly before the phone slows down: a lower resolution, or 30 fps where the game keeps its speed. A lower frame rate limit and a cooler help too."),
            e("battery", "graphics", "Battery saver",
                    "How do I use less battery?",
                    "Turn this on for the game: it holds the graphics chip back, so the phone stays cooler and lasts longer. It starts with the game's next start. A lower frame rate limit saves battery too."),
            e("memory", "advanced", "Memory",
                    "The phone runs out of memory. What can I do?",
                    "Android closes a game when memory runs out. Close other apps, restart the phone and choose Save memory here. The biggest games may still not fit in a phone with 8 GB or less."),
            e("weak", null, "Light mode for entry-level phones",
                    "My phone is not powerful. Which settings help?",
                    "This mode sets games lighter for entry-level phones: a lower resolution, less memory and care for heat. On Automatic the app turns it on by itself when your phone needs it."),
            e("fps", null, "Frame rate cap",
                    "How do I set 30, 60 or more fps?",
                    "This is the highest frame rate a game may reach. A lower limit saves battery and heat. A higher one only helps if the game and your phone can go that fast."),
            e("framegen", null, "Frame generation",
                    "How do I turn on frame generation?",
                    "It draws extra frames between the game's own, so motion looks smoother. Buttons answer a little later. The game itself does not run faster, so it helps most when it is already steady."),
            e("sharper", null, "Resolution scale",
                    "How do I get a sharper picture?",
                    "Raise this scale above 1x: the picture is sharper and the phone works harder. If the game gets slow or the phone hot, go back to 1x. It starts with the game's next start."),
            e("fill", "graphics", "Display",
                    "How do I fill the screen without black bars?",
                    "The black bars keep the game's own shape. Here you can stretch the picture over the whole screen. Some games also offer to draw for your screen's shape, with nothing stretched."),
            e("docked", null, "Console mode",
                    "How do I switch between docked and handheld?",
                    "Docked draws as on a TV: sharper and heavier. Handheld draws as on the console's own screen: lighter, so it helps a slow or hot phone."),
            e("sound", null, "A game fails or runs slow",
                    "The sound crackles or is missing. What do I do?",
                    "Check the phone's volume first. Sound often breaks up when the game is slow, so try a lower resolution scale. If it goes on, report it here right after it happens, so the log shows it."),
            e("report", null, "A game fails or runs slow",
                    "How do I report a problem?",
                    "Pick the game here, say what happens and send it. You need no account. The log goes with it, without your folders and file names. Reports are public on GitHub."),
            e("log", null, "Share log",
                    "How do I send the log?",
                    "Do it right after the problem, before you start the game again. This shares the newest log with the app you pick. It takes out your folders and file names, but look at it before you post it in public."),
            e("space", null, "Storage",
                    "How do I free up space?",
                    "This page finds leftovers and old files and removes the ones you tick. Saves are never in the list. In the same section, Free up space deletes the original file of a game that is already prepared."),
            e("direct", null, "Load NSP / XCI directly",
                    "Can I play without a second copy of the game?",
                    "Yes, with this on, NSP and XCI files are used as they are, which saves many gigabytes. The original files must then stay where they are. NSZ and XCZ files still need a copy."),
            e("backup", "saves", "Back up saves",
                    "How do I back up my save?",
                    "This copies the save of one game into a backup you can bring back later. The game and its save stay as they are. The app also keeps the last automatic copies after each session, unless you turned that off."),
            e("import", "saves", "Import save",
                    "How do I bring in a save from another app or phone?",
                    "Pick the save as a .zip or a folder. The save you have now is copied first. It must be a save of the same game."),
            e("restore", "saves", "Restore saves",
                    "I lost my save. How do I get it back?",
                    "Look at the backups listed here and pick one by its date. The save you have now is copied first, so you can go back. Without a backup, the app cannot bring a deleted save back."),
            e("savesfolder", null, "Saves folder",
                    "Can I keep my saves in a folder of mine?",
                    "Yes. Pick a folder here and every Switch 1 save is copied there. They then stay when the app is uninstalled, and a sync app can copy them off the phone."),
            e("users", null, "Users",
                    "Can several people have their own save?",
                    "Yes. Add a user for each person here and choose who plays. Each one has their own saves."),
            e("controller", null, "Controllers",
                    "How do I connect a controller?",
                    "Pair it in Android's Bluetooth settings or plug it in by USB, then open a game. Here you see each player's controller and can set its buttons, sticks and vibration."),
            e("buttons", "controls", "Button mapping",
                    "How do I change the buttons?",
                    "Choose here which button of your controller presses which console button, for this game. To change them for all games, open your controller in Settings, Controls."),
            e("touch", null, "On-screen controller",
                    "How do I change the touch buttons on the screen?",
                    "Here you set their size, how much they show, where they are and when they appear. You can also hide them while a controller is connected."),
            e("gyro", "controls", "Motion sensitivity",
                    "How do I aim by moving the phone?",
                    "Games that use motion take it from the phone or from your controller, if it has it. Here you set how far a turn moves the aim. Invert motion, next to it, turns it around."),
            e("rumble", "controls", "Rumble",
                    "How do I turn vibration on or off?",
                    "This switch lets the game shake the controller, or the phone when no controller is connected."),
            e("menu", null, "Controller: in-game panel",
                    "How do I open the menu while I play?",
                    "Press the phone's Back, or swipe in from the side of the screen. With a controller, press Home, or hold − and +. Here you can choose other buttons for it."),
            e("tv", null, "TV and monitors",
                    "How do I play on a TV?",
                    "Connect the TV by cable or wirelessly and choose Play on the TV here. The next game you start shows there in full screen, and the phone's screen goes black."),
            e("companion", null, "Dual-screen companions",
                    "What does the second screen show?",
                    "Some games have a companion page with their map, items or stats. It shows on a second screen, or beside the game while a controller is connected. Install them here."),
            e("rotation", null, "Screen rotation",
                    "How do I stop the screen from turning?",
                    "Here you choose if a game stays in landscape, on one side only, or turns with the phone."),
            e("overlay", null, "Overlay",
                    "How do I show or hide the fps numbers?",
                    "This switch shows or hides the numbers over the game. Tap the row to pick which ones show, their size and where they go."),
            e("mods", "mods", null,
                    "How do I add mods?",
                    "Open the game's Mods & Cheats page and tap Add: you can pick a .zip or a folder, or look for mods for this game. A mod must be made for your version of the game. It works from the next start."),
            e("cheats", "mods", null,
                    "How do I use cheats?",
                    "Open the game's Mods & Cheats page, pick Cheats, and add a cheat file or look for some. They must be for your version of the game. Turn one on and it works at once while you play."),
            e("online", null, null,
                    "Can I play online or with friends?",
                    "Switch games cannot be played over the internet here. Some Switch 1 games can be played together on the same Wi-Fi: those have a tile for it on their page. Everyone needs the same version of the game."),
            e("amiibo", null, "amiibo",
                    "How do I use amiibo?",
                    "Turn this on, and games find your amiibo on the app's own stand. You need no figure. It starts with the game's next start, and a game can have its own switch."),
            e("gamelanguage", "options", "Game language",
                    "How do I change the language of a game?",
                    "Pick a language here; the game uses it from its next start, if it has it. For all games at once, use Console language in Settings, Console."),
            e("applanguage", null, "App language",
                    "How do I change the language of the app?",
                    "Pick it here. Automatic follows your phone. Games keep their own language."),
            e("look", null, "Theme",
                    "How do I change how the app looks?",
                    "Choose the app's background and colours here. Home view, in the same section, changes how your games are laid out. Games never change."),
            e("smooth", null, "Smooth Experience",
                    "How do I hide the technical text and notices?",
                    "Keep this on: a game then starts with its cover instead of lines of text, and without notices about graphics over it. The logs keep every detail."),
            e("peanuts", null, "I come from Peanuts",
                    "I used Peanuts before. Can I bring my games?",
                    "Yes. This guide shows how to bring your games, prepared games and saves, step by step, without preparing everything again."),
            e("ios", null, null,
                    "Is there a version for iPhone or PC?",
                    "No. 3decker-NX is only for Android phones, tablets and handhelds, with 64 bits and Android 10 or newer."),
            e("askdev", null, "Ask the developer",
                    "How do I talk to the developer?",
                    "Write your question here, with no account. The answer shows in the app when you open it. Questions are public on GitHub, so leave out anything private."),
            e("remove", "files", null,
                    "How do I remove a game?",
                    "Open the game's Files page and tap Remove game, at the end. Tick the files you want to delete too; with nothing ticked, no file is deleted, and a game still in your folders can show again. Your saves stay."),
            e("savestates", "advanced", null,
                    "Can I save at any moment with save states?",
                    "Yes, in most Switch 1 games. Turn on Save states on the game's Advanced page; it is experimental. The game menu then has Save states. Keep using the game's own save too.")));

    /** Shown before anything is typed */
    static final String[] FIRST = {"start", "add", "prepare", "driver", "slow", "crash", "backup", "controller"};
    /** The most answers shown */
    static final int MOST = 3;

    public static Entry of(String id) {
        for (Entry x : ALL) if (x.id.equals(id)) return x;
        return null;
    }

    static List<Entry> first() {
        List<Entry> out = new ArrayList<>();
        for (String id : FIRST) out.add(of(id));
        return out;
    }

    /** help_words.tsv: each entry's other ways to ask */
    static Map<String, String> words(String tsv) {
        Map<String, String> out = new HashMap<>();
        for (String l : tsv.split("\r?\n")) {
            int t = l.indexOf('\t');
            if (t > 0 && l.charAt(0) != '#') out.put(l.substring(0, t), l.substring(t + 1));
        }
        return out;
    }

    // ---- Finding ----

    /** Words that say nothing of what is asked */
    private static final Set<String> SMALL = new HashSet<>(Arrays.asList(("a an the i my me you it its is are be do does did to of in on at for from with and or how what why when where which can could should will would this that there "
            + "want need please help have has get make use using not no cant dont turn off enable disable free play hello hi thanks much many cost put too very more game games "
            + "el la los las un una unos unas de del al en y o no que como cuando donde por para con se me mi mis tu te lo le es son esta hay puedo puede hacer hago quiero necesito ayuda ayudame tengo usar uso activar activo desactivar encender apagar gratis jugar favor cuanto cuanta cuesta hola gracias k q si muy mas pongo poner juego juegos "
            + "os as nao um uma do da dos das no na nos nas e eu meu minha meus minhas com quando onde porque isso faco fazer posso pode quero preciso ajuda tenho ativar desativar ligar desligar jogar quanto custa ola obrigado muito mais coloco jogo jogos "
            + "le les des du je mon ma mes ce cette est sont et ou comment pourquoi quand pour dans avec sur pas ne puis peut faire veux besoin aide ai activer utiliser jouer tres plus jeu jeux "
            + "saya di ke dari yang dan atau ini itu apa bagaimana cara mengapa kenapa bisa untuk dengan mau tolong bantuan ada main pakai "
            + "app aplikasi aplicacion").split(" ")));

    /** What is typed or listed, in small words: no capitals, accents or signs */
    private static List<String> tokens(String s, boolean all) {
        List<String> out = new ArrayList<>();
        for (String w : SettingsSearch.plain(s.replace("'", "").replace("\u2019", "")).replaceAll("(\\d)fps\\b", "$1 fps").split("[^\\p{L}\\p{N}.]+")) {
            w = w.replaceAll("^\\.+|\\.+$", "");
            if (!w.isEmpty() && (all || !SMALL.contains(w))) out.add(w);
        }
        return out;
    }

    /** Korean, Thai and Arabic put small parts on a word, and Thai has no spaces: there a listed word is looked for inside what was typed (Korean is taken apart into letters by plain: two syllables are 4 to 6) */
    private static boolean joined(String w) { return w.charAt(0) >= 0x0590; }

    /** What a word of a phrase counts by itself, beside 1 for a word listed alone: "low" says little without "battery" */
    private static final double PART = 0.5;

    private static final class Keys {
        final Map<String, Double> words = new HashMap<>();   // word: its weight
        final List<List<String>> phrases = new ArrayList<>();   // of several words
        final Set<List<String>> asked = new HashSet<>();        // every way to ask, whole
        final Set<List<String>> small = new HashSet<>();        // the ways made of small words only ("Where do I get games?"), with them
        void add(String s, double weight) {
            List<String> t = tokens(s, false);
            for (String w : t) words.merge(w, t.size() == 1 ? weight : Math.min(weight, PART), Math::max);
            if (t.size() > 1) phrases.add(t);
            if (!t.isEmpty()) asked.add(t); else small.add(tokens(s, true));
        }
    }

    /** The list made ready for one language: lang gives a text in it (the English one: the same text) */
    static final class Index {
        private final List<Keys> keys = new ArrayList<>();
        private final Map<String, Integer> in = new HashMap<>();   // word: how many entries have it
        Index(Map<String, String> words, UnaryOperator<String> lang) {
            for (Entry x : ALL) {
                Keys k = new Keys();
                for (String w : words.getOrDefault(x.id, "").split(",")) k.add(w, 1);
                k.add(x.question, PART);
                k.add(lang.apply(x.question), PART);
                if (x.row != null && !shared(x)) { k.add(x.row, PART); k.add(lang.apply(x.row), PART); }
                keys.add(k);
                for (String w : k.words.keySet()) in.merge(w, 1, Integer::sum);
            }
        }
        /** The row of several answers names none of them: "A game fails or runs slow" is no word for a game that closes */
        private static boolean shared(Entry x) {
            for (Entry y : ALL) if (y != x && x.row.equals(y.row)) return true;
            return false;
        }
        /** A word in few entries says more */
        private double rare(String w) { return Math.log(1 + (double) ALL.size() / in.getOrDefault(w, 1)); }
    }

    /** How alike a typed word and a listed one are, 0 to 1: the same, its plural, or (for a word no entry has: not known) its start or a slip of one letter (two in a long word) */
    static double like(String typed, String word, boolean last, boolean known) {
        if (typed.equals(word)) return 1;
        int a = typed.length(), b = word.length();
        if (joined(typed)) return b >= (word.charAt(0) >= 0x1100 && word.charAt(0) < 0x1200 ? 5 : 2) && typed.contains(word) ? 0.9 : a >= 3 && word.startsWith(typed) ? 0.7 : 0;
        if (word.equals(typed + "s") || word.equals(typed + "es") || typed.equals(word + "s") || typed.equals(word + "es")) return 0.95;
        if (known) return 0;   // a listed word means itself: "borro" is not the start of "borroso"
        if (word.startsWith(typed) && (last ? a >= 3 : a >= 4 && 5 * a >= 3 * b)) return 0.8;
        if (b >= 4 && typed.startsWith(word) && a - b <= 3) return 0.8;
        if (a < 5 || b < 4 || Character.isDigit(typed.charAt(0))) return 0;
        int most = Math.min(a, b) >= 8 ? 2 : 1;
        return Math.abs(a - b) <= most && slips(typed, word) <= most ? 0.65 : 0;
    }

    /** Letters added, missing, wrong or two swapped */
    private static int slips(String a, String b) {
        int[][] d = new int[a.length() + 1][b.length() + 1];
        for (int i = 0; i <= a.length(); i++) for (int j = 0; j <= b.length(); j++) {
            if (i == 0 || j == 0) { d[i][j] = i + j; continue; }
            d[i][j] = Math.min(Math.min(d[i - 1][j], d[i][j - 1]) + 1, d[i - 1][j - 1] + (a.charAt(i - 1) == b.charAt(j - 1) ? 0 : 1));
            if (i > 1 && j > 1 && a.charAt(i - 1) == b.charAt(j - 2) && a.charAt(i - 2) == b.charAt(j - 1)) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
        }
        return d[a.length()][b.length()];
    }

    /** The answers that fit what was asked, best first, MOST at most; none when nothing really does: then the app says so */
    static List<Entry> find(Index ix, String asked) { return look(ix, asked, false); }

    /** When find has none: what is nearest, by a word of it; shown as topics, never as the answer. Empty when nothing is near */
    static List<Entry> near(Index ix, String asked) { return look(ix, asked, true); }

    private static List<Entry> small(Index ix, List<String> asked) {
        List<Entry> out = new ArrayList<>();
        if (!asked.isEmpty()) for (int i = 0; i < ALL.size(); i++) if (out.size() < MOST && ix.keys.get(i).small.contains(asked)) out.add(ALL.get(i));
        return out;
    }

    private static List<Entry> look(Index ix, String asked, boolean near) {
        List<String> q = tokens(asked == null ? "" : asked, false);
        if (q.isEmpty()) return small(ix, tokens(asked == null ? "" : asked, true));
        int n = ALL.size();
        double[] got = new double[n], said = new double[n];
        int[] some = new int[n];             // how many typed words it has
        boolean[] sure = new boolean[n];     // one of them is listed alone
        double whole = 0;
        List<List<String>> hit = new ArrayList<>();   // each entry's listed words that were found
        for (int i = 0; i < n; i++) hit.add(new ArrayList<>());
        for (int t = 0; t < q.size(); t++) {
            String w = q.get(t);
            boolean known = ix.in.containsKey(w);
            double most = 0;
            for (int i = 0; i < n; i++) {
                double best = 0, sum = 0, weight = 0;
                int covers = 0;   // the most of a joined word that one listed word covers
                for (Map.Entry<String, Double> k : ix.keys.get(i).words.entrySet()) {
                    double s = like(w, k.getKey(), t == q.size() - 1, known);
                    if (s == 0 || near && (s < 0.8 || Character.isDigit(w.charAt(0)))) continue;
                    double r = ix.rare(k.getKey()), v = s * k.getValue() * r;
                    if (k.getValue() == 1) sure[i] = true;
                    hit.get(i).add(k.getKey());
                    sum += v;
                    covers = Math.max(covers, k.getKey().length());
                    if (v > best) { best = v; weight = r; }
                }
                got[i] += joined(w) ? Math.min(sum, 2 * best) : best;
                if (Character.isDigit(w.charAt(0))) weight *= 0.3;
                if (best > 0) some[i]++;
                said[i] += joined(w) && 3 * covers < w.length() ? weight * 0.3 : weight;   // a small piece of a long word says little
                most = Math.max(most, weight);
            }
            whole += Character.isDigit(w.charAt(0)) ? 0.3 * most : most > 0 ? most : Math.log(1 + n);   // a word no entry knows is part of the question too; a number is mostly of a game's name or a model
        }
        List<Integer> order = new ArrayList<>();
        double[] score = new double[n];
        double top = 0;
        for (int i = 0; i < n; i++) {
            if (got[i] == 0) continue;
            double part = said[i] / whole;
            for (List<String> p : ix.keys.get(i).phrases) if (hit.get(i).containsAll(p)) { got[i] += 1.5; part = Math.max(part, 0.6); sure[i] = true; break; }
            if (ix.keys.get(i).asked.contains(q)) { got[i] += 2.5; sure[i] = true; }   // typed just as it is listed
            if (!near && (part < 0.45 || got[i] < 1 || !sure[i] && (some[i] < 2 || part < 0.6)) || near && part < 0.2) continue;
            score[i] = got[i] * (0.3 + 0.7 * part);
            top = Math.max(top, score[i]);
            order.add(i);
        }
        order.sort((x, y) -> Double.compare(score[y], score[x]));
        List<Entry> out = new ArrayList<>();
        for (int i : order) if (out.size() < MOST && score[i] >= 0.4 * top) out.add(ALL.get(i));
        return out;
    }
}
