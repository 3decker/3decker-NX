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
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.List;
import java.util.Locale;

/**
 * 3DECKER-NX, the test app only (Controllers › USB motion test): the one measurement that decides how a PlayStation controller's motion is read over the cable.
 * A: a GET_REPORT addressed to the device, not to its interface: Linux lets it through while Android's own driver keeps the controller (devio.c check_ctrlrecip).
 *    A controller that answers it with fresh motion would never have to be taken from Android.
 * B: the way UsbPad does it: the interface taken for three seconds, its reports read, and given back.
 * Its lines go to logcat (GiroUSB) and to files/giro-usb.txt of the app's folder on the shared storage
 */
final class PsProbe {
    private final StringBuilder all = new StringBuilder();
    private void log(String f, Object... v) { String s = String.format(Locale.ROOT, f, v); all.append(s).append('\n'); android.util.Log.i("GiroUSB", s); }

    /** The lines, the verdict last. Not on the UI thread. The controller must be allowed already (PsCable.on) and lie flat and still */
    static String run(Context c, UsbDevice d) {
        PsProbe p = new PsProbe();
        try { p.go(c, d); } catch (RuntimeException e) { p.log("ERROR %s", e); }
        String s = p.all.toString();
        File dir = c.getExternalFilesDir(null);
        if (dir != null) try { Files.write(new File(dir, "giro-usb.txt").toPath(), s.getBytes(StandardCharsets.UTF_8)); } catch (IOException e) { android.util.Log.w("GiroUSB", e); }
        return s;
    }

    private void go(Context c, UsbDevice d) {
        UsbManager m = c.getSystemService(UsbManager.class);
        UsbInterface f = PsUsb.hid(d);
        PsReport ps = new PsReport(PsReport.kind(d.getVendorId(), d.getProductId()));
        List<InputDevice> own = PsUsb.android(d.getVendorId(), d.getProductId());
        log("GIROUSB controller=%s android=%d (%s %s) interface=%d/%d", PsUsb.model(d.getVendorId(), d.getProductId()), android.os.Build.VERSION.SDK_INT, android.os.Build.MANUFACTURER,
                android.os.Build.MODEL, f.getId(), d.getInterfaceCount());
        for (int i = 0; i < f.getEndpointCount(); i++) { UsbEndpoint e = f.getEndpoint(i); log("GIROUSB endpoint=0x%02x size=%d interval=%d", e.getAddress(), e.getMaxPacketSize(), e.getInterval()); }
        log("GIROUSB android_gamepads=%d android_motion=%d", own.size(), own.isEmpty() ? -1 : PadMotion.gives(own.get(0)));
        boolean noTake = a(m, d, f, ps);
        log("GIROUSB A android_still_has_it=%b", !PsUsb.android(d.getVendorId(), d.getProductId()).isEmpty());
        boolean take = b(c, m, d, f, ps);
        log("GIROUSB VERDICT %s", noTake ? "A: motion WITHOUT taking the controller" : take ? "B: motion only by taking the controller" : "NONE: no motion either way");
    }

    private boolean a(UsbManager m, UsbDevice d, UsbInterface f, PsReport ps) {
        UsbDeviceConnection c = m.openDevice(d);
        if (c == null) { log("GIROUSB A not opened"); return false; }
        try {
            boolean ok = false;
            for (int index : f.getId() == 0 ? new int[] {0} : new int[] {f.getId(), 0}) {
                byte[] cal = new byte[ps.calibrationSize()];
                int cn = c.controlTransfer(0xa0, 1, 3 << 8 | ps.calibrationId(), index, cal, cal.length, 300);
                log("GIROUSB A index=%d calibration=%d usable=%b", index, cn, ps.calibrate(cal, cn));
                int answers = 0, whole = 0, fresh = 0, n = 0; long clock = -1, t0 = SystemClock.uptimeMillis();
                byte[] r = new byte[PsReport.SIZE];
                for (int i = 0; i < 100; i++) {
                    n = c.controlTransfer(0xa0, 1, 1 << 8 | 1, index, r, r.length, 100);
                    if (n > 0) answers++;
                    if (PsReport.input(r, n)) { whole++; long k = ps.clock(r); if (clock >= 0 && k != clock) fresh++; clock = k; }
                    if (i == 9 && answers == 0) break;   // refused: no need to ask a hundred times
                    SystemClock.sleep(5);
                }
                log("GIROUSB A index=%d answers=%d whole=%d fresh=%d last=%d ms=%d", index, answers, whole, fresh, n, SystemClock.uptimeMillis() - t0);
                if (whole > 0) sample("A", ps, r);
                ok |= fresh >= 80;
                if (ok) break;
            }
            return ok;
        } finally { c.close(); }
    }

    private boolean b(Context x, UsbManager m, UsbDevice d, UsbInterface f, PsReport ps) {
        PsUsb.Hold h = PsUsb.Hold.take(x);
        if (h == null || !h.mark()) { log("GIROUSB B held by another"); if (h != null) h.end(true); return false; }
        int whole = 0, fresh = 0; long clock = -1;
        boolean claimed = false;
        UsbDeviceConnection c = null;
        try {
            c = m.openDevice(d);
            claimed = c != null && c.claimInterface(f, true);
            log("GIROUSB B taken=%b", claimed);
            if (claimed) {
                byte[] cal = new byte[ps.calibrationSize()];
                int cn = PsUsb.feature(c, f, ps.calibrationId(), cal);
                log("GIROUSB B calibration=%d usable=%b", cn, ps.calibrate(cal, cn));
                UsbEndpoint in = PsUsb.end(f, UsbConstants.USB_DIR_IN);
                byte[] r = new byte[PsReport.SIZE], good = null;
                long gone = -1, t0 = SystemClock.uptimeMillis();
                for (long t = t0; t - t0 < 3000; t = SystemClock.uptimeMillis()) {
                    if (gone < 0 && whole % 20 == 0 && PsUsb.android(d.getVendorId(), d.getProductId()).isEmpty()) gone = t - t0;
                    if (!PsReport.input(r, c.bulkTransfer(in, r, r.length, 100))) continue;
                    whole++; good = r.clone(); long k = ps.clock(r); if (clock >= 0 && k != clock) fresh++; clock = k;
                }
                log("GIROUSB B reports_a_second=%d fresh=%d android_let_go_ms=%d", whole / 3, fresh, gone);
                if (good != null) sample("B", ps, good);
            }
        } finally {
            long t = SystemClock.uptimeMillis();
            if (c != null) { if (claimed) c.releaseInterface(f); c.close(); }
            boolean back = PsUsb.back(m, d, 3000);
            h.end(back);
            log("GIROUSB B back_to_android=%b ms=%d", back, SystemClock.uptimeMillis() - t);
        }
        return fresh > 200;
    }

    /** At rest and flat, the game's frame must read about 0, 0, +9.8 m/s² (PadFrame) and a turn near 0 */
    private void sample(String way, PsReport ps, byte[] r) {
        float[] a = new float[3], w = new float[3], ga = new float[3], gw = new float[3];
        ps.motion(r, a, w);
        PadFrame.turn(PadFrame.UPRIGHT, a, ga); PadFrame.turn(PadFrame.UPRIGHT, w, gw);
        log("GIROUSB %s game_accel=%.2f,%.2f,%.2f (flat: 0,0,9.8) game_turn=%.3f,%.3f,%.3f", way, ga[0], ga[1], ga[2], gw[0], gw[1], gw[2]);
    }
}
