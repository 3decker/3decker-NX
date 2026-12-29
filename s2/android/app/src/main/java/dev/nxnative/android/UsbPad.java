package dev.nxnative.android;

import android.app.Activity;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.pm.PackageManager;
import android.hardware.usb.UsbConstants;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbEndpoint;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import android.os.Build;
import android.os.Handler;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;

/**
 * A wired controller of the Xbox 360 kind (its USB interface: class 0xff, subclass 0x5d, protocol 1) that Android makes no gamepad of: the phone's kernel drives
 * such a controller (xpad) only for the vendors it knows, so a newer one (GameSir's, vendor 0x3537) is a keyboard at most, with no buttons, sticks or rumble for the
 * game. The app then reads it itself while a game runs: Android asks whether the app may use the device, then its reports (Xbox360Report) become key and motion events
 * of a device id of its own (ID_BASE and the USB device's id), which go through GameActivity's dispatchKeyEvent and onGenericMotionEvent as an Android controller's
 * do: players, the in-game menus, pause. The game's rumble goes to its motors (Rumble.Motor) and its ring of lights shows its player.
 * A controller Android does drive (a gamepad input device with the same vendor and product) is left to Android.
 * The question comes only for such a controller. A no is kept for its model: no start asks again, only plugging the controller in during a game does.
 * 3DECKER-NX: from Peanuts Native's open pull request #3658 by skirnefta (ltkien0105) with davdxpx, and davdxpx's c9beb5ec1 (GPL-3.0). The same file stands in
 * android/app and s2/android/app (a test keeps them equal)
 */
final class UsbPad {
    /** The device ids of these controllers: never an Android input device's (small positive numbers) */
    static final int ID_BASE = 0x40000000;
    /** The maker res/xml/usb_pads.xml names: only for it can Android keep a yes (UsbAttach) */
    private static final int GAMESIR = 0x3537;
    static final String REFUSED = "The controller stays as it was. To be asked again, unplug it and plug it in while a game runs.";

    /** What a controller does in the game (GameActivity) */
    interface Host {
        void connected(PadOrder.Pad p);
        void key(KeyEvent e);
        void motion(MotionEvent e);
        void gone(int id);
        void listen(BroadcastReceiver r, IntentFilter f);   // registered so that only the system and this app reach it
        void say(String text);   // a short message over the game, in the app's language
    }

    private final Activity a;
    private final Handler ui;
    private final Host host;
    private final UsbManager usb;
    private final String grant;
    private final Map<Integer, Link> links = new HashMap<>();   // by id, on the UI thread
    private final Set<String> asked = new HashSet<>();   // the connections (device names) Android was asked about, once each
    private boolean started, focused;   // focused: the game's window has the focus: only then a controller's input is the game's, as Android's own events
    /** After a plug-in: how long Android has to make a gamepad of it, and to give a permission it kept (it starts UsbAttach after the attach broadcast), before the app asks */
    private static final long SETTLE_MS = 1000, KEPT_WAIT_MS = 2000, STEP_MS = 250;

    UsbPad(Activity a, Handler ui, Host host) {
        this.a = a; this.ui = ui; this.host = host;
        usb = a.getSystemService(UsbManager.class);
        grant = a.getPackageName() + ".USB_PAD_GRANT";
    }

    /** The controller of a device id, null when it is none of these */
    PadOrder.Pad pad(int id) { Link l = id >= ID_BASE ? links.get(id) : null; return l == null ? null : l.pad; }

    /** Its motors for the game's rumble, null when it is none of these */
    Rumble.Motor motor(int id) { Link l = id >= ID_BASE ? links.get(id) : null; return l == null || l.out == null ? null : l; }

    void start() {
        if (usb == null || started) return;
        started = true;
        focused = a.hasWindowFocus();
        IntentFilter f = new IntentFilter(UsbManager.ACTION_USB_DEVICE_ATTACHED);
        f.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
        f.addAction(grant);
        // The system's attach and detach still come; the grant is this app's own (its PendingIntent goes out as this app)
        host.listen(receiver, f);
        for (UsbDevice d : usb.getDeviceList().values()) offer(d, 0);
    }

    void stop() {
        if (!started) return;
        started = false;
        try { a.unregisterReceiver(receiver); } catch (RuntimeException e) { /* not registered */ }
        for (Link l : links.values()) l.close();
        links.clear();
        asked.clear();
    }

    /** GameActivity's window got or lost the focus: behind a dialog or another app every button is let go and every stick centred until it is back */
    void focus(boolean has) {
        if (focused == has) return;
        focused = has;
        for (Link l : links.values().toArray(new Link[0])) l.give();
    }

    /** Once a second (GameActivity.padPlayers): each ring shows its controller's player */
    void lights() { for (Link l : links.values()) l.lights(Native.devicePlayer(l.pad.id)); }

    private final BroadcastReceiver receiver = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) {
            UsbDevice d = device(i);
            if (d == null || !started) return;
            String act = i.getAction();
            if (UsbManager.ACTION_USB_DEVICE_ATTACHED.equals(act)) { if (xinput(d) != null) ui.postDelayed(() -> offer(d, SystemClock.uptimeMillis() + KEPT_WAIT_MS), SETTLE_MS); }
            else if (UsbManager.ACTION_USB_DEVICE_DETACHED.equals(act)) {
                asked.remove(d.getDeviceName());
                Link l = links.get(id(d));
                if (l == null) return;
                l.leave();   // every button and stick let go first, while it still has its player
                links.remove(l.pad.id);
                l.close();
                host.gone(l.pad.id);
                Native.note("input: USB controller " + l.pad.name + " gone");
            } else if (grant.equals(act)) {
                boolean yes = i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED, false);
                refused(d, !yes);
                if (yes) { keepable(d); open(d); return; }
                Native.note("input: USB controller " + name(d) + ": not allowed (Android's question was answered no)");
                if (usb.getDeviceList().containsKey(d.getDeviceName())) host.say(REFUSED);
            }
        }
    };

    @SuppressWarnings("deprecation")   // the typed call is API 33
    private static UsbDevice device(Intent i) { return i.getParcelableExtra(UsbManager.EXTRA_DEVICE); }

    private static int id(UsbDevice d) { return ID_BASE | d.getDeviceId(); }

    private static String model(UsbDevice d) { return String.format(java.util.Locale.ROOT, "%04x:%04x", d.getVendorId(), d.getProductId()); }

    /** Its product name (none until the app may use it) */
    private static String name(UsbDevice d) { String n = d.getProductName(); return n == null ? "USB controller" : n; }

    /** The Xbox 360 interface of a device, null for none */
    static UsbInterface xinput(UsbDevice d) {
        for (int i = 0; i < d.getInterfaceCount(); i++) {
            UsbInterface f = d.getInterface(i);
            if (f.getInterfaceClass() == UsbConstants.USB_CLASS_VENDOR_SPEC && f.getInterfaceSubclass() == 0x5d && f.getInterfaceProtocol() == 1) return f;
        }
        return null;
    }

    /** Android drives it itself: an input device of the same vendor and product that is a gamepad */
    private static boolean android(UsbDevice d) {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice i = InputDevice.getDevice(id);
            if (i != null && i.getVendorId() == d.getVendorId() && i.getProductId() == d.getProductId() && i.supportsSource(InputDevice.SOURCE_GAMEPAD)) return true;
        }
        return false;
    }

    // ---- The models the player said no to, one a line; one list for both engines' games
    private File refusals() { return new File(a.getApplicationInfo().dataDir, "files/usb-pads-no.txt"); }
    private Set<String> refused() {
        try { return new TreeSet<>(Files.readAllLines(refusals().toPath(), StandardCharsets.UTF_8)); } catch (IOException | RuntimeException e) { return new TreeSet<>(); }
    }
    private void refused(UsbDevice d, boolean no) {
        Set<String> all = refused();
        if (no ? !all.add(model(d)) : !all.remove(model(d))) return;
        try { Files.write(refusals().toPath(), all, StandardCharsets.UTF_8); } catch (IOException e) { Native.note("input: the USB controllers' answers could not be saved: " + e); }
    }

    /** After a yes: UsbAttach, off until then so that no plug-in brings up a question on a phone that needs none of this, lets Android keep the next answer */
    private void keepable(UsbDevice d) {   // (the class name in two pieces: import_s2.py gives a whole one the Switch 2 package, and UsbAttach is the app's only)
        if (d.getVendorId() != GAMESIR) return;
        try {
            a.getPackageManager().setComponentEnabledSetting(new ComponentName(a.getPackageName(), "dev.nxnative" + ".android.UsbAttach"),
                    PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP);
        } catch (RuntimeException e) { Native.note("input: Android cannot keep the controller's answer: " + e); }
    }

    /** A controller found: at the start (waitUntil 0), or plugged in: then Android's own permission, from an answer it kept, may still come until waitUntil */
    private void offer(UsbDevice d, long waitUntil) {
        if (!started || xinput(d) == null || links.containsKey(id(d)) || !usb.getDeviceList().containsKey(d.getDeviceName())) return;
        if (android(d)) { Native.note("input: USB controller " + name(d) + ": Android drives it"); return; }
        if (usb.hasPermission(d)) { open(d); return; }
        if (SystemClock.uptimeMillis() < waitUntil) { ui.postDelayed(() -> offer(d, waitUntil), STEP_MS); return; }
        if (waitUntil == 0 && refused().contains(model(d))) { Native.note("input: USB controller (" + model(d) + "): not read, the player said no; plugging it in now asks again"); return; }
        if (!asked.add(d.getDeviceName())) return;   // asked already for this connection
        Native.note("input: USB controller " + name(d) + " (" + model(d) + "): Android makes no gamepad of it, asking to use it");
        Intent i = new Intent(grant).setPackage(a.getPackageName());
        usb.requestPermission(d, PendingIntent.getBroadcast(a, d.getDeviceId(), i, (Build.VERSION.SDK_INT >= 31 ? PendingIntent.FLAG_MUTABLE : 0) | PendingIntent.FLAG_UPDATE_CURRENT));   // mutable: Android adds the device and the answer
    }

    private void open(UsbDevice d) {
        if (!started || links.containsKey(id(d)) || android(d)) return;
        UsbInterface f = xinput(d);
        UsbDeviceConnection c;
        try { c = f == null ? null : usb.openDevice(d); } catch (RuntimeException e) { c = null; }   // unplugged while the question showed
        if (c == null) { Native.note("input: USB controller " + name(d) + ": could not be opened"); return; }
        if (!c.claimInterface(f, true)) { c.close(); Native.note("input: USB controller " + name(d) + ": its interface is taken"); return; }
        UsbEndpoint in = null, out = null;
        for (int e = 0; e < f.getEndpointCount(); e++) {
            UsbEndpoint p = f.getEndpoint(e);
            if (p.getType() != UsbConstants.USB_ENDPOINT_XFER_INT) continue;
            if (p.getDirection() == UsbConstants.USB_DIR_IN) { if (in == null) in = p; } else if (out == null) out = p;
        }
        if (in == null) { c.releaseInterface(f); c.close(); Native.note("input: USB controller " + name(d) + ": no input endpoint"); return; }
        String name = name(d);
        PadOrder.Pad p = new PadOrder.Pad(id(d), "usb:" + model(d) + ":" + d.getDeviceName(), name, true, true, d.getVendorId());
        Link l = new Link(p, c, f, in, out);
        links.put(p.id, l);
        Native.note("input: USB controller " + name + " (" + model(d) + ") read by the app" + (out == null ? " (no motors)" : ""));
        host.connected(p);
        l.lights(-1);
        l.reader.start();
    }

    /** One controller: its reads on a thread of their own, what it is told (motors, lights) on another, its events on the UI thread */
    private final class Link implements Rumble.Motor {
        final PadOrder.Pad pad;
        final UsbDeviceConnection c;
        final UsbInterface f;
        final UsbEndpoint in, out;
        final Thread reader;
        final ExecutorService teller = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "usbpad-out"); t.setDaemon(true); return t; });
        volatile boolean open = true;
        int shown = -2;   // the ring's player, -2 before the first
        // The UI thread's: the last report, and what the game was given of it
        private int buttons;
        private float[] axes = new float[Xbox360Report.AXES.length];
        private final Xbox360Report.Given given = new Xbox360Report.Given();

        Link(PadOrder.Pad pad, UsbDeviceConnection c, UsbInterface f, UsbEndpoint in, UsbEndpoint out) {
            this.pad = pad; this.c = c; this.f = f; this.in = in; this.out = out;
            reader = new Thread(this::read, "usbpad");
            reader.setDaemon(true);
        }

        private void read() {
            byte[] r = new byte[Math.max(32, in.getMaxPacketSize())];
            while (open) {
                long t0 = SystemClock.uptimeMillis();
                int n = c.bulkTransfer(in, r, r.length, 250);   // an interrupt endpoint; -1 also when nothing came in 250 ms
                if (n < 0 && SystemClock.uptimeMillis() - t0 < 20) SystemClock.sleep(20);   // refused at once (unplugged, the detach still to come): no busy loop
                if (!Xbox360Report.input(r, n)) continue;
                int b = Xbox360Report.buttons(r);
                float[] ax = new float[Xbox360Report.AXES.length];
                Xbox360Report.axes(r, ax);
                ui.post(() -> { if (open) { buttons = b; axes = ax; give(); } });
            }
        }

        /** The last report to the game, or nothing pressed while the game's window has no focus */
        void give() { give(focused); }
        void leave() { give(false); }
        private void give(boolean live) {
            long t = SystemClock.uptimeMillis();
            int k = given.keys(buttons, live);
            for (int i = 0; i < 16; i++) {
                int code = Xbox360Report.KEYS[i];
                boolean down = (k & 1 << i) != 0;
                if (code == 0 || !down && (k & 1 << 16 + i) == 0) continue;
                host.key(new KeyEvent(t, t, down ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, code, 0, 0, pad.id, 0, 0, InputDevice.SOURCE_GAMEPAD));
            }
            float[] ax = new float[axes.length];
            if (!given.axes(axes, live, ax)) return;
            MotionEvent m = motion(t, ax);
            host.motion(m);
            m.recycle();
        }

        private MotionEvent motion(long t, float[] ax) {
            MotionEvent.PointerProperties[] pp = {new MotionEvent.PointerProperties()};
            pp[0].id = 0; pp[0].toolType = MotionEvent.TOOL_TYPE_UNKNOWN;
            MotionEvent.PointerCoords[] pc = {new MotionEvent.PointerCoords()};
            for (int i = 0; i < ax.length; i++) pc[0].setAxisValue(Xbox360Report.AXES[i], ax[i]);
            return MotionEvent.obtain(t, t, MotionEvent.ACTION_MOVE, 1, pp, pc, 0, 0, 1, 1, pad.id, 0, InputDevice.SOURCE_JOYSTICK, 0);
        }

        private void send(byte[] b) {
            if (out == null) return;
            try { teller.execute(() -> c.bulkTransfer(out, b, b.length, 100)); } catch (RejectedExecutionException e) { /* closed */ }
        }

        void lights(int player) { if (player != shown) { shown = player; send(Xbox360Report.lights(player)); } }

        @Override public void vibrate(int amp) { send(Xbox360Report.rumble(amp, amp)); }
        @Override public void cancel() { send(Xbox360Report.rumble(0, 0)); }

        /** Motors off, then the connection ends, once the reader is out of it (closing it under a read would free what the read uses) */
        void close() {
            open = false;
            cancel();
            teller.execute(() -> {
                try { reader.join(); } catch (InterruptedException e) { return; }
                c.releaseInterface(f); c.close();
            });
            teller.shutdown();
        }
    }
}
