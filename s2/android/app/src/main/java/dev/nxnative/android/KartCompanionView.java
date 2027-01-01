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
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Mario Kart World's companion for the second screen: the whole course with every racer on it (KartMap), and beside it the race: the place and how it went, the lap, the coins, the
 * items held, what comes from behind, the lap times. All of it is drawn here from what the game itself holds: where its map icons are (Native.kartMap), its HUD's own numbers and the
 * names of the pictures it shows (Native.kartHud); the pictures are read from the player's own game file. Nothing is copied off the picture and nothing of the game is changed.
 * From Alpine 2.0.840 (GPL-3.0-or-later; s2/android/NOTICE.md), without the buttons it has for the game's own settings: this page only shows.
 */
final class KartCompanionView extends View {
    /** Mario Kart World, the one game this page can read */
    private static final String GAME = "0400C3F00006E000";
    /** The game's choice of this page over the lower screen's usual one (Prefs.gameKey) */
    static final String CHOICE = "race_map";
    static boolean has(String titleId) { return GAME.equals(titleId); }
    /** This page is the one to show: on until the player leaves it, or keeps the lower screen black */
    static boolean wanted(Context c, String titleId) { return has(titleId) && Prefs.of(c).getBoolean(Prefs.gameKey(CHOICE, titleId), Prefs.lowerScreen(c) != Prefs.LOWER_OFF); }
    static void want(Context c, String titleId, boolean on) { Prefs.of(c).edit().putBoolean(Prefs.gameKey(CHOICE, titleId), on).apply(); }
    /** The test build's look at this page on a phone with one screen: over the lower half of the game (GameActivity.raceMapTest). Never in a build for players: only this package answers */
    static boolean test(Context c, String titleId) {
        if (!GameMaps.has(titleId) || !"dev.threedecker.nx.test".equals(c.getPackageName())) return false;
        try { return "1".equals(Class.forName("android.os.SystemProperties").getMethod("get", String.class, String.class).invoke(null, "debug.tdx.racemap", "")); }
        catch (ReflectiveOperationException | RuntimeException | LinkageError e) { return false; }
    }

    private static final int BACK = 0xFF0A0D16, PANEL = 0xFF141926, WELL = 0xFF0B0F19, LINE = 0x1AFFFFFF, TEXT = 0xFFF6F7FB, SOFT = 0xFF97A1BA, DIM = 0xFF4A5470, HOT = 0xFFFFB627, INK = 0xFF10131C, ALARM = 0xFFFF4D4D, GOOD = 0xFF5BE09A;
    private static final int TICK_MS = 33;   // 30 pictures a second: the game needs the GPU more than the map does
    private static final String LAYOUT = "Layout/", FILE = ".Nin_Ounce_NVN2.", INSIDE = "#timg/__Combined.bntx#", COIN = LAYOUT + "Coin_00" + FILE + "blarc.zs" + INSIDE + "Coin_00";
    static final int FULL_COINS = 20;
    /** The items by the number in their picture's name (IconItem.005) */
    private static final String[] ITEMS = {"0Banana", "1Green Shell", "2Red Shell", "3Mushroom", "4Super Star", "5Lightning", "6Triple Bananas", "7Triple Green Shells", "8Triple Red Shells", "9Triple Mushrooms", "10Golden Mushroom", "11Bob-omb",
        "13Spiny Shell", "14Bullet Bill", "16Coin Shell", "22Feather", "25Fire Flower", "26Coin", "27Super Horn", "28Boo", "31Boomerang", "32Ice Flower", "34Mega Mushroom", "38Kamek", "39? Block", "40Hammer", "41Blooper",
        "100Two Bananas", "101Two Green Shells", "102Two Red Shells", "103Two Mushrooms"};
    /** The racers whose names in the game's files are not the ones players know */
    private static final String[] RACERS = {"BabyDaisy", "BabyLuigi", "BabyMario", "BabyPeach", "BabyRosetta=Baby Rosalina", "Basabasa=Swoop", "Bull=Chargin' Chuck", "Catherine=Birdo", "Choropoo=Monty Mole", "Cow", "Crab=Sidestepper", "DK=Donkey Kong", "Daisy",
        "FishBone=Fish Bone", "Gabon=Spike", "Hacchin=Para-Biddybud", "HammerBros=Hammer Bro", "Hanachan=Wiggler", "Heyho=Shy Guy", "Jugem=Lakitu", "Karon=Dry Bones", "KingTeresa=King Boo", "Kinopico=Toadette", "Kinopio=Toad", "KoopaJr=Bowser Jr.", "Koopa=Bowser", "Kuribo=Goomba",
        "Luigi", "Mario", "Monte=Pianta", "Nokonoko=Koopa Troopa", "PackunFlower=Piranha Plant", "Pauline", "Peach", "Penguin", "Poihana=Cataquack", "Poo=Rocky Wrench", "Pukupuku=Cheep Cheep", "Rosetta=Rosalina", "Sambo=Pokey", "Snowman", "Teren=Peepa", "Totten=Coin Coffer",
        "Tuccondor=Conkdor", "Waluigi", "Wario", "Yoshi"};

    private final String titleId;
    private final SharedPreferences prefs;
    private final float d;
    private final Paint pic = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG), p = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF r = new RectF(); private final Path clip = new Path(), shape = new Path();
    final KartMap map = new KartMap();
    private final float[] nums = new float[310];
    private final float[] rate = new float[8];
    private int frames = -1; private long polled, looked;
    private boolean running; boolean info;
    private final Runnable leave;   // to the lower screen's usual page

    // the race's HUD as last read
    int place, lap, laps, coins = -1; String[] items = {}; String behind = "", clock = "";
    private long hudAt = -100000, behindAt = -100000, placeAt, coinAt;
    private int placeWas, coinWas; private boolean fresh = true; private long waitFrom, raceFrom, aloneFrom; boolean off;   // fresh: no place seen since the map was last away; the map there without one, since when
    // aloneFrom: since when a race's place is shown without a map; off: long enough to be the game's own Minimap setting (pause, X, Settings), which the game keeps from then on. Its map is not
    // drawn then, and all of this screen hung on it: a tester's stayed empty from a pause on, through restarts and with the companion turned off and on
    // the race so far: the place now and then, and the laps by this device's clock (none for a lap whose start was not seen; the time the HUD was gone, a pause, does not count)
    final int[] went = new int[120]; int nwent; private long wentAt, lapFrom; long lapLast, lapBest;
    private final HashMap<String, Bitmap> pics = new HashMap<>(); private final HashSet<String> none = new HashSet<>(), asked = new HashSet<>();   // on the view's thread
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final ExecutorService LOAD = Executors.newSingleThreadExecutor(q -> { Thread t = new Thread(q, "kart-pictures"); t.setDaemon(true); t.setPriority(Thread.MIN_PRIORITY); return t; });

    private static final class Hit { final RectF r = new RectF(); String says; Runnable run; }
    private final List<Hit> hits = new ArrayList<>();
    private Hit down;

    private final Runnable tick = new Runnable() { @Override public void run() { live(); if (running) postDelayed(this, TICK_MS); } };

    KartCompanionView(Context c, String titleId, Runnable leave) {
        super(c);
        this.leave = leave;
        this.titleId = titleId;
        prefs = Prefs.of(c);
        d = getResources().getDisplayMetrics().density;
        info = prefs.getBoolean(key("info"), true);
        map.close = prefs.getBoolean(key("close"), false);
        setContentDescription(t("Race map: every racer on the course, your place, lap, coins and items"));
    }
    private String key(String k) { return Prefs.gameKey(CHOICE + "_" + k, titleId); }
    private final HashMap<String, String> said = new HashMap<>();
    /** A text in the app's language, looked up once: this page draws its words 30 times a second */
    private String t(String en) { String s = said.get(en); if (s == null) said.put(en, s = S2Hooks.t(getContext(), en)); return s; }
    private String t(String en, Object v) { return t(en).replace("{}", String.valueOf(v)); }

    // ---------- The game ----------
    @Override public void onVisibilityAggregated(boolean visible) { super.onVisibilityAggregated(visible); run(visible && isAttachedToWindow()); }
    @Override protected void onAttachedToWindow() { super.onAttachedToWindow(); run(isShown()); }
    @Override protected void onDetachedFromWindow() { run(false); super.onDetachedFromWindow(); }
    private void run(boolean on) {
        if (on == running) return;
        running = on; removeCallbacks(tick);
        if (on) post(tick);
    }
    private void live() {
        if (Os.getenv("NX_BUILD_TAG") == null) return;   // the game is still being checked: no host yet (Native.start sets it)
        long now = SystemClock.elapsedRealtime(); int was = map.mode;
        boolean on = map.take(nums, Native.kartMap(nums), now);
        if (now - looked > 95) { looked = now; hud(Native.kartHud(), now); }
        if (now - polled > 500) {
            polled = now; courses();
            boolean ok = Native.fps(rate); frames = !ok ? -1 : Math.round(rate[3] == 1 ? rate[1] : rate[0]);
            invalidate();
        }
        if (on || was != map.mode) { invalidate(); if (getContext() instanceof ThorLowerScreen) ((ThorLowerScreen) getContext()).drew(); }   // the race's map: the page is in use (GuardCover)
    }
    /** What the race's HUD says now. A part that is gone for a moment (an animation, a pause) keeps its last value while the race's map is on screen */
    void hud(String s, long now) {
        if (map.mode != KartMap.NONE) { aloneFrom = 0; off = false; }
        if (map.mode == KartMap.NONE) { fresh = true; waitFrom = 0; if (now - hudAt > 120000) reset(); }   // (a pause hides the map too: the race goes on after it)
        if (s == null || s.isEmpty()) return;
        int pl = 0, la = 0, ls = 0, co = -1; String[] it = {}; String be = "", cl = "";
        for (String w : s.split(" ")) {
            int e = w.indexOf('='); if (e <= 0) continue;
            String k = w.substring(0, e), v = w.substring(e + 1); if (v.isEmpty()) continue;
            try {
                switch (k) {
                    case "place": pl = Integer.parseInt(v); break;
                    case "lap": { int c = v.indexOf('/'); la = Integer.parseInt(c > 0 ? v.substring(0, c) : v); if (c > 0) ls = Integer.parseInt(v.substring(c + 1)); break; }
                    case "coins": co = Integer.parseInt(v); break;
                    case "items": it = v.split(","); break;
                    case "behind": be = v; break;
                    case "time": cl = v; break;
                    case "faces": for (String f : v.split(",")) { int m = f.indexOf(':'); if (m > 0) { String n = f.substring(m + 1); map.face(Integer.parseInt(f.substring(0, m)), picture(file(n)), racer(n)); } } break;
                    default: break;
                }
            } catch (NumberFormatException x) { /* not this one */ }
        }
        if (!be.isEmpty()) { behind = be; behindAt = now; } else if (now - behindAt > 500) behind = "";
        // a race begins: its map is there for some seconds (the countdown), then the place shows up
        if (map.mode == KartMap.RACE && pl == 0 && waitFrom == 0) waitFrom = now;
        if (fresh && place > 0 && waitFrom > 0 && now - waitFrom > 2000) reset();   // (the last race's)
        if (pl > 0) { if (fresh && waitFrom > 0 && now - waitFrom > 2000 && la <= 1) { reset(); raceFrom = lapFrom = hudAt = now; } fresh = false; waitFrom = 0; }
        if (pl == 0 && la == 0 && co < 0) return;   // the HUD is not on screen
        long gap = now - hudAt; hudAt = now;
        if (map.mode == KartMap.NONE && pl > 0 && (la > 0 || co >= 0)) {
            if (aloneFrom == 0 || gap > 1500) aloneFrom = now;
            else if (!off && now - aloneFrom > 8000) { off = true; Native.note("[nxlaunch] race map: a race without the game's map: its Minimap setting is off"); }
        }
        if (gap > 700) { if (lapFrom > 0) lapFrom += gap; if (raceFrom > 0) raceFrom += gap; }   // (a pause)
        if (la > 0 && la < lap || pl > 0 && ls > 0 && laps > 0 && ls != laps) { long from = raceFrom; reset(); hudAt = now; if (la == 1 && now - from < 3000) raceFrom = lapFrom = from; }   // another race
        if (la > 0) {
            if (lap > 0 && la == lap + 1) { if (lapFrom > 0) { lapLast = now - lapFrom; if (lapBest == 0 || lapLast < lapBest) lapBest = lapLast; } lapFrom = now; }
            else if (lap > 0 && la != lap) lapFrom = 0;
            lap = la; laps = Math.max(ls, 0);
        }
        if (pl > 0) {
            if (place > 0 && pl != place) { placeWas = place; placeAt = now; }
            place = pl;
            if (now - wentAt > 1000) { wentAt = now; if (nwent == went.length) { for (int i = 0; i < went.length / 2; i++) went[i] = went[2 * i + 1]; nwent /= 2; } went[nwent++] = pl; }
        }
        if (co >= 0) { if (coins >= 0 && co != coins) { coinWas = coins; coinAt = now; } coins = co; }
        items = it; clock = cl;
    }
    private void reset() { place = lap = laps = nwent = placeWas = 0; coins = -1; items = new String[0]; behind = clock = ""; lapFrom = lapLast = lapBest = raceFrom = 0; placeAt = coinAt = 0; }
    /** Where one of the game's pictures is in its files, by the name of the texture */
    static String file(String tex) {
        int c = tex.indexOf('^'); String n = c > 0 ? tex.substring(0, c) : tex;
        return n.startsWith("Icon") ? LAYOUT + "IconItem_00" + FILE + "blarc.zs" + INSIDE + n : LAYOUT + n + FILE + "bntx.zs";
    }
    static String item(String tex) {
        int a = tex.indexOf('.'), c = tex.indexOf('^'); if (tex.startsWith("IconFood")) return "Dash Food"; if (a < 0) return "";
        try { String k = String.valueOf(Integer.parseInt(tex.substring(a + 1, c > a ? c : tex.length()))); for (String s : ITEMS) if (s.startsWith(k) && !Character.isDigit(s.charAt(k.length()))) return s.substring(k.length()); } catch (NumberFormatException e) { /* no item of ours */ }
        return "";
    }
    /** A racer's name from its picture's: MapIcon_Driver_KinopioRacing_00 is Toad */
    static String racer(String tex) {
        String[] w = tex.split("_"); if (w.length < 3 || !w[1].startsWith("Driver")) return ""; String best = "";
        for (String s : RACERS) { int e = s.indexOf('='); String k = e > 0 ? s.substring(0, e) : s; if (w[2].startsWith(k) && k.length() > (best.indexOf('=') > 0 ? best.indexOf('=') : best.length())) best = s; }
        return best.isEmpty() ? words(w[2]) : best.indexOf('=') > 0 ? best.substring(best.indexOf('=') + 1) : words(best);
    }
    /** A course's name from its map's file: MiniMap_Race_DKPass_A_00 is DK Pass */
    static String course(String file) {
        String n = file.substring(file.lastIndexOf('/') + 1); int c = n.indexOf('.'); if (c > 0) n = n.substring(0, c); String best = "";
        for (String w : n.split("_")) if (w.length() > best.length() && !w.equals("MiniMap") && !w.startsWith("InterStage") && !w.equals("LongRally") && !w.equals("Battle") && !w.equals("Race")) best = w;
        return words(best.isEmpty() || best.equals("00") ? n : best);
    }
    private static String words(String s) { return s.replaceAll("(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ").replace(" To ", " to ").replace(" Of ", " of "); }
    /** One of the game's pictures, from its files; null until it is there, or where it cannot be read */
    private Bitmap picture(String path) {
        Bitmap b = pics.get(path); if (b != null || none.contains(path) || !asked.add(path)) return b;
        if (pics.size() > 120) { pics.clear(); none.clear(); asked.clear(); asked.add(path); }
        Context app = getContext().getApplicationContext();
        LOAD.execute(() -> { Bitmap n = KartPictures.cut(app, path); UI.post(() -> { if (n != null) pics.put(path, n); else none.add(path); invalidate(); }); });
        return null;
    }
    private String courses = ""; private volatile String wanted = ""; private boolean opening;
    private final HashMap<String, KartMap.Track> kept = new HashMap<>();   // on the view's thread
    /** The map pictures of the courses the game opened last, read from its files when their names change (KartPictures keeps them decoded for the next time) */
    private void courses() {
        String s = Native.kartMaps(); if (s == null || s.equals(courses)) return;
        courses = wanted = s; String[] names = s.isEmpty() ? new String[0] : s.split("\n"); opening = names.length > 0;
        HashMap<String, KartMap.Track> had = new HashMap<>(kept); Context app = getContext().getApplicationContext();
        LOAD.execute(() -> {
            List<KartMap.Track> out = new ArrayList<>();
            for (int i = 0; i < names.length && s.equals(wanted); i++) {
                KartMap.Track t = had.get(names[i]);
                if (t == null) try { Bitmap b = KartPictures.cut(app, names[i]); if (b != null) t = new KartMap.Track(names[i], b); } catch (Throwable e) { android.util.Log.w("nxnative", "course map " + names[i] + ": " + e); }
                if (t == null) continue;
                out.add(t); boolean last = i == names.length - 1; KartMap.Track[] now = out.toArray(new KartMap.Track[0]);
                if (out.size() == 1 && !last) UI.post(() -> { if (s.equals(courses)) { map.tracks(now); invalidate(); } });   // the newest at once
            }
            UI.post(() -> { if (!s.equals(courses)) return; opening = false; kept.clear(); for (KartMap.Track t : out) kept.put(t.name, t); map.tracks(out.toArray(new KartMap.Track[0])); invalidate(); });
        });
    }

    // ---------- Drawing ----------
    private float dp(float v) { return v * d; }
    static int color(int place) { return place == 1 ? 0xFFFFCB3D : place == 2 ? 0xFFDCE4F2 : place == 3 ? 0xFFF0A265 : place <= 12 ? 0xFF6FC3FF : 0xFFB79CFF; }
    private void type(Typeface f, float size, int color, Paint.Align a) { p.setTypeface(f); p.setTextSize(size); p.setColor(color); p.setTextAlign(a); }
    private static final Typeface NUM = Typeface.create("sans-serif-condensed", Typeface.BOLD), BIG = Typeface.create("sans-serif-condensed", Typeface.BOLD_ITALIC);
    private static Typeface big() { return BIG; }
    private static Typeface num() { return NUM; }
    @Override protected void onDraw(Canvas c) {
        float w = getWidth(), h = getHeight(), pad = dp(8), gap = dp(8), bar = dp(40);
        hits.clear(); c.drawColor(BACK);
        long now = SystemClock.elapsedRealtime(); boolean race = map.mode == KartMap.RACE, beside = info && (map.mode != KartMap.NONE ? race || place > 0 || lap > 0 || coins >= 0 : place > 0 && now - hudAt < 3000);   // (nothing to tell outside a race: the map has the room)
        float top = pad, bottom = h - bar - pad - dp(4), side = beside ? dp(140) : 0, right = w - pad - (beside ? side + gap : 0);
        // the map, with the course's name on it
        card(c, pad, top, right, bottom);
        c.save(); clip.reset(); r.set(pad, top, right, bottom); clip.addRoundRect(r, dp(16), dp(16), Path.Direction.CW); c.clipPath(clip);
        String say = null, sub = null, tip = null;
        if (map.mode == KartMap.NONE) { say = off ? t("The game's minimap is off") : t("Ready when you are"); sub = off ? t("This map follows it, so it's hidden too") : t("The course shows up here when a race starts"); tip = off ? t("Pause, press X, then turn Minimap on") : t("No map in a race? Pause, press X, turn Minimap on"); }
        else if (!map.draw(c, pad, top + dp(race ? 20 : 0), right, bottom - dp(race ? 14 : 0), d, now)) say = opening ? t("Opening the course map") : t("No map for this course");
        c.restore();
        if (say != null) { type(big(), dp(19), sub != null ? TEXT : SOFT, Paint.Align.CENTER); fit(c, say, (pad + right) / 2, (top + bottom) / 2 - dp(sub != null ? 4 : -6), right - pad - dp(24)); if (sub != null) { type(num(), dp(12.5f), SOFT, Paint.Align.CENTER); fit(c, sub, (pad + right) / 2, (top + bottom) / 2 + dp(16), right - pad - dp(24)); }
            if (tip != null) { type(num(), dp(12.5f), off ? HOT : SOFT, Paint.Align.CENTER); fit(c, tip, (pad + right) / 2, (top + bottom) / 2 + dp(38), right - pad - dp(24)); } }
        if (map.mode != KartMap.NONE) {
            String name = race ? map.track == null ? "" : course(map.track.name) : t("Free roam"); int n = map.racers(now);
            type(num(), dp(11), SOFT, Paint.Align.RIGHT); String many = n > 1 ? t(race ? "{} racers" : "{} near you", n) : ""; float mw = p.measureText(many); c.drawText(many, right - dp(12), top + dp(20), p);
            type(big(), dp(15), TEXT, Paint.Align.LEFT); fit(c, name, pad + dp(12), top + dp(21), right - pad - mw - dp(34));
        }
        if (race) { hit(pad, top, right, bottom, t(map.close ? "Whole track" : "Close to you"), this::zoom); foot(c, pad, right, bottom, now); }
        if (beside) panel(c, right + gap, top, w - pad, bottom, now, race);
        // the controls
        float y0 = h - bar - dp(2), y1 = h - dp(6), x = pad;
        x = chip(c, x, y0, y1, t("Follow me"), map.close, t(map.close ? "Whole track" : "Close to you"), this::zoom) + dp(6);
        x = chip(c, x, y0, y1, t(info ? "Map only" : "Race info"), false, t(info ? "Map only" : "Race info"), () -> { info = !info; prefs.edit().putBoolean(key("info"), info).apply(); invalidate(); }) + dp(6);
        chip(c, x, y0, y1, t("Stats and apps"), false, t("Stats and apps"), leave);
        if (frames >= 0) { type(num(), dp(11), SOFT, Paint.Align.RIGHT); float m = mid(y0, y1); c.drawText("fps", w - pad - dp(2), m, p); float fw = p.measureText("fps"); type(big(), dp(20), frames >= 55 ? GOOD : TEXT, Paint.Align.RIGHT); c.drawText(String.valueOf(frames), w - pad - fw - dp(6), mid(y0, y1), p); }
    }
    /** At the map's foot: a warning while the game shows one, else who is nearest */
    private void foot(Canvas c, float l, float rr, float b, long now) {
        float hh = dp(30), y = b - dp(8) - hh, x = l + dp(8);
        if (!behind.isEmpty()) {
            String n = item(behind), s = n.isEmpty() ? t("Something is behind you!") : t("{} behind you!", t(n)); Bitmap m = picture(file(behind));
            float beat = .5f + .5f * (float) Math.sin(now / 90.0);
            type(big(), dp(14), 0xFFFFFFFF, Paint.Align.LEFT); float wd = Math.min(rr - l - dp(16), p.measureText(s) + dp(48)); r.set(x, y, x + wd, y + hh);
            p.setColor(mix(0xFFB3202A, ALARM, beat)); c.drawRoundRect(r, hh / 2, hh / 2, p); if (m != null) image(c, m, x + dp(4), y - dp(3), x + dp(40), y + hh + dp(3));
            p.setColor(0xFFFFFFFF); fit(c, s, x + dp(m != null ? 40 : 14), mid(y, y + hh), wd - dp(m != null ? 50 : 24)); return;
        }
        KartMap.Racer q = map.nearest(now); if (q == null || q.name.isEmpty()) return;
        type(num(), dp(12), TEXT, Paint.Align.LEFT); String s = t("Nearest: {}", q.name); hh = dp(24); y = b - dp(8) - hh; float wd = Math.min(rr - l - dp(16), p.measureText(s) + dp(q.face != null ? 38 : 20)); r.set(x, y, x + wd, y + hh);
        p.setColor(0xD90B0F19); c.drawRoundRect(r, hh / 2, hh / 2, p); if (q.face != null) image(c, q.face, x + dp(3), y + dp(1), x + dp(25), y + hh - dp(1));
        p.setColor(TEXT); fit(c, s, x + dp(q.face != null ? 29 : 10), mid(y, y + hh), wd - dp(q.face != null ? 36 : 18));
    }
    /** The race beside the map, always laid out the same: a part that is not known yet is only dim */
    private void panel(Canvas c, float l, float t, float rr, float b, long now, boolean race) {
        card(c, l, t, rr, b); float in = dp(12), x0 = l + in, x1 = rr - in, u = (b - t) / dp(320), y = t;
        // the place, on a slanted plate in its colour, and how it went below it
        float ph = dp(82) * u; int col = place > 0 ? color(place) : 0xFF232A3C; float pop = place > 0 && now - placeAt < 500 && placeAt > 0 ? 1 - (now - placeAt) / 500f : 0, cut = dp(16);
        c.save(); clip.reset(); r.set(l, t, rr, b); clip.addRoundRect(r, dp(16), dp(16), Path.Direction.CW); c.clipPath(clip);
        shape.reset(); shape.moveTo(l, y); shape.lineTo(rr, y); shape.lineTo(rr, y + ph - cut); shape.lineTo(l, y + ph); shape.close(); p.setColor(mix(col, 0xFFFFFFFF, .5f * pop)); c.drawPath(shape, p);
        p.setColor(0x16000000); for (int i = 0; i < 3; i++) { float sx = rr - dp(16 + 15 * i); shape.reset(); shape.moveTo(sx, y); shape.lineTo(sx + dp(7), y); shape.lineTo(sx + dp(7) - ph * .35f, y + ph); shape.lineTo(sx - ph * .35f, y + ph); shape.close(); c.drawPath(shape, p); }
        c.restore();
        if (place > 0) {
            String s = String.valueOf(place), o = t("Position").equals("Position") ? ordinal(place) : "\u00ba"; float size = dp(66) * u; type(big(), size, INK, Paint.Align.LEFT); float sw = p.measureText(s), base = y + ph * .47f + size * .36f; c.drawText(s, x0 - dp(2), base, p);
            p.setTextSize(size * .40f); c.drawText(o, x0 + sw, base - size * .30f, p);
            if (placeAt > 0 && now - placeAt < 4000 && placeWas != place) { int up = placeWas - place; type(big(), dp(15) * u, INK, Paint.Align.RIGHT); arrow(c, x1 - p.measureText(String.valueOf(Math.abs(up))) - dp(8), y + dp(17) * u, dp(5), up > 0); c.drawText(String.valueOf(Math.abs(up)), x1, y + dp(22) * u, p); }
        } else { type(big(), dp(22) * u, DIM, Paint.Align.LEFT); fit(c, t("Position"), x0, y + ph * .5f, x1 - x0); }
        y += ph; went(c, x0, y + dp(2) * u, x1, y + dp(26) * u); y += dp(34) * u;
        // the lap: one bar for each
        rule(c, x0, x1, y); label(c, t("LAP"), x0, y + dp(16) * u, lap > 0);
        type(big(), dp(19) * u, lap > 0 ? TEXT : DIM, Paint.Align.RIGHT); c.drawText(lap == 0 ? "\u2013" : laps > 0 ? lap + "/" + laps : String.valueOf(lap), x1, y + dp(20) * u, p);
        int n = laps > 0 && laps <= 9 ? laps : 3; float g = dp(3), bw = (x1 - x0 - g * (n - 1)) / n;
        for (int i = 0; i < n; i++) { r.set(x0 + i * (bw + g), y + dp(27) * u, x0 + i * (bw + g) + bw, y + dp(32) * u); p.setColor(lap == 0 ? 0xFF232A3C : i < lap - 1 ? TEXT : i == lap - 1 ? HOT : 0xFF2B3349); c.drawRoundRect(r, dp(2.5f), dp(2.5f), p); }
        y += dp(40) * u;
        // the coins, up to the twenty that count
        rule(c, x0, x1, y); Bitmap cm = coins >= 0 ? picture(COIN) : null; float cs = dp(20) * u, cy = y + dp(16) * u; boolean full = coins >= FULL_COINS;
        if (cm != null) image(c, cm, x0 - dp(3), cy - cs * .62f, x0 - dp(3) + cs * 1.24f, cy + cs * .62f); else { p.setColor(coins < 0 ? 0xFF232A3C : HOT); c.drawCircle(x0 + cs / 2, cy, cs / 2, p); }
        type(big(), dp(19) * u, coins < 0 ? DIM : full ? HOT : TEXT, Paint.Align.LEFT); String ct = coins < 0 ? "\u2013" : String.valueOf(coins); c.drawText(ct, x0 + cs + dp(8), y + dp(23) * u, p);
        if (coinAt > 0 && now - coinAt < 1200) { int by = coins - coinWas; float fade = 1 - (now - coinAt) / 1200f; type(big(), dp(14) * u, mix(PANEL, by > 0 ? GOOD : ALARM, Math.min(1, fade * 2)), Paint.Align.RIGHT); c.drawText((by > 0 ? "+" : "\u2212") + Math.abs(by), x1, y + dp(22) * u, p); }
        else if (full) { type(num(), dp(11) * u, HOT, Paint.Align.RIGHT); c.drawText(t("TOP SPEED"), x1, y + dp(21) * u, p); }
        r.set(x0, y + dp(30) * u, x1, y + dp(35) * u); p.setColor(0xFF232A3C); c.drawRoundRect(r, dp(2.5f), dp(2.5f), p);
        if (coins > 0) { r.right = x0 + (x1 - x0) * Math.max(.05f, Math.min(1, coins / (float) FULL_COINS)); p.setColor(HOT); c.drawRoundRect(r, dp(2.5f), dp(2.5f), p); }
        y += dp(43) * u;
        // the items: the one used next is the large one
        rule(c, x0, x1, y); float s1 = dp(62) * u, s2 = dp(44) * u, iy = y + dp(8) * u; String i1 = items.length > 0 ? items[0] : "", i2 = items.length > 1 ? items[1] : "";
        slot(c, x0, iy, s1, i1, true); slot(c, x1 - s2, iy + s1 - s2, s2, i2, false);
        String nm = i1.isEmpty() ? t(race && place > 0 ? "No item" : "Your items") : t(item(i1)); type(num(), dp(12) * u, i1.isEmpty() ? DIM : TEXT, Paint.Align.LEFT); fit(c, nm, x0, iy + s1 + dp(15) * u, x1 - x0);
        y = iy + s1 + dp(21) * u;
        // the clock: a time trial's own, else the laps
        rule(c, x0, x1, y); float base = y + dp(19) * u; String k = "LAP TIME", v = "\u2013"; boolean known = true;
        if (!clock.isEmpty()) { k = "TIME"; v = clock; } else if (lapLast > 0 && now - lapFrom < 6000) { k = lapLast == lapBest && lap > 2 ? "BEST LAP" : "LAST LAP"; v = time(lapLast); } else if (lap > 0 && lapFrom > 0) v = time(now - lapFrom); else if (raceFrom > 0) { k = "RACE TIME"; v = time(now - raceFrom); } else known = false;
        label(c, t(k), x0, base - dp(2), known); type(big(), dp(15) * u, known ? k.equals("BEST LAP") ? GOOD : TEXT : DIM, Paint.Align.RIGHT); c.drawText(v, x1, base, p);
        if (lapLast > 0 && y + dp(36) * u < b) { type(num(), dp(11) * u, SOFT, Paint.Align.LEFT); c.drawText(t("Best"), x0, y + dp(34) * u, p); p.setTextAlign(Paint.Align.RIGHT); c.drawText(time(lapBest), x1, y + dp(34) * u, p); }
    }
    static String time(long ms) { return String.format(java.util.Locale.ROOT, "%d:%04.1f", ms / 60000, (ms / 100 * 100 % 60000) / 1000f); }
    /** The place over the race, the first at the top */
    private void went(Canvas c, float l, float t, float rr, float b) {
        if (nwent < 3) return;
        int worst = 4; for (int i = 0; i < nwent; i++) worst = Math.max(worst, went[i]);
        float dx = (rr - l) / Math.max(20, nwent - 1), hh = b - t, x = l, y = t; shape.reset();
        for (int i = 0; i < nwent; i++) { x = l + i * dx; y = t + dp(3) + (hh - dp(6)) * (went[i] - 1) / (worst - 1f); if (i == 0) shape.moveTo(x, y); else shape.lineTo(x, y); }
        p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(dp(2)); p.setStrokeJoin(Paint.Join.ROUND); p.setStrokeCap(Paint.Cap.ROUND); p.setColor(color(place)); c.drawPath(shape, p); p.setStyle(Paint.Style.FILL); c.drawCircle(x, y, dp(3.2f), p);
    }
    private void slot(Canvas c, float x, float y, float s, String it, boolean next) {
        r.set(x, y, x + s, y + s); float q = s * .26f; p.setColor(WELL); c.drawRoundRect(r, q, q, p); boolean on = !it.isEmpty();
        float e = dp(next && on ? 2 : 1.2f); r.inset(e / 2, e / 2); p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(e); p.setColor(on ? next ? HOT : 0x66FFFFFF : 0x1FFFFFFF); c.drawRoundRect(r, q, q, p); p.setStyle(Paint.Style.FILL);
        Bitmap m = on ? picture(file(it)) : null; float in = s * .08f; if (m != null) image(c, m, x + in, y + in, x + s - in, y + s - in);
    }
    private void arrow(Canvas c, float x, float y, float s, boolean up) { float k = up ? -s : s; shape.reset(); shape.moveTo(x, y + k); shape.lineTo(x + s, y - k * .7f); shape.lineTo(x - s, y - k * .7f); shape.close(); c.drawPath(shape, p); }
    static String ordinal(int n) { int t = n % 100; if (t >= 11 && t <= 13) return "th"; switch (n % 10) { case 1: return "st"; case 2: return "nd"; case 3: return "rd"; default: return "th"; } }
    private void image(Canvas c, Bitmap m, float l, float t, float rr, float b) {
        float s = Math.min((rr - l) / m.getWidth(), (b - t) / m.getHeight()), w = m.getWidth() * s / 2, h = m.getHeight() * s / 2, x = (l + rr) / 2, y = (t + b) / 2;
        r.set(x - w, y - h, x + w, y + h); c.drawBitmap(m, null, r, pic);
    }
    private static int mix(int a, int b, float k) { int o = 0; for (int s = 0; s < 32; s += 8) { int x = a >>> s & 255, y = b >>> s & 255; o |= Math.round(x + (y - x) * k) << s; } return o; }
    /** Words in the paint as it is, drawn smaller where they would be wider than room */
    private void fit(Canvas c, String s, float x, float y, float room) { float was = p.getTextSize(), w = p.measureText(s); if (w > room && w > 0) p.setTextSize(was * room / w); c.drawText(s, x, y, p); p.setTextSize(was); }
    private void rule(Canvas c, float l, float rr, float y) { p.setColor(LINE); c.drawRect(l, y, rr, y + Math.max(1, dp(.7f)), p); }
    private void label(Canvas c, String s, float x, float y, boolean on) { type(num(), dp(11), on ? SOFT : DIM, Paint.Align.LEFT); p.setLetterSpacing(.06f); c.drawText(s, x, y, p); p.setLetterSpacing(0); }
    private void card(Canvas c, float l, float t, float rr, float b) { r.set(l, t, rr, b); p.setStyle(Paint.Style.FILL); p.setColor(PANEL); c.drawRoundRect(r, dp(16), dp(16), p); }
    private float mid(float t, float b) { return (t + b) / 2 - (p.ascent() + p.descent()) / 2; }
    private float chip(Canvas c, float l, float t, float b, String s, boolean on, String says, Runnable run) {
        type(num(), dp(13), on ? INK : TEXT, Paint.Align.CENTER); float w = p.measureText(s) + dp(20); r.set(l, t, l + w, b); float q = r.height() * .32f;
        p.setColor(on ? HOT : 0xFF1C2233); c.drawRoundRect(r, q, q, p); p.setColor(on ? INK : TEXT); c.drawText(s, l + w / 2, mid(t, b), p);
        hit(l - dp(3), t - dp(6), l + w + dp(3), b + dp(6), says, run);
        return l + w;
    }
    private void hit(float l, float t, float rr, float b, String says, Runnable run) { Hit h = new Hit(); h.r.set(l, t, rr, b); h.says = says; h.run = run; hits.add(h); }
    private void zoom() { map.close = !map.close; prefs.edit().putBoolean(key("close"), map.close).apply(); invalidate(); }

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
