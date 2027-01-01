package dev.peanuts.ui;

import android.content.Context;
import android.graphics.Insets;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.EditText;
import android.widget.TextView;

/**
 * 3DECKER-NX: right to left, in one place. The app's own language decides it (Lang), never the phone's: with Arabic every page, sheet and panel of the app's own
 * is laid out from the right, and with any other language everything stays from the left, on a phone set to Arabic or Hebrew too. The manifest's supportsRtl
 * only lets views mirror at all; every window gets its direction from here before it is shown (Lang.install for the activities, Lang.watch for the sheets,
 * window() for the few dialogs made by hand).
 *
 * What stays left to right in every language (window(w, false)): the games' own screens with the on-screen controls, the frame rate and the companion's picture,
 * and the emulators' own pages (Dolphin, Cemu, Azahar), which this app does not translate to Arabic. The menus over a game keep their side of the screen, where
 * their handle and their swipe are, and only their inside turns (panel).
 *
 * Code places things with start and end (setMarginStart, setPaddingRelative, Gravity.START); left and right are for the screen's own edges (cutouts, a finger's
 * way). The numbers a page works out by hand are multiplied by sign().
 */
public final class Rtl {
    private Rtl() {}

    /** The app shows a language written from the right */
    public static boolean on(Context c) { return rtl(Lang.lang(c)); }

    /** This view is laid out from the right (its page's direction, whatever the language is) */
    public static boolean on(View v) { return v.getLayoutDirection() == View.LAYOUT_DIRECTION_RTL; }

    /** Pure, for the JVM test: the language codes of Lang.CODES written from the right */
    static boolean rtl(String language) { return "ar".equals(language); }

    /** -1 from the right, 1 from the left: what a distance along the line of reading is multiplied by to be a distance on the screen */
    public static int sign(Context c) { return on(c) ? -1 : 1; }
    public static int sign(View v) { return on(v) ? -1 : 1; }

    public static int direction(Context c) { return on(c) ? View.LAYOUT_DIRECTION_RTL : View.LAYOUT_DIRECTION_LTR; }

    // ---- Windows

    /** Activities with a game's picture in them: their windows never turn. Simple names, so the consoles' own (compiled only into some builds) need no reference */
    private static final java.util.Set<String> GAMES = new java.util.HashSet<>(java.util.Arrays.asList(
            "GameActivity", "GbaActivity", "N64Activity", "SelftestActivity", "CompanionScreen", "TouchEditor"));

    /** Pure, for the JVM test: a page of the app's own, which follows its language; false for a game's screen and for the emulators' own activities */
    static boolean page(String className) {
        return className.startsWith("dev.") && !GAMES.contains(className.substring(className.lastIndexOf('.') + 1));
    }

    static void activity(android.app.Activity a) { window(a.getWindow(), page(a.getClass().getName())); }

    /** A window of the app's own (a dialog made without Sheet, a second screen's page): the language's direction. Before it is shown */
    public static void window(Window w) { window(w, true); }

    /** follows false: left to right in every language */
    public static void window(Window w, boolean follows) {
        if (w == null) return;
        View root = w.getDecorView();
        if (follows) panel(root); else root.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
    }

    /** A view that follows the language inside a window that does not (a menu over a game) */
    public static <V extends View> V panel(V v) {
        boolean r = on(v.getContext());
        v.setLayoutDirection(r ? View.LAYOUT_DIRECTION_RTL : View.LAYOUT_DIRECTION_LTR);
        // a paragraph with an Arabic letter in it reads from the right also when it starts with a game's name; one without (a path, a log line) from the left
        if (r) v.setTextDirection(View.TEXT_DIRECTION_ANY_RTL);
        return v;
    }

    /** A view whose inside never turns: a picture of a controller, a keypad, a path, a code, a log */
    public static <V extends View> V ltr(V v) {
        v.setLayoutDirection(View.LAYOUT_DIRECTION_LTR);
        return v;
    }

    // ---- The resources' direction: menus, Android's own dialogs and anything else made without a window of the app's

    private static final java.util.Set<android.app.Activity> OPEN = java.util.Collections.newSetFromMap(new java.util.WeakHashMap<>());

    /** Lang.install: a change of the phone's configuration (its language, a fold) brings the phone's own direction back to the open pages */
    static void follow(android.app.Application app) {
        app.registerComponentCallbacks(new android.content.ComponentCallbacks() {
            @Override public void onConfigurationChanged(android.content.res.Configuration c) {
                new android.os.Handler(android.os.Looper.getMainLooper()).post(() -> {
                    for (android.app.Activity a : new java.util.ArrayList<>(OPEN)) if (!a.isDestroyed()) config(a);
                });
            }
            @SuppressWarnings("deprecation") @Override public void onLowMemory() {}
        });
    }

    /** An activity's resources in the app's direction, not the phone's: Arabic on a phone in English, and English (and the emulators' own pages) on one in Arabic */
    @SuppressWarnings("deprecation")
    static void config(android.app.Activity a) {
        OPEN.add(a);
        boolean r = a.getClass().getName().startsWith("dev.") && on(a);
        android.content.res.Resources res = a.getResources();
        android.content.res.Configuration now = res.getConfiguration();
        if ((now.getLayoutDirection() == View.LAYOUT_DIRECTION_RTL) == r) return;
        android.content.res.Configuration c = new android.content.res.Configuration(now);
        c.setLayoutDirection(r ? Lang.locale(a) : java.util.Locale.ENGLISH);
        res.updateConfiguration(c, res.getDisplayMetrics());
    }

    // ---- Texts (Lang's walk, for each text while the app is in Arabic)

    /**
     * A text line in an Arabic page. Its start is the page's (Android puts a line of Latin letters, a game's name, at the left even there), and a line with
     * Arabic letters has no letter spacing (it would break the joined letters apart) and keeps the font's own room above and below (the marks are tall)
     */
    static void text(TextView t) {
        if (on(t) && t.getTextAlignment() == View.TEXT_ALIGNMENT_GRAVITY) {
            int along = t.getGravity() & Gravity.RELATIVE_HORIZONTAL_GRAVITY_MASK;
            if (along == Gravity.START) t.setTextAlignment(View.TEXT_ALIGNMENT_VIEW_START);
            else if (along == Gravity.END) t.setTextAlignment(View.TEXT_ALIGNMENT_VIEW_END);
        }
        CharSequence s = t instanceof EditText && t.length() == 0 ? t.getHint() : t.getText();
        if (!ArabicText.has(s)) return;
        if (!(t instanceof EditText)) { CharSequence m = measuredText(t.getText()); if (m != null) t.setText(m); }   // texts joined on a page, styled ones too
        if (t.isTextSelectable() && !(t instanceof EditText) && t.getCustomSelectionActionModeCallback() == null) t.setCustomSelectionActionModeCallback(new PlainCopy(t));
        if (t.getLetterSpacing() != 0f) t.setLetterSpacing(0f);
        if (!t.getIncludeFontPadding()) t.setIncludeFontPadding(true);
    }

    /** Copy in a selectable text: without the direction characters the page puts in (ArabicText.plain), so what is pasted is what was written */
    private static final class PlainCopy implements android.view.ActionMode.Callback {
        private final TextView t;
        PlainCopy(TextView t) { this.t = t; }
        @Override public boolean onCreateActionMode(android.view.ActionMode m, android.view.Menu menu) { return true; }
        @Override public boolean onPrepareActionMode(android.view.ActionMode m, android.view.Menu menu) { return false; }
        @Override public void onDestroyActionMode(android.view.ActionMode m) { /* nothing held */ }
        @Override public boolean onActionItemClicked(android.view.ActionMode m, android.view.MenuItem item) {
            int a = Math.min(t.getSelectionStart(), t.getSelectionEnd()), b = Math.max(t.getSelectionStart(), t.getSelectionEnd());
            if (item.getItemId() != android.R.id.copy && item.getItemId() != android.R.id.shareText || a < 0 || a == b) return false;
            String s = ArabicText.plain(t.getText().subSequence(a, b).toString());
            if (item.getItemId() == android.R.id.copy) {
                android.content.ClipboardManager cm = t.getContext().getSystemService(android.content.ClipboardManager.class);
                if (cm == null) return false;
                cm.setPrimaryClip(android.content.ClipData.newPlainText(null, s));
            } else {
                try { t.getContext().startActivity(android.content.Intent.createChooser(new android.content.Intent(android.content.Intent.ACTION_SEND).setType("text/plain").putExtra(android.content.Intent.EXTRA_TEXT, s), null)); }
                catch (RuntimeException e) { return false; }   // Android's own share then
            }
            m.finish();
            return true;
        }
    }

    /** ArabicText.measured for a text shown on a page, its styles kept; null when nothing in it has to change */
    static CharSequence measuredText(CharSequence s) {
        int[] at = ArabicText.measures(s);
        if (at.length == 0) return null;
        if (!(s instanceof android.text.Spanned)) return ArabicText.measured(s.toString());
        android.text.SpannableStringBuilder b = new android.text.SpannableStringBuilder(s);
        for (int i = at.length - 2; i >= 0; i -= 2) b.insert(at[i + 1], String.valueOf(ArabicText.PDI)).insert(at[i], String.valueOf(ArabicText.LRI));
        return b;
    }

    // ---- Places

    /** setMargins by start and end */
    public static void margins(ViewGroup.MarginLayoutParams lp, int start, int top, int end, int bottom) {
        lp.setMarginStart(start); lp.topMargin = top; lp.setMarginEnd(end); lp.bottomMargin = bottom;
    }

    /** A row made this much wider on both sides, whichever way its margins were given */
    public static void widen(ViewGroup.MarginLayoutParams lp, int by) {
        if (lp.isMarginRelative()) { lp.setMarginStart(lp.getMarginStart() - by); lp.setMarginEnd(lp.getMarginEnd() - by); }
        else { lp.leftMargin -= by; lp.rightMargin -= by; }
    }

    /** The screen's inset (a cutout, a bar) on the side where v's lines start, and where they end */
    public static int start(View v, Insets i) { return on(v) ? i.right : i.left; }
    public static int end(View v, Insets i) { return on(v) ? i.left : i.right; }

    /** Where a child of a hand-made layout goes, for its place counted from where the line starts (x) */
    public static int left(ViewGroup parent, int x, int width) { return on(parent) ? parent.getWidth() - x - width : x; }

    /** The scroll that brings a child of a sideways scroll's row to the side where the line starts, with this room before it */
    public static int scrollTo(android.widget.HorizontalScrollView s, View child, int room) {
        return Math.max(0, on(s) ? child.getRight() + room - s.getWidth() : child.getLeft() - room);
    }

    /** setRotation for the chevron, which itself points the other way in a page from the right (ic_chevron is mirrored): 90 is down in both */
    public static void turn(View v, float degrees) { v.setRotation(degrees * sign(v.getContext())); }

    // ---- Keys and focus: the D-pad and the focus move on the screen; what comes next is at the left in a page from the right

    /** The direction of the focus as if the page were laid out from the left: FOCUS_RIGHT is always towards the line's end */
    public static int focus(View v, int direction) { return on(v) ? focus(direction) : direction; }

    /** The D-pad key as if the page were laid out from the left: KEYCODE_DPAD_RIGHT is always the next one */
    public static int key(View v, int code) { return on(v) ? key(code) : code; }

    static int focus(int direction) { return direction == View.FOCUS_LEFT ? View.FOCUS_RIGHT : direction == View.FOCUS_RIGHT ? View.FOCUS_LEFT : direction; }

    static int key(int code) {
        return code == KeyEvent.KEYCODE_DPAD_LEFT ? KeyEvent.KEYCODE_DPAD_RIGHT : code == KeyEvent.KEYCODE_DPAD_RIGHT ? KeyEvent.KEYCODE_DPAD_LEFT : code;
    }
}
