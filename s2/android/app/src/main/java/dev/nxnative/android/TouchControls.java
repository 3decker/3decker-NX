package dev.nxnative.android;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RectF;
import android.util.TypedValue;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.SeekBar;
import android.widget.TextView;

import java.util.Arrays;

/**
 * The on-screen controls over the game's SurfaceView: a virtual Pro Controller drawn by the launcher and driven by the host. The view lays the controls out in dp around
 * the letterboxed 16:9 picture, hands the layout to the host (nxhost_touch_controls_set) and passes every touch on (nxhost_input_touch); the host decides what each touch
 * drives, a control (its buttons and sticks go to the game as the handheld controller, dm_input_set) or the game's touchscreen, so a touch on a control never reaches the
 * touchscreen. The view reads back what each control holds to draw it and to give a haptic tick on each press.
 * The small button at the top centre (faint, its touch area larger than its drawing) shows or hides the controls; holding it opens the in-game panel. Settings ›
 * Show / hide button (and the panel's controls rows) turns it off: the controls then always show (in Auto, while no gamepad is connected). They hide by themselves
 * while a gamepad is connected and come back when the last one goes.
 * The "On-screen controls" setting (Settings, the in-game panel; for every game): Auto (the default) draws nothing while a gamepad is connected, not even the show /
 * hide button or the panel's handle (Back or the gamepad's Home button opens the panel), and everything comes back when the last one goes; On keeps them with a gamepad
 * too; Off never draws them, and every touch is the game's touchscreen.
 */
final class TouchControls extends View {
    // DM_BTN_* (dm/host/dm_input.h, nn::hid::NpadButton order)
    private static final long A = 1, B = 1 << 1, X = 1 << 2, Y = 1 << 3, LS = 1 << 4, RS = 1 << 5, L = 1 << 6, R = 1 << 7, ZL = 1 << 8, ZR = 1 << 9,
            PLUS = 1 << 10, MINUS = 1 << 11, LEFT = 1 << 12, UP = 1 << 13, RIGHT = 1 << 14, DOWN = 1 << 15;
    private static final int BUTTON = 0, STICK = 1, DPAD = 2, MAX = 24;   // input_map.h NXT_*, NXT_MAX
    private static final int SHAPE_ROUND = 0, SHAPE_SHOULDER = 1;
    private static final int ALL = MAX + OwnButtons.MAX;   // 3DECKER-NX: with the macros, which the host never sees

    private final boolean input;   // the host takes touches (nxhost_input_touch)
    private SharedPreferences prefs() { return Prefs.open(getContext(), "touch_controls"); }   // read again when the other process wrote it (Prefs.open)
    private boolean available;     // the host takes a layout (nxhost_touch_controls_set): the controls can be drawn
    private boolean shown = true, gamepad;
    private boolean button = true;   // the show / hide button is there (toggleButton): without it the controls are never hidden by it
    private boolean clean;         // the clean picture: nothing drawn, every touch is the game's
    private int mode = MODE_AUTO;   // the "On-screen controls" setting (setMode)
    private float opacity, scale;
    private boolean haptics;

    // The layout in pixels, as the host has it
    private int n;
    private final int[] kind = new int[ALL], stick = new int[ALL], shape = new int[ALL];
    private final long[] buttons = new long[ALL];
    private final float[] cx = new float[ALL], cy = new float[ALL], r = new float[ALL];
    private final String[] label = new String[ALL];
    private final boolean[] hid = new boolean[ALL];   // the control is hidden by the player (TouchHidden): drawn dimmed in the editor, left out of the layout otherwise
    private java.util.Set<String> hidden = new java.util.LinkedHashSet<>();   // the keys of the hidden controls on this screen shape (controlKey)
    private float tx, ty, tr;      // the show / hide button
    private float picX, picY, picW = 1, picH = 1;   // the game's picture in the view, normalized

    // The user's layout, one per screen shape (prof: the view's size in steps of 40 units, so a foldable's two screens keep one each): each group (the left stick with L3,
    // the D-pad, the face buttons, the right stick with R3, the left and the right shoulders with − / +) moved by (gdx, gdy) units and scaled by gsc around its centre,
    // and where the picture sits in the free space (placeX, placeY: 0 left / top, 0.5 centred, 1 right / bottom; nxhost_picture_place)
    private static final int GROUPS = 6;
    private static final String[] GROUP_NAME = {"left stick", "D-pad", "A B X Y", "right stick", "ZL L −", "ZR R +"};
    private String prof;
    private final float[] gdx = new float[GROUPS], gdy = new float[GROUPS], gsc = new float[GROUPS];
    private float placeX = 0.5f, placeY = 0.5f;
    private boolean stretch;   // the replay stretches the picture over the whole view (DM_VK_STRETCH)
    private int pictureSize = PictureFit.SIZE_MAX;   // the picture's share of its fitted or stretched size (DM_VK_PICTURE_SIZE), %
    /** Stretch to screen and the picture size (GameActivity: from the game's environment at start, and the in-game panel's Picture rows while it runs, which send the
     *  host the same values): touches map to the rectangle the present draws (PictureFit.rect) */
    private float aspect = 16f / 9f;   // the picture's shape when fitted (DM_VK_PICTURE_ASPECT: 4:3 with Game settings › Aspect ratio 4:3)
    void setAspect(float a) { if (a > 0 && a != aspect) { aspect = a; layout(getWidth(), getHeight()); invalidate(); } }
    void setPicture(boolean on, int sizePct) {
        int sz = PictureFit.size(sizePct);
        if (stretch == on && pictureSize == sz) return;
        stretch = on; pictureSize = sz;
        layout(getWidth(), getHeight()); invalidate();
    }
    private final RectF[] gbox = new RectF[GROUPS];
    // The layout editor (startEditLayout): touches move the groups and the picture instead of going to the host
    private boolean editing;
    private int dragG = -1, dragId = -1, pinchId = -1;   // dragG: a group, GROUPS for the picture
    private float lastX, lastY, pinchD0, pinchS0, downX, downY;
    private int tapI = -1;         // the control under the first touch of the editor: a tap without a drag hides or shows it (TouchHidden)
    private boolean moved;         // the touch moved past the tap slop: it drags the group, no tap
    private final RectF[] tool = new RectF[6];   // the editor's buttons: Top, Centre, Bottom, Reset, Done, and Buttons (3DECKER-NX), drawn first
    private static final String[] TOOL = {"Top", "Centre", "Bottom", "Reset", "Done", "Buttons"};
    private static final int[] TOOL_ORDER = {5, 0, 1, 2, 3, 4};

    private final long[] pressed = new long[ALL], prev = new long[ALL];
    private final float[] sticks = new float[4];
    private int toggleId = -1;
    private boolean toggleLong;
    private final Runnable longPress = () -> { toggleLong = true; performHapticFeedback(HapticFeedbackConstants.LONG_PRESS); settings(); };

    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG), text = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Path path = new Path();
    private final RectF rect = new RectF();

    TouchControls(Context c, boolean input) {
        super(c);
        this.input = input;
        opacity = prefs().getFloat("opacity", 0.6f);
        scale = prefs().getFloat("scale", 1f);
        haptics = prefs().getBoolean("haptics", true);
        shown = prefs().getBoolean("shown", true);
        line.setStyle(Paint.Style.STROKE);
        text.setTextAlign(Paint.Align.CENTER);
        text.setFakeBoldText(true);
        setHapticFeedbackEnabled(true);
    }


    /** A gamepad connected (the controls hide) or the last one gone (they come back, unless the user hid them) */
    void setGamepad(boolean connected) {
        if (gamepad == connected) return;
        gamepad = connected;
        Native.note("on-screen controls " + (active() ? "shown" : "hidden") + (connected ? ": a gamepad is connected" : ": no gamepad"));
        tell();
        apply();
    }

    /** The clean picture: draw no controls and give every touch to the game. The view stays present so its touch path still runs; the user's
     *  shown / mode / gamepad state is untouched, so showing everything returns to it. */
    void setClean(boolean hidden) {
        if (clean == hidden) return;
        clean = hidden;
        apply();
        invalidate();
    }

    boolean normalVisible() { return mode == MODE_ON || mode == MODE_AUTO && !gamepad; }

    private boolean active() { return visible() && (shown || !button) && !clean && (mode == MODE_ON || !gamepad); }

    static final int MODE_AUTO = 0, MODE_ON = 1, MODE_OFF = 2;
    static final String[] MODE_NAMES = {"Auto", "On", "Off"};
    /** The "On-screen controls" setting, kept for every game: Auto (hidden while a gamepad is connected), On or Off */
    static int mode(Context c) { int m = Prefs.open(c, "touch_controls").getInt("mode", MODE_AUTO); return m >= 0 && m < MODE_NAMES.length ? m : MODE_AUTO; }
    static void mode(Context c, int m) { Prefs.open(c, "touch_controls").edit().putInt("mode", m).commit(); }
    /** A game's own mode if it has one, else the main screen's (key mode@<title ID>, same file) */
    static int mode(Context c, String titleId) {
        int m = Prefs.open(c, "touch_controls").getInt(Prefs.gameKey("mode", titleId), mode(c));
        return m >= 0 && m < MODE_NAMES.length ? m : mode(c);
    }
    static boolean ownMode(Context c, String titleId) { return Prefs.open(c, "touch_controls").contains(Prefs.gameKey("mode", titleId)); }
    /** null: back to the default */
    static void mode(Context c, String titleId, Integer m) {
        android.content.SharedPreferences.Editor e = Prefs.open(c, "touch_controls").edit();
        if (m == null) e.remove(Prefs.gameKey("mode", titleId)); else e.putInt(Prefs.gameKey("mode", titleId), m);
        e.commit();
    }
    /** Settings › Show / hide button: the small button at the top centre that shows or hides the controls (on by default), for every game */
    static boolean toggleButton(Context c) { return Prefs.open(c, "touch_controls").getBoolean("button", true); }
    static void toggleButton(Context c, boolean on) { Prefs.open(c, "touch_controls").edit().putBoolean("button", on).commit(); }
    /** The in-game panel's switch: kept, and applied at once */
    void setToggleButton(boolean on) {
        toggleButton(getContext(), on);
        button = on;
        Native.note("on-screen controls: show / hide button " + (on ? "on" : "off"));
        apply();
    }

    /** Whether anything is drawn, the show / hide button included; onSwitch gets each change (GameActivity: the panel's handle) */
    private boolean visible() { return available && (mode == MODE_ON || mode == MODE_AUTO && !gamepad); }
    java.util.function.Consumer<Boolean> onSwitch;
    private boolean told = true;
    private void tell() { boolean v = normalVisible(); if (v != told) { told = v; if (onSwitch != null) onSwitch.accept(v); } }

    // ---- 3DECKER-NX: Swipe to look (SwipeLook), for each game, off by default ----
    static boolean swipeLook(Context c, String titleId) { return Prefs.open(c, "touch_controls").getBoolean(Prefs.gameKey("swipe_look", titleId), false); }
    static void swipeLook(Context c, String titleId, boolean on) { Prefs.open(c, "touch_controls").edit().putBoolean(Prefs.gameKey("swipe_look", titleId), on).commit(); }
    void setSwipeLook(boolean on) { look = on; }

    private static final int TAP_ID = 32;   // a tap's own pointer: Android's stop at 31
    private boolean look, lookWaits;   // lookWaits: the finger has not moved yet, the host knows nothing of it
    private int lookId = -1;
    private float lookX0, lookY0, lookX, lookY, lookCx, lookCy, lookR;   // where it came down, where it was last, the right stick
    private long lookT0, lookT;
    private Runnable tapUp;
    private final Runnable lookRest = () -> { if (lookId >= 0 && !lookWaits) { send(MotionEvent.ACTION_MOVE, lookId, lookCx, lookCy); poll(); } };

    /** A touch down: true when it is the look's. In a portrait window a touch on the picture stays the game's, as the controls have their own band under it */
    private boolean lookDown(int act, int id, float x, float y, long t) {
        int w = getWidth(), h = getHeight();
        if (!look || !input || lookId >= 0 || !active()) return false;
        if (h > w && x >= picX * w && x <= (picX + picW) * w && y >= picY * h && y <= (picY + picH) * h) return false;
        int s = SwipeLook.pick(n, kind, stick, cx, cy, r, x, y, w / 2f);
        if (s < 0) return false;
        if (act == MotionEvent.ACTION_DOWN) { endTap(); if (timedDown == 0) send(MotionEvent.ACTION_CANCEL, 0, 0, 0); }   // a new gesture: the host drops what lost its lift, as with a first finger it sees
        lookId = id; lookWaits = true; lookX0 = lookX = x; lookY0 = lookY = y; lookT0 = lookT = t; lookCx = cx[s]; lookCy = cy[s]; lookR = r[s];
        return true;
    }

    /** The look's finger moved or lifted: the host gets a finger on the right stick, tilted by this one's speed */
    private void lookMove(float x, float y, long t, boolean up) {
        if (lookWaits) {
            int s = SwipeLook.settle(x - lookX0, y - lookY0, t - lookT0, up, ViewConfiguration.get(getContext()).getScaledTouchSlop(), ViewConfiguration.getLongPressTimeout());
            if (s == SwipeLook.WAIT) return;
            if (s != SwipeLook.LOOK) { lookId = -1; if (s == SwipeLook.TAP) tap(lookX0, lookY0, t - lookT0); return; }
            lookWaits = false;
            send(MotionEvent.ACTION_POINTER_DOWN, lookId, lookCx, lookCy);
        }
        if (up) { lookEnd(); return; }
        if (x == lookX && y == lookY) return;   // another finger's event
        float[] v = SwipeLook.tilt(x - lookX, y - lookY, t - lookT, lookR);
        lookX = x; lookY = y; lookT = t;
        send(MotionEvent.ACTION_MOVE, lookId, lookCx + v[0] * 0.8f * lookR, lookCy + v[1] * 0.8f * lookR);   // full tilt at 0.8 radii (input_map.c STICK_FULL)
        removeCallbacks(lookRest);
        postDelayed(lookRest, SwipeLook.REST_MS);
    }

    private void lookEnd() {
        removeCallbacks(lookRest);
        if (lookId >= 0 && !lookWaits) send(MotionEvent.ACTION_POINTER_UP, lookId, lookCx, lookCy);
        lookId = -1;
    }

    /** The game's touchscreen gets the tap for as long as the finger was down: a press and a lift in one go are lost on a game that looks once a frame */
    private void tap(float x, float y, long held) {
        endTap();
        send(MotionEvent.ACTION_POINTER_DOWN, TAP_ID, x, y);
        tapUp = () -> { tapUp = null; send(MotionEvent.ACTION_POINTER_UP, TAP_ID, x, y); };
        postDelayed(tapUp, held);
    }
    private void endTap() { Runnable u = tapUp; if (u != null) { removeCallbacks(u); u.run(); } }

    // ---- 3DECKER-NX: the player's own buttons (OwnButtons): several Switch buttons at once, or a macro one tap plays once, as in Switch 1 games ----
    private java.util.List<ControlsDoc.Control> own = new java.util.ArrayList<>();   // this screen shape's
    private final int[] ownAt = new int[ALL];   // a drawn control's place in own, -1 for the layout's
    private int nHost;             // the controls the host has as drawn (n with the macros, which the launcher plays)
    private long timedBits;        // the Switch buttons the macros press: each has a control of its own in the host, far off the view, pressed by a finger of its own
    private long timedDown;        // those pressed now
    private static final int TIMED_ID = 40;      // their pointer ids, after Android's (to 31) and the tap's (TAP_ID)
    private static final float TIMED_X = -8;     // where they are: no finger and no picture reaches there
    private final TimedButtons timed = new TimedButtons();
    private final Runnable timedTick = this::runTimed;
    private final int[] ownPtr = new int[32];    // the macro button (its place in own) a finger came down on, -1 for none
    { Arrays.fill(ownPtr, -1); }
    private int tapOwn = -1;       // the editor: the player's button (its place in own) under the first touch
    private boolean ownMoved;      // and that it was moved or resized, to keep at the lift

    /** A macro starts or goes on: what it holds now to the host, and again when that changes */
    private void runTimed() {
        removeCallbacks(timedTick);
        long now = android.os.SystemClock.uptimeMillis();
        sendTimed(timed.tick(now));
        long next = timed.next();
        if (next >= 0) postDelayed(timedTick, Math.max(0, next - now));
        poll();
    }

    private void stopTimed() {
        timed.clear();
        removeCallbacks(timedTick);
        sendTimed(0);
    }

    /** The in-game panel opens, the game pauses or leaves the screen: no macro goes on behind it */
    void releaseTimed() { if (timed.next() >= 0 || timedDown != 0) { stopTimed(); poll(); } }

    /** The controls off the view that want needs pressed, every other let go: lets go first, so a step never shows the one before with it */
    private void sendTimed(long want) {
        want &= timedBits;
        for (int down = 0; input && down < 2; down++)
            for (int k = 0; k < ControlsDoc.PRESS.length; k++)
                if (((want ^ timedDown) >> k & 1) != 0 && (want >> k & 1) == down)
                    Native.touch(down == 1 ? MotionEvent.ACTION_POINTER_DOWN : MotionEvent.ACTION_POINTER_UP, TIMED_ID + k, TIMED_X - 2 * k, 0.5f);
        timedDown = want;
    }

    /** A touch down: true when it is on a macro button */
    private boolean ownDown(int act, int id, float x, float y) {
        if (id >= ownPtr.length || !active()) return false;
        int i = OwnButtons.hit(n, nHost, kind, cx, cy, r, x, y);
        if (i < 0) return false;
        if (act == MotionEvent.ACTION_DOWN && timedDown == 0) { endTap(); send(MotionEvent.ACTION_CANCEL, 0, 0, 0); }   // a new gesture, as for the look (lookDown)
        ownPtr[id] = ownAt[i];
        timed.press(ownAt[i], own.get(ownAt[i]), android.os.SystemClock.uptimeMillis());
        runTimed();
        return true;
    }

    private boolean ownPointer(int id) { return id < ownPtr.length && ownPtr[id] >= 0; }

    /** The player's buttons into the layout, after its own controls: those the host presses, then the macros, which only the launcher has */
    private void addOwn(int w, int h, float d) {
        Arrays.fill(ownAt, -1);
        for (int pass = 0; pass < 2; pass++) {
            for (int k = 0; k < own.size(); k++) {
                ControlsDoc.Control c = own.get(k);
                if (c.timed() != (pass == 1)) continue;
                float rad = ControlsDoc.baseRadius(c.id) * c.size * d;
                int i = add(BUTTON, c.allBits(), 0, SHAPE_ROUND, Math.max(rad, Math.min(w - rad, c.x * w)), Math.max(rad, Math.min(h - rad, c.y * h)), rad, ControlsDoc.label(c));
                if (i < 0) continue;
                ownAt[i] = k; hid[i] = false;
            }
            if (pass == 0) nHost = n;
        }
        timedBits = OwnButtons.timedBits(own);
    }

    /** Whether button k is not c any more: the screen changed its shape under a dialog, so own has another screen's */
    private boolean gone(int k, ControlsDoc.Control c) { return k >= own.size() || own.get(k) != c; }

    private String say(String english) { return S2Hooks.t(getContext(), english); }

    private void keepOwn() {
        relayout();
        String text = OwnButtons.encode(own, prof);
        SharedPreferences.Editor e = prefs().edit();
        if (text == null) e.remove("own@" + prof); else e.putString("own@" + prof, text);
        e.commit();
        Native.note("on-screen controls: " + own.size() + " buttons of the player's own on screen " + prof);
    }

    private void full() {
        android.widget.Toast.makeText(getContext(), say("No room for this: a screen takes at most " + ControlsDoc.HOST_MAX + " buttons, sticks and D-pads, and each button that a turbo or macro presses counts too"), android.widget.Toast.LENGTH_LONG).show();
    }

    /** The editor's Buttons: the player's own, a tap changes one; Add a button */
    private void buttonsDialog() {
        PadFocus.Builder b = new PadFocus.Builder(getContext());
        b.setTitle(say("Buttons"));
        if (own.isEmpty()) b.setMessage(say("Add a button of your own: it can press several buttons at once, or play a macro with one tap."));
        else {
            String[] names = new String[own.size()];
            for (int k = 0; k < names.length; k++) names[k] = ControlsDoc.label(own.get(k));
            b.setItems(names, (d, k) -> ownDialog(k));
        }
        b.setPositiveButton(say("Done"), null);
        b.setNeutralButton(say("Add a button"), (d, w) -> pressesDialog(say("Add a button"), null, got -> {
            if (!OwnButtons.add(own, got)) { full(); return; }
            keepOwn();
        }, null));
        b.show();
    }

    /** One of the player's buttons, tapped in the editor: what it presses, how, or away with it */
    private void ownDialog(int k) {
        ControlsDoc.Control c = own.get(k);
        boolean macro = c.macro != null;
        String[] items = macro ? new String[] {say("Mode"), say("Remove")} : new String[] {say("Presses"), say("Mode"), say("Remove")};
        PadFocus.Builder b = new PadFocus.Builder(getContext());
        b.setTitle(ControlsDoc.label(c)).setItems(items, (d, w) -> {
            if (gone(k, c)) return;
            int at = macro ? w + 1 : w;
            if (at == 0) pressesDialog(say("Presses"), c.presses, got -> { if (!gone(k, c)) { c.presses = got; keepOwn(); } }, null);
            else if (at == 1) modeDialog(k);
            else { own.remove(k); keepOwn(); }
        }).setNegativeButton(say("Cancel"), null);
        b.show();
    }

    private void modeDialog(int k) {
        ControlsDoc.Control c = own.get(k);
        String[] items = {say("Pressed while you hold it (default)"),
                say("Macro: " + (c.macro == null ? "one tap presses several buttons in turn" : c.macro.size() + (c.macro.size() == 1 ? " step" : " steps") + " played by one tap"))};
        PadFocus.Builder b = new PadFocus.Builder(getContext());
        b.setTitle(say(ControlsDoc.label(c) + ": how it presses")).setSingleChoiceItems(items, c.macro != null ? 1 : 0, (d, w) -> {
            d.dismiss();
            if (gone(k, c)) return;
            if (w == 0) { if (OwnButtons.setMacro(own, k, null)) keepOwn(); else full(); return; }
            java.util.List<ControlsDoc.Step> steps = c.macro == null ? new java.util.ArrayList<>() : ControlsDoc.steps(c.macro);
            macroDialog(steps, () -> { if (gone(k, c)) return; if (OwnButtons.setMacro(own, k, steps)) keepOwn(); else full(); });
        });
        b.show();
    }

    /** The Switch buttons a button can press, as the Presses list names them (ControlsDoc.PRESS order) */
    private static final String[] PRESS_NAMES = {"A", "B", "X", "Y", "L3", "R3", "L", "R", "ZL", "ZR", "+", "−", "Left", "Up", "Right", "Down"};

    /** Presses: several Switch buttons at once; done gets them, never none; cancelled (or null) runs when it closes without any */
    private void pressesDialog(String title, java.util.List<String> now, java.util.function.Consumer<java.util.List<String>> done, Runnable cancelled) {
        boolean[] on = new boolean[PRESS_NAMES.length];
        String[] names = new String[on.length];
        for (int k = 0; k < on.length; k++) { on[k] = now != null && now.contains(ControlsDoc.PRESS[k]); names[k] = k < 12 ? PRESS_NAMES[k] : say(PRESS_NAMES[k]); }
        Runnable none = () -> { if (cancelled != null) cancelled.run(); };
        PadFocus.Builder b = new PadFocus.Builder(getContext());
        b.setTitle(title).setMultiChoiceItems(names, on, (d, k, v) -> on[k] = v)
                .setPositiveButton(android.R.string.ok, (d, w) -> {
                    java.util.List<String> got = new java.util.ArrayList<>();
                    for (int k = 0; k < on.length; k++) if (on[k]) got.add(ControlsDoc.PRESS[k]);
                    if (got.isEmpty()) none.run(); else done.accept(got);
                })
                .setNegativeButton(say("Cancel"), (d, w) -> none.run()).setOnCancelListener(d -> none.run());
        b.show();
    }

    /** A macro's steps: tap one to change it, add one at the end; OK runs done. Without any the first step is asked for at once */
    private void macroDialog(java.util.List<ControlsDoc.Step> steps, Runnable done) {
        if (steps.isEmpty()) { addStep(steps, done); return; }
        String[] items = new String[steps.size()];
        for (int k = 0; k < items.length; k++) {
            ControlsDoc.Step p = steps.get(k);
            items[k] = say((k + 1) + ".  " + ControlsDoc.pressNames(p.presses) + ":  hold " + p.hold + " ms" + (k == items.length - 1 ? "" : p.pause == 0 ? ", then the next at once" : ", then wait " + p.pause + " ms"));
        }
        PadFocus.Builder b = new PadFocus.Builder(getContext());
        b.setTitle(say("Macro: tap a step to change it")).setItems(items, (d, k) -> stepDialog(steps, k, done))
                .setPositiveButton(android.R.string.ok, (d, w) -> done.run()).setNegativeButton(say("Cancel"), null);
        if (steps.size() < ControlsDoc.STEPS_MAX) b.setNeutralButton(say("Add a step"), (d, w) -> addStep(steps, done));
        b.show();
    }

    private void addStep(java.util.List<ControlsDoc.Step> steps, Runnable done) {
        Runnable back = () -> { if (!steps.isEmpty()) macroDialog(steps, done); };
        pressesDialog(say("Step " + (steps.size() + 1) + " presses"), null, got -> { steps.add(new ControlsDoc.Step(got)); stepDialog(steps, steps.size() - 1, done); }, back);
    }

    private static final int[] HOLDS = {30, 50, 80, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000}, PAUSES = {0, 30, 50, 80, 100, 150, 200, 300, 500, 750, 1000, 1500, 2000};

    /** A step's press and pause, its buttons, and Remove */
    private void stepDialog(java.util.List<ControlsDoc.Step> steps, int k, Runnable done) {
        ControlsDoc.Step p = steps.get(k);
        Context c = getContext();
        LinearLayout box = new LinearLayout(c);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad / 2, pad, 0);
        time(box, "Hold the button for", HOLDS, p.hold, v -> p.hold = v);
        time(box, "Wait before the next step", PAUSES, p.pause, v -> p.pause = v);
        TextView note = new TextView(c);
        note.setText(say("1000 ms is 1 second. If the game misses a press, make the hold or the wait longer."));
        box.addView(note);
        android.widget.ScrollView scroll = new android.widget.ScrollView(c);
        scroll.addView(box);
        Runnable list = () -> macroDialog(steps, done);
        PadFocus.Builder b = new PadFocus.Builder(c);
        b.setTitle(say("Step " + (k + 1) + ": " + ControlsDoc.pressNames(p.presses))).setView(scroll)
                .setPositiveButton(android.R.string.ok, (d, w) -> list.run())
                .setNeutralButton(say("Presses"), (d, w) -> pressesDialog(say("Step " + (k + 1) + " presses"), p.presses, got -> { p.presses = got; stepDialog(steps, k, done); }, () -> stepDialog(steps, k, done)))
                .setNegativeButton(say("Remove"), (d, w) -> { steps.remove(k); if (!steps.isEmpty()) list.run(); })
                .setOnCancelListener(d -> list.run());
        b.show();
    }

    /** A time's name and slider; a kept time that is not one of the slider's stays until it moves */
    private void time(LinearLayout box, String name, int[] times, int now, java.util.function.IntConsumer set) {
        TextView t = new TextView(getContext());
        SeekBar s = new SeekBar(getContext());
        int at = 0;
        for (int k = 1; k < times.length; k++) if (Math.abs(times[k] - now) < Math.abs(times[at] - now)) at = k;
        java.util.function.IntConsumer show = v -> { String a = say(name) + ": " + (v == 0 ? say("None") : v + " ms"); t.setText(a); s.setContentDescription(a); };
        s.setMax(times.length - 1); s.setProgress(at); s.setKeyProgressIncrement(1);
        show.accept(now);
        s.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar b, int v, boolean user) { set.accept(times[v]); show.accept(times[v]); }
            @Override public void onStartTrackingTouch(SeekBar b) {}
            @Override public void onStopTrackingTouch(SeekBar b) {}
        });
        box.addView(t); box.addView(s);
    }

    void setMode(int m) {
        mode = m;
        Native.note("on-screen controls: " + MODE_NAMES[m] + " (" + (active() ? "shown" : "hidden") + ")");
        tell();
        apply();
    }

    private void apply() {
        lookEnd();
        stopTimed();
        if (input) Native.touchControlsEnable(active() && !editing);   // off: every touch in the picture is the game's touchscreen
        Arrays.fill(pressed, 0); Arrays.fill(prev, 0); Arrays.fill(sticks, 0);
        invalidate();
    }

    private void toggle() {
        shown = !shown;
        prefs().edit().putBoolean("shown", shown).commit();
        Native.note("on-screen controls " + (active() ? "shown" : "hidden") + " by the user");
        apply();
    }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) {
        super.onSizeChanged(w, h, ow, oh);
        layout(w, h);
    }

    // ---- Layout: in units of 1/135 inch, scaled by the user's size, anchored to the screen's sides and its bottom, so the controls sit in the letterbox bars as far as they fit ----
    private int add(int k, long b, int s, int sh, float x, float y, float rad, String lb) {
        if (n >= ALL) return -1;
        kind[n] = k; buttons[n] = b; stick[n] = s; shape[n] = sh; cx[n] = x; cy[n] = y; r[n] = rad; label[n] = lb;
        return n++;
    }

    /** Pixels per layout unit: 1/135 inch from the screen's physical dpi, which is a dp on the phone the layout was tuned on (Honor PNM-N49's outer screen, 405 dpi at
     *  density 3), so the controls keep their physical size whatever the display size setting; the dp when the screen reports a dpi far from its density */
    private float unit() {
        android.util.DisplayMetrics dm = getResources().getDisplayMetrics();
        float ppi = (dm.xdpi + dm.ydpi) / 2, u = ppi / 135f;
        return u > dm.density * 0.6f && u < dm.density * 1.6f ? u : dm.density;
    }

    /** Where the picture sits in the free space by default: the middle; in a portrait window (Settings › Screen rotation: Automatic) the top, so the controls have the free area below it */
    private float defY() { return getHeight() > getWidth() ? 0f : 0.5f; }

    private void layout(int w, int h) {
        if (w <= 0 || h <= 0) return;
        float dp = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, 1, getResources().getDisplayMetrics()), u = unit();
        String key = Math.round(w / u / 40) + "x" + Math.round(h / u / 40);
        if (!key.equals(prof)) { prof = key; if (dragG > GROUPS) dragG = -1; tapOwn = -1; load(); }   // a new screen shape (a fold, an unfold): its own layout
        float[] p = PictureFit.rect(w, h, placeX, placeY, stretch, pictureSize, aspect);
        picX = p[0]; picY = p[1]; picW = p[2]; picH = p[3];
        if (input) { Native.picturePlace(placeX, placeY); Native.touchLayout(w, h, picX, picY, picW, picH); }
        // On a short screen (under 340 units high) everything shrinks with it
        float fit = Math.min(1f, h / u / 340f), d = u * scale * fit, m = 14 * u;
        // The controls take a band along the bottom no taller than a phone held in landscape (380 units, 2.8 inches): on a taller screen (a foldable's inner screen,
        // a tablet) they stay where the thumbs are, in the bottom corners, instead of spreading over its height
        float y0 = Math.max(0, h - 380 * d), bh = h - y0;
        float bar = picX * w;   // the width of each letterbox bar
        float rStick = 60 * d, rRight = 54 * d, rPad = 50 * d, rFace = 25 * d, rSh = 25 * d, rSmall = 17 * d, rClick = 17 * d, off = 1.65f * rFace;
        n = 0;
        // Shoulders in the band's top corners, ZL / ZR outside, L / R inside, minus / plus next to them
        float shY = y0 + m + 0.7f * rSh;
        add(BUTTON, ZL, 0, SHAPE_SHOULDER, m + rSh, shY, rSh, "ZL");
        add(BUTTON, L, 0, SHAPE_SHOULDER, m + 3 * rSh + 10 * d, shY, rSh, "L");
        add(BUTTON, ZR, 0, SHAPE_SHOULDER, w - m - rSh, shY, rSh, "ZR");
        add(BUTTON, R, 0, SHAPE_SHOULDER, w - m - 3 * rSh - 10 * d, shY, rSh, "R");
        add(BUTTON, MINUS, 0, SHAPE_ROUND, m + 4 * rSh + 22 * d + rSmall, shY, rSmall, "−");
        add(BUTTON, PLUS, 0, SHAPE_ROUND, w - m - 4 * rSh - 22 * d - rSmall, shY, rSmall, "+");
        // Left: the stick high, the D-pad low, centred in the bar when it is wide enough
        float top = shY + rSh + 10 * d;
        float lx = Math.max(m + rStick, bar / 2), ly = Math.max(y0 + bh * 0.45f, top + rStick);
        int ls = add(STICK, 0, 0, SHAPE_ROUND, lx, ly, rStick, "");
        add(DPAD, UP | DOWN | LEFT | RIGHT, 0, SHAPE_ROUND, Math.max(m + rPad, bar / 2), h - m - rPad, rPad, "");
        float diag = (rStick + rClick + 6 * d) * 0.7071f;
        add(BUTTON, LS, 0, SHAPE_ROUND, lx + diag, ly + diag, rClick, "L3");
        // Right: the face buttons high (A right, B bottom, X top, Y left, as on a Switch), the right stick low
        float fx = Math.min(w - m - rFace - off, w - bar / 2), fy = ly;
        add(BUTTON, A, 0, SHAPE_ROUND, fx + off, fy, rFace, "A");
        add(BUTTON, B, 0, SHAPE_ROUND, fx, fy + off, rFace, "B");
        add(BUTTON, X, 0, SHAPE_ROUND, fx, fy - off, rFace, "X");
        add(BUTTON, Y, 0, SHAPE_ROUND, fx - off, fy, rFace, "Y");
        float rx = Math.min(w - m - rRight, w - bar / 2), ry = h - m - rRight;
        add(STICK, 0, 1, SHAPE_ROUND, rx, ry, rRight, "");
        float diagR = (rRight + rClick + 6 * d) * 0.7071f;
        add(BUTTON, RS, 0, SHAPE_ROUND, rx - diagR, ry - diagR, rClick, "R3");
        // Push apart what still overlaps (a large size on a small screen): the later control moves towards the middle
        for (int pass = 0; pass < 4; pass++)
            for (int j = 0; j < n; j++)
                for (int i = 0; i < j; i++) {
                    float dx = cx[j] - cx[i], dy = cy[j] - cy[i], need = r[i] + r[j] + 2 * d;
                    if (dx * dx + dy * dy >= need * need) continue;
                    float move = (float) Math.sqrt(Math.max(0, need * need - dy * dy)) - Math.abs(dx);
                    cx[j] += cx[j] < w / 2f ? move : -move;
                }
        groups(w, h, u);
        java.util.List<String> keys = new java.util.ArrayList<>();
        for (int i = 0; i < n; i++) keys.add(controlKey(i));
        for (int i = 0; i < n; i++) hid[i] = hidden.contains(keys.get(i));
        if (!editing) hideFromLayout();   // the editor keeps them (dimmed) so a tap can show them again; play leaves them out of the picture and of the host's layout
        addOwn(w, h, d);
        tr = 10 * u; tx = w / 2f; ty = m + tr;   // small and faint (onDraw); its touch area is larger (onToggle)
        // The host's units: centres normalized to the view, radii in units of its height; a stick's grab ring is its own (input_map.c)
        int parked = Long.bitCount(timedBits), sent = nHost + parked;
        float[] f = new float[sent * 6];
        for (int i = nHost, k = 0; i < sent; k++) {   // the macros' Switch buttons, off the view (sendTimed)
            if ((timedBits >> k & 1) == 0) continue;
            f[6 * i] = BUTTON; f[6 * i + 1] = 1L << k; f[6 * i + 3] = TIMED_X - 2 * k; f[6 * i + 4] = 0.5f; f[6 * i + 5] = 0.05f;
            i++;
        }
        for (int i = 0; i < nHost; i++) {
            f[6 * i] = kind[i]; f[6 * i + 1] = buttons[i]; f[6 * i + 2] = stick[i];
            f[6 * i + 3] = cx[i] / w; f[6 * i + 4] = cy[i] / h; f[6 * i + 5] = r[i] / h;
        }
        int kept = input ? Native.touchControlsSet(f) : -1;
        boolean was = available;
        available = kept == sent;
        if (!available && was != available) Native.note("on-screen controls: this host takes no layout (" + kept + "): not drawn");
        if (!editing) Native.note(String.format(java.util.Locale.ROOT, "on-screen controls: %d in a %dx%d view (%.1f dp high, %.2f px a unit, band from y %.0f, screen %s%s), picture x %.3f y %.3f, size %.2f, opacity %.2f, %s",
                n, w, h, h / dp, u, y0, prof, custom() ? ", the user's layout" : "", picX, picY, scale, opacity, active() ? "shown" : "hidden")
                + (stretch || pictureSize < PictureFit.SIZE_MAX ? ", picture " + (stretch ? "stretched" : "fitted") + " at " + pictureSize + " %" : ""));
        apply();
    }

    /** The key of control i in TouchHidden's set: a button's own name, "stick0" / "stick1", "dpad" */
    private String controlKey(int i) {
        if (kind[i] == STICK) return "stick" + stick[i];
        if (kind[i] == DPAD) return "dpad";
        return KEY_NAMES[Long.numberOfTrailingZeros(buttons[i])];
    }
    private static final String[] KEY_NAMES = {"a", "b", "x", "y", "l3", "r3", "l", "r", "zl", "zr", "plus", "minus", "left", "up", "right", "down"};   // DM_BTN_* bit order
    private static java.util.List<String> allKeys() {
        return java.util.Arrays.asList("zl", "l", "zr", "r", "minus", "plus", "stick0", "dpad", "l3", "a", "b", "x", "y", "stick1", "r3");
    }

    /** Leaves the hidden controls out of the layout (the arrays shrink; the groups' bounds were taken with them, so nothing else moves) */
    private void hideFromLayout() {
        int j = 0;
        for (int i = 0; i < n; i++) {
            if (hid[i]) continue;
            if (j != i) { kind[j] = kind[i]; buttons[j] = buttons[i]; stick[j] = stick[i]; shape[j] = shape[i]; cx[j] = cx[i]; cy[j] = cy[i]; r[j] = r[i]; label[j] = label[i]; }
            hid[j] = false; j++;
        }
        n = j;
    }

    /** The control under a point in the editor, or -1 (the shoulders are wider than tall) */
    private int controlAt(float x, float y) {
        for (int i = n - 1; i >= 0; i--) {
            float dx = Math.abs(x - cx[i]), dy = Math.abs(y - cy[i]);
            if (shape[i] == SHAPE_SHOULDER ? dx <= r[i] && dy <= r[i] * 0.62f : dx * dx + dy * dy <= r[i] * r[i]) return i;
        }
        return -1;
    }

    // ---- The user's layout: groups moved and scaled, the picture placed, kept per screen shape ----
    private int groupOf(int i) {
        long b = buttons[i];
        if (kind[i] == STICK) return stick[i] == 0 ? 0 : 3;
        if (kind[i] == DPAD) return 1;
        if (b == LS) return 0;
        if (b == RS) return 3;
        if ((b & (A | B | X | Y)) != 0) return 2;
        if ((b & (ZL | L | MINUS)) != 0) return 4;
        return 5;
    }

    /** Moves and scales each group as the user left it, around the centre of where the automatic layout put it, kept inside the view; gbox gets each group's bounds */
    private void groups(int w, int h, float u) {
        for (int g = 0; g < GROUPS; g++) {
            float sx = 0, sy = 0; int k = 0;
            for (int i = 0; i < n; i++) if (groupOf(i) == g) { sx += cx[i]; sy += cy[i]; k++; }
            if (k == 0) { gbox[g] = null; continue; }
            float mx = sx / k, my = sy / k, sc = gsc[g];
            float x0 = Float.MAX_VALUE, y0 = Float.MAX_VALUE, x1 = -Float.MAX_VALUE, y1 = -Float.MAX_VALUE;
            for (int i = 0; i < n; i++) {
                if (groupOf(i) != g) continue;
                cx[i] = mx + (cx[i] - mx) * sc + gdx[g] * u; cy[i] = my + (cy[i] - my) * sc + gdy[g] * u; r[i] *= sc;
                x0 = Math.min(x0, cx[i] - r[i]); y0 = Math.min(y0, cy[i] - r[i]); x1 = Math.max(x1, cx[i] + r[i]); y1 = Math.max(y1, cy[i] + r[i]);
            }
            float ox = x0 < 0 ? -x0 : x1 > w ? w - x1 : 0, oy = y0 < 0 ? -y0 : y1 > h ? h - y1 : 0;   // off the view: back inside
            if (ox != 0 || oy != 0) for (int i = 0; i < n; i++) if (groupOf(i) == g) { cx[i] += ox; cy[i] += oy; }
            gbox[g] = new RectF(x0 + ox, y0 + oy, x1 + ox, y1 + oy);
        }
    }

    private boolean custom() {
        for (int g = 0; g < GROUPS; g++) if (gdx[g] != 0 || gdy[g] != 0 || gsc[g] != 1) return true;
        return placeX != 0.5f || placeY != defY() || !hidden.isEmpty() || !own.isEmpty();
    }

    private void load() {
        button = toggleButton(getContext());
        for (int g = 0; g < GROUPS; g++) {
            String[] v = prefs().getString("group" + g + "@" + prof, "0 0 1").split(" ");
            try { gdx[g] = Float.parseFloat(v[0]); gdy[g] = Float.parseFloat(v[1]); gsc[g] = Float.parseFloat(v[2]); }
            catch (RuntimeException e) { gdx[g] = 0; gdy[g] = 0; gsc[g] = 1; }
        }
        hidden = TouchHidden.parse(prefs().getString("hidden@" + prof, ""), allKeys());
        own = OwnButtons.parse(prefs().getString("own@" + prof, null), prof);
        String[] v = prefs().getString("picture@" + prof, "0.5 " + defY()).split(" ");
        try { placeX = Float.parseFloat(v[0]); placeY = Float.parseFloat(v[1]); } catch (RuntimeException e) { placeX = 0.5f; placeY = defY(); }
    }

    private void saveLayout() {
        SharedPreferences.Editor e = prefs().edit();
        for (int g = 0; g < GROUPS; g++) e.putString("group" + g + "@" + prof, gdx[g] + " " + gdy[g] + " " + gsc[g]);
        e.putString("hidden@" + prof, TouchHidden.encode(hidden));
        e.putString("picture@" + prof, placeX + " " + placeY).commit();   // commit: the game process may end right after (Stop)
    }

    private void relayout() { layout(getWidth(), getHeight()); }

    /** Where the picture sits vertically on this screen: 0 top, 0.5 centred, 1 bottom (the panel's Picture row); never scaled or cropped */
    float picturePosition() { return placeY; }
    void setPicturePosition(float y) {
        if (prof == null) return;   // not laid out yet
        placeY = Math.max(0, Math.min(1, y));
        relayout(); saveLayout();
        Native.note(String.format(java.util.Locale.ROOT, "picture placed at y %.2f of the free space on screen %s", placeY, prof));
    }

    /** Run when the editor opens, before it draws: closes what opened it (the in-game panel sets it to its close) and hides what lies over the controls (Paused) */
    Runnable onEditStart;
    /** Run when the editor closes (Done): shows again what onEditStart hid */
    Runnable onEditEnd;

    boolean editing() { return editing; }

    /** The layout editor: drag a group of controls to move it, pinch it to resize it, drag the picture to move it into the black bars; Done keeps it for this screen shape */
    void startEditLayout() {
        if (editing || prof == null) return;
        if (onEditStart != null) onEditStart.run();
        editing = true; shown = true; gamepad = false;
        Native.note("on-screen controls: the layout editor is open (screen " + prof + ")");
        relayout();   // every control, the hidden ones too, so a tap can show them
        apply();
    }

    private void endEditLayout() {
        editing = false; dragG = -1; dragId = -1; pinchId = -1;
        saveLayout(); relayout();
        if (onEditEnd != null) onEditEnd.run();
    }

    private void resetLayout() {
        Arrays.fill(gdx, 0); Arrays.fill(gdy, 0); Arrays.fill(gsc, 1); placeX = 0.5f; placeY = defY(); hidden = new java.util.LinkedHashSet<>();
        relayout(); saveLayout();
    }

    /** The picture's position on this screen (the in-game panel's Picture rows): Top / Centre / Bottom of the free space */
    void positionRows(Context ctx, LinearLayout box) {
        TextView t = new TextView(ctx);
        t.setText(Tx.s(dev.nxnative.android.R.string.game_position_this_screen));
        android.widget.RadioGroup rg = new android.widget.RadioGroup(ctx);
        rg.setOrientation(LinearLayout.HORIZONTAL);
        String[] names = {Tx.s(dev.nxnative.android.R.string.game_top), Tx.s(dev.nxnative.android.R.string.game_centre), Tx.s(dev.nxnative.android.R.string.game_bottom)};
        float[] at = {0, 0.5f, 1};
        for (int i = 0; i < 3; i++) {
            android.widget.RadioButton b = new android.widget.RadioButton(ctx);
            b.setText(names[i]); b.setId(4100 + i);   // fixed: the panel is built again on each open and each look change (generateViewId would climb into the other rows' ids)
            rg.addView(b);
            if (Math.abs(placeY - at[i]) < 0.01f) b.setChecked(true);
            float y = at[i];
            b.setOnCheckedChangeListener((v, on) -> { if (on) setPicturePosition(y); });
        }
        box.addView(t); box.addView(rg);
    }

    // ---- The editor's touches ----
    private boolean editTouch(MotionEvent e) {
        int act = e.getActionMasked(), i = e.getActionIndex(), id = e.getPointerId(i);
        float x = e.getX(i), y = e.getY(i);
        switch (act) {
            case MotionEvent.ACTION_DOWN: {
                for (int k = 0; k < tool.length; k++) if (tool[k] != null && tool[k].contains(x, y)) { toolTap(k); return true; }
                dragG = -1;
                float pad = 10 * unit();
                tapI = controlAt(x, y); tapOwn = tapI < 0 ? -1 : ownAt[tapI]; ownMoved = false;
                if (tapOwn >= 0) { dragG = GROUPS + 1 + tapOwn; tapI = -1; }   // one of the player's own: moved and resized by itself
                for (int g = 0; g < GROUPS && dragG < 0; g++)
                    if (gbox[g] != null && x >= gbox[g].left - pad && x <= gbox[g].right + pad && y >= gbox[g].top - pad && y <= gbox[g].bottom + pad) { dragG = g; break; }
                if (dragG < 0 && x >= picX * getWidth() && x <= (picX + picW) * getWidth() && y >= picY * getHeight() && y <= (picY + picH) * getHeight()) dragG = GROUPS;
                dragId = id; lastX = x; lastY = y; downX = x; downY = y; moved = false;
                invalidate();
                return true;
            }
            case MotionEvent.ACTION_POINTER_DOWN:
                if (dragG >= 0 && dragG != GROUPS && pinchId < 0) {
                    int j = e.findPointerIndex(dragId);
                    if (j < 0) return true;
                    pinchId = id; pinchD0 = (float) Math.hypot(x - e.getX(j), y - e.getY(j)); pinchS0 = dragG > GROUPS ? own.get(dragG - GROUPS - 1).size : gsc[dragG];
                }
                return true;
            case MotionEvent.ACTION_MOVE: {
                int j = e.findPointerIndex(dragId);
                if (dragG < 0 || j < 0) return true;
                float mx = e.getX(j), my = e.getY(j), u = unit();
                if (!moved && pinchId < 0) {   // a tap stays put: the drag starts only past a slop of 8 units, from there
                    if (Math.hypot(mx - downX, my - downY) < 8 * u) return true;
                    moved = true; lastX = mx; lastY = my;
                }
                if (dragG > GROUPS) {
                    ControlsDoc.Control c = own.get(dragG - GROUPS - 1);
                    int q = pinchId < 0 ? -1 : e.findPointerIndex(pinchId);
                    ownMoved = moved = true;
                    if (q >= 0 && pinchD0 > 0) c.size = Math.max(ControlsDoc.SIZE_MIN, Math.min(ControlsDoc.SIZE_MAX, pinchS0 * (float) Math.hypot(mx - e.getX(q), my - e.getY(q)) / pinchD0));
                    else if (pinchId < 0) { c.x = snap(c.x + (mx - lastX) / getWidth()); c.y = snap(c.y + (my - lastY) / getHeight()); }
                } else if (pinchId >= 0) {
                    int q = e.findPointerIndex(pinchId);
                    if (q >= 0 && pinchD0 > 0) gsc[dragG] = Math.max(0.5f, Math.min(2f, pinchS0 * (float) Math.hypot(mx - e.getX(q), my - e.getY(q)) / pinchD0));
                } else if (dragG < GROUPS) {
                    gdx[dragG] += (mx - lastX) / u; gdy[dragG] += (my - lastY) / u;
                } else {
                    float fx = getWidth() * (1 - picW), fy = getHeight() * (1 - picH);
                    if (fx > 1) placeX = snap(placeX + (mx - lastX) / fx);
                    if (fy > 1) placeY = snap(placeY + (my - lastY) / fy);
                }
                lastX = mx; lastY = my;
                relayout();
                return true;
            }
            case MotionEvent.ACTION_POINTER_UP:
                if (id == pinchId) { pinchId = -1; moved = true; }
                else if (id == dragId) { dragG = -1; dragId = -1; pinchId = -1; }
                return true;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (act == MotionEvent.ACTION_UP && !moved && tapI >= 0) toggleHidden(tapI);
                if (act == MotionEvent.ACTION_UP && !moved && tapOwn >= 0) ownDialog(tapOwn);
                if (ownMoved) { ownMoved = false; keepOwn(); }
                if (dragG == GROUPS) { placeX = snapEnd(placeX); placeY = snapEnd(placeY); relayout(); }
                dragG = -1; dragId = -1; pinchId = -1; tapI = -1; tapOwn = -1;
                saveLayout(); invalidate();
                return true;
            default:
                return true;
        }
    }

    // The picture's position: free while dragged (clamped), pulled to the top, the centre and the bottom near them
    private static float snap(float v) { return Math.max(0, Math.min(1, v)); }
    private static float snapEnd(float v) {
        for (float t : new float[] {0, 0.5f, 1}) if (Math.abs(v - t) < 0.06f) return t;
        return v;
    }

    /** A tap on a control in the editor: hide it, or show it again (the last visible one stays); kept with the layout of this screen shape at Done and at each tap */
    private void toggleHidden(int i) {
        java.util.Set<String> now = TouchHidden.toggle(hidden, controlKey(i), allKeys());
        if (now.equals(hidden)) return;
        hidden = now;
        if (haptics) performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        Native.note("on-screen controls: " + controlKey(i) + (hidden.contains(controlKey(i)) ? " hidden" : " shown") + " on screen " + prof);
        relayout(); saveLayout();
    }

    private void toolTap(int k) {
        if (haptics) performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        if (k <= 2) { placeY = k * 0.5f; relayout(); saveLayout(); }
        else if (k == 3) resetLayout();
        else if (k == 5) buttonsDialog();
        else { endEditLayout(); Native.note("on-screen controls: layout kept for screen " + prof + (custom() ? "" : " (the automatic one)")); }
        invalidate();
    }

    // ---- Touches: the show / hide button is the launcher's; every other pointer goes to the host ----
    private void send(int action, int id, float x, float y) {
        // 3DECKER-NX: a first finger makes the host drop every other one (input_map.c), a macro's own too: while one presses, it comes as one more finger
        if (action == MotionEvent.ACTION_DOWN && timedDown != 0) { send(MotionEvent.ACTION_POINTER_UP, id, x, y); action = MotionEvent.ACTION_POINTER_DOWN; }
        if (input) Native.touch(action, id, x / getWidth(), y / getHeight());
    }

    private boolean onToggle(float x, float y) { float dx = x - tx, dy = y - ty, g = tr * 2.4f; return button && visible() && dx * dx + dy * dy <= g * g; }   // 24 units: a 48 dp target

    @Override public boolean onTouchEvent(MotionEvent e) {
        if (editing) return editTouch(e);
        int act = e.getActionMasked();
        // 3DECKER-NX: a new gesture. A show / hide press whose lift went elsewhere (the clean picture, the layout editor) left its id here: the next finger with that id was pressed and never let go
        if (act == MotionEvent.ACTION_DOWN && toggleId >= 0) { toggleId = -1; removeCallbacks(longPress); }
        if (act == MotionEvent.ACTION_DOWN) { lookEnd(); Arrays.fill(ownPtr, -1); }
        if (clean) {   // nothing is drawn; every touch in the picture is the game's touchscreen
            switch (act) {
                case MotionEvent.ACTION_DOWN:
                case MotionEvent.ACTION_POINTER_DOWN:
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_POINTER_UP: {
                    int i = e.getActionIndex();
                    send(act, e.getPointerId(i), e.getX(i), e.getY(i));
                    break;
                }
                case MotionEvent.ACTION_MOVE:
                    for (int i = 0; i < e.getPointerCount(); i++) send(act, e.getPointerId(i), e.getX(i), e.getY(i));
                    break;
                case MotionEvent.ACTION_CANCEL:
                    send(act, 0, 0, 0);
                    break;
                default:
                    return true;
            }
            return true;
        }
        switch (act) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN: {
                int i = e.getActionIndex(), id = e.getPointerId(i);
                if (toggleId < 0 && onToggle(e.getX(i), e.getY(i))) {
                    toggleId = id; toggleLong = false;
                    postDelayed(longPress, 600);
                    if (haptics) performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
                    return true;
                }
                if (ownDown(act, id, e.getX(i), e.getY(i))) break;
                if (lookDown(act, id, e.getX(i), e.getY(i), e.getEventTime())) break;
                send(act, id, e.getX(i), e.getY(i));
                break;
            }
            case MotionEvent.ACTION_MOVE:
                for (int i = 0; i < e.getPointerCount(); i++) if (e.getPointerId(i) == lookId) lookMove(e.getX(i), e.getY(i), e.getEventTime(), false);
                else if (e.getPointerId(i) != toggleId && !ownPointer(e.getPointerId(i))) send(act, e.getPointerId(i), e.getX(i), e.getY(i));
                break;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP: {
                int i = e.getActionIndex(), id = e.getPointerId(i);
                if (id == toggleId) {
                    toggleId = -1;
                    removeCallbacks(longPress);
                    if (!toggleLong && onToggle(e.getX(i), e.getY(i))) toggle();
                    return true;
                }
                if (id == lookId) { lookMove(e.getX(i), e.getY(i), e.getEventTime(), true); break; }
                if (ownPointer(id)) { timed.release(ownPtr[id]); ownPtr[id] = -1; runTimed(); break; }   // a macro plays on to its end
                send(act, id, e.getX(i), e.getY(i));
                break;
            }
            case MotionEvent.ACTION_CANCEL:
                toggleId = -1;
                removeCallbacks(longPress);
                lookEnd();
                Arrays.fill(ownPtr, -1);
                stopTimed();
                send(act, 0, 0, 0);
                break;
            default:
                return true;
        }
        poll();
        return true;
    }

    /** What the controls hold after a touch: a tick for each new press, a redraw when anything changed */
    private void poll() {
        if (!active()) return;
        float s0 = sticks[0], s1 = sticks[1], s2 = sticks[2], s3 = sticks[3];
        Native.touchControlsState(pressed, sticks);
        for (int i = nHost; i < n; i++) pressed[i] = timed.on(ownAt[i]) ? buttons[i] : 0;   // a macro shows pressed while it plays (the host's numbers there are the controls off the view)
        boolean changed = s0 != sticks[0] || s1 != sticks[1] || s2 != sticks[2] || s3 != sticks[3], tick = false;
        for (int i = 0; i < n; i++) {
            if (pressed[i] != prev[i]) changed = true;
            if ((pressed[i] & ~prev[i]) != 0) tick = true;
            prev[i] = pressed[i];
        }
        if (tick && haptics) performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
        if (changed) invalidate();
    }

    // ---- Drawing ----
    private float dim = 1f;   // 0.3 while a hidden control is drawn in the editor
    private int alpha(float a) { return Math.max(0, Math.min(255, Math.round(255 * a * opacity * dim))); }

    @Override protected void onDraw(Canvas c) {
        if (!available || clean || !visible() && !editing) return;
        float dp = getResources().getDisplayMetrics().density;
        line.setStrokeWidth(Math.max(1.5f, 1.6f * dp));
        if (editing) { drawControls(c); drawEditor(c, dp); return; }
        // The show / hide button (when it is on): a small pad outline, mostly transparent over the game, fainter still while the controls are hidden
        boolean on = active();
        if (button) {
            float ta = on ? 1f : 0.7f;
            fill.setColor(Color.argb(Math.round(255 * 0.15f * ta), 0, 0, 0));
            c.drawCircle(tx, ty, tr, fill);
            line.setColor(Color.argb(Math.round(255 * 0.4f * ta), 255, 255, 255));
            c.drawCircle(tx, ty, tr, line);
            rect.set(tx - tr * 0.6f, ty - tr * 0.3f, tx + tr * 0.6f, ty + tr * 0.35f);
            c.drawRoundRect(rect, tr * 0.3f, tr * 0.3f, line);
            if (!on) c.drawLine(tx - tr * 0.65f, ty + tr * 0.65f, tx + tr * 0.65f, ty - tr * 0.65f, line);
        }
        if (!on) return;
        drawControls(c);
    }

    private void drawControls(Canvas c) {
        for (int i = 0; i < n; i++) {
            boolean off = editing && hid[i];   // hidden by the player: faint with a stroke through it, in the editor only
            boolean held = pressed[i] != 0 && !off;
            dim = off ? 0.35f : 1f;
            fill.setColor(held ? Color.argb(alpha(0.55f), 255, 255, 255) : Color.argb(alpha(0.35f), 0, 0, 0));
            line.setColor(Color.argb(alpha(0.9f), 255, 255, 255));
            if (kind[i] == STICK) drawStick(c, i);
            else if (kind[i] == DPAD) drawDpad(c, i);
            else {
                if (shape[i] == SHAPE_SHOULDER) {
                    rect.set(cx[i] - r[i], cy[i] - r[i] * 0.62f, cx[i] + r[i], cy[i] + r[i] * 0.62f);
                    c.drawRoundRect(rect, r[i] * 0.5f, r[i] * 0.5f, fill);
                    c.drawRoundRect(rect, r[i] * 0.5f, r[i] * 0.5f, line);
                } else {
                    c.drawCircle(cx[i], cy[i], r[i], fill);
                    c.drawCircle(cx[i], cy[i], r[i], line);
                }
                text.setColor(held ? Color.argb(alpha(1f), 0, 0, 0) : Color.argb(alpha(1f), 255, 255, 255));
                text.setTextSize(r[i] * (label[i].length() > 1 ? 0.72f : 0.95f));
                if (ownAt[i] >= 0) fitText(label[i], 1.7f * r[i]);
                c.drawText(label[i], cx[i], cy[i] - (text.descent() + text.ascent()) / 2, text);
            }
            if (off) { line.setColor(Color.argb(Math.round(255 * 0.8f), 255, 120, 120)); c.drawLine(cx[i] - r[i] * 0.7f, cy[i] + r[i] * 0.7f, cx[i] + r[i] * 0.7f, cy[i] - r[i] * 0.7f, line); }
            dim = 1f;
        }
    }

    /** The text smaller when it is wider than room */
    private void fitText(String s, float room) { float w = text.measureText(s); if (w > room) text.setTextSize(text.getTextSize() * room / w); }

    /** The editor: the picture's outline, each group's frame (the one held filled), the buttons along the top and what to do */
    private void drawEditor(Canvas c, float dp) {
        int w = getWidth(), h = getHeight();
        float u = unit();
        line.setColor(Color.argb(200, 255, 210, 60));
        rect.set(picX * w, picY * h, (picX + picW) * w, (picY + picH) * h);
        if (dragG == GROUPS) { fill.setColor(Color.argb(50, 255, 210, 60)); c.drawRect(rect, fill); }
        c.drawRect(rect, line);
        for (int g = 0; g < GROUPS; g++) {
            if (gbox[g] == null) continue;
            line.setColor(g == dragG ? Color.argb(255, 255, 210, 60) : Color.argb(160, 255, 255, 255));
            rect.set(gbox[g]); rect.inset(-4 * u, -4 * u);
            if (g == dragG) { fill.setColor(Color.argb(60, 255, 210, 60)); c.drawRoundRect(rect, 8 * u, 8 * u, fill); }
            c.drawRoundRect(rect, 8 * u, 8 * u, line);
        }
        for (int i = 0; i < n; i++) {   // the player's own buttons, a frame each
            if (ownAt[i] < 0) continue;
            line.setColor(dragG == GROUPS + 1 + ownAt[i] ? Color.argb(255, 255, 210, 60) : Color.argb(160, 255, 255, 255));
            c.drawCircle(cx[i], cy[i], r[i] + 4 * u, line);
        }
        float gap = 8 * u, bw = Math.min(74 * u, (w - 2 * gap - (TOOL.length - 1) * gap) / TOOL.length), bh = 34 * u, x = (w - (TOOL.length * bw + (TOOL.length - 1) * gap)) / 2, y = 14 * u;
        for (int k : TOOL_ORDER) {
            if (tool[k] == null) tool[k] = new RectF();
            tool[k].set(x, y, x + bw, y + bh);
            boolean cur = k <= 2 && Math.abs(placeY - k * 0.5f) < 0.01f;
            fill.setColor(k == 4 ? Color.argb(230, 255, 210, 60) : cur ? Color.argb(230, 255, 255, 255) : Color.argb(200, 40, 40, 40));
            c.drawRoundRect(tool[k], 8 * u, 8 * u, fill);
            line.setColor(Color.argb(220, 255, 255, 255));
            c.drawRoundRect(tool[k], 8 * u, 8 * u, line);
            text.setColor(k == 4 || cur ? Color.BLACK : Color.WHITE);
            String name = k == 5 ? say(TOOL[k]) : Tx.arr(dev.nxnative.android.R.array.arr_touch_tool)[k];
            text.setTextSize(15 * u); fitText(name, bw - 6 * u);
            c.drawText(name, tool[k].centerX(), tool[k].centerY() - (text.descent() + text.ascent()) / 2, text);
            x += bw + gap;
        }
        text.setTextSize(13 * u);
        text.setColor(Color.argb(230, 255, 255, 255));
        ControlsDoc.Control held = dragG > GROUPS && dragG - GROUPS - 1 < own.size() ? own.get(dragG - GROUPS - 1) : null;
        String hint = held != null ? Tx.s(dev.nxnative.android.R.string.game_group_drag_to_move, ControlsDoc.label(held), Math.round(held.size * 100)) : dragG >= 0 && dragG < GROUPS ? Tx.s(dev.nxnative.android.R.string.game_group_drag_to_move, GROUP_NAME[dragG], Math.round(gsc[dragG] * 100))
                : dragG == GROUPS ? Tx.s(dev.nxnative.android.R.string.game_picture_drag_into_the_black) : Tx.s(dev.nxnative.android.R.string.game_drag_a_control_or_the);
        c.drawText(hint, w / 2f, y + bh + 22 * u, text);
        c.drawText(Tx.s(dev.nxnative.android.R.string.game_tap_a_control_to_hide_or_show), w / 2f, y + bh + 42 * u, text);
        if (!own.isEmpty()) c.drawText(say("Tap a button you added to change or remove it"), w / 2f, y + bh + 62 * u, text);
    }

    private void drawStick(Canvas c, int i) {
        float sx = sticks[2 * stick[i]], sy = sticks[2 * stick[i] + 1];
        boolean held = sx != 0 || sy != 0;
        fill.setColor(Color.argb(alpha(0.25f), 0, 0, 0));
        c.drawCircle(cx[i], cy[i], r[i], fill);
        c.drawCircle(cx[i], cy[i], r[i], line);
        float k = r[i] * 0.55f, kx = cx[i] + sx * k, ky = cy[i] - sy * k;
        fill.setColor(held ? Color.argb(alpha(0.6f), 255, 255, 255) : Color.argb(alpha(0.4f), 90, 90, 90));
        c.drawCircle(kx, ky, r[i] * 0.45f, fill);
        c.drawCircle(kx, ky, r[i] * 0.45f, line);
    }

    private void drawDpad(Canvas c, int i) {
        float x = cx[i], y = cy[i], rr = r[i], w = rr * 0.36f;
        fill.setColor(Color.argb(alpha(0.25f), 0, 0, 0));
        c.drawCircle(x, y, rr, fill);
        c.drawCircle(x, y, rr, line);
        long[] dirs = {UP, RIGHT, DOWN, LEFT};
        for (int k = 0; k < 4; k++) {
            boolean held = (pressed[i] & dirs[k]) != 0;
            path.reset();
            // a triangle pointing away from the centre, rotated a quarter turn per direction
            float[] pts = {0, -rr * 0.82f, w, -rr * 0.38f, -w, -rr * 0.38f};
            for (int j = 0; j < 6; j += 2) {
                float px = pts[j], py = pts[j + 1];
                for (int t = 0; t < k; t++) { float q = px; px = -py; py = q; }
                if (j == 0) path.moveTo(x + px, y + py); else path.lineTo(x + px, y + py);
            }
            path.close();
            fill.setColor(held ? Color.argb(alpha(0.9f), 255, 255, 255) : Color.argb(alpha(0.35f), 255, 255, 255));
            c.drawPath(path, fill);
        }
    }

    // ---- Settings: opacity, size and the haptic tick, kept in the app's preferences ----
    /** What a long press on the show / hide button opens: GameActivity's in-game panel (SidePanel), which holds these rows (controlRows) */
    Runnable openSettings;
    private void settings() { if (openSettings != null) openSettings.run(); }

    /** The on-screen controls' rows of the in-game panel: Auto / On / Off, opacity, size, the haptic tick, the log over the game, Reset and the layout editor; each applies at once (kept for every game) */
    void controlRows(Context ctx, LinearLayout box) {
        RadioGroup mg = new RadioGroup(ctx);
        mg.setOrientation(RadioGroup.HORIZONTAL);
        for (int i = 0; i < MODE_NAMES.length; i++) { RadioButton b = new RadioButton(ctx); b.setId(4000 + i); b.setText(Tx.arr(dev.nxnative.android.R.array.arr_touch_mode)[i]); mg.addView(b); }
        mg.check(4000 + mode);
        mg.setOnCheckedChangeListener((g, id) -> { mode(ctx, id - 4000); setMode(id - 4000); });
        box.addView(mg);
        TextView ol = new TextView(ctx), sl = new TextView(ctx);
        SeekBar os = new SeekBar(ctx), ss = new SeekBar(ctx);
        CheckBox hb = new CheckBox(ctx), lb = new CheckBox(ctx), tb = new CheckBox(ctx);
        os.setMax(90); os.setProgress(Math.round(opacity * 100) - 10);   // 10..100 %
        ss.setMax(90); ss.setProgress(Math.round(scale * 100) - 60);     // 60..150 %
        os.setKeyProgressIncrement(5); ss.setKeyProgressIncrement(5);   // the D-pad's left / right: 5 % a press
        hb.setText(Tx.s(dev.nxnative.android.R.string.game_vibrate_on_press)); hb.setChecked(haptics);
        lb.setText(Tx.s(dev.nxnative.android.R.string.game_show_the_log_over_the)); lb.setChecked(showLog(ctx));
        tb.setText(Tx.s(dev.nxnative.android.R.string.game_show_hide_button_top_centre)); tb.setChecked(button);
        tb.setOnCheckedChangeListener((b, v) -> setToggleButton(v));
        Runnable labels = () -> { ol.setText(Tx.s(dev.nxnative.android.R.string.game_opacity_pct, os.getProgress() + 10)); sl.setText(Tx.s(dev.nxnative.android.R.string.game_size_percent, ss.getProgress() + 60)); };
        labels.run();
        SeekBar.OnSeekBarChangeListener live = new SeekBar.OnSeekBarChangeListener() {
            @Override public void onProgressChanged(SeekBar b, int v, boolean user) {
                labels.run();
                opacity = (os.getProgress() + 10) / 100f;
                float ns = (ss.getProgress() + 60) / 100f;
                if (ns != scale) { scale = ns; layout(getWidth(), getHeight()); }
                invalidate();
                save();
            }
            @Override public void onStartTrackingTouch(SeekBar b) {}
            @Override public void onStopTrackingTouch(SeekBar b) {}
        };
        os.setOnSeekBarChangeListener(live);
        ss.setOnSeekBarChangeListener(live);
        hb.setOnCheckedChangeListener((b, v) -> { haptics = v; save(); });
        lb.setOnCheckedChangeListener((b, v) -> prefs().edit().putBoolean("log", v).commit());
        android.widget.Button reset = new android.widget.Button(ctx);
        reset.setText(Tx.s(dev.nxnative.android.R.string.game_reset_the_controls));
        reset.setOnClickListener(v -> { os.setProgress(50); ss.setProgress(40); hb.setChecked(true); });   // 60 % opacity, 100 % size, the tick on
        box.addView(ol); box.addView(os); box.addView(sl); box.addView(ss); box.addView(hb); box.addView(lb); box.addView(tb); box.addView(reset);
        android.widget.Button ed = new android.widget.Button(ctx);   // the layout editor (runs onEditStart); the picture's position is in the panel's Picture rows (positionRows)
        ed.setText(Tx.s(dev.nxnative.android.R.string.game_edit_the_controls_layout));
        ed.setOnClickListener(v -> startEditLayout());
        box.addView(ed);
    }

    /** Whether GameActivity keeps the newest log lines over the picture once the game draws (off by default; the settings dialog's last box) */
    static boolean showLog(Context c) { return Prefs.open(c, "touch_controls").getBoolean("log", false); }
    static void showLog(Context c, boolean on) { Prefs.open(c, "touch_controls").edit().putBoolean("log", on).commit(); }

    private void save() { prefs().edit().putFloat("opacity", opacity).putFloat("scale", scale).putBoolean("haptics", haptics).commit(); }
}
