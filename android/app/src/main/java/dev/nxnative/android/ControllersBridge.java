package dev.nxnative.android;

import android.content.Context;
import android.view.Window;

/** What the Controllers page (dev.peanuts.controllers) needs of this package, as CrtBridge: Prefs and PadFocus are package-private */
public final class ControllersBridge {
    private ControllersBridge() {}

    /** Settings' focus frame for a controller on every focused view of the window */
    public static void watch(Window w) { PadFocus.watch(w); }

    /** Rumble in every game (a game can still turn it off for itself) */
    public static boolean rumble(Context c) { return Prefs.rumble(c); }
    public static void rumble(Context c, boolean on) { Prefs.rumbleDefault(c, on); }

    /** The Button mapping a controller's own buttons go over (DM_PAD_MAP's form): the game's own, else (titleId null) Settings' */
    public static String padMap(Context c, String titleId) { return titleId == null ? Prefs.padMap(c) : Prefs.padMap(c, titleId); }

    /** The app's own default Button mapping (the same for every controller), what the set-up's result is measured against */
    public static String appPadMap() { return Prefs.appPadMap(); }

    /** The Button mapping for every game: its editor (Reset goes back to the app's default), and whether one of the player's own is saved */
    public static void editPadMap(android.app.Activity a, Runnable done) { PadMapUi.forDefault(a, done); }
    public static boolean ownPadMap(Context c) { return Prefs.open(c, "launcher").contains("pad_map"); }

    /** The in-game panel's Player 1: the chosen controller's descriptor, "" for automatic */
    public static String padFirst(Context c) { return Prefs.padFirst(c); }
    public static void padFirst(Context c, String key) { Prefs.padFirst(c, key); }

    /** 3DECKER-NX: the motion a controller gives: 2 gyroscope and accelerometer, 1 accelerometer alone, 0 none (PadMotion.gives). Off the UI thread */
    public static int motion(android.view.InputDevice d) { return PadMotion.gives(d); }

    /** 3DECKER-NX: Motion over the cable (PsCable), for the PlayStation controllers the app can read over USB */
    public static final int NOT_ONE = PsCable.NOT_ONE, NO_CABLE = PsCable.NO_CABLE, CABLE = PsCable.CABLE, YES = PsCable.YES, MICROPHONE = PsCable.MICROPHONE;
    public static int cable(Context c, android.view.InputDevice d) { return PsCable.state(c, d); }
    public static boolean cableOn(Context c, android.view.InputDevice d) { return PsCable.on(c, d); }
    public static void cableOn(android.app.Activity a, android.view.InputDevice d, java.util.function.IntConsumer done) { PsCable.on(a, d, done); }
    public static void cableOff(Context c, android.view.InputDevice d) { PsCable.off(c, d); }
    /** A game's player whose controller the app reads over USB: it has another id here, where Android has it again */
    public static boolean overUsb(int id) { return id >= UsbPad.ID_BASE; }
    public static boolean readable(android.view.InputDevice d) { return PsReport.kind(d.getVendorId(), d.getProductId()) != PsReport.NONE; }
    public static void repair(Context c) { PsCable.repair(c); }
    public static boolean testApp(Context c) { return PsUsb.testApp(c); }
    /** The test app's measurement (PsProbe), its lines to done on the UI thread */
    public static void probe(android.app.Activity a, android.view.InputDevice d, java.util.function.Consumer<String> done) {
        android.hardware.usb.UsbDevice u = PsCable.device(a, d);
        if (u == null) return;
        new Thread(() -> { String s = PsProbe.run(a.getApplicationContext(), u); a.runOnUiThread(() -> done.accept(s)); }, "usb-probe").start();
    }
}
