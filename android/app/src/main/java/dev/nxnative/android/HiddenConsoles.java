package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.widget.LinearLayout;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.SwitchGamesPort;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 3DECKER-NX: Consoles to show (Settings › App and All consoles): a switch for each console. A hidden one has no card on Home, no chip and no games on All consoles
 * and no card in the Consoles sheet; its games, folders, saves and settings stay as they are. All show until the player turns one off; a game added to a hidden
 * console shows it again (ConsoleHide), and the last one that shows cannot be turned off, so Home is never empty.
 */
final class HiddenConsoles {
    private HiddenConsoles() {}

    private static final String KEY = "hidden_consoles";

    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences(GameArt.PREF, Context.MODE_PRIVATE); }

    private static Map<String, Set<String>> all(Context c) { return ConsoleHide.parse(prefs(c).getString(KEY, null)); }

    /** The consoles of this APK, in the player's order */
    static List<String> present(Context c) {
        List<String> out = new ArrayList<>();
        for (String k : AllGamesActivity.consoleOrder(c)) if (AllGamesActivity.has(k)) out.add(k);
        return out;
    }

    /** The hidden ones among them; none when a kept list would hide them all (an APK with fewer consoles) */
    static Set<String> of(Context c) {
        Set<String> h = new java.util.HashSet<>(all(c).keySet());
        return h.containsAll(present(c)) ? new java.util.HashSet<>() : h;
    }

    static boolean hidden(Context c, String console) { return of(c).contains(console); }

    /** This APK has the console and the player shows it */
    static boolean shows(Context c, String console) { return AllGamesActivity.has(console) && !hidden(c, console); }

    /** False: it is the last one that shows, and stays */
    private static synchronized boolean set(Context c, String console, boolean show) {
        Map<String, Set<String>> h = all(c);
        if (show) h.remove(console);
        else if (!ConsoleHide.may(present(c), h.keySet(), console)) return false;
        else h.put(console, null);   // its games: at the next reading
        prefs(c).edit().putString(KEY, ConsoleHide.format(h)).apply();
        return true;
    }

    /** The games were read (any thread): a hidden console with one it did not have shows again. s2 null: not read now; unread: the consoles with a folder that could not be read */
    static synchronized void read(Context c, List<AllGamesActivity.S2Game> s2, List<OtherGames.Game> others, Set<String> unread) {
        Map<String, Set<String>> h = all(c);
        if (h.isEmpty()) return;
        Map<String, List<String>> games = new HashMap<>();
        for (String k : h.keySet()) games.put(k, new ArrayList<>());
        if (SwitchGamesPort.listed()) for (SwitchGamesPort.Entry e : SwitchGamesPort.list()) add(games, AllGamesActivity.SWITCH, e.titleId);
        else games.remove(AllGamesActivity.SWITCH);
        if (s2 != null) for (AllGamesActivity.S2Game g : s2) add(games, AllGamesActivity.SWITCH2, g.titleId);
        else games.remove(AllGamesActivity.SWITCH2);
        if (others != null) for (OtherGames.Game g : others) add(games, g.console, g.path);
        else games.keySet().retainAll(java.util.Arrays.asList(AllGamesActivity.SWITCH, AllGamesActivity.SWITCH2));
        boolean changed = false;
        for (Map.Entry<String, List<String>> e : games.entrySet()) changed |= ConsoleHide.read(h, e.getKey(), e.getValue(), unread == null || !unread.contains(e.getKey()));
        if (changed) prefs(c).edit().putString(KEY, ConsoleHide.format(h)).apply();
    }

    private static void add(Map<String, List<String>> games, String console, String game) { List<String> l = games.get(console); if (l != null) l.add(game); }

    /** The row's line: how many are hidden */
    static String words(Context c) {
        int n = 0;
        Set<String> h = of(c);
        for (String k : present(c)) if (h.contains(k)) n++;
        return n == 0 ? Lang.any(c, "All of them") : n == 1 ? Lang.any(c, "1 hidden") : Lang.format(c, "{} hidden", n);
    }

    /** The switches; done runs when the sheet closes */
    static void sheet(Activity a, Runnable done) {
        LinearLayout box = new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        box.addView(Ui.small(a, Lang.any(a, "Turn off the consoles you do not use: they leave Home and All consoles. Nothing is deleted. If you add a game to a hidden console, it shows again.")));
        for (String k : present(a)) {
            String name = AllGamesActivity.consoleLabel(k);
            box.addView(new Ui.Setting(a, "🎮", name, null).toggle(a, !hidden(a, k), (b, on) -> {
                if (set(a, k, on)) return;
                b.setChecked(true);
                dev.peanuts.ui.Toasts.makeText(a, Lang.any(a, "One console has to stay on."), android.widget.Toast.LENGTH_SHORT).show();
            }).view);
        }
        if (X360.built() && !X360.present()) box.addView(new Ui.Setting(a, "🎮", "Xbox 360", v -> X360.notHere(a)).note(Lang.any(a, "Not for this phone")).chevron(a).view);
        if (BuildConfig.NX_TEST) box.addView(new Ui.Setting(a, "🧩", "Piezas (prueba)", v -> a.startActivity(new android.content.Intent(a, PiecesTestActivity.class))).chevron(a).view);   // in the test app only
        dev.peanuts.ui.Sheet s = new dev.peanuts.ui.Sheet(a).setTitle(Lang.any(a, "Consoles to show")).setView(box).setPositiveButton(Lang.any(a, "Done"), null);
        s.setOnDismissListener(d -> done.run());
        s.show();
    }
}
