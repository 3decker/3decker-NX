package dev.nxnative.android;

import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.time.LocalDateTime;

import dev.peanuts.ui.Season;

/**
 * 3DECKER-NX: Home's New Year card (dev.peanuts.ui.Seasonal), above First steps and as it looks: on December 31 the hours, minutes and seconds left to the
 * new year by the phone's clock, then Happy {year} until January 2; at midnight, while it shows, a bigger round of fireworks. Hide: gone until the next year.
 */
final class SeasonCard {
    private SeasonCard() {}

    /** The card for Home's content (null: nothing to show). again: Home's refresh, after Hide */
    static View card(MainActivity a, Runnable again) {
        if (dev.peanuts.ui.Seasonal.now(a) != Season.NEW_YEAR) return null;
        int year = dev.peanuts.ui.Seasonal.year();
        if (dev.peanuts.PeanutsPrefs.seasonCountdownHidden(a) == year) return null;
        LinearLayout card = Ui.card(a);
        LinearLayout head = new LinearLayout(a);
        head.setOrientation(LinearLayout.HORIZONTAL);
        head.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = Ui.title(a, "");
        head.addView(title, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        TextView hide = Ui.text(a, "Hide", 14, R.color.bn_accent, 600);
        hide.setPaddingRelative(Ui.dp(a, 12), Ui.dp(a, 8), Ui.dp(a, 4), Ui.dp(a, 8));
        hide.setOnClickListener(v -> { dev.peanuts.PeanutsPrefs.seasonCountdownHidden(a, year); again.run(); });
        head.addView(hide);
        card.addView(head);
        TextView line = Ui.small(a, "");
        card.addView(line);
        LinearLayout clock = new LinearLayout(a);
        clock.setOrientation(LinearLayout.HORIZONTAL);
        String[] units = {"hours", "minutes", "seconds"};
        TextView[] digits = new TextView[3];
        for (int i = 0; i < 3; i++) {
            LinearLayout box = Ui.inner(a, R.color.bn_tint);
            box.setGravity(Gravity.CENTER_HORIZONTAL);
            box.setPadding(0, Ui.dp(a, 8), 0, Ui.dp(a, 8));
            digits[i] = Ui.text(a, "00", 26, R.color.bn_text, 800);
            box.addView(digits[i]);
            box.addView(Ui.small(a, units[i]));
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1);
            if (i > 0) lp.setMarginStart(Ui.dp(a, 10));
            clock.addView(box, lp);
        }
        LinearLayout.LayoutParams cl = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        cl.topMargin = Ui.dp(a, 12);
        card.addView(clock, cl);
        boolean[] counting = {false};
        Runnable[] tick = new Runnable[1];
        tick[0] = () -> {
            LocalDateTime t = LocalDateTime.now();
            boolean now = Season.counting(t.getMonthValue());
            if (counting[0] && !now) dev.peanuts.ui.Seasonal.fireworks(a, true);   // midnight while Home shows
            counting[0] = now;
            if (now) {
                title.setText(dev.peanuts.ui.Lang.any(a, "Until {}").replace("{}", Integer.toString(year)));
                line.setText(dev.peanuts.ui.Lang.any(a, "At midnight it turns to Happy {}.").replace("{}", Integer.toString(year)));
                int[] left = Season.left(t.toLocalTime().toSecondOfDay());
                for (int i = 0; i < 3; i++) digits[i].setText(Season.two(left[i]));
                clock.setVisibility(View.VISIBLE);
            } else {
                title.setText(dev.peanuts.ui.Lang.any(a, "Happy {}").replace("{}", Integer.toString(year)));
                line.setText(dev.peanuts.ui.Lang.any(a, "Thanks for playing with 3decker-NX this year."));
                clock.setVisibility(View.GONE);
            }
            if (card.isAttachedToWindow() && now) card.postDelayed(tick[0], 1000 - t.getNano() / 1_000_000);
        };
        tick[0].run();
        counting[0] = Season.counting(LocalDateTime.now().getMonthValue());
        card.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener() {
            @Override public void onViewAttachedToWindow(View v) { v.removeCallbacks(tick[0]); tick[0].run(); }
            @Override public void onViewDetachedFromWindow(View v) { v.removeCallbacks(tick[0]); }
        });
        return card;
    }
}
