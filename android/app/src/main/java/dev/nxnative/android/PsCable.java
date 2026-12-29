package dev.nxnative.android;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.view.InputDevice;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.IntConsumer;

/**
 * 3DECKER-NX: the launcher's side of PsUsb: Controllers › Motion over the cable, off until the player turns it on for a controller, which is the only time Android's
 * question comes up. UsbAttachPs goes on with it, so Android can keep the yes, and off with the last one. And the repair of a controller a game left behind
 */
final class PsCable {
    private PsCable() {}

    static final int NOT_ONE = 0, NO_CABLE = 1, CABLE = 2;
    static final int YES = 0, REFUSED = 1, MICROPHONE = 2;

    /** NOT_ONE: no controller of PsReport's. NO_CABLE: one, by Bluetooth (or two of its model: not clear). CABLE: it is on USB */
    static int state(Context c, InputDevice d) {
        if (PsReport.kind(d.getVendorId(), d.getProductId()) == PsReport.NONE) return NOT_ONE;
        return device(c, d) == null || PsUsb.android(d.getVendorId(), d.getProductId()).size() != 1 ? NO_CABLE : CABLE;
    }

    static UsbDevice device(Context c, InputDevice d) { return PsUsb.only(c.getSystemService(UsbManager.class), d.getVendorId(), d.getProductId()); }

    static boolean on(Context c, InputDevice d) { return PsUsb.on(c).contains(PsUsb.model(d.getVendorId(), d.getProductId())); }

    static void off(Context c, InputDevice d) {
        PsUsb.set(c, PsUsb.model(d.getVendorId(), d.getProductId()), false);
        if (PsUsb.on(c).isEmpty()) keep(c, false);
    }

    /** Turned on: Android's question when it has not said yes for this connection, then done (YES, REFUSED, MICROPHONE) on the UI thread */
    static void on(Activity a, InputDevice d, IntConsumer done) {
        Context app = a.getApplicationContext();
        UsbManager m = app.getSystemService(UsbManager.class);
        UsbDevice u = device(app, d);
        if (m == null || u == null) { done.accept(REFUSED); return; }
        keep(app, true);   // before the question: Android's window then offers to keep the answer
        if (m.hasPermission(u)) { done.accept(yes(app, d) ? YES : REFUSED); return; }
        String action = app.getPackageName() + ".USB_MOTION_GRANT";
        dev.peanuts.InternalBroadcast.register(app, new BroadcastReceiver() {
            @Override public void onReceive(Context c, Intent i) {
                app.unregisterReceiver(this);
                boolean said = i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
                // Android refuses a device with a microphone, whatever the answer, while microphone access is off for the whole phone (UsbUserPermissionManager)
                if (said && m.hasPermission(u)) { done.accept(yes(app, d) ? YES : REFUSED); return; }
                if (PsUsb.on(app).isEmpty()) keep(app, false);
                done.accept(said ? MICROPHONE : REFUSED);
            }
        }, new IntentFilter(action));
        Intent i = new Intent(action).setPackage(app.getPackageName());
        m.requestPermission(u, PendingIntent.getBroadcast(app, 0, i, (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0) | PendingIntent.FLAG_UPDATE_CURRENT));   // mutable: Android adds the answer
    }

    private static boolean yes(Context c, InputDevice d) { return PsUsb.set(c, PsUsb.model(d.getVendorId(), d.getProductId()), true); }

    private static void keep(Context c, boolean on) {
        try {
            c.getPackageManager().setComponentEnabledSetting(new ComponentName(c.getPackageName(), "dev.nxnative.android.UsbAttachPs"),
                    on ? PackageManager.COMPONENT_ENABLED_STATE_ENABLED : PackageManager.COMPONENT_ENABLED_STATE_DEFAULT, PackageManager.DONT_KILL_APP);
        } catch (RuntimeException e) { android.util.Log.w("PsCable", "keep", e); }
    }

    private static final AtomicBoolean repairing = new AtomicBoolean();

    /** The launcher is on the screen: a controller a game's process left without Android's driver is given back. A few tries: that process may still be ending */
    static void repair(Context c) {
        Context app = c.getApplicationContext();
        if (!repairing.compareAndSet(false, true)) return;
        Thread t = new Thread(() -> {
            try {
                for (int ms : new int[] {0, 700, 2000, 4000}) {
                    android.os.SystemClock.sleep(ms);
                    if (PsUsb.repair(app, s -> android.util.Log.i("PsCable", s))) return;
                }
            } catch (RuntimeException e) { android.util.Log.w("PsCable", "repair", e); }
            finally { repairing.set(false); }
        }, "usbpad-repair");
        t.setDaemon(true);
        t.start();
    }
}
