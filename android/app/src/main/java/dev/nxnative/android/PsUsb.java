package dev.nxnative.android;

import android.content.Context;
import android.hardware.usb.UsbConstants;
import android.hardware.usb.UsbDevice;
import android.hardware.usb.UsbDeviceConnection;
import android.hardware.usb.UsbEndpoint;
import android.hardware.usb.UsbInterface;
import android.hardware.usb.UsbManager;
import android.os.SystemClock;
import android.view.InputDevice;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.function.Consumer;

/**
 * 3DECKER-NX: PlayStation controllers on a USB cable whose motion Android does not give (UsbPad reads them): which ones, the player's yes for each model, and the
 * taking and giving back of one. While the app reads a controller Android has none of it, so what is taken must always come back: releaseInterface has Android's
 * driver take it again, but a process that ends without it leaves the controller dead until it is unplugged. So a file says that one is held, under a lock Android
 * drops with the process: a mark with no lock is a controller left behind, and the launcher gives it back (repair).
 * The same file stands in android/app and s2/android/app (a test keeps them equal)
 */
final class PsUsb {
    private PsUsb() {}

    static boolean supported(UsbDevice d) { return PsReport.kind(d.getVendorId(), d.getProductId()) != PsReport.NONE && hid(d) != null; }

    /** The controller's own interface: the HID one with an interrupt endpoint in (its number differs by model; the others are its sound) */
    static UsbInterface hid(UsbDevice d) {
        for (int i = 0; i < d.getInterfaceCount(); i++) {
            UsbInterface f = d.getInterface(i);
            if (f.getInterfaceClass() == UsbConstants.USB_CLASS_HID && end(f, UsbConstants.USB_DIR_IN) != null) return f;
        }
        return null;
    }

    static UsbEndpoint end(UsbInterface f, int direction) {
        for (int i = 0; i < f.getEndpointCount(); i++) {
            UsbEndpoint e = f.getEndpoint(i);
            if (e.getType() == UsbConstants.USB_ENDPOINT_XFER_INT && e.getDirection() == direction) return e;
        }
        return null;
    }

    /** The one supported controller of a model on USB; null for none, or two of them: which one is which is not clear then, and Android keeps both */
    static UsbDevice only(UsbManager m, int vendor, int product) {
        UsbDevice one = null;
        if (m == null) return null;
        for (UsbDevice d : m.getDeviceList().values()) {
            if (d.getVendorId() != vendor || d.getProductId() != product || !supported(d)) continue;
            if (one != null) return null;
            one = d;
        }
        return one;
    }

    /** Android's own gamepads of a model */
    static List<InputDevice> android(int vendor, int product) {
        List<InputDevice> all = new ArrayList<>();
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d != null && d.getVendorId() == vendor && d.getProductId() == product && d.supportsSource(InputDevice.SOURCE_GAMEPAD)) all.add(d);
        }
        return all;
    }

    /** The test app may read a controller whose motion Android gives too: without that, only a phone with the fault could try this */
    static boolean testApp(Context c) { return c.getPackageName().endsWith(".test"); }

    // ---- The models the player turned it on for, one a line; one list for both engines' games
    static String model(int vendor, int product) { return String.format(java.util.Locale.ROOT, "%04x:%04x", vendor, product); }
    private static File file(Context c, String name) { return new File(c.getApplicationInfo().dataDir, "files/" + name); }
    static Set<String> on(Context c) {
        try { return new TreeSet<>(Files.readAllLines(file(c, "usb-motion.txt").toPath(), StandardCharsets.UTF_8)); } catch (IOException | RuntimeException e) { return new TreeSet<>(); }
    }
    static boolean set(Context c, String model, boolean yes) {
        Set<String> all = on(c);
        if (yes ? !all.add(model) : !all.remove(model)) return true;
        try { Files.write(file(c, "usb-motion.txt").toPath(), all, StandardCharsets.UTF_8); return true; } catch (IOException e) { return false; }
    }

    /** The mark that a controller is held, and its lock: one holder in the whole app */
    static final class Hold {
        private final RandomAccessFile f;
        private final FileLock l;
        private static final java.util.concurrent.atomic.AtomicBoolean mine = new java.util.concurrent.atomic.AtomicBoolean();
        private Hold(RandomAccessFile f, FileLock l) { this.f = f; this.l = l; }

        /** null: held by another (the game's process, or a repair), or the file cannot be written: then nothing is taken */
        static Hold take(Context c) {
            // Held by this process: not even opened. Linux drops a process's lock on a file when it closes any of its descriptors of it
            if (!mine.compareAndSet(false, true)) return null;
            RandomAccessFile f = null;
            try {
                f = new RandomAccessFile(file(c, "usb-motion.held"), "rw");
                FileLock l = f.getChannel().tryLock();
                if (l != null) return new Hold(f, l);
            } catch (IOException | OverlappingFileLockException e) { /* held here, or no room */ }
            if (f != null) try { f.close(); } catch (IOException e) { /* nothing to keep */ }
            mine.set(false);
            return null;
        }
        /** Written before the controller is taken; false: not written, so it is not taken */
        boolean mark() { try { f.setLength(0); f.write(1); f.getFD().sync(); return true; } catch (IOException e) { return false; } }
        /** back: Android has its controller again (or it is unplugged). Else the mark stays, for the next repair */
        void end(boolean back) {
            try { if (back) f.setLength(0); } catch (IOException e) { /* a repair too many does no harm */ }
            try { l.release(); } catch (IOException e) { /* the close drops it */ }
            try { f.close(); } catch (IOException e) { /* nothing to keep */ }
            mine.set(false);
        }
    }

    private static boolean plugged(UsbManager m, UsbDevice d) { return m.getDeviceList().containsKey(d.getDeviceName()); }

    /** Android's gamepad of the model is there, waited for */
    private static boolean came(UsbDevice d, long ms) {
        for (long until = SystemClock.uptimeMillis() + ms; ; SystemClock.sleep(50)) {
            if (!android(d.getVendorId(), d.getProductId()).isEmpty()) return true;
            if (SystemClock.uptimeMillis() >= until) return false;
        }
    }

    /** After a release: true once Android has the controller again, or it is unplugged; taken and let go once more if it does not come. Not on the UI thread */
    static boolean back(UsbManager m, UsbDevice d, long ms) {
        for (int i = 0; i < 2; i++) {
            if (!plugged(m, d) || came(d, ms)) return true;
            if (i == 0 && !handOver(m, d)) return false;
        }
        return !plugged(m, d);
    }

    /** Takes the interface and lets it go: the release makes Android's driver take it (UsbDeviceConnection.releaseInterface) */
    private static boolean handOver(UsbManager m, UsbDevice d) {
        UsbInterface f = hid(d);
        UsbDeviceConnection c = null;
        try {
            c = f == null || !m.hasPermission(d) ? null : m.openDevice(d);
            return c != null && c.claimInterface(f, true) && c.releaseInterface(f);
        } catch (RuntimeException e) { return false; }   // unplugged meanwhile
        finally { if (c != null) c.close(); }
    }

    /** Gives back a controller that a game left behind when its process ended. True when there is nothing (more) to do; false: held, or not back yet. Not on the UI thread */
    static boolean repair(Context c, Consumer<String> log) {
        if (file(c, "usb-motion.held").length() == 0) return true;   // none was ever taken, or all came back
        UsbManager m = c.getSystemService(UsbManager.class);
        Hold h = m == null ? null : Hold.take(c);
        if (h == null) return false;
        boolean all = true;
        try {
            for (UsbDevice d : m.getDeviceList().values()) {
                if (!supported(d) || came(d, 0)) continue;
                boolean ok = handOver(m, d) && back(m, d, 2500);
                log.accept("usbmotion: a controller was left without Android's driver (" + model(d.getVendorId(), d.getProductId()) + "): " + (ok ? "given back" : "not given back, it must be unplugged"));
                all &= ok;
            }
        } finally { h.end(all); }
        return all;
    }

    /** A feature report by the usual way (the interface is ours); the bytes read, -1 for none */
    static int feature(UsbDeviceConnection c, UsbInterface f, int id, byte[] into) { return c.controlTransfer(0xa1, 1, 3 << 8 | id, f.getId(), into, into.length, 500); }
}
