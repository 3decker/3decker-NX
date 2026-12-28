package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;

import org.json.JSONObject;

import java.io.File;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Map;

/**
 * 3DECKER-NX: the game page's "It works for others" card: how many players with this GPU, or with one alike, said the game runs well, with which driver and settings,
 * and one button to play it the same way. For someone who does not know what a driver is: the button does all of it, and Go back undoes it. The same advice stands
 * before a problem report (hint). The file is works.json (tools/compat/works_for.py): a copy in the APK, and a newer one from the reports repository, looked for
 * once a day at most. Nothing is sent from here.
 */
final class WorksFor {
    private WorksFor() {}

    static final String ASSET = "3decker-nx/works.json", URL = "https://raw.githubusercontent.com/" + Feedback.REPO + "/main/works.json", BACK = "works_back", SYSTEM = "System driver";
    private static final long FRESH_MS = 24L * 3600 * 1000;
    private static final int MOST = 8 << 20;
    private static volatile boolean fetching;
    private static JSONObject kept;
    private static long keptAt = -1;

    /** What the players of one group say of a game */
    static final class Pick {
        String gpu, driver, app; boolean alike;   // alike: a group of similar GPUs, not this one
        int players, bad, fps; double stars; Map<String, Object> values = Collections.emptyMap();
    }

    private static String t(Context c, String en) { return dev.peanuts.ui.Lang.any(c, en); }
    private static File file(Context c) { return new File(c.getFilesDir(), "works.json"); }

    /** The newer of the APK's list and the fetched one; an empty object when neither reads */
    private static synchronized JSONObject games(Context c) {
        File f = file(c);
        if (!fetching && (!f.isFile() || System.currentTimeMillis() - f.lastModified() > FRESH_MS)) refresh(c.getApplicationContext());
        long at = f.isFile() ? f.length() : 0;
        if (kept != null && keptAt == at) return kept;
        JSONObject best = null;
        try (InputStream in = c.getAssets().open(ASSET)) { best = read(all(in)); } catch (Exception e) { /* the fetched one */ }
        try {
            JSONObject o = f.isFile() && f.length() <= MOST ? read(java.nio.file.Files.readAllBytes(f.toPath())) : null;
            if (o != null && (best == null || o.optString("made").compareTo(best.optString("made")) > 0)) best = o;
        } catch (Exception e) { /* the APK's */ }
        JSONObject g = best == null ? null : best.optJSONObject("games");
        keptAt = at;
        return kept = g == null ? new JSONObject() : g;
    }

    private static JSONObject read(byte[] b) throws org.json.JSONException {
        JSONObject o = new JSONObject(new String(b, StandardCharsets.UTF_8));
        return o.optInt("format") == 1 && o.optJSONObject("games") != null ? o : null;
    }

    private static byte[] all(InputStream in) throws java.io.IOException {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        for (int r; (r = in.read(buf)) > 0; ) { out.write(buf, 0, r); if (out.size() > MOST) throw new java.io.IOException("too long"); }
        return out.toByteArray();
    }

    private static void refresh(Context c) {
        fetching = true;
        new Thread(() -> {
            File f = file(c);
            try {
                java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
                h.setConnectTimeout(10_000); h.setReadTimeout(20_000);
                h.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
                byte[] b;
                try (InputStream in = h.getInputStream()) { b = all(in); } finally { h.disconnect(); }
                if (read(b) == null) throw new java.io.IOException("not the list");   // only a whole, valid file replaces the copy
                File tmp = new File(f.getPath() + ".tmp");
                java.nio.file.Files.write(tmp.toPath(), b);
                if (!tmp.renameTo(f)) tmp.delete();
            } catch (Exception e) {   // tried: not again for a day
                try { if (!f.isFile()) java.nio.file.Files.write(f.toPath(), new byte[0]); f.setLastModified(System.currentTimeMillis()); } catch (Exception x) { /* next time */ }
            } finally { fetching = false; }
        }, "works-for").start();
    }

    /** Two or more players with this GPU who agree on a driver, else phones alike, else whoever there is with this GPU; null: nobody yet, or the GPU is not known */
    static Pick pick(Context c, String titleId) {
        String gpu = GpuGl.name();
        if (gpu == null || titleId == null) return null;
        JSONObject g = games(c).optJSONObject(titleId.toUpperCase(java.util.Locale.ROOT));
        if (g == null) return null;
        String mine = CompatList.gpuName(gpu), fam = WorksMatch.family(mine);
        JSONObject own = g.optJSONObject(mine), alike = fam.isEmpty() ? null : g.optJSONObject(fam);
        boolean useOwn = own != null && (alike == null || own.optInt("n") >= 2 && (own.has("driver") || !alike.has("driver")));
        JSONObject o = useOwn ? own : alike;
        if (o == null || o.optInt("n") < 1) return null;
        Pick p = new Pick();
        p.gpu = useOwn ? mine : fam; p.alike = !useOwn;
        p.players = o.optInt("n"); p.bad = o.optInt("bad"); p.fps = o.optInt("fps"); p.stars = o.optDouble("stars", 0); p.app = o.optString("app");
        p.driver = o.optString("driver", "");
        SettingsCode.Parsed s = SettingsCode.decode(o.optString("code", null));
        if (s != null && s.titleId.equalsIgnoreCase(titleId)) p.values = s.values;
        return p;
    }

    /** The installed driver of that name (SYSTEM for the phone's own); null when it is not installed or none is named */
    private static String installed(Context c, Pick p) {
        if (p.driver.isEmpty()) return null;
        if (p.driver.equals(SYSTEM)) return GpuDriver.SYSTEM;
        for (GpuDriver.Info i : GpuDriver.installed(c)) if (WorksMatch.sameDriver(i.label(), p.driver)) return i.dir.getName();
        return null;
    }
    private static boolean driverSet(Context c, String id, Pick p) {
        if (p.driver.isEmpty()) return true;
        GpuDriver.Info i = GpuDriver.selected(c, id);
        return i == null ? p.driver.equals(SYSTEM) : WorksMatch.sameDriver(i.label(), p.driver);
    }
    private static boolean settingsSet(Context c, String id, Pick p) {
        SettingsCode.Parsed own = SettingsCode.decode(Prefs.settingsCode(c, id));
        return p.values.equals(own == null ? Collections.emptyMap() : own.values);
    }

    /** Puts the players' driver (only an installed one) and settings in, and keeps the game's own from before for Go back */
    private static void use(Context c, String id, Pick p) {
        String own = Prefs.settingsCode(c, id), drv = GpuDriver.choice(c, id), key = Prefs.gameKey(BACK, id), want = installed(c, p);
        if (Prefs.of(c).getString(key, null) == null) Prefs.of(c).edit().putString(key, (own == null ? "" : own) + "\n" + (drv == null ? "" : drv)).commit();
        if (want != null && !driverSet(c, id, p)) GpuDriver.choice(c, id, want);
        CommunitySettings.apply(Prefs.of(c), new SettingsCode.Parsed(id, p.values), Prefs.limited(id));
    }
    private static void back(Context c, String id) {
        String key = Prefs.gameKey(BACK, id), s = Prefs.of(c).getString(key, null);
        if (s == null) return;
        String[] was = s.split("\n", -1);
        SettingsCode.Parsed own = SettingsCode.decode(was[0]);
        CommunitySettings.apply(Prefs.of(c), own == null ? new SettingsCode.Parsed(id, Collections.emptyMap()) : own, Prefs.limited(id));
        GpuDriver.choice(c, id, was.length < 2 || was[1].isEmpty() ? null : was[1]);
        Prefs.of(c).edit().remove(key).commit();
    }

    /** "7 players with a phone like yours (Adreno 725-750) say it runs well: ★4.7, about 58 fps." */
    private static String who(Context c, Pick p) {
        String en = p.players == 1 ? "One player with your {gpu} says it runs well" : p.alike ? "{n} players with a phone like yours ({gpu}) say it runs well" : "{n} players with your {gpu} say it runs well";
        String s = t(c, en).replace("{n}", String.valueOf(p.players)).replace("{gpu}", p.gpu) + String.format(java.util.Locale.ROOT, " · ★%.1f", p.stars);
        if (p.fps > 0) s += " · " + t(c, "about {} fps").replace("{}", String.valueOf(p.fps));
        return s;
    }
    /** "Turnip T31v2 · Handheld mode · 30 fps cap", in plain words; the settings with no plain name are counted */
    private static String how(Context c, Pick p) {
        java.util.List<String> l = new java.util.ArrayList<>();
        if (!p.driver.isEmpty()) l.add(p.driver.equals(SYSTEM) ? t(c, "the phone's own driver") : p.driver);
        else if (p.players > 1) l.add(t(c, "different drivers"));
        int more = 0;
        for (Map.Entry<String, Object> e : p.values.entrySet()) {
            String k = e.getKey();
            int v = e.getValue() instanceof Integer ? (Integer) e.getValue() : Integer.MIN_VALUE;
            if (k.equals("console_mode") && (v == 0 || v == 1)) l.add(t(c, v == 1 ? "Handheld mode" : "TV mode"));
            else if (k.equals("res_scale") && v > 0) l.add(t(c, "resolution {}").replace("{}", (v % 4 == 0 ? String.valueOf(v / 4) : String.valueOf(v / 4f)) + "x"));
            else if (k.equals("fps_cap") && v > 0) l.add(t(c, "limit of {} fps").replace("{}", String.valueOf(v)));
            else more++;
        }
        if (more > 0) l.add(more == 1 ? t(c, "1 more setting") : t(c, "{} more settings").replace("{}", String.valueOf(more)));
        if (p.values.isEmpty()) l.add(t(c, "the recommended settings"));
        return t(c, "They play with:") + " " + String.join(" · ", l);
    }

    /** The card of the game page; null for a GPU not known yet */
    static View card(MainActivity a, Game g, Runnable again) {
        if (GpuGl.name() == null || Profile.of(g.titleId) == null) return null;
        String id = g.titleId;
        Pick p = pick(a, id);
        boolean canBack = Prefs.of(a).getString(Prefs.gameKey(BACK, id), null) != null;
        LinearLayout card = Ui.card(a);
        card.setPadding(Ui.dp(a, 14), Ui.dp(a, 12), Ui.dp(a, 14), Ui.dp(a, 12));
        if (p == null) {
            card.addView(Ui.small(a, t(a, "Nobody with a phone like yours has said yet how this game runs. If it runs well for you, report it: that helps the next player.")));
        } else {
            card.addView(Ui.text(a, t(a, "It works for others"), 15, R.color.bn_text, 700));
            Ui.add(card, Ui.body(a, who(a, p)), 8).setTextSize(14);
            Ui.add(card, Ui.small(a, how(a, p)), 6);
            if (p.bad > 0) Ui.add(card, Ui.small(a, p.bad == 1 ? t(a, "Another player had a problem with it.") : t(a, "{} others had problems with it.").replace("{}", String.valueOf(p.bad))), 4);
            boolean drv = driverSet(a, id, p), set = settingsSet(a, id, p);
            if (drv && set) Ui.add(card, dev.peanuts.ui.PUi.status(a, t(a, "You already play like this"), R.color.bn_leaf), 8);
            else if (drv || installed(a, p) != null) {
                Ui.add(card, Ui.button(a, t(a, "Play like them"), Ui.Kind.TONAL, v -> { Prefs.capModel(a); use(a, id, p); again.run(); }), 10);
                Ui.add(card, Ui.small(a, t(a, "Sets it for this game only. You can go back with one tap.")), 6);
            } else {
                Ui.add(card, Ui.small(a, t(a, "You do not have that driver yet. A driver is what draws the game: get it, come back here and tap Play like them.")), 8);
                Ui.add(card, Ui.button(a, t(a, "Get the driver"), Ui.Kind.TONAL, v -> dev.peanuts.ui.DriverActivity.openForGame(a, id, g.name)), 8);
                if (!set) Ui.add(card, Ui.button(a, t(a, "Use only their settings"), Ui.Kind.QUIET, v -> { Prefs.capModel(a); use(a, id, p); again.run(); }), 4);
            }
        }
        if (canBack) Ui.add(card, Ui.button(a, t(a, "Go back to how it was"), Ui.Kind.QUIET, v -> { back(a, id); again.run(); }), 6);
        return card;
    }

    /** Before a problem report: how it runs for others, when the player plays it another way */
    static void hint(Activity a, String id, String name, Feedback.Kind k, dev.peanuts.ui.Sheet.Body box) {
        if (id == null || Profile.of(id) == null || k != Feedback.Kind.CRASH && k != Feedback.Kind.GRAPHICS && k != Feedback.Kind.PERFORMANCE) return;
        Pick p = pick(a, id);
        if (p == null || driverSet(a, id, p) && settingsSet(a, id, p)) return;
        box.text(who(a, p) + ".\n" + how(a, p) + ".\n" + t(a, "You play it another way. Try it like them first; if it still fails, your report helps us more."));
        Button[] b = new Button[1];
        if (driverSet(a, id, p) || installed(a, p) != null) b[0] = Ui.button(a, t(a, "Play like them"), Ui.Kind.TONAL, v -> {
            Prefs.capModel(a); use(a, id, p);
            b[0].setText(t(a, "Ready: open the game again"));
            b[0].setEnabled(false);
        });
        else b[0] = Ui.button(a, t(a, "Get the driver"), Ui.Kind.TONAL, v -> dev.peanuts.ui.DriverActivity.openForGame(a, id, name));
        box.group(b[0]);
    }
}
