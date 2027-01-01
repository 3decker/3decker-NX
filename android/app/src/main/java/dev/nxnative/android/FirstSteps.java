package dev.nxnative.android;

import android.os.Build;
import android.view.View;
import android.widget.LinearLayout;

/**
 * 3DECKER-NX: Home's First steps card: the four things a new player usually lacks, each with a check and the button that sets it. Done once setup is
 * done (SetupPage), until all four are done or the player hides it (Hide: for good):
 * your console's keys (PeanutsPrefs.hasKeys), All files access (Compat.allFiles), a game folder (FolderKinds.GAMES), the driver this phone's GPU is
 * advised (DriverAdvice: the system driver, or a Turnip build when one is installed and selected), or any driver the player picked: a choice is not asked about again
 */
public final class FirstSteps {
    private FirstSteps() {}

    /** The driver advised for this phone (DriverAdvice), null while the GPU is not known */
    public static dev.peanuts.ui.DriverAdvice.Advice advice(android.content.Context c) { return advice(c, null); }

    /** The same for one Switch game: its own driver where players' reports name one */
    public static dev.peanuts.ui.DriverAdvice.Advice advice(android.content.Context c, String titleId) {
        String gpu = GpuDriver.gpu(c), need = ApkFit.forPhone(ApkFit.driverNeed(BuildConfig.NX_FLAVOR, Prefs.factsHere(c, Recommend.SYSTEM), gpu), gpu, Build.VERSION.SDK_INT, BuildConfig.NX_FLAVOR);
        dev.peanuts.ui.DriverAdvice.Advice needed = dev.peanuts.ui.DriverAdvice.needed(need, gpu, Build.VERSION.SDK_INT, BuildConfig.NX_FLAVOR);
        if (needed != null) return needed;   // a check read that no game opens with the phone's own
        return dev.peanuts.ui.DriverAdvice.advise(GpuGl.name(), Build.VERSION.SDK_INT, BuildConfig.NX_FLAVOR, titleId);
    }

    /** Whether the app's driver is the kind advised for this phone (the system one, or a Turnip build); true when nothing is advised */
    public static boolean driverAdvised(android.content.Context c) {
        dev.peanuts.ui.DriverAdvice.Advice adv = advice(c);
        return adv == null || adv.system == (GpuDriver.selected(c) == null);
    }

    /** The name of the driver every game uses unless it has its own, null for the phone's own */
    public static String driverInUse(android.content.Context c) {
        GpuDriver.Info i = GpuDriver.selected(c);
        return i == null ? null : i.name;
    }

    static final String HIDDEN = "first_steps_hidden";

    /** The card for Home's content (null: nothing to show). again: called after a step (Home's refresh) */
    static View card(MainActivity a, Runnable again) {
        if (Prefs.of(a).getBoolean(HIDDEN, false) || !dev.peanuts.PeanutsPrefs.setupDone(a)) return null;
        boolean nx = AllGamesActivity.has(AllGamesActivity.SWITCH) || AllGamesActivity.has(AllGamesActivity.SWITCH2);   // 3DECKER-NX: an app without both (ConsolesPage) needs no keys
        boolean keys = !nx || dev.peanuts.PeanutsPrefs.hasKeys(a), access = Compat.allFiles(), folder = !dev.peanuts.folders.FolderKinds.GAMES.list(a).isEmpty();
        dev.peanuts.ui.DriverAdvice.Advice adv = advice(a);
        GpuDriver.Info own = GpuDriver.selected(a);
        boolean driver = GpuDriver.chosen(a) || driverAdvised(a);
        if (keys && access && folder && driver) return null;
        LinearLayout card = Ui.card(a);
        LinearLayout head = new LinearLayout(a);
        head.setOrientation(LinearLayout.HORIZONTAL);
        head.setGravity(android.view.Gravity.CENTER_VERTICAL);
        head.addView(Ui.title(a, "First steps"), new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1));
        android.widget.TextView hide = Ui.text(a, "Hide", 14, R.color.bn_accent, 600);
        hide.setPaddingRelative(Ui.dp(a, 12), Ui.dp(a, 8), Ui.dp(a, 4), Ui.dp(a, 8));
        hide.setOnClickListener(v -> { Prefs.of(a).edit().putBoolean(HIDDEN, true).apply(); again.run(); });
        head.addView(hide);
        card.addView(head);
        card.addView(Ui.small(a, "What a game needs before it starts. Tap a step to do it."));
        if (nx) card.addView(row(a, keys, "Your console's keys", keys ? "Added" : "prod.keys from your own Switch: needed to read NSP and XCI files",
                v -> dev.peanuts.ui.LibrarySettings.pickKeys(a)));
        card.addView(row(a, access, "All files access", access ? "On" : "So the app can read your game files where they are",
                v -> a.openAccessSettingsForSteps()));
        card.addView(row(a, folder, "A game folder", folder ? "Added" : "The folder that holds your games: the app finds them in it",
                v -> dev.peanuts.ui.LibraryFolders.openAddSheet(a)));
        String advice = adv == null ? "" : dev.peanuts.ui.Lang.spanish(a) ? adv.es : adv.en;
        card.addView(row(a, driver, "Graphics driver", driver ? (own == null ? "System" : own.label())
                        : "Recommended for this phone: " + advice,
                v -> dev.peanuts.ui.DriverActivity.open(a)));
        return card;
    }

    private static View row(MainActivity a, boolean done, String title, String value, View.OnClickListener l) {
        return new Ui.Setting(a, done ? "✅" : "⬜", title, done ? null : l).value(value).view;
    }
}
