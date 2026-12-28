package dev.peanuts;

import android.content.Context;
import android.graphics.Color;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.TextView;

/**
 * 3DECKER-NX: the cover over a page of the device's second screen (IdleGuard, Settings › Screens › Rest the second screen): nothing while the page is lit, a veil
 * or black after a while without a touch. Black pixels are off on an OLED panel. The first tap lights the page again and presses nothing on it.
 */
public final class GuardCover extends FrameLayout {
    private static final long TICK_MS = 1000, HINT_MS = 4000;
    private static final float VEIL = 0.55f;

    private final IdleGuard guard;
    private final TextView hint;
    private int stage = IdleGuard.LIT;
    private boolean on = true, swallow;
    private final Runnable tick = new Runnable() {
        @Override public void run() { look(); postDelayed(this, TICK_MS); }
    };
    private final Runnable hintGoes;

    /** The cover for a page on display d; null when the setting is off or the screen is not the device's own second one (a TV is left as it was) */
    public static GuardCover of(Context c, android.view.Display d) {
        if (!PeanutsPrefs.screenRest(c) || !Screens.ownScreen(c, d) || !Companion.hasSecondDisplay(c)) return null;
        return new GuardCover(c);
    }

    private GuardCover(Context c) {
        super(c);
        long[] t = Screens.restTimes();
        guard = new IdleGuard(SystemClock.elapsedRealtime(), t[0], t[1]);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        setBackgroundColor(Color.BLACK);
        getBackground().setAlpha(0);
        hint = new TextView(c);
        hint.setText(dev.peanuts.ui.Lang.any(c, "This screen is resting. Tap it to bring the page back."));
        hint.setTextColor(0xFF8A8A8A);
        hint.setTextSize(16);
        hint.setGravity(Gravity.CENTER);
        hint.setPadding(48, 48, 48, 48);
        hint.setVisibility(View.GONE);
        hintGoes = () -> hint.setVisibility(View.GONE);   // said once, then gone: nothing stays lit
        addView(hint, new LayoutParams(LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT));
    }

    /** The page drew something new (called up to 30 times a second) */
    public void changed() {
        guard.changed(SystemClock.elapsedRealtime());
        if (stage == IdleGuard.BLACK) look();
    }

    /** Whether the page under it is one to guard now (the stats page has its own guards) */
    public void on(boolean guards) {
        if (guards == on) return;
        on = guards;
        guard.reset(SystemClock.elapsedRealtime());
        look();
    }

    private void look() {
        int s = on ? guard.stage(SystemClock.elapsedRealtime()) : IdleGuard.LIT;
        if (s == stage) return;
        stage = s;
        getBackground().setAlpha(s == IdleGuard.BLACK ? 255 : s == IdleGuard.DIM ? Math.round(255 * VEIL) : 0);
        invalidate();
        removeCallbacks(hintGoes);
        hint.setVisibility(s == IdleGuard.BLACK ? View.VISIBLE : View.GONE);
        if (s == IdleGuard.BLACK) postDelayed(hintGoes, HINT_MS);
        android.util.Log.i(LogTags.PEANUTS, "second screen: " + (s == IdleGuard.BLACK ? "black, nothing changed or touched for a while" : s == IdleGuard.DIM ? "dimmed, not touched for a while" : "lit"));
    }

    /** Lit: every touch goes on to the page. Resting: the whole gesture ends here */
    @Override public boolean dispatchTouchEvent(MotionEvent e) {
        if (e.getActionMasked() == MotionEvent.ACTION_DOWN) {
            swallow = on && guard.touched(SystemClock.elapsedRealtime());
            look();
        }
        return swallow;
    }

    @Override public void onVisibilityAggregated(boolean visible) {
        super.onVisibilityAggregated(visible);
        removeCallbacks(tick);
        if (!visible) return;
        guard.reset(SystemClock.elapsedRealtime());   // shown again after the background: the waits start over
        look();
        postDelayed(tick, TICK_MS);
    }
}
