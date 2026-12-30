package dev.peanuts.ui;

import android.animation.ValueAnimator;
import android.app.Activity;
import android.app.ActivityManager;
import android.app.Application;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;

import java.time.LocalDateTime;

import dev.peanuts.PeanutsPrefs;

/**
 * 3DECKER-NX: the app dressed for the season (Season: Christmas from December 1 to January 6, New Year from December 31 to January 2), by the phone's date.
 * <ul>
 * <li>The phone's icon ({@link #icon}): one of MainActivity's three launcher aliases is on (Home, HomeChristmas, HomeNewYear). It changes only when the
 * season does, only while the app is in the background, never while a game or another of the app's processes runs, before the setup is over or while a page the
 * app opened in another app is in use ({@link Season#iconMayChange}): some launchers drop the icon
 * from the home screen when the alias changes. Settings › App › Look › Seasonal icon turns it off.</li>
 * <li>The logo in the app ({@link #logo}, {@link #over}): Christmas, Santa's hat, snow on the top layer and icicles; New Year, fireworks, a party hat and
 * the year's badge (the year drawn here, so it follows the date). The launch screen's icon ({@link #splash}, Android 13+): the same, still.</li>
 * <li>Home only (never a game, the :game process, nor the other consoles' screens): Christmas, snow behind the covers and lights under the top bar
 * (SeasonFx); New Year, fireworks each time the app is opened and the countdown card (SeasonCard) on December 31.</li>
 * </ul>
 * Settings › App › Look › Seasonal decoration: Automatic (the default: the dates, still in battery saver), Always on (moves in battery saver too) or Off.
 * Reduce motion and Android's animations off leave everything still. Settings › Developer › Preview season shows either season on any day.
 */
public final class Seasonal {
    private Seasonal() {}

    private static final String[] ALIASES = {"Home", "HomeChristmas", "HomeNewYear"};

    /** The season the app shows now (Season.NONE, CHRISTMAS, NEW_YEAR) */
    public static int now(Context c) {
        LocalDateTime t = LocalDateTime.now();
        return Season.shown(PeanutsPrefs.seasonMode(c), PeanutsPrefs.seasonPreview(c), t.getMonthValue(), t.getDayOfMonth());
    }

    /** The year New Year's decoration names */
    public static int year() {
        LocalDateTime t = LocalDateTime.now();
        return Season.year(t.getYear(), t.getMonthValue());
    }

    /** Whether the decoration moves: Android's animations on and motion not reduced; in battery saver or with the phone hot only with Always on */
    static boolean moving(Context c) {
        if (!ValueAnimator.areAnimatorsEnabled() || PeanutsPrefs.motionReduced(c)) return false;
        return PeanutsPrefs.seasonMode(c) == Season.ALWAYS || !Haptics.strained(c);
    }

    // ---- The logo ----

    /** The logo drawable (tdx_mark) with the season's decoration over it, or the plain one out of season */
    public static Drawable logo(Context c, int markId) {
        Drawable d = c.getDrawable(markId);
        int s = now(c);
        return s == Season.NONE || d == null ? d : new Logo(c, d, s);
    }

    /** The logo in the app (tdx_mark, 512 px) shows the 432 px icon's square from 56 to 376: its decoration is drawn in that space */
    private static final float WIN = 56f, ZOOM = 512f / 320f;

    private static final Paint BADGE = new Paint(Paint.ANTI_ALIAS_FLAG), YEAR = new Paint(Paint.ANTI_ALIAS_FLAG), RAY = new Paint(Paint.ANTI_ALIAS_FLAG);
    static {
        BADGE.setColor(0xFFF5C451);
        YEAR.setColor(0xFF1D1606);
        YEAR.setTextAlign(Paint.Align.CENTER);
        YEAR.setTextSize(32f);
        YEAR.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.BOLD));
        RAY.setStyle(Paint.Style.STROKE);
        RAY.setStrokeWidth(4f);
        RAY.setStrokeCap(Paint.Cap.ROUND);
    }
    private static final RectF PILL = new RectF(142, 316, 290, 366);
    // New Year's fireworks inside the app's logo: the design's three, moved in from the corners the logo's rounded square cuts
    private static final float[][] BURSTS = {{100, 104, 40}, {334, 106, 36}, {340, 316, 34}};
    private static final int[] BURST_COLORS = {0xFFF5C451, 0xFFB9A4F5, 0xFF5AA9FF};

    /** The season's decoration over the logo drawn in a size x size box at left, top (the box tdx_mark fills) */
    public static void over(Canvas cv, Context c, int season, float left, float top, float size) {
        if (season == Season.NONE || size <= 0f) return;
        cv.save();
        cv.translate(left, top);
        cv.scale(size / 512f, size / 512f);
        cv.clipRect(0, 0, 512, 512);
        cv.scale(ZOOM, ZOOM);
        cv.translate(-WIN, -WIN);
        if (season == Season.CHRISTMAS) {
            vector(cv, c, "tdx_season_snow", 0);
            vector(cv, c, "tdx_season_hat", 34);   // lower than on the icon: the logo in the app shows less above the top layer
        } else {
            for (int k = 0; k < BURSTS.length; k++) {
                float[] b = BURSTS[k];
                RAY.setColor(BURST_COLORS[k]);
                for (int i = 0; i < 12; i++) {
                    double a = i * Math.PI / 6;
                    float cx = b[0], cy = b[1], r = b[2];
                    cv.drawLine(cx + (float) Math.cos(a) * r * 0.35f, cy + (float) Math.sin(a) * r * 0.35f, cx + (float) Math.cos(a) * r, cy + (float) Math.sin(a) * r, RAY);
                }
            }
            vector(cv, c, "tdx_season_partyhat", 46);
            cv.drawRoundRect(PILL, 25, 25, BADGE);
            cv.drawText(Integer.toString(year()), 216, 352, YEAR);
        }
        cv.restore();
    }

    private static void vector(Canvas cv, Context c, String name, float down) {
        int id = Themes.id(c, name, "drawable");
        Drawable d = id == 0 ? null : c.getDrawable(id);
        if (d == null) return;
        d.setBounds(0, 0, 432, 432);
        cv.save();
        cv.translate(0, down);
        d.draw(cv);
        cv.restore();
    }

    /** tdx_mark with the season over it: the same size, so LogoSpark's current runs where it did */
    private static final class Logo extends Drawable {
        private final Context c;
        private final Drawable mark;
        private final int season;
        Logo(Context c, Drawable mark, int season) { this.c = c; this.mark = mark; this.season = season; }
        @Override protected void onBoundsChange(Rect b) { mark.setBounds(b); }
        @Override public int getIntrinsicWidth() { return mark.getIntrinsicWidth(); }
        @Override public int getIntrinsicHeight() { return mark.getIntrinsicHeight(); }
        @Override public void draw(Canvas cv) {
            mark.draw(cv);
            Rect b = getBounds();
            over(cv, c, season, b.left, b.top, Math.min(b.width(), b.height()));
        }
        @Override public void setAlpha(int alpha) { mark.setAlpha(alpha); }
        @Override public void setColorFilter(ColorFilter cf) { mark.setColorFilter(cf); }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    }

    // ---- Home ----

    /** Home's decoration (MainActivity.build, Home only): the snow behind the page (index 1 of frame, over the background); New Year's fireworks play from opened */
    public static void home(Activity a, FrameLayout frame) {
        int s = now(a);
        if (s == Season.CHRISTMAS) frame.addView(new SeasonFx.Snow(a, moving(a)), 1, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    /** True until New Year's fireworks played for this opening of the app: a new process, or the user left the app (left) and came back */
    private static boolean opening = true;

    /** MainActivity.onUserLeaveHint (the user went to the phone's Home or another app) and a fresh MainActivity.onCreate: the next start is a new opening */
    public static void left() { opening = true; }

    /** MainActivity.onStart: at New Year, fireworks each time the app is opened or reopened (not when coming back from a game page or a game started from it) */
    public static void opened(Activity a) {
        if (!opening) return;
        opening = false;
        if (now(a) == Season.NEW_YEAR) fireworks(a, false);
    }

    /** The lights under Home's top bar at Christmas (MainActivity.buildHome, after the header) */
    public static void lights(Activity a, LinearLayout content) {
        if (now(a) != Season.CHRISTMAS) return;
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, PUi.dp(a, 22));
        lp.topMargin = -PUi.dp(a, 4);
        content.addView(new SeasonFx.Lights(a, moving(a)), lp);
    }

    /** About 4 s of fireworks over the whole screen (big: the round at midnight); nothing when the decoration does not move */
    public static void fireworks(Activity a, boolean big) {
        if (!moving(a) || a.isFinishing()) return;
        View root = a.findViewById(android.R.id.content);
        if (!(root instanceof FrameLayout)) return;
        ((FrameLayout) root).addView(new SeasonFx.Fireworks(a, big), new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    // ---- The launch screen ----

    /** Android 13+: the launch screen's icon for the next start (Theme.Banana.SplashChristmas or SplashNewYear, Theme.Banana's own out of season); set when it changes */
    public static void splash(Activity a) {
        if (Build.VERSION.SDK_INT < 33) return;
        int s = now(a);
        String name = s == Season.CHRISTMAS ? "Theme.Banana.SplashChristmas" : s == Season.NEW_YEAR ? "Theme.Banana.SplashNewYear" : "";
        int id = name.isEmpty() ? 0 : Themes.id(a, name, "style");
        if (!name.isEmpty() && id == 0) name = "";   // a build without the 3decker-NX logo
        if (name.equals(PeanutsPrefs.seasonSplash(a))) return;
        try {
            a.getSplashScreen().setSplashScreenTheme(id);
            PeanutsPrefs.seasonSplash(a, name);
        } catch (RuntimeException ignored) {}
    }

    // ---- The phone's icon ----

    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final java.util.Set<Activity> STARTED = java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());
    private static final long BACKGROUND_MS = 2000;

    /** NxApp, the launcher's process only: each time the app's last screen goes to the background, the icon is checked {@link #BACKGROUND_MS} later */
    public static void install(Application app) {
        app.registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle b) {}
            @Override public void onActivityStarted(Activity a) { STARTED.add(a); }
            @Override public void onActivityResumed(Activity a) { outside = false; }
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivityStopped(Activity a) {
                STARTED.remove(a);
                if (!STARTED.isEmpty()) return;
                UI.removeCallbacksAndMessages(app);
                UI.postAtTime(() -> { if (STARTED.isEmpty()) icon(app); }, app, android.os.SystemClock.uptimeMillis() + BACKGROUND_MS);
            }
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
            @Override public void onActivityDestroyed(Activity a) { STARTED.remove(a); }
        });
    }

    private static boolean outside;   // the app opened another app's page, and none of its own came back since

    /** A screen of the app started this: when it is another app's page, the icon waits until the app shows again and is left for good */
    public static void started(Activity a, Intent i) {
        ComponentName to = i == null ? null : i.getComponent();
        if (to == null || !a.getPackageName().equals(to.getPackageName())) outside = true;
    }

    /** The packages of the screens on top of the app's tasks: another app's picker or permission page opens in the task of the screen that asked for it */
    private static java.util.List<String> tops(Context c) {
        java.util.List<String> l = new java.util.ArrayList<>();
        ActivityManager am = c.getSystemService(ActivityManager.class);
        if (am != null) for (ActivityManager.AppTask t : am.getAppTasks()) {
            try { ComponentName top = t.getTaskInfo().topActivity; l.add(top == null ? null : top.getPackageName()); }
            catch (RuntimeException gone) { /* the task ended meanwhile */ }
        }
        return l;
    }

    /** The alias the icon should have now: the season's with Seasonal icon on, else the usual one */
    static String wanted(Context c) {
        return Season.alias(PeanutsPrefs.seasonIcon(c) ? now(c) : Season.NONE);
    }

    /**
     * The phone's icon follows the season: the wanted alias on first, then the others off (never none on). Nothing when it is already so, in a build
     * without the 3decker-NX logo, while the app shows, or while another of its processes runs (a game, a console's screen, a job)
     */
    static void icon(Context c) {
        if (Themes.id(c, "tdx_icon_fg", "drawable") == 0) return;
        PackageManager pm = c.getPackageManager();
        String want = wanted(c);
        boolean same = true;
        for (String n : ALIASES) if (enabled(pm, c, n) != n.equals(want)) same = false;
        if (same || !quiet(c) || !Season.iconMayChange(PeanutsPrefs.setupDone(c), outside, c.getPackageName(), tops(c))) return;
        try {
            pm.setComponentEnabledSetting(component(c, want), PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP);
            for (String n : ALIASES) {
                if (n.equals(want)) continue;
                pm.setComponentEnabledSetting(component(c, n), "Home".equals(n) ? PackageManager.COMPONENT_ENABLED_STATE_DISABLED : PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,
                        PackageManager.DONT_KILL_APP);
            }
        } catch (RuntimeException ignored) {}
    }

    private static ComponentName component(Context c, String alias) { return new ComponentName(c.getPackageName(), "dev.nxnative.android." + alias); }

    /** An alias on: set so, or by the manifest (only Home is on there) */
    private static boolean enabled(PackageManager pm, Context c, String alias) {
        int s;
        try { s = pm.getComponentEnabledSetting(component(c, alias)); } catch (RuntimeException e) { return "Home".equals(alias); }
        return s == PackageManager.COMPONENT_ENABLED_STATE_ENABLED || s == PackageManager.COMPONENT_ENABLED_STATE_DEFAULT && "Home".equals(alias);
    }

    /** No screen of the app shows, and the launcher's process is the only one of the app that runs (no game, no other console, no job) */
    private static boolean quiet(Context c) {
        if (!STARTED.isEmpty()) return false;
        ActivityManager.RunningAppProcessInfo me = new ActivityManager.RunningAppProcessInfo();
        ActivityManager.getMyMemoryState(me);
        if (me.importance <= ActivityManager.RunningAppProcessInfo.IMPORTANCE_VISIBLE) return false;
        ActivityManager am = c.getSystemService(ActivityManager.class);
        java.util.List<ActivityManager.RunningAppProcessInfo> l = am == null ? null : am.getRunningAppProcesses();
        if (l != null) for (ActivityManager.RunningAppProcessInfo p : l) if (p.processName != null && p.processName.startsWith(c.getPackageName() + ":")) return false;
        return true;
    }
}
