package dev.nxnative.android;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Matrix;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import java.util.Arrays;

/**
 * Mario Kart World's map drawn by the companion itself: the racers from where the game puts their icons on its map (Native.kartMap), on the whole course from the first moment: its
 * map picture is read from the player's own game file, the one the game opens for this race (Native.kartMaps). Which of the pictures opened last it is, and how it lies on the map,
 * is told by its shape and by where the racers run. Free roam's
 * is a radar of who is around, from the same places. The racers have their own faces, from the textures of the game's icons (faces). No art of the game is in the app.
 * From Alpine 2.0.840 (GPL-3.0-or-later; s2/android/NOTICE.md).
 */
final class KartMap {
    static final int NONE = 0, RACE = 1, ROAM = 2;
    private static final int EDGE = 0xFF46527A, RIVAL = 0xFF4C86FF, SHELL = 0xFFFF5A52, YOU = 0xFFFFB627, INK = 0xFF0B0E17;
    private static final int GRID = 96, SPOTS = 512, HEAD = 10;

    static final class Racer { int id, kind, order; float u, v, nu = -1, nv, su, sv, size, dir; long seen; boolean aimed; Bitmap face; String name = ""; }
    int mode = NONE;
    final float[] rect = new float[4];   // the game's own map as shares of its picture
    private final Racer[] racers = new Racer[64];
    private int you = -1, rival = -1, rivalFor;
    private long at, drawnAt;
    float aspect = 1.2f, zoom = 1; boolean close;
    // the game's picture of the map
    /** A course's own map picture */
    static final class Track {
        final String name; final Bitmap pic, shape; private final boolean[] road = new boolean[GRID * GRID];
        Track(String name, Bitmap pic) {
            this.name = name; this.pic = pic; shape = pic.extractAlpha(); int w = pic.getWidth(), h = pic.getHeight(); int[] row = new int[w];
            for (int y = 0; y < h; y++) { pic.getPixels(row, 0, w, 0, y, w, 1); for (int x = 0; x < w; x++) if (row[x] >>> 24 > 110) road[y * GRID / h * GRID + x * GRID / w] = true; }
        }
        private Bitmap edged; private float edge; int room;
        /** The picture with an edge of e of its own pixels round the road, made once: drawn as nine pictures it cost the GPU more than the rest of this screen */
        Bitmap edged(float e) {
            if (edged != null && Math.abs(e / edge - 1) < .08f) return edged;
            edge = e; room = (int) Math.ceil(e) + 1; edged = Bitmap.createBitmap(pic.getWidth() + 2 * room, pic.getHeight() + 2 * room, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(edged); Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG); p.setColor(EDGE);
            for (int i = 0; i < 8; i++) { double a = i * Math.PI / 4; c.drawBitmap(shape, room + (float) Math.cos(a) * e, room + (float) Math.sin(a) * e, p); }
            p.setColor(0xFF000000); c.drawBitmap(pic, room, room, p); return edged;
        }
        boolean at(float u, float v) {   // on the road there, or within a hundredth or so of it
            int x = (int) Math.floor(u * GRID), y = (int) Math.floor(v * GRID);
            for (int b = -1; b <= 1; b++) for (int a = -1; a <= 1; a++) if (x + a >= 0 && x + a < GRID && y + b >= 0 && y + b < GRID && road[(y + b) * GRID + x + a]) return true;
            return false;
        }
    }
    private Track[] tracks = {}; Track track; int flip;   // the newest first; the one shown, and whether across (1) or down (2) it is the other way round than the pane says
    private final float[] spots = new float[SPOTS * 2]; private int nspots, judged;   // where racers were, as places on the picture from its middle
    private final float[] lay = {1, 0, 0, 1};   // how the picture lies in the map's rectangle: the game turns it there (mkw_map.h m)
    private float own = 1;   // the picture's width by its height, as the game draws it
    private final Matrix place = new Matrix(); private final float[] cells = new float[9];
    private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG), pic = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    private final RectF r = new RectF(); private final Path path = new Path();

    /** Kart map numbers (Native.kartMap), now in ms; true while a map is on screen */
    boolean take(float[] o, int n, long now) {
        int m = n >= HEAD ? Math.round(o[0]) : NONE;
        if (m == NONE) { if (mode != NONE && now - at > 1200) { mode = NONE; forget(); } return mode != NONE; }
        float asp = o[4] > 0 ? o[3] * 16 / (o[4] * 9) : 1;
        float across = (float) Math.hypot(o[6] * asp, o[8]), down = (float) Math.hypot(o[7] * asp, o[9]), was = own;
        own = across > 0 && down > 0 ? across / down : asp;
        if (m != mode || Math.abs(own / was - 1) > .03f) forget();   // (its turn may change as it goes)
        System.arraycopy(o, 6, lay, 0, 4);
        mode = m; at = now; aspect = Math.max(.4f, Math.min(2.5f, asp)); System.arraycopy(o, 1, rect, 0, 4);
        int best = -1, arrow = -1, ao = 0; float bs = -1; int bo = -1;
        for (int i = 0; i < Math.round(o[5]) && HEAD + (i + 1) * 6 <= n; i++) {
            int k = HEAD + i * 6, id = Math.round(o[k]); if (id < 0 || id >= racers.length) continue;
            Racer q = racers[id]; float u = o[k + 2], v = o[k + 3];
            if (q == null || now - q.seen > 1000 || Math.hypot(u - q.u, v - q.v) > .2) { q = racers[id] = new Racer(); q.id = id; q.su = u; q.sv = v; }
            float du = (u - q.u) * aspect, dv = v - q.v;
            if (du * du + dv * dv > 1e-6f) { float a = (float) Math.atan2(du, -dv), d = wrap(a - q.dir); q.dir = q.aimed ? wrap(q.dir + d * .35f) : a; q.aimed = true; }
            int kind = Math.round(o[k + 1]); q.kind = kind == 1 ? 1 : 0; q.u = u; q.v = v; q.size = o[k + 4]; q.order = Math.round(o[k + 5]); q.seen = now;
            if (kind == 2 && (arrow < 0 || q.order < ao)) { arrow = id; ao = q.order; }
            if (q.kind == 0) { if (m == RACE && Math.hypot(u - q.nu, v - q.nv) > .012) { q.nu = u; q.nv = v; int i2 = nspots++ % SPOTS; float det = lay[0] * lay[3] - lay[1] * lay[2], x = u - .5f, y = v - .5f; if (Math.abs(det) > 1e-4f) { spots[2 * i2] = (lay[3] * x - lay[1] * y) / det; spots[2 * i2 + 1] = (lay[0] * y - lay[2] * x) / det; } } if (q.size > bs * 1.04f || q.size > bs * .96f && q.order < bo) { best = id; bs = q.size; bo = q.order; } }
        }
        // the player's icon is the one with the arrow round it (kind 2; the first drawn, where there are more), else the largest (the first drawn among equals); another has to hold for a while to take over
        if (arrow >= 0) { you = arrow; rivalFor = 0; }
        else if (best >= 0 && best != you) {
            if (best == rival) rivalFor++; else { rival = best; rivalFor = 1; }
            Racer q = you >= 0 ? racers[you] : null;
            if (q == null || now - q.seen > 400 || rivalFor > 20) { you = best; rivalFor = 0; }
        } else rivalFor = 0;
        if (m == RACE && (track == null ? tracks.length > 0 : nspots >= judged + 24)) pick();
        return true;
    }
    private static float wrap(float a) { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; }
    /** Another course, or no map: everything seen of the last one goes */
    void forget() {
        Arrays.fill(racers, null); you = rival = -1; rivalFor = 0; nspots = judged = 0; track = null;
    }
    Racer you() { return you >= 0 ? racers[you] : null; }
    /** A racer's face by its icon's number (Native.kartHud faces) */
    void face(int id, Bitmap b, String name) { if (id >= 0 && id < racers.length && racers[id] != null) { racers[id].face = b; racers[id].name = name; } }
    /** The racer nearest to the player on the map; null when nobody is near (a fifth of the map) */
    Racer nearest(long now) {
        Racer me = you(), best = null; double bd = .2;
        if (me != null) for (Racer q : racers) if (q != null && q != me && q.kind == 0 && now - q.seen < 350) { double e = Math.hypot((q.u - me.u) * aspect, q.v - me.v); if (e < bd) { bd = e; best = q; } }
        return best;
    }
    int racers(long now) { int n = 0; for (Racer q : racers) if (q != null && q.kind == 0 && now - q.seen < 350) n++; return n; }

    // ---------- The course ----------
    /** The course pictures the game opened last, the newest first */
    void tracks(Track[] t) { tracks = t; track = null; if (mode == RACE) pick(); }
    /** The share of the places racers were at that are on t's road, turned round across (1) and down (2) as f says */
    float share(Track t, int f) {
        int n = Math.min(nspots, SPOTS), on = 0; if (n == 0) return 0;
        for (int i = 0; i < n; i++) { float u = spots[2 * i], v = spots[2 * i + 1]; if (t.at(.5f + ((f & 1) != 0 ? -u : u), .5f + ((f & 2) != 0 ? -v : v))) on++; }
        return (float) on / n;
    }
    private void pick() {
        judged = nspots; Track best = null; int bf = 0; float bs = -9; boolean told = nspots >= 60;   // the racers tell once they have been at enough places
        for (int i = 0; i < tracks.length; i++) {
            Track t = tracks[i]; boolean same = Math.abs((float) t.pic.getWidth() / t.pic.getHeight() / own - 1) < .04f;
            for (int f = 0; f < (told ? 4 : 1); f++) {
                float s = (told ? share(t, f) : 0) + (same ? .12f : 0) + (t == track && f == flip ? .06f : 0) - i * .02f - (f == 0 ? 0 : .2f);
                if (s > bs) { bs = s; best = t; bf = f; }
            }
        }
        if (told && best != null && (best != track || bf != flip)) android.util.Log.i("nxnative", "course map: " + best.name + ", way round " + bf + ", " + Math.round(100 * share(best, bf)) + " % of the racers' places on its road");
        track = best; flip = bf;
    }

    // ---------- Drawing ----------
    /** The map inside l, t, rr, b; false when there is no track to show yet */
    boolean draw(Canvas c, float l, float t, float rr, float b, float d, long now) {
        float dt = Math.min(2000, Math.max(1, now - drawnAt)) / 1000f, k = 1 - (float) Math.exp(-dt / .07f); drawnAt = now;
        for (Racer q : racers) if (q != null) { q.su += (q.u - q.su) * k; q.sv += (q.v - q.sv) * k; }
        zoom += ((close && mode == RACE ? 2.4f : 1) - zoom) * (1 - (float) Math.exp(-dt / .12f));
        boolean roam = mode == ROAM, race = mode == RACE && track != null;
        float pad = 20 * d, w = rr - l - 2 * pad, h = b - t - 2 * pad;
        float mh = Math.min(h, w / aspect), mw = mh * aspect, x = (l + rr - mw) / 2, y = (t + b - mh) / 2;
        Racer me = you();
        c.save();
        if (zoom > 1.01f && me != null) {
            float z = (zoom - 1) / 1.4f, mx = x + me.su * mw, my = y + me.sv * mh;
            c.translate(((l + rr) / 2 - mx) * z, ((t + b) / 2 - my) * z); c.scale(zoom, zoom, mx, my);
        }
        float s = 1 / zoom * (1 + (zoom - 1) * .35f);   // markers and edges grow less than the map
        if (roam) {
            float side = Math.min(rr - l, b - t) - 24 * d, cx = (l + rr) / 2, cy = (t + b) / 2;
            p.setStyle(Paint.Style.FILL); p.setColor(0xFF1D2333); c.drawCircle(cx, cy, side / 2, p); p.setStyle(Paint.Style.STROKE); p.setColor(0x26FFFFFF); p.setStrokeWidth(1.2f * d);
            for (int i = 1; i < 3; i++) c.drawCircle(cx, cy, side * i / 6, p);
            c.drawLine(cx - side / 2, cy, cx + side / 2, cy, p); c.drawLine(cx, cy - side / 2, cx, cy + side / 2, p);
            p.setStrokeWidth(2 * d); p.setColor(EDGE); c.drawCircle(cx, cy, side / 2, p); p.setStyle(Paint.Style.FILL); x = cx - side / 2; y = cy - side / 2; mw = mh = side;
        } else if (race) {
            float pw = track.pic.getWidth(), ph = track.pic.getHeight(), fu = (flip & 1) != 0 ? -1 : 1, fv = (flip & 2) != 0 ? -1 : 1;
            float a0 = lay[0] * fu * mw / pw, a1 = lay[1] * fv * mw / ph, b0 = lay[2] * fu * mh / pw, b1 = lay[3] * fv * mh / ph;
            cells[0] = a0; cells[1] = a1; cells[2] = x + mw / 2 - a0 * pw / 2 - a1 * ph / 2; cells[3] = b0; cells[4] = b1; cells[5] = y + mh / 2 - b0 * pw / 2 - b1 * ph / 2; cells[6] = cells[7] = 0; cells[8] = 1;
            Bitmap whole = track.edged(2.2f * d / Math.max(.05f, (float) Math.hypot(a0, b0)));
            c.save(); place.setValues(cells); c.concat(place); c.drawBitmap(whole, -track.room, -track.room, pic); c.restore();
        }
        for (int pass = 0; pass < 2; pass++) for (Racer q : racers) {
            if (q == null || q == me || now - q.seen > 350 || (q.kind != 0) != (pass == 1)) continue;
            marker(c, q, x + q.su * mw, y + q.sv * mh, (q.face != null ? q.kind == 0 ? 9.5f : 7 : q.kind == 0 ? 5 : 5.5f) * d * s, 0xFFFFFFFF, d * s);
        }
        if (me != null && now - me.seen <= 350) {
            float qx = x + me.su * mw, qy = y + me.sv * mh, rad = (me.face != null ? 14 : 9) * d * s;
            if (race && me.aimed) {   // which way the player goes: a point on the ring
                c.save(); c.translate(qx, qy); c.rotate((float) Math.toDegrees(me.dir));
                for (int i = 0; i < 2; i++) { float a = rad + (i == 0 ? 4.5f : 2.5f) * d * s, tip = a + (i == 0 ? 8.5f : 7) * d * s; p.setColor(i == 0 ? INK : YOU); path.reset(); path.moveTo(0, -tip); path.lineTo(a * .62f, -a * .72f); path.lineTo(-a * .62f, -a * .72f); path.close(); c.drawPath(path, p); }
                c.restore();
            }
            marker(c, me, qx, qy, rad, YOU, d * s * 1.35f);
        }
        c.restore();
        return roam || race;
    }
    /** A round marker: a dark edge, a ring, then the face or a colour */
    private void marker(Canvas c, Racer q, float x, float y, float rad, int ring, float d) {
        p.setColor(INK); c.drawCircle(x, y, rad + 2.6f * d, p); p.setColor(ring); c.drawCircle(x, y, rad + 1.5f * d, p);
        p.setColor(q.kind != 0 ? SHELL : q.face != null ? 0xFF2A3145 : ring == YOU ? YOU : RIVAL); c.drawCircle(x, y, rad, p);
        if (q.face == null) return;
        path.reset(); path.addCircle(x, y, rad, Path.Direction.CW); r.set(x - rad * 1.04f, y - rad * 1.04f, x + rad * 1.04f, y + rad * 1.04f);
        c.save(); c.clipPath(path); c.drawBitmap(q.face, null, r, pic); c.restore();
    }
}
