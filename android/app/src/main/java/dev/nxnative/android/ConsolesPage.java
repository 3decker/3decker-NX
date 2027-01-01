package dev.nxnative.android;
// 3DECKER-NX: new file

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;

import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Sheet;
import dev.peanuts.ui.Strip;
import dev.peanuts.update.PieceStore;
import dev.peanuts.update.Problem;
import dev.peanuts.update.Updates;

/**
 * Installed consoles (PieceStore): one list with a check box each, what is ticked is what the app will have, and one button for it all: what is new is downloaded, then Android
 * asks once and the app closes. First start: the same list with nothing ticked. Saves, games and settings stay whatever is unticked. Only in an APK that lists its pieces
 * (assets/3decker-nx/pieces.tsv, -PnxPieces=true, or the base cut from one); {@link #here} is false in every other, and nothing of this shows
 */
public final class ConsolesPage extends Activity {
    private static final String FIRST = "first", WANT = "want", GO = "go", TAG = "nxpieces";
    private static final String[] ORDER = {"switch", "classics", "switch2", "3ds", "wiiu", "ps2", "x360", "psp", "gc", "saturn"};
    private static final String CLOSES = "Android asks you and the app closes. Open it again from its icon.", STAY = "Your saves and your games always stay.";

    // ---- What a piece is called

    /** The piece with this console (AllGamesActivity's key) */
    static String piece(String console) { return java.util.Arrays.asList(ORDER).contains(console) ? console : "classics"; }

    private static String name(Context c, String k) {
        switch (k) {
            case "switch": return "Switch";
            case "classics": return Lang.any(c, "Classic consoles");
            case "gc": return Lang.any(c, "GameCube and Wii");
            case "ps2": return "PlayStation 2";
            case "x360": return "Xbox 360";
            case "saturn": return "Sega Saturn";
            default: return AllGamesActivity.consoleLabel(k);
        }
    }

    private static String names(Context c, Collection<String> keys) {
        StringBuilder b = new StringBuilder();
        List<String> l = ordered(keys);
        for (int i = 0; i < l.size(); i++) b.append(i == 0 ? "" : i == l.size() - 1 ? " " + Lang.any(c, "and") + " " : ", ").append(name(c, l.get(i)));
        return b.toString();
    }

    private static List<String> ordered(Collection<String> keys) {
        List<String> out = new ArrayList<>();
        for (String k : ORDER) if (keys.contains(k)) out.add(k);
        for (String k : keys) if (!out.contains(k)) out.add(k);
        return out;
    }

    /** Whether this phone can run it at all: what it cannot is not offered (one it has stays on the list, so that it can go) */
    private static boolean runs(String k) { return !"x360".equals(k) || X360.fits(); }

    // ---- Ways in

    private static volatile Boolean here;   // whether the consoles can be chosen in this app, as last read

    /** Settings' row; false until the app's own list was read (start) */
    static boolean here() { return Boolean.TRUE.equals(here); }

    private static boolean started;

    /** Home's start, once a process: how the last change went, else the first start's list, else once to who has the whole app that they can choose */
    static void start(MainActivity a) {
        if (started) return;
        started = true;
        new Thread(() -> {
            PieceStore.State got = null;
            try { got = PieceStore.state(a); } catch (java.io.IOException | RuntimeException e) { Log.w(TAG, "the app's own consoles: " + e); }
            PieceStore.State s = got;
            here = s != null && !s.all.isEmpty();
            a.runOnUiThread(() -> { if (!a.isFinishing() && !a.isDestroyed() && s != null && here()) started(a, s); });
        }, "nx-pieces-start").start();
    }

    private static void started(MainActivity a, PieceStore.State s) {
        PieceStore.Outcome o = PieceStore.outcome(a);
        android.content.SharedPreferences p = Prefs.of(a);
        if (o != null && o.good) {
            String came = o.came.isEmpty() ? "" : Lang.format(a, "Installed: {}.", names(a, o.came)), left = o.left.isEmpty() ? "" : Lang.format(a, "Deleted: {}. Your saves and your games are still here.", names(a, o.left));
            p.edit().putBoolean("consoles_first", true).putBoolean("consoles_told", true).apply();
            new Sheet(a).setTitle(Lang.any(a, "Your consoles are ready")).setMessage((came + "\n" + left).trim()).setPositiveButton(Lang.any(a, "Got it"), null).show();
        } else if (o != null) {
            new Sheet(a).setTitle(Lang.any(a, "The change could not be made")).setMessage(Lang.any(a, "Your consoles are as they were. The download is kept."))
                    .setPositiveButton(Lang.any(a, "Try again"), (d, w) -> a.startActivity(new Intent(a, ConsolesPage.class).putExtra(WANT, o.asked.toArray(new String[0])).putExtra(GO, true)))
                    .setNegativeButton(Lang.any(a, "Not now"), null).show();
        } else if (!s.full && s.have.isEmpty() && !p.getBoolean("consoles_first", false)) {
            p.edit().putBoolean("consoles_first", true).apply();
            a.startActivity(new Intent(a, ConsolesPage.class).putExtra(FIRST, true));
        } else if (s.full && s.all.size() > 1 && dev.peanuts.PeanutsPrefs.setupDone(a) && !p.getBoolean("consoles_told", false) && a.hasWindowFocus()) {   // no other window is asking something
            p.edit().putBoolean("consoles_told", true).apply();
            new Sheet(a).setTitle(Lang.any(a, "Now you can choose your consoles"))
                    .setMessage(Lang.any(a, "You have all of them and there is nothing you need to do.\n\nIf you do not use one, untick it and you gain space. Your saves and your games stay."))
                    .setPositiveButton(Lang.any(a, "See my consoles"), (d, w) -> open(a)).setNegativeButton(Lang.any(a, "Leave it as it is"), null).show();
        }
    }

    static void open(Activity a) { a.startActivity(new Intent(a, ConsolesPage.class)); }

    /** A game whose console is not in the app: offers it. False: this app has no pieces to add, and the caller says so. closed runs when the player is done with the sheet */
    static boolean need(Activity a, String console, Runnable closed) { return need(a, console, null, closed); }

    /** why: a line of the caller's over the console, null for none */
    static boolean need(Activity a, String console, String why, Runnable closed) {
        if (!PieceStore.inPieces(a)) return false;
        PieceStore.State s;
        try { s = PieceStore.state(a); } catch (java.io.IOException | RuntimeException e) { return false; }
        String k = piece(console);
        Long size = s.all.get(k);
        if (size == null || s.have.contains(k) || !runs(k)) return false;
        TreeSet<String> want = new TreeSet<>(s.have);
        want.add(k);
        Sheet.Body b = new Sheet.Body(a);
        if (why != null) b.group(PUi.body(a, why));
        LinearLayout r = row(a, k, mb(size), true, null);
        r.setPadding(0, 0, 0, 0);
        b.group(r);
        b.group(PUi.body(a, Lang.any(a, "It is downloaded only once.")));
        Sheet d = new Sheet(a).setTitle(Lang.format(a, "{} is missing to open this game", name(a, k))).setView(b)
                .setPositiveButton(Lang.format(a, "Download, {}", mb(size)), (x, w) -> a.startActivity(new Intent(a, ConsolesPage.class).addFlags(a.isTaskRoot() ? Intent.FLAG_ACTIVITY_NEW_TASK : 0)
                        .putExtra(WANT, want.toArray(new String[0])).putExtra(GO, true)))
                .setNegativeButton(Lang.any(a, "Not now"), null);
        d.setOnDismissListener(x -> closed.run());
        d.show();
        return true;
    }

    /** Home without any console */
    static View empty(Activity a) {
        LinearLayout c = PUi.card(a);
        c.setGravity(Gravity.CENTER_HORIZONTAL);
        c.addView(tile(a, "classics", true));
        TextView h = PUi.text(a, Lang.any(a, "Choose your consoles"), 22, R.color.bn_text, 800), t = PUi.body(a, Lang.any(a, "Tick the ones you want and your games show here."));
        h.setGravity(Gravity.CENTER);
        t.setGravity(Gravity.CENTER);
        PUi.add(c, h, 14);
        PUi.add(c, t, 6);
        PUi.add(c, PUi.button(a, Lang.any(a, "Choose consoles"), PUi.Kind.PRIMARY, v -> open(a)), 16);
        return c;
    }

    /** The update page's card: the consoles it brings up to date */
    public static View card(Activity a, Collection<String> keys) {
        LinearLayout c = PUi.listCard(a);
        for (String k : ordered(keys)) c.addView(row(a, k, null, true, null));
        return c;
    }

    // ---- The page

    private boolean first, go, direct;   // direct: nothing to download, so Android's question comes at once
    private PieceStore.State s;
    private TreeSet<String> want;
    private LinearLayout page, foot;
    private FrameLayout frame;
    private boolean closed;
    private String drawn = "";
    private TextView amount;
    private ProgressBar bar;
    private final Runnable changed = this::changed;

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        first = getIntent().getBooleanExtra(FIRST, false);
        go = saved == null && getIntent().getBooleanExtra(GO, false);
        String[] w = saved != null ? saved.getStringArray(WANT) : getIntent().getStringArrayExtra(WANT);
        want = PieceStore.phase() != PieceStore.Phase.IDLE && PieceStore.phase() != PieceStore.Phase.FAILED ? new TreeSet<>(PieceStore.want()) : w != null ? new TreeSet<>(java.util.Arrays.asList(w)) : null;
        frame = new FrameLayout(this);
        frame.setBackgroundColor(PUi.col(this, R.color.bn_bg));
        setContentView(frame);
        PadFocus.watch(getWindow());
        new Thread(() -> {
            PieceStore.State got = null;
            try { got = PieceStore.state(this); } catch (java.io.IOException | RuntimeException e) { Log.w(TAG, "the app's own consoles: " + e); }
            PieceStore.State x = got;
            runOnUiThread(() -> { if (!closed) read(x); });
        }, "nx-pieces-page").start();
    }

    private void read(PieceStore.State x) {
        if (x == null || x.all.isEmpty()) { finish(); return; }
        s = x;
        if (want == null) want = new TreeSet<>(s.have);
        want.retainAll(s.all.keySet());
        build();
        if (go) { go = false; apply(); }
    }

    @Override protected void onStart() { super.onStart(); PieceStore.listen(changed); if (s != null) changed(); }
    @Override protected void onStop() { PieceStore.unlisten(changed); super.onStop(); }
    @Override protected void onDestroy() { closed = true; super.onDestroy(); }
    @Override protected void onSaveInstanceState(Bundle out) { super.onSaveInstanceState(out); if (want != null) out.putStringArray(WANT, want.toArray(new String[0])); }
    @Override public void onConfigurationChanged(Configuration c) { super.onConfigurationChanged(c); if (s != null) build(); }
    @Override public boolean onKeyUp(int code, android.view.KeyEvent e) { if (code == android.view.KeyEvent.KEYCODE_BUTTON_B) { finish(); return true; } return super.onKeyUp(code, e); }

    private static String mb(long n) { return Problem.mb(n); }
    private long sum(Collection<String> keys) { long n = 0; for (String k : keys) { Long x = s.all.get(k); if (x != null) n += x; } return n; }
    private TreeSet<String> add() { TreeSet<String> t = new TreeSet<>(want); t.removeAll(s.have); return t; }
    private TreeSet<String> gone() { TreeSet<String> t = new TreeSet<>(s.have); t.removeAll(want); return t; }
    private boolean locked() { PieceStore.Phase p = PieceStore.phase(); return p == PieceStore.Phase.RUNNING || p == PieceStore.Phase.READY || p == PieceStore.Phase.INSTALLING; }
    private List<String> offered() { List<String> l = new ArrayList<>(); for (String k : ordered(s.all.keySet())) if (runs(k) || s.have.contains(k)) l.add(k); return l; }

    private static LinearLayout column(Context c) { LinearLayout l = new LinearLayout(c); l.setOrientation(LinearLayout.VERTICAL); return l; }

    /** The list, and the bar under it (beside it on a phone on its side, where both would not fit) */
    private void build() {
        Configuration cf = getResources().getConfiguration();
        boolean side = cf.screenHeightDp < 480 && cf.screenWidthDp > cf.screenHeightDp;
        frame.removeAllViews();
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(side ? LinearLayout.HORIZONTAL : LinearLayout.VERTICAL);
        FrameLayout list = new FrameLayout(this);
        page = PUi.page(this, list, 900);
        foot = column(this);
        ScrollView fs = new ScrollView(this);
        fs.setFocusable(false);
        fs.setBackgroundColor(PUi.col(this, R.color.bn_bg));
        fs.addView(foot);
        View line = new View(this);
        line.setBackgroundColor(PUi.col(this, R.color.bn_card_stroke));
        root.addView(list, side ? new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1) : new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        root.addView(line, side ? new LinearLayout.LayoutParams(PUi.dp(this, 1), ViewGroup.LayoutParams.MATCH_PARENT) : new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(this, 1)));
        root.addView(fs, side ? new LinearLayout.LayoutParams(PUi.dp(this, 300), ViewGroup.LayoutParams.MATCH_PARENT) : PUi.fill());
        fs.setOnApplyWindowInsetsListener((v, in) -> {
            Insets i = Compat.barsCutout(in);
            int g = PUi.dp(this, 20);
            foot.setPadding(side ? g : g + i.left, side ? g + i.top : PUi.dp(this, 12), g + i.right, PUi.dp(this, 16) + i.bottom);
            return in;
        });
        frame.addView(root, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        list();
        drawn = "";
        changed();
        root.requestApplyInsets();
    }

    private void list() {
        View had = getCurrentFocus();
        Object focus = had == null ? null : had.getTag();
        page.removeAllViews();
        boolean locked = locked();
        List<String> keys = offered();
        if (first) {
            page.addView(PUi.section(this, Lang.any(this, "Step 1")));
            TextView t = PUi.text(this, Lang.any(this, "Which consoles do you want to play?"), 28, R.color.bn_text, 800);
            t.setAccessibilityHeading(true);
            PUi.add(page, t, 4);
            PUi.add(page, PUi.text(this, Lang.any(this, "Tick the ones you want. You can change it at any time in Settings."), 15, R.color.bn_text_2, 400), 8);
            boolean every = want.containsAll(keys);
            LinearLayout all = PUi.listCard(this), r = PUi.row(this), c = column(this);
            r.setMinimumHeight(PUi.dp(this, 52));
            r.setPaddingRelative(PUi.dp(this, 14), PUi.dp(this, 4), PUi.dp(this, 10), PUi.dp(this, 4));
            c.addView(PUi.text(this, Lang.any(this, "All the consoles"), 15, R.color.bn_text, 700));
            c.addView(PUi.small(this, mb(sum(keys))));
            r.addView(c, PUi.weight());
            r.addView(check(this, every));
            touch(r, "all", every, locked, () -> { if (every) want.clear(); else want.addAll(keys); });
            all.addView(r);
            PUi.add(page, all, 16);
        } else {
            page.addView(PUi.header(this, PUi.back(this, v -> finish()), Lang.any(this, "Installed consoles"), null));
            PUi.add(page, PUi.text(this, Lang.any(this, "Tick the ones you want to have."), 15, R.color.bn_text_2, 400), 6);
            PUi.add(page, PUi.small(this, Lang.format(this, "They take {}. Free: {}.", mb(sum(s.have)), mb(getCacheDir().getUsableSpace()))), 4);
        }
        List<View> rows = new ArrayList<>();
        for (String k : keys) {
            boolean on = want.contains(k), has = s.have.contains(k);
            String size = mb(s.all.get(k)), says = first ? size : Lang.format(this, on && !has ? "Will be downloaded, {}" : !on && has ? "Will be deleted, {}" : has ? "Installed, {}" : "{}", size);
            LinearLayout r = row(this, k, says, on, check(this, on));
            if (!first && on != has) { LinearLayout c = (LinearLayout) r.getChildAt(1); TextView l = (TextView) c.getChildAt(c.getChildCount() - 1); l.setTextColor(PUi.col(this, R.color.bn_text)); l.setTypeface(PUi.face(700)); }
            touch(r, k, on, locked, () -> { if (!want.remove(k)) want.add(k); });
            rows.add(r);
        }
        boolean two = getResources().getConfiguration().screenWidthDp >= 600 && getResources().getConfiguration().screenHeightDp >= 480;
        int half = two ? (rows.size() + 1) / 2 : rows.size();
        LinearLayout both = new LinearLayout(this);
        both.setBaselineAligned(false);
        for (int at = 0; at < rows.size(); at += half) {
            LinearLayout c = PUi.listCard(this);
            for (View v : rows.subList(at, Math.min(rows.size(), at + half))) c.addView(v);
            LinearLayout.LayoutParams lp = PUi.weight();
            if (at > 0) lp.setMarginStart(PUi.dp(this, 12));
            both.addView(c, lp);
        }
        PUi.add(page, both, 12);
        if (focus != null) { View v = page.findViewWithTag(focus); if (v != null) v.requestFocus(); }
    }

    /** The whole row is the check box, for a finger, a controller and a screen reader */
    private void touch(LinearLayout r, String key, boolean on, boolean locked, Runnable tick) {
        r.setTag(key);
        r.setBackground(PUi.ripple(this, PUi.round(0, PUi.dp(this, 12), 0, 0)));
        r.setFocusable(!locked);
        r.setEnabled(!locked);
        CheckBox b = (CheckBox) r.getChildAt(r.getChildCount() - 1);
        if (locked) { b.setEnabled(false); b.setAlpha(.5f); } else r.setOnClickListener(v -> { if (PieceStore.phase() == PieceStore.Phase.FAILED) PieceStore.cancel(); tick.run(); list(); drawn = ""; changed(); });
        r.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View v, AccessibilityNodeInfo i) {
                super.onInitializeAccessibilityNodeInfo(v, i);
                i.setClassName(CheckBox.class.getName());
                i.setCheckable(true);
                i.setChecked(on);
            }
        });
    }

    private static CheckBox check(Context c, boolean on) {
        CheckBox b = new CheckBox(c);
        b.setChecked(on);
        b.jumpDrawablesToCurrentState();
        b.setClickable(false);
        b.setFocusable(false);
        b.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        return b;
    }

    private static View tile(Context c, String k, boolean on) {
        String console = "classics".equals(k) ? "" : k;   // the symbol of all of them
        ImageView v = new ImageView(c);
        v.setImageDrawable(c.getDrawable(HomeFront.icon(console)).mutate());
        v.getDrawable().setTint(on ? 0xFF14202B : PUi.col(c, R.color.bn_text_2));
        int p = PUi.dp(c, 8);
        v.setPadding(p, p, p, p);
        v.setBackground(PUi.round(on ? HomeFront.color(console) : PUi.col(c, R.color.bn_tint), PUi.dp(c, 12), 0, 0));
        v.setLayoutParams(new LinearLayout.LayoutParams(PUi.dp(c, 40), PUi.dp(c, 40)));
        return v;
    }

    private static LinearLayout row(Context c, String k, String says, boolean on, View end) {
        LinearLayout r = PUi.row(c), t = column(c);
        r.setMinimumHeight(PUi.dp(c, 60));
        r.setPaddingRelative(PUi.dp(c, 10), PUi.dp(c, 8), PUi.dp(c, 10), PUi.dp(c, 8));
        r.addView(tile(c, k, on));
        t.setPaddingRelative(PUi.dp(c, 12), 0, PUi.dp(c, 8), 0);
        t.addView(PUi.text(c, name(c, k), 15, R.color.bn_text, 600));
        if ("classics".equals(k)) t.addView(PUi.small(c, Lang.any(c, "Game Boy, DS, N64, NES, SNES, Mega Drive, PlayStation, Dreamcast and more")));
        if (says != null) t.addView(PUi.small(c, says));
        r.addView(t, PUi.weight());
        if (end != null) r.addView(end);
        return r;
    }

    // ---- The bar: what will happen, and its button

    private void changed() {
        if (s == null || foot == null) return;
        PieceStore.Phase p = PieceStore.phase();
        Problem why = PieceStore.problem();
        String now = p + "|" + (why == null ? "" : why.text);
        if (!now.equals(drawn)) {
            boolean relist = !drawn.isEmpty() || locked();
            drawn = now;
            if (relist) list();
            bar(p, why);
        }
        if (bar != null && p == PieceStore.Phase.RUNNING) {
            long all = PieceStore.total(), n = PieceStore.done();
            bar.setIndeterminate(all <= 0);
            if (all > 0) bar.setProgress((int) (n * 1000 / all));
            amount.setText(all <= 0 ? "" : mb(n) + " " + Lang.any(this, "of") + " " + mb(all));
        }
        if (p == PieceStore.Phase.READY && direct && why == null) { direct = false; PieceStore.install(this); }   // drawn first: the player may stop at the copy of the saves
    }

    private void bar(PieceStore.Phase p, Problem why) {
        foot.removeAllViews();
        bar = null;
        TreeSet<String> add = add(), gone = gone();
        switch (p) {
            case RUNNING:
                amount = PUi.text(this, "", 15, R.color.bn_text, 800);
                foot.addView(between(add.isEmpty() ? Lang.any(this, "Getting the change ready") : Lang.format(this, "Downloading {}", names(this, add)), amount));
                bar = Strip.card(this);
                bar.setMax(1000);
                put(bar);
                put(PUi.small(this, Lang.any(this, "You can go on using the app.")));
                put(button("Cancel", PUi.Kind.QUIET, PieceStore::cancel));
                return;
            case READY:
                head(why == null ? "All set" : why.why.title);
                put(PUi.small(this, Lang.any(this, why == null ? CLOSES : why.text)));
                if (why != null && why.why == Problem.Why.NOT_ALLOWED) put(button("Open Android settings", PUi.Kind.TONAL, () -> Updates.openPermission(this)));
                put(button("Install", PUi.Kind.PRIMARY, () -> PieceStore.install(this)));
                put(button("Cancel", PUi.Kind.QUIET, PieceStore::cancel));
                return;
            case INSTALLING:
                head("Android asks you now");
                put(PUi.small(this, Lang.any(this, "Confirm the installation there. Nothing is installed without your yes.")));
                put(button("Ask again", PUi.Kind.PRIMARY, () -> PieceStore.install(this)));
                return;
            case FAILED:
                failed(why, add);
                return;
            default:
        }
        if (first) {
            foot.addView(between(Lang.any(this, want.isEmpty() ? "Tick at least one" : want.containsAll(offered()) ? "All" : ""), PUi.text(this, want.isEmpty() ? "" : mb(sum(want)), 20, R.color.bn_text, 800)));
            if (!want.isEmpty() && !want.containsAll(offered())) ((TextView) ((LinearLayout) foot.getChildAt(0)).getChildAt(0)).setText(Lang.format(this, "You ticked {}", want.size()));
            put(off(button("Download", PUi.Kind.PRIMARY, this::apply), want.isEmpty()));
            put(button("Later", PUi.Kind.QUIET, this::finish));
            return;
        }
        boolean same = add.isEmpty() && gone.isEmpty();
        String says = same ? Lang.any(this, "No changes") : (add.isEmpty() ? "" : Lang.any(this, "Download") + " " + mb(sum(add))) + (add.isEmpty() || gone.isEmpty() ? "" : " · ") + (gone.isEmpty() ? "" : Lang.any(this, "Free up") + " " + mb(sum(gone)));
        foot.addView(PUi.text(this, says, 17, same ? R.color.bn_text_2 : R.color.bn_text, 700));
        put(PUi.small(this, Lang.any(this, STAY)));
        put(off(button("Apply changes", PUi.Kind.PRIMARY, this::ask), same));
    }

    private void failed(Problem p, TreeSet<String> add) {
        boolean offline = p.why == Problem.Why.OFFLINE || p.why == Problem.Why.CHECK_OFFLINE;
        head(p.why.title);
        put(PUi.small(this, offline ? add.isEmpty() ? Lang.any(this, "Nothing changed. Connect, then try again.") : Lang.format(this, "Nothing changed. Connect to download {}.", names(this, add)) : Lang.any(this, p.text)));
        if (p.why == Problem.Why.METERED) put(button("Download now", PUi.Kind.PRIMARY, () -> run(true)));
        else put(button("Try again", PUi.Kind.PRIMARY, this::apply));
        if (p.why.next == Problem.Next.STORAGE) put(button("Open storage", PUi.Kind.TONAL, () -> Updates.openStorage(this)));
        // Android does not take a piece on this phone: the app with every console is one file, over this one
        if (!s.full && (p.why == Problem.Why.INSTALLER || p.why == Problem.Why.INVALID || p.why == Problem.Why.CONFLICT)) {
            put(PUi.small(this, Lang.any(this, "If this phone does not let you choose consoles, the whole app has them all in one file. Your saves and your games stay.")));
            put(button("Download the whole app", PUi.Kind.TONAL, () -> FeedbackFlow.openLink(this, UpdateCheck.latestPage())));
        }
        put(button(first ? "Later" : "Cancel", PUi.Kind.QUIET, () -> { PieceStore.cancel(); if (first) finish(); }));
    }

    private void head(String s) { TextView t = PUi.text(this, Lang.any(this, s), 17, R.color.bn_text, 700); foot.addView(t); foot.announceForAccessibility(t.getText()); }
    private void put(View v) { PUi.add(foot, v, 8); }
    private Button button(String s, PUi.Kind k, Runnable r) { return PUi.button(this, Lang.any(this, s), k, v -> r.run()); }
    private static Button off(Button b, boolean off) { if (off) { b.setEnabled(false); b.setAlpha(.4f); } return b; }
    private View between(String l, TextView end) { LinearLayout r = PUi.row(this); r.addView(PUi.text(this, l, 15, R.color.bn_text_2, 400), PUi.weight()); r.addView(end); return r; }

    // ---- The change

    private void ask() {
        TreeSet<String> gone = gone();
        if (gone.isEmpty()) { apply(); return; }
        PUi.confirmDanger(this, Lang.format(this, "Delete {}?", names(this, gone)), Lang.format(this, "You free up {}. Your saves and your games stay.", mb(sum(gone))) + (add().isEmpty() && !s.full ? "\n\n" + Lang.any(this, CLOSES) : ""),
                Lang.any(this, "Delete"), this::apply);
    }

    private void apply() { run(false); }

    private void run(boolean metered) {
        if (Updates.phase() == Updates.Phase.INSTALLING || !PieceStore.free(this)) {
            new Sheet(this).setTitle(Lang.any(this, "Not possible now")).setMessage(Lang.any(this, "Close the game, or wait until it is ready.")).setPositiveButton(Lang.any(this, "Got it"), null).show();
            return;
        }
        direct = add().isEmpty() && !s.full;
        PieceStore.start(this, want, Updater.source(this), metered);
    }
}
