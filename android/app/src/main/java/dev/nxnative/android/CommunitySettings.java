package dev.nxnative.android;

import android.app.Activity;
import android.content.Context;
import android.widget.LinearLayout;

import org.json.JSONObject;

import java.io.File;
import java.nio.charset.StandardCharsets;

/**
 * 3DECKER-NX: settings that work for other players. The reports repository's weekly job (tools/weekly.py) writes community.json: for a game and a GPU, the
 * settings code (SettingsCode) that two or more "It works well" reports of 4 or 5 stars used, with how many reports and their average stars. The app keeps a
 * copy for a day (files/community.json) and the game page's Recommended card offers it: "Works well for N players with your Adreno 750", Use these settings.
 * Also on that card: Share my settings (the code, sent with Android's share sheet) and Import settings (a code pasted). Nothing is sent from here
 */
final class CommunitySettings {
    private CommunitySettings() {}

    static final String URL = "https://raw.githubusercontent.com/" + Feedback.REPO + "/main/community.json";
    static final long FRESH_MS = 24L * 3600 * 1000;
    private static volatile boolean fetching;

    static final class Pick { final String code; final int reports; final double stars; Pick(String c, int n, double s) { code = c; reports = n; stars = s; } }

    private static File file(Context c) { return new File(c.getFilesDir(), "community.json"); }

    /** The cached pick for this game on this GPU, null for none; a copy older than a day is fetched again in the background (the next page shows it) */
    static Pick pick(Context c, String titleId, String gpu) {
        File f = file(c);
        if (!fetching && (!f.isFile() || System.currentTimeMillis() - f.lastModified() > FRESH_MS)) refresh(c.getApplicationContext());
        if (gpu == null || !f.isFile() || f.length() > (4 << 20)) return null;
        try {
            JSONObject o = new JSONObject(new String(java.nio.file.Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8));
            JSONObject game = o.optJSONObject("games") == null ? null : o.getJSONObject("games").optJSONObject(titleId.toUpperCase(java.util.Locale.ROOT));
            JSONObject g = game == null ? null : game.optJSONObject(gpu);
            if (g == null) return null;
            String code = g.optString("code", null);
            if (SettingsCode.decode(code) == null) return null;
            return new Pick(code, g.optInt("reports"), g.optDouble("stars"));
        } catch (Exception e) { return null; }
    }

    private static void refresh(Context c) {
        fetching = true;
        new Thread(() -> {
            try {
                java.net.HttpURLConnection h = (java.net.HttpURLConnection) new java.net.URL(URL).openConnection();
                h.setConnectTimeout(10_000); h.setReadTimeout(20_000);
                h.setRequestProperty("User-Agent", "3decker-NX/" + BuildConfig.VERSION_NAME);
                if (h.getResponseCode() != 200) { touch(c); return; }
                java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int r;
                try (java.io.InputStream in = h.getInputStream()) { while ((r = in.read(buf)) > 0 && out.size() < (4 << 20)) out.write(buf, 0, r); }
                new JSONObject(out.toString("UTF-8"));   // only a whole, valid file replaces the copy
                File tmp = new File(file(c).getPath() + ".tmp");
                java.nio.file.Files.write(tmp.toPath(), out.toByteArray());
                tmp.renameTo(file(c));
            } catch (Exception e) { touch(c); } finally { fetching = false; }
        }, "community-settings").start();
    }

    /** No file or no answer: tried, so not again for a day */
    private static void touch(Context c) {
        File f = file(c);
        try { if (!f.isFile()) java.nio.file.Files.write(f.toPath(), "{}".getBytes(StandardCharsets.UTF_8)); f.setLastModified(System.currentTimeMillis()); } catch (Exception e) { /* next time */ }
    }

    /** Puts a code's values in as the game's own: the game's settings a code can carry go back to their defaults first, then the code's are set */
    static void apply(android.content.SharedPreferences prefs, SettingsCode.Parsed p, boolean limitList) {   // limitList: the game's frame rate list (SettingsCode.stored)
        android.content.SharedPreferences.Editor e = prefs.edit();
        String tail = "@" + p.titleId;
        for (String k : prefs.getAll().keySet()) if (k.endsWith(tail) && SettingsCode.type(k.substring(0, k.length() - tail.length())) != null) e.remove(k);
        for (java.util.Map.Entry<String, Object> v : p.values.entrySet()) {
            String k = v.getKey() + tail;
            Object o = SettingsCode.stored(v.getKey(), v.getValue(), limitList);
            if (o instanceof Integer) e.putInt(k, (Integer) o);
            else if (o instanceof Boolean) e.putBoolean(k, (Boolean) o);
            else if (o instanceof Float) e.putFloat(k, (Float) o);
            else e.putString(k, (String) o);
        }
        e.commit();
    }
    /** The Recommended card's part: what works for others, and share / import */
    static void addTo(MainActivity a, LinearLayout card, Game g, String gpu, Runnable again) {
        String id = g.titleId;
        Pick p = pick(a, id, gpu == null ? null : gpu.replace("Qualcomm ", "").replace("(TM) ", ""));   // the reports' gpu line (FeedbackFlow.facts)
        if (p != null && WorksFor.pick(a, id) == null) {   // 3DECKER-NX: WorksFor's own card says it better
            Ui.add(card, Ui.text(a, dev.peanuts.ui.Lang.any(a, "Works well for {n} players with your {gpu}").replace("{n}", String.valueOf(p.reports)).replace("{gpu}", gpu)
                    + String.format(java.util.Locale.ROOT, " · ★%.1f", p.stars), 14, R.color.bn_text, 700), 12);
            Ui.add(card, Ui.button(a, "Use these settings", Ui.Kind.TONAL, v -> confirm(a, g, SettingsCode.decode(p.code), again)), 8);
        }
        LinearLayout row = new LinearLayout(a);
        row.addView(Ui.button(a, "Share my settings", Ui.Kind.QUIET, v -> share(a, g)));
        row.addView(Ui.button(a, "Import settings", Ui.Kind.QUIET, v -> paste(a, g, again)));
        Ui.add(card, row, 8);
    }

    static void share(Activity a, Game g) {
        String code = Prefs.settingsCode(a, g.titleId);
        if (code == null) {
            new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Nothing to share yet")).setMessage(dev.peanuts.ui.Lang.any(a, "This game uses the recommended settings: change one first, or share them as they are by telling the other player to tap Use recommended.")).setPositiveButton("OK", null).show();
            return;
        }
        String text = dev.peanuts.ui.Lang.any(a, "My 3decker-NX settings for {}:").replace("{}", g.name) + "\n" + code;
        android.content.Intent i = new android.content.Intent(android.content.Intent.ACTION_SEND).setType("text/plain").putExtra(android.content.Intent.EXTRA_TEXT, dev.peanuts.ui.ArabicText.plain(text));
        a.startActivity(android.content.Intent.createChooser(i, dev.peanuts.ui.Lang.any(a, "Share my settings")));
    }

    static void paste(MainActivity a, Game g, Runnable again) {
        android.widget.EditText in = new android.widget.EditText(a);
        in.setHint("3DNX1.…");
        in.setSingleLine(false);
        android.content.ClipboardManager cm = (android.content.ClipboardManager) a.getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm != null && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0) {
            CharSequence t = cm.getPrimaryClip().getItemAt(0).getText();
            if (t != null && t.toString().contains(SettingsCode.PREFIX)) in.setText(t);
        }
        dev.peanuts.ui.Sheet.Body box = new dev.peanuts.ui.Sheet.Body(a);
        box.text(dev.peanuts.ui.Lang.any(a, "Paste the code another player shared (it starts with 3DNX1.)."));
        box.group(in);
        new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Import settings")).setView(box)
                .setPositiveButton("Continue", (d, w) -> {
                    SettingsCode.Parsed p = SettingsCode.decode(in.getText().toString());
                    if (p == null) { new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Not a settings code")).setMessage(dev.peanuts.ui.Lang.any(a, "Copy the whole code, from 3DNX1. to its end, and try again.")).setPositiveButton("OK", null).show(); return; }
                    if (!p.titleId.equalsIgnoreCase(g.titleId)) { new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Another game's settings")).setMessage(dev.peanuts.ui.Lang.any(a, "This code is for the game {}. Open that game's page to import it.").replace("{}", p.titleId)).setPositiveButton("OK", null).show(); return; }
                    confirm(a, g, p, again);
                }).setNegativeButton("Cancel", null).show();
    }

    private static void confirm(MainActivity a, Game g, SettingsCode.Parsed p, Runnable again) {
        if (p == null) return;
        new dev.peanuts.ui.Sheet(a).setTitle(dev.peanuts.ui.Lang.any(a, "Use these settings?"))
                .setMessage(SettingsCode.describe(p) + "\n\n" + dev.peanuts.ui.Lang.any(a, "Your other changed performance settings for this game go back to the recommended ones. Controls, driver and cheats stay."))
                .setPositiveButton("Use them", (d, w) -> { Prefs.capModel(a); apply(Prefs.of(a), p, Prefs.limited(p.titleId)); if (again != null) again.run(); })
                .setNegativeButton("Cancel", null).show();
    }
}
