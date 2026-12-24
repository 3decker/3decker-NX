package dev.nxnative.android;

import android.app.Activity;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.RectF;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX: Home's tour, once after the setup when Home lists a game (and again from Settings › Help › Show the Home tour): a dimmed window with a
 * light around one part of Home and a bubble that says what it is, Next and Skip. The parts are found by their content descriptions (what TalkBack reads),
 * so a part Home does not show now (a console not in this APK, a landscape header cut short) is skipped, never pointed at wrongly. The last bubble, about
 * the game's own menu, points at nothing.
 */
final class HomeTour {
    private HomeTour() {}

    static final String DONE = "home_tour_done";

    private static final class Stop {
        final String[] match; final String en, es, titleEn, titleEs;
        Stop(String titleEn, String titleEs, String en, String es, String... match) { this.titleEn = titleEn; this.titleEs = titleEs; this.en = en; this.es = es; this.match = match; }
    }

    private static final Stop[] STOPS = {
        new Stop("Your games", "Tus juegos",
                "Each game you added. A check mark means ready to play. Build needed means the game is prepared once for your phone: a few minutes, then it opens fast. Touch and hold a game for its page: settings, mods, saves.",
                "Cada juego que agregaste. La marca verde quiere decir listo para jugar. Falta preparar quiere decir que el juego se prepara una vez para tu teléfono: unos minutos, y luego abre rápido. Mantén pulsado un juego para ver su página: ajustes, mods, partidas.",
                ", 1 of "),
        new Stop("Prepare them all", "Prepararlos todos",
                "Prepares every game that needs it, one after the other. It goes on with the screen off and when you leave the app.",
                "Prepara todos los juegos que lo necesitan, uno tras otro. Sigue con la pantalla apagada y cuando sales de la app.",
                "Build all"),
        new Stop("Other consoles", "Otras consolas",
                "Switch 2, GameCube and Wii, Wii U and 3DS have their own lists here. All consoles shows every game together, also those of Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega and PlayStation.",
                "Switch 2, GameCube y Wii, Wii U y 3DS tienen aquí su propia lista. Todas las consolas muestra todos los juegos juntos, también los de Game Boy, Nintendo DS, Nintendo 64, NES, Super Nintendo, Sega y PlayStation.",
                "Switch 2", "Games of every console", "GameCube and Wii"),
        new Stop("Settings and help", "Ajustes y ayuda",
                "Your keys, folders and graphics driver. Under Help: check whether a game works, share a log when something fails, and see this tour again.",
                "Tus claves, carpetas y driver gráfico. En Ayuda: revisa si un juego funciona, comparte el registro cuando algo falla y vuelve a ver este recorrido.",
                "Settings"),
        new Stop("While you play", "Mientras juegas",
                "Tap the left edge of the screen, near the top, for the game's menu: save, quit, settings. The right edge opens the panel with frame rate and quick switches.",
                "Toca el borde izquierdo de la pantalla, arriba, para el menú del juego: guardar, salir, ajustes. El borde derecho abre el panel con los FPS y ajustes rápidos.",
                (String) null),
    };

    private static FrameLayout showing;

    /** Home was built: the tour the first time Home lists a game after the setup */
    static void maybe(Activity a, int games) {
        if (games == 0 || showing != null || Prefs.of(a).getBoolean(DONE, false) || !dev.peanuts.PeanutsPrefs.setupDone(a)) return;
        View d = a.getWindow().getDecorView();
        d.postDelayed(() -> { if (!a.isFinishing() && !a.isDestroyed() && !Prefs.of(a).getBoolean(DONE, false)) start(a); }, 900);
    }

    /** Settings › Help: the tour again, once Home is back */
    static void again(Activity a) {
        Prefs.of(a).edit().putBoolean(DONE, false).apply();
        a.getWindow().getDecorView().postDelayed(() -> { if (!a.isFinishing() && !a.isDestroyed()) start(a); }, 500);
    }

    static void start(Activity a) {
        if (showing != null) return;
        ViewGroup decor = (ViewGroup) a.getWindow().getDecorView();
        List<Stop> stops = new ArrayList<>();
        List<View> targets = new ArrayList<>();
        for (Stop s : STOPS) {
            View t = s.match[0] == null ? null : find(decor, s.match);
            if (s.match[0] != null && t == null) continue;   // not on Home now: skipped
            stops.add(s); targets.add(t);
        }
        if (stops.isEmpty()) return;
        Prefs.of(a).edit().putBoolean(DONE, true).apply();
        boolean es = dev.peanuts.ui.Lang.spanish(a);
        Shade shade = new Shade(a);
        FrameLayout layer = new FrameLayout(a);
        layer.setClickable(true);   // Home under it waits
        layer.addView(shade, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        LinearLayout bubble = Ui.card(a);
        bubble.setElevation(Ui.dp(a, 8));
        TextView step = Ui.text(a, "", 12, R.color.bn_text_2, 600);
        TextView title = Ui.text(a, "", 20, R.color.bn_text, 800);
        TextView body = Ui.text(a, "", 15, R.color.bn_text_2, 400);
        bubble.addView(step); bubble.addView(title); bubble.addView(body);
        LinearLayout row = new LinearLayout(a);
        row.setGravity(Gravity.END | Gravity.CENTER_VERTICAL);
        TextView skip = Ui.text(a, es ? "Saltar" : "Skip", 15, R.color.bn_text_2, 600);
        skip.setPadding(Ui.dp(a, 12), Ui.dp(a, 10), Ui.dp(a, 12), Ui.dp(a, 10));
        TextView next = Ui.text(a, "", 15, R.color.bn_accent, 800);
        next.setPadding(Ui.dp(a, 16), Ui.dp(a, 10), Ui.dp(a, 8), Ui.dp(a, 10));
        row.addView(skip); row.addView(next);
        LinearLayout.LayoutParams rl = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        rl.topMargin = Ui.dp(a, 8);
        bubble.addView(row, rl);
        int w = Math.min(decor.getWidth() - Ui.dp(a, 32), Ui.dp(a, 420));
        layer.addView(bubble, new FrameLayout.LayoutParams(w, ViewGroup.LayoutParams.WRAP_CONTENT));
        int[] at = {0};
        Runnable[] show = new Runnable[1];
        Runnable close = () -> { decor.removeView(layer); showing = null; if (a instanceof MainActivity) OpinionForm.again((MainActivity) a); };
        show[0] = () -> {
            int i = at[0];
            Stop s = stops.get(i);
            step.setText(String.format(Locale.ROOT, dev.peanuts.ui.Lang.pick(a, "%d of %d", "%d de %d", "%d de %d"), i + 1, stops.size()));
            title.setText(es ? s.titleEs : s.titleEn);
            body.setText(es ? s.es : s.en);
            next.setText(i == stops.size() - 1 ? (es ? "Entendido" : "Got it") : (es ? "Siguiente" : "Next"));
            Rect r = new Rect();
            View t = targets.get(i);
            boolean lit = t != null && t.isShown() && t.getGlobalVisibleRect(r) && r.width() > 0;
            int[] off = new int[2];
            decor.getLocationOnScreen(off);
            if (lit) r.offset(-off[0], -off[1]);
            shade.light(lit ? r : null);
            bubble.measure(View.MeasureSpec.makeMeasureSpec(w, View.MeasureSpec.EXACTLY), View.MeasureSpec.makeMeasureSpec(0, View.MeasureSpec.UNSPECIFIED));
            int bh = bubble.getMeasuredHeight(), H = decor.getHeight(), W = decor.getWidth(), gap = Ui.dp(a, 14);
            float x = (W - w) / 2f, y;
            if (!lit) y = (H - bh) / 2f;
            else {
                x = Math.max(Ui.dp(a, 16), Math.min(W - w - Ui.dp(a, 16), r.centerX() - w / 2f));
                y = r.bottom + gap + bh < H - Ui.dp(a, 24) ? r.bottom + gap : Math.max(Ui.dp(a, 24), r.top - gap - bh);
            }
            bubble.setX(x); bubble.setY(y);
            bubble.setAlpha(0f);
            bubble.animate().alpha(1f).setDuration(160).start();
        };
        next.setOnClickListener(v -> { if (at[0] >= stops.size() - 1) close.run(); else { at[0]++; show[0].run(); } });
        skip.setOnClickListener(v -> close.run());
        decor.addView(layer, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        showing = layer;
        layer.post(show[0]);
    }

    /** Whether the tour is over this screen now (a fold takes it away with the old one) */
    static boolean shows(Activity a) { return showing != null && showing.isAttachedToWindow() && showing.getContext() == a; }

    /** Whether the tour is on screen: Back closes it (MainActivity.onBackPressed) */
    static boolean back() {
        if (showing == null) return false;
        ViewGroup p = (ViewGroup) showing.getParent();
        if (p != null) p.removeView(showing);
        showing = null;
        return true;
    }

    /** The first shown view whose content description has one of the words (case ignored) */
    private static View find(View v, String[] words) {
        if (!v.isShown()) return null;
        CharSequence d = v.getContentDescription();
        if (d != null) {
            String s = d.toString().toLowerCase(Locale.ROOT);
            for (String w : words) if (w != null && s.contains(w.toLowerCase(Locale.ROOT))) {
                Rect r = new Rect();
                if (v.getGlobalVisibleRect(r) && r.width() > 0 && r.height() > 0) return v;
            }
        }
        if (v instanceof ViewGroup) {
            ViewGroup g = (ViewGroup) v;
            for (int i = 0; i < g.getChildCount(); i++) { View f = find(g.getChildAt(i), words); if (f != null) return f; }
        }
        return null;
    }

    /** The dim over Home with a rounded light where the part is */
    private static final class Shade extends View {
        private final Paint dim = new Paint(), ring = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF hole = new RectF();
        private boolean lit;
        private final float pad, round;

        Shade(Activity a) {
            super(a);
            dim.setColor(0xC0000000);
            ring.setStyle(Paint.Style.STROKE);
            ring.setStrokeWidth(Ui.dp(a, 3));
            ring.setColor(a.getColor(R.color.bn_accent));
            pad = Ui.dp(a, 6); round = Ui.dp(a, 16);
        }

        void light(Rect r) {
            lit = r != null;
            if (lit) hole.set(r.left - pad, r.top - pad, r.right + pad, r.bottom + pad);
            invalidate();
        }

        @Override protected void onDraw(Canvas c) {
            if (!lit) { c.drawPaint(dim); return; }
            android.graphics.Path p = new android.graphics.Path();
            p.addRoundRect(hole, round, round, android.graphics.Path.Direction.CW);
            c.save();
            c.clipOutPath(p);
            c.drawPaint(dim);
            c.restore();
            c.drawRoundRect(hole, round, round, ring);
        }
    }
}
