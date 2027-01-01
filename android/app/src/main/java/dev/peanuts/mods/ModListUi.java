package dev.peanuts.mods;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Outline;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewOutlineProvider;
import android.widget.BaseAdapter;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

import dev.nxnative.android.CheatsBridge;
import dev.nxnative.android.R;
import dev.peanuts.ui.Feel;
import dev.peanuts.ui.Icons;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Sheet;

/**
 * 3DECKER-NX: Download mods, the list of a game's mods on GameBanana (ModFetch), from Mods &amp; Cheats: every mod, or Graphics (what changes how the game looks by
 * replacing its files, without touching its code). Each row has the mod's photo (ModPhotos), its name, who made it, its size and date, what it changes and a link to
 * its page; a tap picks the file and asks before it downloads. Photos are asked for only for the rows on screen while the list is open; a row without one, or
 * without a connection, is the same row with a picture sign in its place. ModFetch.GAMEBANANA takes all of it out.
 */
final class ModListUi {
    private static ModListUi open;   // the list that shows, closed when a mod of it goes to the install

    private final Activity a;
    private final CheatsPage.Game g;
    private final List<ModFetch.Mod> mods = new ArrayList<>();
    private final ModPhotos photos;
    private final ExecutorService pool = Executors.newFixedThreadPool(3);
    private final android.util.LruCache<String, Bitmap> shown = new android.util.LruCache<>(60);
    private long game;            // GameBanana's number of it; 0: not looked up yet, -1: it has none
    private int next = 1, code, turn;
    private boolean graphics, more, busy, closed;
    private String search, problem;
    private AlertDialog dialog;
    private LinearLayout foot;
    private TextView words;
    private final BaseAdapter rows = new BaseAdapter() {
        @Override public int getCount() { return mods.size(); }
        @Override public Object getItem(int i) { return mods.get(i); }
        @Override public long getItemId(int i) { return i; }
        @Override public boolean areAllItemsEnabled() { return false; }   // the row itself takes the tap, and its link its own
        @Override public boolean isEnabled(int i) { return false; }
        @Override public View getView(int i, View v, ViewGroup parent) {
            Row r = v != null && v.getTag() instanceof Row ? (Row) v.getTag() : new Row();
            r.show(mods.get(i));
            return r.view;
        }
    };

    private ModListUi(Activity a, CheatsPage.Game g) { this.a = a; this.g = g; photos = new ModPhotos(a.getCacheDir()); }

    static void open(Activity a) {
        CheatsPage.Game g = CheatsPage.shown();
        if (!ModFetch.GAMEBANANA) return;
        if (g == null) { dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to add them.", Toast.LENGTH_LONG).show(); return; }
        CheatImportUi.lang = a.getApplicationContext();
        if (open != null) open.close();
        open = new ModListUi(a, g);
        open.show();
    }

    private void show() {
        ListView list = new ListView(a) {
            @Override protected void onMeasure(int w, int h) {   // all the height there is, from the start: the panel does not jump as rows come
                super.onMeasure(w, MeasureSpec.getMode(h) == MeasureSpec.AT_MOST ? MeasureSpec.makeMeasureSpec(MeasureSpec.getSize(h), MeasureSpec.EXACTLY) : h);
            }
        };
        list.setDivider(null);
        list.setItemsCanFocus(true);
        list.setSelector(android.R.color.transparent);
        list.setScrollBarStyle(View.SCROLLBARS_OUTSIDE_OVERLAY);   // at the edge of the panel, not over the words
        LinearLayout head = new LinearLayout(a);
        head.setOrientation(LinearLayout.VERTICAL);
        PUi.add(head, Sheet.tabs(a, new String[] {"All", "Graphics"}, 0, i -> { graphics = i == 1; again(); }), 0);
        words = PUi.add(head, PUi.small(a, ""), 8);
        head.setPadding(0, 0, 0, PUi.dp(a, 6));
        list.addHeaderView(head, null, false);
        foot = new LinearLayout(a);
        foot.setOrientation(LinearLayout.VERTICAL);
        list.addFooterView(foot, null, false);
        list.setAdapter(rows);
        dialog = new Sheet(a).setTitle("Mods from GameBanana").setView(list).setNegativeButton("Close", null).setNeutralButton("Search", null).create();
        dialog.setOnDismissListener(d -> close());
        Feel.dialog(dialog);
        again();
        dialog.show();
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(Feel.button(v -> ask()));   // the list stays under the words' dialog
    }

    private void close() {
        if (closed) return;
        closed = true;
        photos.close();
        pool.shutdownNow();
        if (open == this) open = null;
        try { dialog.dismiss(); } catch (RuntimeException ignored) { }
    }

    /** The list anew, from its first page */
    private void again() {
        mods.clear();
        next = 1; code = 0; more = false;
        words.setText(search != null ? CheatImportUi.tx("With “{}” in the name.", search) : graphics ? "They change how the game looks by replacing its files, not its code." : "The most downloaded first.");
        rows.notifyDataSetChanged();
        load();
    }

    private void load() {
        int mine = ++turn, from = next;
        boolean looks = graphics;
        String name = search;
        busy = true; problem = null;
        foot();
        new Thread(() -> {
            long id = game; int at = from, hidden = 0; String bad = null;
            ModFetch.Page p = null;
            try {
                if (id == 0) {
                    String n = CheatsBridge.name(g.titleId);
                    id = ModFetch.game(n != null ? n : g.name, g.titleId);
                    if (id == 0) id = -1;
                }
                for (int tries = 0; id > 0 && tries < 3; tries++) {   // a page with nothing for this game: the next ones, three in all
                    p = ModFetch.page(id, at++, name, looks, g.titleId);
                    hidden += p.code;
                    if (!p.mods.isEmpty() || !p.more) break;
                }
            } catch (ModFetch.Wait e) { bad = CheatImportUi.tx("GameBanana is not answering now. Try again in {} seconds.", e.seconds); }
            catch (IOException | RuntimeException e) { bad = "The site did not answer. Check the connection and try again."; android.util.Log.w("peanuts", "mods: the list: " + e); }
            ModFetch.Page got = p; long of = id; int after = at, no = hidden; String said = bad;
            a.runOnUiThread(() -> {
                if (closed || mine != turn) return;   // closed, or other words or the other tab since
                busy = false;
                if (of != 0) game = of;
                problem = said;
                if (said == null && got != null) { mods.addAll(got.mods); more = got.more; next = after; code += no; }
                rows.notifyDataSetChanged();
                foot();
            });
        }, "3decker-mod-list").start();
    }

    /** Under the rows: what it is doing, why there is nothing more, or the button for more */
    private void foot() {
        foot.removeAllViews();
        String say = null;
        if (busy) {
            if (mods.isEmpty()) say = CheatImportUi.tx("Looking for mods for {}…", g.name); else say = "Looking for more mods…";
        } else if (problem != null) say = problem;
        else if (game < 0) say = CheatImportUi.tx("GameBanana has no page for {}. You can still add a zip or a folder you have.", g.name);
        else if (mods.isEmpty()) say = more ? "Nothing here can be installed. There are more mods to look through."
                : CheatImportUi.tx(search != null ? "No mod for {} with those words can be installed here." : graphics ? "GameBanana has no graphics mod for {} that this app can install."
                : code > 0 ? "The mods GameBanana has for {} change the game's code, which this app does not take for Switch 2 games yet."
                : "GameBanana has no mod for {} that this app can install (a zip with romfs, exefs or cheats folders).", g.name);
        if (busy) { android.widget.ProgressBar b = new android.widget.ProgressBar(a); LinearLayout.LayoutParams lp = PUi.wrap(); lp.gravity = Gravity.CENTER_HORIZONTAL; PUi.add(foot, b, 12, lp); }
        if (say != null) { TextView t = PUi.add(foot, PUi.body(a, say), 12); t.setPadding(0, PUi.dp(a, 8), 0, PUi.dp(a, 8)); t.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE); }
        if (!busy && (problem != null || more)) PUi.add(foot, PUi.button(a, problem != null ? "Try again" : "Show more", PUi.Kind.TONAL, Feel.button(v -> load())), 8);
    }

    private void ask() {
        android.widget.EditText e = new android.widget.EditText(a);
        e.setSingleLine(true);
        e.setHint("Words in the mod's name");
        if (search != null) e.setText(search);
        AlertDialog d = new Sheet(a).setTitle("Search").setView(e).setNegativeButton("Cancel", null)
                .setPositiveButton("Search", (x, w) -> { String s = e.getText().toString().trim(); search = s.isEmpty() ? null : s; if (!closed) again(); }).create();
        Feel.dialog(d);
        d.show();
    }

    /** One mod: its photo beside its words; the whole row picks it, its link opens its page */
    private final class Row {
        final LinearLayout view = PUi.row(a);
        private final ImageView photo = new ImageView(a);
        private final TextView name = PUi.text(a, "", 16, R.color.bn_text, 600), by = PUi.small(a, ""), when = PUi.small(a, ""), does = PUi.small(a, ""), link = PUi.text(a, "Open page", 14, R.color.bn_accent, 700);
        private volatile String want = "";

        Row() {
            view.setTag(this);
            view.setGravity(Gravity.TOP);
            view.setPadding(0, PUi.dp(a, 8), 0, 0);
            view.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, android.graphics.Color.TRANSPARENT, PUi.dp(a, 12), 0, 0));
            int w = PUi.dp(a, 104), h = PUi.dp(a, 59);
            photo.setScaleType(ImageView.ScaleType.CENTER_CROP);
            photo.setBackgroundColor(PUi.col(a, R.color.bn_tint));
            photo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
            photo.setOutlineProvider(new ViewOutlineProvider() { @Override public void getOutline(View v, Outline o) { o.setRoundRect(0, 0, v.getWidth(), v.getHeight(), PUi.dp(a, 10)); } });
            photo.setClipToOutline(true);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(w, h);
            lp.topMargin = PUi.dp(a, 3);
            view.addView(photo, lp);
            LinearLayout col = new LinearLayout(a);
            col.setOrientation(LinearLayout.VERTICAL);
            col.setPaddingRelative(PUi.dp(a, 12), 0, 0, 0);
            name.setMaxLines(2);
            name.setEllipsize(android.text.TextUtils.TruncateAt.END);
            col.addView(name);
            PUi.add(col, by, 2);
            PUi.add(col, when, 2);
            PUi.add(col, does, 2);
            link.setMinHeight(PUi.dp(a, 44));
            link.setGravity(Gravity.CENTER_VERTICAL);
            link.setFocusable(true);
            link.setBackground(dev.peanuts.ui.ThemeParts.pressable(a, dev.peanuts.ui.ThemeParts.Part.ROW, android.graphics.Color.TRANSPARENT, PUi.dp(a, 10), 0, 0));
            col.addView(link, PUi.wrap());
            view.addView(col, PUi.weight());
        }

        void show(ModFetch.Mod m) {
            List<ModFetch.Download> ok = m.usable();
            name.setText(Lang.made(a, m.name));
            by.setText(CheatImportUi.tx("By {}", m.author));
            CharSequence facts = PUi.joined(ok.isEmpty() ? "" : size(a, ok.get(0).size), m.updated > 0 ? Lang.date(a, "MMM yyyy", m.updated * 1000) : "");
            when.setText(facts);
            when.setVisibility(facts.length() > 0 ? View.VISIBLE : View.GONE);
            does.setText(m.declined() ? "Only on its page, as its author asks" : ok.isEmpty() ? "7z or RAR, only on its page" : ok.get(0).judged.code() ? "Changes the game's code" : "Only replaces the game's files");
            view.setOnClickListener(Feel.row(v -> pickMod(a, g, m)));
            link.setOnClickListener(Feel.row(v -> page(a, m)));
            want = m.photo;
            Bitmap b = want.isEmpty() ? null : shown.get(want);
            put(b);
            if (b != null || want.isEmpty()) return;
            String url = want;
            try {
                pool.execute(() -> {
                    if (!url.equals(want)) return;   // scrolled past before its turn
                    Bitmap got = decode(photos.get(url));
                    if (got != null) a.runOnUiThread(() -> { if (closed) return; shown.put(url, got); if (url.equals(want)) put(got); });
                });
            } catch (RejectedExecutionException e) { /* closed */ }
        }

        private void put(Bitmap b) {
            photo.setImageBitmap(b);
            photo.setForeground(b != null ? null : new android.graphics.drawable.InsetDrawable(sign(), PUi.dp(a, 40), PUi.dp(a, 17), PUi.dp(a, 40), PUi.dp(a, 17)));
        }

        private android.graphics.drawable.Drawable sign() {
            android.graphics.drawable.Drawable d = Icons.get(a, "picture", Icons.Ink.NORMAL);
            return d != null ? d : new android.graphics.drawable.ColorDrawable(0);
        }
    }

    /** A checked picture's bitmap (ModPhotos has read its size), null when it does not decode */
    private static Bitmap decode(byte[] b) {
        if (b == null) return null;
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inPreferredConfig = Bitmap.Config.RGB_565;
        try { return BitmapFactory.decodeByteArray(b, 0, b.length, o); } catch (RuntimeException | OutOfMemoryError e) { return null; }
    }

    // ---- A mod picked ----

    private static void off(Activity a, Runnable work, android.app.ProgressDialog wait, Runnable then) {
        new Thread(() -> {
            work.run();
            a.runOnUiThread(() -> {
                try { wait.dismiss(); } catch (RuntimeException ignored) { }
                if (!a.isFinishing() && !a.isDestroyed()) then.run();
            });
        }, "3decker-mod-fetch").start();
    }

    /** 3DECKER-NX: ", 1.2 MB/s, about 3 min left" from the bytes got in ms since the download started; empty in its first two seconds */
    private static String speed(Activity a, long got, long ms, long left) {
        if (ms < 2000 || got <= 0) return "";
        long perSecond = got * 1000 / ms;
        String out = ", " + size(a, perSecond) + "/s";
        if (left > 0 && perSecond > 0) {
            long sec = left / perSecond;
            out += ", " + (sec < 60 ? CheatImportUi.tx("about {} s left", Math.max(1, sec)) : CheatImportUi.tx("about {} min left", (sec + 59) / 60));
        }
        return out;
    }

    private static String size(Activity a, long n) { return android.text.format.Formatter.formatShortFileSize(a, n); }

    /** A mod of the list: its files (and, in a zip with several mods or variants, its folders) to pick from when there is more than one */
    private static void pickMod(Activity a, CheatsPage.Game g, ModFetch.Mod m) {
        List<ModFetch.Download> files = new ArrayList<>(); List<ModFetch.Root> roots = new ArrayList<>(); List<CharSequence> names = new ArrayList<>();
        for (ModFetch.Download d : m.usable()) {
            if (d.judged.whole) { files.add(d); roots.add(null); names.add(android.text.TextUtils.concat(d.file, "\n", PUi.joined(size(a, d.size), d.note))); continue; }
            for (ModFetch.Root r : d.judged.roots) {
                files.add(d); roots.add(r);
                names.add(android.text.TextUtils.concat(d.judged.roots.size() > 1 ? r.path.isEmpty() ? d.file : r.path : d.file, "\n", PUi.joined(size(a, d.size), d.note)));
            }
        }
        if (files.isEmpty()) {
            AlertDialog d = new Sheet(a).setTitle(m.name).setMessage(m.declined() ? "The author of this mod asks apps not to download it. Download it on its page, then add the zip with “A file”." : "This mod comes as 7z or RAR, which the app cannot open. Download it on its page, make a zip of it, and add the zip with “A file”.").setNegativeButton("Cancel", null)
                    .setPositiveButton("Open page", (x, w) -> page(a, m)).create();
            Feel.dialog(d);
            d.show();
            return;
        }
        if (files.size() == 1) { confirm(a, g, m, files.get(0), roots.get(0)); return; }
        AlertDialog d = new Sheet(a).setTitle(m.name).setItems(names.toArray(new CharSequence[0]), (x, i) -> confirm(a, g, m, files.get(i), roots.get(i)))
                .setNegativeButton("Cancel", null).create();
        Feel.dialog(d);
        d.show();
    }

    private static void page(Activity a, ModFetch.Mod m) {
        try { a.startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(m.page))); } catch (android.content.ActivityNotFoundException e) { CheatImportUi.message(a, m.name, m.page); }
    }

    private static void confirm(Activity a, CheatsPage.Game g, ModFetch.Mod m, ModFetch.Download f, ModFetch.Root root) {
        String build = CheatsBridge.builds(g.titleId, g.packDir).stream().findFirst().orElse(null), v = build == null ? null : CheatsBridge.version(g.titleId, build);
        AlertDialog d = new Sheet(a).setTitle(m.name)
                .setMessage(CheatImportUi.tx("By {}, on GameBanana. Download: {}.\n\nYour game is version {}. GameBanana does not say which version a mod is for: see its page if the game does not start or the mod does not show.\n\nMods are made by players. Turn one off if it gives problems.", m.author, size(a, f.size), v != null ? v : build == null ? "?" : "build " + CheatsPage.shortBuild(build))
                        + (ModFetch.looks(m.kind) ? "\n\n" + CheatImportUi.tx("Bigger textures can make the game slower, heat the phone or close the game.") : ""))
                .setNegativeButton("Cancel", null).setNeutralButton("Open page", (x, w) -> page(a, m))
                .setPositiveButton("Download", (x, w) -> fetchMod(a, g, m, f, root)).create();
        Feel.dialog(d);
        d.show();
    }

    private static void fetchMod(Activity a, CheatsPage.Game g, ModFetch.Mod m, ModFetch.Download f, ModFetch.Root root) {
        File[] old = a.getCacheDir().listFiles((dir, n) -> n.startsWith("mod_dl_"));
        if (old != null) for (File o : old) if (System.currentTimeMillis() - o.lastModified() > 3600_000L) o.delete();   // an earlier download, installed long since
        File zip = new File(a.getCacheDir(), "mod_dl_" + System.nanoTime() + ".zip");
        if (a.getCacheDir().getUsableSpace() < f.size * 2) { CheatImportUi.message(a, m.name, CheatImportUi.tx("Needs about {} free to download and unpack.", size(a, f.size * 2))); return; }
        String[] err = {null}, much = {null};
        boolean[] stop = {false}; int[] shown = {-1}; long[] seen = {0, 0, 0};   // 3DECKER-NX: when the line was last written; the speed's sample (time, bytes)
        android.app.ProgressDialog wait = new android.app.ProgressDialog(a);
        wait.setTitle("Download mods");
        wait.setMessage(CheatImportUi.tx("Downloading {}…", m.name));
        wait.setCancelable(false);
        wait.setButton(android.content.DialogInterface.BUTTON_NEGATIVE, "Cancel", (x, w) -> stop[0] = true);
        wait.show();
        off(a, () -> {
            try {
                ModFetch.download(f, root, zip, n -> {
                    int p = f.size <= 0 ? 0 : (int) Math.min(100, n * 100 / f.size);
                    long now = android.os.SystemClock.elapsedRealtime();
                    if (seen[1] == 0) { seen[1] = now; seen[2] = n; }
                    if (p != shown[0] || now - seen[0] >= 1000) {
                        shown[0] = p; seen[0] = now;
                        String line = CheatImportUi.tx("Downloading {}…", m.name) + " " + p + "%" + speed(a, n - seen[2], now - seen[1], f.size - n);
                        a.runOnUiThread(() -> { if (wait.isShowing()) wait.setMessage(line); });
                    }
                    return !stop[0];
                });
            } catch (ModImporter.TooMuch e) { much[0] = "Could not extract the zip: " + e.getMessage(); zip.delete(); }
            catch (IOException | RuntimeException e) { err[0] = String.valueOf(e.getMessage()); zip.delete(); }
        }, wait, () -> {
            if (stop[0]) { zip.delete(); return; }
            if (much[0] != null) { CheatImportUi.message(a, m.name, much[0]); return; }
            if (err[0] != null) { CheatImportUi.message(a, m.name, CheatImportUi.tx("The download failed ({}). Nothing was installed.", err[0])); return; }
            String name = m.name.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", " ").trim();
            if (name.length() > 60) name = name.substring(0, 60).trim();
            if (open != null) open.close();
            if (!CheatsPage.showMods() || !dev.peanuts.settings.ModsSection.installPicked(a, Uri.fromFile(zip), (name.isEmpty() ? "Mod" : name) + ".zip", false)) {
                zip.delete();
                dev.peanuts.ui.Toasts.makeText(a, "Open the game's Mods & Cheats again to install the mod.", Toast.LENGTH_LONG).show();
            }
        });
    }
}
