// SPDX-License-Identifier: GPL-3.0-or-later
package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.system.Os;
import android.view.MotionEvent;
import android.view.View;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Ocarina of Time's map for the second screen: where the player is, and what this area still holds (Gold Skulltulas, Pieces of Heart, Great Fairies, a dungeon's chests). The places, the
 * scale and the map's picture are read from the player's own game file, and what they have from the running game (Native.ootLive, ootArea, ootPicture); nothing of the game is in the app and
 * nothing of it is changed. Where the picture cannot be read a plain grid takes its place. Off until the player opens it. It follows Mario Kart World's page (KartCompanionView).
 */
final class OcarinaMapView extends View {
    private static final String GAME = "0400486024DEC000";
    /** The game's choice of this page over the lower screen's usual one (Prefs.gameKey) */
    static final String CHOICE = "ocarina_map";
    static boolean has(String titleId) { return GAME.equals(titleId); }
    static boolean wanted(Context c, String titleId) { return has(titleId) && Prefs.of(c).getBoolean(Prefs.gameKey(CHOICE, titleId), false); }

    private static final int BACK = 0xFF0A0D16, PANEL = 0xFF141926, LINE = 0x1AFFFFFF, TEXT = 0xFFF6F7FB, SOFT = 0xFF97A1BA, HOT = 0xFFFFB627, INK = 0xFF10131C, GOOD = 0xFF5BE09A;
    private static final int TICK_MS = 100, AGAIN_MS = 2000;   // where the player is, ten times a second; what they have, every two seconds
    private static final float NEAR = 3.2f;                    // how much nearer "Close to you" is
    private static final String[] NAMES = {"Gold Skulltulas", "Pieces of Heart", "Great Fairies", "Chests"};
    private static final int[] COLORS = {0xFFFFCB3D, 0xFFFF5C7A, 0xFFE79BFF, 0xFF6FC3FF};
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final ExecutorService LOAD = Executors.newSingleThreadExecutor(q -> { Thread t = new Thread(q, "ocarina-map"); t.setDaemon(true); t.setPriority(Thread.MIN_PRIORITY); return t; });
    private static final Typeface NUM = Typeface.create("sans-serif-condensed", Typeface.BOLD);

    private final String titleId;
    private final SharedPreferences prefs;
    private final float d;
    private final Paint pic = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG), p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF r = new RectF();
    private final Path shape = new Path();
    private final Runnable leave;
    private boolean running, near, places;

    private OcarinaMap.Live live;
    private OcarinaMap.Area area;       // null: this one has no map, or it is being read
    private String asked = "", said = "";   // the area asked for, and the text it came from
    private boolean answered;           // asked was answered
    private boolean busy;               // an answer is on its way
    private long askedAt;
    private Bitmap picture;
    private String pictureOf = "";      // the area and floor picture is for
    private final Set<String> none = new HashSet<>();   // (LOAD's thread) pictures the game has not got

    private static final class Hit { final RectF r = new RectF(); Runnable run; }
    private final List<Hit> hits = new ArrayList<>();
    private Hit down;
    private final Runnable tick = new Runnable() { @Override public void run() { look(); if (running) postDelayed(this, TICK_MS); } };

    OcarinaMapView(Context c, String titleId, Runnable leave) {
        super(c);
        this.leave = leave;
        this.titleId = titleId;
        prefs = Prefs.of(c);
        d = getResources().getDisplayMetrics().density;
        near = prefs.getBoolean(key("near"), false);
        places = prefs.getBoolean(key("places"), true);
        setContentDescription(t("Map: where you are and what is left to find here"));
    }
    private String key(String k) { return Prefs.gameKey(CHOICE + "_" + k, titleId); }
    private final HashMap<String, String> texts = new HashMap<>();
    private String t(String en) { String s = texts.get(en); if (s == null) texts.put(en, s = S2Hooks.t(getContext(), en)); return s; }

    // ---------- The game ----------
    @Override public void onVisibilityAggregated(boolean visible) { super.onVisibilityAggregated(visible); run(visible && isAttachedToWindow()); }
    @Override protected void onAttachedToWindow() { super.onAttachedToWindow(); run(isShown()); }
    @Override protected void onDetachedFromWindow() { run(false); super.onDetachedFromWindow(); }
    private void run(boolean on) {
        if (on == running) return;
        running = on;
        removeCallbacks(tick);
        if (on) post(tick);
    }
    private void look() {
        if (Os.getenv("NX_BUILD_TAG") == null) return;   // no host yet (as KartCompanionView.live)
        OcarinaMap.Live now = OcarinaMap.live(Native.ootLive());
        boolean moved = now == null ? live != null : !now.same(live);
        live = now;
        String at = now == null ? "" : now.area;
        long t = SystemClock.elapsedRealtime();
        if (!at.equals(asked)) { asked = at; said = ""; answered = false; area = null; picture = null; pictureOf = ""; askedAt = 0; moved = true; }
        if (!at.isEmpty() && !busy && (askedAt == 0 || t - askedAt > AGAIN_MS)) { askedAt = t; ask(at); }
        if (area != null) draw(area, area.floor(live));
        if (moved) changed();
    }
    private void changed() {
        invalidate();
        if (getContext() instanceof ThorLowerScreen) ((ThorLowerScreen) getContext()).drew();   // the page is in use (GuardCover)
    }
    private void ask(String at) {
        busy = true;
        LOAD.execute(() -> {
            String s = Native.ootArea(at), got = s == null ? "" : s;
            OcarinaMap.Area a = OcarinaMap.area(got);
            UI.post(() -> {
                busy = false;
                if (!at.equals(asked) || answered && got.equals(said)) return;
                said = got; area = a; answered = true;
                changed();
            });
        });
    }
    /** The picture of an area's floor, asked for once when either changes */
    private void draw(OcarinaMap.Area a, int floor) {
        String of = a.name + "/" + floor;
        if (of.equals(pictureOf)) return;
        pictureOf = of; picture = null;
        List<String> files = OcarinaMap.pictures(a, floor);
        Context app = getContext().getApplicationContext();
        LOAD.execute(() -> {
            Bitmap b = null;
            for (String f : files) { if (none.contains(f)) continue; b = KartPictures.cut(app, f); if (b != null) break; none.add(f); }
            final Bitmap got = b;
            if (got == null) Native.note("[nxlaunch] Ocarina map: no picture for " + of + ", the grid is shown");
            UI.post(() -> { if (of.equals(pictureOf)) { picture = got; changed(); } });
        });
    }

    // ---------- Drawing ----------
    private float dp(float v) { return v * d; }
    private void type(float size, int color, Paint.Align a) { p.setTypeface(NUM); p.setTextSize(size); p.setColor(color); p.setTextAlign(a); }
    private float mid(float t, float b) { return (t + b) / 2 - (p.ascent() + p.descent()) / 2; }
    private void fit(Canvas c, String s, float x, float y, float room) { float was = p.getTextSize(), w = p.measureText(s); if (w > room && w > 0) p.setTextSize(was * room / w); c.drawText(s, x, y, p); p.setTextSize(was); }

    @Override protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight(), pad = dp(8), bar = dp(40), bottom = h - bar - pad - dp(4);
        hits.clear();
        c.drawColor(BACK);
        boolean map = area != null && !live.other, beside = map && !area.pins.isEmpty();
        float side = beside ? Math.min(dp(170), w * .36f) : 0, right = w - pad - (beside ? side + pad : 0);
        r.set(pad, pad, right, bottom);
        p.setColor(PANEL);
        c.drawRoundRect(r, dp(16), dp(16), p);
        if (map) { plan(c, pad, pad, right, bottom); if (beside) list(c, right + pad, pad, w - pad, bottom); }
        else say(c, pad, pad, right, bottom);
        float y0 = h - bar - dp(2), y1 = h - dp(6), x = pad;
        if (map && area.wide > 0) x = chip(c, x, y0, y1, t("Close to you"), near, () -> { near = !near; keep("near", near); }) + dp(6);
        if (beside) x = chip(c, x, y0, y1, t("Show places"), places, () -> { places = !places; keep("places", places); }) + dp(6);
        chip(c, x, y0, y1, t("Stats and apps"), false, leave);
    }
    private void keep(String k, boolean on) { prefs.edit().putBoolean(key(k), on).apply(); invalidate(); }

    /** The page without a map says why */
    private void say(Canvas c, float l, float t, float rr, float b) {
        String head, more = "";
        if (live == null) head = t("Ready when you are");
        else if (live.other) { head = t("This map is for another game version"); more = t("It works with version 1.1.1. Your game is not changed."); }
        else if (live.area.isEmpty()) head = t("The map shows up here once you load your save");
        else { head = OcarinaMap.title(live.area); more = answered ? t("No map for this place") : t("Opening the map"); }
        float m = (t + b) / 2, room = rr - l - dp(24);
        type(dp(18), TEXT, Paint.Align.CENTER);
        fit(c, head, (l + rr) / 2, more.isEmpty() ? mid(t, b) : m - dp(4), room);
        type(dp(13), SOFT, Paint.Align.CENTER);
        if (!more.isEmpty()) fit(c, more, (l + rr) / 2, m + dp(18), room);
    }

    private void plan(Canvas c, float l, float t, float rr, float b) {
        OcarinaMap.Area a = area;
        int floor = a.floor(live);
        float head = dp(28);
        type(dp(15), TEXT, Paint.Align.LEFT);
        String name = OcarinaMap.title(live.area), fl = a.floorName(floor);
        fit(c, fl.isEmpty() ? name : name + "  ·  " + fl, l + dp(12), mid(t, t + head), rr - l - dp(24));
        if (a.wide <= 0) { type(dp(13), SOFT, Paint.Align.CENTER); fit(c, t("No map for this place"), (l + rr) / 2, mid(t, b), rr - l - dp(24)); return; }
        float top = t + head, in = dp(8), bw = rr - l - 2 * in, bh = b - top - in, tall = picture != null ? (float) picture.getHeight() / picture.getWidth() : 1;
        float pw = Math.min(bw, bh / tall), ph = pw * tall, x = (l + rr) / 2 - pw / 2, y = top + (bh - ph) / 2;
        float u = live.placed ? a.u(live.x) : -1, v = live.placed ? a.v(live.z, tall) : -1;
        boolean here = u >= 0 && u <= 1 && v >= 0 && v <= 1;   // (inside a house or a cave the area's name can stay, and the place is off the map)
        c.save();
        c.clipRect(l + in, top, rr - in, b - in);
        if (near && here) { pw *= NEAR; ph *= NEAR; x = (l + rr) / 2 - u * pw; y = top + bh / 2 - v * ph; }
        r.set(x, y, x + pw, y + ph);
        if (picture != null) c.drawBitmap(picture, null, r, pic); else grid(c, x, y, pw, ph);
        if (places) for (OcarinaMap.Pin q : a.pins) {
            if (q.has == 1 || q.floor != floor) continue;
            float pu = a.u(q.x), pv = a.v(q.z, tall);
            if (pu < 0 || pu > 1 || pv < 0 || pv > 1) continue;
            mark(c, OcarinaMap.KINDS.indexOf(q.kind), x + pu * pw, y + pv * ph, dp(7), q.has == 0);
        }
        if (here) you(c, x + u * pw, y + v * ph);
        c.restore();
    }
    private void grid(Canvas c, float x, float y, float w, float h) {
        p.setColor(LINE);
        for (int i = 0; i <= 8; i++) { float k = i / 8f, one = Math.max(1, dp(.7f)); c.drawRect(x + k * w, y, x + k * w + one, y + h, p); c.drawRect(x, y + k * h, x + w, y + k * h + one, p); }
    }
    private void you(Canvas c, float x, float y) {
        float s = dp(10);
        if (!live.turned) { p.setColor(INK); c.drawCircle(x, y, s * .8f, p); p.setColor(GOOD); c.drawCircle(x, y, s * .6f, p); return; }
        c.save();
        c.rotate(OcarinaMap.turn(live.yaw), x, y);
        shape.reset(); shape.moveTo(x, y - s * 1.2f); shape.lineTo(x + s * .9f, y + s); shape.lineTo(x, y + s * .5f); shape.lineTo(x - s * .9f, y + s); shape.close();
        outlined(c, GOOD, true);
        c.restore();
    }
    /** shape, filled with a dark edge; not sure: only its edge, in its colour */
    private void outlined(Canvas c, int color, boolean sure) {
        p.setStyle(Paint.Style.FILL); p.setColor(sure ? color : INK); c.drawPath(shape, p);
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(dp(1.5f)); p.setStrokeJoin(Paint.Join.ROUND); p.setColor(sure ? INK : color); c.drawPath(shape, p);
        p.setStyle(Paint.Style.FILL);
    }
    /** A thing's mark, each kind with a shape of its own: a diamond, a heart, a star, a box */
    private void mark(Canvas c, int kind, float x, float y, float s, boolean sure) {
        if (kind < 0) return;
        shape.reset();
        switch (kind) {
            case 0: shape.moveTo(x, y - s); shape.lineTo(x + s, y); shape.lineTo(x, y + s); shape.lineTo(x - s, y); break;
            case 1: shape.moveTo(x, y + s); shape.cubicTo(x - s * 2, y - s * .3f, x - s * .8f, y - s * 1.5f, x, y - s * .4f); shape.cubicTo(x + s * .8f, y - s * 1.5f, x + s * 2, y - s * .3f, x, y + s); break;
            case 2: for (int i = 0; i < 10; i++) { double a = Math.PI * i / 5; float q = i % 2 == 0 ? s * 1.15f : s * .5f, px = x + q * (float) Math.sin(a), py = y - q * (float) Math.cos(a); if (i == 0) shape.moveTo(px, py); else shape.lineTo(px, py); } break;
            default: shape.addRect(x - s * .9f, y - s * .7f, x + s * .9f, y + s * .7f, Path.Direction.CW); break;
        }
        shape.close();
        outlined(c, COLORS[kind], sure);
    }
    /** What the area holds: each kind's mark, and how many of them the player has */
    private void list(Canvas c, float l, float t, float rr, float b) {
        r.set(l, t, rr, b);
        p.setColor(PANEL);
        c.drawRoundRect(r, dp(16), dp(16), p);
        float x = l + dp(12), room = rr - l - dp(24), y = t;
        type(dp(13), SOFT, Paint.Align.LEFT);
        fit(c, t("In this area"), x, mid(y, y + dp(28)), room);
        y += dp(30);
        for (int k = 0; k < NAMES.length; k++) {
            int[] n = area.count(OcarinaMap.KINDS.charAt(k));
            if (n[1] == 0) continue;
            boolean sure = n[2] == 0, all = sure && n[0] == n[1];
            mark(c, k, x + dp(8), y + dp(20), dp(7), true);
            type(dp(12), all ? SOFT : TEXT, Paint.Align.LEFT);
            fit(c, t(NAMES[k]), x + dp(24), mid(y, y + dp(20)), room - dp(24));
            type(dp(17), all ? GOOD : TEXT, Paint.Align.LEFT);
            c.drawText(sure ? n[0] + " / " + n[1] : "? / " + n[1], x + dp(24), mid(y + dp(18), y + dp(40)), p);
            y += dp(46);
        }
        if (area.done() && y + dp(24) < b) { type(dp(13), GOOD, Paint.Align.LEFT); fit(c, t("Nothing left to find here"), x, mid(y, y + dp(24)), room); }
    }
    private float chip(Canvas c, float l, float t, float b, String s, boolean on, Runnable run) {
        type(dp(13), on ? INK : TEXT, Paint.Align.CENTER);
        float w = p.measureText(s) + dp(20);
        r.set(l, t, l + w, b);
        float q = r.height() * .32f;
        p.setColor(on ? HOT : 0xFF1C2233);
        c.drawRoundRect(r, q, q, p);
        p.setColor(on ? INK : TEXT);
        c.drawText(s, l + w / 2, mid(t, b), p);
        Hit h = new Hit(); h.r.set(l - dp(3), t - dp(6), l + w + dp(3), b + dp(6)); h.run = run; hits.add(h);
        return l + w;
    }

    // ---------- Touch ----------
    @Override public boolean onTouchEvent(MotionEvent e) {
        float x = e.getX(), y = e.getY();
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN: down = null; for (Hit h : hits) if (h.r.contains(x, y)) { down = h; break; } return true;
            case MotionEvent.ACTION_UP: if (down != null && down.r.contains(x, y)) { Hit h = down; down = null; performClick(); h.run.run(); } return true;
            case MotionEvent.ACTION_CANCEL: down = null; return true;
            default: return true;
        }
    }
    @Override public boolean performClick() { super.performClick(); return true; }
}
