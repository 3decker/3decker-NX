package dev.peanuts.ui;

import android.app.Activity;
import android.content.Context;
import android.graphics.Typeface;
import android.widget.TextView;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import dev.nxnative.android.R;

/**
 * 3DECKER-NX: the licence, notice and privacy texts the APK carries, shown without a connection (About › Licenses, About › Overview, the report form).
 * assets/licenses/ holds the licence and notice texts (the build's nxLegalAssets task and src/main/assets/licenses/), assets/legal/PRIVACY.md the privacy policy
 * (PRIVACY.md at the repository's root). Each opens as a sheet with the file's own words, never translated.
 */
public final class LegalText {
    private LegalText() {}

    /** A row's target that is a text in the APK, not a web page: "asset:" and its path in assets/ ("asset:licenses/" alone: every licence text, as a list) */
    public static final String ASSET = "asset:";
    static final String DIR = "licenses";
    public static final String PRIVACY = "legal/PRIVACY.md";
    public static final String GPL = "licenses/GPL-3.0.txt";

    /** The privacy policy */
    public static void privacy(Activity a) { show(a, "Privacy", PRIVACY); }

    /** The app's own licence, the GNU GPL version 3 */
    public static void license(Activity a) { show(a, "GNU General Public License, version 3", GPL); }

    /** Opens target: an "asset:" text here, else nothing (the caller opens a web page) */
    static boolean open(Activity a, String title, String target) {
        if (target == null || !target.startsWith(ASSET)) return false;
        String path = target.substring(ASSET.length());
        if (path.equals(DIR + "/")) list(a); else show(a, title, path);
        return true;
    }

    /** One text in a sheet that scrolls, in a fixed-width font, selectable; a text not in this APK says so */
    public static void show(Activity a, String title, String path) {
        String s = read(a, path);
        boolean md = s != null && path.endsWith(".md");   // 3DECKER-NX: a Markdown page (Privacy) reads as plain text, not with its # and ** marks
        if (md) s = s.replaceAll("(?m)^#+\\s*", "").replace("**", "").replaceAll("(?m)^- ", "• ");
        TextView t = PUi.text(a, s != null ? s : Lang.any(a, "This text is not in this build of the app."), md ? 14 : 12, R.color.bn_text, 400);
        if (s != null && !md) t.setTypeface(Typeface.MONOSPACE);
        t.setTextIsSelectable(true);
        new Sheet(a).setTitle(title).setView(t).setPositiveButton("Close", null).show();
    }

    /** Every licence and notice text in the APK, by its path, each opening on its own */
    static void list(Activity a) {
        List<String> all = new ArrayList<>();
        walk(a, DIR, all);
        Collections.sort(all);
        String[] names = new String[all.size()];
        for (int i = 0; i < names.length; i++) names[i] = all.get(i).substring(DIR.length() + 1);
        new Sheet(a).setTitle("All license texts").setItems(names, (d, w) -> show(a, names[w], all.get(w))).setNegativeButton("Close", null).show();
    }

    private static void walk(Context c, String dir, List<String> out) {
        String[] kids;
        try { kids = c.getAssets().list(dir); } catch (IOException e) { return; }
        if (kids == null) return;
        for (String k : kids) {
            String p = dir + "/" + k;
            String[] inner;
            try { inner = c.getAssets().list(p); } catch (IOException e) { inner = null; }
            if (inner != null && inner.length > 0) walk(c, p, out); else out.add(p);
        }
    }

    /** The text of an asset, at most 512 KiB; null when it is not in this APK */
    static String read(Context c, String path) {
        try (InputStream in = c.getAssets().open(path)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[16384];
            for (int n; (n = in.read(buf)) > 0 && out.size() < (512 << 10); ) out.write(buf, 0, n);
            return new String(out.toByteArray(), StandardCharsets.UTF_8).replace("\r\n", "\n");
        } catch (IOException e) {
            return null;
        }
    }
}
