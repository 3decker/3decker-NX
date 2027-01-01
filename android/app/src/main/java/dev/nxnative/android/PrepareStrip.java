package dev.nxnative.android;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Context;
import android.content.ServiceConnection;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.RemoteException;
import android.os.SystemClock;
import android.text.TextUtils;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import dev.peanuts.build.BuildHistory;
import dev.peanuts.build.BuildPipeline;
import dev.peanuts.build.BuildQueue;
import dev.peanuts.ui.BuildsPage;
import dev.peanuts.ui.Lang;
import dev.peanuts.ui.PUi;
import dev.peanuts.ui.Strip;

import java.util.List;

/**
 * 3DECKER-NX: Home's one line about a game being prepared, over the page of every console: "Preparing {game}", its percent, the time left, "1 of 2" and a thin bar; a tap
 * opens its page. Gone while nothing is prepared or queued. A preparation that failed or was stopped is said once, and the tap opens why.
 * Switch 1: BuildPipeline's numbers, those of Preparations and of both notifications (PackService.MSG_PERCENT). Switch 2: its packer's, by the same count as its
 * notification (S2.prepareState). It looks only when one of them says that something changed, at most once a second, and not at all while Home is hidden.
 */
final class PrepareStrip extends LinearLayout {
    private static final long TURN_MS = 1000, SEEN_MS = 5000;
    private static final int MSG_REGISTER = 1, MSG_STATE = 3;   // the packer's (PackService)

    /** What the strip says; percent -1: no bar */
    static final class Line {
        String title, place = "";
        String detail = "";
        int percent = -1;
        Runnable open;
        boolean end;   // it says the preparation that stopped
    }

    /** A preparation that stopped: no screen in it, as it outlives the one that showed it (a Fold opened, light to dark) */
    private static final class End {
        final String side, words, name;
        final long at;
        final BuildHistory.Record why;   // null: Switch 2
        long seen;   // how long it was on the screen
        End(String side, long at, String words, String name, BuildHistory.Record why) { this.side = side; this.at = at; this.words = words; this.name = name; this.why = why; }
    }

    private static PrepareStrip current;
    private static End ended;   // while it is being said

    private final Activity a;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final Runnable look = this::look, changed = this::soon;
    private final TextView title, detail, place;
    private final ProgressBar bar;
    private boolean on, waits;
    private long looked, shownAt;
    private S2Link link;

    PrepareStrip(Activity a) {
        super(a);
        this.a = a;
        setOrientation(VERTICAL);
        setVisibility(GONE);
        LinearLayout card = PUi.card(a);
        int side = PUi.dp(a, 14), edge = PUi.dp(a, 10);
        card.setPadding(side, edge, side, PUi.dp(a, 12));
        LinearLayout row = PUi.row(a);
        ImageView icon = new ImageView(a);
        icon.setImageDrawable(Ui.icon(a, R.drawable.ic_build, R.color.bn_text_2));
        row.addView(icon, new LayoutParams(PUi.dp(a, 20), PUi.dp(a, 20)));
        LinearLayout words = new LinearLayout(a);
        words.setOrientation(VERTICAL);
        words.setPaddingRelative(PUi.dp(a, 12), 0, PUi.dp(a, 10), 0);
        title = PUi.text(a, "", 15, R.color.bn_text, 700);
        title.setMaxLines(2);   // a long name is not cut at its start
        title.setEllipsize(TextUtils.TruncateAt.END);
        words.addView(title);
        detail = PUi.small(a, "");
        detail.setMaxLines(3);
        words.addView(detail);
        row.addView(words, PUi.weight());
        place = PUi.text(a, "", 13, R.color.bn_text_2, 600);
        row.addView(place);
        ImageView go = new ImageView(a);
        go.setImageDrawable(Ui.icon(a, R.drawable.ic_chevron, R.color.bn_text_2));
        LayoutParams gl = new LayoutParams(PUi.dp(a, 18), PUi.dp(a, 18));
        gl.setMarginStart(PUi.dp(a, 6));
        row.addView(go, gl);
        card.addView(row);
        bar = Strip.card(a);
        bar.setMax(100);
        bar.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        PUi.add(card, bar, 8);
        Ui.focusCard(a, card, v -> { Line l = shown; if (l == null) return; if (l.end) ended = null; l.open.run(); });
        LayoutParams lp = PUi.fill();
        lp.bottomMargin = PUi.dp(a, 12);
        addView(card, lp);
    }

    private Line shown;

    // ---- Only while Home is seen ----

    @Override protected void onWindowVisibilityChanged(int visibility) {
        super.onWindowVisibilityChanged(visibility);
        if (visibility == VISIBLE) start(); else stop();
    }
    @Override protected void onDetachedFromWindow() { stop(); super.onDetachedFromWindow(); }

    private void start() {
        if (on) return;
        on = true;
        current = this;
        if (ended != null && ended.seen >= SEEN_MS) ended = null;   // it was read: not again when Home comes back
        BuildPipeline.observe(changed);
        if (S2.present()) { link = new S2Link(); link.start(); }
        news("switch1", 0);   // the first time: what stopped before this version is no news
        news("switch2", 0);
        look();
    }

    private void stop() {
        if (!on) return;
        on = false;
        count();
        if (current == this) current = null;
        BuildPipeline.unobserve(changed);
        h.removeCallbacks(look);
        waits = false;
        if (link != null) link.stop();
        link = null;
    }

    /** The packer said something about a job that no build of the queue follows (Ondevice). Main thread */
    static void changed() { if (current != null) current.soon(); }

    /** One look for all that is said within a second */
    private void soon() {
        if (!on || waits) return;
        waits = true;
        h.postDelayed(look, Math.max(0, looked + TURN_MS - SystemClock.elapsedRealtime()));
    }

    private void look() {
        waits = false;
        if (!on) return;
        looked = SystemClock.elapsedRealtime();
        count();
        show(setup() ? null : line());
    }

    /** The first-run setup has Home's page: it hid what stands over the games, the header too (SetupPage) */
    private boolean setup() { return getParent() instanceof ViewGroup && ((ViewGroup) getParent()).getChildAt(0).getVisibility() != VISIBLE; }

    private void count() {
        if (shown != null && shown.end && ended != null && shownAt > 0) ended.seen += SystemClock.elapsedRealtime() - shownAt;
        shownAt = SystemClock.elapsedRealtime();
    }

    private void show(Line l) {
        shown = l;
        if (l == null) {
            if (getVisibility() == GONE) return;
            if (hasFocus()) { View next = focusSearch(findFocus(), FOCUS_DOWN); if (next != null && next != findFocus()) next.requestFocus(); }   // a controller's focus goes on, not to the top of the page
            setVisibility(GONE);
            return;
        }
        put(title, l.title);
        put(detail, l.detail);
        detail.setVisibility(l.detail.isEmpty() ? GONE : VISIBLE);
        put(place, l.place);
        place.setVisibility(l.place.isEmpty() ? GONE : VISIBLE);
        bar.setVisibility(l.percent < 0 ? GONE : VISIBLE);
        if (l.percent >= 0) bar.setProgress(l.percent);
        String said = l.title + (l.place.isEmpty() ? "" : ", " + l.place) + (l.detail.isEmpty() ? "" : ". " + l.detail);
        View card = getChildAt(0);
        if (!said.contentEquals(card.getContentDescription() == null ? "" : card.getContentDescription())) card.setContentDescription(Lang.exact(said));
        setVisibility(VISIBLE);
    }

    private static void put(TextView t, String s) { if (!s.contentEquals(t.getText())) t.setText(Lang.exact(s)); }   // in the language already

    // ---- What there is to say ----

    private Line line() {
        Line l = switch1();
        if (l == null && link != null) l = link.line();
        if (l == null) l = queued();   // last: what waits may wait for one of those
        if (l == null) {
            if (ended == null) ended = stopped();
            return ended == null ? null : said(ended);
        }
        if (ended != null) {   // the next game came over the one that stopped: if it was hardly seen, it is said after this one
            if (ended.seen < SEEN_MS) told().edit().putLong(ended.side, ended.at - 1).apply();
            ended = null;
        }
        return l;
    }

    /** The build of the queue that runs, or the packer's own job */
    private Line switch1() {
        Object[] n = BuildsPage.runningNow(a);
        BuildQueue q = BuildPipeline.queue(a);
        if (n != null) {
            String id = (String) n[0];
            BuildQueue.Item it = (Boolean) n[2] ? null : q.get((Integer) n[5]);
            boolean hot = BuildPipeline.goOnOffered(id);
            Line l = running(a, hot ? "Waiting to build {}" : (Boolean) n[2] ? "Building {} with mods" : "Preparing {}", (String) n[1], (Integer) n[3], hot || (Long) n[4] < 0 ? -1 : (Long) n[4] / 1000);
            if (it != null) l.place = place(q.place(it), q.total());
            l.open = () -> BuildsPage.open(a, id);
            return l;
        }
        Object[] p = Ondevice.packing();
        if (p == null) return null;
        Line l = running(a, "Preparing {}", (String) p[1], (Integer) p[2], (Long) p[3]);
        l.open = () -> GamePagePort.open(a, (String) p[0], dev.peanuts.ui.GameAreas.BUILD);
        return l;
    }

    /** The first game waiting while none runs */
    private Line queued() {
        BuildQueue q = BuildPipeline.queue(a);
        BuildQueue.Item next = q.next();
        if (next == null) return null;
        Line l = new Line();
        String why = BuildPipeline.waitReason();
        l.title = Lang.format(a, q.held() ? "Paused: {}" : "Waiting to build {}", next.name());
        if (!q.held() && why != null) l.detail = Lang.any(a, BuildQueue.waitText(why));
        l.place = place(q.place(next), q.total());
        l.open = () -> BuildsPage.open(a, next.titleId());
        return l;
    }

    /** "Preparing {}", "56 %, about 3 min left" */
    static Line running(Context c, String words, String name, int percent, long seconds) {
        Line l = new Line();
        l.title = Lang.format(c, words, name);
        l.percent = Math.max(0, Math.min(100, percent));
        l.detail = l.percent + " %" + (seconds < 0 ? "" : ", " + Lang.any(c, Job.etaText(seconds)));
        return l;
    }

    private String place(int i, int n) { return i < 1 || n < 2 ? "" : Lang.of(a, i, n); }

    // ---- What stopped, said once ----

    private SharedPreferences told() { return a.getSharedPreferences("prepare_strip", Context.MODE_PRIVATE); }

    /** Whether an end at this time is news: after the last one said, and after this version first ran */
    private boolean news(String side, long at) {
        long last = told().getLong(side, -1);
        if (last < 0) { told().edit().putLong(side, System.currentTimeMillis()).apply(); return false; }
        return at > last;
    }

    private End ending(End e) {
        told().edit().putLong(e.side, e.at).apply();
        return e;
    }

    private Line said(End e) {
        Line l = new Line();
        l.end = true;
        l.title = Lang.format(a, e.words, e.name);
        l.detail = Lang.any(a, "Tap to see why");
        l.open = () -> { if (e.why != null) BuildsPage.openWhy(a, e.why); else S2.openPrepare(a); };
        return l;
    }

    private End stopped() {
        BuildHistory hist = BuildPipeline.history(a);
        List<BuildHistory.Record> all = hist == null ? null : hist.list();
        BuildHistory.Record r = null;
        if (all != null) for (BuildHistory.Record x : all) if (x.stopped() && !x.companionOnly() && hist.last(x.titleId) == x) { r = x; break; }   // the newest, unless the game was prepared since
        if (news("switch1", r == null ? 0 : r.ended)) return ending(new End("switch1", r.ended, "Preparing {} stopped", r.name(), r));
        String[] s = link == null ? null : link.last;
        if (s == null || !("failed".equals(s[1]) || "paused".equals(s[1]))) return null;
        long at = Long.parseLong(s[6]);
        return news("switch2", at) ? ending(new End("switch2", at, "failed".equals(s[1]) ? "Preparing {} stopped" : "Paused: {}", s[0], null)) : null;
    }

    // ---- The Switch 2 packer: it tells this one what it runs while it runs ----

    private final class S2Link implements ServiceConnection {
        private final Messenger client = new Messenger(new Handler(Looper.getMainLooper(), this::told));
        private boolean bound, gone;
        private Bundle said;   // the newest message, read at the next look
        private boolean alive;
        String[] last;   // the job when nothing runs it

        void start() {
            try { bound = a.bindService(S2.packer(a), this, 0); } catch (RuntimeException e) { bound = false; }   // 0: only while it runs; never starts it
            file();
        }

        /** The packer stopped itself (its job ended or paused): this bind hears no later start of it, a new one does */
        @Override public void onBindingDied(ComponentName n) {
            if (gone) return;
            alive = false;
            if (bound) a.unbindService(this);
            start();
        }

        void stop() {
            gone = true;
            if (bound) a.unbindService(this);
            bound = false;
        }

        /** The last job from its file, off the main thread */
        private void file() {
            Context app = a.getApplicationContext();
            ExitWatch.BG.execute(() -> { String[] s = S2.prepareState(app, null, null); h.post(() -> { if (gone) return; last = s; soon(); }); });
        }

        private boolean told(Message m) {
            if (gone || m.what != MSG_STATE) return true;
            boolean was = alive;
            said = m.getData();
            alive = said.getBoolean("alive");
            if (was && !alive) file();
            soon();
            return true;
        }

        Line line() {
            if (!alive || said == null) return null;
            String[] s = S2.prepareState(a, said.getString("file"), said.getString("job"));
            if (s == null) return null;
            boolean waiting = "paused".equals(s[1]);
            if (!waiting && !"running".equals(s[1])) return null;
            Line l = running(a, waiting ? "Waiting to build {}" : "Preparing {}", s[0], Integer.parseInt(s[3]), waiting ? -1 : Long.parseLong(s[4]));
            l.place = place(1, 1 + Integer.parseInt(s[5]));   // its queue keeps only what is still to do
            l.open = () -> S2.openPrepare(a);
            return l;
        }

        @Override public void onServiceConnected(ComponentName n, IBinder b) {
            if (gone) return;
            Message m = Message.obtain(null, MSG_REGISTER);
            m.replyTo = client;
            try { new Messenger(b).send(m); } catch (RemoteException e) { /* gone again */ }
        }

        @Override public void onServiceDisconnected(ComponentName n) { alive = false; if (!gone) file(); }
    }
}
