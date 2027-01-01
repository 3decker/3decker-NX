package dev.peanuts.ui;

import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;

/** 3DECKER-NX: a table's {} rows and whole English sentences, run by peanuts/tests/test_i18n_sentences.py: args = the history's English texts, the games' names, then each language's table */
public final class LangTextJvmTest {
    private static final Pattern ENGLISH = Pattern.compile("(?:(?<![\\p{L}])[a-z][a-z']+[,.;:]? ){3}[a-z][a-z']+");

    public static void main(String[] a) throws Exception {
        List<String> history = Files.readAllLines(Paths.get(a[0])), names = Files.readAllLines(Paths.get(a[1]));
        for (String n : names) if (Lang.prose(n)) throw new AssertionError("a game's name taken for a sentence: " + n);
        int bad = 0;
        StringBuilder first = new StringBuilder();
        for (int i = 2; i < a.length; i++) {
            Map<String, String> m = table(a[i]);
            for (String h : history) for (String line : Lang.unescape(h).split("\n")) {
                String e = m.containsKey(line) ? null : Lang.pattern(line, m);
                if (e != null && ENGLISH.matcher(e).find() && bad++ < 5) first.append("\n").append(a[i]).append(": ").append(e);
            }
            String said = "Preparing the shaders should no longer close the game with Turnip drivers";
            if (Lang.text(said, m) != null) throw new AssertionError(a[i] + ": " + Lang.text(said, m));
            // Quick update's question (Library.askAppUpdate), whole, with and without its time: no line stays in English
            String keeps = "This does not change the game's version. To add a newer game update, tap Import again on the game's page: it needs your original game file (NSP or XCI) and the update file, both in your folders.";
            for (String time : new String[] {"", "\nHere it takes about 3 to 6 min."}) {
                String q = Lang.text("An app update changed how Pikmin 4 is built. Update makes only what changed and keeps the rest of your build." + time
                        + "\nYour game files and saves stay as they are.\n" + keeps, m);
                if (q == null || !q.contains("Pikmin 4") || !q.endsWith("\n" + m.get(keeps)) || q.contains("Here it") || q.contains("Your game") || q.contains("An app update"))
                    throw new AssertionError(a[i] + ": " + q);
            }
            // BuildReuse.unreadText: a line of its own, in the language also when the lines before it have a sentence the table lacks
            for (String n : new String[] {"One", "2", "1,234"}) {
                String q = Lang.text("Pikmin 4 is ready to play. A sentence of no table is here.\n" + n + " of its game files could not be read while its shaders were collected, so something may be"
                        + " missing from the picture. You can play it. If you notice it, please send a report.", m);
                String last = q == null ? "" : q.substring(q.indexOf('\n') + 1);
                if (last.isEmpty() || last.contains("could not be read") || n.equals("2") && !last.contains("2") || n.equals("1,234") && !last.contains("234")) throw new AssertionError(a[i] + ": " + q);
            }
            // BuildService.shadersLeftOut: both sentences after the first, and the note of a game's console mode
            String left = Lang.text("Pikmin 4 is ready to play. 1,234 of the shaders it makes while it runs were not made in the build, so some effects may not show. Its start was cut short, so some of its shaders"
                    + " may be missing. Tap Prepare again to make the rest.", m);
            if (left == null || !left.contains("Pikmin 4") || !left.contains("234") || left.contains("shaders it makes") || left.contains("cut short")) throw new AssertionError(a[i] + ": " + left);
            // every sentence that may follow it, together, and the stops with Retry after them
            String retry = "Tap Retry. If it stops again, share the build log with a bug report.";
            for (String q : new String[] {"Pikmin 4 is ready to play. It took 11 min 32 s, and 1,234 shaders, 2 parts of the game's code and 5 game files were kept from before. 2 of its 985 shaders could not be made, so some effects may not show. Its build log lists them. The game closes by itself while its shaders are"
                    + " collected, so some may be missing. Preparing it again would end the same way; the next app version tries once more. 3 of its shaders were not found in its game files. If its screen stays"
                    + " black, please send a report.", "Finishing graphics setup stopped with 3 shaders still missing, so some text or graphics may not show. " + retry,
                    "Finishing graphics setup stopped before it got any of the 9 shaders it needs. " + retry,
                    "Installing the dual-screen companion stopped. Pikmin 4 is ready to play without it. Tap Retry to try the companion again.\nHTTP 404"}) {
                String e = Lang.text(q, m);
                if (e == null || java.util.regex.Pattern.compile("\\b(?:shaders (?:could|were|still|it)|stopped|ready|build log|closes|kept|took)\\b").matcher(e).find()) throw new AssertionError(a[i] + ": " + e);
            }
            if (Lang.text("Handheld turns off this game's motion moves.", m) == null) throw new AssertionError(a[i] + ": the console mode's note");
            // ShaderCapture.NOT_OPENED, with a line of BuildReuse's after it
            String o = Lang.text("Pikmin 4 is ready to play. A sentence of no table is here.\nThe app could not open the game for the last step, so some graphics may be missing. You can play it. To complete it, tap"
                    + " Prepare again and keep the app on the screen.\n2 of its game files could not be read while its shaders were collected, so something may be missing from the picture. You can play it. If you notice it, please send a report.", m);
            if (o == null || o.contains("could not") || o.split("\n").length != 3) throw new AssertionError(a[i] + ": " + o);
            library(a[i], m);
            dates(a[i], m);
            lists(a[i], m);
            reasons(a[i], m);
            prepare(a[i], m);
            for (String n : names) {   // a name fits as before
                String e = Lang.text("Preparing " + n, m);
                if (e == null || !e.contains(n)) throw new AssertionError(a[i] + ": Preparing " + n + ": " + e);
            }
        }
        if (bad > 0) throw new AssertionError(bad + " sentences half translated:" + first);
        Map<String, String> m = new HashMap<>();
        m.put("On {}", "Sur {}"); m.put("{} is ready.", "{} est prêt."); m.put("Not installed: {}", "Pas installé : {}"); m.put("{} Nothing was changed.", "{} Rien n'a changé.");
        m.put("Folder: {}\nThe one before ({}) is kept.", "Dossier : {}\nCelui d'avant ({}) est conservé."); m.put("Folder", "Dossier");
        eq(Lang.text("On some phones, importing stopped at once", m), null);
        eq(Lang.text("On Mario Kart 8 Deluxe", m), "Sur Mario Kart 8 Deluxe");
        eq(Lang.text("The file that was picked is ready.", m), null);
        eq(Lang.text("Milk inside a bag of milk and Milk outside a bag of milk is ready.", m), "Milk inside a bag of milk and Milk outside a bag of milk est prêt.");
        // a reason or a sentence of its own stays in English beside the translated one
        eq(Lang.text("Not installed: the connection was closed by the other side", m), "Pas installé : the connection was closed by the other side");
        eq(Lang.text("The file could not be read. Nothing was changed.", m), "The file could not be read. Rien n'a changé.");
        eq(Lang.text("Folder: /a\nThe one before (/b) is kept.", m), "Dossier : /a\nCelui d'avant (/b) est conservé.");
        eq(Lang.text("On Zelda\nmore", m), "Sur Zelda\nmore");
        System.out.println("ok");
    }

    /** The dates the code writes in English take the app's language, alone and inside a line; a name that only looks like one, and every text in English, stay */
    private static void dates(String file, Map<String, String> m) {
        String l = Paths.get(file).getFileName().toString().replace(".tsv", "");
        Lang.dates = "";
        eq(Lang.when("28 Dec 01:37", m), null);
        Lang.dates = l;
        String day = Lang.day(java.time.LocalDate.of(2026, 12, 28), "d MMM", l), year = Lang.day(java.time.LocalDate.of(2025, 8, 3), "d MMM yyyy", l);
        if (day.contains("Dec") || year.contains("Aug") || !day.contains("28") || !year.contains("2025")) throw new AssertionError(file + ": " + day + ", " + year);
        if (l.equals("es") && (!day.startsWith("28 dic") || !Lang.day(java.time.LocalDate.of(2025, 12, 28), "d MMMM yyyy", l).equals("28 de diciembre de 2025"))) throw new AssertionError(day);
        if (l.equals("ko") && (!day.equals("12월 28일") || !Lang.day(java.time.LocalDate.of(2025, 12, 28), "d MMMM yyyy", l).equals("2025년 12월 28일"))) throw new AssertionError(day);
        String[][] all = {{"Log, 28 Dec 01:37", day, "01:37"}, {"28 Dec", day}, {"3 Aug 2025", year}, {"Running now, started on 28 Dec at 09:10", day, "09:10"},
                {"Finished on 3 Aug 2025 at 18:40 after 2 h 5 min", year, "18:40", "2 h 5 min"}, {"Building now, started today at 14:10", "14:10"}, {"Failed yesterday at 21:05", "21:05"}};
        for (String[] x : all) {
            String e = Lang.text(x[0], m);
            if (e == null || e.matches(".*\\b(?:Dec|Aug|today|yesterday|after|on|at|started|now|Finished|Failed)\\b.*")) throw new AssertionError(file + ": " + x[0] + " → " + e);
            for (int i = 1; i < x.length; i++) if (!e.contains(x[i])) throw new AssertionError(file + ": " + x[0] + " → " + e + ", without " + x[i]);
        }
        for (String x : new String[] {"40 Dec", "28 Dec Night", "Track 12 May", "12 Marching"}) eq(Lang.when(x, m), null);
        Lang.dates = "";
    }

    /** Why something was refused, inside the sentence that says so: the reason's own row, several of them, and nothing of it half done; a name stays */
    private static void reasons(String file, Map<String, String> m) {
        Pattern left = Pattern.compile("\\b(?:cannot|button|outside|colour|not|removed|deleted|holds?|its|profile|which|only|update[sd]? the|picked|missing|found|while|finding|screen|selected|the|has|kept|your)\\b");
        for (String s : new String[] {"This layout cannot be used: button a's macro has a pause outside 0 to 2000 ms.", "This layout cannot be used: a colour is not a colour (#12).",
                "Left out, as there is no place for them here: its other profiles (B, C), tap to hold on a, 2 pictures that fill no control.",
                "not removed (a save: /x/y)", "not deleted (holds a save): /x/y",
                "This app version does not include Zelda: its profile has code (patches.py), which comes only with an app update, never with a build kit.",
                "This unsigned build kit was not used: it cannot add 0100F2200C984000: this app cannot read its index row.",
                "Left out, as you chose on the game page: the update the .nup has (v3), 2 of the DLC the .nup has.",
                "Found: Game.nsp", "Found: the base game (Game.nsp), update v3 (Update.nsp), 2 DLC. These files must stay in their folders until the import is done.",
                "Failed while finding the shaders", "Top screen: off while the game is on the TV", "Library, tab, selected",
                "Kept: your dump (/d) and your saves (/s). Saves are never deleted here."}) {
            String e = Lang.text(s, m);
            if (e == null) throw new AssertionError(file + ": in English: " + s);
            java.util.regex.Matcher w = left.matcher(e);
            if (w.find()) throw new AssertionError(file + ": \"" + w.group() + "\" left in: " + e);
        }
        String two = Lang.text("Import again makes the .nup from your game files, and not all of them were found. Missing: the update the .nup has (v3); 2 of the DLC the .nup has (01, 02). Looked in /a, two folders deep,"
                + " and at the files added on the game page. Put the files back, or set their folders in Settings \u203A Library, then tap Import again. Nothing was changed.", m);
        if (two == null || two.contains("the update") || two.contains("of the DLC") || !two.contains("01, 02")) throw new AssertionError(file + ": " + two);
        String name = Lang.text("Goes in: From the Ashes.", m);
        if (name == null || !name.contains("From the Ashes")) throw new AssertionError(file + ": " + name);
    }

    /** The lists the player picks from: their lines are joined from pieces (a backup's date, why it was made, its files, its folder), and no English word stays in them */
    private static void lists(String file, Map<String, String> m) {
        Pattern left = Pattern.compile("\\b(?:automatic|before|restore|start|new|build|files?,|with|the|device|save|saves? |from|last|saved|newest|unavailable|screen|shows|window|about|least|own|places?|[Cc]hanges?|writes|While|hold|data|From|In|your|number)\\b(?!/)");
        for (String s : new String[] {
                "2026-12-31 20:15:09 (automatic, before a restore)\n2 files, 6.1 MB\nfrom saves/0100F2200C984000",
                "Ana's save\n2026-12-31 20:15:09 (automatic, before the first start of a new build)\n12 files, 1.4 MB (with the device save)\nfrom saves/0100F2200C984000",
                "User 12AB34CD\u2026\n1 file, 6.1 MB, last saved 2026-12-30 10:11", "Save\n3 files, 6.1 MB, last saved 2026-12-30 10:11", "Save\n1 file, 812 KB",
                "2026-12-16 16:32 (before a restore) (newest)", "2026-12-16 16:32 (newest)", "90 fps (experimental), this screen shows up to 60 fps", "45 fps, unavailable for this game",
                "Ultra (recommended)\nwindow 1920x1080 \u00b7 3D dynamic, at least about 960x540", "Ultra (the game's own)\nwindow the game's own \u00b7 3D the game's own dynamic resolution",
                "Changes 3 places in the game's code. Off puts the original code back. It is in the game from the next start.", "From Downloaded cheats.", "From Downloaded cheats, your zip. In Items.",
                "While you hold ZL or ZR, it changes the game's data through a chain of pointers. No code is changed.", "Writes one number into the game's data: 999. No code is changed."}) {
            String e = Lang.text(s, m);
            if (e == null) throw new AssertionError(file + ": in English: " + s);
            java.util.regex.Matcher w = left.matcher(file.endsWith("id.tsv") ? e.replace(" file,", "").replace("data game", "").replace("start berikutnya", "") : e);   // Indonesian says "file" too
            if (w.find()) throw new AssertionError(file + ": \"" + w.group() + "\" left in: " + e);
            if (e.split("\n").length != s.split("\n").length || s.contains("0100") && !e.contains("saves/0100F2200C984000") || s.contains("Ana") && !e.contains("Ana")) throw new AssertionError(file + ": " + e);
        }
    }

    /** What GameSheet and Folders fill themselves (Lang.format): a row for each sentence, in every language */
    private static void prepare(String file, Map<String, String> m) {
        for (String s : new String[] {"Found: {}", "Found: {}.", "Goes in: {}.", "Left out: {}.", "None of {}", "None found", "Left out by you", "Built without %,d of its %,d shaders",
                "No DLC was found for this game.", "No DLC goes in, as you chose.", "Add picks a DLC file yourself.", "Choose leaves one out or adds a file.", "Import again takes the DLC found now.",
                "They come with DLC that was not imported: the base game runs, and what the DLC adds is drawn without them.",
                "Version {}, {}, not installed", "Version {}, {}, after the build", "Version {} installed, version {} available", "Version {} installed, version {} after the build",
                "Pick…", "{} (picked)", "{} (picked for the whole collection)", "{} (default: in the app's storage)", "{} (default: in the app's storage).", "{} (default: beside the game)",
                "{} (default: in the app's storage; copied from {}, which is kept as it was).", "{} (default: in the saves folder set in Settings › Library)",
                "Back up saves makes a .zip in a place you pick, so it stays when the app is uninstalled.",
                "Back up saves puts copies in {}, on shared storage: they stay when the app is uninstalled.", "Shader library {}: present.",
                "today at {}", "yesterday at {}", "on {} at {}", "after {}", "since {}", "never", "Last PC: {}, {}", "Last PC: {}, today {}", "TODAY", "YESTERDAY", "{}D AGO"})
            if (m.get(s) == null || m.get(s).equals(s)) throw new AssertionError(file + ": no row for " + s);
        eq(m.get("Built with this app version"), null);
    }

    /** The lines the library and Prepare put together from parts: no English word stays in them, with a note after the first sentence and without */
    private static void library(String file, Map<String, String> m) {
        for (String s : new String[] {
                "Added Zelda.", "Added Zelda. It has no shaders for this app version yet. Build makes them.",
                "Its preparation is up to date.", "Built with 2.0.4.",
                "Built with 2.0.4. This app version makes shaders in a new way, so this game's shaders are made again once, with Rebuild or Update shaders. It plays with the shaders it has until then.",
                "No game matches \u201CZelda\u201D.", "Every game is built and up to date with this app version.", "The build stopped.",
                "The build stopped. Tap Retry to build again.", "The build stopped. Free up some space, then tap Retry.", "The build stopped. Add the DLC on the game page's DLC card.",
                "The build stopped. Open the game page and tap Import again.", "The build stopped. Open the game page to pick the file again.",
                "The build stopped. DLC for this game was found. Tap Import again with DLC to add it.",
                "The build stopped. No update and DLC folder is set. Tap Add a DLC folder, then import the game again.",
                "The build stopped. Details says why. Open the game page to check the files, or dump the game again.",
                "The build stopped. To try it anyway, open the game page and tap Build anyway. Or choose the version it recommends on its Update card.",
                "You paused the build. Tap Resume to go on from where it stopped.",
                "Working. The build goes on if you leave the app.", "Converting the game's code. The build goes on if you leave the app.",
                "Queued, 2 of 5", "2 of 5, about 20 min", "Zelda is in the build queue, 2 of 5.", "Waits, about 20 min", "Waits, about 2 hours 5 minutes", "Ready, in about 20 min",
                "It builds first. It takes about 20 minutes. Build next puts it right after the game that builds now.",
                "It builds after Zelda. It takes about 1 hour 5 minutes. Build next puts it right after the game that builds now.",
                "About 1 hour 5 minutes left", "About 2 hours 5 minutes left",
                "Converting the game's code, 40 % of this step. About 20 minutes left. Before each game the queue waits while the phone is hot, the battery is low or a game runs. It goes on with the screens off.",
                "Zelda builds now.", "Zelda builds now, and 1 game waits.", "Zelda builds now, and 3 games wait.", "3 games wait.",
                "Added: Zelda.\n\nNot prepared yet: Zelda. Tap Prepare on each one's card. They are prepared one at a time.",
                "Not Supported Yet: Zelda. Install a build that includes them (Settings \u203A About lists the games this one has).",
                "No prepared game was found here, and the app cannot prepare this one as it is. Add the game's NSP or XCI file, or its complete dump folder.",
                "This app supports one version of the base game, without an update. Your files hold another version. To try this one anyway, open the game page and tap Build anyway.",
                "This app supports one version of the base game, without an update. Add that version and prepare the game again. The pack is for Zelda (update 65536), a version this app has not been tested with.",
                "This app supports this version of the game: update 65536. Add that version. To try this one anyway, open the game page and tap Build anyway.",
                "This app supports this version of the game: update 65536 / the base game. Add that version and prepare the game again. The pack is for Zelda (the base game), a version this app has not been tested with.",
                "This app supports this version of the game: 1.0.1 / the base game. Add that version, then go to the game's page \u203A Build \u203A Prepare again.",
                "This app supports this version of the game: 1.0.0 / 1.2.1. Add that version, then go to the game's page \u203A Build \u203A Prepare again.",
                "The pack is for 0100, the game .nup holds 0200.", "The pack is for 0100, the game folder holds 0200."}) {
            String e = Lang.text(s, m);
            if (e == null) throw new AssertionError(file + ": in English: " + s);
            java.util.regex.Matcher w = LEFT.matcher(e);
            if (w.find()) throw new AssertionError(file + ": \"" + w.group() + "\" left in: " + e);
            if (s.contains("version of the game: update") && !e.contains(m.get("update {}").replace("{}", "65536"))) throw new AssertionError(file + ": the update is not in this language: " + e);
            if (s.contains("Zelda") && !e.contains("Zelda") || s.contains("2.0.4") && !e.contains("2.0.4") || e.contains("{}")) throw new AssertionError(file + ": " + e);
        }
        if (Lang.text("Working. A sentence nobody put in the table is here.", m) != null) throw new AssertionError(file + ": half translated");
    }

    private static final Pattern LEFT = Pattern.compile("(?<![\\p{L}])(?:the|this|with|about|Tap|Added|Built|Build|builds|build|stopped|waits|Waits|hour|holds|Ready|Queued|of)(?![\\p{L}])");

    private static Map<String, String> table(String file) throws Exception {
        Map<String, String> m = new HashMap<>();
        for (String l : Files.readAllLines(Paths.get(file))) {
            int tab = l.indexOf('\t');
            if (!l.startsWith("#") && tab > 0 && tab < l.length() - 1) m.put(Lang.unescape(l.substring(0, tab)), Lang.unescape(l.substring(tab + 1)));
        }
        return m;
    }

    private static void eq(String is, String want) { if (want == null ? is != null : !want.equals(is)) throw new AssertionError("\"" + is + "\" instead of \"" + want + "\""); }
}
